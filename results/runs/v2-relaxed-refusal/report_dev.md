### MultiHop-RAG, `dev` sample — strict accuracy (normalized exact match)

| system | n | comparison | inference | temporal | null | mean | **pop-weighted** | official metric | tokens/q | $/q | latency p50 | graph ms/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rag | 80 | 40.0% | 90.0% | 25.0% | 100.0% | 63.7% | **59.6%** | 63.7% | 3,468 | $0.00100 | 1.87s | 0 |
| agent | 80 | 75.0% | 100.0% | 65.0% | 100.0% | 85.0% | **83.6%** | 85.0% | 3,131 | $0.00091 | 1.69s | 11 |

Latency is model time plus graph time as recorded when the call was made (cached reruns replay the recorded figures). Cost at the rates in `.env`. Official metric = MultiHop-RAG's `has_intersection` (any shared word), shown for comparability with published numbers.

Majority-class floor on this sample: answering "Yes" to everything scores 32.5% strict.

### Evidence recall, all 2,556 questions (no LLM)

| system | recall | all gold articles found | comparison | inference | temporal | null refused in code | graph ms/q |
|---|---|---|---|---|---|---|---|
| rag | 62.1% | 29.7% | 40.1% | 13.5% | 37.0% | 0.0% | 0 |
| agent | 80.9% | 57.5% | 75.9% | 32.4% | 65.5% | 56.8% | 8 |

