# Decision Record — Market-Data Sourcing Strategy (MMT hybrid)

**Date:** 2026-07-20
**Status:** ⚠️ **SUPERSEDED 2026-07-21** — reverted to free direct sources; MMT dropped. See the amendment below.
**Scope:** How the future data-adapter layer (`sources → state.json`) fetches market data. Not part of the read-schema spike, which consumes a fixture `state.json`.

---

## Amendment (2026-07-21) — reverted to free direct sources

The MMT hybrid was built (MMT-spine plan, subagent-driven, reviewed, green) as PR #2 but
**never merged**. On going to run the live check, two things surfaced:

1. **The Market Data REST API is a paid subscription** Vincent does not want to commit to
   before the product is in real use. The key he holds is the `m5_mcp_` **full-control
   workspace/MCP token** — a *different* surface that 401s against the `/api/v1` Market Data
   REST API (and is wrong on least-privilege grounds). That token has been **revoked**.
2. MMT's two exclusive wins — 20-exchange aggregation and *observed* liquidations — **are not
   needed for the read**: Binance is the dominant venue, and no read surfaces a liquidation
   atom.

**New decision: drop MMT entirely; fetch from the free, keyless public sources** the BTCEdge
prototype already proved (Binance spot+futures for candles/OI/funding, Coinbase for the
premium; Deribit/Yahoo/DefiLlama for the deferred options/macro/stablecoin blocks). The data
layer's fetch seam makes this a fetch-module swap — all compute/rules/assembler/conformance/CLI
is reused unchanged. Observed liquidations are omitted (no free source, no read uses them).
MMT stays on the shelf; revisit **only if** real usage justifies the paid aggregation +
observed-liquidations upgrade. See **[free-source data-adapter design](../superpowers/specs/2026-07-21-free-sources-data-adapter.md)**.

*Everything below is the original 2026-07-20 MMT recommendation, retained for history.*

---

## Context

- `state.json` is the read's facts file; adapters produce it. In the BTCEdge prototype the data is pulled directly from ~5 public sources (Binance spot+futures, Deribit, Coinbase Exchange, DefiLlama, Yahoo), free, no keys.
- Two known gaps in the direct approach:
  - **Observed liquidations** — no free source; `liq_estimate.py` currently *models* it from OI × leverage tiers, labeled `estimate`. Real observed data would be Coinglass (~$30/mo), decision pending.
  - **ETF flows** — Farside blocks direct fetch; no scriptable primary source yet.
- Vincent has an **MMT (mmt.gg) API key**. MMT aggregates **20+ exchanges** and could replace several direct pulls with one integration and fill the liquidations gap.

## Two MMT API surfaces (use the right one)

1. **Market Data API** — `GET /api/v1/candles?...` REST + `wss://eu-central-1.mmt.gg/api/v1/ws`, authenticated with a **dashboard API key**. Purpose-built for headless data pulls. **← the data adapter uses this.**
2. **MCP / M5 workspace API** — `app.mmt.gg/api/mcp` with a **full-control Bearer token**. Builds visual workspaces and runs M5 scripts (what the prototype's `mmt_setup_workspace.py` uses). **Not** for fetching data into `state.json`. (M5 scripts could later deliver custom server-side signals, but that's separate.)

## Coverage: MMT vs. direct

MMT aggregates: Futures-linear (Binance, Bybit, OKX, Deribit, Hyperliquid, BitMEX, Bitfinex, Lighter), Futures-inverse (Bybit, BitMEX, Deribit), Spot (Binance, Bybit, Coinbase, OKX, Deribit, Kraken, Bitfinex). Unified symbols (`btc/usd`), down to 1-second resolution.

| Read metric | Chosen source | Why |
|---|---|---|
| OHLCV, EMAs, structure | **MMT candles** | Aggregated, 1s resolution |
| Volume profile (POC/VA) | **MMT** (native) | Native vs. hand-computed today |
| CVD / volume delta | **MMT volume delta** | Native, multi-exchange |
| Open interest + Δ | **MMT OI** | Aggregated across venues |
| Order-book walls | **MMT WS orderbook depth** | Multi-exchange |
| **Observed liquidations** | **MMT liquidations** | ⭐ fills the paid gap (estimate → observed) |
| Funding rate | MMT *(to confirm)* → else Binance | Not in intro docs |
| Positioning (top-trader L/S, basis) | **Binance direct** | Likely not in MMT |
| Options (GEX, max pain, skew, IV) | **Deribit direct** | MMT is flow, not options greeks |
| Stablecoin supply | **DefiLlama direct** | Not microstructure |
| Macro (NQ/DXY) | **Yahoo direct** | Crypto-only platform |

## Decision

**Hybrid, MMT-primary for crypto microstructure.** MMT is the primary adapter for candles, volume profile, CVD, OI, order book, and **liquidations**; keep **Deribit** (options), **DefiLlama** (stablecoins), **Yahoo** (macro), and **Binance** (funding + positioning, if MMT lacks them) as direct adapters.

**Rationale:** "All MMT" fails — no options greeks, stablecoins, or TradFi macro. "All direct" leaves 5 integrations and no observed liquidations. The hybrid buys two concrete wins — **observed liquidations** and **20-exchange aggregation** — for one integration, while everything MMT can't do stays on the free direct sources already built.

**Architecture fit:** MMT is one (or a few) **adapters** behind the asset-seam; `state.json` is unchanged; each number records its `source` for provenance.

**Provenance subtlety (decide per-metric):** MMT computes some values server-side (volume profile, CVD, liq heatmap). Either (a) accept MMT's value tagged `source: mmt` — simplest, fine for a daily desk read — or (b) pull rawer inputs and recompute where methodology matters (e.g., the VA-70% boundary). Default (a); reserve (b) for the few metrics where owning the math matters.

## To confirm before building the adapter

The intro docs don't cover these:
1. Funding-rate endpoint (REST? WS?).
2. Liquidations — REST endpoint vs WS/heatmap only.
3. Rate limits.
4. Pricing tier (and whether the current plan includes the needed data).

Confirm by digging the full API docs or, once the key is in env, a few read-only probe calls (`/markets` + one of each endpoint).

## Key handling / security

- Use **only the read-only Market Data key** (dashboard) — **not** the full-control MCP token. Least privilege.
- Never paste the key into chat. Store in an untracked env var (`MMT_API_KEY`) or gitignored `.env`; read via `os.environ`, never print. (MMT docs: "use keys only from trusted backend services; do not expose.")
- **Regenerate** the full-control MCP token that was previously exposed in plaintext (already on the BTCEdge backlog).

## Sequencing

Build this **after** the copywriter spike proves read quality. The copywriter (`state.json → read`) is the primary-metric risk and can be validated now against existing real fixture states — it does not need live data. The MMT decision, key, and the four unknowns are resolved here, at data-adapter time, once a working copywriter justifies the integration.

---

*Sources: [MMT](https://mmt.gg/) · [MMT API docs](https://docs.mmt.gg/api) · [MMT docs home](https://docs.mmt.gg/). Prototype reference: `../../../BTCEdge/scripts/` (direct sources) and `BTCEdge/scripts/mmt_setup_workspace.py` (MMT MCP surface).*
