# v2 — relaxed refusal (kept)

Dev slice. Agent 83.6% vs RAG 59.6% population-weighted strict accuracy.

What was wrong: the v2 prompt line about "consistent / changed" questions made the model answer yes/no
questions with the word "consistent" or "inconsistent" (4 of the agent's 7 temporal misses). Changed for v3:
yes/no questions are answered Yes/No; only a question offering alternatives gets one of them. Shared prompt,
so RAG gets the fix too. After v3 the composer is frozen and the eval sample is run once.
