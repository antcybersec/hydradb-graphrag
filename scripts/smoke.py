"""Day-one gate: one SelfGraph fact round-trips through HydraDB, and a newer fact retires an older one."""

import asyncio
import os
import time

from selfgraph import SelfGraph

TOKEN = open(".hydradb/auth-token").read().strip()


async def main() -> None:
    t0 = time.perf_counter()
    async with SelfGraph.connect(store="hydradb", uri="bolt://127.0.0.1:7687", auth=("neo4j", TOKEN), namespace="smoke") as g:
        await g.insert.facts(
            {
                "entities": [
                    {"type": "Person", "name": "Ann"},
                    {"type": "Company", "name": "Acme"},
                    {"type": "Company", "name": "Globex"},
                ],
                "relations": [
                    {"from_entity": "person:ann", "type": "WORKS_AT", "to_entity": "company:acme",
                     "event_time": "2025-01-01"},
                ],
            }
        )
        await g.insert.facts(
            {"relations": [{"from_entity": "person:ann", "type": "WORKS_AT", "to_entity": "company:globex",
                            "event_time": "2025-06-01"}]},
        )
        ann = await g.entities.get("person:ann")
        print("entity:", ann.id, ann.type)
        now = await g.retrieve("where does Ann work")
        then = await g.retrieve("where does Ann work", as_of="2025-03-01")
        print("NOW :", now.context[:300].replace("\n", " | "))
        print("THEN:", then.context[:300].replace("\n", " | "))
    print(f"ok in {time.perf_counter() - t0:.1f}s")


asyncio.run(main())
