# Six candidate swing strategies — comparable fiches

*Lot 2 of the swing product mandate (`docs/machine/SWING-PRODUCT-MANDATE.md`, revision 4,
§0, §0bis, §1bis, Annexe A). Written 2026-10-13; status updated 2026-10-15 after Vincent's
decisions on D1–D11. Documentary, no capital. No backtest, no replay, no performance claim,
no preselection: the six stay candidates. Creating a version in the Builder of the VPS,
observing it and activating it are Vincent's gestures, one at a time; nothing here does them.*

## Decided, 2026-10-15

Vincent: « ok … go sur les décisions » for D1–D11 below, with two precisions.

- **(a) The range width qualifies candidate 1 as it does candidate 2.** Breakout after
  consolidation abstains on a wide 20-Daily-candle range, no longer on the 30-day net change
  (the proxy is dropped). The criterion is « Range width » (lot 6c, D6): the high–low band of
  the base — the N closed candles before the signal candle, Daily or 4h — over the base's last
  close, in %, below or above a value. The signal candle never widens it (Vincent: a base
  98–102 is 4 %; a breakout candle to 110 must not make the criterion fail).
- **(b) Observing is recommended, not required, before activating.** No gate is added: a saved
  version can be activated with or without a period of observation (D3 stays a recommendation).

Every other value is an initial configuration, a **hypothesis**, chosen before any reading of
results and never tuned on recorded data (D2). No further study before Vincent's gestures.

## Status, 2026-10-15

« Composable » = every criterion, role, plan module and rule after the fill of the
configuration exists in the code and passes the version's checks. The eleven initial versions
of D1 are written as strategy documents in [`configs/`](configs/) — the store's own format —
and `tests/test_strategies_initial_configurations.py` loads them all and checks each with the
code's own checks: `document.py::validate` (editable; roles and rule after the fill included),
`store.py::contradiction` (side), `store.py::cadence` (4h clock), `after_fill.py::at_activation`;
it creates and saves each in a scratch store, runs the activation's own checks on it (reading
only), and judges each on recorded candles (every criterion computed). An abstention is
written with the comparison whose complement the element accepts: Price change takes « > » or
« < » (stored « at most » / « at least »), ADX, Funding and Range width « ≥ » or « ≤ »
(stored « below » / « above »).

| # | Candidate | Fiche | Versions (files in `configs/`) | Status |
|---|---|---|---|---|
| 1 | Breakout after consolidation | [fiche](breakout-after-consolidation.md) | Long, Short | composable now (range width merged, #957) |
| 2 | Expansion after compression | [fiche](expansion-after-compression.md) | Long, Short | composable now (range width merged, #957); no 1h clock, no retest entry (D11) |
| 3 | Pullback in a trend | [fiche](pullback-in-a-trend.md) | Long, Short | composable now; the BTC/ETH trend context is not built (D7: only if wanted) |
| 4 | Rejected breakout (swing failure) | [fiche](rejected-breakout.md) | Long, Short | composable now; the period-level variant is a later version (D8) |
| 5 | Reversal after capitulation | [fiche](reversal-after-capitulation.md) | Long | composable now |
| 6 | Deleveraging of an overloaded long | [fiche](long-deleveraging.md) | Short A (breakdown), Short B (sweep) | composable now |

## The initial configurations, one line each

Each file is version 1 of a new strategy; its `rules_text` repeats its hypotheses. Universe:
every Hyperliquid market over $5M of 24h volume; risk: the Builder's new-strategy defaults
(1 % of the reference capital per plan, stop at most 10 %). « Abstains » = role `abstain`,
written as the author reads it.

| File | Trigger | Context | Abstains when | Plan | After the fill |
|---|---|---|---|---|---|
| `1-long-breakout-after-consolidation` | Breakout · Daily · 20-candle high; Decisive candle · Daily · body ≥ 60 % | close above EMA 200 · Daily; volume change 24h > +50 % | ADX D ≥ 25; Range 20D ≥ 25 %; Δ 24h > +15 % or < −15 % | Daily signal candle, worst +1 % · stop extreme of 5 · Target 2 R · 2 candles | close beyond the broken high |
| `1-short-breakout-after-consolidation` | Breakdown · Daily · 20-candle low; body ≥ 60 % | close below EMA 200 · Daily; volume change 24h > +50 % | same | mirror, worst −1 % | close beyond the broken low |
| `2-long-expansion-after-compression` | Breakout · 4h · 12-candle high | — | Range 12×4h ≥ 6 %; ADX 4h ≥ 30; Δ 24h > +10 % or < −10 % | 4h signal candle, worst +0.5 % · stop extreme of 12 · Target 2.5 R · 3 candles | close beyond the broken high |
| `2-short-expansion-after-compression` | Breakdown · 4h · 12-candle low | — | same | mirror | close beyond the broken low |
| `3-long-pullback-in-a-trend` | A–B–C · 4h | EMA 21 > 50 · Daily; EMA 50 > 200 · Daily | ADX D ≤ 20; Δ 24h > +12 % or < −12 % | structure entry · stop beyond C · Target key level · 24 h | hold |
| `3-short-pullback-in-a-trend` | A′–B′–C′ · 4h | EMA 21 < 50 · Daily; EMA 50 < 200 · Daily | same | structure entry · stop beyond C′ · Target key level · 24 h | hold |
| `4-long-rejected-breakout` | Swing low swept below · 4H · strength 3 · life 12 · again | close above EMA 50 · Daily | ADX D ≥ 30; Δ 24h > +12 % or < −12 % | 4h signal candle, worst +0.5 % · stop beyond the rejection candle · Target 2 R · 3 candles | close beyond the swept level |
| `4-short-rejected-breakout` | Swing high swept above · 4H · strength 3 · life 12 · again | close below EMA 50 · Daily | same | mirror | close beyond the swept level |
| `5-long-reversal-after-capitulation` | Weekly Previous Low swept below · Daily · life 3 · again | open interest 24h ≤ −10 %; funding 24h avg < 0 | Δ 7d > −20 %; Δ 30d < −50 %; Δ 24h < −20 % | Daily signal candle, worst +1 % · stop beyond the rejection candle · Target Weekly Previous Mid · 2 candles | close beyond the swept level |
| `6a-short-deleveraging-breakdown` | Breakdown · 4h · 6-candle low | funding 24h avg > 0.03 %/h; open interest 72h ≥ +10 % | ADX D ≥ 40; Δ 7d < +10 %; Δ 24h > +15 % or < −15 % | 4h signal candle, worst −0.5 % · stop beyond the signal candle · Target 2 R · 3 candles | close beyond the broken low |
| `6b-short-deleveraging-sweep` | Swing high swept above · 4H · strength 2 · life 12 · again | same as 6A | same as 6A | same as 6A | close beyond the swept level |

The range width reads the base only, the N candles before the signal candle: 25 % over the
20 Daily candles of a consolidation, 6 % over the 12 4h candles of a compression — hypotheses,
unchanged by the base definition (both still read as « a base, not a trend »).

## How the versions reach the Builder

**In production since 2026-10-15 11:12–11:13 UTC: the eleven are ACTIVE, version 1**, activated
by Vincent from the Builder (activation register `strategies/activations.jsonl`, `by: Vincent`,
`via: builder`), unedited: each registered fingerprint equals its file's in [`configs/`](configs/).
None was observed first (precision (b)). Momentum Breakout Swing v6 stays active; Ttttt is inactive
(deactivated 11:10 UTC). They run on the Testnet campaign `strategies-testnet-2026-10-11`.

The eleven configurations were seeded in the Strategies list as **inactive drafts**
(Vincent, 2026-10-15). A one-shot, idempotent script creates each one through the store's own
creation (`store.create`), on the VPS, after deployment:

    cd /root/openinterests && OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \
        .venv/bin/python scripts/machine/seed_strategy_drafts.py

It prints, per configuration, `created` or `skipped: …`. A configuration is skipped when any
strategy — draft, version or archived — already holds its id or its name: no « -2 » duplicate,
no existing draft or version overwritten; a second run creates nothing. No version is written,
nothing is observed or activated: Vincent opens each draft, edits it and presses Save himself;
Observe and Activate stay separate gestures.

## The decisions, all accepted on 2026-10-15

Each line: the question, the recommendation, why; Vincent's two precisions are under « Decided » above. A threshold stays a hypothesis whatever
its value; a later change is a new version.

| # | Decision | Recommendation |
|---|---|---|
| D1 | Which versions to prepare | All listed sides: 1 Long + Short, 3 Long + Short, 4 Long + Short, 5 Long, 6 Short A + B. Mirrors (5 Short blow-off, 6 Long squeeze) not now: they overlap 6 and 1 |
| D2 | Start values of the thresholds | Accept the fiches' values as written, marked hypotheses, chosen before any reading of results; never tuned on recorded data |
| D3 | Gesture after creation | Observe before activating: an observed version produces records only, no recommendation, no order (lot 3). Recommended, not required (precision b): no gate |
| D4 | Rule after the fill, per candidate | `structural_exit` where the thesis names its own level — 1 `broken`, 4 `swept`, 5 `swept`, 6A `broken`, 6B `swept`; `hold` for 3 (C is one step from the stop, refused as a level). No `time_exit` by default: any N would be a guess |
| D5 | Entry unit | 1 Daily signal candle (a swing breakout), 3 the 4h structure (fixed), 4 4H sweep, 5 Daily sweep (a multi-day flush), 6 4h. Exits read the same unit (4h or Daily only) |
| D6 | Build one range-width criterion (lot 6c) | Yes, one function: the high–low band of the last N candles over the close. It qualifies 1's consolidation, is 2's core, and is a volatility abstention for all |
| D7 | Pullback's own thesis | Daily EMA stack (21 > 50 and 50 > 200) as context, ADX abstention; no depth criterion in v1. Build the BTC/ETH trend criterion (lot 6c) only if you want 3 to abstain on BTC |
| D8 | Rejected breakout's level | Swing pivot, strength 3, on 4H, again `yes`, life 12 (your default). Period levels as a later version |
| D9 | Capitulation's level | Weekly · Previous Low (a current-week low is swept again at every new low of a falling week) |
| D10 | Deleveraging's « no new high » | Prepare both: A without it (breakdown), B with it (sweep of a swing high) |
| D11 | Expansion after compression | Waits for D6; no 1h clock, no retest entry |

## The plan every fiche follows

1. Situation and mechanism · 2. Context and **abstention rule** (trend, range, high
volatility) · 3. Trigger · 4. Invalidation · 5. Stop · 6. Exit · 7. **When the thesis
ages** · 8. Horizon · 9. Failure modes · 10. **Posture facing a concurrent signal** ·
11. Data needed · 12. Composable today · 13. Missing functions · 14. Open definitions ·
15. Thresholds, all hypotheses · 16. Entry into the Builder · 17. Proposed configurations.

## Facts every fiche relies on (verified on `main` 64337d79)

Paths are under `src/openinterests/research/strategies/`.

| Fact | Where |
|---|---|
| A version is judged at each 4h close only; a criterion on `15m`, `1h` or a `1H` level, or a signal candle on `1h`, is refused at activation and at observation (« needs a clock faster than the 4h close ») | `engine.py` docstring (CADENCE) · `store.py::FAST`, `cadence`, `_checked` |
| Every active criterion must pass, in order; no « or », no « not » | `evaluate.py::evaluate` |
| A composition carries ONE direction; a criterion whose side contradicts it is refused: Breakout and A–B–C are Long, Breakdown and A′–B′–C′ are Short, Swept below Long, Swept above Short, a bullish divergence Long, a bearish one Short | `composition.py::DIRECTIONS` · `store.py::_SIDE_OF`, `contradiction` · `sweep.py::SIDE` |
| Composer modules: entry `structure` or `signal_candle` (1h, 4h, Daily; worst entry 0–20 % beyond the close); stop `c`, `signal_extreme`, `extreme_n` (1–299), `level`, `share`; Target `key_level` (Long only outside the A′–B′–C′ plan), `r_multiple`, `level`; validity `hours` or `candles` | `composition.py::ENTRIES`, `STOPS`, `TARGETS`, `VALIDITIES`, `check` · `composer.py::_plan` |
| **Roles (lot 6a)**: `context`, `trigger`, `abstain`, all or none in a version. An event (breakout, breakdown, structure, sweep, crossing, divergence, candle shape) is the trigger; a condition is context, or abstain when its comparison is above, below, at most or at least. Not abstain: a range (`between`), a close against an EMA, EMA against EMA, strength, a level close. The author writes the abstention (« ADX ≥ 25 »), the version stores its exact complement (« below 25 »); the evaluation ignores roles | `roles.py::role`, `allowed`, `check`, `COMPLEMENT`, `flip` · `evaluate.py::_role` |
| **Rule after the fill (lot 6b)**, optional, in the fingerprint: `hold` (absent = hold), `time_exit` N closes 1–500, `structural_exit` on a close beyond `signal_candle`, `c`, `swept`, `broken` or `matrix` (name, period). Exits read 4h or Daily closes only. A level one price step from the stop is refused: `c` with stop `c`, `signal_candle` with stop `signal_extreme`, the stop's own matrix level | `after_fill.py::KINDS`, `LEVELS`, `check`, `at_activation`, `resolve`, `SAME_AS_STOP` |
| **Observed state (lot 3)**: Vincent observes a saved version from the Builder; it is judged with the active ones, its records apart, never a recommendation | `store.py::observe`, `unobserve`, `states` · `research/observed.py` |
| Strength shows the 7-day gaps to BTC and ETH beside the verdict, never judged | `evaluate.py::relative_gaps` |
| The net R of an executed trade counts the funding really paid or received (`userFunding`) | `momentum_breakout/testnet.py::funding_between`, `net_result` · `momentum_breakout/trades.py::funding` |
| Spot data (Binance, Coinbase) are collected; no criterion reads them | `research/spot/` · `document.py::CATALOGUE` |
| The trader refuses a stop farther than 10 % from the worst entry and sizes at 1 % risk | `limits.py::EXECUTION` |
| 4h candles are read 40 days deep (≈ 240 candles), Daily 800 days; at most 300 closed candles are used | `preview.py::readings` · `momentum_breakout/indicators.py::WINDOW` |
| Open interest from 5-minute captures kept 7 days: windows 1h, 4h, 24h, 72h | `registry.py::ALIASES`, `DIRECT`, `UNAVAILABLE` |
| **Range width (lot 6c, D6)**: the high–low band of the N closed candles before the signal candle, Daily or 4h, over their last close; below or above a value; a condition (context or abstention) | `document.py::CATALOGUE` (`m.range_width`) · `evaluate.py::_generic` |
| Still absent: a lower-wick criterion, a criterion reading BTC's or ETH's own trend, an entry at a retest | `document.py::CATALOGUE` · `composition.py::ENTRIES` |

## Rule of entry into the Builder (same for all six)

A candidate enters the Builder of the VPS when its rules are defined — open definitions
closed by Vincent, thresholds chosen and marked hypotheses — and its indispensable data are
present. Roles (lot 6a) and the rule after the fill (lot 6b) now exist, so they no longer
block. Entry, observation and activation stay three acts of Vincent, one candidate at a time.
