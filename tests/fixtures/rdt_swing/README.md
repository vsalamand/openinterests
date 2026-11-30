# Trading system no. 1 (RDT swing) — hand-computed oracle cases (lot C3)

Decisions of the five deciding engines (M1 Market, M2 Selection, M3 Levels, M4 Ranking, M5 Planning), computed by
hand from the specification only, by someone other than the engine's author, as the C3 row of
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5 asks. Source of truth:
`03-specifications-des-moteurs.md`, revision 4 (and `15-propriete-des-parametres.md`), with its named default values.
No engine code was read. The builder writes the loader test; these files are data.

| File | Step | Cases | Open questions |
|---|---|---|---|
| `m1_market.json` | M1 · Marché | 27 | 9 (4 with a case and two expected results) |
| `m2_selection.json` | M2 · Sélection | 21 | 6 |
| `m3_levels.json` | M3 · Configuration et niveau | 10 | 3 (1 with a case) |
| `m4_ranking.json` | M4 · Classement et choix | 11 | 4 (1 with a case) |
| `m5_planning.json` | M5 · Plan | 16 | 3 (1 with a case) |

`check_hand_values.py` re-computes every intermediate number a derivation quotes (`checks`: SMA, EMA, Wilder ATR,
Heikin-Ashi, mean overlap, relative strength) with `ideas/indicators.py` and, once lot C1 is merged,
`ideas/measures.py`: `PYTHONPATH=src python3 tests/fixtures/rdt_swing/check_hand_values.py` (67 values, 0 slips,
with and without C1). It checks the arithmetic, not the decisions.

## A case

`id`, `rule` (the specification's words and section), `side` (`long` / `short`), `mode` (`relative-strength` /
`absolute-trend`), `instant_ms` (+ `instant_utc`), `inputs`, `expected`, `derivation` (the arithmetic, step by step),
`checks`. A loader asserts **only the keys present in `expected`**; a key absent is not asserted. An open question
carries `readings` (each reading with its expected result) and, when data makes it concrete, a `case` whose
`expected` is `null`: assert none of them until the question is decided.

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
- Every case keeps ATR_j constant on every day where a reading could differ (Q-M1-9, Q-M2-6), so the value does not
  depend on how deep a Wilder mean is started.
- **Product measures computed outside the candles are inputs**: `volume_24h_usd`, `volume_x_24h` (M2), `volume_x`
  (M4), `daily_levels` (the level matrix's output, Q-M2-4), `price_step` (M5).
- **Upstream states are inputs**: M2 takes the reference's M1 state (`market`); M3 takes nothing upstream but the
  kept asset's candles; M4 takes kept candidates (`bonuses`, `fr_counter`, `volume_x`, `has_level`); M5 takes M3's
  `levels` {N, I}, and for cancellations an `armed_plan` with the states at the close (`upstream_at_close`).
- Absolute trend: the asset is its own reference; no reference series is given. A comparison rule is
  `"sans objet"` — never `"pass"`, never `0`.
- `*_candle_t` fields name a candle by its opening ms; « the close of candle i » is `t + step`.
- Decimal values in `expected` are exact, or rounded to the places written (FR, equilibrium rate, some EMAs).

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
`fr_counter`: the counter-move FR (frozen at the turn), `non évaluable` (< 3 candles) or `sans objet`.

**M3** — `setup`: `compression` | `cassure récente qui tient` | `aucun` | `non évaluable`; `N`, `I` (raw, unrounded;
`null` without setup); `breakout`: `{candle_t, event: plus haut des 50 jours | plus bas des 50 jours | reprise de la
moyenne 50, broken_level}`.

**M4** — `ranking` (one universe) or `by_universe`: ordered rows `{name, rank, status, position}`, status `prêt à
partir` (with its position 1..5) | `rang 1` | `liste pleine`; `signals`: `{name, status: admis | débit du jour
atteint}` in the order served.

**M5** — `plan`: `{E, P, C, target_from: niveau journalier | plus haut historique | E + 2 ATR_j | E − 2 ATR_j}` (raw),
`null` if refused, or `non évaluable`; `risk_per_unit`, `gain_per_unit`, `equilibrium_rate`; `refused`: `null` |
`gain trop court` | `risque nul ou négatif`. Cancellation cases: `armed`, `cancelled`: `null` | `clôture au-delà de
I` | `plus de niveau` | `fenêtre fermée`; `verified: false` = « non vérifié ».

## Ambiguities found (each in the file's `open_questions`, with the spec line)

- **Q-M1-1** Support trouvé: cross and a ≥ 3 at the same close, or a later close with a ≥ 3 (03 l. 100, 107-110).
- **Q-M1-2** Which 6 closes a window covers (opening close included or not) (l. 101).
- **Q-M1-3** Missing candle during an open window: « fermeture anticipée » (l. 102) contradicts « rien d'annulé »
  (Cas limites, l. 474).
- **Q-M1-4** Tied highest 4h closes: which candle is H's (changes the M2 FR window) (l. 98, 114, 157).
- **Q-M1-5** Box 2 with fewer than two pivots; pivot lookback (l. 79, 86).
- **Q-M1-6** Box 5: the « moyenne de 20 » window; « retracée de moitié » by close or wick; retraced → 0 or the
  previous big candle (l. 82).
- **Q-M1-7** Box 6 with no candle of one colour; doji colour (l. 83).
- **Q-M1-8** Box 7: « moins de moitié » of which body (l. 84).
- **Q-M1-9** ATR_j for box 1 and the compression penalty: known at the close, or before the 12-candle window (l. 22).
- **Q-M2-1** FR de fond: mean of rolling 5-day FRs, or of 1-day FRs (l. 156).
- **Q-M2-2** Mean overlap on real or Heikin-Ashi candles (l. 177) — the HA reading would fail m2-01.
- **Q-M2-3** All-time high above the close: a level (room = ATH − close) or « toute la place » (l. 181 vs l. 254).
- **Q-M2-4** Which level-matrix cells are « daily levels »; « moyennes » = Mid or SMAs (l. 181, 262).
- **Q-M2-5** 24h volume and Volume × as inputs, not recomputed from v × close (l. 174, 180).
- **Q-M2-6** ATR « connu à la bougie d »: including d or before it (l. 150 vs l. 22).
- **Q-M3-1** Several breakout days in the last 3: which is the breakout candle (l. 219-221).
- **Q-M3-2** Breakout and reclaimed average the same day: which level must hold (l. 221).
- **Q-M3-3** « Reprise »: previous close equal to the average (l. 197, 219).
- **Q-M4-1** Does a kept asset without a level take one of the 5 places (l. 239 vs l. 217).
- **Q-M4-2** Debit, « portefeuille plein », « déjà tenu »: owned by C3's ranking or by the trigger (C4) (l. 240-241).
- **Q-M4-3** Which Volume × breaks ties (24h or 4h) (l. 237).
- **Q-M4-4** Alphabetical order of what string (DEX prefix, case) (l. 237).
- **Q-M5-1** A daily level exactly at E: « au-dessus de E » or not (l. 254).
- **Q-M5-2** The price step for P: at arming or at the signal (l. 253, 226, 475).
- **Q-M5-3** All-time high: from the daily candles given, or another source (l. 254).
