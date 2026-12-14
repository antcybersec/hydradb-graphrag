### MultiHop-RAG, `eval` sample — strict accuracy (normalized exact match)

| system | n | comparison | inference | temporal | null | mean | **pop-weighted** | official metric | evidence recall | tokens/q | $/q | latency p50 | graph ms/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rag | 226 | 33.9% | 86.4% | 29.1% | 100.0% | 62.8% | **57.4%** | 63.7% | 61.0% | 3,473 | $0.00123 | 0.95s | 0 |
| agent | 300 | 58.7% | 88.0% | 61.3% | 100.0% | 77.0% | **73.5%** | 78.0% | 80.2% | 3,039 | $0.00109 | 0.99s | 24 |

Latency is model time plus graph time as recorded when the call was made (cached reruns replay the recorded figures). Cost at the rates in `.env`. Official metric = MultiHop-RAG's `has_intersection` (any shared word), shown for comparability with published numbers.

Majority-class floor on this sample: answering "Yes" to everything scores 27.9% strict.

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

