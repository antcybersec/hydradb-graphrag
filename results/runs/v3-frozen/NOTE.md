# v3 — frozen for the eval sample

Dev slice: agent 82.1% vs RAG 63.0% population-weighted strict accuracy. v2 -> v3 moved the agent 83.6 -> 82.1;
with 20 questions per type one question is 5 points, so that is inside the noise. v3 is kept because it fixes a
real format bug (yes/no questions answered "consistent"), which raised RAG 59.6 -> 63.0 and agent temporal 65 -> 80.

FROZEN.sha256 holds the hashes of hp/agent.py, hp/compose.py and baselines/systems.py at the moment the eval
sample was first run. No eval answers or evidence were looked at before this point. One exception, found
and disclosed afterwards: the absent-outlet refusal rule was tuned with scripts/check_absent.py, which reads
the type label (null or not) of all 2,556 questions, eval included. On the eval sample it refuses 49 null
questions and 1 answerable one (q1819). See the README's benchmark caveats.

## Model switch for the eval sample (2026-12-13, ~19:15 IST)

The free-tier key allows ~500 requests/day for gemini-3.1-flash-lite; it ran out 59 questions into the agent's
eval run (all tuning on dev used the same bucket). Those 59 answers are kept in gemini-3.1-flash-lite/. The eval
sample is run for ALL THREE systems on gemini-3.5-flash-lite (a separate free bucket), with the frozen code
unchanged. Every system uses the same model, so the comparison stays like-for-like.
