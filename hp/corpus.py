"""MultiHop-RAG corpus and questions: one loader, one chunker, one sample, shared by every pipeline.

Every system reads the same articles, the same chunks and the same questions from here, so the only thing
that can differ between rows of the comparison is how evidence is selected.
"""
from __future__ import annotations

import json
import random
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SAMPLES = ROOT / "data" / "samples"

CHUNK_WORDS = 200
CHUNK_OVERLAP = 40
SEED = 13
TYPES = ("comparison_query", "inference_query", "temporal_query", "null_query")


@lru_cache(maxsize=1)
def articles() -> list[dict]:
    """The 609 articles in file order, each with a stable id a0000..a0608."""
    df = pd.read_parquet(RAW / "corpus.parquet")
    out = []
    for i, r in enumerate(df.itertuples(index=False)):
        out.append({
            "aid": f"a{i:04d}",
            "title": r.title,
            "source": r.source,
            "published_at": r.published_at.isoformat(),
            "date": r.published_at.date().isoformat(),
            "category": r.category,
            "url": r.url,
            "body": r.body,
        })
    return out


def chunk_text(text: str, words: int = CHUNK_WORDS, overlap: int = CHUNK_OVERLAP) -> list[str]:
    toks = text.split()
    if not toks:
        return []
    step = words - overlap
    return [" ".join(toks[i:i + words]) for i in range(0, max(len(toks) - overlap, 1), step)]


@lru_cache(maxsize=1)
def chunks() -> list[dict]:
    """Every chunk of every article, with the article's metadata copied on, in a fixed order."""
    out = []
    for a in articles():
        for j, t in enumerate(chunk_text(a["body"])):
            out.append({"cid": f"{a['aid']}:c{j:02d}", "aid": a["aid"], "source": a["source"],
                        "date": a["date"], "title": a["title"], "text": t})
    return out


@lru_cache(maxsize=1)
def questions() -> list[dict]:
    """All 2,556 questions with a stable id q0000..q2555 and their gold answer and evidence."""
    df = pd.read_parquet(RAW / "MultiHopRAG.parquet")
    out = []
    for i, r in enumerate(df.itertuples(index=False)):
        ev = r.evidence_list
        if isinstance(ev, str):
            try:
                ev = json.loads(ev)
            except json.JSONDecodeError:
                import ast
                ev = ast.literal_eval(ev)
        ev = [dict(e) for e in ev] if ev is not None else []
        out.append({"qid": f"q{i:04d}", "query": r.query, "answer": r.answer,
                    "question_type": r.question_type, "evidence": ev})
    return out


def make_samples(per_type_eval: int = 75, per_type_dev: int = 20) -> dict[str, list[str]]:
    """Seeded, stratified, disjoint dev and eval samples. Dev is for tuning; eval is never looked at while tuning."""
    rng = random.Random(SEED)
    by_type: dict[str, list[str]] = {t: [] for t in TYPES}
    for q in questions():
        by_type[q["question_type"]].append(q["qid"])
    dev, ev = [], []
    for t in TYPES:
        ids = sorted(by_type[t])
        rng.shuffle(ids)
        dev += ids[:per_type_dev]
        ev += ids[per_type_dev:per_type_dev + per_type_eval]
    SAMPLES.mkdir(parents=True, exist_ok=True)
    out = {"dev": sorted(dev), "eval": sorted(ev), "full": [q["qid"] for q in questions()]}
    for k, v in out.items():
        (SAMPLES / f"{k}.txt").write_text("\n".join(v) + "\n")
    return out


def sample(name: str) -> list[dict]:
    path = SAMPLES / f"{name}.txt"
    if not path.exists():
        make_samples()
    ids = set(path.read_text().split())
    return [q for q in questions() if q["qid"] in ids]


def type_weights() -> dict[str, float]:
    """Each type's share of the full 2,556, used to reweight a stratified sample back to the population."""
    n = len(questions())
    counts: dict[str, int] = {}
    for q in questions():
        counts[q["question_type"]] = counts.get(q["question_type"], 0) + 1
    return {t: c / n for t, c in counts.items()}


_WS = re.compile(r"\s+")


def norm(s: str) -> str:
    return _WS.sub(" ", s.strip().lower())


if __name__ == "__main__":
    s = make_samples()
    print({k: len(v) for k, v in s.items()}, "articles", len(articles()), "chunks", len(chunks()))
