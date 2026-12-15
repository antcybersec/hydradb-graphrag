"""The product: an adverse-media screening desk for a KYC/AML analyst, live on HydraDB.

`make app`. Tab 1 screens a subject straight from the graph (no model): every article that mentions them, by outlet
and date, as the record stood on any day. Tab 2 asks a question with the agent live against HydraDB and shows the
path (plan, graph calls, evidence, facts computed in code, citations), then exports it as a case file.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json

import pandas as pd
import streamlit as st

from hp import graph
from hp.agent import Agent
from hp.corpus import chunks, sample

st.set_page_config(page_title="Adverse-media screening desk", layout="wide")
st.title("Adverse-media screening desk")
st.caption("609 news articles (Sep–Dec 2023) in HydraDB, built by SelfGraph. Every row below is a graph read made "
           "just now; nothing is typed by hand.")


def run(coro):
    return asyncio.run(coro)


async def _screen(name: str):
    g = graph.connect(extraction=None)
    matches = await g.entities.find(name)
    out = []
    for m in matches[:5]:
        e = m.entity
        rows, cursor = [], None
        while True:
            page = await g.relations.list(type="MENTIONS", to_entity=e.id, cursor=cursor, limit=200)
            rows += page.items
            cursor = page.next_cursor
            if not cursor:
                break
        arts = []
        for r in rows:
            a = await g.entities.get(r.from_entity)
            p = a.properties
            arts.append({"date": p["date"], "outlet": p["source"], "title": p["title"], "url": p["url"],
                         "category": p.get("category", ""), "article": r.from_entity})
        co = {}
        for r in rows[:60]:  # associates: who else the same articles name (MENTIONS out of each article)
            page = await g.relations.list(type="MENTIONS", from_entity=r.from_entity, limit=200)
            for x in page.items:
                if x.to_entity != e.id and x.to_entity.split(":")[0] in ("person", "organization"):
                    co[x.to_entity] = co.get(x.to_entity, 0) + 1
        top = sorted(co.items(), key=lambda kv: -kv[1])[:16]
        norm = lambda x: x.lower().replace("’s", "").replace("'s", "").strip()
        names = {k: (await g.entities.get(k)).name for k, _ in top}
        top = [(k, n) for k, n in top if norm(names[k]) not in norm(e.name)]  # the subject's own aliases
        out.append({"id": e.id, "type": e.type, "name": e.name, "score": m.score, "articles": arts,
                    "associates": [{"named alongside": names[k], "id": k, "shared articles": n} for k, n in top]})
    return out


async def _ask(q: dict):
    agent = Agent(graph.connect(extraction=None))
    await agent.setup()
    return await agent.answer(q)


tab1, tab2 = st.tabs(["Screen a subject", "Ask with sources"])

with tab1:
    name = st.text_input("Customer, counterparty or beneficial owner", "Sam Bankman-Fried")
    if name:
        res = run(_screen(name))
        if not res:
            st.success(f"No entity named like “{name}” in the graph: no adverse-media hits in this corpus.")
        for i, e in enumerate(res):
            if not e["articles"]:
                continue
            df = pd.DataFrame(e["articles"]).sort_values("date")
            with st.expander(f"{e['name']} · {e['type']} · match {e['score']:.2f} · {len(df)} articles · "
                             f"{df['outlet'].nunique()} outlets", expanded=(i == 0)):
                lo, hi = dt.date.fromisoformat(df["date"].min()), dt.date.fromisoformat(df["date"].max())
                asof = st.slider("as the record stood on", lo, hi, hi, key=f"asof{i}") if lo < hi else hi
                seen = df[df["date"] <= asof.isoformat()]
                c1, c2 = st.columns([2, 1])
                c1.dataframe(seen[["date", "outlet", "title", "url"]], hide_index=True, width="stretch",
                             column_config={"url": st.column_config.LinkColumn("source")})
                c2.bar_chart(seen.groupby("outlet").size().sort_values(ascending=False), horizontal=True)
                if e["associates"]:
                    st.markdown("**named alongside them** (people and organizations in the same articles; spaCy "
                                "extraction, so a short name like “Ellison” is not yet merged with its full form)")
                    st.dataframe(pd.DataFrame(e["associates"]), hide_index=True, width="stretch")
                st.caption(f"graph reads: entities.find → relations.list(type=MENTIONS, to_entity={e['id']}) → "
                           f"entities.get × {len(df)} → relations.list(type=MENTIONS, from_entity=each article) for associates. "
                           "Dates come from Article nodes, not from a model.")

with tab2:
    qs = {q["qid"]: q for q in sample("eval")}
    qid = st.selectbox("question", list(qs), index=list(qs).index("q0308"),
                       format_func=lambda k: f"{k} · {qs[k]['query'][:120]}")
    q = qs[qid]
    if st.button("Run the agent live", type="primary"):
        st.session_state["case"] = run(_ask(q))
        st.session_state["case_q"] = qid
    out = st.session_state.get("case") if st.session_state.get("case_q") == qid else None
    if out:
        st.markdown(f"### {out['answer']}")
        st.caption(f"gold answer in the benchmark: {q['answer']}")
        st.markdown(f"**why:** {out.get('reasoning', '')}")
        text = {c["cid"]: c for c in chunks()}
        st.markdown("**path**")
        for s in out["trace"]:
            if s.get("call") == "plan":
                st.markdown(f"- plan (code, no model): outlets `{s['publishers']}` · absent `{s['absent']}` · dates `{s['dates']}`")
            elif s.get("call") == "refuse":
                st.markdown(f"- refused in code: {s['reason']} `{s['names']}` · no model call")
            elif "rows" in s:
                st.markdown(f"- graph `{s['call']}` ({', '.join(s.get('args', []))}) → {s['rows']} rows, {s['ms']} ms")
        st.markdown("**evidence the model saw** (cited first)")
        cited = out.get("citations", [])
        for cid in sorted(out.get("selected_chunks", []), key=lambda c: c not in cited):
            c = text[cid]
            with st.expander(("✅ cited · " if cid in cited else "") + f"{cid} · {c.get('source', '')} · "
                             f"{c.get('date', '')} · {c.get('title', '')[:90]}"):
                st.write(c["text"])
        case = {"question": q["query"], "answer": out["answer"], "reasoning": out.get("reasoning"),
                "citations": cited, "path": out["trace"], "evidence": out.get("selected_chunks", []),
                "made_at": dt.datetime.now().isoformat(timespec="seconds")}
        st.download_button("Export case file (JSON audit trail)", json.dumps(case, indent=2, default=str),
                           file_name=f"case-{qid}.json")
