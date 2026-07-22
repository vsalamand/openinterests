# Order-book walls, time-weighted / anti-spoofing (roadmap B5) — build report

**Date:** 2026-07-22
**Branch:** `orderbook-walls` (off `main`)

## What changed

- `src/openinterests/data/adapters/binance.py`: added
  `fetch_depth(*, symbol="BTCUSDT", limit=5000, getter=get_json) -> {"bids":[[px,qty]...], "asks":[...]}`
  (single spot-depth snapshot, `api.binance.com/api/v3/depth`), and
  `fetch_depth_samples(samples=5, interval_s=2, *, symbol="BTCUSDT", limit=5000, getter=get_json, sleeper=time.sleep) -> list`
  — calls `fetch_depth` `samples` times, `sleeper(interval_s)` between snapshots but **not after the last**.
  `sleeper` is injectable so tests never sleep for real.
- `src/openinterests/data/compute/orderbook.py` (new, **pure** — no I/O, no sleep):
  `build_orderbook_walls(snapshots, *, bucket=100, rng=0.05) -> dict | None`. Ports
  `BTCEdge/scripts/orderbook_walls_tw.py` verbatim: for each snapshot, `mid = (best_bid+best_ask)/2`; bucket
  levels within `abs(px-mid)/mid <= rng` into `bucket`-sized price buckets per side; accumulate per-bucket qty
  lists across snapshots; `avg = sum(qtys)/samples` (an absent snapshot counts as 0 — time-weighted), `seen =
  len(qtys)`, `stable = seen == samples`; top-4 buckets per side by `avg`. Reported `mid` is the mean of the
  per-snapshot mids. A snapshot with an empty/missing bid or ask side is skipped (no mid computable for it); if
  *no* snapshot is usable, the whole function returns `None`.
- `src/openinterests/data/assemble.py`: `assemble_state` gains `sleeper=None` (falls back to `time.sleep`
  internally — unchanged default/live behavior). After the liquidations block: fetches 5×2s depth samples and,
  if any came back, computes `build_orderbook_walls` and stores it as `state["orderbook"]`. Non-critical: a
  fetch or compute failure is an honest gap that omits only `orderbook`, leaving every other block intact.
- `src/openinterests/__main__.py`: threaded an additive `sleeper=None` parameter through `main()` →
  `_cmd_fetch`/`_cmd_generate` → `assemble_state`, so tests driving the CLI can inject a no-op sleeper without
  changing real CLI behavior (which still defaults to the real `time.sleep`, per the design's "leave them" for
  actual production runs).
- `src/openinterests/renderers/audit.py`: new **Order book** block in `READINGS` — `top_bid_wall_price`
  ("Largest bid wall (support)"), `top_bid_wall_btc` ("~size (BTC, time-weighted)"), `top_bid_wall_stable`
  ("bid-wall persistence"), and the ask-side mirror ("resistance"). The `stable` readings are value-dependent
  (same pattern as `_ls_reading`/`_divergence_reading` in the Positioning block): `True` → "stable across
  snapshots", `False` → "unstable — possible spoofing" — the anti-spoofing honesty signal.
- `scripts/record_fixtures.py`: added the `binance_depth.json` capture line (trims to 500 levels/side before
  writing). `main()` was **not** run as part of this build.

## The method (verbatim port)

`BUCKET=100`, `RANGE=0.05`. Sample the book N times over a short window. For each snapshot, cluster levels
within ±5% of that snapshot's mid into $100 buckets (sum qty per bucket). Time-weight-average each bucket's qty
across all N snapshots (`sum(qtys)/N` — a bucket absent from a snapshot contributes 0, pulling its average
down). A bucket present in **every** snapshot (`seen == samples`) is `stable` — real resting liquidity. A
bucket seen in only some snapshots is probable spoofing (an order posted and cancelled before it could ever
execute) and is explicitly labeled "possible spoofing" wherever it surfaces in the audit table.

## Persistence test — the anti-spoofing core

`tests/data/test_orderbook.py::test_wall_present_in_all_snapshots_is_stable_with_correct_avg`: a 10 BTC bid wall
present in all 5 hand-built snapshots → `seen == 5`, `stable is True`, `avg == 10.0`.

`tests/data/test_orderbook.py::test_wall_present_in_only_two_of_five_is_unstable_with_time_weighted_avg`: the
same 10 BTC wall present in only 2 of 5 snapshots (absent in the other 3, which quote a different bucket
entirely) → `seen == 2`, `stable is False`, `avg == 4.0` (`(10+10)/5` — the 3 absent snapshots pull the average
down instead of being excluded from the denominator). This is the exact mechanism that separates real liquidity
from a spoofed order that gets cancelled before the next sample.

Additional coverage: levels outside ±5% of mid excluded; top-4 ordering by `btc` descending; `None` returned on
empty snapshot list; a snapshot missing one side is skipped but doesn't poison the rest; mid = mean of
per-snapshot mids; tunable `bucket`/`rng`.

## Fixtures — no drift

Captured **only** `tests/data/fixtures/binance_depth.json` via a targeted one-off Python fetch
(`api/v3/depth?symbol=BTCUSDT&limit=5000` → 5000 levels/side), trimmed to **500 levels/side** before writing
(well within the ±5% bucketing range used downstream). Not captured via `record_fixtures.py`'s `main()` (the
capture line was added to the script but `main()` was never invoked).

```
git status --short tests/data/fixtures/ tests/fixtures/
```
returns empty after the build — every pre-existing fixture is byte-identical to `main`; only the new
`binance_depth.json` was added (committed in the first commit of this branch). No `git checkout` restore was
needed.

## Sleeper injection — no test hangs

`assemble_state`'s new `sleeper` defaults to `None` → real `time.sleep` (unchanged live behavior: 5 samples,
2s apart, ~8s window). Every test that reaches `assemble_state` (or `main()`'s fetch/generate commands) through
a fake getter now passes `sleeper=lambda _: None` explicitly:
`tests/data/test_assemble.py` (all 27 call sites, +3 new), `tests/data/test_conformance.py` (2 call sites),
`tests/data/test_fetch_cli.py` (2 call sites via `main()`), `tests/test_generate_cli.py` (3 live-fetch call
sites via `main()`). `tests/data/test_fetch_live.py` (opt-in, `OI_LIVE=1`) is left on the real default sleeper
by design — it's meant to sample the actual live window. A dedicated test
(`test_depth_samples_use_injected_sleeper_not_real_time_sleep`) asserts the injected sleeper is called
`[2, 2, 2, 2]` (5 samples, 4 sleeps, none after the last) to prove the plumbing is wired end to end, not just
present in the signature.

Every fake getter that exercises the live assemble/CLI path (`test_assemble`, `test_conformance`,
`test_fetch_cli`, `test_generate_cli`'s `_live_getter`) got an additive `/api/v3/depth` branch returning the
new fixture.

## Testing

- `tests/data/test_binance.py`: +4 tests — `fetch_depth` parses bids/asks and builds the correct URL;
  `fetch_depth_samples` returns the requested length and sleeps exactly `samples-1` times with the configured
  interval (not after the last).
- `tests/data/test_orderbook.py` (new, 10 tests): stable-wall time-weighted avg, unstable-wall time-weighted
  avg (absent = 0), out-of-range exclusion, top-4 ordering, `None` on empty input, mid = mean of per-snapshot
  mids, top-wall scalars reflect the largest wall each side, a snapshot missing one side is skipped without
  poisoning the rest, whole result is `None` when no snapshot is usable, tunable bucket/range.
- `tests/data/test_assemble.py`: +4 tests — `orderbook` block present with the exact expected key set on the
  happy path (all walls stable since the fake getter serves the same fixture every sample); a depth-fetch
  failure omits only `orderbook`; a depth-compute failure (empty book) omits only `orderbook`; the injected
  sleeper is actually invoked 4 times with interval 2.
- `tests/test_audit.py`: +4 tests — Order book block renders with expected labels/values; `stable=True` →
  "stable across snapshots"; `stable=False` → "unstable — possible spoofing"; block skipped cleanly when
  `orderbook` is absent from state.
- `tests/data/test_conformance.py`: unchanged in substance (additive `/depth` branch only) — no spine pointer
  references `orderbook`, so `missing` stays empty; both tests still pass.
- `tests/data/test_fetch_live.py` (opt-in `OI_LIVE=1`): extended with orderbook assertions — walls within
  ±5% of mid (plus bucket slack), non-negative sizes, `stable` is a bool when a wall exists, or a gap mentions
  `depth`/`orderbook` when the block is absent. Not run live in this build (no network access here); left
  correctly `skipped` in the default suite.

## Suite count + runtime

`PYTHONPATH=src python3 -m pytest tests/ -q` → **255 passed, 3 skipped** (was 233 passed, 3 skipped before this
build — net +22 new tests, zero regressions), runtime **~1.5–1.8s**, essentially unchanged from the ~1.6s
baseline. No 8s hang anywhere — confirms the injectable sleeper reaches every live-path test call site.

## Confirmation

- Only `binance_depth.json` was added to fixtures; every other fixture is byte-identical to `main`
  (`git status --short` on the fixtures dirs returns empty after the build).
- No test in the default suite sleeps for real: every `assemble_state`/`main()` call reachable through a fake
  getter passes `sleeper=lambda _: None` (or a spy), and a dedicated test asserts the sleeper is actually
  invoked with the right cadence, not just accepted and ignored.
- The `stable` flag is the anti-spoofing honesty signal end to end: computed once in
  `compute/orderbook.py` (`seen == samples`), never re-derived or approximated elsewhere, and every rendered
  reading built from it says "stable across snapshots" or "unstable — possible spoofing" — never presented as
  firm liquidity when unstable.
