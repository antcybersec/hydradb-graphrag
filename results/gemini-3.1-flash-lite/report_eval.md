### MultiHop-RAG, `eval` sample — strict accuracy (normalized exact match) — `results/gemini-3.1-flash-lite`

| system | n | comparison | inference | temporal | null | mean | **pop-weighted** | official metric | evidence recall | tokens/q | $/q | latency p50 | graph ms/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rag | 299 | 40.0% | 82.7% | 45.9% | 96.0% | 66.2% | **61.6%** | 66.2% | 62.5% | 3,491 | $0.00128 | 1.59s | 0 |
| agent | 299 | 53.3% | 82.7% | 62.2% | 100.0% | 74.6% | **70.2%** | 74.9% | 80.1% | 3,052 | $0.00108 | 1.44s | 15 |

Not every system finished: rows are restricted to the 299 questions all of them answered.

Latency is model time plus graph time as recorded when the call was made (cached reruns replay the recorded figures). Cost at the rates in `.env`. Official metric = MultiHop-RAG's `has_intersection` (any shared word), shown for comparability with published numbers.

Majority-class floor on this sample: answering "Yes" to everything scores 28.8% strict.

- Agent minus rag, pop-weighted strict: **+8.6 points**, 95% paired bootstrap interval +3.8 to +13.5 (2,000 resamples within each type).

### Evidence recall, all 2,556 questions (no LLM)

| system | n | recall | all gold articles found | all found: comparison | all found: inference | all found: temporal | null refused in code | graph ms/q |
|---|---|---|---|---|---|---|---|---|
| rag | 2556 | 62.1% | 29.7% | 40.1% | 13.5% | 37.0% | 0.0% | 0 |
| agent | 2556 | 81.0% | 57.2% | 75.9% | 32.4% | 64.7% | 56.8% | 8 |


### Evidence recall, the eval sample (no LLM)

| system | n | recall | all gold articles found | all found: comparison | all found: inference | all found: temporal | null refused in code | graph ms/q |
|---|---|---|---|---|---|---|---|---|
| rag | 300 | 62.3% | 32.0% | 41.3% | 13.3% | 41.3% | 0.0% | 0 |
| graphrag | 300 | 50.3% | 20.4% | 32.0% | 5.3% | 24.0% | 0.0% | 15402 |
| agent | 300 | 80.2% | 57.3% | 69.3% | 33.3% | 69.3% | 65.3% | 7 |

