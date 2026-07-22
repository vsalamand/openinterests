# Roadmap item A — "Full data" audit table + coverage line

Branch: `audit-table` (off `main`). TDD throughout: `tests/test_audit.py` written
first against a not-yet-existing `openinterests.renderers.audit` module
(confirmed red via `ModuleNotFoundError`), then `audit.py` implemented to make
it green, then wired into `long_form.py` / `__main__.py`.

## `audit.py` design

- `render_coverage(state) -> str`: one line, e.g.
  `"Coverage: structure · perps · spot · options · macro · stablecoins — all present."`
  Surveys the 6 primary fetch blocks (`structure, perps, spot, options, macro,
  stablecoins`) — `levels`/`derived`/`referentiels` are rendering aids, not raw
  fetch coverage, so excluded from the survey. Appends `" — missing: ..."` for
  absent blocks, and `" Gaps: " + "; ".join(state["_gaps"])` when `_gaps` is set.

- `render_full_data(state) -> str`: `flatten_state(state)` gives every dotted
  pointer; a `READINGS` table (7 ordered blocks: Structure, Perps, Spot,
  Options, Macro, Stablecoins, Levels — `derived`/`referentiels` skipped per
  spec) maps `"<block>.<suffix>"` → `(label, formatter, reading)`. For each
  field present in the flattened state, emits one markdown-table row per block
  under a `#### <Block>` heading, all under one `### Full data` heading. Absent
  fields are skipped silently (`pointer not in flat: continue`) — this is how
  the CLI-rendered legacy fixture correctly drops `Options`' `max_pain`/
  `oi_front_btc` rows and `Levels`' `best_4h_candle_close` row, since that
  fixture predates the current compute-module field names (see below).
  - `reading` is `None` (blank cell), a static string (e.g. `"fairest price"`
    for `vp_week.poc`), or a callable of the raw value for directional fields
    (funding rich/mild/shorts-paying, OI building/closing, taker
    lifting-offer/hitting-bid, CVD/premium buying-selling/bid-discount, GEX
    long/short gamma, skew puts/calls-bid, NQ/dollar correlation, stablecoin
    supply Δ building/shrinking).
  - Formatters (`_usd`, `_usd_billions`, `_btc`, `_pct`, `_pts`, `_gex`,
    `_plain`, `_raw`) render the value exactly as stored in state (commas,
    original decimal count via `repr()`) — no re-rounding, so every number in
    the table is provably a state value.
  - Labels use lexicon vocabulary; `corr_dxy` is labeled **"Corr
    dollar-index"**, never "DXY" (not in `docs/LEXICON.md`).

- **Transcription note**: the map given in the task uses the *current*
  compute-module field names (`src/openinterests/data/compute/options.py`
  `_FIELDS`, `flow.py`, `context.py`, `levels.py`) — e.g. `max_pain`,
  `oi_front_btc`, `best_4h_candle_close` — which differ from the legacy
  `tests/fixtures/2026-07-16-1228Z-state.json` (`max_pain_jul17`,
  `oi_jul17_btc`, `best_4h_candle_close_jul15`, date-suffixed). I verified this
  by reading the compute modules directly and transcribed the map exactly as
  given (matching current code), not the old fixture. No fields were "authored
  as obviously missing" — the map as given was complete against the current
  schema; I did not add any pointers beyond it.
  - Multi-index field `last_4h_closes.0/1/2` → three explicit rows labeled
    "Last 4h close #1/#2/#3" (oldest→latest), since the map's slash notation
    isn't itself a valid single pointer.

## `long_form.py` changes

`render_long_form(read: Read, state: dict | None = None) -> str` (new optional
param, default `None`, fully backward compatible). The "### Under the hood"
stub is replaced:
- `state is None`: prints only `"Fixed visuals: {kinds}."` when there are
  visuals (nothing at all otherwise) — the false "Full data audit table at the
  bottom" claim is gone entirely, in either branch.
- `state` present: `render_coverage(state)`, then the visuals line, then a
  blank line and `render_full_data(state)` (adds the `### Full data` section).

`__main__.py`: both `_cmd_render` and `_cmd_generate` now call
`render_long_form(read, state)` / `render_long_form(result.read, state)`
(previously state-less calls).

## Snapshot tests

I grepped every test file for the literal stub string ("Full data audit table
at the bottom", "Fixed visuals") and for `render_long_form(` call sites.
**None of `tests/test_long_form_renderer.py`, `tests/test_coverage.py`,
`tests/test_lint_integration.py`, `tests/test_elevated_exemplar.py` pin that
exact stub text** — they only assert `"### Under the hood" in md` (still
true) or don't touch that section at all. So **no snapshot edits were
needed**; removing the false claim didn't break any existing assertion. I
confirmed this empirically: the baseline suite (128 passed/3 skipped) still
passes unmodified after the `long_form.py` change, before `test_audit.py` was
even added.

`tests/fixtures/2026-07-16-1228Z-original-brief.md` (the hand-written
historical reference) still contains the phrase "Full data audit table at the
bottom" in its own body text, but no test pins that specific line — the one
test that reads this file (`test_vendored_lint_passes_original_brief`) just
lints the file as-is (PASS, unaffected — that text sits after "Under the
hood", outside the lint's checked "body"), and `test_coverage.py` only diffs
number-tokens from the section *before* "Under the hood". Left this historical
fixture file untouched since it's a fixed external record, not
generator output, and nothing pins/depends on that line's honesty.

## New tests (`tests/test_audit.py`, 12 tests)

Built a realistic inline `STATE` dict matching current field names (not the
legacy fixture's date-suffixed names) covering all 7 blocks + `_gaps`. Covers:
grouping by block, exact label·value·reading row for a known field
(`perps.funding_8h_pct` → `"Funding 8h (Binance)"` / `"longs paying, mild"`),
skip-absent-field (drop the whole `options` block), no-DXY check,
`render_coverage` present-blocks + `_gaps` + missing-block cases, 3
directional-reading unit tests (funding rich/mild/shorts, GEX +/-, skew
puts-bid/neutral), `render_long_form(read, state)` includes `"### Full data"`,
`render_long_form(read)` (no state) does not falsely claim a table, and a
full end-to-end `brief_lint.py` subprocess run against the rendered brief +
state (PASS).

## Full-suite result

`PYTHONPATH=src python3 -m pytest tests/ -q` → **140 passed, 3 skipped**
(128 baseline + 12 new in `test_audit.py`, 0 regressions).

## Lint

Confirmed both via the new automated test and manually via the real CLI:
```
PYTHONPATH=src python3 -m openinterests render tests/fixtures/2026-07-16-1228Z-read.json \
  --state tests/fixtures/2026-07-16-1228Z-state.json --out /tmp/rendered.md --no-rate
```
→ `PASS ... (LEXICON v0.5)` / `READY: ...`. The rendered brief's "Full data"
table (7 blocks, ~35 rows for that fixture) contains no "DXY", no
predictive/first-person phrasing, and no lexicon-banned terms.

One structural note for future readers of `brief_lint.py`: the lint's checks
1-8 (bans, predictive phrasing, out-of-lexicon acronyms, number-vs-state
diff, etc.) only scan `content.split("Under the hood")[0]` — i.e. everything
from the "### Under the hood" heading onward (coverage line + Full data table
+ footer) is **not** subject to those checks; only check 9 (footer must carry
lexicon version + state path) scans the full file. So technically the audit
table's exact wording isn't lint-enforced today. I still built it fully
lexicon-conformant (real state numbers, no DXY, no banned/predictive
language) per the task's explicit instruction and as good practice, in case
that scan boundary is ever tightened.
