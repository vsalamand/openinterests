# Trading system no. 1 (RDT swing) — hand-computed oracle cases (lots C3 and C4)

Decisions of the five deciding engines (M1 Market, M2 Selection, M3 Levels, M4 Ranking, M5 Planning), computed by
hand from the specification only, by someone other than the engine's author, as the C3 row of
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5 asks. Source of truth:
`03-specifications-des-moteurs.md`, revision 5, with its « Précisions de lecture » (and `15-propriete-des-parametres.md`), with its named default values.
No engine code was read. The builder writes the loader test; these files are data.

| File | Step | Cases | Open questions |
|---|---|---|---|
| `m1_market.json` | M1 · Marché | 35 | 0 |
| `m2_selection.json` | M2 · Sélection | 23 | 0 |
| `m3_levels.json` | M3 · Configuration et niveau | 13 | 0 |
| `m4_ranking.json` | M4 · Classement et choix | 12 | 0 |
| `m5_planning.json` | M5 · Plan | 18 | 0 |
| `m6_trigger.json` | M6 · Déclenchement (lot C4) | 22 | 0 |
| `m7_risk.json` | M7 · Risque, System Risk (lot C4) | 9 | 0 |
| `m8_policy.json` | M8 · la politique notée, celle du ticket (lot C4) | 10 | 0 |
| `m9_evaluation.json` | M9 · Évaluation (lot C4) | 14 | 0 |

Lot C4 (`17-checkpoint-final.md` §5: trigger, theoretical portfolio, the ticket's policy, net R with the market's
fees, the witness, one interval) is read from `03` M6-M9 and `08-plan-de-validation.md`. The two daily-debit cases
moved out of M4 (decision M4-2) are m6-19 and m6-20. The method's management (M8, a comparison) and Personal Risk
(the existing ticket) are out of these files.

`check_hand_values.py` re-computes every intermediate number a derivation quotes (`checks`: SMA, EMA, Wilder ATR,
Heikin-Ashi, mean overlap, relative strength) with `ideas/indicators.py` and, once lot C1 is merged,
`ideas/measures.py`: `PYTHONPATH=src python3 tests/fixtures/rdt_swing/check_hand_values.py` (77 values, 0 slips,
with and without C1). It checks the arithmetic, not the decisions.

## A case

`id`, `rule` (the specification's words and section), `side` (`long` / `short`), `mode` (`relative-strength` /
`absolute-trend`), `instant_ms` (+ `instant_utc`), `inputs`, `expected`, `derivation` (the arithmetic, step by step),
`checks`. A loader asserts **only the keys present in `expected`**; a key absent is not asserted. An open question
carries `readings` (each reading with its expected result) and, when data makes it concrete, a `case` whose
`expected` is `null`: assert none of them until the question is decided. A case written for a decided reading names
it in its `rule` (« 03 rev 5, Précisions de lecture M1-2 … »).

### Series

`{"start": <ms UTC of the first candle's opening>, "step": "1d" | "4h", "candles": [rows]}`; each next candle opens
`step` later. A row is a candle `{o, h, l, c, v}` (strings, read as `Decimal`); `{"repeat": n, o, h, l, c, v}` (n
identical candles); `{"cycle": [candles], "times": n}` (the list n times over); `{"skip": n}` (n missing slots: a hole).
`check_hand_values.expand` is the reference reading.

### Conventions of these fixtures

- **Closed candles**: a candle of duration `step` counts iff `t + step − 1 < instant_ms`. Look-ahead traps put a
  candle after that in the data; the expected decision ignores it. A candle closed at the instant but absent is a
  missing candle (« non évaluable »).
- **Daily and 4h series are independent inputs.** Each rule reads the unit it names from its own series; the fixtures
  never rebuild daily candles from 4h ones, and the two are not kept consistent beyond that (a 4h dip need not appear
  in the daily candle). ATR_j, SMA, the daily volume penalty, Heikin-Ashi daily: from `daily`; EMA3/8, H/B, the score
  boxes, ATR_4h, compression: from `h4`.
- Every case keeps ATR_j constant on every day where a reading could differ (rev 5 M1-9, M2-6), so the value does not
  depend on how deep a Wilder mean is started.
- **Product measures computed outside the candles are inputs**: `volume_24h_usd`, `volume_x_24h` (M2), `volume_x_4h`
  (M4, the 4h one: rev 5 M4-3), `daily_levels` (the level matrix's output, rev 5 M2-4), `price_step` (M5).
- **Upstream states are inputs**: M2 takes the reference's M1 state (`market`); M3 takes nothing upstream but the
  kept asset's candles; M4 takes kept candidates (`bonuses`, `fr_counter`, `volume_x_4h`, `has_level`); M5 takes M3's
  `levels` {N, I}, and for cancellations an `armed_plan` with the states at the close (`upstream_at_close`).
- `daily_levels` stands for every output of the product's level matrix (rev 5 M2-4), given as a list; the all-time
  high (low) is the highest high (lowest low) of the daily candles given (M5-3) and counts as a level (M2-3).
- `price_step` is the step in force at the signal instant (M5-2); E, P, C are kept raw.
- Absolute trend: the asset is its own reference; no reference series is given. A comparison rule is
  `"sans objet"` — never `"pass"`, never `0`.
- `*_candle_t` fields name a candle by its opening ms; « the close of candle i » is `t + step`.
- Decimal values in `expected` are exact, or rounded to the places written (FR, equilibrium rate, some EMAs).

### C4 conventions

- Theoretical fills and exits read **1h candles** (`"step": "1h"`). t0 is the 4h close 2026-07-20T12:00Z; the idea
  ends 24 h later (`idea_end_ms`), or at its plan's cancellation (`plan_cancelled_at_ms`). `published_ms` is the
  effective publication; `null` means a replay (one full hour after t0).
- Plans: long N 100, E 102, P 97, C 112; short N 100, E 98, P 103, C 88; 1 R = |E − P| = 5.
- `slippage_rate` (0.0004: the product's pessimistic model, `simulation/exp1/engine.py` `slip_for_rank`, rank ≤ 5)
  multiplies the price: open × (1 + s × rate) at entry, P × (1 − s × rate) at the stop, or the open × (1 − s × rate)
  when an hour opens beyond P (rev 5 M9-9). A limit filled « à E » and the Target (a limit at C, M8-1) take none.
- `fee_rate_per_side` (0.00045: `orders/fees.py`, first DEX taker), `funding` (rates keyed by the hourly settlement)
  and `hour_open_prices` are inputs. Fees: each execution at its own price (M9-1); funding: each settlement strictly
  after the fill up to the exit included, on the value at the hour's open (M9-2).

## Vocabulary of `expected`

**M1** — `background`: `Hausse` | `Baisse` | `Range` | `non évaluable`; `allowed_side`: `long` | `short` | `null`;
`universe`: `non évaluable` (reference without history); `boxes`: the seven box values [1..7] in the table's order,
each −1/0/+1; `penalties`: `{compression, volume}` booleans; `n` (−7..7, or `non évaluable`); `a` (aligned score;
`null` in Range); `event_at_instant`: `Repli` | `Rebond` | `Support trouvé` | `Rebond essoufflé` | `null`;
`counter_move`: `null` or `{kind: Repli | Rebond, extreme (H or B), extreme_candle_t, atr_j, threshold (H − ATR_j /
B + ATR_j), started_candle_t, status: ongoing | ended, ended_by: Support trouvé | Rebond essoufflé | clôture
au-dessus du H figé | 60 bougies sans support, ended_candle_t}`; `last_counter_move` (the one that just ended when no
new one exists); `window`: `{open, opened_candle_t, closed_by: 6 bougies écoulées | a < 3 | …}`; `size_factor`: `1`
| `1/2` | `null`; `plans_may_exist`: true from a Repli's start to its window's close (or its end without window).

**M2** — `selection`: `evaluated` | `empty` (outside a counter-move and its window, or no allowed side); `kept`;
`reason`: `null` or `{box, result: fail | non évaluable}` — the FIRST failing box in the table's order: `Liquide`,
`Assez d'histoire`, `Du bon côté`, `Journalier ordonné`, `Pas trop étendu`, `A tenu / a cédé`, `Poussé par du
volume`, `De la place`; `boxes`: each box up to the first failure: `pass` | `fail` | `non évaluable` | `sans objet`
(boxes after it are not asserted); `bonuses`: `Record`, `Événement journalier`, `Compression`, `Continuation`;
`fr_counter`: the counter-move FR (frozen at the turn), `non évaluable` (< 3 candles) or `sans objet`;
`fr_background`: the mean of the five rolling 5-day FRs (rev 5 M2-1).

**M3** — `setup`: `compression` | `cassure récente qui tient` | `aucun` | `non évaluable`; `N`, `I` (raw, unrounded;
`null` without setup); `breakout`: `{candle_t, event: plus haut des 50 jours | plus bas des 50 jours | reprise de la
moyenne 50, broken_level}`.

**M4** — `ranking` (one universe) or `by_universe`: ordered rows `{name, rank, status, position}`, status `prêt à
partir` (with its position 1..5) | `rang 1` | `liste pleine`; `without_plan`: kept assets without a level, which take
no place and are not ranked (rev 5 M4-1).

**M6** — `signal` (bool), `plan_armed`, `evaluable: false` (missing close); `filled`, `fill_price`, `fill_hour_t`,
`status: non rempli`, `exit` (when the entry hour touches P); debit: `signals: {name, status: admis | débit du jour
atteint}` in the order served.

**M7** — `signals` (or `by_universe`): `{name, status: admis | portefeuille plein | déjà tenu, weight_r}` (1 R ×
factor).

**M8** — `exit`: `{kind: stop | target, price, hour_t}` or `null` with `status: ouverte`.

**M9** — `gross_r`, `fees_r`, `funding_r`, `r_net` (or `non évaluable` with `counted_apart: true`); `r_net: null` +
`counts_in: non-remplissage`; aggregate: `trades`, `signals`, `unfilled_rate`, `win_rate`, `mean_r_net`,
`mean_r_net_factor_weighted`, `profit_factor`, `worst_streak`, `windows`, `window_means`, `interval_95: {se, low,
high}` or `trop peu de fenêtres`; `rows` / `total_row: null`; `witness: sans objet` or `{entry_price, exit_price,
return_pct}`, `trade_return_pct` (% of capital engaged, net).

**M5** — `plan`: `{E, P, C, target_from: niveau journalier | plus haut historique | E + 2 ATR_j | E − 2 ATR_j}` (raw),
`null` if refused, or `non évaluable`; `risk_per_unit`, `gain_per_unit`, `equilibrium_rate`; `refused`: `null` |
`gain trop court` | `risque nul ou négatif`. Cancellation cases: `armed`, `cancelled`: `null` | `clôture au-delà de
I` | `plus de niveau` | `fenêtre fermée`; `verified: false` = « non vérifié ».

## Readings decided in revision 5, and their cases

Every question this oracle raised is decided in `03` revision 5, « Précisions de lecture »; the cases
follow those readings.

| Decision | Cases |
|---|---|
| M1-1 strict turn (cross and a >= 3 at the same close) | m1-14, m1-28 |
| M1-2 window = the turning close and the 5 next | m1-16 (last close inside), m1-29 (closed after), m1-17 |
| M1-3 missing candle: « non évaluable », nothing closed, the window runs on | m1-30, m1-23 |
| M1-4 tied extreme: the most recent | m1-31 |
| M1-5 pivots of the last 10 days; fewer than two: 0 | m1-32 |
| M1-6 box 5: mean of the 20 before; retraced by a later close past the midpoint | m1-33 |
| M1-7 box 6 without one colour: 0; a doji has no colour | m1-34, m1-32 |
| M1-8 box 7 against the smaller body | m1-35 |
| M1-9 ATR_j of the 14 daily candles closed at the instant | all (ATR_j constant) |
| M2-1 FR de fond = mean of five rolling 5-day FRs | m2-22 (and `fr_background` in m2-01, -02, -09, -10, -16, -21) |
| M2-2 overlap on real candles | m2-01, m2-07 |
| M2-3 ATH above the close is a level | m2-23 (and m5-03 for the target) |
| M2-4 / M2-5 matrix outputs and product volumes taken as inputs | conventions above |
| M2-6 ATR at d includes d | m2-01 (`checks`) |
| M2-7 flat bottom = HA low equals HA open, exactly | m2-01, m2-06 |
| M3-1 the most recent breakout day | m3-11 |
| M3-2 50-day extreme beats the reclaimed average | m3-12 |
| M3-3 reclaim needs a previous close strictly below | m3-13 |
| M4-1 a place is a plan | m4-12 |
| M4-2 debit at the trigger (C4) | moved to `m6_trigger_pending.json` |
| M4-3 4h Volume x | input `volume_x_4h` |
| M4-4 code points, DEX prefix included | m4-13 |
| M4-5 equal s x FR: alphabetical (Volume x only without FR) | m4-14 |
| M5-1 a level at E is not above it | m5-17, m5-18 |
| M5-2 / M5-3 step at the signal; ATH from the daily candles | conventions above |

No open question remains.

## C4 readings decided in revision 5 (f25cf47), and their cases

| Decision | Cases |
|---|---|
| M6-1 a close at E gives a signal | m6-21, m6-22 |
| M7-1 an admitted signal holds a place until filled or ended unfilled | m7-08, m7-09 |
| M8-1 Target at C, no slippage | m8-02, m8-06, m9-08 |
| M8-2 Target only from the hour after the entry | m8-09 |
| M8-3 nothing exits on a missing hour; the next present one is judged, open included | m8-10 |
| M9-1 fees at each execution's own price | m9-01 .. m9-08, m9-14 |
| M9-2 hourly settlements after the fill up to the exit, on the hour's open | m9-03, m9-04, m9-05 |
| M9-3 R net 0 is neither gain nor loss and breaks a losing streak | m9-12 |
| M9-4 worst streak = most consecutive losses, in exit order | m9-09, m9-10, m9-12 |
| M9-5 the 95 % interval (cluster SE on window means, Student W − 1; none under 2 windows) | m9-09, m9-10, m9-11 |
| M9-6 / M9-7 the witness pays its slippage; enters at the fill hour's open, exits at the exit hour's close | m9-14 |
| M9-8 a missing funding rate: « non évaluable », counted apart | m9-07 |
| M9-9 an hour opening beyond the stop exits at that open, slippage included | m8-04, m8-10 |

No open question remains.
