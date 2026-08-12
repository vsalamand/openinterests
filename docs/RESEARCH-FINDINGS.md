# Research findings — the register

Created 2026-08-11 (docs/RESEARCH-INTEGRITY.md P2, "chantier 1"), after
T1 sweep-reclaim was killed by an instrument regression, not the
market: `analysis/veto22.py` pooled the CVD-confirmed and -unconfirmed
populations into one number and never read the `grade` field that
carried the split — the fact was published in prose (docs/
INTRADAY-V2-SPEC.md, 2026-08-09) and it stopped nothing, because prose
does not execute.

## The rule

`docs/PANEL-FINDINGS.md` tracks product/UX defects; this register
tracks **empirical findings about market behaviour and about
measurement** that a future rewrite of the research pipeline must keep
honoring. Same discipline, transposed: a row does not stay open on
prose. Every row names the test that fails the day a rewrite stops
honoring it — no test, no row. There is no `(à définir)` placeholder
here the way `docs/PANEL-FINDINGS.md` allows for a fresh product
finding: a research finding with no test guarding it is not yet a
finding, it is a comment that will be silently violated exactly like
this one was.

A row leaves `open` only by the same three verdicts PANEL-FINDINGS
uses: **fixed** (superseded by a corrected finding, cites the PR),
**refused** (reason), or the finding is retired because the pipeline
it describes no longer exists (**SUPERSEDED**, said out loud — closed
rows are not written by hand yet, but the convention is reserved now
so it does not need inventing under pressure later).

## Open

| ID | Finding | Evidence | Test |
|---|---|---|---|
| R-01 | CVD confirmation splits sweep-reclaim outcomes: any pass reporting a pooled sweep-reclaim number without the grade split is invalid. | Gate 2.0: 23 confirmed setups at **+0.38R** net/fill vs 62 unconfirmed at **−0.36R** net/fill (docs/INTRADAY-V2-SPEC.md ~L263-277). The 2026-08-11 grid re-test reproduced the identical **23/62** split off the same detector: confirmed (grade B) cleared **7/9** grid cells, unconfirmed (grade C) cleared **0/9**. | `test_calibrate_fails_when_populations_are_pooled_together` |
| R-02 | Instrument-regression class: a rebuilt measurement instrument can silently lose guarantees the previous one had — no test caught it because nothing compared the new instrument against a known prior result. | `veto22.py` (built for round 2.2) lost gate 2.0's confirmed/unconfirmed arm split, and until the 2026-08-11 fix, its own grid mode had no per-regime/per-grade breakdown either — two guarantees dropped across two rewrites of the same family, both invisible until a human asked to see the split again. | `test_calibrate_fails_when_a_population_count_drifts` |
| R-03 | The veto replay measures the **raw arm only** and structurally cannot do otherwise: a veto kills a TRIGGER, never a family's selection thesis. Reading a veto as "this family is dead" is the same false-negative class as R-01, one level deeper — a limitation nobody had stated. | `confluence()` takes its six axes from a live `flow` dict (funding sign/percentile, OI delta, perp CVD, spot/perp divergence); `build_states21`, the replay's state builder, derives nothing but candles (regime, delta distribution, `move6_p90`, session levels). `flow` is therefore always `None` in a replay, and 2.2's "unjudgeable counts UNFAVORABLE" rule caps every replayed setup at 2/6 against `SELECT_MIN=4` — **no setup can ever be SELECTED in a replay**. This matters most where the thesis is selection-first: T2 absorption was frozen out on 0/9 raw cells with its selected twin never measurable. Archived daily flow fingerprints exist but start ~2026-07-30, far short of the 132-session replay window. | `test_every_verdict_states_it_measures_the_raw_arm_only` |
| R-04 | The veto line is DERIVED, not chosen: `mean_raw = f*mean_sel + (1-f)*mean_rejected`, and losses are bounded by the stop, so a positive selected subset is arithmetically impossible only at or below `(1-f)*WORST_NET_R` — -0.875R at an assumed 30% retention, not the -0.15R that was pre-registered. | The old line was ~6x stricter than anything derivable. T1 is the empirical disproof: pooled -0.166R, CVD-confirmed subset +0.109R — a raw mean near -0.2R constrains nothing about a subset. Design error it encoded: severity was placed where KEEPING a family alive was treated as expensive (it is free — a witness arm publishes nothing and rides a $0 cron) instead of at the promotion bar, where the real cost is. `SELECTION_RETENTION` is an assumption, never measured, because the selection layer is forward-only (R-03). | `test_the_veto_line_is_derived_from_its_assumptions` |
| R-06 | **An aggregate must account for every categorical axis its own rows carry.** An axis the producer sets and the aggregate never mentions is R-01 by construction, whatever the family; sub-population counts that do not sum to the population are the same failure wearing arithmetic. Enforced by DISCOVERY, not by a registry of known axes — nobody had registered `grade` either, so a list would have missed it exactly the way the code did. | `replay22` still dropped `grade` when building its rows on 2026-08-11, three days after R-01 was diagnosed and written down: the grid path had received a `--grade` filter, the pooled path never carried the field at all. Prose does not execute — the finding was in the register and the bug was still live in the function the register describes. | `test_the_t1_regression_now_fails_the_build`, `test_a_pooled_aggregate_fails_the_build`, `test_replay22_carries_every_categorical_annotation` |
| R-07 | **A calibration deck must be independent of the instrument it calibrates.** A deck built by freezing today's output is a snapshot: it locks in current bugs with the same confidence as current correctness. Expectations are derived by hand from the geometry, and the cards are hashed so a deck cannot be edited into agreement with a broken resolver. | Building the deck surfaced two disagreements, both of them errors in the hand derivation and not in the resolver (an MAE taken from the wrong candle, an MFE credited to a resolving candle that contributes only its exit price). That is the mechanism working: a snapshot deck would have recorded both silently and certified nothing. | `test_editing_a_card_is_caught_even_when_it_still_resolves`, `test_the_resolver_reproduces_the_golden_deck` |
| R-08 | **An instrument that refetches its dataset on every run cannot be exactly re-calibrated.** P1 demands a rebuilt instrument reproduce a KNOWN result before use; `analysis/backtest_structure.py` fetches `--years 3` from the day it runs, so the window slides and "the same result" is only ever approximate. The consequence is a readability FLOOR: an effect smaller than the drift between two runs is undetectable by this instrument, and nobody had stated that. | The 2026-08-12 P3 re-measurement control read n=64 / −0.227R net against a recorded n=65 / −0.240R — within one trade and 0.013R, explained by thirteen extra days of tape. The re-measured effect was 0.352R, twenty-seven times the drift, so the reading held. A smaller one would not have, and the run would have looked identical. | `test_the_backtest_states_its_calibration_floor` |
| R-09 | **A green suite proves the code works on FIXTURES.** A feature whose input comes from another part of the system can ship dead and stay dead, because the tests write that input themselves. Any feature reading a produced artefact needs a PRODUCTION probe before it counts as shipped. | The gamma family-selector shipped 2026-08-11 reading `briefs/{today}-{asset}.state.json` — a file written only on full-brief days (Mon/Thu). Three weekdays in five it returned None, so the selector blocked nothing and the spot-premium axis was permanently unjudgeable. Every test passed; every test wrote the file. A production probe an hour later printed `BTC {'gamma': None}` with the window open. Second lesson, from the reader: the fix is not a staler artefact but the LIVE data — the corrected version fetches Deribit and Coinbase directly, hourly-cached, with the brief as a labelled fallback. | `test_the_day_context_uses_TODAY_data_not_the_last_brief`, `test_the_card_records_which_source_answered` |
| R-05 | UNREADABLE is not FAILING: a grid cell under the N floor carries no verdict and must leave the denominator, never be scored as a loss. A family with no readable cell dies of DEBIT, which a replay can legitimately establish — not of expectancy, which it cannot. | Scoring thin cells as failures was 2.2's "unjudgeable counts UNFAVORABLE" rule imported into a context where it INVERTS the intended safety direction: the rule makes live selection conservative (good), but in a veto it makes a KILL more likely on missing evidence (the R-01/R-03 false-negative class again). Measured cost: T2 absorption read 3/9 cells (33%, VETOED) under the old counting and 6/6 readable cells (100%, ALIVE) under the corrected one — the three excluded cells were n=19, 15 and 10. | `test_grid_veto_thin_cells_leave_the_denominator` |

## Fixed

| ID | Finding | Fixed | Test |
|---|---|---|---|
