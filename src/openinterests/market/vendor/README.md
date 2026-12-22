# Vendored assets

## lightweight-charts.standalone.production.js
- **TradingView Lightweight Charts™ v5.4.0** — Apache License 2.0. Its licence asks for TradingView's attribution:
  the asset page's chart keeps the library's own logo link visible (`attributionLogo`, styled as a small round badge).
- Source: the npm package `lightweight-charts@5.4.0`, file `dist/lightweight-charts.standalone.production.js`
  (tarball https://registry.npmjs.org/lightweight-charts/-/lightweight-charts-5.4.0.tgz, integrity
  `sha512-DElrN5H4pUYve0///f+BlhfIZpR9jrBuFp/ti+sawcJZld/0Jy3ydlBg2iDExfYUKP7qyeAkrQtlDuhlMd8LKw==`, published
  2026-12-09 by TradingView's maintainer).
- sha256 of the file: `c46c8cf0ece6dbb2c827220ac3c4f530b839766b3f87ec604c6e4a4587f48cbd` (the tarball's file and
  jsdelivr's copy, the same; `tests/test_chart_library_version.py`).
- ~195 KB, self-contained UMD standalone build.
- **Inlined** into the Momentum chart (`market/chart.py`): the plan page and the Telegram card picture so the
  artifact is fully self-contained (the artifact CSP blocks external hosts); served as `lwc.js` to the market pages. It
  is a build/output asset — never imported by Python; the data/runtime layer stays stdlib-only.
- Regenerate: fetch the npm tarball of the version, check its integrity against `npm view lightweight-charts@<v> dist`,
  copy the file above, and write its version and sha256 here and in the test.
