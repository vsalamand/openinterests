# OpenInterests — Interactive Hero Chart (TradingView Lightweight Charts) — Design

**Date:** 2026-07-22
**Status:** Approved (Vincent: charts next, "use TradingView, it's the standard". Chose **interactive Lightweight Charts** (reversing the earlier static-PNG pick) → **hero chart first** (price + all key-level overlays + volume profile) → perps panel a later cycle. Manual cadence.)

---

## 1. Purpose

The brief has no charts. Ship the **hero chart**: an interactive TradingView-standard price chart of BTC 4h candles with every computed level overlaid, plus the volume-profile histogram — as a **self-contained interactive HTML brief** (chart on top, the readable brief below), publishable as a mobile artifact. TradingView's open-source **Lightweight Charts v5.2.0** (Apache-2.0, vendored, inlined — no CDN, works in the artifact sandbox). The Python data/runtime layer stays **stdlib-only**; the chart is client-side JS.

---

## 2. What ships

A new renderer producing ONE self-contained `.html` page:
- **Hero chart** (Lightweight Charts): 4h candlesticks + a volume histogram (bottom overlay) + horizontal **price-lines** for every key level + a **volume-profile histogram** aligned to the price axis on the right. Interactive (pinch-zoom/pan) on mobile. Dark/light theme-aware.
- **The brief below the chart**: the same content as the markdown brief (verdict, the levels, "what changed", the story visible, bias-check + full-data collapsed) rendered as polished HTML.
- Wired to the CLI so `generate`/`render` emit the `.html` alongside the `.md`.

Levels overlaid (all already in state): `levels.bull_trigger`, `levels.bear_trigger`, `structure.vp_week.{poc,val,vah}` (and hvn/lvn), `orderbook.top_bid_wall_price`/`top_ask_wall_price`, `liquidations.top_long_price`/`top_short_price` (dashed + "est" label), `options.max_pain`/`gamma_flip`. EMAs optional (can clutter — include `ema_1d`/`ema_4h` as toggle-off-by-default or omit in v1).

---

## 3. Data plumbing (prerequisite — we compute these then discard them)

**`compute/structure.py`** — `vprofile` computes the full bucket distribution but returns only POC/VA/HVN/LVN. Add the raw buckets to its return: `"buckets": [{"price": p, "vol": v} for p, v in sorted(buckets.items())]` (additive key; existing scalars unchanged). `vp_week`/`vp_session`/`vp_comp30` all gain `buckets`.

**`assemble.py`** — persist the candle series for the chart. Add `state["series"] = {"candles_4h": [{"t","o","h","l","c","v"} ...]}` = the LAST ~120 of the already-fetched `c4h` (trimmed; ~20 days). No new fetch. Guard with `safe()`. (The full `vp_week.buckets` rides in `structure` already.)

Both additive — conformance/existing tests unaffected (no atom pointer references them; they're chart series). Keep the state JSON from ballooning: 120 candles + ~40 VP buckets is small.

---

## 4. Renderer (`renderers/interactive.py`, new)

`render_interactive_html(read, state) -> str` — returns a complete HTML document body (the Artifact skeleton wraps `<head>`/`<body>`, so emit content only — no `<html>`/`<head>`/`<body>` tags; inline `<style>` and `<script>` are fine).

- **Inline the vendored library**: read `vendor/lightweight-charts.standalone.production.js` and embed it in an inline `<script>`. (At render time, `Path(__file__).parent/"vendor"/...`.)
- **Inline the data**: a `<script>` with `const DATA = {candles:[...], vp:[...], levels:[...], theme...}` built from `state`/`read`.
- **Chart setup** (LWC **v5** API — verify against the vendored build; v5 uses `chart.addSeries(LightweightCharts.CandlestickSeries, opts)`, NOT v4's `addCandlestickSeries`):
  - `createChart(el, {layout, timeScale, rightPriceScale, crosshair})`, theme colors from a light/dark token set.
  - Candlestick series `setData(candles.map(c => ({time: c.t, open:c.o, high:c.h, low:c.l, close:c.c})))` (time = UNIX seconds = LWC UTCTimestamp).
  - Volume: histogram series on an overlay scale (`priceScaleId:''`, scaleMargins top 0.8) from `c.v`, colored by up/down.
  - Levels: for each, `candleSeries.createPriceLine({price, color, lineStyle, title, axisLabelVisible:true})`. Color families: triggers (accent), value area POC/VAH/VAL (neutral), walls (blue/support-red/resistance), liq clusters (dashed + "est" in title), max-pain/flip (options color).
  - **Volume-profile histogram**: LWC has no native horizontal VP. Draw a right-aligned `<canvas>` overlay whose bars map price→y via `candleSeries.priceToCoordinate(price)`, width ∝ bucket vol, POC/VA shaded. Redraw on the chart's `subscribeVisibleTimeRangeChange`/size (or a `ResizeObserver`). Keep it simple: a fixed-width strip on the right ~15% of the chart.
- **Responsive + self-contained**: `max-width:100%`, the chart in a sized container, `overflow-x:auto` guard on any wide block. NO external hosts (CSP): everything inlined. Dark/light via `prefers-color-scheme` + `:root[data-theme=...]` overrides, chart colors switched from the same tokens.
- **Brief content below**: render verdict, `### The levels`, "What changed", the story (visible), and `<details>` bias-check + full-data — as HTML (reuse the `read` structure; you may render markdown→HTML with a tiny inline converter or emit the HTML sections directly). The audit table → an HTML `<table>` inside the collapsed details.

**Design quality:** follow the artifact-design fundamentals — a real type hierarchy, a chosen neutral palette (a research-desk look, not templated), tabular-nums for the data table, theme-aware, no external fonts (inline or system stack). This is a polished page, not a utilitarian dump.

---

## 5. CLI (`__main__.py`)

`generate` and `render` gain `--html <path>` (optional). When given, after writing the `.md`, also write `render_interactive_html(read, state)` to that path. (If omitted, default to the `.md` path with `.html` — or only when the flag is present; **decision:** always also write a sibling `.html` next to the `.md` output, since the HTML is now the primary rich view — but only when `state` is available, i.e. not for a `--state`-less mismatch. Simplest: write the `.html` sibling whenever we have both `read` and `state`.)

---

## 6. Vendoring

`src/openinterests/renderers/vendor/lightweight-charts.standalone.production.js` — v5.2.0, Apache-2.0, 192KB, already fetched/committed. Add a short `vendor/README.md` noting version + source URL + license + "regenerate by re-fetching from unpkg/jsdelivr". This is a build asset, not a runtime dep — inlined into output HTML, never imported by Python.

---

## 7. Testing

- `compute/structure`: `vprofile` now returns `buckets` (sorted [{price,vol}]); POC/VA/HVN/LVN byte-identical to before. `vp_week.buckets` present.
- `assemble`: `state["series"]["candles_4h"]` present, length ≤ 120, each `{t,o,h,l,c,v}`; honest gap if c4h absent.
- `renderers/interactive`: `render_interactive_html(read, state)` returns HTML containing — the inlined LWC library (assert a signature substring like "Lightweight Charts"), the `DATA` blob with candles + vp + levels, a `createChart`/`addSeries` call, price-line creation for the known levels (assert the bull/bear trigger prices appear), the brief sections (verdict text, "What changed", the story), and NO external URL (assert no `http://`/`https://` script/link src — self-contained; the license comment URL is fine, assert no `<script src=` / `<link href=` to a host). Theme tokens present for both light/dark.
- CLI: `generate --html` (or the sibling behavior) writes a non-empty `.html`; it contains the chart + brief.
- Full suite green. No fixture drift (the series/buckets are additive to the live-fetched state; the canned test fixtures may or may not carry them — the renderer must degrade gracefully when `state["series"]` or `vp_week.buckets` is absent: render the brief HTML with a "chart unavailable" note rather than crash).
- **Live validate:** generate a real brief `.html`, open/verify it's self-contained (grep no external hosts), candles + levels + VP render, publish as an artifact.

---

## 8. Design decisions log

| Decision | Choice | Rationale |
|---|---|---|
| Chart tech | **Lightweight Charts v5.2.0, vendored + inlined** | The TradingView standard for custom charts; self-contained for the artifact sandbox; keeps Python stdlib-only |
| Deliverable | **One self-contained HTML: chart + full brief below** | The mobile artifact Vincent reads; chart + readable brief in one place |
| Timeframe | **4h candles, last ~120** | Matches the brief's "4h close" language; ~20 days of context |
| Data plumbing | **Additive `state.series.candles_4h` + `vp_week.buckets`** | Chart needs the series we currently discard; additive → no conformance impact |
| Volume profile | **Right-aligned canvas overlay, price→y via `priceToCoordinate`** | LWC has no native horizontal VP |
| Levels | **`createPriceLine` per level; liq/walls styled; liq labeled "est"** | Honest, legible overlays |
| EMAs in v1 | **Omit or off by default** | Avoid clutter; can add as toggles later |
| Perps panel | **Deferred to the next charts cycle** | Vincent chose hero-only first |
| Graceful degradation | **Missing series/buckets → brief HTML + "chart unavailable"** | Canned fixtures / partial state never crash the renderer |

---

*End of design — interactive hero chart.*
