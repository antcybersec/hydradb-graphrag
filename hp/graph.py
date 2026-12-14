"""Build the news graph in HydraDB with SelfGraph.

Per article, two writes:
  1. insert.text(body, source_id=aid, event_time=published_at): SelfGraph extracts entities and relations
     (spaCy tier, no LLM) and stores the text as chunks, with every fact keeping the chunk it came from.
  2. insert.facts: an Article node, its Publisher, PUBLISHED_BY, and MENTIONS edges to the entities step 1
     extracted, all carrying the article's publication time as event_time.

The extraction tier is pinned to spaCy, so a rebuild from a clean clone makes zero model calls.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
from pathlib import Path

from selfgraph import HydraDBStore, SelfGraph

from .corpus import articles

ROOT = Path(__file__).resolve().parent.parent
NAMESPACE = os.environ.get("HP_NAMESPACE", "mhr")
URI = os.environ.get("HYDRADB_URI", "bolt://127.0.0.1:7687")
MENTION_TYPES = {"Person", "Organization", "Product", "Place", "Event"}
BUILD_LOG = ROOT / "data" / "index" / "graph_build.json"


def token() -> str:
    return (ROOT / ".hydradb" / "auth-token").read_text().strip()


def connect(extraction: str | None = "spacy") -> SelfGraph:
    return SelfGraph(HydraDBStore(URI, auth=("neo4j", token())), namespace=NAMESPACE, extraction=extraction)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def publisher_aliases(source: str) -> list[str]:
    """Short names a question might use for a feed title, e.g. 'FOX News - Health' -> 'Fox News'."""
    names = {source}
    head = re.split(r"\s+\|\s+|\s+-\s+|:\s+", source)[0].strip()
    names.add(head)
    for n in list(names):
        if n.lower().startswith("the "):
            names.add(n[4:])
    if head.lower() == "cnbc":
        names.add("CNBC")
    if head.lower().startswith("bbc"):
        names.add("BBC")
    return sorted(n for n in names if len(n) >= 3)


def pub_id(source: str) -> str:
    return f"publisher:{slug(source)}"


async def build(limit: int | None = None) -> dict:
    arts = articles()[:limit] if limit else articles()
    t0 = time.perf_counter()
    stats = {"articles": 0, "entities": 0, "relations": 0, "mentions": 0, "extraction": None}
    async with connect() as g:
        pubs = sorted({a["source"] for a in arts})
        await g.insert.facts({"entities": [
            {"id": pub_id(p), "type": "Publisher", "name": p, "aliases": publisher_aliases(p)} for p in pubs]})
        for a in arts:
            res = await g.insert.text(a["body"], source_id=a["aid"], event_time=a["published_at"],
                                      metadata={"source": a["source"], "title": a["title"], "date": a["date"]})
            stats["extraction"] = res.tiers.get("extraction")
            mentioned = sorted({e.id for e in res.entities if e.type in MENTION_TYPES})
            art_id = f"article:{a['aid']}"
            facts = {
                "entities": [{"id": art_id, "type": "Article", "name": a["aid"],
                              "properties": {"title": a["title"], "date": a["date"], "published_at": a["published_at"],
                                             "category": a["category"], "url": a["url"], "source": a["source"]}}],
                "relations": [{"from_entity": art_id, "type": "PUBLISHED_BY", "to_entity": pub_id(a["source"]),
                               "event_time": a["published_at"]}]
                + [{"from_entity": art_id, "type": "MENTIONS", "to_entity": eid, "event_time": a["published_at"]}
                   for eid in mentioned],
            }
            await g.insert.facts(facts)
            stats["articles"] += 1
            stats["entities"] += len(res.entities)
            stats["relations"] += len(res.relations)
            stats["mentions"] += len(mentioned)
            if stats["articles"] % 50 == 0:
                print(f"  {stats['articles']}/{len(arts)} articles, {time.perf_counter() - t0:.0f}s", flush=True)
    stats["seconds"] = round(time.perf_counter() - t0, 1)
    stats["llm_calls"] = 0
    BUILD_LOG.parent.mkdir(parents=True, exist_ok=True)
    BUILD_LOG.write_text(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    import sys
    print(asyncio.run(build(int(sys.argv[1]) if len(sys.argv) > 1 else None)))
