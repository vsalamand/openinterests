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

## wagmi.js
- **@wagmi/core 3.6.8 + viem 2.57.14**, bundled by **esbuild 0.28.2** — MIT licences. Plan A5 (wallet connection),
  lot L2, variant (a), kept by Vincent on 2026-11-17 (« Garde wagmi comme choix ratifié »).
- Built by `scripts/wallet/build.sh` from `scripts/wallet/entry.js` and its committed `package-lock.json` (`npm ci
  --ignore-scripts`): two builds give the same bytes. Never built at a deployment nor on the VPS, never from a CDN.
- Served from our origin at the head of `oi-wallet.js` (`momentum_breakout/wallet.py`), loaded on demand only.
  `storage: null` (no address in the browser's storage); every chain's transport refuses (no RPC is ever called).
- SHA-256 `e7aa6874d29d4bf4b328867a56e30f58924ed1042befc852b4b5bfb96de001c1`.
