# Strategy activation — recommendations on Mainnet (mandate, ratified 2026-10-09)

*Draft, 2026-10-09, after Vincent's framing of the same day: « le but du chantier est de
gérer des stratégies qui recommandent des trades sur Mainnet » — revised the same day:
« il n'existe pas d'étape d'activation sur Testnet ». Nothing here is built before Vincent
ratifies it. Authority for delivery: `docs/LIVRAISON.md`; for capital:
`docs/CONTRAT-CAPITAL.md`.*

## 0 · What it is, and what it is not

**The journey.** A strategy saved in the Builder is **Active** or **Inactive** — nothing
else. **Active** means: this saved version judges the markets on Hyperliquid **Mainnet**
data at each close and, for every market that passes, issues a **recommendation** —
direction, entry (reference price and worst allowed entry price), stop, Target, validity,
and risk (the share of the capital base, the size and the loss at the stop). The
recommendation appears on the Screener and in Telegram under the strategy's name.
**Deactivating** stops new recommendations at the next close; those already issued are
followed to their end.

**Every recommendation keeps the identity and the fingerprint of the rules that produced
it**: the strategy's id, name, version and the sha256 of that version's rules. A change of
rules is a new version, never a silent rewrite.

**Not in this mandate.**
- **No Mainnet order is possible.** Recommendation and execution are two separate
  decisions. Telegram and the web can both send orders (Approve, then Confirm) — on the
  Testnet circuit only; a recommendation of an active strategy carries no order button in
  either channel. Opening any Mainnet execution is a capital decision under
  `docs/CONTRAT-CAPITAL.md`, outside this mandate.
- **No Testnet step.** Testnet stays available for technical trials of the software and of
  execution, in a separate circuit (the trader, its campaign GO, its circuit breaker),
  untouched. No filled Testnet trade conditions the activation of a strategy.
- No change to Momentum Breakout Swing's rules: only its detection's obedience to the
  register (§2.1).
- No new data source.

## 1 · What exists today (verified in the code, 2026-10-09)

| Today | Where |
|---|---|
| The detection runs Momentum's own code at each 4h close and reads Mainnet only | `deploy/openinterests-momentum-detect.timer` · `momentum_breakout/detect.py` · `paper/market.py` (`api.hyperliquid.xyz`) |
| No strategy document is read by the detection; « In service » is a constant in code | `strategies/store.py` `RUNNING` |
| A plan records only `specialist` and `version = 3` — no name, no version of the document, no fingerprint | `momentum_breakout/record.py` `FICHE`, `plans._fiche_v3` |
| A plan's decision: Approve then Confirm, in Telegram or on the web; orders on Testnet only, under the campaign GO and the circuit breaker — the separate Testnet circuit | `notify.py`, `approval` service, `web_decide.py`, `trader.py` (`NETWORK = "testnet"`), `campaign.py` |
| Any strategy document can already be evaluated on a reading and its plan computed | `strategies/evaluate.py`, `composer.py`, `preview.readings` (Mainnet, ≤ 10 markets) |
| Versions are stored immutable with their sha256 | `strategies/store.py`, `document.fingerprint` |

**Pinned by the Testnet GO** (`campaign.MODULES`): `testnet.py`, `trader.py`,
`campaign.py`, `intention.py`, `follow.py`, `record.py`, `telegram.py`, `indicators.py`,
plus `machine/l4/*` and its listed modules. No lot of this mandate touches them.

## 2 · The design

### 2.1 · Activation, a record of decisions

An append-only register, `strategies/activations.jsonl`: `{strategy, version, sha256,
event: activate | deactivate, by: "Vincent", via, at}`. The active strategies are read from
it (`store.RUNNING` stops being a constant). **Activation binds a version and its
fingerprint**: editing an active strategy makes a draft, then a new version; the activated
version keeps producing recommendations until Vincent activates the new one. Momentum
Breakout Swing's register starts with its version in service.

**In the Builder**: the state by the name becomes the control — **Inactive / Active** —
confirmed (a sheet, then Confirm) and written to the register. A draft cannot be activated:
Save first.

**Momentum Breakout Swing is a strategy like the others** (Vincent, 2026-10-09): Active or
Inactive by the same control. Its version in service (v6) keeps its own engine — its rules
unchanged — and that engine **obeys the register**: at each close, `detect.py` reads
whether Momentum's v6 is active; inactive, it issues no plan (the scan is still recorded,
its plans' follow continues to their end). Activating another Momentum version runs it on
the document engine like any strategy (the equivalence proof, §4, shows the two agree on
v6). While Momentum is active and a Testnet campaign is open, its plans keep feeding the
separate Testnet circuit as today; deactivated, they stop — no new plan, no new proposal.

**Cadence covered, or refused.** The engine passes at the 4h close (§2.2). An activation is
refused, with its reason, when the version needs a faster clock: a signal-candle entry on
1h, or any active criterion on a window under 4h (15m, 1h) — judged every fourth hour, it
would miss three closes in four. Such a strategy activates once the 1h clock exists (a
later lot), never before.

### 2.1b · Momentum without privilege

Vincent wants to remove Momentum like any strategy without breaking the Builder or the
others' recommendations. The guarantee is **archiving Momentum without affecting the
system**; physically deleting the `momentum_breakout` code is not covered. On `main` today it is privileged in three ways (verified
2026-10-09), each removed:

| Today | Where | After |
|---|---|---|
| Recreated at every editor start | `store.seed` (`scripts/machine/strategy_editor.py`) writes its identity and versions when missing | the store is seeded **once**, its first initialisation recorded; a strategy archived or removed is never written back |
| « In service » by default | `store.RUNNING`, a constant from code | read from the activation register only (§2.1) |
| A source for other strategies | `editor.edit`'s « result » operation takes Momentum's template for a structure plan; `pages` falls back to Momentum when the store is empty | the template a version uses is carried by its own document; no page or operation reads Momentum to build another strategy |

**Removing a strategy** is archiving it — never erasing (Builder v3 decision): deactivated
first (archiving an active strategy stays refused), then out of the list, its versions and
its recommendations or plans kept, readable and followed. Momentum's detection, finding
Momentum inactive or archived, issues nothing.

### 2.2 · The document engine

A detection for active documents, beside Momentum's (which stays its own code): at each
4h close, for each active version, the universe read once (asset contexts, Daily and 4h
candles of the liquid markets — the reads Momentum already makes, shared, never twice),
`evaluate` on every market, `composer.plan` for those selected. One recommendation per
(strategy, market, signal) — never two for the same signal.

**Data controls.** Mainnet only (`api.hyperliquid.xyz`); a read missing, late or stale is
named on the market — **unknown is never a pass**: no recommendation is issued on a criterion
undecidable; the closed candles only, never the forming one; each value carries the instant
of its data (the evaluator's rules, unchanged).

**Cadence controls.** One pass per 4h close, started after the close is served; a close
missed is recorded as missed, never caught up by a burst of late recommendations; a
recommendation expires at its validity; the 1h clock is a later lot. Compute stays light on
the VPS: one pass per close, no backtest.

**Capital controls.** Size and loss computed on the capital base the strategy names, read
and dated at the close: an unreadable base gives no recommendation, never a default. While
that base is the **reference amount** ($500 today, set on 2 Oct), size and loss are shown as
a **dated estimate** — « est. · $500 ref · set 2 Oct » — never as Mainnet capital available;
the account value replaces it only through the capital mandate #810's switch. The risk per
plan, the stop distance and the exposure thresholds are shown against the limits the trader
applies today; a recommendation beyond them is issued and says so (« Above 1 % »), never
silently resized.

### 2.3 · The recommendation

A record of its own, `strategy-recommendation/1`, in `<root>/recommendations/`:
`strategy {id, name, version, sha256}`, `instrument`, `direction`,
`entry {reference_price, worst_entry, how}`, `stop`, `target {price, kind}`, `valid_until`,
`risk {per_plan, base, base_amount, base_set_at, estimate: true|false, size, loss}`, the verdicts that selected it (each
criterion's value and instant), `issued_at`, `close`, `status`, `events`. Shown on the
Screener under the strategy's name and in Telegram — the same card design as today's
plans, with no order button. Longs and shorts alike: a recommendation is not an order.

**Momentum's own plans** keep their engine and their Testnet circuit. Adding the same
identity to them touches `record.py` and `telegram.py`, pinned by the Testnet GO: a
separate decision (§6), outside these lots.

## 3 · Lots, in order

| Lot | Content | Level (`LIVRAISON.md`) |
|---|---|---|
| 1 | Activation register, `store.RUNNING` read from it, Momentum's entry (switchable like any strategy); the Builder's Inactive / Active control (confirmed, written, refused on a draft or an uncovered cadence) | without capital |
| 2 | The document engine at each 4h close (shared Mainnet reads, evaluate, compose, one per signal) with its data, cadence and capital controls, writing recommendations | without capital |
| 3 | Recommendation surfaces: Screener rows and page by strategy name; the Telegram card, no order button | without capital |
| 4 | Deactivation end to end, Momentum included: its detection reads the register (`detect.py`, not pinned) — no new plan or recommendation at the next close, the issued ones followed to their validity | without capital |
| 4b | Momentum without privilege (§2.1b): seeded once, never recreated; « in service » from the register only; no other strategy built from Momentum; archived Momentum issues nothing | without capital |
| 5 | Checkpoint: one strategy activated by Vincent, its Mainnet recommendations on real closes, then deactivated; real screens | Vincent's act |

Budget: 6 lots, about 9–13 PRs, 1 600–2 300 lines with tests; stop line day 11 — past it,
report the exact head and what is missing, and wait. Lot 4b adds about one PR and 200–300
lines: not a material change of the budget. The engine's systemd unit is a
`deploy/` change: ratified by Vincent before merge (`LIVRAISON.md`, « Merger »).

## 4 · Proofs owed

1. **Identity**: every recommendation's `strategy.sha256` equals the fingerprint of the
   activated version; a test edits the strategy after activation and shows the next
   recommendation still carries the activated version until a new activation.
2. **Equivalence**: a document reproducing Momentum v6, run by the document engine on the
   32 recorded detections, selects the same markets and computes the same plans.
3. **Data**: a missing or stale read gives no recommendation and names the market; no
   forming candle read.
4. **Cadence**: one pass per close; a missed close recorded and not caught up; two closes
   with the same signal give one recommendation; a recommendation expires at its validity.
5. **Capital**: an unreadable base gives no recommendation; a risk above the trader's limit
   is issued and says so, size never changed.
6. **Deactivation**: no recommendation at the close after it; the issued ones followed.
7. **No order path** — a message is not an order. Sending a recommendation to Telegram
   (a `sendMessage`, no decision buttons) is the surface and allowed. **Forbidden**, by a
   guard test: any import, from the register, the engine or the surfaces, of an order
   transport (`hl_transport`, `execution`, the trader, `intention`, the approval
   service), any request to Hyperliquid's `/exchange`, any intention written to
   `intentions.jsonl`; a recommendation renders no Approve/Confirm in Telegram or on the
   web; the Testnet circuit's modules unchanged (`campaign.MODULES` digest identical).
8. **Momentum switchable** and **cadence refused**: Momentum deactivated → the next 4h
   close records its scan and issues no plan (on a recorded detection that issued plans);
   reactivated → it issues again; an activation of a version with a 1h signal or a
   criterion under 4h refused with its reason.
9. **Estimate**: with the reference base, every size and loss rendered as « est. » with the
   base and its date.
10. **Real screens** at 400 and 1 280 px, no sentence of explanation (Vincent, 2026-10-09).
11. **Removing Momentum — a local trial** on a copy of the production store, on this Mac:
    deactivate then archive Momentum; restart the editor and the site rendering; run the
    detection and the document engine on a recorded close that gave Momentum plans.
    Pass when: Momentum does not come back (not in the list, not in service, no file
    rewritten by the seed); it issues no plan; another active strategy still issues its
    recommendation; the Builder opens, creates and saves a new strategy with a structure
    plan; Momentum's former plans still render on the Screener and the Journal and their
    follow still runs. The same trial as an automated test on recorded fixtures.

## 5 · Permissions

**Opus may, without coming back**: lots 1–4 and 4b under `LIVRAISON.md`; merge them (the
`deploy/` unit ratified by Vincent first); run the engine on this Mac against Mainnet reads;
deploy `main` to the VPS under the standing rule (deploy and check, never activate).

**On a local copy only** (this Mac, a copy of the production store, never the VPS's), for
proof 11 and the engine's tests: deactivate, activate and archive any strategy, Momentum
included.

**Opus may not**: activate, deactivate or archive a strategy in production (Vincent's act,
through the control);
touch a module pinned by the Testnet GO; open any order path from a recommendation; change
Momentum's rules; resume Testnet without a new GO; add a data source.

## 6 · Decisions — taken by Vincent on 2026-10-09 (« ok go »)

1. **Ratified.**
2. **Activation is confirmed in the Builder only.**
3. **Momentum's future plans carry the same identity of rules** (version, sha256) — in a
   **distinct lot, under its own GO** (it touches modules pinned by the Testnet GO); not
   one of lots 1–4b.
4. **Archiving Momentum without affecting the other strategies is a guarantee to
   demonstrate** by the local trial (proof 11), not a fact already acquired.

**Revision 2026-10-09** (Vincent: « il n'existe pas d'étape d'activation sur Testnet »):
the Off / Testnet / Mainnet selector, the mandatory Testnet validation per version and the
lot connecting an active strategy to Testnet orders are removed; Inactive / Active only;
data, cadence and capital controls stated (§2.2).

**Revision 2026-10-09, b** (ChatGPT's review, a contribution — not Vincent's decision):
Momentum readable, not switchable; activation refused when the signal's cadence is not
covered by the 4h engine; a size on the reference amount shown as a dated estimate; the
« no order » proof separates a Telegram message from an order transport.

**Revision 2026-10-09, c** (Vincent: « Momentum est une stratégie comme les autres. Elle doit
être activable et désactivable comme les autres »): revision b's « readable, not switchable »
is withdrawn; Momentum's detection obeys the register (lot 4).

**Revision 2026-10-09, d** (review forwarded by Vincent: Momentum must be removable like any
strategy): §2.1b and lot 4b remove Momentum's three privileges; proof 11 is the local trial;
budget +1 PR, +200–300 lines.

**Revision 2026-10-09, e** (review forwarded by Vincent): lot 4b in the permissions;
deactivating and archiving allowed on a local copy for the trial, never in production; the
guarantee named « archive Momentum without affecting the system ».
