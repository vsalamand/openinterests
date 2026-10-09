# Strategy activation — recommendations on Mainnet (draft mandate)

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
- No change to Momentum Breakout Swing's detection or rules in service.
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
and dated at the close (the reference amount, or the account value once the capital mandate
#810 switches it): an unreadable base gives no recommendation, never a default. The risk per
plan, the stop distance and the exposure thresholds are shown against the limits the trader
applies today; a recommendation beyond them is issued and says so (« Above 1 % »), never
silently resized.

### 2.3 · The recommendation

A record of its own, `strategy-recommendation/1`, in `<root>/recommendations/`:
`strategy {id, name, version, sha256}`, `instrument`, `direction`,
`entry {reference_price, worst_entry, how}`, `stop`, `target {price, kind}`, `valid_until`,
`risk {per_plan, base, base_read_at, size, loss}`, the verdicts that selected it (each
criterion's value and instant), `issued_at`, `close`, `status`, `events`. Shown on the
Screener under the strategy's name and in Telegram — the same card design as today's
plans, with no order button. Longs and shorts alike: a recommendation is not an order.

**Momentum's own plans** keep their engine and their Testnet circuit. Adding the same
identity to them touches `record.py` and `telegram.py`, pinned by the Testnet GO: a
separate decision (§6), outside these lots.

## 3 · Lots, in order

| Lot | Content | Level (`LIVRAISON.md`) |
|---|---|---|
| 1 | Activation register, `store.RUNNING` read from it, Momentum's entry; the Builder's Inactive / Active control (confirmed, written, refused on a draft) | without capital |
| 2 | The document engine at each 4h close (shared Mainnet reads, evaluate, compose, one per signal) with its data, cadence and capital controls, writing recommendations | without capital |
| 3 | Recommendation surfaces: Screener rows and page by strategy name; the Telegram card, no order button | without capital |
| 4 | Deactivation end to end: no new recommendation at the next close, the issued ones followed to their validity | without capital |
| 5 | Checkpoint: one strategy activated by Vincent, its Mainnet recommendations on real closes, then deactivated; real screens | Vincent's act |

Budget: 5 lots, about 8–11 PRs, 1 400–2 000 lines with tests; stop line day 10 — past it,
report the exact head and what is missing, and wait. The engine's systemd unit is a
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
7. **No order path**: a guard test — nothing in the register, the engine or the surfaces
   imports a transport or builds an order; a recommendation renders no Approve/Confirm in
   Telegram or on the web; the Testnet circuit's modules unchanged (`campaign.MODULES`
   digest identical).
8. **Real screens** at 400 and 1 280 px, no sentence of explanation (Vincent, 2026-10-09).

## 5 · Permissions

**Opus may, without coming back**: lots 1–4 under `LIVRAISON.md`; merge them (the
`deploy/` unit ratified by Vincent first); run the engine on this Mac against Mainnet reads;
deploy `main` to the VPS under the standing rule (deploy and check, never activate).

**Opus may not**: activate or deactivate a strategy (Vincent's act, through the control);
touch a module pinned by the Testnet GO; open any order path from a recommendation; change
Momentum's rules or detection; resume Testnet without a new GO; add a data source.

## 6 · Decisions left to Vincent

1. **Ratify this mandate.**
2. **Confirming an activation**: in the Builder only, or confirmed in Telegram as well.
3. **Momentum's own plans**: the identity (version, sha256) added to them — a change to
   modules pinned by the Testnet GO, so its own decision and GO — or left as they are.

**Revision 2026-10-09** (Vincent: « il n'existe pas d'étape d'activation sur Testnet »):
the Off / Testnet / Mainnet selector, the mandatory Testnet validation per version and the
lot connecting an active strategy to Testnet orders are removed; Inactive / Active only;
data, cadence and capital controls stated (§2.2).
