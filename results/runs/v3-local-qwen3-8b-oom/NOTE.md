# v3 on a local model (qwen3:8b via Ollama): stopped, out of memory

Same frozen v3 code, `GEN_MODEL=ollama:qwen3:8b` (`make eval-local`), meant as a third column that needs no API
key. Started 2026-12-14 ~05:50 IST on the 16 GB Mac mini with HydraDB, Docker and a browser also open.

It answered 35 of the agent's 300 eval questions (23 strict-correct; ~20 s per answer), then the model returned a
response cut off after 27 characters (`{"reasoning": "The question`), the JSON failed to parse and the run stopped.
qwen3:8b at an 8K context needs roughly 6–7 GB, and the machine was under memory pressure at the time; we
believe that caused the truncation, but did not prove it.

Dropped rather than retried: the reported eval runs on Gemini, and a 35-question partial is too small to report
as a column. Kept because failed runs are published. `rag_dev.jsonl` is the 3-question smoke test (3/3) that
preceded it. `make eval-local` still works; give it ~7 GB free and ~7 hours.
