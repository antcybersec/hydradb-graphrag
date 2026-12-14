"""Evidence recall on the full 2,556 questions, no LLM at all.

For each system, run only its evidence selection and score the share of each question's gold articles that
the selection contains. Null questions have no gold articles; for them we report how often the system refuses
before composing (only the agent can). Also records graph time per question.

    python -m hp.recall [--sample full] [--systems rag,agent,graphrag]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

from .corpus import articles, sample
from .run import make_system
from .score import evidence_recall

ROOT = Path(__file__).resolve().parent.parent
URL = {a["aid"]: a["url"] for a in articles()}


async def run_one(name: str, qs: list[dict]) -> dict:
    system, g = await make_system(name)
    by_type: dict[str, list[float]] = defaultdict(list)
    full_hit: dict[str, list[int]] = defaultdict(list)
    refused: dict[str, list[int]] = defaultdict(list)
    graph_ms, sel_ms = [], []
    rows = []
    try:
        for q in qs:
            t = time.perf_counter()
            sel = await system.select(q)
            sel_ms.append((time.perf_counter() - t) * 1000)
            tr = sel["trace"]
            graph_ms.append(sum(s.get("ms", 0) for s in tr.steps if "ms" in s))
            arts = sel.get("articles") or []
            gold = [e["url"] for e in q["evidence"]]
            r = evidence_recall({URL[a] for a in arts if a in URL}, gold)
            refused[q["question_type"]].append(int(bool(sel.get("absent"))))
            if r is not None:
                by_type[q["question_type"]].append(r)
                full_hit[q["question_type"]].append(int(r == 1.0))
            rows.append({"qid": q["qid"], "type": q["question_type"], "recall": r, "articles": arts,
                         "refused": bool(sel.get("absent"))})
    finally:
        if g is not None:
            await g.__aexit__(None, None, None)
    allr = [x for v in by_type.values() for x in v]
    return {
        "system": name, "n": len(qs),
        "recall_mean": round(statistics.mean(allr), 4) if allr else None,
        "all_gold_found": round(sum(x for v in full_hit.values() for x in v) / max(len(allr), 1), 4),
        "by_type": {t: {"recall": round(statistics.mean(v), 4), "all_gold_found": round(statistics.mean(full_hit[t]), 4),
                        "n": len(v)} for t, v in sorted(by_type.items())},
        "refusal_rate": {t: round(statistics.mean(v), 4) for t, v in sorted(refused.items())},
        "graph_ms_mean": round(statistics.mean(graph_ms), 1), "select_ms_p50": round(statistics.median(sel_ms), 1),
        "rows": rows,
    }


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default="full")
    ap.add_argument("--systems", default="rag,agent,graphrag")
    args = ap.parse_args()
    qs = sample(args.sample)
    out = ROOT / "results" / f"recall_{args.sample}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    res = json.loads(out.read_text()) if out.exists() else {}
    for name in args.systems.split(","):
        t = time.perf_counter()
        r = await run_one(name, qs)
        res[name] = r
        print(json.dumps({k: v for k, v in r.items() if k != "rows"}), f"[{time.perf_counter() - t:.0f}s]", flush=True)
        out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
