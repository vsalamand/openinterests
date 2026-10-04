# Vendored assets

## lightweight-charts.standalone.production.js
- **TradingView Lightweight Charts™ v5.2.0** — Apache License 2.0
- Source: https://unpkg.com/lightweight-charts@5/dist/lightweight-charts.standalone.production.js
  (also on jsdelivr: https://cdn.jsdelivr.net/npm/lightweight-charts@5/dist/lightweight-charts.standalone.production.js)
- ~192 KB, self-contained UMD standalone build.
- **Inlined** into the Momentum chart (`momentum_breakout/chart.py`): the plan page and the Telegram card picture so the
  artifact is fully self-contained (the artifact CSP blocks external hosts). It is
  a build/output asset — never imported by Python; the data/runtime layer stays stdlib-only.
- Regenerate: re-fetch the URL above and overwrite this file (check the version banner).
