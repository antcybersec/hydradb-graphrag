"""Answer a sample with one system and write one JSON line per question. Resumable: questions already in the
output file are skipped, so a run cut short by the free-tier quota continues where it stopped.

    python -m hp.run --system agent|rag|graphrag --sample dev|eval|full [--out PATH] [--limit N]
"""
from __future__ import annotations

import argparse
import os
import asyncio
import json
import time
from pathlib import Path

from .corpus import articles, sample
from .llm import QuotaExhausted
from .score import evidence_recall, official, strict

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / os.environ.get("RESULTS_DIR", "results")  # a second model writes elsewhere
URL = {a["aid"]: a["url"] for a in articles()}


async def make_system(name: str):
    if name == "rag":
        from baselines.systems import Rag
        return Rag(), None
    from .graph import connect
    g = connect(extraction=None)
    await g.__aenter__()
    if name == "graphrag":
        from baselines.systems import GraphRag
        return GraphRag(g), g
    from .agent import Agent
    a = Agent(g)
    await a.setup()
    return a, g


def record(q: dict, out: dict) -> dict:
    arts = out.get("articles") or sorted({c.split(":")[0] for c in out.get("selected_chunks", [])})
    gold_urls = [e["url"] for e in q["evidence"]]
    return {
        "qid": q["qid"], "question_type": q["question_type"], "query": q["query"], "gold": q["answer"],
        "answer": out["answer"], "strict": strict(out["answer"], q["answer"]),
        "official": official(out["answer"], q["answer"]),
        "evidence_recall": evidence_recall({URL[a] for a in arts if a in URL}, gold_urls),
        **{k: v for k, v in out.items() if k not in ("answer",)},
    }


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", required=True, choices=["agent", "rag", "graphrag"])
    ap.add_argument("--sample", default="dev")
    ap.add_argument("--out")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    out_path = Path(args.out) if args.out else RESULTS / f"{args.system}_{args.sample}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_path.exists():
        done = {json.loads(l)["qid"] for l in out_path.read_text().splitlines() if l.strip()}
    qs = [q for q in sample(args.sample) if q["qid"] not in done][: args.limit]
    system, g = await make_system(args.system)
    print(f"{args.system} on {args.sample}: {len(done)} done, {len(qs)} to go -> {out_path}", flush=True)
    t0 = time.perf_counter()
    n = 0
    try:
        with out_path.open("a") as f:
            for q in qs:
                try:
                    out = await system.answer(q)
                except QuotaExhausted as e:
                    print(f"daily quota exhausted after {n} questions; rerun later to resume. {e}", flush=True)
                    return 2
                f.write(json.dumps(record(q, out), default=str) + "\n")
                f.flush()
                n += 1
                if n % 10 == 0:
                    print(f"  {n}/{len(qs)}  {time.perf_counter() - t0:.0f}s", flush=True)
    finally:
        if g is not None:
            await g.__aexit__(None, None, None)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
