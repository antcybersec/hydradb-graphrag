"""The comparison table, recomputed from the raw per-question files every time. No summary JSON is trusted.

    python -m hp.compare [--sample eval]   -> prints markdown and writes results/report_<sample>.md

Accuracy is reported per question type and as a population-weighted overall: the sample is stratified (75
per type), so the plain mean over-weights null questions; reweighting by each type's share of the full 2,556
gives the number the full set would be expected to show. Both are printed.
"""
from __future__ import annotations

import argparse
import os
import json
import statistics
from pathlib import Path

from .corpus import TYPES, type_weights

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / os.environ.get("RESULTS_DIR", "results")  # a second model writes elsewhere
SYSTEMS = ("rag", "graphrag", "agent")
SHORT = {"comparison_query": "comparison", "inference_query": "inference", "temporal_query": "temporal",
         "null_query": "null"}


def load(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def table(sample: str) -> str:
    w = type_weights()
    lines = [f"### MultiHop-RAG, `{sample}` sample — strict accuracy (normalized exact match)", "",
             "| system | n | " + " | ".join(SHORT[t] for t in TYPES) + " | mean | **pop-weighted** | official metric "
             "| evidence recall | tokens/q | $/q | latency p50 | graph ms/q |",
             "|---|---|" + "---|" * len(TYPES) + "---|---|---|---|---|---|---|---|"]
    rows = {}
    for s in SYSTEMS:
        recs = load(RESULTS / f"{s}_{sample}.jsonl")
        if not recs:
            continue
        rows[s] = recs
        by = {t: [r for r in recs if r["question_type"] == t] for t in TYPES}
        acc = {t: statistics.mean(r["strict"] for r in v) if v else float("nan") for t, v in by.items()}
        popw = sum(acc[t] * w[t] for t in TYPES if by[t]) / sum(w[t] for t in TYPES if by[t])
        lat = [r["llm_s"] + r["graph_ms"] / 1000 for r in recs]
        lines.append(
            f"| {s} | {len(recs)} | " + " | ".join(pct(acc[t]) for t in TYPES)
            + f" | {pct(statistics.mean(r['strict'] for r in recs))} | **{pct(popw)}**"
            + f" | {pct(statistics.mean(r['official'] for r in recs))}"
            + f" | {pct(statistics.mean(r['evidence_recall'] for r in recs if r['evidence_recall'] is not None))}"
            + f" | {statistics.mean(r['tokens_in'] + r['tokens_out'] for r in recs):,.0f}"
            + f" | ${statistics.mean(r['usd'] for r in recs):.5f} | {statistics.median(lat):.2f}s"
            + f" | {statistics.mean(r['graph_ms'] for r in recs):.0f} |")
    lines += ["", "Latency is model time plus graph time as recorded when the call was made (cached reruns "
              "replay the recorded figures). Cost at the rates in `.env`. Official metric = MultiHop-RAG's "
              "`has_intersection` (any shared word), shown for comparability with published numbers."]
    floor = {t: 0 for t in TYPES}
    any_recs = next(iter(rows.values()), [])
    if any_recs:
        yes = statistics.mean(r["gold"].strip().lower() == "yes" for r in any_recs)
        lines += ["", f"Majority-class floor on this sample: answering \"Yes\" to everything scores {pct(yes)} strict."]
    return "\n".join(lines)


def recall_table(sample: str, title: str) -> str:
    rec = ROOT / "results" / f"recall_{sample}.json"  # recall needs no LLM: one file for every model
    if not rec.exists():
        return ""
    r = json.loads(rec.read_text())
    md = (f"\n\n### Evidence recall, {title} (no LLM)\n\n| system | n | recall | all gold articles found | "
          + " | ".join(f"all found: {SHORT[t]}" for t in TYPES[:3]) + " | null refused in code | graph ms/q |\n|---|---|---|---|---|---|---|---|---|\n")
    for s in SYSTEMS:
        if s in r:
            x = r[s]
            md += (f"| {s} | {x['n']} | {pct(x['recall_mean'])} | {pct(x['all_gold_found'])} | "
                   + " | ".join(pct(x['by_type'][t]['all_gold_found']) for t in TYPES[:3])
                   + f" | {pct(x['refusal_rate'].get('null_query', 0))} | {x['graph_ms_mean']:.0f} |\n")
    return md


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default="eval")
    args = ap.parse_args()
    md = table(args.sample)
    for name, title in (("full", "all 2,556 questions"), (args.sample, f"the {args.sample} sample")):
        md += recall_table(name, title)
    out = RESULTS / f"report_{args.sample}.md"
    out.write_text(md + "\n")
    if args.sample in ("eval", "full") and RESULTS == ROOT / "results":  # the README's numbers are written here, never typed
        readme = ROOT / "README.md"
        text = readme.read_text()
        start, end = "<!-- RESULTS:START -->", "<!-- RESULTS:END -->"
        if start in text and end in text:
            head, rest = text.split(start, 1)
            _, tail = rest.split(end, 1)
            readme.write_text(f"{head}{start}\n{md}\n\n*Generated by `make report` from `results/`.*\n{end}{tail}")
    print(md)


if __name__ == "__main__":
    main()
