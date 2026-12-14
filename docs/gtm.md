# Who pays for this — go-to-market draft

*Draft, 2026-12-13. Our own figures come from `results/` (regenerate with `make report`). Outside figures are
vendor-reported and labelled as such: we found no regulator or peer-reviewed number for adverse-media review.*

## The buyer

**Adverse-media screening teams in KYC/AML compliance** — the analysts at banks, fintechs, payment companies
and crypto exchanges who must check whether a customer, counterparty or beneficial owner has appeared in
negative news, and document why they cleared or escalated them.

- **Role:** KYC / financial-crime analyst; their manager owns the screening budget (Head of Financial Crime
  Compliance, or MLRO in the UK).
- **Budget line:** screening & data subscriptions — already a paid category: Dow Jones Risk & Compliance,
  LexisNexis Nexis Diligence, Refinitiv World-Check, ComplyAdvantage sell adverse-media data and search to
  exactly this team. Their pricing is not public, so we do not quote it.

## What they do today, and what it costs them

An alert fires on a name. The analyst searches news, reads hits, and decides: true match or false positive,
relevant or stale, escalate or clear. Most hits are false positives (same name, different person; old story;
story retracted or superseded). Vendors put the false-positive share of screening alerts at up to 90–95%
([Thomson Reuters](https://legal.thomsonreuters.com/blog/fighting-financial-crime/),
[Dun & Bradstreet](https://www.dnb.com/en-us/resources/compliance-risk/what-are-false-positives-in-kyc-and-aml-compliance-screening.html)).
Reported review time per alert ranges from 5 minutes to hours, with ~20–30 minutes the most common figure, and
$30–70 per alert reviewed ([DataRobot](https://docs.datarobot.com/en/docs/get-started/how-to/biz-accelerators/money-launder.html),
[Sayari](https://sayari.com/wp-content/uploads/2026/05/Sayari_Alert_Adjudication_AMLA_Intelligence_Brief.pdf)).
These are vendor numbers with an interest in looking large; treat them as an order of magnitude. The other cost is
regulatory: a wrong clearance with no audit trail.

## Why a graph changes the decision, not the reading speed

Each of the four MultiHop-RAG question types is a step in that analyst's workflow, and each is something a
vector index structurally cannot do:

| analyst's question | benchmark slice | what the graph does |
|---|---|---|
| "Did *these two sources* both report this?" | comparison | selects articles by publisher (PUBLISHED_BY edges) before any similarity search |
| "Is the same person behind these reports?" | inference | joins articles across publishers through shared entities |
| "Did the story change between October and December?" | temporal | publication order computed in code from article dates, not guessed |
| "Is there actually a CNN report on this?" | null | an exact lookup: no Publisher node, no claim — refuse instead of inventing |

The last row is the one compliance cares about most: **a confident answer from a source that does not exist
is a liability; "insufficient information, here is the empty lookup" is an audit trail.**

## The numbers that make the commercial argument

Same text, same model (`gemini-3.5-flash-lite`), same composer prompt for every system. 300 stratified questions,
weighted back to the full 2,556 mix. Source: `results/report_eval.md`. **Vector RAG is 226/300 until the free
quota resets; the SelfGraph-retrieve baseline's answers are pending. Both are replaced by the generated table.**

| | graph agent | vector RAG | SelfGraph `retrieve()` |
|---|---|---|---|
| strict accuracy, population-weighted | **73.5%** | 57.4% (partial) | pending |
| comparison ("did both sources report it?") | **58.7%** | 33.9% | pending |
| temporal ("did the story change?") | **61.3%** | 29.1% | pending |
| inference ("who is this about?") | 88.0% | 86.4% | pending |
| evidence recall, eval sample (no LLM) | **80.2%** | 62.3% | 50.3% |
| all gold articles found, eval sample | **57.3%** | 32.0% | 20.4% |
| tokens / question | 3,039 | 3,473 | — |
| $ / question | $0.00109 | $0.00123 | — |
| graph time / question | 7 ms | — | 15,400 ms |

What this means for the buyer:

- **The gain is where the analyst's judgement is.** Comparison and temporal questions roughly double. Single-subject
  lookups ("who is this about") are a tie — vector search is fine when the question names its subject.
- **The graph is not the cost.** 7 ms of graph time against ~1 s of model time. The agent is also *cheaper* than RAG
  because it sends fewer, better-chosen tokens.
- **A refusal costs nothing.** 57% of unanswerable questions across all 2,556 (65% on the eval sample) are refused in
  code before any model call, from an empty publisher lookup. False refusals on answerable questions: 5 of 2,255.
- **A graph alone is not enough.** SelfGraph's generic `retrieve()` over the same graph finds *less* of the evidence
  than plain vector search (50.3% vs 62.3%). (Its 15 s/question is a SelfGraph 0.3.0 entity scan, already fixed upstream; the recall gap is not.) The win comes from planning the lookup in code, then
  using the graph for exactly the relations the question names.

## Pricing — an honest answer

- **Per-seat SaaS for screening teams**, priced against analyst hours saved per alert, not against tokens:
  model cost is ~$0.001/question against a vendor-reported $30–70 of analyst time per alert, so margin is not
  the constraint and saving even a few minutes per alert pays for the seat.
- **On-prem / VPC** for banks that cannot send customer names to a shared service.

## The AGPL question, answered rather than hidden

HydraDB is AGPL-3.0. A bank's procurement will ask about copyleft.
1. **Hosted service:** offered as a managed service, AGPL obligations attach to our modifications of HydraDB,
   not to the customer's systems.
2. **Store portability:** the application talks to SelfGraph, not to HydraDB directly. SelfGraph also runs on
   Neo4j, Memgraph, FalkorDB and Kuzu — the same agent can ship on a permissively-licensed or
   customer-licensed store. That is a hedge built into the architecture, not a promise.
3. **Why HydraDB anyway:** object-storage native; the whole 609-article graph is 379 MB on disk, and the node
   runs on a 16 GB Mac mini. Measured after a restart with the full graph on disk: 9 MiB cold, 222 MiB while
   serving the agent's lookups, 1.09 GiB after a single generic SelfGraph `retrieve()` (the 3.9 GiB figure was
   the peak during the build). A bank can run a per-tenant graph on its own S3 without a database cluster, and
   the narrow, typed lookups the agent makes are what keep it small.

## Open questions

- Interview one compliance analyst before submission? Even one quote beats every paragraph above.
- News licensing: adverse-media vendors license their feeds. Our corpus is public news; a product needs a feed
  partner. Position: the reasoning and audit layer on top of a feed the customer already pays for, not a
  competing data vendor.
