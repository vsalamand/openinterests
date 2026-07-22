# Swing detection + AVWAP compute — report

## Pivot algorithm (`compute/swings.py`)

`recent_swings(candles, k=5)` scans every index `i` in the valid pivot range
`[k, len-1-k]` (each candidate needs `k` bars of confirmation on both sides).
For each `i` it takes the window `candles[i-k : i+k+1]` and checks:

- **pivot high** if `candles[i]["h"]` equals `max(h for the window)` —
  strict-or-equal, so ties count as a valid pivot.
- **pivot low** if `candles[i]["l"]` equals `min(l for the window)`.

The loop runs left-to-right and simply overwrites `pivot_high`/`pivot_low`
whenever a later index also qualifies, so the last assignment wins — i.e. the
function naturally returns the **most recent** (largest-index) confirmed
pivot of each kind without needing a second pass. Returns `None` if
`len(candles) < 2*k+1` (no valid index range) or if either kind has zero
qualifying pivots.

One subtlety caught by TDD: with all-equal candles (or any run of ties along
a flat baseline), *every* point in range is technically a pivot under
strict-or-equal, so the most-recent one wins — this is intentional, not a
bug, and is asserted directly in
`test_recent_swings_default_k_ties_count_as_pivots`. The "single clear pivot"
test therefore uses strictly monotonic highs/lows on each side of the target
index so no other index ties for the extremum.

## AVWAP (`compute/avwap.py`)

`avwap_from(candles, anchor_index)` returns a list the same length as
`candles`. Indices before the anchor are `None`. From the anchor onward it
keeps a running `Σ(tp·v)` and `Σ(v)` (`tp=(h+l+c)/3`, `v` taken from an
already-computed `"v"` key if present, else `vb+vs`) and emits the cumulative
ratio at each step; a zero cumulative volume guards to `None` instead of
dividing by zero.

## Alignment with `candles_4h`

`assemble.py` was refactored so the trimmed 120-candle list (`trimmed_4h`,
the `{t,o,h,l,c,v}` dicts) is built **once** and reused both for
`state["series"]["candles_4h"]` and as the input to `recent_swings` /
`avwap_from`. Because both consumers read the exact same list/order, the two
AVWAP arrays (`from_swing_low`, `from_swing_high`) are index-aligned 1:1 with
`candles_4h` by construction — no separate trimming or re-fetching that could
drift. `avwap_from` reads volume from the trimmed dict's `"v"` field directly
(no `vb+vs` recomputation needed since the trim step already folded it in).

Wiring in `assemble.py`:
```python
sw = safe("swings", lambda: recent_swings(trimmed_4h))
if sw:
    avwap = safe("avwap", lambda: {
        "from_swing_low": avwap_from(trimmed_4h, sw["low"]["index"]),
        "from_swing_high": avwap_from(trimmed_4h, sw["high"]["index"]),
        "anchor_low_t": sw["low"]["t"], "anchor_low_price": sw["low"]["price"],
        "anchor_high_t": sw["high"]["t"], "anchor_high_price": sw["high"]["price"],
    })
    if avwap:
        state["series"]["avwap"] = avwap
```
Both calls are `safe()`-guarded and the outer assignment only happens `if
sw`, so a too-short series (fewer than `2*5+1=11` candles) is an honest gap:
`candles_4h` still persists, `avwap` is simply omitted, no crash. Verified by
`test_series_avwap_absent_when_too_short_for_swings_but_candles_4h_survive`
(fabricates a 5-candle 4h response).

## Testing

- `tests/data/test_swings.py` (new, 4 tests): pivot high/low on a monotonic
  series, `None` on a too-short series, most-recent-pivot-wins with two
  pivots of each kind, and the tie-counts-as-pivot edge case on a flat series.
- `tests/data/test_avwap.py` (new, 4 tests): `avwap[anchor]` equals that
  candle's typical price, a later index matches a hand-computed running
  VWAP, zero-volume guards to `None`, `None` before the anchor, output length
  matches input length.
- `tests/data/test_assemble.py` (+2 tests): happy path asserts
  `state["series"]["avwap"]` has both arrays with `len == len(candles_4h)`
  plus the four anchor fields with correct types; a fabricated 5-candle 4h
  fixture confirms `candles_4h` survives while `avwap` is honestly absent.
- `test_conformance.py`: still green, unmodified (additive change only).

## Suite

`PYTHONPATH=src python3 -m pytest tests/ -q` → **293 passed, 3 skipped**
(283 baseline + 10 new: 4 swings + 4 avwap + 2 assemble).

## Fixture drift

`git status --short` after the full run shows only:
```
 M src/openinterests/data/assemble.py
 M tests/data/test_assemble.py
```
plus the two new compute modules and two new test files (already committed).
No file under `tests/data/fixtures/` was touched — no new fetch, computed
entirely over the already-fetched `c4h`.

## Commits (branch `chart-v2`)

1. `037e89d` — Add swing detection and AVWAP compute (chart v2)
2. `d863bac` — Persist AVWAP series into assembled state (chart v2)
