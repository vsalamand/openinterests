# Brief / Chart Feedback Log

Vincent's feedback as briefs/charts come up. Each item tagged **voice / data / structure / missing / wrong / design**. Triaged into concrete cycles; visual items are batched into the **chart-redesign** session (the whole visual layer gets reworked together, not piecemeal).

---

## Chart — main price chart (deferred to chart-redesign)
- **design** — Too complex, too many lines.
- **design** — POC/VAH/VAL should be shown IN the volume profile (VPVR / fixed-range VP), not as separate horizontal price-lines.
- **design** — The timeframe/symbol must display clearly in-chart (the "BTC · 4h" label may not be reading).
- **wrong/process** — Breakout/breakdown were defined unilaterally (= weekly VAH/VAL). Vincent wants to **define together** what breakout/breakdown should mean before it's baked in.

## Chart — perps panel (deferred to chart-redesign)
- **design** — Hard to read; panes are cramped, **no space between panels**.
- **data** — **CVD alone is not meaningful — must compare perps CVD vs spot CVD** (the divergence is the signal). We currently persist perps CVD only (from FAPI 4h candles); need a spot CVD series too, shown together.
- **design** — pane heights/scales need rework (OI+CVD dual-scale is unclear).

## Standing decisions (carry into the redesign)
- Options magnets → options panel; liq clusters → perps panel; walls + value area stay on price. *(done for liq; options magnets pending the options panel.)*
- Chart tech = TradingView Lightweight Charts, self-contained HTML, mobile.

---

*The chart-redesign session will rethink the whole visual system (main chart + perps + options panels together) with Vincent, rather than iterating piecemeal. Data plumbing already built (candles, VP buckets, AVWAP, OI/funding/CVD series) is reusable; the redesign is a rendering-layer rework.*
