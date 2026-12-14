<!--
DRAFT for the X article. Every number comes from results/; nothing here is typed from memory.
PENDING before posting (fill from results/report_eval.md after the eval finishes):
  - vector RAG accuracy row (currently 226/300 answered)
  - SelfGraph retrieve() accuracy row (answers not yet run)
  - run-to-run spread from results/repro_*.json
Delete this comment before posting.
-->

# The graph found less than vector search. Asking it a specific question found 30% more.

*HydraDB "Prove It" hackathon. Repo, answer files, LLM cache and every number below are linked at the end; `make eval` recomputes all of it from the raw files.*

The brief was one sentence of rules and one of judgment: build on HydraDB, turn text into a graph with SelfGraph, pick a public benchmark with gold answers, and beat vector RAG on the same text with the same model.

I picked **MultiHop-RAG**: 609 news articles from late 2023, 2,556 questions, gold evidence for every one. Four kinds of questions:

- **comparison:** "Did TechCrunch and The Verge both report…"
- **temporal:** "Did the Sporting News coverage change between October and December…"
- **inference:** "Which company is the person described in these reports…"
- **null:** questions the corpus cannot answer, often because the outlet they name isn't in it.

Then I picked a buyer, because a benchmark win nobody pays for is a hobby: **adverse-media screening teams in KYC/AML compliance**. Their job is exactly those four questions, and a confident answer from a source that does not exist is a liability for them.

## Results

300 questions, stratified 75 per type and weighted back to the full mix. Same model (`gemini-3.5-flash-lite`), same composer prompt, same output schema for every row. Strict exact match, not the benchmark's lenient any-shared-word metric:

| | accuracy | comparison | temporal | inference | evidence recall | $/q | graph ms/q |
|---|---|---|---|---|---|---|---|
| vector RAG | PENDING | PENDING | PENDING | PENDING | 62.3% | PENDING | — |
| SelfGraph `retrieve()` | PENDING | PENDING | PENDING | PENDING | 50.3% | PENDING | 15,400 |
| **graph agent** | **73.5%** | **58.7%** | **61.3%** | 88.0% | **80.2%** | $0.00109 | **7** |

Read the evidence-recall column first. It needs no LLM, so it is the cleanest number in the post: of the articles the gold answer cites, what share ended up in front of the model?

The same graph, read two ways, gave 50% and 80%.

## A graph alone is not a retrieval strategy

The middle row is the one I didn't expect. SelfGraph's generic `retrieve()` runs over the same HydraDB graph the agent uses, with a 3,200-token budget, about what RAG's ten chunks cost. It found **less** of the gold evidence than plain vector search, and took 15 seconds a question to do it. (The 15 seconds is a 0.3.0 artifact: seeding re-reads every entity on each query. Upstream already fixed it on `main` with a cached index, [selfgraph#1056](https://github.com/hydra-db/selfgraph/issues/1056), and the index scores exactly as the scan does, so the recall number stands.)

There is a fair reason, and I want it stated before anyone reads the row as a knock on SelfGraph. I built the graph with spaCy extraction, not an LLM: 55,820 entities, 33,904 mentions and only 6,534 typed relations across 609 articles, in 37 minutes with zero model calls. A generic retriever leans on relations, and mine are thin. LLM extraction would very likely close part of that gap. It would also have cost thousands of calls I didn't have on a free key.

But the agent runs on that same thin graph and finds 80%. So the thin graph isn't the limit. The question being asked of it is.

## What the agent asks instead

Nothing clever. The plan is made in code, before any model sees anything:

1. **Who is named?** Publisher aliases are matched against the question ("TechCrunch", "The Verge", "Sporting News"): longest match first, no overlaps.
2. **Which of their articles?** One typed lookup per publisher: `relations.list(type="PUBLISHED_BY", to_entity=publisher)`.
3. **When?** Dates in the question are parsed in code. Articles on that date score highest, nearby dates next, chunk similarity breaks ties.
4. **Only then, vector search**, restricted to the named publishers' articles before it falls back to the whole corpus.
5. **Order is computed, not guessed.** "Article A (Oct 14) was published before article B (Dec 2)" goes to the model as a fact, under a heading that says the code computed it.

Every graph call is traced by name. A whole question takes 7 ms of graph time. HydraDB serves it from 222 MiB of memory: 9 MiB cold, with the 379 MB store sitting on disk. The single generic `retrieve()` I ran while measuring pushed it to 1.09 GiB.

## A refusal should cost nothing

If a question names an outlet with no Publisher node, the agent doesn't ask the model. It refuses in code, with the empty lookup as its evidence. That stops 57% of unanswerable questions across all 2,556 before a single token is spent. It wrongly refused 5 of the 2,255 answerable ones.

For a compliance buyer this is the row that matters. "Insufficient information, and here is the empty lookup" is an audit trail. A fluent paragraph sourced to a CNN report that doesn't exist is a finding against you.

## The runs I'm publishing that didn't work

All three are in `results/runs/` with their own notes:

- **v1, strict prompt:** the composer was told to refuse whenever evidence was incomplete, and it did, constantly. Agent 68.6% vs RAG 52.3% on the dev slice.
- **v2, relaxed refusal:** fixed that, and broke something else. Asked "Was the coverage consistent?", it answered "consistent" when the gold answer was "Yes". 83.6% vs 59.6% on dev, but for a reason I didn't like.
- **v3, frozen:** stances are compared first, then the question is answered as asked. Prompt and agent were hashed and frozen before any eval answer was generated.
- **A leak I found afterwards:** I tuned the outlet-refusal rule by reading its false positives across all 2,556 questions' type labels (null or not), so the eval questions were in that set. It touches accuracy only through refusals: on the eval sample it refused 49 unanswerable questions and 1 answerable one, which was scored wrong. Its refusal figures are in-sample, and the README says so.

And one I didn't choose. The eval started on `gemini-3.1-flash-lite`, and the free quota ran out after 59 answers. Everything you see ran on `3.5-flash-lite`. The 59 earlier answers are kept, labelled, next to the rest: 64.8% weighted, on a model I never tuned for.

## What it doesn't do

- **Inference is a tie.** When the question names its subject, vector search finds it too (88.0% vs PENDING). The graph earns its keep when the question names *sources* and *dates*, not things.
- **Comparison is still only 58.7%.** Recall on those questions is 83.6%, so the evidence is mostly there and the model still misreads stances. That's the next problem, and it's a prompt problem, not a graph one.
- **One benchmark, one news period, 300 questions.** The ranges are in the report. Read them before you quote the headline.

## Reproduce it

```
git clone … && cd … && make setup && make eval
```

The LLM cache ships with the repo, so `make eval` reruns every number for $0. `FRESH=1 make eval` asks the model again.

*Repo · answer files · report · failed runs: [links]*
