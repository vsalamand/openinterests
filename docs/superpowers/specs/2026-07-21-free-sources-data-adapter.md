# OpenInterests — Free-Source Data Adapter — Design

**Date:** 2026-07-21
**Status:** Approved design — ready for implementation planning
**Supersedes the fetch layer of:** [MMT-spine plan](../plans/2026-07-20-data-adapters-mmt-spine.md) (built, reviewed, green, but never merged — closed as PR #2).
**Requirements:** [PRD](../../../PRD.md); [read-schema design](2026-07-17-openinterests-read-schema-design.md); [copywriter design](2026-07-20-copywriter-design.md).
**Reverses:** [MMT hybrid sourcing decision](../../decisions/2026-07-20-data-sourcing.md) — see that record's amendment.

---

## 1. Why this exists

The data layer fetches live BTC market data and assembles the `state.json` facts file the
already-merged copywriter/renderer consume. The prior build routed crypto microstructure
through the **MMT Market Data REST API** — but that API needs a **paid subscription** we do
not want to commit to before the product is in real use. (The MMT key Vincent holds is the
`m5_mcp_` full-control **workspace/MCP** token, a different surface that 401s against the
Market Data REST API and is wrong on least-privilege grounds anyway; it has been revoked.)

**Decision:** drop MMT entirely and fetch from the **free, keyless public sources** the
BTCEdge prototype already proved. The whole point of MMT was 20-exchange aggregation and
*observed* liquidations; neither is needed for the daily read (Binance is the dominant venue,
and **no read surfaces a liquidation atom**), so the trade is clean.

**Central bet (already de-risked):** the data layer was built with the *fetch* behind a
seam. Compute, rules, assembler, honest-gaps, conformance, and the CLI are **source-agnostic**
— so switching sources is a fetch-module swap, not a rebuild.

---

## 2. What is reused vs. new

The prior branch (`data-adapters`, closed PR #2) holds reviewed, green implementations of the
source-agnostic modules. They are **ported forward unchanged** onto the fresh `free-sources`
branch (via `git checkout data-adapters -- <path>`), *not* rewritten:

**Reused as-is (or near-as-is):**
- `src/openinterests/data/http.py` — stdlib-urllib `get_json` seam + `HttpError` (**one edit:**
  add a `post_json(url, body, headers, timeout)` sibling — Hyperliquid's `info` endpoint is
  POST-JSON; same mock seam).
- `src/openinterests/data/compute/structure.py` — volume-profile POC/VA, EMAs, PDH/PDL,
  `last_4h_closes`, `day_low/high`, `spot_usd` (unchanged).
- `src/openinterests/data/compute/flow.py` — `build_perps`, `build_spot` (**edits:** (a) drop
  the now-sourceless `liq_24h`; (b) `build_perps` gains an optional `hl` arg → additive
  cross-venue fields, see §3.4).
- `src/openinterests/data/levels.py` — `build_levels/build_derived/build_referentiels` (unchanged).
- `src/openinterests/data/assemble.py` — orchestration + honest gaps (**repointed** to the new
  adapters; adds a `safe()`-guarded Hyperliquid fetch threaded as `hl`; fetch-window logic unchanged).
- `src/openinterests/__main__.py` — the `fetch` subcommand (unchanged; already source-agnostic).
- The conformance test (`tests/data/test_conformance.py`) — unchanged; still proves the
  assembled spine resolves the exemplar's pointers (with the legacy-suffix normalizer).
- Untouched copywriter code: `pointer_index.py`, `read.py`, exemplar, vendored lint, LEXICON.

**Dropped (MMT-specific):** `adapters/mmt.py`, its four `tests/data/fixtures/*.json`,
`tests/data/test_mmt.py`, and the `tests/data/conftest.py` `MMT_API_KEY` autouse fixture (no
key needed anymore).

**New (this design):** three free adapter modules (`binance`, `coinbase`, `hyperliquid`) +
recorded fixtures + tests. The assembler imports and calls them in place of `mmt` — the same
direct-call pattern, no new indirection.

---

## 3. The free sources (all keyless, stdlib urllib)

| Block input | Source | Endpoint | Raw shape emitted (normalized to what compute expects) |
|---|---|---|---|
| candles (1d/4h/1h, spot **and** perp) | Binance | `api.binance.com/api/v3/klines`, `fapi.binance.com/fapi/v1/klines` | `[{t,o,h,l,c,vb,vs}]` |
| open interest | Binance futures | `fapi.binance.com/futures/data/openInterestHist` | `[{t,c}]` |
| funding | Binance futures | `fapi.binance.com/fapi/v1/fundingRate` | `[{fr}]` |
| coinbase premium | Coinbase | `api.exchange.coinbase.com/products/BTC-USD/candles` | `[{c}]` (24× 1h closes) |
| cross-venue funding + OI | Hyperliquid | `POST api.hyperliquid.xyz/info` `{"type":"metaAndAssetCtxs"}` | `{funding, open_interest_btc, mark_px}` (BTC assetCtx) |

Symbols: Binance `BTCUSDT` (spot + perp), Coinbase `BTC-USD`, Hyperliquid coin `BTC`. All
public, no auth header.

### 3.1 Field/unit normalization — the adapter's real job (and the live-check trap)

The compute expects specific shapes and **units**; the adapter must normalize to them, exactly
as the MMT adapter did. The BTCEdge scripts are the reference for correctness.

- **Binance kline** array is `[openTime(ms), o, h, l, c, volume, closeTime, quoteVol, nTrades,
  takerBuyBase, takerBuyQuote, ignore]`. Map:
  - `t = openTime // 1000` (Binance is ms; our compute is seconds)
  - `o,h,l,c` = indices 1–4 (as floats)
  - `vb = takerBuyBase` (index 9); `vs = volume − takerBuyBase` (taker-sell base)
  - ⇒ `taker_4h = vb/vs` and `cvd = Σ(vb−vs)` fall out of the existing compute unchanged.
- **Open interest** (`openInterestHist`, `period` = `1d`) returns
  `[{sumOpenInterest (BTC), sumOpenInterestValue (USD), timestamp}]`. Emit
  **`c = sumOpenInterestValue` (USD notional)** so the existing `build_perps`
  `oi_now/spot → oi_btc` and the OI-delta stay correct. (Emitting the BTC figure instead
  would silently make `oi_btc` wrong by a factor of `spot` — this is the exact unit bug the
  live smoke test exists to catch.)
- **Funding** (`fundingRate`) returns `[{fundingRate (fraction), fundingTime}]`. Emit
  `fr = fundingRate`; `build_perps` does `×100 → %`. Funding is per-venue by nature (Binance),
  which is what we want.
- **Coinbase candles** (`/candles?granularity=3600`) return `[[time, low, high, open, close,
  volume], …]` (newest-first). Emit `[{c: close}]` oldest-last so `build_spot` reads `[-1].c`.

### 3.2 Cohort/7d and CVD

`cohort_7d.btc` (the fixed multi-day OI build) and `cvd_24h_btc` are computed by the ported
`build_perps`/`build_spot` from the OI window and 24× 1h candle deltas — no source-specific
change. The assembler already fetches the ~8-day OI window and the 7-day 1h window.

### 3.3 Hyperliquid (cross-venue funding + OI)

`POST https://api.hyperliquid.xyz/info`, body `{"type":"metaAndAssetCtxs"}`, returns
`[universe_meta, [assetCtx, …]]`. Locate BTC by its index in `universe_meta.universe` (match
`name == "BTC"`), then read that asset's context:
- `funding` — the **hourly** funding rate (fraction). Hyperliquid funds every hour; Binance
  every 8h — so to compare, the adapter/compute normalizes HL to an **8h-equivalent**:
  `funding_8h_pct_hl = funding × 8 × 100`.
- `openInterest` — in **BTC** (base units). Emit `open_interest_btc = float(openInterest)`.
- `markPx` — HL mark price (float), carried for reference / USD conversion if needed.

The adapter emits a single dict `{funding, open_interest_btc, mark_px}` (not a series — this is
a point-in-time context snapshot).

### 3.4 Cross-venue fields added to `perps` (additive, honest-gap-safe)

`build_perps(candles_4h, oi_1d, funding, spot, *, hl=None)` keeps every existing Binance-derived
field byte-for-byte (so conformance and the read are untouched) and, **only when `hl` is
present**, adds:
- `funding_8h_pct_hl` = `round(hl.funding × 8 × 100, 6)` — HL funding on Binance's 8h basis.
- `funding_divergence_pts` = `round(funding_8h_pct_hl − funding_8h_pct, 6)` — DeFi vs CeFi.
- `oi_btc_hl` = `round(hl.open_interest_btc)`.
- `oi_btc_total` = `oi_btc + oi_btc_hl` — the recovered cross-venue aggregate.

If the Hyperliquid fetch fails, the assembler's `safe()` guard records a `_gaps` entry and
passes `hl=None`; `perps` still builds from Binance with the four cross-venue fields simply
absent. No existing field changes. These fields are **not yet consumed by any read** — they
wait for a copywriter lexicon/exemplar update (tracked as the fast-follow), and that is an
accepted, logged YAGNI exception justified by "recover aggregation now that it's free."

---

## 4. Honest gaps (unchanged contract)

Each fetch stays wrapped in the assembler's `safe(...)` guard: a failing source records a
`_gaps` entry and omits only its dependent block(s); no other block is dropped; `_gaps` is
absent when empty. `build_*` compute still runs after the gate that guarantees its inputs are
present. No new exception type may escape the guarded fetch. (The prior review's accepted
note — compute runs outside `safe()`, so a *200-OK-but-malformed* payload could raise — is
carried over as a known minor, still in-spec.) **Hyperliquid is a non-critical add-on:** its
`safe()` failure drops only the four cross-venue fields (§3.4) — the whole `perps` block and
every read-consumed metric survive on Binance alone.

---

## 5. Scope

**In scope (this plan):** the microstructure **spine** —
`structure`, `perps`, `spot`, `levels`, `derived`, `referentiels`, `ts` — from Binance +
Coinbase, plus **Hyperliquid cross-venue funding/OI fields** on `perps` (§3.4). This covers the
exact set the gold read consumes (minus `options`) and additively recovers cross-venue aggregation.

**Out of scope (still deferred, each its own later plan):** Deribit options
(`options.*` — the read *does* use `flip`/`max_pain`, so this is the next plan), Yahoo macro,
DefiLlama stablecoins, observed liquidations, multi-asset, scheduling, the X renderer.

---

## 6. Testing

Same discipline as the MMT build — mock the `http` boundary; no network in the default suite:

| Test | Approach |
|---|---|
| `binance` adapter | mock `get_json` with **recorded** Binance kline/OI/funding JSON fixtures; assert the `{t,o,h,l,c,vb,vs}` / `{t,c}` / `{fr}` normalization incl. the ms→s and USD-OI unit conversions |
| `coinbase` adapter | recorded Coinbase candle fixture → `[{c}]` oldest-last |
| `hyperliquid` adapter | mock `post_json` with a recorded `metaAndAssetCtxs` fixture; assert BTC-by-index lookup + `{funding, open_interest_btc, mark_px}` extraction |
| `flow` cross-venue | `build_perps` with `hl=None` → no cross-venue fields (existing fields unchanged); with `hl` → asserts `funding_8h_pct_hl` (×8), `funding_divergence_pts`, `oi_btc_hl`, `oi_btc_total` |
| compute/levels/assemble | reused tests, repointed to Binance/Coinbase fixtures; assemble test asserts a Hyperliquid failure drops only the cross-venue fields |
| conformance | unchanged — assembled spine resolves the exemplar's spine pointers |
| **live smoke** | now **network-gated, not key-gated** — the sources are free, so a marked opt-in test can fetch real BTC (incl. Hyperliquid) and assert conformance + sane units. This is the reality check MMT couldn't give without billing. |

**Recorded fixtures** are captured once from the live endpoints (a small dev script) and
trimmed, so the default suite is deterministic and offline.

---

## 7. Module structure (delta from the ported base)

```
src/openinterests/data/
  http.py                     # reused + post_json (for Hyperliquid POST)
  adapters/
    binance.py                # NEW: fetch_candles/fetch_oi/fetch_funding -> normalized raw blocks
    coinbase.py               # NEW: fetch_candles -> [{c}] for the premium
    hyperliquid.py            # NEW: fetch_perp_ctx -> {funding, open_interest_btc, mark_px}
  compute/{structure,flow}.py # reused (flow: drop liq_24h; build_perps gains optional hl)
  levels.py                   # reused
  assemble.py                 # reused, repointed to binance/coinbase + safe() Hyperliquid fetch
tests/data/
  fixtures/                   # NEW recorded Binance/Coinbase/Hyperliquid JSON
  test_binance.py test_coinbase.py test_hyperliquid.py   # NEW
  test_structure.py test_flow.py test_levels.py test_assemble.py test_conformance.py  # ported
  test_fetch_cli.py           # ported
  test_fetch_live.py          # ported, re-gated on network (opt-in) instead of MMT_API_KEY
  conftest.py                 # simplified (no MMT_API_KEY fixture)
scripts/
  record_fixtures.py          # NEW dev-only: capture+trim live JSON into tests/data/fixtures
```

---

## 8. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Sourcing | **Free direct (Binance + Coinbase + Hyperliquid); MMT dropped** | No paid subscription before the product is used; free sources cover the entire read-needed spine |
| Aggregation | **Binance primary + Hyperliquid cross-venue add-on** | Free way to recover multi-venue OI/funding + a CeFi-vs-DeFi funding signal, without a paid aggregator |
| Hyperliquid role | **Funding + OI only (additive fields); Binance stays the reference** | HL candles lack a taker split (no CVD/taker); its clean, free contribution is funding + OI |
| Cross-venue fields unused by any read yet | **Ship anyway; logged YAGNI exception** | Recovering aggregation while it's free is cheap; a fast-follow teaches the copywriter to narrate it |
| Observed liquidations | **Omit (drop `liq_24h`)** | No free source; no read atom uses it; YAGNI |
| Reuse strategy | **Port the reviewed source-agnostic modules; swap only the fetch** | The seam made the fetch the only source-specific part; regenerating identical code is waste |
| Branch | **Fresh `free-sources` off `main`; PR #2 closed** | Clean history with no MMT adapter on `main` |
| OI unit | **Emit `sumOpenInterestValue` (USD)** | Keeps the ported `build_perps` `oi/spot → BTC` correct |
| Live test gating | **Network-gated opt-in (no key)** | Free sources allow a real end-to-end reality check with zero billing |

---

*End of design — OpenInterests free-source data adapter.*
