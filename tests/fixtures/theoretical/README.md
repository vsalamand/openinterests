# Theoretical results — hand-computed oracle cases

The cases of an independent oracle, computed by hand from
`openinterests-reviews/77-trade-like-a-machine/v2/03-specifications-des-moteurs.md` revision 5 without reading the code.
They come from branch `test/c4-hand-cases` @ c1c958cd and were copied unchanged from `tests/fixtures/rdt_swing/` at tag
`rdt-swing-2026-11-30`. Only the cases whose inputs are a plan's `E`, `P`, `C`, the candles, the funding and the costs
were kept; those that judge a rule of RDT Swing (its signal, its debit, its portfolio) stay at the tag.

| File | From | Cases | What |
|---|---|---|---|
| `fill.json` | `m6_trigger.json` (m6-10 to m6-18) | 9 | The theoretical fill from the effective publication, the entry hour touching the stop |
| `policy.json` | `m8_policy.json` | 10 | The ticket's policy: stop, Target, both in one hour, gap through the stop, missing hour |
| `evaluation.json` | `m9_evaluation.json` | 14 | Net R with fees per execution and funding per settlement; the measures of a line, its interval; the witness |

Conventions (the oracle's): 1h candles; t0 the 4h close 2026-07-20T12:00Z; `published_ms` null is a replay, one full
hour after t0; `slippage_rate` multiplies the price at entry and at the stop; series as `{start, step, candles}` with
`repeat`, `cycle` and `skip` rows. `tests/test_theoretical.py` asserts only the keys present in `expected`.
