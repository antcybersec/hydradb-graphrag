# v1 — first dev run (kept on purpose)

Dev slice, 80 questions. Agent 68.6% vs RAG 52.3% population-weighted strict accuracy.

What was wrong, read from every failed answer: the shared composer prompt told the model to answer
"Insufficient information." whenever any fact the question relied on was missing. Multi-clue questions rarely
have every clue in the evidence, so both systems refused answerable questions, including ones where the agent
had retrieved every gold article (evidence recall 1.0). Also, when a question named one publisher and two
dates, the agent took only one article for that publisher.

Changed for v2: the composer refuses only when a named publisher has no evidence block or nothing is about
the main subject (applied to the shared prompt, so RAG gets it too); the agent takes every article of a named
publisher whose date the question names.
