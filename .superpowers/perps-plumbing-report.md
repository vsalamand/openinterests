# Perps Panel — Time-Series Data Plumbing — Report

**Date:** 2026-07-22
**Branch:** `perps-panel`

## 1. `fetch_funding` timestamp fix

`src/openinterests/data/adapters/binance.py::fetch_funding` now returns
`{"t": int(x["fundingTime"]) // 1000, "fr": float(x["fundingRate"])}` instead of
dropping the timestamp. Backward-compatible: `build_perps` only reads `["fr"]`;
`t` is additive. The existing `binance_funding.json` fixture already carried
`fundingTime` on every row, so no fixture edit was needed.

Tests: `tests/data/test_binance.py::test_fetch_funding_maps_timestamp_from_funding_time`
(new), existing `test_fetch_funding_maps_rate` still green.

## 2. `cvd_series` helper

`src/openinterests/data/compute/flow.py::cvd_series(candles) -> list` computes a
running cumulative CVD (`vb - vs`, defaulting missing keys to 0) over an ordered
candle list, emitting `[{"t": c["t"], "cvd": running}]` — same length as input,
1:1 aligned by timestamp.

Tests: `tests/data/test_flow.py` — cumulative sequence on a hand-built candle
list, missing-vb/vs defaults, empty-input edge case.

## 3. Assembler — three new series

`src/openinterests/data/assemble.py`, inside the existing `c4h` series block
(after `candles_4h`/`avwap`), each independently `safe()`-guarded so a single
fetch failure only drops its own key (honest gap), never the rest of `series`:

- `state["series"]["oi_4h"]` — `binance.fetch_oi_hist("4h", now_ts - 20*_DAY, now_ts, getter=getter)`, list of `{t, oi_btc}`.
- `state["series"]["funding_hist"]` — a second, wider `binance.fetch_funding(now_ts - 20*_DAY, now_ts, getter=getter)` call (the existing 3-day `funding` fetch feeding `build_perps` is untouched), list of `{t, fr}`.
- `state["series"]["cvd_4h"]` — `cvd_series(c4h[-120:])`, computed over the **raw** `c4h` slice (which still carries `vb`/`vs`) rather than the trimmed `candles_4h` (which only has `v`), so it aligns 1:1 by timestamp with `candles_4h`.

Gap labels: `"oi_4h"`, `"funding_hist"`, `"cvd_4h"` — each shows up in `state["_gaps"]`
on failure and is asserted in tests.

## 4. Test wiring

Added a `period=4h` branch (returning the new `binance_oi_4h.json` fixture)
alongside the existing `period=1h`/default-`period=1d` branch in the fake
`/openInterestHist` getters in:
- `tests/data/test_assemble.py`
- `tests/data/test_conformance.py`
- `tests/data/test_fetch_cli.py`
- `tests/test_generate_cli.py` (`_live_getter`)

`fetch_funding` is now called twice by the assembler (3-day window for
`build_perps`, ~20-day window for `funding_hist`); both hit `/fundingRate` and
the fake getters return the same `binance_funding.json` fixture for both,
which is fine — no change needed there.

## 5. Fixture capture

Captured **only** `tests/data/fixtures/binance_oi_4h.json` via a targeted
one-off live fetch (`openInterestHist?symbol=BTCUSDT&period=4h&limit=120`,
120 rows). Added the matching capture line to `scripts/record_fixtures.py`
(next to the existing `binance_oi_1h.json` line) but did **not** run
`main()` / the full recorder. `binance_funding.json` needed no changes — it
already contained `fundingTime` on every row.

`git status` after the change: only `scripts/record_fixtures.py`,
`src/openinterests/data/assemble.py`, the four test files above, and the new
`tests/data/fixtures/binance_oi_4h.json` are touched. No existing fixture was
modified.

## 6. Suite

`PYTHONPATH=src python3 -m pytest tests/ -q` → **304 passed, 3 skipped**
(was 295 passed, 3 skipped; +9 new tests: 1 in `test_binance.py`, 3 in
`test_flow.py`, 5 in `test_assemble.py`). `test_conformance` unaffected
(additive-only change, still green).

`cvd_4h` alignment confirmed by
`test_series_cvd_4h_present_and_aligned_to_candles_4h`: same length as
`candles_4h`, and `cvd_4h[i]["t"] == candles_4h[i]["t"]` for every `i`.
