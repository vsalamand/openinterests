# OpenInterests — Liquidation Estimate Map — Design

**Date:** 2026-07-22
**Status:** Approved (autonomous build — roadmap B4, "liquidations"). Ports `BTCEdge/scripts/liq_estimate.py`.

---

## 1. Purpose

There is no free **observed** liquidation feed (Coinglass is paid; the MMT observed-liq key is revoked). BTCEdge instead computed an **estimate**: attribute each hourly OI *build* to longs or shorts by that hour's price direction, project the added notional onto standard leverage tiers, and cluster the resulting liquidation prices. Add a new **`liquidations`** block carrying that estimate — **mandatorily labeled "estimate, not observation"** everywhere it surfaces. Free/keyless Binance.

**This is an ESTIMATE.** The state block carries `estimate: True`; the audit reading and any narration MUST say "estimate". Never present these clusters as observed liquidations.

---

## 2. Method (verbatim from BTCEdge)

Tiers `[(10, 0.40), (25, 0.30), (50, 0.20), (100, 0.10)]`, maintenance margin `MM = 0.005`, bucket `250`.
For each hour `i` (1..N) with OI delta `d = oi[i].oi_btc - oi[i-1].oi_btc`:
- Skip if `d <= 0` (only OI *builds*) or the hour has no matching kline.
- `entry = (open + close) / 2`; `is_long = close >= open` (OI up with price → longs building).
- For each tier `(lev, w)`: `qty = d * w`.
  - long: `lp = entry * (1 - 1/lev + MM)`; if `lp < spot`, add `qty` to `long_liq[round(lp/250)*250]`.
  - short: `lp = entry * (1 + 1/lev - MM)`; if `lp > spot`, add `qty` to `short_liq[round(lp/250)*250]`.

Output: `long_clusters` / `short_clusters` = top-5 buckets by qty (each `{price, btc}`), plus scalar convenience fields for the nearest/largest cluster each side.

---

## 3. New `liquidations` block

`liquidations: { estimate: True, spot, long_clusters: [{price, btc}], short_clusters: [{price, btc}], top_long_price, top_long_btc, top_short_price, top_short_btc }`
- `long_clusters` / `short_clusters` — up to 5 each, sorted by `btc` descending.
- `top_long_*` / `top_short_*` — the single largest cluster each side (scalar, for the audit table + copywriter pointer index). `None` if that side is empty.
- `estimate` — always `True` (the honesty flag).

---

## 4. Sources (Binance, keyless)

- **New:** `GET https://fapi.binance.com/futures/data/openInterestHist?symbol=BTCUSDT&period=1h&limit=170` (~7 days). This is a NEW fetch — the existing `oi` block uses `period=1d`, and its `fetch_oi` emits `sumOpenInterestValue` (USD). Liq needs `sumOpenInterest` (**BTC**).
- **Reuse:** the assembler's `c1h` (1h klines, already fetched, 31-day window) for the per-hour open/close, matched to the OI-hist timestamps. `spot` from the assembler's futures-close spot.

---

## 5. Architecture

- **`adapters/binance.py`**: add `fetch_oi_hist(period="1h", from_ts=None, to_ts=None, *, symbol="BTCUSDT", getter=get_json) -> list[{"t": sec, "oi_btc": float}]` — same `openInterestHist` endpoint as `fetch_oi` but emitting `sumOpenInterest` as `oi_btc` (BTC). (Keep `fetch_oi` untouched — perps.oi_btc stays USD-notional-derived as today.)
- **`compute/liquidations.py`** (new, stdlib): `build_liquidations(oi_1h, candles_1h, spot) -> dict` — port the method above. Match by timestamp: `px = {c["t"]: (open, close) for c in candles_1h}`; iterate `oi_1h` deltas. None-safe: empty/short inputs → `None` (honest gap). Clock-free (no `now_ts` needed — pure delta math).
- **`assemble.py`**: `oi_1h = safe("oi_1h", lambda: binance.fetch_oi_hist("1h", now_ts - 7*_DAY, now_ts, getter=getter))`; `if oi_1h and c1h: state["liquidations"] = safe("liquidations_compute", lambda: build_liquidations(oi_1h, c1h, spot))`. Non-critical honest gap (a fetch/compute failure omits only `liquidations`).
- **`renderers/audit.py`**: new **Liquidations** block in READINGS — `top_long_price` "Largest long-liq cluster (est)" reading "longs liquidate below — estimate", `top_long_btc` "  ~size (est BTC)", `top_short_price` "Largest short-liq cluster (est)" reading "shorts liquidate above — estimate", `top_short_btc` "  ~size (est BTC)". Every reading carries the word **estimate**.

---

## 6. Fixtures — AVOID THE DRIFT TRAP

Do **NOT** run `record_fixtures.py`'s full `main()`. Capture ONLY the one new fixture `binance_oi_1h.json` (openInterestHist period=1h limit=170) via a targeted one-off fetch, and add its capture line to `record_fixtures.py` for the record. Reuse the existing `binance_klines_1h.json` for the klines. `git status` must show no other fixture modified.

---

## 7. Testing

- `binance` adapter: fake getter serving an openInterestHist payload → `fetch_oi_hist` returns `[{t, oi_btc}]` (seconds, BTC float).
- `compute/liquidations`: HAND-BUILT `oi_1h` + `candles_1h` with a known build sequence → assert the exact long/short clusters and tier math (e.g. one long build at entry 100k, 10x → `lp = 100000*(1-0.1+0.005)=90500` bucketed to 90500; qty = d*0.40). None cases: empty oi, all-negative deltas (no builds) → None or empty clusters. `estimate is True` always.
- assemble: `liquidations` block present on happy path; honest gap — an oi-hist fetch failure omits only `liquidations`, leaving perps/spot intact.
- audit: liquidation rows render AND every liquidation reading contains "estimate".
- conformance UNCHANGED (exemplar references no liquidations field). Patch the assemble/conformance/fetch_cli/generate_cli fake getters ADDITIVELY for the new `openInterestHist...period=1h` URL (distinguish from the existing period=1d by the `period=1h` query param).
- live smoke: real liquidations block with sane clusters (long clusters below spot, short clusters above), `estimate True`.

---

## 8. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Observed vs estimate | **Estimate, hard-labeled** | No free observed feed; honesty flag `estimate:True` + "estimate" in every reading |
| OI unit | **New `fetch_oi_hist` emitting `sumOpenInterest` (BTC)** | Clusters are BTC size; `fetch_oi` (USD) stays for perps |
| Klines | **Reuse the assembler's `c1h`** | Already fetched; matched by timestamp — no new kline fetch |
| Method | **Verbatim BTCEdge tiers/MM/bucket** | Proven; deterministic |
| Copywriter | **No change** | Auto-surfaced via pointer index + audit table; the "estimate" label rides in the reading |
| Fixtures | **Capture ONLY `binance_oi_1h.json`** | Avoid re-drifting every source |

---

*End of design — liquidation estimate map.*
