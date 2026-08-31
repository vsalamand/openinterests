# OpenInterests — Order-Book Walls (Time-Weighted, Anti-Spoofing) — Design

**Date:** 2026-07-22
**Status:** Approved (autonomous build — roadmap B5, "order book walls", lowest priority). Ports `BTCEdge/scripts/orderbook_walls_tw.py`.

---

## 1. Purpose

Resting order-book liquidity ("walls") tells the level map where supply/demand sits — but a single snapshot is **misleading**: spoofers post large orders they cancel before execution. The anti-spoofing signal is **persistence**: sample the book N times over a short window, and a wall present in all N snapshots is real liquidity; one present in 1/N is probable spoofing. Add a new **`orderbook`** block carrying the time-weighted walls **with a stability flag**. Free/keyless Binance spot depth.

**Honesty:** a wall's `stable` flag (`seen == samples`) is the trust signal. Unstable walls are labeled "possible spoofing" in the audit reading — never presented as firm liquidity.

---

## 2. Architecture — pure compute + injectable-sleeper sampler

The sampling must NOT block the assemble pass for minutes, and must NOT sleep in tests. So split I/O from math:

- **`compute/orderbook.py`** (new, PURE — no I/O, no sleep): `build_orderbook_walls(snapshots, *, bucket=100, rng=0.05) -> dict`. Takes a **list** of depth dicts (`[{"bids": [[px,qty],...], "asks": [...]}, ...]`) already fetched, computes the time-weighted clusters + persistence. Fully deterministic/testable.
- **`adapters/binance.py`**: `fetch_depth(*, symbol="BTCUSDT", limit=5000, getter=get_json) -> {"bids":[[px,qty]...], "asks":[...]}` (single snapshot, spot `api.binance.com/api/v3/depth`), and `fetch_depth_samples(samples=5, interval_s=2, *, symbol="BTCUSDT", limit=5000, getter=get_json, sleeper=time.sleep) -> list[depth]` — calls `fetch_depth` `samples` times, `sleeper(interval_s)` between (NOT after the last). `sleeper` is injectable so tests pass `lambda _: None`.
- **`assemble.py`**: gains a `sleeper=time.sleep` parameter (additive default). `depth = safe("depth", lambda: binance.fetch_depth_samples(getter=getter, sleeper=sleeper)); if depth: state["orderbook"] = safe("orderbook_compute", lambda: build_orderbook_walls(depth))`. Live runs use the real 5×2s (~8s) window; tests pass `sleeper=lambda _: None`.

---

## 3. Compute (verbatim method from BTCEdge)

`BUCKET=100`, `RANGE=0.05`. For each snapshot: `mid = (best_bid + best_ask)/2`; for each side, bucket levels within `abs(px-mid)/mid <= RANGE` into 100$ buckets (sum qty). Accumulate per-bucket qty lists across snapshots. Then per bucket: `avg = sum(qtys)/samples` (time-weighted — absent snapshot counts as 0), `seen = len(qtys)`, `stable = (seen == samples)`. Top-4 buckets per side by `avg`.

`mid` reported = mean of the per-snapshot mids.

---

## 4. New `orderbook` block

`orderbook: { mid, samples, bid_walls: [{price, btc, seen, stable}], ask_walls: [...], top_bid_wall_price, top_bid_wall_btc, top_bid_wall_stable, top_ask_wall_price, top_ask_wall_btc, top_ask_wall_stable }`
- `bid_walls`/`ask_walls` — up to 4 each, sorted by `btc` (the time-weighted avg) descending.
- `top_*_wall_*` — the single largest wall each side (scalar, for audit + pointer index). `None` if that side empty.

---

## 5. Audit (`renderers/audit.py`)

New **Order book** block in READINGS: `top_bid_wall_price` "Largest bid wall (support)", `top_bid_wall_btc` "~size (BTC, time-weighted)", `top_bid_wall_stable` "bid-wall persistence" (True → "stable across snapshots" / False → "unstable — possible spoofing"), and the ask-side mirror ("resistance"). The `stable` reading carries the anti-spoofing honesty.

---

## 6. Fixtures — AVOID THE DRIFT TRAP

Capture ONLY `tests/data/fixtures/binance_depth.json` (one `api/v3/depth?symbol=BTCUSDT&limit=5000` snapshot) via a targeted one-off, **TRIMMED to ~500 levels per side** (levels within ±5% of mid, plenty of headroom — the raw 5000-level payload is huge). Add the capture line to `record_fixtures.py`. `git status` must show no other fixture modified. In tests, the fake getter returns this one depth fixture for every `/depth` call (so the assemble path sees a stable 5/5 wall).

---

## 7. Testing

- `binance`: `fetch_depth` parses bids/asks; `fetch_depth_samples` with a fake getter + `sleeper=lambda _: None` returns a list of the requested length and does NOT sleep.
- `compute/orderbook`: hand-built snapshot list — a wall in ALL snapshots → `stable True`, `seen == samples`, correct time-weighted avg; a wall in only 2/5 → `stable False`, `seen == 2`, avg = sum/5 (absent counts as 0); levels outside ±5% excluded; top-N ordering; None-safe on empty snapshots.
- assemble: `orderbook` block present on happy path (fake getter serving the depth fixture, `sleeper=lambda _: None`); honest gap — a depth-fetch failure omits only `orderbook`. Update assemble/CLI test call sites to pass `sleeper=lambda _: None` where they exercise the live-fetch path (add the `/depth` branch to their fake getters).
- audit: order-book rows render; the stable/unstable reading strings appear.
- conformance UNCHANGED (exemplar references no orderbook field). Additive getter patches for the `/depth` URL.
- live smoke: real orderbook block — walls within ±5% of mid, sane sizes, stability flags present. (Uses the real ~8s sampling window.)

---

## 8. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| I/O vs math split | **Pure `build_orderbook_walls(snapshots)` + `fetch_depth_samples`** | Compute testable with no sleep/I/O; sampler owns the timing |
| Sleep in tests/assemble | **Injectable `sleeper`, `assemble_state` gains `sleeper=time.sleep`** | Live runs sample for real; tests pass a no-op — no 8s test hang |
| Sample window | **5 × 2s (~8s) default, tunable** | Lighter than BTCEdge's 6×30s but same persistence mechanism; acceptable in a daily-brief assemble; user can bump |
| Anti-spoofing | **`stable = seen == samples`; unstable → "possible spoofing" reading** | The persistence signal is the whole point; honesty in the label |
| Depth source | **Binance spot `api/v3/depth` limit=5000, trimmed fixture** | Free/keyless; matches BTCEdge |
| Copywriter | **No change** | Auto-surfaced via pointer index + audit table |
| Fixtures | **Capture ONLY `binance_depth.json` (~500 lvl/side)** | Avoid drift; raw 5000-level payload too large |

---

*End of design — order-book walls.*
