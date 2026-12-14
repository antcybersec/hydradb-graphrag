"""The two baselines. Everything but retrieval is imported from the agent's own modules:

    answering model     hp.llm.MODEL, the one the agent uses
    composer prompt     hp.compose.COMPOSER_SYSTEM, by import
    output schema       hp.compose.Composed, by import
    evidence format     hp.compose.evidence_block: publisher, date and title on every chunk, as the agent gets
    evidence budget     10 chunks of the same 200-word chunking, the agent's MAX_CHUNKS
    scoring             hp.score, unchanged

What differs, and only this:

    rag        vector search over all chunks (BGE, cosine) -> top 10 chunks
    graphrag   SelfGraph's own retrieve() over the same HydraDB graph: seed entities, traverse, assemble
               passages and graph facts within the same token budget the agent's 10 chunks take

Neither baseline sees a question id or type; both read the question text only.
"""
from __future__ import annotations

from typing import Any

from hp.agent import MAX_CHUNKS
from hp.compose import compose, evidence_block
from hp.corpus import articles, chunks
from hp.embed import question_vector, rank
from hp.trace import Trace

GRAPHRAG_BUDGET_TOKENS = 3200  # ~ 10 chunks x 200 words, the agent's evidence budget


class Rag:
    name = "rag"

    async def select(self, q: dict) -> dict:
        tr = Trace(q["qid"])
        top = [i for i, _ in rank(question_vector(q["qid"]), k=MAX_CHUNKS)]
        tr.note("vector_top_k", k=MAX_CHUNKS, chunks=[chunks()[i]["cid"] for i in top])
        return {"trace": tr, "chunks": top, "articles": sorted({chunks()[i]["aid"] for i in top})}

    async def answer(self, q: dict) -> dict:
        sel = await self.select(q)
        tr = sel["trace"]
        ev = [evidence_block(chunks()[i]["cid"], chunks()[i]["source"], chunks()[i]["date"], chunks()[i]["title"],
                             chunks()[i]["text"]) for i in sel["chunks"]]
        res, usage = compose(q["query"], ev)
        tr.add_llm(usage, "compose")
        return {**res.model_dump(), "selected_chunks": [chunks()[i]["cid"] for i in sel["chunks"]],
                "articles": sel["articles"], "trace": tr.steps, **tr.summary()}


def _article_of(passage: str) -> dict | None:
    """The article a SelfGraph passage came from, found by its text (SelfGraph ids passages by source version)."""
    probe = " ".join(passage.split()[:12])
    for a in articles():
        if probe and probe in " ".join(a["body"].split()):
            return a
    return None


class GraphRag:
    """SelfGraph's own retrieve() on the same HydraDB graph. Its passages get the same publisher/date/title
    header the other systems' chunks get, so it is not handicapped by missing metadata; its graph facts
    (relation records) follow as SelfGraph rendered them."""

    name = "graphrag"

    def __init__(self, graph: Any):
        self.g = graph

    async def select(self, q: dict) -> dict:
        tr = Trace(q["qid"])
        res = await tr.call("selfgraph_retrieve", self.g.retrieve, q["query"], budget_tokens=GRAPHRAG_BUDGET_TOKENS)
        blocks, facts, aids = [], [], set()
        for r in res.context_records:
            if r.kind == "passage":
                a = _article_of(r.text)
                if a:
                    aids.add(a["aid"])
                    blocks.append(evidence_block(r.id, a["source"], a["date"], a["title"], r.text))
                else:
                    blocks.append(evidence_block(r.id, "unknown", "unknown", "unknown", r.text))
            else:
                facts.append(r.text)
        if facts:
            blocks.append("[graph facts from SelfGraph]\n" + "\n".join(facts))
        return {"trace": tr, "blocks": blocks, "articles": sorted(aids)}

    async def answer(self, q: dict) -> dict:
        sel = await self.select(q)
        tr = sel["trace"]
        res, usage = compose(q["query"], sel["blocks"])
        tr.add_llm(usage, "compose")
        return {**res.model_dump(), "selected_chunks": [], "articles": sel["articles"], "trace": tr.steps,
                **tr.summary()}
