# Submission: HydraDB "Prove It"

**Project:** A graph agent for adverse-media screening, on HydraDB + SelfGraph
**Repo:** https://github.com/antcybersec/hydradb-graphrag
**Industry:** news & intel. Buyer: KYC/AML adverse-media screening teams (`docs/gtm.md`)
**Benchmark:** MultiHop-RAG (609 news articles, 2,556 questions, gold answers and gold evidence)

## The product (`make app`)

A screening desk, live on HydraDB:
- **Screen a subject.** Name → entity → every article that mentions it, by outlet and date, as the record stood on
  any day → the people and organizations named alongside them. Graph reads only, no model, under a second.
- **Ask with sources.** The agent's plan, its graph calls, the evidence, the facts computed in code, the citations,
  and the answer, with a JSON case file to export for the audit trail.

## Result (300-question stratified eval sample, `gemini-3.5-flash-lite` for every system, strict exact match)

| | accuracy (pop-weighted) | evidence recall | $/question | graph time/question |
|---|---|---|---|---|
| vector RAG | 59.9% | 62.3% | $0.00123 | — |
| SelfGraph `retrieve()` | 60.4% | 50.3% | $0.00143 | 16–20 s* |
| **graph agent** | **73.5%** | **80.2%** | **$0.00109** | **9–24 ms** |

- Agent minus vector RAG: **+13.6 points**, 95% paired bootstrap interval +8.1 to +19.2.
- Agent minus SelfGraph `retrieve()`: **+13.1 points**, interval +6.7 to +19.4.
- Same frozen code on a second model (`gemini-3.1-flash-lite`): +8.6 points, interval +3.8 to +13.5.
- Evidence recall on all 2,556 questions, with no LLM involved: 81.0% vs 62.1%.

\*A SelfGraph 0.3.0 entity scan, already fixed upstream (selfgraph#1056). Its recall and accuracy are unaffected.

## What the graph does that a vector index can't

The agent's plan is code, not a model:
1. Match the named outlets against Publisher nodes.
2. Parse the dates in the question.
3. Make one typed `PUBLISHED_BY` lookup per outlet.
4. Only then run vector search, restricted to those articles.
5. Compute publication order in code.
6. Refuse in code, with zero model calls, when the question names an outlet that has no node.

Every graph call is traced by name, and every answer shows its path in the UI (`make ui`).

## Rerun

`make setup && make data && make index && make graph && make eval`. The LLM cache ships with the repo, so no
API key is needed. Verified from a fresh clone with no `.env`: all 1,498 answers were identical field for field.

## Stated up front (README, "The benchmark, and what it does not have")

- MultiHop-RAG has no official test split. We tuned on a seeded 80-question dev slice and report on a disjoint,
  seeded 300-question eval slice, because only a free-tier key was available.
- The official metric (any shared word) is lenient, so the headline is strict exact match. The official metric is
  reported too.
- The refusal rule was tuned on all questions' type labels, eval included. On the eval sample it refuses 1
  answerable question.
- The agent's live re-ask didn't run (free quota). RAG's ran: 37 of 40 identical.
- Failed runs are kept in `results/runs/`.

**OSS contribution:** none submitted. The SelfGraph bottleneck we hit was already fixed upstream.
**Article:** `docs/x-article.md`, to post as an X article.
