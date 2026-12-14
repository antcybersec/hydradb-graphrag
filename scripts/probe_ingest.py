import asyncio, time, pandas as pd
from selfgraph import SelfGraph, HydraDBStore
TOKEN = open(".hydradb/auth-token").read().strip()
async def main():
    c = pd.read_parquet("data/raw/corpus.parquet").head(3)
    async with SelfGraph(HydraDBStore("bolt://127.0.0.1:7687", auth=("neo4j", TOKEN)),
                                 namespace="probe", extraction="spacy") as g:
        for i, r in c.iterrows():
            t = time.perf_counter()
            res = await g.insert.text(r.body, source_id=f"a{i:04d}", event_time=r.published_at.isoformat(),
                                      metadata={"source": r.source, "title": r.title, "category": r.category,
                                                "published_at": r.published_at.isoformat(), "url": r.url})
            print(i, r.source, len(r.body), "ents", len(res.entities), "rels", len(res.relations),
                  res.tiers, f"{time.perf_counter()-t:.2f}s")
            print("  ", [(e.type, e.name) for e in res.entities[:8]])
            print("  ", [(x.from_entity, x.type, x.to_entity) for x in res.relations[:4]])
        rows = await g.run_cypher("MATCH (n:Source) RETURN count(*)", {})
        print(rows.rows)
        rows = await g.run_cypher("MATCH (n:Source) RETURN n.id, n.metadata LIMIT 3", {})
        print(str(rows.rows)[:800])
asyncio.run(main())
