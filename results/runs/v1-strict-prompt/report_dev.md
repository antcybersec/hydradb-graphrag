### MultiHop-RAG, `dev` sample — strict accuracy (normalized exact match)

| system | n | comparison | inference | temporal | null | mean | **pop-weighted** | official metric | tokens/q | $/q | latency p50 | graph ms/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rag | 80 | 40.0% | 60.0% | 35.0% | 100.0% | 58.8% | **52.3%** | 58.8% | 3,369 | $0.00097 | 1.38s | 0 |
| agent | 80 | 60.0% | 65.0% | 70.0% | 100.0% | 73.8% | **68.6%** | 73.8% | 3,010 | $0.00087 | 1.30s | 11 |

Latency is model time plus graph time as recorded when the call was made (cached reruns replay the recorded figures). Cost at the rates in `.env`. Official metric = MultiHop-RAG's `has_intersection` (any shared word), shown for comparability with published numbers.

Majority-class floor on this sample: answering "Yes" to everything scores 32.5% strict.

### Evidence recall, all 2,556 questions (no LLM)

| system | recall | all gold articles found | comparison | inference | temporal | null refused in code | graph ms/q |
|---|---|---|---|---|---|---|---|
| rag | 62.1% | 29.7% | 40.1% | 13.5% | 37.0% | 0.0% | 0 |
| agent | 80.9% | 57.5% | 75.9% | 32.4% | 65.5% | 56.8% | 8 |

