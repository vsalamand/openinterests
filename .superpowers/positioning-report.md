# Positioning (roadmap B2) — build report

**Date:** 2026-07-22
**Branch:** `positioning` (off `main`)

## What changed

- `src/openinterests/data/adapters/binance.py`: added `fetch_long_short(period="4h", *, symbol="BTCUSDT", getter=get_json) -> {"account","position","global"}`
  (3 GETs to `fapi.binance.com/futures/data/{topLongShortAccountRatio,topLongShortPositionRatio,globalLongShortAccountRatio}?symbol=BTCUSDT&period={period}&limit=2`,
  each parsed as `float([-1]["longShortRatio"])`) and `fetch_futures_prices(*, getter=get_json) -> list`
  (GET `fapi.binance.com/fapi/v1/ticker/price`, raw list passthrough). No error handling — `HttpError` bubbles to the caller's `safe()`.
- `src/openinterests/data/compute/positioning.py` (new): `build_positioning(ls, futures_prices, spot, now_ts) -> dict`.
  Divergence ported verbatim from BTCEdge: `(account>1) != (position>1) or abs(account-position) > 0.5`.
  Basis: regex `BTCUSDT_(\d{6})$`, expiry via `strptime(...,"%y%m%d")` (UTC), `days = (expiry-now).days`, keep `days>3`,
  `ann = (price/spot-1)*365/days`, pick nearest expiry; `basis_*` all `None` if no qualifying quarterly or falsy spot.
  Rounds `ls_*` to 2dp, `basis_annualized_pct` to 2dp (of the `*100` percentage). None-safe throughout.
- `src/openinterests/data/assemble.py`: added `ls = safe("ls", ...)` and `fut = safe("futures_prices", ...)` fetches;
  `if ls: state["positioning"] = safe("positioning_compute", lambda: build_positioning(ls, fut or [], spot, now_ts))` —
  non-critical, honest gap (an L/S failure omits only `positioning`; a futures-prices failure leaves `ls_*` populated
  with `basis_*` all `None`).
- `src/openinterests/renderers/audit.py`: new `POSITIONING` block in `READINGS` — `ls_account`/`ls_position`/`ls_global`
  ("net long"/"net short" reading), `ls_divergence` ("accounts vs big capital split"/"aligned"), `basis_annualized_pct`
  ("contango, carry positive"/"backwardation"/"flat").
- `scripts/record_fixtures.py`: added capture lines for the 4 new fixtures (for the record only — `main()` was **not**
  run as part of this build; see fixtures section below).

## Fixtures (captured via targeted one-off, not `record_fixtures.main()`)

New files, all real Binance data captured 2026-07-22 ~10:50Z:
- `tests/data/fixtures/binance_ls_account.json`
- `tests/data/fixtures/binance_ls_position.json`
- `tests/data/fixtures/binance_ls_global.json`
- `tests/data/fixtures/binance_futures_prices.json` (trimmed to `BTCUSDT` + `BTCUSDT_*` quarterly symbols only — 3 rows
  kept out of a much larger full list)

`git status` after capture showed **only these 4 new files** — no existing fixture was modified. No `git checkout`
restore was needed.

## Real values captured (reality check)

- `ls_account` (top-trader accounts) = **1.2056**
- `ls_position` (top-trader positions) = **1.4563**
- `ls_global` (all accounts) = **1.0678**
- divergence = **False** (both sides net-long, gap 0.25 < 0.5)
- nearest quarterly = `BTCUSDT_260925` (~64 days out), spot ≈ 66,035, futures ≈ 66,548 → basis ≈ **+4.4% annualized**
  (mild contango — reasonable carry for a ~2-month BTC quarterly)

## Live smoke test

`PYTHONPATH=src python3 -m openinterests fetch --asset BTC --out /tmp/BTC-b2.json` → `gaps=0`, `positioning` block present:

```json
{
  "ls_account": 1.21,
  "ls_position": 1.46,
  "ls_global": 1.07,
  "ls_divergence": false,
  "basis_annualized_pct": 4.39,
  "basis_days": 64,
  "basis_symbol": "BTCUSDT_260925"
}
```

All values sane: L/S ratios within the expected 0.5–3 band, basis a small single-digit annualized percentage.
`record_fixtures.py`'s `main()` was **not** run after this check.

## Testing

- `tests/data/test_binance.py`: +5 tests for `fetch_long_short` (fixture parsing, URL construction, period param,
  default period) and `fetch_futures_prices` (raw passthrough, URL).
- `tests/data/test_positioning.py` (new): 14 tests — divergence boundaries (both-long aligned, split sides, both-long
  gap>0.5, both-long gap==0.5 boundary (false), both-short gap>0.5), basis formula against the known live quarterly,
  nearest-expiry selection among two quarterlies, non-quarterly symbols ignored, `None` cases (expiry ≤3 days, no
  quarterly symbols, spot `None`/falsy, empty futures list). Clock-free via fixed `NOW_TS`.
- `tests/data/test_assemble.py`: +4 tests — happy-path block shape, L/S failure omits only `positioning`,
  futures-prices failure leaves `ls_*` with `basis_*` all `None`, malformed futures-prices payload triggers a
  `positioning_compute` gap (not an `ls` gap) and omits only `positioning`.
- `tests/test_audit.py`: +6 tests — Positioning block renders with net-long/short and contango/backwardation
  readings, divergence-true/false rows, block skipped when absent.
- `tests/data/test_conformance.py`, `tests/data/test_fetch_cli.py`, `tests/test_generate_cli.py`: fake getters
  extended additively for the 4 new URL patterns (`futures/data/topLongShort*`, `futures/data/globalLongShort*`,
  `fapi/v1/ticker/price`) so `assemble_state`'s unconditional new fetches don't hit the `raise AssertionError(url)`
  fallback. Conformance assertions themselves unchanged (`missing` still empty; positioning isn't a spine pointer).

## Suite count

`PYTHONPATH=src python3 -m pytest tests/ -q` → **210 passed, 3 skipped** (was 181 passed, 3 skipped before this
build — net +29 new tests, zero regressions).

## Confirmation

No existing fixture drifted. `git status` after capture and after the full build shows only the 4 new fixture files
plus the intentionally-modified source/test files listed above — every pre-existing fixture is byte-identical to
`main`.
