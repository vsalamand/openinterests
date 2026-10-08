# Strategy Builder v3 — the correction pass (draft mandate)

*Vincent's review of the deployed Strategy Builder v2 (2026-10-08, nineteen
points on real screens, after saving a v5 of Momentum Breakout Swing that is
NOT in service) and ChatGPT's review the same day (GO with conditions for a
correction pass; activation blocked until its effect on plans and positions
is defined), checked point by point against the code on `main` 88b96bb0 (pass 1 merged since, #807, 6268fce8), and
consolidated into one proportionate mandate for Opus. Draft by Fable: the
decisions of §8 are Vincent's; nothing here is ratified. Merging the pull
request that adds this file requires his explicit ratification. Every
user-facing text is in English.*

**Pass 1, done separately (not re-specified here).** Opus is already fixing,
outside this mandate: the 404 on a strategy created but never saved; the
site's script reloading every page every 60 s (the builder scrolling to the
top); the two Preview triggers merged into one; "Set" giving no feedback;
the per-window "Remove" becoming a corner ✕ and "+ Another window" a distinct
"+ Add". This mandate starts from that state.

## 0 · What it is, and what it is not

**The job.** Make the builder say what it does and do what Vincent asked:
free values where the engine already takes them (EMA period, breakout candle
count), criteria phrased as the events they are (Candle, RSI divergence),
values he wants to see (funding per hour and its indicative yearly
equivalent, open-interest change by magnitude), a universe section (all
markets or a list), risk fields that read as information and never as a
limit, one output (a trade plan), an archive, and a plain answer on the page
to "how do I activate or deactivate". Built on the delivered store, document,
evaluator, registry, preview and pages (`docs/machine/STRATEGY-BUILDER-V2-MANDATE.md`,
#792–#804).

**Not in it.** No activation and no deactivation mechanism: today the
version in service is a constant in code (`store.RUNNING`), the detection
reads no document (`tests/test_strategies_guard.py`), so a document-driven
activation is the multi-strategy engine that v2 excluded — it is a separate
mandate once §8.2 is decided. No change to the trader's limits, to any
module the Testnet GO pins (`campaign.MODULES`: testnet, trader, campaign,
intention, follow, record, telegram; `machine/*`) nor to `plans.py`,
`scan.py`, `pivot4h.py`, `risk.py`; no real alert; no new external data
source; no Testnet or Mainnet action.

## 1 · The feedback, checked against the code

| Vincent's point | What the code does today | What this pass does | Kind |
|---|---|---|---|
| Delete a strategy | No operation: `store` has create, edit, discard, save only; `strategies()` lists every `*/strategy.json` | **Archive** (§8.1): a flag in `strategy.json`, the list hides it under "Archived", versions and pages stay readable, old plans keep their `specialist` name; refused for the strategy in service; "Restore" | store + page |
| Activate / deactivate | `store.RUNNING = {momentum: 4}` in code; the page says "Activate · a separate decision, never here"; stopping Momentum's new plans = stopping `openinterests-momentum-detect.timer`, which leaves follow, trader and approval running | Words only: the "⋯" menu explains in two sentences what in service means today and what activating a saved version would require (§8.2); the mechanism is a separate mandate | words |
| EMA: any period, not 21/50/200 | `document.CATALOGUE["m.close_vs_ema"].n ∈ ("21","50","200")` and `_criterion` refuses any other; `indicators.ema_last(cs, n)` takes any `n`; the evaluator keeps `indicators.WINDOW` = 300 candles and already answers "history too short" when `len(cs) < n` | `n` becomes a free integer 2–300 (typed, not chosen); the engine element `daily.close_vs_ema` of the kept versions is untouched | document + page |
| Breakout: choose the candle count | `m.breakout_high` has no count; `indicators.high_before(cs, n)` takes any `n`, `breakout()` hard-codes 20 | a parameter `n` (default 20, free 2–299), read by `high_before`; absent in a saved document = 20, never rewritten | document + evaluator + page |
| OI change is missing | The family "Open interest" exists (`m.oi_change`, windows 1h, 4h, 24h, 72h; 7d and 30d shown unavailable) with **rising / falling only**; the search box matches on label and family, so "OI" finds nothing | magnitude comparisons (`at_least`, `at_most`, `between`, in %) on the ratio the evaluator already computes; search synonyms ("OI", "open interest", "EMA", …) | evaluator + page |
| Funding per hour **and** annualized | The document's unit is the hourly rate (`%/h`, Hyperliquid settles hourly); nothing shows a yearly figure | typed per hour; beside the value and in every preview figure, "≈ x % a year (×8 760, indicative)" — an extrapolation, never a forecast, said as such | words |
| Uncheck vs Remove | Before pass 1, unchecking removed the last occurrence; since pass 1 (#807), unchecking removes every window of the criterion and ✕ removes one | §8.3: either the checkbox goes (a metric reads "+ Add" when absent, its occurrences with ✕ when present), or unchecked = kept but off (optional `enabled` key, skipped by the evaluator, shown "off" in the diff) | page, or document + evaluator |
| Candle criteria not understood | `m.body` = \|close − open\| / range (direction ignored), `m.upper_wick` = (high − max(open, close)) / range, both from the "clean breakout" rule of rules v2; their fail reason reads "breakout not clean" | phrased as events: "Decisive candle: body at least 60 % of its range (up or down)", "Closed near its high: upper wick at most 30 % of its range"; the reason gives the measured share; §8.4 on direction | words |
| RSI divergence not understood | `divergence` = two **consecutive confirmed** pivots of one type at most 60 candles apart, price higher high with a lower RSI 14 high (bearish) or the reverse (bullish); `pivot` 1–5 is the **confirmation width** (a fractal confirmed N candles after), shown as "pivots of 2"; timeframes 1h, 4h, Daily — **no Weekly**; the preview already shows both prices and both RSI values (`story.tell`) | the criterion reads as a sentence ("On the Weekly, the last two confirmed highs: price higher, RSI 14 lower — bearish; a pivot is confirmed 2 candles later"); the width parameter renamed; **1W added** (ISO weeks already built by `evaluate._weeks`; Binance `1w` klines for the CVD) — §8.5 | words + evaluator |
| No hard limit on risk (plans per detection, caps) | The document has no upper bound (`RISK_RANGE`: plans ≥ 1, caps ≥ 0, risk > 0, stop < 100 %); what reads as a limit is the amber "Above what the trader executes today (6 …)" from `limits.EXECUTION`, and the word "Cap" for benchmarks that only alert (`risk.INSTRUMENT_ALERT`, `PORTFOLIO_ALERT`) | §8.6: the amber mark stays for risk per plan and stop (the trader sizes with them) and is reworded as information; for plans per detection and the two caps it becomes a quiet note ("the strategy in service applies 6 today"); "Cap" becomes "Alert" while the mode is alert | words |
| "What it would produce": every plan must propose a trade | Kinds `watch`, `plan:4h-structure-long` (editable), `alert` (never honoured), `plan:daily-breakout-long` (kept-only); a new strategy starts as `watch`; **a trade plan requires the 4h A–B–C criterion** (`document.validate`), because the only template prices its stop under C and its Target above B | the section becomes a statement, not a choice: "Produces a trade plan: stop one step under C, Target the nearest credible level"; Watchlist and Alert leave the choice; a new strategy starts as a plan with the 4h structure criterion; a draft without it is refused to Save with that sentence — §8.7 decides whether a second template is commissioned | words + editor |
| A universe section (all assets or a list) | `selection.universe = {markets: first \| all, notional_24h_floor}`; the builder has **no Universe section** (floor and markets editable only through the old edit page); the evaluator judges the floor only | a **Universe** section: "All Hyperliquid markets" or "Only these markets" (a list of coins, checked against Hyperliquid's names at preview), plus the 24h volume floor; optional `allow` key (absent = all), the evaluator fails a market outside the list; the preview proposes the list as its sample (ten at most, `preview.MAX_INSTRUMENTS`) | document + evaluator + page |

Fingerprints: every new document key is optional and absent by default
(`("added", …)` in `document.SPEC`), read with its default and never
written back, so Momentum v1–v4 and Vincent's v5 keep their sha256 exactly;
the equivalence proof of #765 still holds.

## 2 · Fixed decisions (not reopened here)

1. Three states, never merged; configurable ≠ computed; a preview attached
   to what it simulated; closed candles only; the Screener of the strategies
   in service — all as v2 §2.
2. **Free input is not execution authorization.** A draft takes any
   positive risk value; the trader executes its own constants until a
   separate decision; no order path reads a document (the guard tests stay
   and cover the new keys).
3. **A saved document is never rewritten on read**: a new parameter absent
   from a stored version is read at its default (`n` = 20, `allow` absent =
   all markets, `enabled` absent = on).
4. **The annualized funding is indicative**: hourly rate × 24 × 365, named
   as an extrapolation on every surface that shows it.
5. **Archive never erases**: versions, previews and the plans' origin stay;
   an archived strategy's pages still render at their address.

## 3 · Lots, in order

| Lot | Content | Lines (estimate) |
|---|---|---|
| 1 | Words: Candle criteria as events and their measured reason; divergence as a sentence, width parameter renamed; funding per hour with the yearly equivalent (builder, preview, version page); search synonyms; risk texts (information, "Alert" for alert-mode benchmarks); the activation explanation in the "⋯" menu; the output section as a statement, Watchlist and Alert withdrawn from new strategies, a new strategy starting as a plan with the 4h structure criterion (after §8.3, §8.6, §8.7) | 250–350 |
| 2 | Free values: EMA period typed (2–300); breakout candle count `n`; open-interest change by magnitude; proofs §4.2 | 200–300 |
| 3 | Universe section and `allow` key; the preview's sample from the list | 150–220 |
| 4 | Divergence on 1W (weeks from Daily, Binance 1w deltas), if §8.5 says so | 80–120 |
| 5 | Archive and Restore (store, editor routes, list page, "⋯" menu); the checkbox resolution of §8.3 | 150–220 (+100 for the `enabled` option) |
| 6 | Real screens on Vincent's v5 (§4.5), `docs/PILOTAGE.md` | — |

About 830–1 200 lines, tests included, in 5 to 8 pull requests under the
300-line target (450 hard refusal), measured on the diff. If §8.7 commissions
a second plan template, add 250–400 lines and one lot, after lot 3.

## 4 · Proofs the builder owes — acceptance

1. **Nothing regresses**: the strategy suites green; Momentum v1–v4
   fingerprints unchanged; **v5 read from a read-only copy of the VPS store
   as a fixture, its sha256 unchanged** through every lot; the equivalence
   proof of #765 holds; the guard tests pass and cover the new keys and
   verbs.
2. **Free values proven where they are computed**: the EMA at a period
   outside 21/50/200 (34, on BTC Daily) equals TradingView's `ta.ema` by
   PineTS on the same candles, through the existing harness
   (`tests/test_strategies_timeframes.py`); the breakout at `n` ≠ 20 and the
   open-interest magnitude against hand-derived values on recorded candles
   and captures; a saved criterion without the new parameter reads at the
   default and its fingerprint does not move.
3. **Universe**: a market outside the list fails the universe verdict with
   its reason; an unknown coin is named at preview, never silently dropped;
   a document without `allow` judges every market as before.
4. **Archive**: refused for the strategy in service; an archived strategy
   leaves the list, keeps its versions, its preview and its pages; Restore
   brings it back; the Screener's rows are unchanged (plans name their
   strategy from the fiche, never from the store).
5. **Real screens**: Vincent's v5 opened in the builder, captured at 400 px
   and 1 280 px: the Candle and divergence sentences, the funding value with
   its yearly figure, an EMA at a free period, a breakout count, an
   open-interest magnitude, the Universe section with a list, the risk
   fields with their notes, the output statement, the "⋯" menu with Archive
   and the activation explanation. Deposited in
   `openinterests-reviews/12-strategy-builder-v3/real-screens/`.

## 5 · Budget and cuts

5 to 8 pull requests, 3 to 4 builder days, 1.5× slip admitted, **stop line
day 6**. May cut, in this order: the divergence on 1W; the open-interest
magnitude; the preview's sample from the list. May never cut: the
fingerprints (v1–v5), the guard tests, free input without execution
authorization, archive never erasing, the activation explanation.

External cost: none. Hyperliquid and Binance public reads under the shared
pacer; PineTS on this Mac for the proofs only.

## 6 · Permissions, autonomy, the one checkpoint

**Opus may, without coming back**: choose the implementation; create
branches and push; open and merge pull requests under `docs/LIVRAISON.md`
(result, risk, proof; green CI; no exclusion touched); read the VPS store
read-only by copy; run previews on this Mac; deposit captures in
`openinterests-reviews`; deploy `main` to the VPS after the checkpoint under
the standing rule (Vincent, 2026-09-25: deploy and check, never activate).

**Opus may not**: activate, deactivate or replace a strategy; change
`store.RUNNING`; touch a module that decides an order, the trader's limits
or the detection; send any message; add an external source; update
`VALIDATED.json` for a visible page before Vincent's visual validation;
change the scope, the budget or the authority of this mandate.

**Early escalation** only for: a fingerprint or equivalence failure on v1–v5
that is not a new-code defect; a cross-check that disagrees beyond its
precision after one investigation; a scope or budget change.

**The one checkpoint**: the real-screen session on Vincent's v5 (§4.5),
where he validates the pages and decides deployment. No economic arbitrage
is asked of him in this delivery; the decisions below are taken **before**
lot 1 starts, in one exchange.

## 7 · Known pitfalls, verified in the code on 2026-10-08

- `document.SPEC` refuses unknown fields: every new key goes through
  `("added", …)` or the stored versions stop validating at render
  (`pages.render` calls `doc.check` on each).
- `catalogue.as_builder` maps engine criteria to builder twins; a new
  parameter on a builder metric must keep the twin of `daily.close_above_20d_high`
  reading as `n` = 20.
- `words.AS_ENGINE` routes `m.oi_change` to `ctx.oi_vs_24h` for display: a
  magnitude comparison needs its own `rule()` and `shown()` branch.
- The checkbox's `onchange` and the ✕ both post `remove`; after pass 1 the
  page's wiring changed — read the branch, not this table.
- The preview reads ten instruments at most; a long allow-list is sampled,
  and the page must say so.
- Python on this Mac is 3.9: run the suite with `uv run --python 3.12`.

## 8 · Decisions for Vincent (before lot 1)

1. **Archive, not delete** (recommended): a strategy leaves the list, keeps
   its versions and the origin of its plans, can be restored. Or a true
   delete, refused when any plan names the strategy.
2. **Activation semantics**, to ratify before any mechanism is built —
   recommended (ChatGPT's position, consistent with the services):
   deactivating stops **new** plans; open plans and positions stay managed
   to their end; the Screener keeps them. Activating a saved version is a
   separate mandate (document-driven detection) and stays a decision with a
   checkpoint. This pass only writes it on the page.
3. **Uncheck vs ✕**: (A) the checkbox goes — a criterion is in the strategy
   or not, "+ Add" and ✕ are the only gestures (recommended, simplest); or
   (B) unchecked = kept but off, settings preserved, shown "off".
4. **Candle direction**: "Decisive candle" counts the body up or down, as
   the engine does today; keep it, or add a direction ("a green candle")
   — a small evaluator change.
5. **Divergence**: confirm the definition in force (two consecutive confirmed
   pivots of one type, at most 60 candles apart, confirmation width N) and
   whether the Weekly is wanted now (lot 4).
6. **Risk notes**: keep the amber information for risk per plan and stop
   (the trader sizes with them) and a quiet note for plans per detection and
   the two alert benchmarks (recommended); or no note at all.
7. **One output, one template**: every new strategy includes the 4h A–B–C
   structure and produces a trade plan with the only template (stop under C,
   Target above B) — recommended for this pass; or commission a second
   template for strategies without it (the Daily breakout template exists in
   code for rules v1–v2: stop one step under the signal candle's low), one
   more lot. And whether Watchlist and Alert are also withdrawn from the
   existing strategies' pages (none saved uses them today).
8. **Funding input**: typed per hour with the yearly figure shown
   (recommended); or typed either way with the conversion.
