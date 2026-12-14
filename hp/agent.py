"""The agent: the graph decides which articles are evidence, code decides everything code can, the model
composes one answer from what was fetched.

Plan, all in code, no model call:
  1. Publishers. Every name in the question is matched against the Publisher nodes and their aliases in
     HydraDB. A name the question uses for a publisher that has no node is recorded as absent.
  2. Dates. Explicit dates in the question are parsed by regex.
  3. Articles. For each named publisher, its articles come from PUBLISHED_BY edges; they are ranked by an
     exact date match first, then by how well their best chunk matches the question. A publisher named k
     times gets its top k articles.
  4. Facts. Publication order between the chosen articles, and any absent publisher, are computed in code
     and handed to the composer as exact facts.
  5. Refusal. If the question relies on a publisher the graph has no node for, the answer is
     "Insufficient information." with no model call: the path shows the lookup that came back empty.

The composer prompt, schema and evidence format are imported from compose.py, the same ones the baselines use.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from .compose import INSUFFICIENT, compose, evidence_block
from .corpus import chunks
from .embed import question_vector, rank
from .trace import Trace

MAX_CHUNKS = 10
PER_ARTICLE = 2

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9
_DATE = re.compile(r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?"
                   r"(?:,?\s+(\d{4}))?", re.I)
# A name used as a news outlet: "<Name> article/report/...", "article(s) by/from/in <Name>", "reported by <Name>".
_CAP = r"((?:The\s+)?[A-Z][\w&'.]*(?:\s+(?:of\s+|for\s+)?[A-Z][\w&'.]*){0,4})"
_OUTLET_BEFORE = re.compile(_CAP + r"(?:'s?)?\s+(?:article|report|piece|story|coverage|analysis|op-ed|forecast|"
                            r"editorial|feature|investigation|review)\b")
_OUTLET_AFTER = re.compile(r"\b(?:article|report|piece|story|coverage|analysis)s?\s+(?:by|from|in|published by)\s+"
                           r"(?:an?\s+|the\s+)?" + _CAP)
_REPORTED_BY = re.compile(r"\b(?:reported|published|according to|as reported by|presented by|by)\s+(?:the\s+)?" + _CAP)
_STOP_HEADS = {"The", "A", "An", "This", "That", "Both", "Another", "Which", "What", "Who", "Did", "Does", "Do",
               "Was", "Is", "Has", "Considering", "Between", "After", "Before", "According", "In", "On"}


def parse_dates(text: str) -> list[date]:
    out = []
    for m in _DATE.finditer(text):
        try:
            out.append(date(int(m.group(3) or 2023), MONTHS[m.group(1).lower()], int(m.group(2))))
        except ValueError:
            continue
    return out


class Agent:
    """Holds the publisher alias table and article catalogue read from HydraDB once at startup."""

    def __init__(self, graph: Any):
        self.g = graph
        self.alias_to_pub: dict[str, str] = {}
        self.pub_name: dict[str, str] = {}
        self.article: dict[str, dict] = {}
        self.boot: Trace | None = None
        by_aid: dict[str, list[int]] = defaultdict(list)
        for i, c in enumerate(chunks()):
            by_aid[c["aid"]].append(i)
        self.chunks_of = dict(by_aid)

    async def _all(self, tr: Trace, name: str, fn, **kw) -> list:
        items, cursor = [], None
        while True:
            page = await tr.call(name, fn, cursor=cursor, limit=500, **kw)
            items += page.items
            cursor = page.next_cursor
            if not cursor:
                return items

    async def setup(self) -> None:
        tr = Trace("__boot__")
        for p in await self._all(tr, "publishers", self.g.entities.list, type="Publisher"):
            self.pub_name[p.id] = p.name
            for a in [p.name, *(p.aliases or [])]:
                self.alias_to_pub.setdefault(a.lower(), p.id)
        for a in await self._all(tr, "article_catalogue", self.g.entities.list, type="Article"):
            self.article[a.name] = dict(a.properties or {}, aid=a.name)
        self.boot = tr

    # ---- plan (code only) ----
    def match_publishers(self, q: str) -> list[tuple[str, int]]:
        """(publisher id, times named) in order of first mention, longest alias first, no overlaps."""
        low = q.lower()
        taken = [False] * len(low)
        hits: dict[str, list[int]] = defaultdict(list)
        for alias in sorted(self.alias_to_pub, key=len, reverse=True):
            for m in re.finditer(r"(?<![\w])" + re.escape(alias) + r"(?![\w])", low):
                if any(taken[m.start():m.end()]):
                    continue
                for i in range(m.start(), m.end()):
                    taken[i] = True
                hits[self.alias_to_pub[alias]].append(m.start())
        return sorted(((pid, len(pos)) for pid, pos in hits.items()), key=lambda x: min(hits[x[0]]))

    def absent_outlets(self, q: str) -> list[str]:
        """Names the question uses as a news outlet that match no Publisher node."""
        found = []
        for rx in (_OUTLET_BEFORE, _OUTLET_AFTER):
            for m in rx.finditer(q):
                name = m.group(1).strip().rstrip(".'")
                words = name.split()
                while words and words[0] in _STOP_HEADS and len(words) > 1 and words[0] != "The":
                    words = words[1:]
                name = " ".join(words)
                name = re.sub(r"'s?$", "", name).strip()
                if not name or name in _STOP_HEADS or len(name) < 3 or name.lower() in MONTHS:
                    continue
                low = name.lower()
                bare = low[4:] if low.startswith("the ") else low
                if low in self.alias_to_pub or bare in self.alias_to_pub:
                    continue
                if any(low in a or a in low for a in self.alias_to_pub if len(a) >= 4):
                    continue
                found.append(name)
        return sorted(set(found))

    async def confirm_absent(self, tr: Trace, names: list[str]) -> list[str]:
        """Drop a name the graph knows as a Person ('Taylor Swift's report' is not an outlet). Being mentioned
        as an Organization does not count: CNN appears in article text, but no article is published by CNN."""
        out = []
        for n in names:
            hits = await tr.call("entity_lookup", self.g.entities.find, n)
            if not any(h.entity.type == "Person" for h in hits):
                out.append(n)
        return out

    # ---- retrieve (graph calls, all traced) ----
    async def articles_by_publisher(self, tr: Trace, pid: str) -> list[str]:
        rels = await self._all(tr, "articles_by_publisher", self.g.relations.list, type="PUBLISHED_BY", to_entity=pid)
        return [r.from_entity.split(":", 1)[1] for r in rels]

    async def select(self, q: dict) -> dict:
        tr = Trace(q["qid"])
        text = q["query"]
        qv = question_vector(q["qid"])
        pubs = self.match_publishers(text)
        absent = await self.confirm_absent(tr, self.absent_outlets(text))
        dates = parse_dates(text)
        tr.note("plan", publishers=[self.pub_name[p] for p, _ in pubs], absent=absent, dates=[str(d) for d in dates])

        chosen: list[str] = []
        pool: list[str] = []  # every article of every named publisher: the graph's restriction on the search
        for pid, times in pubs:
            aids = await self.articles_by_publisher(tr, pid)
            pool += aids
            scored = []
            for aid in aids:
                best = rank(qv, self.chunks_of.get(aid, []), k=1)
                sim = best[0][1] if best else 0.0
                d = date.fromisoformat(self.article.get(aid, {}).get("date", "1900-01-01"))
                exact = any(d == x for x in dates)
                near = any(abs((d - x).days) <= 1 for x in dates)
                scored.append((2.0 * exact + 1.0 * near + sim, aid))
            scored.sort(reverse=True)
            on_date = [aid for s, aid in scored if s >= 2.0][:3]  # every article on a date the question names
            for aid in on_date + [aid for _, aid in scored[:min(times, 3)]]:
                if aid not in chosen:
                    chosen.append(aid)

        picked: list[int] = []
        for aid in chosen:
            for i, _ in rank(qv, self.chunks_of.get(aid, []), k=PER_ARTICLE):
                picked.append(i)
        picked = picked[:MAX_CHUNKS]
        per_article: dict[str, int] = defaultdict(int)
        for i in picked:
            per_article[chunks()[i]["aid"]] += 1

        def fill(candidates: list[tuple[int, float]]) -> None:
            for i, _ in candidates:
                aid = chunks()[i]["aid"]
                if len(picked) >= MAX_CHUNKS:
                    return
                if i not in picked and per_article[aid] < PER_ARTICLE:
                    picked.append(i)
                    per_article[aid] += 1

        if pool:  # rest of the budget: vector ranking restricted to the named publishers' articles
            pool_idx = [i for aid in dict.fromkeys(pool) for i in self.chunks_of.get(aid, [])]
            fill(rank(qv, pool_idx, k=MAX_CHUNKS * 4))
        fill(rank(qv, k=MAX_CHUNKS * 4))  # then, only if still short, the global ranking
        tr.note("selected", articles=chosen, chunks=[chunks()[i]["cid"] for i in picked])

        notes = []
        for aid in chosen:
            a = self.article[aid]
            notes.append(f"Article {aid}: {a['source']}, published {a['date']}, \"{a['title']}\"")
        dated = sorted(((self.article[a]["date"], a) for a in chosen))
        for (d1, a1), (d2, a2) in zip(dated, dated[1:]):
            rel = "the same day as" if d1 == d2 else "before"
            notes.append(f"{a1} ({self.article[a1]['source']}, {d1}) was published {rel} {a2} "
                         f"({self.article[a2]['source']}, {d2}).")
        for name in absent:
            notes.append(f"The corpus has no publisher named \"{name}\" (no matching Publisher node among "
                         f"{len(self.pub_name)}).")
        evidence_articles = sorted({chunks()[i]["aid"] for i in picked})
        return {"trace": tr, "chunks": picked, "articles": evidence_articles, "chosen": chosen, "absent": absent,
                "notes": notes}

    async def answer(self, q: dict) -> dict:
        sel = await self.select(q)
        tr: Trace = sel["trace"]
        if sel["absent"]:
            tr.note("refuse", reason="question relies on a publisher with no node in the graph", names=sel["absent"])
            out = {"answer": INSUFFICIENT, "reasoning": "Refused in code: " + "; ".join(sel["notes"][-len(sel["absent"]):]),
                   "citations": []}
        else:
            ev = [evidence_block(chunks()[i]["cid"], chunks()[i]["source"], chunks()[i]["date"], chunks()[i]["title"],
                                 chunks()[i]["text"]) for i in sel["chunks"]]
            res, usage = compose(q["query"], ev, sel["notes"])
            tr.add_llm(usage, "compose")
            out = res.model_dump()
        return {**out, "selected_chunks": [chunks()[i]["cid"] for i in sel["chunks"]], "trace": tr.steps,
                **tr.summary()}
