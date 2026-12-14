### MultiHop-RAG, `eval` sample — strict accuracy (normalized exact match)

| system | n | comparison | inference | temporal | null | mean | **pop-weighted** | official metric | evidence recall | tokens/q | $/q | latency p50 | graph ms/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rag | 300 | 38.7% | 85.3% | 34.7% | 100.0% | 64.7% | **59.9%** | 65.7% | 62.3% | 3,465 | $0.00123 | 0.97s | 0 |
| graphrag | 300 | 45.3% | 80.0% | 36.0% | 97.3% | 64.7% | **60.4%** | 65.3% | 50.3% | 4,054 | $0.00143 | 17.75s | 16146 |
| agent | 300 | 58.7% | 88.0% | 61.3% | 100.0% | 77.0% | **73.5%** | 78.0% | 80.2% | 3,039 | $0.00109 | 0.99s | 24 |

Latency is model time plus graph time as recorded when the call was made (cached reruns replay the recorded figures). Cost = tokens x $0.30 in / $2.50 out per million (`.env`), recomputed from the token counts, so every row and model is priced alike. Official metric = MultiHop-RAG's `has_intersection` (any shared word), shown for comparability with published numbers.

Majority-class floor on this sample: answering "Yes" to everything scores 29.0% strict.

Evidence recall on this sample, from the answer files (no LLM involved in the measure):

| system | recall | all gold articles found | all found: comparison | all found: inference | all found: temporal | null refused in code |
|---|---|---|---|---|---|---|
| rag | 62.3% | 32.0% | 41.3% | 13.3% | 41.3% | 0.0% |
| graphrag | 50.3% | 20.4% | 32.0% | 5.3% | 24.0% | 0.0% |
| agent | 80.2% | 57.3% | 69.3% | 33.3% | 69.3% | 65.3% |

- Agent minus rag, pop-weighted strict: **+13.6 points**, 95% paired bootstrap interval +8.1 to +19.2 (2,000 resamples within each type).
- Agent minus graphrag, pop-weighted strict: **+13.1 points**, 95% paired bootstrap interval +6.7 to +19.4 (2,000 resamples within each type).
- Live re-ask of 40 rag prompts (cache bypassed): 37 gave the same answer, 3 a different one, 1 flipped between right and wrong.

#### Same frozen code, second model

### MultiHop-RAG, `eval` sample — strict accuracy (normalized exact match) — `results/gemini-3.1-flash-lite`

| system | n | comparison | inference | temporal | null | mean | **pop-weighted** | official metric | evidence recall | tokens/q | $/q | latency p50 | graph ms/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rag | 299 | 40.0% | 82.7% | 45.9% | 96.0% | 66.2% | **61.6%** | 66.2% | 62.5% | 3,491 | $0.00129 | 1.59s | 0 |
| agent | 299 | 53.3% | 82.7% | 62.2% | 100.0% | 74.6% | **70.2%** | 74.9% | 80.1% | 3,052 | $0.00113 | 1.44s | 15 |

Not every system finished: rows are restricted to the 299 questions all of them answered.

Latency is model time plus graph time as recorded when the call was made (cached reruns replay the recorded figures). Cost = tokens x $0.30 in / $2.50 out per million (`.env`), recomputed from the token counts, so every row and model is priced alike. Official metric = MultiHop-RAG's `has_intersection` (any shared word), shown for comparability with published numbers.

Majority-class floor on this sample: answering "Yes" to everything scores 28.8% strict.

Evidence recall on this sample, from the answer files (no LLM involved in the measure):

| system | recall | all gold articles found | all found: comparison | all found: inference | all found: temporal | null refused in code |
|---|---|---|---|---|---|---|
| rag | 62.5% | 32.1% | 41.3% | 13.3% | 41.9% | 0.0% |
| agent | 80.1% | 57.1% | 69.3% | 33.3% | 68.9% | 65.3% |

- Agent minus rag, pop-weighted strict: **+8.6 points**, 95% paired bootstrap interval +3.8 to +13.5 (2,000 resamples within each type).

### Evidence recall, all 2,556 questions (no LLM)

| system | n | recall | all gold articles found | all found: comparison | all found: inference | all found: temporal | null refused in code | graph ms/q |
|---|---|---|---|---|---|---|---|---|
| rag | 2556 | 62.1% | 29.7% | 40.1% | 13.5% | 37.0% | 0.0% | 0 |
| agent | 2556 | 81.0% | 57.2% | 75.9% | 32.4% | 64.7% | 56.8% | 8 |

