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

## 2026-08-07 — reader-value question #1 (Friday ritual, comex decision 4)

**Asked:** over the last five briefs, was there a line you would not have
seen on your own — or did you already know everything you read?

**Answer (Vincent):** "Comme j'étais en vacances je n'ai pas ouvert
d'autres outils à part TradingView. J'ai dû décrocher dès qu'il y avait
trop de contenu à lire. D'où l'intérêt de passer en mode story. Peut-être
qu'il faut simplement proposer au lecteur d'aller plus loin pour voir plus
de détails et d'explications s'il le souhaite. En tout cas le message de
base doit permettre de lire le marché en 10s."

**What it changed, same day:** the brief's Telegram message is now a
TEN-SECOND BASE — hook, decision box, Action — with everything that
explains WHY (the verdict prose, the failure path, levels, flow, bias
check) one tap down behind an explicit invitation ("Why — the read, the
levels, the flow"). Nothing was deleted; the fold moved.

**What it did NOT answer, and matters:** he could not say whether a line
taught him something, because he disengaged before reading. The question
stands for next Friday, once the ten-second base has run a week.
