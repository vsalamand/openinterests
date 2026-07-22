# Liquidation estimate map (roadmap B4) — build report

**Date:** 2026-07-22
**Branch:** `liquidations` (off `main`)

## What changed

- `src/openinterests/data/adapters/binance.py`: added
  `fetch_oi_hist(period="1h", from_ts=None, to_ts=None, *, symbol="BTCUSDT", getter=get_json) -> list`
  — same `openInterestHist` endpoint as the existing `fetch_oi`, but emitting `sumOpenInterest` (**BTC**) as
  `oi_btc` instead of `sumOpenInterestValue` (USD). `fetch_oi` itself is untouched (perps' `oi_btc` still
  derives from the USD-notional fetch, as before).
- `src/openinterests/data/compute/liquidations.py` (new): `build_liquidations(oi_1h, candles_1h, spot) -> dict | None`.
  Ports `BTCEdge/scripts/liq_estimate.py`'s tier math verbatim — `TIERS = [(10,.40),(25,.30),(50,.20),(100,.10)]`,
  `MM = 0.005`, `BUCKET = 250`. For each hourly OI *build* (`d = oi[i] - oi[i-1] > 0`), match the hour's candle
  by timestamp, `entry = (open+close)/2`, `is_long = close >= open`; project `qty = d*w` onto each tier's
  liquidation price (`entry*(1-1/lev+MM)` long / `entry*(1+1/lev-MM)` short), keep only prices on the correct
  side of spot, bucket to the nearest $250. Output: `long_clusters`/`short_clusters` (top-5 by size, `{price,btc}`),
  scalar `top_long_price/btc` and `top_short_price/btc` (`None` if that side is empty). **`estimate: True`
  always** — this is the honesty flag. None-safe: `oi_1h` falsy/len<2 or `candles_1h` falsy → `None` (an honest
  gap, not an empty/fabricated block). Clock-free, stdlib only.
- `src/openinterests/data/assemble.py`: added `oi_1h = safe("oi_1h", ...)` (7-day window, period=1h); if both
  `oi_1h` and `c1h` are present, `state["liquidations"] = safe("liquidations_compute", ...)`. Non-critical —
  a fetch or compute failure omits only `liquidations`, leaving perps/spot/structure intact.
- `src/openinterests/renderers/audit.py`: new `LIQUIDATIONS` block in `READINGS` — `top_long_price` ("Largest
  long-liq cluster (est)"), `top_long_btc` ("~size (est BTC)"), `top_short_price` ("Largest short-liq cluster
  (est)"), `top_short_btc` ("~size (est BTC)"). **Every one of the 4 readings is a hardcoded string containing
  the word "estimate"** (e.g. `"longs liquidate below spot — estimate, not observed"`), following the
  Positioning block's `READINGS` structure.
- `scripts/record_fixtures.py`: added the `binance_oi_1h.json` capture line for the record. `main()` was **not**
  run as part of this build.

## CRITICAL HONESTY CONSTRAINT — verified

- The state block always carries `estimate: True` when present (`compute/liquidations.py`, enforced by
  `test_build_liquidations_*` in every branch, including the empty-clusters case).
- Every audit reading for the Liquidations block contains "estimate" — enforced by a dedicated test
  (`tests/test_audit.py::test_liquidations_readings_all_say_estimate`) that walks the rendered markdown rows
  for the `#### Liquidations` section and asserts `"estimate" in reading.lower()` for each one. This test would
  fail immediately if a future edit dropped the word from any reading.
- Nothing in the copywriter/generator pipeline was touched — the estimate surfaces only through the audit table
  and the pointer index, both hard-labeled.

## Hand-verified cluster test

`tests/data/test_liquidations.py::test_build_liquidations_long_build_tier_math_hand_verified`: a single hourly
OI build of 100 BTC on a flat candle (`open=close=100000` → `entry=100000`, `is_long=True`), spot=100000:

| Tier | qty = d·w | lp = entry·(1 − 1/lev + 0.005) | bucket |
|---|---|---|---|
| 10x | 100·0.40 = 40 | 100000·0.905 = 90500 | 90500 |
| 25x | 100·0.30 = 30 | 100000·0.965 = 96500 | 96500 |
| 50x | 100·0.20 = 20 | 100000·0.985 = 98500 | 98500 |
| 100x | 100·0.10 = 10 | 100000·0.995 = 99500 | 99500 |

Asserted `long_clusters == [{"price":90500,"btc":40.0}, {"price":96500,"btc":30.0}, {"price":98500,"btc":20.0}, {"price":99500,"btc":10.0}]`
(sorted descending by size), `top_long_price/btc == (90500, 40.0)`, `short_clusters == []`. A mirrored short-build
test verifies the short-side formula (`lp = entry·(1+1/lev−0.005)`) by hand the same way. Additional tests cover:
tier exclusion when `lp` lands on the wrong side of spot, hour-with-no-matching-candle skip, top-5 truncation +
sort order, and the three `None` cases (empty oi, single-point oi, empty candles) vs. the "all-negative-deltas"
case (valid inputs, zero builds → present block, empty clusters, `estimate: True`).

## Fixtures — no drift

Captured **only** `tests/data/fixtures/binance_oi_1h.json` via a targeted one-off Python fetch (`openInterestHist`,
`symbol=BTCUSDT`, `period=1h`, `limit=170` → 170 rows), not via `record_fixtures.py`'s `main()`. Reused the
existing `binance_klines_1h.json` for candles.

```
git diff --stat main -- tests/data/fixtures/ tests/fixtures/
 tests/data/fixtures/binance_oi_1h.json | 1192 ++++++++++++++++++++++++++++++++
 1 file changed, 1192 insertions(+)
```

Only the new fixture differs from `main` — every pre-existing fixture is byte-identical. No `git checkout`
restore was needed.

## Live smoke (real Binance data, `OI_LIVE=1`)

```
PYTHONPATH=src python3 -c "from openinterests.data.assemble import assemble_state; import time; print(assemble_state(now_ts=int(time.time()))['liquidations'])"
```

`estimate: true`, `spot ≈ 65,690`, `gaps: None`. Top long cluster **63,750** (~1,049 BTC est.) — below spot;
top short cluster **67,000** (~940 BTC est.) — above spot. Sane on both counts (longs below, shorts above).
`tests/data/test_fetch_live.py` (opt-in `OI_LIVE=1`) now asserts this shape generically: `estimate is True`,
every long-cluster price `< spot`, every short-cluster price `> spot`, or (if the block is absent) a gap
mentioning `oi_1h`/`liquidations`. Ran it live: **1 passed**.

## Testing

- `tests/data/test_binance.py`: +3 tests for `fetch_oi_hist` (fixture parsing to `{t, oi_btc}`, URL construction
  with `period`/`startTime`/`endTime`, default `period="1h"`).
- `tests/data/test_liquidations.py` (new): 9 tests — hand-verified long/short tier math, negative/zero-delta
  skip (empty clusters, `estimate: True`), missing-candle skip, tier-exclusion-beyond-spot, top-5 truncation +
  sort order, three `None`-safety cases.
- `tests/data/test_assemble.py`: +3 tests — `liquidations` block present with the exact expected key set on the
  happy path; an `oi_1h` fetch failure omits only `liquidations` (perps/spot/structure survive, using the
  untouched `period=1d` oi fetch); a malformed `oi_1h` payload (compute failure) does the same.
- `tests/test_audit.py`: +4 tests — Liquidations block renders with the expected labels/values, **every rendered
  reading in the block contains "estimate"** (dedicated honesty-constraint test), block skipped cleanly when
  `liquidations` is absent from state.
- `tests/data/test_conformance.py`, `tests/data/test_fetch_cli.py`, `tests/test_generate_cli.py`,
  `tests/data/test_fetch_live.py`: fake getters extended additively to distinguish `period=1h` (new fixture)
  from the existing `period=1d` `openInterestHist` fetch, so `assemble_state`'s new unconditional fetch doesn't
  fall through to `raise AssertionError(url)`. `test_conformance` unchanged in substance — additive, no spine
  pointer references `liquidations`, so `missing` stays empty.

## Suite count

`PYTHONPATH=src python3 -m pytest tests/ -q` → **233 passed, 3 skipped** (was 215 passed, 3 skipped before this
build — net +18 new tests, zero regressions). The 3 skipped are the pre-existing opt-in live tests
(`OI_LIVE`/`ANTHROPIC_API_KEY` gated); one of them (`test_fetch_live.py`) was run manually with `OI_LIVE=1` above
and passed.

## Confirmation

- Only `binance_oi_1h.json` was added to fixtures; every other fixture is byte-identical to `main`.
- Every liquidation reading in the audit table contains the word "estimate", enforced by a test that would fail
  on regression.
- The `liquidations` state block always carries `estimate: True` when present; it is never emitted without that
  flag (verified across all branches, including the empty-clusters "no builds this window" case).
