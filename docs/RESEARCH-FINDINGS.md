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
| R-05 | UNREADABLE is not FAILING: a grid cell under the N floor carries no verdict and must leave the denominator, never be scored as a loss. A family with no readable cell dies of DEBIT, which a replay can legitimately establish — not of expectancy, which it cannot. | Scoring thin cells as failures was 2.2's "unjudgeable counts UNFAVORABLE" rule imported into a context where it INVERTS the intended safety direction: the rule makes live selection conservative (good), but in a veto it makes a KILL more likely on missing evidence (the R-01/R-03 false-negative class again). Measured cost: T2 absorption read 3/9 cells (33%, VETOED) under the old counting and 6/6 readable cells (100%, ALIVE) under the corrected one — the three excluded cells were n=19, 15 and 10. | `test_grid_veto_thin_cells_leave_the_denominator` |

## Fixed

| ID | Finding | Fixed | Test |
|---|---|---|---|
