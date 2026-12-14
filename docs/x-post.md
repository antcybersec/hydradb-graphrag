# Short X thread to share the long article. Each post fits in 280 characters (X counts each link as 23).

**1/**
Same graph, two ways to read it.

SelfGraph's generic retrieve() found 50% of the gold evidence on MultiHop-RAG.
An agent that plans the lookup in code found 80%.

Built for the HydraDB "Prove It" hackathon. Numbers below 🧵

**2/**
300 questions, same model, same prompt, strict exact match:

agent 73.5%
vector RAG 59.9%
SelfGraph retrieve() 60.4%

Lead: +13.6 points (95% interval +8.1 to +19.2). It holds on a second model too: +8.6.

**3/**
The plan is code, not a model: which outlets are named, which dates, one typed PUBLISHED_BY lookup each, and only
then vector search inside those articles.

Graph time: 9–24 ms a question. The agent is also the cheapest of the three.

**4/**
If a question cites an outlet that isn't in the corpus, the agent refuses in code with zero model calls.

For a KYC/AML analyst, "no such report, here's the empty lookup" is an audit trail. A fluent answer sourced to a
report that doesn't exist is a finding against you.

**5/**
Published alongside: two failed prompt versions, a leak I found in my setup, and an out-of-memory run.

`make eval` reruns every number with no API key. I checked from a fresh clone: all 1,498 answers identical.

Write-up: [X article link]
Repo: https://github.com/antcybersec/hydradb-graphrag
