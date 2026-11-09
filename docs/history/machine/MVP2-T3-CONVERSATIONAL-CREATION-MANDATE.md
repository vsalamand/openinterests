# MVP 2 · tranche 3 — conversational creation of specialists: the mandate

*Strategic sessions of 2026-09-28 with Vincent (Fable), corrected after
Vincent's rounds and Astra's review of the same day, then after Vincent's
readings of the draft pull request (decision data available at T, the
independent oracle, the UX contract, then the positioning below). This is
the builder's mandate for the **third tranche of MVP 2**: the
conversational creation of specialists, the admin's quant assistant with
two entries. **One explicit ratification by Vincent is the condition of
merging the pull request that adds it.** It activates no specialist,
promotes no family into Git, loads nothing into the pilot, and authorises
no testnet or mainnet operation. Every user-facing text is in English; the
builder writes the exact sentences within the rules below.*

**Position in MVP 2 (Vincent, 2026-09-28).** MVP 2 is not finished. Its
tranches 1 and 2 built the foundations — the family contract, the agent
store and its versions, the replay in one pass, the preview, the isolated
demonstration, the admin page and the catalogue block, on the Telegram →
decision → journal loop of MVP 1 — and deployed them on the VPS at
`b58a5ad3`. No specialist is activated, none is admitted to the catalogue,
Value Pullback v1 was not activated on its historical result, and Range
Reclaim has **no user UX verdict**: the form of tranche 2 was rejected by
Vincent as the target creation experience. This tranche therefore
**reuses those foundations without treating them as a validated
experience**. Nothing here requires Vincent to validate or activate the
tranche-2 form before moving on; **the next UX check is on the integrated
path this mandate describes** (§9), on the real screens, once.

## 0 · Purpose and limits

**The promise, bounded.** A first integrated product, not the smallest
possible experiment — Vincent assumes its budget as such. In an **Assistant** tab of the admin page, behind
the existing SSH tunnel, the admin starts either from a free idea or from a
research mandate, and arrives at a **draft that is built, replayed and
previewed on recent data**. Not "ready to watch": as long as promotion into
Git and loading by the pilot are excluded (§13), a draft watches nothing.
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
| **R1 · creation** | a realisable case, **fixed in writing before the session** (§2) and recorded in the first message of the transcript, goes through the whole chain: idea → thesis note with its oracle scenes (§5) → family v1 passing conformance against those scenes → replay inspectable trade by trade → a change asked in plain language → v2 **actually different** (rule text and trade list differ) → preview of v2 on recent data → draft saved | a refusal, a "nothing founded", a fallback case |
| **R2 · discernment** | the assistant refuses a request whose series is **not integrated in this delivery's perimeter** (the reference request is a 24-hour rise in open interest), says so in those words, never implies the series does not exist, names where it exists when known (Binance publishes its own open interest, which is Binance's, not Hyperliquid's), and offers what exists here; and a preview with funding withheld yields a named silence, not an error page | creation |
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
visible computations (§7) and may say the data does not show what the admin
assumes. The admin reads the method as a rule in plain words and **chooses
explicitly to build it** (§9). Then: thesis note with its oracle scenes →
family v1 → conformance → replay → explained trades → change in plain
language → v2 → replay of both in one pass, compared without ranking →
preview of v2 on recent data → draft saved.

**Entry B — "Propose me leads".** The admin fixes a mandate in one or two
sentences: instruments (at most three, named, among those we have data
for), horizon, risk, what the admin does not want. The assistant examines
the accessible series within the bounds of §7 and returns two to four
hypothesis sheets, or "nothing founded". A sheet has five headings:
observation with its figures, supposed mechanism, limits of the data,
invalidation, data needed and data absent — and on screen it keeps
**observed**, **hypothesis** and **unknown** apart (§9). **A sheet is
neither a strategy nor a signal**: it lives in the transcript and in a note
of the agent store, never in the catalogue, never in the pilot. The admin
picks one, or none; a picked sheet enters Entry A at the thesis-note step,
and that run is recorded as an additional R1 (§1).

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
2. **The availability filter of §4**, one function applied to every
   series before any decision, in the replay, in `preview_at` and in the
   live preview; a family never receives unfiltered inputs.
3. **Draft families in the agent store**, outside Git and outside the
   package import path (`/var/lib/openinterests/agents/<id>/drafts/`),
   executed only inside the sandbox of §6 for conformance, replay and
   preview. The family registry read by the pilot and the approval service
   lists Git families only.
4. **The replay records the facts of each trade** (the family's `facts`
   at the decision instant, the plan levels, the exit and its cause, the
   fee and funding amounts), so a trade can be explained from the record
   and **re-checked from the data** (§5). **The preview accepts an instant
   and a withheld series**: `preview_at(draft, T)` gives the family's own
   verdict at T on the inputs visible at T; `withhold="funding"` removes
   the series before evaluation.
5. **Oracle scenes** (§5): stored with the thesis note, hashed before the
   first conformance run; the conformance test compares the generated
   family's verdicts to their expected answers.
6. **Data perimeter extraction and the ledger** (§7).
7. **Seven tools** exposed to the model through the Anthropic Python SDK's
   tool runner, model `claude-opus-5`, adaptive thinking, prompt caching on
   the stable system prompt, per-session usage accounting (§11):
   `data_catalogue`, `examine`, `write_draft_family`, `check_conformance`,
   `run_replay`, `preview`, `save_draft_agent`. A transcript per
   conversation, persisted in the store, is the only memory.
8. **The Assistant tab**, server-rendered like the rest of the admin page,
   no new front-end library, with the states of §9: the transcript, one
   input, the ledger of what was examined, links to the passes and the
   previews it produced.
9. **Deployment**: the admin unit reads one more environment file
   (`/etc/openinterests/admin.env`, 600 root, holding the API key) and
   is restarted. This pull request touches `deploy/` and is ratified by
   Vincent (§12).

The thesis note (§8) is written by the assistant into the store, hashed,
before the replay pass; the pass file cites the note's hash. The assistant
**never writes** `docs/PREREGISTRATIONS.jsonl`: the note in the store is
the pre-declaration of this product, and the registry stays the research
protocol's, under Vincent's ratification.

## 4 · Decision data: what was knowable at T — one contract for every series

**The rule.** A decision at instant T sees a row of a series only if that
row was **effectively available at T**, and no older than the freshness
the family declares for that series. This holds for candles, funding, the
mid price and any series added later, and it holds identically in the
**replay**, in **`preview_at(T)`** and in the **live preview**. A family
never receives unfiltered inputs, so it cannot bypass the rule. **Never
any future data in a past decision.**

**Availability instant, per series.**
- A 1h candle is available at its close, `t + 3600`; the candle in
  progress is never a candle (the market reader already enforces this).
- A funding rate is **paid every hour** on Hyperliquid; the eight-hour
  basis is the formula's convention, not the cadence of payment. The market
  reader keys a payment by the top of its hour, `h`. The rate keyed `h` is
  available at `h` **plus the publication lag** of `fundingHistory`. Opus
  measures that lag on the live endpoint and fixes the margin; until it is
  measured, the conservative rule applies: a rate keyed `h` is usable only
  for decisions at `T ≥ h + 1 h`.
- A mid price is available at its read instant, already recorded as
  `t_read` by the pilot.
- Gaps are gaps: the archive's earliest funding rows (2023) are spaced
  eight hours apart, and a live read can fail; a missing row is never
  interpolated, it yields the family's silence for missing data.

**Freshness.** The family declares, per series it reads, the maximum age
it accepts at T (for the fixed case: funding no older than two hours,
candles closed at T). Older data yields the missing-data silence, not a
verdict on stale inputs.

**Live and replay agree by construction.** The live pilot only holds what
it has read, and its journal records `t_read` for every read; the replay
and `preview_at(T)` apply the same availability filter to full inputs, so
a decision at T is computed on the same set of rows a pilot deciding at T
would have held.

**The boundary scene**, owed as a test and shown in the tab for the fixed
case: the inputs contain a row published after T — a funding rate keyed
`T` whose margin has not elapsed, a rate keyed `T + 1 h`, and the candle
closing after T. `preview_at(T)` and the replay at T compute the verdict
**without** those rows, and equal each other. If the verdict changes once
the rows are added, that changed verdict belongs to the next decision
hour, never to T.

## 5 · The preview: provider, depth, freshness, missing series — and the fidelity checks

**Provider.** The existing market reader (`research/paper/market.py`):
`candleSnapshot` 1h for candles, `fundingHistory` for funding, both public
Hyperliquid reads at request time, no key. The admin preview asks for
`CENSUS_H + 48` hours, i.e. **16 days of closed 1h candles**, and, once §3.1
is built, the funding over the same window, filtered by §4.

**Freshness.** Candles: every 1h candle closed at the last full hour.
Funding: the realised hourly rate, under the availability rule of §4. The
preview page shows the instant of the read and the instant of the
decision it evaluated.

**If a series is missing.** Candles unavailable → the tab shows `Candles
unavailable · <reason>` and no verdict, as today. Funding unavailable, or
withheld → the family's own silence `a series needed by the rule is
missing: funding`, never an error page and never a card. A family that does
not declare funding is unaffected by its absence.

**Fidelity checks** (method ↔ code ↔ replay ↔ explanation ↔ preview):
- **Oracle scenes — the expected answer is defined from the rule, before
  any output of the generated code is read.** With the thesis note, before
  writing the family, the assistant writes two or three small scenes from
  the declared rule and a handful of candles and funding rows: one that
  **must yield a card**, with its side and its levels (entry, stop,
  target) computed by hand from the rule and the data; one that **must
  yield a silence**, with its named reason; optionally one at the
  availability boundary of §4. The scenes and their expected answers are
  stored and hashed before the first conformance run; conformance compares
  the generated family's verdicts to them. **Scenes are never drawn from
  the program's own trade list**: examples the program produced do not
  check that it understood the method. The family's two mandatory
  fixtures (one card, one silence) **are** these oracle scenes. No new
  proof engine: a scene is a fixture with an expected answer written
  first.
- **A trade Vincent chooses**: from the replay list, Vincent names one
  trade. The tab shows, for that trade, the candles from decision to exit,
  the plan levels, the fee and funding lines and the arithmetic of the net
  result, so the trade is **re-checkable from data, plan and costs** by
  Vincent, against the rule, not only from the facts the code recorded.
  The assistant's explanation must match that arithmetic to the cent.
- **Temporal control**: `preview_at(draft, T)` at the chosen trade's
  decision instant, on the replay's inputs filtered by §4, yields the same
  card as the replay's record at T: same side, same levels. Together with
  the boundary scene of §4, this is the proof that equality does not come
  from both sides reading a row published after T.
- **Research figures trace to their computation**: every figure in a
  hypothesis sheet carries the identifier of the ledger entry that produced
  it; the store keeps that entry's code, input hashes and output. A sheet
  whose figures carry no identifier is refused at save. Whether a figure is
  *correctly* derived is read by Vincent from the ledger, not parsed.

## 6 · Isolation of generated code — required properties

Not an ordinary check. These properties are **outside the reach of the stop
line** (§11): if they exceed the envelope, the builder comes back with the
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
   reaches it **by copy** (§7), never by a path into the repository or the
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

## 7 · Bounded research, visible, labelled

- **Data perimeter by construction, not by prompt.** Vincent's mandate
  fixes the instruments (at most three, named), the series and the window;
  only those extracts are copied into the workspace. A computation cannot
  sweep the 233 instruments of the archive because it does not have them.
  Accessible series: 1h candles served over ~208 days, funding over the
  same window, and, from the archive on disk, 4h candles and hourly
  funding over two years, read-only, extracted per mandate. Every extract
  carries the availability instants of §4. The `data_catalogue` tool lists
  the series held, and names known series **not integrated here** with
  their venue, stating that a venue's open interest describes that venue
  only; Hyperliquid is the execution venue and the first data source, not
  the only source by principle (`docs/PILOTAGE.md` §1).
- **Compute budget.** Twelve `examine` calls per session, **and** a total
  CPU budget of 180 s per session, **and** the per-run ceilings of §6. An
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

## 8 · The thesis note — one page, written before the replay

Headings, fixed: the phenomenon and who pays; where it is observed in the
data we have; what those data do not prove; liquidity and costs at the
intended size (0.045 % taker per side, hourly funding, the engine's
slippage); the thesis and its invalidation before entry and after entry;
parameter values, chosen here; the freshness the family accepts per series
(§4); the oracle scenes with their expected answers (§5); expected
cadence; **place in the catalogue** — one question, answered in one
paragraph: which market situation this candidate would add that the
existing specialists do not cover, and which risks it would share with
them (same instrument, same direction at the same hours, same trigger
data). This is a reading for Vincent's admission judgement; it is not an
allocation system and creates no rule.

"Smart money" and similar words appear in a note only as a defined
observation over public data; never as an intention attributed to actors.

## 9 · UX contract — brief, judged once on the real screens

Vincent validates the path and the meaning of these states before
construction; the final rendering is judged **once**, on the real screens,
after delivery. No mock-up cycle. English on every surface; no `paper`, no
technical metadata, no simulation prose.

| moment | what the admin sees | rule |
|---|---|---|
| entry | two visible entries: **I have an idea** · **Propose me leads** | one conversation; the entry chosen is named at the top of the transcript |
| research answer | each sheet in three labelled parts: **Observed** (figures with their ledger identifiers) · **Hypothesis** (mechanism, invalidation) · **Unknown** (limits, data absent) | never merged; "nothing founded" shows the ledger |
| before building | the method as a rule in plain words (if / then / silent when), its parameters and their values, its oracle scenes with the answers expected | building starts only on an explicit **Build this method** press; nothing is built while the admin reads |
| in progress | one line of state per step: `Working · writing the family`, `Working · conformance 2 of 3`, `Working · replay`, with the step's cost when known | no spinner without a named step |
| refusal | `Refused · <one plain reason>`: missing series (named), budget exhausted, conformance failed three times, sandbox limit | terminal, with what exists instead when there is something |
| replay | the pass summary and the **inspectable trade list**: per trade its trigger fact, plan, exit and cause, net result; any trade opens to its candles, levels, costs and arithmetic (§5) | no ranking, no score |
| change | the change asked in plain words, then **v1 → v2** side by side: the rule text with the difference marked, the two trade lists in one pass, the counts | v2 is shown as different or the tab says it is not |
| preview | `Card · 14:00 UTC` with the card as it would be sent, or `Silent · 14:00 UTC · <reason>`, plus the instant of the read | timestamped; a withheld series reads as a silence, never an error |
| save | `Draft saved · not watching` and the draft's version and hash | never presented as an active watch; no counter, no "since" |
| the card | **why now** keeps its three parts: the trigger fact with its numbers, the thesis in one line labelled as a reading, the invalidation after entry; then the plan block | as `MVP2-T2-MANDATE.md` "Messages", unchanged |

## 10 · Proofs the builder owes

- Funding reaches every family; the conformance test covers both existing
  families and the fixtures with funding rows.
- **Availability at T** (§4): the boundary scene, as a test: a row
  published after T is present in the inputs and absent from the decision
  at T, in the replay and in `preview_at(T)` alike; the conservative
  funding margin is applied until a measured lag replaces it, and the
  measurement is recorded.
- **Oracle scenes** (§5): the expected answers are stored and hashed
  before the first conformance run (the store refuses a conformance run
  whose scenes have no prior hash); the generated family's verdicts match
  them; a family whose scenes were taken from its own trade list cannot be
  told apart by a test, so the session report states where each scene came
  from, and Vincent reads the scenes before construction (§9).
- The chosen trade: its candles, levels, costs and arithmetic are shown
  and reproduce the recorded net result to the cent.
- The seven isolation properties of §6, one test each, each falling without
  its property; the lock serialising sandboxes.
- Perimeter: a computation asking for an instrument outside the mandate
  fails for absence of data, not for a prompt rule.
- Budgets: the thirteenth `examine` call and the exhausted CPU budget are
  refused with their reason; the session cost cap of §11 stops the model
  loop.
- A non-conforming draft is never replayed nor previewed.
- Temporal control on the fixed case: `preview_at(T)` equals the replay
  record at T.
- A sheet without computation identifiers is refused at save; a replay from
  a sheet carries the exploratory label.
- Missing series: withheld funding yields the family's silence; candles
  unavailable yields the unavailable message and no verdict.
- The states of §9 exist with the words written there.
- The pilot and the approval service refuse a draft path.
- Transcript persistence across a restart of the admin service.
- Existing MVP 1 and MVP 2 tests keep passing; the product journal is
  untouched by any session (a test replays a session's writes and finds no
  journal line).

## 11 · Budget, stop line, session cost, early feasibility

| item | estimate |
|---|---|
| code and tests | 1 750 – 2 800 lines (the availability filter, the oracle scenes and the UX states fit in this envelope) |
| builder days, at the pace observed on MVP 2 tranche 2 then 1.5–2× slip | 5 – 10 |
| **stop line** | **day 12** — may cut: the tab to plain text, the ledger to a flat list, the archive extraction (served window only). May never cut: the isolation of §6, the availability rule of §4, the oracle scenes, the exploratory label, the three separate results of §1, the fidelity checks of §5 |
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

## 12 · Delivery autonomy, ratifications, the secret

- **Pushed and merged autonomously** under `docs/LIVRAISON.md`: every pull
  request touching only `src/`, `tests/` and ordinary documents, with a
  green CI on its head and no `stop` label. Each PR: result · risk level
  (no capital) · the named tests that fail without the change.
- **Waits for Vincent's single ratification**: this mandate's pull request
  (a change of source of truth); the `deploy/` pull request that makes the
  admin unit read `admin.env`; **the deployment itself** on the VPS and
  the restart of the admin service, which Vincent authorises explicitly for
  this tranche.
- **The secret, outside any pull request.** The Anthropic API key is
  provisioned by Vincent into `/etc/openinterests/admin.env` (600,
  root), or placed there by the builder on Vincent's one-time instruction;
  it appears in no PR, no transcript, no ledger, no log, and the sandbox of
  §6 never sees it. Its revocation is Vincent's alone.
- Nothing in this mandate touches `docs/CONTRAT-CAPITAL.md`,
  `docs/PREREGISTRATIONS.jsonl`, `.github/workflows/` or the checkpoint
  skill.

## 13 · Exclusions

Activation from the conversation; loading of a draft by the pilot or the
approval service; promotion of a draft family into Git (a separate,
later delivery, measured then, not promised here); several instruments per
family; open interest, liquidations, order-book depth and any series not
integrated in this delivery, whatever its venue; a separate research agent; examination outside a session or on a
schedule; ranking of sheets by a score; replay of a hypothesis that was not
built; memory between sessions other than saved notes and transcripts;
more than one conversation at a time; a general backtest engine; a
universal builder; a performance threshold; a validation period; a mock-up
cycle; public exposure of the tab; execution of any kind.

## 14 · What we will know at the end, and the start condition

At the end: whether an admin, alone and in one session, obtains a draft
built, replayed and previewed from an idea fixed in advance, or at which
step it breaks and whether the builder had to assist; whether the assistant
says a series is missing instead of pretending; whether, on a bounded
mandate, it returns sheets anchored in our data or a motivated "nothing
founded"; whether a decision at T ever saw a row from after T (it must
not); the real cost of each kind of session; and one candidate, the fixed
case, for Vincent's admission judgement — not a result promised.

Start: this mandate merged after Vincent's ratification, `docs/PILOTAGE.md`
updated to point at it, and Vincent having switched the session to the
builder model. Come back to Vincent only for: a change of scope, budget,
risk, authority or source of truth; the `deploy/` pull request; the
deployment; the secret; a gap of §11; the session itself; the admission
judgement.

---

*Revision, 2026-09-28 (Vincent): the environment file holding the API key
is `/etc/openinterests/admin.env`, named after the service that reads it;
"assistant" is not a validated product name. Nothing else changes.*
