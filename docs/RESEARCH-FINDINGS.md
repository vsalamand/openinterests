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

## Fixed

| ID | Finding | Fixed | Test |
|---|---|---|---|
