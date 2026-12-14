### MultiHop-RAG, `dev` sample — strict accuracy (normalized exact match)

| system | n | comparison | inference | temporal | null | mean | **pop-weighted** | official metric | evidence recall | tokens/q | $/q | latency p50 | graph ms/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rag | 80 | 40.0% | 90.0% | 40.0% | 100.0% | 67.5% | **63.0%** | 67.5% | 60.3% | 3,516 | $0.00101 | 1.28s | 0 |
| agent | 80 | 65.0% | 95.0% | 80.0% | 100.0% | 85.0% | **82.1%** | 85.0% | 83.3% | 3,175 | $0.00092 | 1.28s | 19 |

Latency is model time plus graph time as recorded when the call was made (cached reruns replay the recorded figures). Cost at the rates in `.env`. Official metric = MultiHop-RAG's `has_intersection` (any shared word), shown for comparability with published numbers.

Majority-class floor on this sample: answering "Yes" to everything scores 32.5% strict.

- Agent minus rag, pop-weighted strict: **+19.1 points**, 95% paired bootstrap interval +8.6 to +29.6 (2,000 resamples within each type).

### Evidence recall, all 2,556 questions (no LLM)

| system | n | recall | all gold articles found | all found: comparison | all found: inference | all found: temporal | null refused in code | graph ms/q |
|---|---|---|---|---|---|---|---|---|
| rag | 2556 | 62.1% | 29.7% | 40.1% | 13.5% | 37.0% | 0.0% | 0 |
| agent | 2556 | 81.0% | 57.2% | 75.9% | 32.4% | 64.7% | 56.8% | 8 |


### Evidence recall, the dev sample (no LLM)

| system | n | recall | all gold articles found | all found: comparison | all found: inference | all found: temporal | null refused in code | graph ms/q |
|---|---|---|---|---|---|---|---|---|
| rag | 80 | 60.3% | 28.3% | 40.0% | 15.0% | 30.0% | 0.0% | 0 |
| agent | 80 | 82.2% | 58.3% | 85.0% | 40.0% | 50.0% | 55.0% | 7 |

