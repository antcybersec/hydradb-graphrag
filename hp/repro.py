"""Re-answer a seeded random subset of a results file live (cache bypassed) and classify each against the
recorded answer, after the idea in Round 2's src/r2/repro.py:

    MATCH      same normalized answer and same selected evidence
    CLOSE      same normalized answer, different evidence or citations
    DIFFERENT  the answer changed

Temperature is 0, but that does not make a hosted model deterministic; this measures how far it is from it.

    python -m hp.repro --system agent --sample eval --n 40
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
from collections import Counter
from pathlib import Path

from .corpus import questions
from .run import make_system
from .score import strict

ROOT = Path(__file__).resolve().parent.parent


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="agent")
    ap.add_argument("--sample", default="eval")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    src = ROOT / os.environ.get("RESULTS_DIR", "results") / f"{args.system}_{args.sample}.jsonl"
    recs = [json.loads(l) for l in src.read_text().splitlines() if l.strip()]
    recs = [r for r in recs if r.get("llm_calls")]  # code refusals have no model call to repeat
    pick = random.Random(args.seed).sample(recs, min(args.n, len(recs)))
    qmap = {q["qid"]: q for q in questions()}
    os.environ["FRESH"] = "1"
    os.environ["CACHE_WRITE"] = "0"  # never overwrite the answers the published figures come from
    system, g = await make_system(args.system)
    rows, kinds = [], Counter()
    try:
        for r in pick:
            out = await system.answer(qmap[r["qid"]])
            same_answer = strict(out["answer"], r["answer"])
            same_ev = out.get("selected_chunks") == r.get("selected_chunks")
            kind = "MATCH" if same_answer and same_ev else "CLOSE" if same_answer else "DIFFERENT"
            kinds[kind] += 1
            rows.append({"qid": r["qid"], "kind": kind, "was": r["answer"], "now": out["answer"],
                         "was_correct": r["strict"], "now_correct": strict(out["answer"], r["gold"]),
                         "latency_s": out["llm_s"]})
    finally:
        if g is not None:
            await g.__aexit__(None, None, None)
    flips = sum(1 for x in rows if x["was_correct"] != x["now_correct"])
    summary = {"system": args.system, "sample": args.sample, "n": len(rows), **kinds,
               "correctness_flips": flips, "rows": rows}
    out = ROOT / "results" / f"repro_{args.system}_{args.sample}.json"
    out.write_text(json.dumps(summary, indent=1))
    print({k: v for k, v in summary.items() if k != "rows"})


if __name__ == "__main__":
    asyncio.run(main())
