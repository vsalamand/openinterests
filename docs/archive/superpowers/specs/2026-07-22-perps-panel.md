# OpenInterests — Perps Panel (time-series subpane) — Design

**Date:** 2026-07-22
**Status:** Approved (Vincent: time-series perps panel; liquidation clusters move OFF the main price chart INTO this panel; walls + value area stay on price). Uses Lightweight Charts v5 **native panes** (`addSeries(Type, opts, paneIndex)`) so it shares the price chart's time axis.

---

## 1. Purpose

Add a perps/leverage subpanel below the price chart: **OI** (build over time), **funding** (CeFi), and **CVD** (cumulative spot flow) as time-series, plus the **liquidation-estimate clusters** relocated here (they're leverage-derived, and clutter the price chart). This declutters the main chart and groups all leverage context in one place.

---

## 2. Data plumbing (state)

Persist three series into `state["series"]` (all `safe()`-guarded, aligned where noted; additive → no conformance impact):
- **`oi_4h`**: `[{t, oi_btc}]` — fetch `binance.fetch_oi_hist("4h", now-20*_DAY, now)` (BTC open interest, 4h). ~120 points.
- **`funding_hist`**: `[{t, fr}]` — from `fetch_funding` over ~20 days. **Adapter fix:** `fetch_funding` currently drops the timestamp (`return [{"fr": ...}]`); change it to `[{"t": int(x["fundingTime"])//1000, "fr": float(x["fundingRate"])}]` (the payload has `fundingTime`). Backward-compatible (build_perps reads `["fr"]`; `t` is additive). Widen the assembler's funding window to ~20 days for the series (the current 3-day fetch stays fine for build_perps; use one ~20d fetch and slice for build_perps if needed, or a second fetch for the series).
- **`cvd_4h`**: `[{t, cvd}]` — cumulative CVD from the RAW `c4h` (which carries `vb`/`vs`) over the same trimmed 120-candle window: `cvd[i] = Σ_{j≤i}(vb_j − vs_j)`, aligned 1:1 to `candles_4h` by timestamp. Compute in `compute/flow.py` (a `cvd_series(candles)` helper) and persist in the assembler's series block.

No new fixture drift beyond the new captures — capture ONLY the new `binance_oi_4h.json` (period=4h) and a widened `binance_funding.json` IF the existing one is too short; reuse existing candles for CVD. Do NOT run full record_fixtures.

---

## 3. Renderer (`renderers/interactive.py`)

- **Remove liquidation clusters from `chart_levels`** (the main price chart) — they relocate to the perps panel. (Walls + value area + AVWAP stay on the price pane.)
- **`chart_data`** gains `perps: {oi:[{t,v}], funding:[{t,v}], cvd:[{t,v}], liq:{long_price,long_btc,short_price,short_btc}}` built from the new series + the existing `liquidations` scalars.
- **JS — a perps subpane (paneIndex 1):**
  - `const oiSeries = chart.addSeries(LC.LineSeries, {...}, 1)` — OI line in pane 1 (own price scale, BTC).
  - `const cvdSeries = chart.addSeries(LC.LineSeries, {priceScaleId:'cvd', ...}, 1)` — CVD as a second series in pane 1 on a separate (left) price scale, so OI and CVD share the pane with independent scales.
  - `const fundSeries = chart.addSeries(LC.HistogramSeries, {...}, 2)` — funding bars in a thin pane 2 (own scale), coloured by sign (positive = longs pay).
  - Set pane heights modestly (price pane tallest; OI/CVD pane ~120px; funding pane ~80px) via `chart.panes()[i].setHeight(...)` or stretch factors.
  - A small **caption under the chart** for the relocated liq estimate: `Liquidation estimate (leverage map): longs ~63,750 (1,049 BTC) · shorts ~67,000 (940 BTC)` — labelled "estimate".
  - Legend gains: OI (open interest), Funding (Binance), CVD (spot cumulative). Liq line leaves the price-chart legend.
  - Theme: colour the new series from the palette; update on retheme.
- Whitespace/null handling: skip null series points.

---

## 4. Testing

- `binance.fetch_funding`: now returns `{t, fr}` (timestamp from `fundingTime`); existing `["fr"]` reads still work.
- `compute/flow.cvd_series`: on a hand-built candle set with known vb/vs, assert the cumulative CVD sequence + 1:1 alignment length.
- `assemble`: `state.series.{oi_4h, funding_hist, cvd_4h}` present, aligned; honest gap when a fetch fails (that series omitted, rest intact).
- `interactive`: `chart_levels` no longer includes Long/Short liq; `chart_data.perps` carries the three series + liq scalars; the HTML has the pane-1/pane-2 `addSeries(..., 1/2)` calls, the liq caption, and the updated legend; still self-contained.
- `audit`: unchanged (liq block still in the data table).
- Full suite green; `$0` re-render validation (regenerate state once for the new series, iterate offline); publish.

---

## 5. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Panel mechanism | **LWC v5 native panes (paneIndex)** | Shares the time axis; no manual chart-sync |
| Series | **OI + CVD (pane 1, dual scale) + funding (pane 2)** | Wildly different magnitudes need separate scales |
| Funding venues | **Binance (CeFi) history only** | We don't fetch HL funding history; CeFi is the series we have |
| Liq clusters | **Relocated to the perps panel as a labelled caption** | Vincent's call; they're leverage-derived, not price-time-series |
| Main chart | **Loses the liq lines; keeps walls + value area + AVWAP** | Declutter, per Vincent |
| Fixtures | **Capture only new oi_4h (+ widened funding); reuse candles** | Avoid drift |

---

*End of design — perps panel.*
