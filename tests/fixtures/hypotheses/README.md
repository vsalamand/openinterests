# Hypotheses engine (Break / Bounce) — hand cases of the independent oracle

Written from the sources only, never from the engine (branch `feat/hypotheses-engine` unread) nor from the study
prototype (`examen/proto3.py`). Sources, in `openinterests-reviews/81-trading-intelligence/` (git blob of the copy read):

| File | Blob | What it decides here |
|---|---|---|
| `SPEC-HYPOTHESES.md` | `766f7d21` | levels, roles, hypotheses, plan, selection (§1–§6) |
| `DECISIONS-2026-11-30.md` | `0c66b144` | « late » only past the far edge toward the target; alive ≠ executable; validity six 4h candles; R:R ≥ 1 |
| `REPRISE.md` | `6bc1eb83` | O56–O58 as Vincent's points of vigilance |
| `O56-O58.md` | `2b39e2e5` | identity frozen at birth, shared contact; O57 « not read » ranking; O58 worst-entry net R:R, one position per market to its exit |

Every candle is typed by hand (designed rows, opens chained to the previous close; the hours after an event are
aggregated into the 4h candles, the 4h into days). Every expected value is derived by hand in the case's
`derivation`; `check_hand_values.py` re-computes the arithmetic with the product's own measures.

## Shape of a file

`{schema, responsibility, sources, conventions, expected_vocabulary, open_questions, series, cases}`.
`series` holds the named candle sets (`candles_4h`, `candles_1h` after an event, `candles_1d`); a case points to one
(`candles.series`). A case: `id`, `rule` (spec or decision words, section and lines), `side`, `candles`, `inputs`
(upstream readings, given, `null` = not read), `queries` (each an `instant` in ms UTC with its `expected`),
`derivation`, and `open_questions` when a reading is not settled. A series may run past an instant: an engine that
reads a candle not closed at the instant (`t + step > instant`) fails the case.

Index convention: `r` is the 4h candle opening at `1790812800000 + r × 14400000` (r0 = 2026-10-01T00:00Z, prefix
r < 0 from 2026-09-01); `I(r)` = its close. Strong pivot: strict over 5 candles each side, known at `I(r + 5)`; fine: 2.

## Files, counts, vocabulary of `expected`

| File | Cases | `expected` |
|---|---|---|
| `levels_and_roles.json` | 11 | `levels`: `[{kind: highs\|lows, price, contacts_t, crossed_by_candle_t, crossed_at, role}]` or « not read »; `role`: resistance, support, former_resistance, former_support, none; `last_confirmed_fine_low/high` |
| `hypothesis_lifecycle.json` | 15 | `hypotheses`: every hypothesis born on the market, or « not read »: `identity {market, side, scenario, first_contact_t}`, `state` watching / ready / ended, `born_at`, `level`, `level_contacts_t`, `invalidation {price, rule}`, `configuration` (Continuation, Range Breakout, Pullback, Range), `ended_at`, `end_reason` (invalidated, stale: trend reversed, stale: level left the window, plan refused: …); `market_reading` « No trade » |
| `ready_plan_and_executability.json` | 30 (18 plan, 12 life) | `decision` ready / refused, `refusal` (stop too far, target too close, market taken), `plan {entry_zone [C, W], worst_entry, worst_entry_bound, stop, stop_from, R, target, target_source, net_rr, net_rr_num, net_rr_den, valid_until}`; life: `idea` executable (In zone, Copy trade) / alive_out_of_zone (Out of zone, no Copy trade, pre-send check refuses) / ended, `end_reason` late, stop, target, validity, invalidated; `price_now`, `market_taken`, `position` |
| `selection_and_ranking.json` | 4 | `elements` per hypothesis (favorable, unfavorable, neutral, not read, not applicable), `count`, `not_read`, `distance_atr_1d`, `in_view {market: id}`, `order` of markets |

Total: 60 cases, 135 queries (lifecycle 49, levels 20, plan and life 62, selection 4).

## What is covered, where

| Asked | Cases |
|---|---|
| Long and short as mirrors | LV-01/02, HY-01/02, HY-04/05, PL-01/02, PL-04/05, PL-06/07, PL-08/09, PL-11..14, PL-17/18, EX-01/02, EX-03/04, EX-05/06, EX-07/08 |
| Missing data → « not read », never a pass or a zero | LV-10, LV-11, HY-08, HY-09, HY-10, HY-11, SR-03 (daily trend, volume, relative strength not read) |
| Look-ahead traps | LV-01 (pivot before its 5th candle; an instant 1 ms before a close), HY-01 (I(15), I(20) − 1 ms), PL-16 (a fine low confirmed after the event flips refused → Ready) |
| Identity stability (O56) | HY-13 (first contact leaves the window, no second birth), HY-03 (ended, never reborn on a shared contact), HY-14 (the group's extreme moves; confirmation at the price shown) |
| Worst-entry net R:R exactly 1 and just below (O58) | PL-11/12 long, PL-13/14 short (step 0.001; the short's exact target is not the long's reflection) |
| Ready ends at six 4h candles, position open (O58) | EX-07/08 (market stays taken; a later Bounce refused « market taken »; free after the stop) |
| Out of zone toward the stop and back | EX-03/04 (then validity), EX-05/06 (then late), EX-09 (out of zone, then invalidation) |
| Late past the far edge toward the target | EX-01/02, EX-05/06; W itself is not late (EX-10) |
| Ranking with a missing element (O57) | SR-03 (NOVEMBER after MIKE, JULIET after INDIA, BTC before ECHO) |
| Boundaries (no section of the spec is titled « cas limite »; these are its strict words) | half ATR exactly (LV-04/05), equal highs (LV-06), floor close = floor (HY-03), Bounce close = level − margin (HY-06), stop exactly 10 % (PL-10), beyond 10 % (PL-08/09), target inside the zone (PL-15), R:R = 1 (PL-11/13), price = W and = C (EX-10), Heavy at 2×, Thin at 0.5×, OI ±2 % (SR-03), window edge (HY-13, LV-08) |

Not covered: `sent` (no candle decides it), « aucun objectif » (unreachable, below), relative strength values (O57: not
defined), the 00:00 UTC session limit of stocks and indices (spec §9.4).

## Open questions (both readings given in the cases; none picked silently)

| Id | Spec lines | Question | Reading used where a case needs one |
|---|---|---|---|
| Q-BOUNCE-CONTACT | SPEC §4 l.93, l.107-108 | Is the crossing (birth) candle a Bounce contact? | No (HY-15 gives both: with « yes » almost every Bounce confirms at once and is refused) |
| Q-BOUNCE-RECENT | §4 l.107-108 | First or most recent touching candle | none relied on |
| Q-BOUNCE-TARGET | §5 l.136 | « depuis le dernier contact du niveau »: the level's pivot or the touch candle | the level's last pivot contact |
| Q-LATE-PRICE | DECISIONS l.11-12; §4 l.103 | Which price passes W, dated when (1h close vs 4h close) | closed 1h candles (as the product's stop/target ends) |
| Q-LATE-TARGET | DECISIONS l.11; §4 l.103 | One hour passes W and touches the target | open (EX-12) |
| Q-ZONE-BOUNDS | DECISIONS l.11, l.23; §5 l.134 | Bounds inside? exactly W late? | inside; late strictly beyond |
| Q-CURRENT-PRICE | DECISIONS l.23 | Mark price or last 1h close | last 1h close (given as `price_now`) |
| Q-GROUP | §3 l.68-69 | A chain of pivots each within half an ATR | open (LV-07, three partitions) |
| Q-WINDOW | §3 l.66, §4 l.102 | Exact close a level leaves the window | open (HY-13: I(190) or I(195)) |
| Q-TIE | §6 l.165 | Same distance inside a market (Break and Bounce of one range level, always) | open (SR-02) |
| Q-READY-IN-VIEW | §4 l.117, §6 l.165-168 | A Ready and a nearer Watching in one market | open (SR-04) |
| Q-TAKEN-END | §4 l.109, l.118-119, §5 l.146, §10 l.228 | A confirmation refused for a taken market ends the hypothesis? | ends (EX-07/08) |
| Q-REFUSAL-ORDER | §5 l.146 | Market taken and a failing plan: which reason | none relied on |
| Q-CONFIG-NAME | §1 l.32-38; REPRISE l.37 | Name when the trend changes during the life | open (HY-12) |
| Q-FILL | O56-O58 l.94 | `theoretical.fill` is named, not defined | filled when hour 0 trades in the zone (every case does) |
| Q-GRID | §5 l.134 | W off the price grid | none relied on (every W is on the grid) |
| Q-STOP10 | §5 l.134-135 | 10 % from the close or from W; Bounce too? | from the close (PL-10 is 10 % both ways) |
| Q-LADDER-ABOVE | §3 l.79, §5 l.136 | « au-dessus » of what; the scale is long-only | open for the short (PL-05) |
| Q-REF-TREND | §6 l.159 | Reference's 1D or 4H trend | given read |
| Q-RS | O56-O58 l.66-69 | Relative strength supplied: counted? | not read |
| Q-BIRTH-DERIVED | §4 l.92-93; O56-O58 l.28-30 | Born when the structure completes by another change (trend, nearer level crossed) | yes, re-derived at each close (HY-12, PL-03's Break on 120) |
| Q-DIST-PRICE | §6 l.165 | Distance from the last 4h close or the current price | last 4h close |

## What looks wrong in the spec

1. §4 l.103 (« `late` (le prix a quitté la zone d'entrée) ») and §5 l.137 (« un Break se périme dès que le prix quitte
   la zone ») contradict the decision of 2026-11-30 (late only past the far edge toward the target; back toward the
   stop stays alive). The cases follow the decision.
2. With that decision, an idea can practically never end « target »: every accepted plan has its target beyond W
   (net R:R ≥ 1 needs T > W), so the price passes W, and the idea ends late, before it reaches the target — except
   inside one hour (EX-12). Only the position (O58) reaches its target.
3. « 4. aucun → pas de plan » (§5 l.136) is unreachable: a Break always has a floor, so the projection (level + height)
   always exists above the level; a Bounce's target (highest high, range resistance) always exists. §10 counts 4.
4. « compté du haut de la zone » (§5 l.140) is the long's wording; O58's worst price W is the rule for both sides.
5. The scale of order 2 (`plan_levels.observed`, `targets`) is written for longs (all-time high, credible = no Daily
   close above): a short Break's order 2 is undefined (Q-LADDER-ABOVE).
6. §1's identity (« date du premier contact du niveau ») is literally unstable; O56 replaces it by the identity taken at
   birth — §1 should say so.
7. The Bounce's birth (« au franchissement ») and its contact rule leave the crossing candle ambiguous; under one
   reading nearly every Bounce with trend confirms immediately and is refused (Q-BOUNCE-CONTACT).
8. In a range every level carries a Break and a Bounce at the same trigger: the in-market distance tie is systematic
   (Q-TIE), and §6 has no tie-break inside a market.
9. The 10 % refusal is written for the Break's stop only, while the Bounce's zone uses the same 10 % bound (Q-STOP10).

## Run the check

```
PYTHONPATH=src ~/.cache/openinterests/venv312/bin/python tests/fixtures/hypotheses/check_hand_values.py
```

It recomputes the candles' aggregates, every strong and fine pivot and the instant it is known, each level's contacts,
extreme, grouping and role, every stop, worst entry and net R:R (exact numerator and denominator), the order-2 scale
(`plan_levels.observed`), the instants the Ready ideas end on the hours, and the selection's elements, counts,
distances and order. It prints `N checks, 0 mismatches` or each mismatch, and exits 1 on any.
