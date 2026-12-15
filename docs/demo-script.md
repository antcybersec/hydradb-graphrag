# Demo video script (~3 minutes)

*Every number on screen comes from `results/`. Before recording, close every terminal and editor that has `.env`
open, and don't `cat .env` on camera. The UI never reads `.env`.*

**Setup:** `make app` (the product, port 8501) and `make ui` (the benchmark viewer, opens on 8502). The sidebar sample is `eval`. Terminal font large. Browser at
100% zoom.

---

### 0:00–0:45 · The product (open `make app`, tab "Screen a subject")

**Screen:** type `Sam Bankman-Fried`.

> "This is a screening desk for a KYC analyst. I type a name. HydraDB finds the person, follows the MENTIONS edges,
> and lists 15 articles from 5 outlets, by date, with links. The slider shows what was on file on any given day.
> Below that, the graph shows who else those articles name: FTX, Caroline Ellison, Alameda Research, Gary Wang, the
> SEC. That's the associate network an analyst checks next, and a vector index can't produce it. No model was
> called; it took under a second."

Switch to tab **Ask with sources**, keep **q0308**, click **Run the agent live**:

> "Ask a question and the agent runs live on the graph. Here's its plan, every graph call with rows and
> milliseconds, the evidence with the cited chunks first, and the answer. Export case file saves the whole path as
> a JSON audit trail for the alert."

### 0:45–1:00 · The claim (switch to `make ui`)

**Screen:** UI title and the "How it scored" chart.

> "RAG finds the passage that looks right. It can't tell you which outlet said it, or when. I built an agent on
> HydraDB and SelfGraph that can, and tested it on MultiHop-RAG: 609 news articles and 300 questions. Same model,
> same prompt, strict exact match. The agent scores 73.5. Vector RAG scores 59.9. SelfGraph's own retriever scores 60.4."

### 0:20–0:40 · Why you can trust the comparison

**Screen:** open the "Full table" expander and scroll to the bootstrap lines.

> "The baselines import the agent's composer prompt, so only the evidence differs. The lead is +13.6 points, and
> the 95% interval is +8 to +19. It holds on a second model too: +8.6 on 3.1-flash-lite."

### 0:40–1:40 · Every answer shows its path (the core of the video)

**Screen:** "Every answer shows its path". Question type **temporal**, question **q0308**: "Did The Guardian's
report on December 12, 2023, contradict the Sporting News report regarding … Manchester United?"

> "Here's a question an analyst would actually ask. Three answers side by side: RAG refused, SelfGraph's retriever
> refused, and the agent says No, which matches the gold answer."

Scroll to **The agent's trace**:

> "This is what the agent did, in order. The plan is code, not a model: it found two publishers and a date. Then one
> typed graph lookup per publisher, PUBLISHED_BY, which returns 29 Guardian articles in milliseconds. It takes
> everything both outlets published on December 12. That's blunt, and it pulls in a Guardian cricket live blog too.
> The model ignores that and cites the Ten Hag piece and the Sporting News Champions League piece. One model call.
> Evidence recall here is 100%. RAG found half of it, and the generic retriever found none."

### 1:40–2:10 · A refusal costs nothing

**Screen:** question type **null**, question **q1046**: "…according to a TechCrunch article … as reported by a Wall
Street Journal article?"

> "This one cites the Wall Street Journal, and the WSJ isn't in the corpus. The agent looks for the publisher,
> finds nothing, and refuses in code, with zero model calls. RAG reaches the same answer only after spending 3,315
> tokens. For a compliance team, 'there is no such report, here's the empty lookup' is an audit trail."

### 2:10–2:30 · Where the time goes

**Screen:** "Where the time goes", then "What the graph holds".

> "The graph costs 9 to 24 milliseconds a question. The model takes about a second. The agent is also the cheapest
> system per question, because it sends fewer, better-chosen tokens. The graph is 55,820 entities, extracted with
> spaCy in 38 minutes with zero LLM calls."

### 2:30–2:50 · Reproduce it

**Screen:** terminal, scrolled to the end of a finished `make eval`. Show the README's "Checked from a clean clone"
paragraph.

> "`make eval` reruns every number. The LLM cache ships with the repo, so it needs no API key. I cloned it fresh
> with no key, rebuilt the graph from scratch, and all 1,498 answers came back identical."

### 2:50–3:00 · Who pays

**Screen:** `docs/gtm.md`, top section.

> "The buyer is adverse-media screening in KYC and AML: analysts who ask 'did these two sources both report this,
> and did the story change?' all day. The failed runs, the caveats and the leak I found in my own setup are all in the
> repo."

---

**Don't say:** "state of the art", "beats GraphRAG" in general (we beat one generic retriever on one config), or
any latency claim for SelfGraph's `retrieve()` (its 16–20 s comes from a 0.3.0 entity scan that's already fixed upstream).
