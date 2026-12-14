import asyncio, json, sys
from hp.run import make_system
from hp.corpus import sample, articles
URL = {a["aid"]: a for a in articles()}
async def main():
    ag, g = await make_system("agent")
    print("publishers", len(ag.pub_name), "aliases", len(ag.alias_to_pub), "articles", len(ag.article))
    for n in ["CNN", "The Wall Street Journal", "Taylor Swift"]:
        hits = await g.entities.find(n); print("find", n, "->", [(h.entity.id, h.matched) for h in hits][:5])
    qs = [q for q in sample("dev") if q["question_type"] in sys.argv[1:]][:4]
    for q in qs:
        sel = await ag.select(q)
        gold = [(e["source"], str(e["published_at"])[:10]) for e in q["evidence"]]
        print("\nQ", q["query"][:150]); print(" gold", gold)
        print(" plan", [s for s in sel["trace"].steps if s["call"] == "plan"])
        print(" chose", [(URL[a]["source"], URL[a]["date"]) for a in sel["articles"]], "absent", sel["absent"])
    await g.__aexit__(None, None, None)
asyncio.run(main())
