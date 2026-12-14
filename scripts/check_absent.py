"""Precision/recall of the absent-publisher refusal over all 2,556 questions (no DB, no LLM)."""
import collections, sys
from hp.agent import Agent
from hp.corpus import articles, questions
from hp.graph import publisher_aliases, pub_id
a = Agent(None)
for s in {x["source"] for x in articles()}:
    a.pub_name[pub_id(s)] = s
    for al in [s, *publisher_aliases(s)]:
        a.alias_to_pub.setdefault(al.lower(), pub_id(s))
tp = fp = fn = 0; fps = collections.Counter(); fns = []
for q in questions():
    hit = bool(a.absent_outlets(q["query"])); null = q["question_type"] == "null_query"
    tp += hit and null; fp += hit and not null; fn += (not hit) and null
    if hit and not null: fps.update(a.absent_outlets(q["query"]))
    if null and not hit: fns.append(q["query"][:160])
print(f"refuse: tp={tp} fp={fp} fn={fn}  precision={tp/max(tp+fp,1):.3f} recall={tp/(tp+fn):.3f}")
print("false-positive names:", fps.most_common(25))
if "-v" in sys.argv: print("\n".join(fns[:15]))
