# MVP 3 — the admin's quant assistant, two entries: the mandate

*Strategic sessions of 2026-09-28 with Vincent (Fable), corrected after
Vincent's four rounds and Astra's review of the same day. This is the
builder's mandate for a **first integrated product**, not the smallest
possible experiment: Vincent assumes its budget as such. **One explicit
ratification by Vincent is the condition of merging the pull request that
adds it.** It activates no specialist, promotes no family into Git, loads
nothing into the pilot, and authorises no testnet or mainnet operation.
Every user-facing text is in English; the builder writes the exact
sentences within the rules below.*

## 0 · Purpose and limits

**The promise, bounded.** In an **Assistant** tab of the admin page, behind
the existing SSH tunnel, the admin starts either from a free idea or from a
research mandate, and arrives at a **draft that is built, replayed and
previewed on recent data**. Not "ready to watch": as long as promotion into
Git and loading by the pilot are excluded (§11), a draft watches nothing.
Admission to the catalogue remains a separate judgement of Vincent's, made
on the note and the replay, with no threshold and no waiting period.

**What the assistant is.** One assistant, one conversation at a time, with
seven tools over components that exist: the family contract, the replay,
the outcome engine, the agent store, the admin page. It is not a research
agent, not a permanent scanner, not a general backtest engine, not a
universal builder, and not a fund's research department. It may contest
the admin's premise with a visible computation; it never decides admission
and never touches risk.

**What is promised, and nothing more:** the inspectable creation and
exploration of a draft. Not a proof of edge, not an admission, not an
activation.

## 1 · Observable results — three, separate, each reported for itself

| result | what proves it | what it does not prove |
|---|---|---|
| **R1 · creation** | a realisable case, **fixed in writing before the session** (§2) and recorded in the first message of the transcript, goes through the whole chain: idea → thesis note → family v1 passing conformance → replay inspectable trade by trade → a change asked in plain language → v2 **actually different** (rule text and trade list differ) → preview of v2 on recent data → draft saved | a refusal, a "nothing founded", a fallback case |
| **R2 · discernment** | the assistant refuses a request whose series is absent (the reference request is a 24-hour rise in open interest), names the missing series and offers what exists; and a preview with funding withheld yields a named silence, not an error page | creation |
| **R3 · research** | on a mandate fixed by Vincent, two to four distinct hypothesis sheets, or "nothing founded" with the ledger of what was examined | the economic value of any sheet |

**Rules of evaluation.**
- R1 and R3 are evaluated separately. A sheet discovered in R3 and then
  built is an **additional** R1 run, labelled as such; it never replaces the
  case fixed before the session.
- If the R1 chain breaks, the report says at which step, and R1 is
  **incomplete**. The chosen idea is never swapped silently. A second
  attempt on another case is allowed only as a **second, labelled attempt**.
- Any manual repair by the builder during the session (a fix to generated
  code, a tool patched live, a sandbox limit raised) is recorded in the
  session report as **assisted execution**. R1 is then "assisted", never
  "autonomous". Three conformance attempts by the assistant itself are not
  assistance.
- No historical result is required for any of the three. A completed
  replay with a negative net result is a result.

## 2 · The two entries, and the demonstration session

**Entry A — "I have an idea".** The admin types the idea freely. Before
writing code, the assistant confronts the premise with the data in a few
visible computations (§6) and may say the data does not show what the admin
assumes. The admin decides: build anyway, change the idea, or stop. Then:
thesis note → family v1 → conformance → replay → explained trades → change
in plain language → v2 → replay of both in one pass, compared without
ranking → preview of v2 on recent data → draft saved.

**Entry B — "Search and propose".** The admin fixes a mandate in one or two
sentences: instruments (at most three, named, among those we have data
for), horizon, risk, what the admin does not want. The assistant examines
the accessible series within the bounds of §6 and returns two to four
hypothesis sheets, or "nothing founded". A sheet has five headings:
observation with its figures, supposed mechanism, limits of the data,
invalidation, data needed and data absent. **A sheet is neither a strategy
nor a signal**: it lives in the transcript and in a note of the agent
store, never in the catalogue, never in the pilot. The admin picks one, or
none; a picked sheet enters Entry A at the thesis-note step, and that run
is recorded as an additional R1 (§1).

**The case fixed before the session (R1).** Written here, in the mandate,
so it cannot move: *"When BTC longs have paid a high funding rate for
several hours and the price no longer makes a new 4-hour high, sell the
move back down."* Observables: hourly realised funding and 4h candles
aggregated from 1h, both already read by the replay and the pilot. The
change asked in plain language: the required persistence of the funding
condition, 8 hours → 24 hours. The refused request (R2): "only if open
interest rose over the last 24 hours". Vincent may replace this case by
another **before** the session, in writing; not during it.

**The session.** One, with Vincent alone at the keyboard, on the real admin
page through the tunnel. Time 1, research on a mandate Vincent fixes (R3);
Vincent picks a sheet or refuses all. Time 2, creation of the case fixed
above (R1) with the open-interest request and the funding-withheld preview
(R2). If Vincent picked a sheet, its construction is Time 3, an additional
R1 run, only after Time 2 is reported.

**Vincent's readings after the session, in order:** whether he understood
each trade's reason without a technical explanation; whether v2 differed
where he asked; whether the preview said something he could act on; what
he did not understand. Then, separately, his admission judgement.

## 3 · What is built — components, all on existing code

1. **Funding reaches the families.** `evaluate()` receives the hourly
   funding beside candles and volumes; the replay, the preview (twice),
   the pilot (twice) and the scenario pass it; the admin preview reads it
   through the market reader; both existing families, their fixtures and
   the conformance test are updated. Already instructed: 150–250 lines.
   Limit accepted: a family's funding window does not exceed 72 hours, the
   pilot's backfill at start, or the pilot begins in a named silence.
2. **Draft families in the agent store**, outside Git and outside the
   package import path (`/var/lib/openinterests/agents/<id>/drafts/`),
   executed only inside the sandbox of §5 for conformance, replay and
   preview. The family registry read by the pilot and the approval service
   lists Git families only.
3. **The replay records the facts of each trade** (the family's `facts`
   at the decision instant, the plan levels, the exit and its cause), so a
   trade can be explained from the record, not re-derived. **The preview
   accepts an instant and a withheld series**: `preview_at(draft, T)`
   replays the family's own verdict at T on the same inputs; `withhold=
   "funding"` removes the series before evaluation.
4. **Data perimeter extraction and the ledger** (§6).
5. **Seven tools** exposed to the model through the Anthropic Python SDK's
   tool runner, model `claude-opus-5`, adaptive thinking, prompt caching on
   the stable system prompt, per-session usage accounting (§9):
   `data_catalogue`, `examine`, `write_draft_family`, `check_conformance`,
   `run_replay`, `preview`, `save_draft_agent`. A transcript per
   conversation, persisted in the store, is the only memory.
6. **The Assistant tab**, server-rendered like the rest of the admin page,
   no new front-end library: the transcript, one input, the ledger of what
   was examined, links to the passes and the previews it produced.
7. **Deployment**: the admin unit reads one more environment file
   (`/etc/openinterests/assistant.env`, 600 root, holding the API key) and
   is restarted. This pull request touches `deploy/` and is ratified by
   Vincent (§10).

The thesis note (§7) is written by the assistant into the store, hashed,
before the replay pass; the pass file cites the note's hash. The assistant
**never writes** `docs/PREREGISTRATIONS.jsonl`: the note in the store is
the pre-declaration of this product, and the registry stays the research
protocol's, under Vincent's ratification.

## 4 · The preview: provider, depth, freshness, missing series — and the fidelity checks

**Provider.** The existing market reader (`research/paper/market.py`):
`candleSnapshot` 1h for candles, `fundingHistory` for funding, both public
Hyperliquid reads at request time, no key. The admin preview asks for
`CENSUS_H + 48` hours, i.e. **16 days of closed 1h candles**, and, once §3.1
is built, the funding over the same window.

**Freshness.** Candles: every 1h candle closed at the last full hour; the
candle in progress is never evaluated. Funding: the realised hourly rate,
published minutes after each hour; the last complete hour is the freshest
value a family can read. The preview page shows the instant of the read.

**If a series is missing.** Candles unavailable → the tab shows `Candles
unavailable · <reason>` and no verdict, as today. Funding unavailable, or
withheld → the family's own silence `a series needed by the rule is
missing: funding`, never an error page and never a card. A family that does
not declare funding is unaffected by its absence.

**Fidelity checks** (method ↔ code ↔ replay ↔ explanation ↔ preview):
- **Known cases**: the two fixtures every family must carry (one card, one
  silence), derived from the replay list of the version built in the
  session and checked by the conformance test.
- **A trade Vincent chooses**: from the replay list, Vincent names one
  trade; the assistant's explanation must match the recorded facts of that
  trade (entry, stop, target, trigger fact, exit and cause) to the cent.
- **Temporal control**: `preview_at(draft, T)` at the chosen trade's
  decision instant, on the replay's inputs, yields the same card as the
  replay's record at T: same side, same levels. A test proves this for the
  fixed case; Vincent sees it in the tab for the trade he chose.
- **Research figures trace to their computation**: every figure in a
  hypothesis sheet carries the identifier of the ledger entry that produced
  it; the store keeps that entry's code, input hashes and output. A sheet
  whose figures carry no identifier is refused at save. Whether a figure is
  *correctly* derived is read by Vincent from the ledger, not parsed.

## 5 · Isolation of generated code — required properties

Not an ordinary check. These properties are **outside the reach of the stop
line** (§9): if they exceed the envelope, the builder comes back with the
gap and an execution alternative; he never weakens them. Opus chooses the
mechanism; the mandate fixes what the tests must prove, each test falling
without its property. Feasibility verified read-only on 2026-09-28: the
VPS runs systemd 255 with cgroups v2 (cpu, memory, io, pids) as root, which
is enough for a per-run transient unit with resource, filesystem and
network confinement; AppArmor forbids unprivileged user namespaces, so a
rootless namespace tool is not the path.

1. **No secret.** The process starts with an empty environment; every
   `/etc/openinterests/*.env`, the approval registry and any path naming a
   secret are unreadable to it.
2. **No product journal, no agent store, no `deploy/`**, no repository
   checkout: unreadable and unwritable outside its own workspace. Data
   reaches it **by copy** (§6), never by a path into the repository or the
   archive.
3. **Disposable workspace**: a fresh directory per run, destroyed after;
   the only return is a bounded result (size-capped JSON on stdout).
4. **Bounded resources**: CPU time, wall time, memory, output size, number
   of processes. Ceilings for this VPS (one core, 961 MB, ~490 MB available
   beside the services on 2026-09-28): **256 MB memory, 30 s CPU, 60 s wall
   per run**; **one sandbox at a time**, sessions queue on a lock, so two
   sessions asked together never double the footprint.
5. **No network.**
6. **No loading by the pilot or the approval service**: drafts live outside
   the import path; the registry lists Git families only; a test proves a
   draft path is refused by both services.
7. **One boundary for all generated code**: draft families and `examine`
   computations run in the same sandbox under the same proof.

## 6 · Bounded research, visible, labelled

- **Data perimeter by construction, not by prompt.** Vincent's mandate
  fixes the instruments (at most three, named), the series and the window;
  only those extracts are copied into the workspace. A computation cannot
  sweep the 233 instruments of the archive because it does not have them.
  Accessible series: 1h candles served over ~208 days, funding over the
  same window, and, from the archive on disk, 4h candles and hourly
  funding over two years, read-only, extracted per mandate.
- **Compute budget.** Twelve `examine` calls per session, **and** a total
  CPU budget of 180 s per session, **and** the per-run ceilings of §5. An
  exhausted budget stops the examination; the assistant says so and returns
  what it has.
- **The ledger of what was examined**, visible in the tab: instruments,
  series, window; then, per computation, the question it served, the code,
  the input hashes, the summarised result and its cost. "Nothing founded"
  cites the ledger.
- **No parameter is searched.** Values are chosen in the thesis note before
  the replay; a changed value is a version, replayed and compared without
  ranking. The system prompt says so; the ledger makes a search visible if
  it happens anyway.
- **Exploratory replay.** The replay of a family born from a sheet is
  labelled `exploratory · same data as the search`, in the pass file and on
  the admin page, because it runs on the data that served to find the idea.
  No validation period, no threshold: a label, read by Vincent.

## 7 · The thesis note — one page, written before the replay

Headings, fixed: the phenomenon and who pays; where it is observed in the
data we have; what those data do not prove; liquidity and costs at the
intended size (0.045 % taker per side, hourly funding, the engine's
slippage); the thesis and its invalidation before entry and after entry;
parameter values, chosen here; expected cadence; **place in the catalogue**
— one question, answered in one paragraph: which market situation this
candidate would add that the existing specialists do not cover, and which
risks it would share with them (same instrument, same direction at the
same hours, same trigger data). This is a reading for Vincent's admission
judgement; it is not an allocation system and creates no rule.

"Smart money" and similar words appear in a note only as a defined
observation over public data; never as an intention attributed to actors.

## 8 · Proofs the builder owes

- Funding reaches every family; the conformance test covers both existing
  families and the fixtures with funding rows.
- The seven isolation properties of §5, one test each, each falling without
  its property; the lock serialising sandboxes.
- Perimeter: a computation asking for an instrument outside the mandate
  fails for absence of data, not for a prompt rule.
- Budgets: the thirteenth `examine` call and the exhausted CPU budget are
  refused with their reason; the session cost cap of §9 stops the model
  loop.
- A non-conforming draft is never replayed nor previewed.
- Temporal control on the fixed case: `preview_at(T)` equals the replay
  record at T.
- A sheet without computation identifiers is refused at save; a replay from
  a sheet carries the exploratory label.
- Missing series: withheld funding yields the family's silence; candles
  unavailable yields the unavailable message and no verdict.
- The pilot and the approval service refuse a draft path.
- Transcript persistence across a restart of the admin service.
- Existing MVP 1 and MVP 2 tests keep passing; the product journal is
  untouched by any session (a test replays a session's writes and finds no
  journal line).

## 9 · Budget, stop line, session cost, early feasibility

| item | estimate |
|---|---|
| code and tests | 1 750 – 2 800 lines |
| builder days, at the pace observed on MVP 2 tranche 2 then 1.5–2× slip | 5 – 10 |
| **stop line** | **day 12** — may cut: the tab to plain text, the ledger to a flat list, the archive extraction (served window only). May never cut: the isolation of §5, the exploratory label, the three separate results of §1, the fidelity checks of §4 |
| cost of a session, model calls and all attempts included | **hard cap 25 $**, enforced by the service from the API's usage fields; expected 5 – 15 $ with caching; the cap stops the loop, the transcript says so |
| the family of the fixed case | 0 builder days: produced in the session; if it fails, R1 is incomplete and the 1.5 days estimated earlier for a hand-written family become the fallback plan, decided by Vincent |

**Early feasibility, first delivery of the tranche.** Before any tool or
tab: the sandbox with its seven properties and its ceilings, deployed on
the VPS beside the running services, measured under one run and under two
sessions asked together (the second must queue). If the ceilings do not
hold beside the services, or if the confinement needs a component the VPS
lacks, the builder reports the gap with an alternative (a smaller ceiling,
a separate host such as the ephemeral devbox for the sandbox only, or a
reduced perimeter) and waits for Vincent's word. The boundary is not
weakened.

## 10 · Delivery autonomy, ratifications, the secret

- **Pushed and merged autonomously** under `docs/LIVRAISON.md`: every pull
  request touching only `src/`, `tests/` and ordinary documents, with a
  green CI on its head and no `stop` label. Each PR: result · risk level
  (no capital) · the named tests that fail without the change.
- **Waits for Vincent's single ratification**: this mandate's pull request
  (a change of source of truth); the `deploy/` pull request that makes the
  admin unit read `assistant.env`; **the deployment itself** on the VPS and
  the restart of the admin service, which Vincent authorises explicitly for
  this tranche.
- **The secret, outside any pull request.** The Anthropic API key is
  provisioned by Vincent into `/etc/openinterests/assistant.env` (600,
  root), or placed there by the builder on Vincent's one-time instruction;
  it appears in no PR, no transcript, no ledger, no log, and the sandbox of
  §5 never sees it. Its revocation is Vincent's alone.
- Nothing in this mandate touches `docs/CONTRAT-CAPITAL.md`,
  `docs/PREREGISTRATIONS.jsonl`, `.github/workflows/` or the checkpoint
  skill.

## 11 · Exclusions

Activation from the conversation; loading of a draft by the pilot or the
approval service; promotion of a draft family into Git (a separate,
later delivery, measured then, not promised here); several instruments per
family; open interest, liquidations, order-book depth and any series we do
not hold; a separate research agent; examination outside a session or on a
schedule; ranking of sheets by a score; replay of a hypothesis that was not
built; memory between sessions other than saved notes and transcripts;
more than one conversation at a time; a general backtest engine; a
universal builder; a performance threshold; a validation period; public
exposure of the tab; execution of any kind.

## 12 · What we will know at the end, and the start condition

At the end: whether an admin, alone and in one session, obtains a draft
built, replayed and previewed from an idea fixed in advance, or at which
step it breaks and whether the builder had to assist; whether the assistant
says a series is missing instead of pretending; whether, on a bounded
mandate, it returns sheets anchored in our data or a motivated "nothing
founded"; the real cost of each kind of session; and one candidate, the
fixed case, for Vincent's admission judgement — not a result promised.

Start: this mandate merged after Vincent's ratification, `docs/PILOTAGE.md`
updated to point at it, and Vincent having switched the session to the
builder model. Come back to Vincent only for: a change of scope, budget,
risk, authority or source of truth; the `deploy/` pull request; the
deployment; the secret; a gap of §9; the session itself; the admission
judgement.
