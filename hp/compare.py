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
from .llm import IN_USD, OUT_USD

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / os.environ.get("RESULTS_DIR", "results")  # a second model writes elsewhere
SYSTEMS = ("rag", "graphrag", "agent")
SHORT = {"comparison_query": "comparison", "inference_query": "inference", "temporal_query": "temporal",
         "null_query": "null"}


def load(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def table(sample: str, results: Path | None = None) -> str:
    results = results or RESULTS
    w = type_weights()
    lines = [f"### MultiHop-RAG, `{sample}` sample — strict accuracy (normalized exact match)", "",
             "| system | n | " + " | ".join(SHORT[t] for t in TYPES) + " | mean | **pop-weighted** | official metric "
             "| evidence recall | tokens/q | $/q | latency p50 | graph ms/q |",
             "|---|---|" + "---|" * len(TYPES) + "---|---|---|---|---|---|---|---|"]
    rows = {}
    loaded = {s: load(results / f"{s}_{sample}.jsonl") for s in SYSTEMS}
    loaded = {s: v for s, v in loaded.items() if v}
    common = set.intersection(*({r["qid"] for r in v} for v in loaded.values())) if loaded else set()
    partial = any(len(v) != len(common) for v in loaded.values())
    if partial:  # a run cut short is compared only on the questions every system answered
        loaded = {s: [r for r in v if r["qid"] in common] for s, v in loaded.items()}
    if results != ROOT / "results":
        lines[0] += f" — `{results.relative_to(ROOT)}`"
    for s in SYSTEMS:
        recs = loaded.get(s)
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
            + f" | ${statistics.mean(usd(r) for r in recs):.5f} | {statistics.median(lat):.2f}s"
            + f" | {statistics.mean(r['graph_ms'] for r in recs):.0f} |")
    if partial:
        lines += ["", f"Not every system finished: rows are restricted to the {len(common)} questions all of them answered."]
    lines += ["", "Latency is model time plus graph time as recorded when the call was made (cached reruns "
              f"replay the recorded figures). Cost = tokens x ${IN_USD:.2f} in / ${OUT_USD:.2f} out per million (`.env`), "
              "recomputed from the token counts, so every row and model is priced alike. Official metric = MultiHop-RAG's "
              "`has_intersection` (any shared word), shown for comparability with published numbers."]
    floor = {t: 0 for t in TYPES}
    any_recs = next(iter(rows.values()), [])
    if any_recs:
        yes = statistics.mean(r["gold"].strip().lower() == "yes" for r in any_recs)
        lines += ["", f"Majority-class floor on this sample: answering \"Yes\" to everything scores {pct(yes)} strict."]
    lines += recall_from_answers(rows)
    lines += spread(rows, results, sample)
    return "\n".join(lines)


def usd(r: dict) -> float:
    return (r["tokens_in"] * IN_USD + r["tokens_out"] * OUT_USD) / 1e6


def recall_from_answers(rows: dict) -> list[str]:
    """Evidence recall by type, read from the answer files themselves: no second retrieval pass."""
    out = ["", "Evidence recall on this sample, from the answer files (no LLM involved in the measure):", "",
           "| system | recall | all gold articles found | " + " | ".join(f"all found: {SHORT[t]}" for t in TYPES[:3])
           + " | null refused in code |", "|---|---|---|---|---|---|---|"]
    for s in SYSTEMS:
        recs = rows.get(s)
        if not recs:
            continue
        ev = [r for r in recs if r["evidence_recall"] is not None]
        full = lambda v: pct(statistics.mean(r["evidence_recall"] == 1.0 for r in v)) if v else "–"
        nulls = [r for r in recs if r["question_type"] == "null_query"]
        out.append(f"| {s} | {pct(statistics.mean(r['evidence_recall'] for r in ev))} | {full(ev)} | "
                   + " | ".join(full([r for r in ev if r["question_type"] == t]) for t in TYPES[:3])
                   + f" | {pct(statistics.mean(r['llm_calls'] == 0 for r in nulls)) if nulls else '–'} |")
    return out


def _popw(recs: list[dict], w: dict) -> float:
    by = {t: [r["strict"] for r in recs if r["question_type"] == t] for t in TYPES}
    have = [t for t in TYPES if by[t]]
    return sum(statistics.mean(by[t]) * w[t] for t in have) / sum(w[t] for t in have)


def spread(rows: dict, results: Path, sample: str, reps: int = 2000) -> list[str]:
    """Ranges, not just points: a paired bootstrap of the agent's lead, and live re-asks of the same prompts."""
    import random
    out, w = [], type_weights()
    if "agent" in rows:
        rng = random.Random(0)
        base = {s: {r["qid"]: r for r in v} for s, v in rows.items()}
        qids = {t: sorted(q for q, r in base["agent"].items() if r["question_type"] == t) for t in TYPES}
        for other in (s for s in SYSTEMS if s in rows and s != "agent"):
            diffs = []
            for _ in range(reps):  # resample questions within each type, the way the sample was drawn
                pick = [q for t in TYPES for q in rng.choices(qids[t], k=len(qids[t])) if qids[t]]
                diffs.append(_popw([base["agent"][q] for q in pick], w) - _popw([base[other][q] for q in pick], w))
            diffs.sort()
            point = _popw(rows["agent"], w) - _popw(rows[other], w)
            lo, hi = diffs[int(0.025 * reps)], diffs[int(0.975 * reps) - 1]
            out.append(f"Agent minus {other}, pop-weighted strict: **{100 * point:+.1f} points**, 95% paired bootstrap "
                       f"interval {100 * lo:+.1f} to {100 * hi:+.1f} ({reps:,} resamples within each type).")
    for s in SYSTEMS:
        f = ROOT / "results" / f"repro_{s}_{sample}.json"
        if results == ROOT / "results" and f.exists():
            d = json.loads(f.read_text())
            same = d.get("MATCH", 0) + d.get("CLOSE", 0)
            out.append(f"Live re-ask of {d['n']} {s} prompts (cache bypassed): {same} gave the same answer, "
                       f"{d.get('DIFFERENT', 0)} a different one, {d['correctness_flips']} flipped between right and wrong.")
    return ["", *[f"- {x}" for x in out]] if out else []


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
    if RESULTS == ROOT / "results":  # the same frozen code on other models, each in its own folder
        for extra in sorted(d for d in RESULTS.iterdir() if d.is_dir() and d.name != "runs"):
            if any((extra / f"{s}_{args.sample}.jsonl").exists() for s in SYSTEMS):
                md += f"\n\n#### Same frozen code, second model\n\n" + table(args.sample, extra)
    md += recall_table("full", "all 2,556 questions")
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
