# Multi-timeframe structure (roadmap B1) — build report

Branch: `multi-tf-structure` (off `main`). TDD throughout, frequent commits.

## What changed

1. **`src/openinterests/data/compute/structure.py`** — `build_structure` gains
   three optional params: `candles_1w=None`, `candles_1M=None`, `now_ts=None`.
   New return fields, each degrading independently:
   - `pwh`/`pwl` — `candles_1w[-2]` high/low (prior completed week); `None` if
     fewer than 2 weekly candles.
   - `pmh`/`pml` — `candles_1M[-2]` high/low; same `None` rule for monthly.
   - `ema_4h` — `{"20","50","200"}` via the existing `_ema_last` on 4h closes.
   - `vp_session` — `vprofile()` over 1h candles at/after
     `_start_of_utc_day(now_ts)` (new clock-free helper); `None` if `now_ts`
     is absent or no candles fall in the current UTC day.
   - `vp_comp30` — `vprofile()` over the full `candles_1h` window; `None` if
     `candles_1h` is empty.
   - `vp_week`'s internal computation now slices `candles_1h[-168:]` before
     calling `vprofile`, preserving its original weekly semantics now that
     `candles_1h` is a much longer (~31d) window shared with `vp_comp30`.
   - All existing keys/values unchanged.

2. **`src/openinterests/data/assemble.py`** — `c4h` window extended to
   `now_ts - 47*_DAY` (was 3d, ~282 4h candles), `c1h` to `now_ts - 31*_DAY`
   (was 7d, ~744 1h candles). Two new `safe()`-guarded fetches, `c1w`
   (`"1w"`, 3-week lookback) and `c1M` (`"1M"`, 3-month lookback), feed
   `build_structure(spot, c1d, c4h, c1h, c1w, c1M, now_ts)`. A weekly or
   monthly fetch failure is an honest sub-gap (only `pwh/pwl` or `pmh/pml`
   omitted); perps/spot/options/macro/stablecoins untouched.

3. **`src/openinterests/renderers/audit.py`** — added
   `pwh/pwl/pmh/pml`, `ema_4h.20/50/200`, `vp_session.poc/val/vah`,
   `vp_comp30.poc/val/vah` to the Structure block of `READINGS` (per design
   §5), each with its label ("Prior-week high", "EMA20 4h", "Session POC",
   "30d-composite POC", etc.).

4. **`scripts/record_fixtures.py`** — 4h limit raised 18→282, 1h limit raised
   48→744; new writes for `binance_klines_1w.json` (limit 10) and
   `binance_klines_1M.json` (limit 6). **Ran live** against Binance to
   re-capture all fixtures (network fetch succeeded, HTTP 200). All four
   fake-getter fixtures used across the test suite
   (`test_assemble.py`, `test_conformance.py`, `test_fetch_cli.py`,
   `test_generate_cli.py`) were patched additively to dispatch
   `interval=1w`/`interval=1M` URLs, since the new fetches are unconditional.

## Testing added

- `tests/data/test_structure.py`: 11 new tests — pwh/pwl and pmh/pml from
  hand-built weekly/monthly candles (and `None`-safety for <2 candles or
  absent input), `ema_4h` matching `_ema_last` math (and all-`None` on short
  4h history), `vp_session` correctly scoped to the current UTC day (proven
  by excluding a heavier-volume prior-day cluster), `vp_session=None` when
  empty/no `now_ts`, `vp_comp30` spanning the full window (and `None` when
  `candles_1h` is empty).
- `tests/data/test_assemble.py`: 3 new tests — happy-path structure gains all
  seven new fields with real values; weekly-fetch failure omits only
  `pwh/pwl`; monthly-fetch failure omits only `pmh/pml` — rest of structure
  intact in both cases.
- `tests/test_audit.py`: 1 new test asserting all 13 new label/value rows
  render in the Structure block of `render_full_data`.
- Conformance (`test_conformance.py`) unchanged in assertions — only its
  fake getter was patched to serve 1w/1M so the unconditional fetch doesn't
  blow up; the exemplar still references none of the new fields.

## Real values from the live fetch (`fetch --asset BTC`)

```
spot_usd  = 65942.1
pdh/pdl   = 66924.1 / 65115.3
pwh/pwl   = 65589.7 / 61806.0     (weekly range  3,783.7)
pmh/pml   = 74070.5 / 58030.0     (monthly range 16,040.5 — wider, as expected)
ema_1d    = {20: 64213, 50: 65109, 200: 73003}
ema_4h    = {20: 65543, 50: 64796, 200: 63544}
vp_week    = {poc: 64100, val: 63700, vah: 65900}
vp_session = {poc: 65900, val: 65800, vah: 66200}
vp_comp30  = {poc: 64100, val: 60200, vah: 65500}
```

Sanity: PWH > PWL, PMH > PML, monthly range wider than weekly range, spot
sits inside the day/vp_session bands, EMAs are all plausible relative to
recent price action (fetch reported 0 gaps across all blocks).

## Full-suite count

`PYTHONPATH=src python3 -m pytest tests/ -q` → **181 passed, 3 skipped**
(was 166 passed, 3 skipped — 15 new tests added, none removed, no
regressions).

## Commits (on `multi-tf-structure`)

- `b9b18ad` — compute/structure.py: new fields + 11 tests
- `4293d50` — assemble.py wiring + extended windows + re-recorded fixtures +
  patched fake getters
- `19c56b5` — audit.py rows + test

No blockers encountered; live Binance endpoints for `1w`/`1M` klines worked
on the first try.
