# value-pullback v1 — transcription check

*Contract MVP 2 §7: once per family, kept with the family. It checks that
`value-pullback-v1.pine` transcribes the rule of
`src/openinterests/specialists/value_pullback.py`; it says nothing about the
strategy's results.*

## The product's side, computed 2026-09-25

The family at its default parameters, on the 4 999 closed 1h BTC candles
Hyperliquid served (2026-03-01 00:00 → 2026-09-25 07:00 UTC), found **45
setups** (about 1.5 a week). Silent hours by reason: no pullback that held
1 968 · inside yesterday's value 1 458 · session too young 626 · not
accepted long enough 513 · stop out of range 148 · choppy 138 · pierced the
lower band 81 · missing data 21.

The five compared are ISOLATED — more than 24 hours after the previous
setup, so the Pine strategy is flat when they occur — and after 2026-07-02,
when Hyperliquid data reached TradingView. Times are UTC; the setup candle
is the one whose close decides.

| # | Setup candle opens | Side | Close (reference entry) | Stop | Target (2 R) |
|---|---|---|---|---|---|
| 1 | 2026-07-29 13:00 | LONG | 64 627.00 | 64 083.40 | 65 714.20 |
| 2 | 2026-08-21 04:00 | LONG | 75 032.00 | 74 441.71 | 76 212.57 |
| 3 | 2026-08-27 18:00 | LONG | 80 127.00 | 79 641.40 | 81 098.20 |
| 4 | 2026-09-02 12:00 | SHORT | 76 599.00 | 77 116.36 | 75 564.27 |
| 5 | 2026-09-08 13:00 | SHORT | 77 941.00 | 78 558.98 | 76 705.04 |

## Result — checked with PineTS on 2026-09-25

The script ran in PineTS 0.9.34 on the same 5 000 Hyperliquid candles the
product's detector evaluated. **41 / 41** PineTS trades fall on a product
setup — same candle, same side — with stop and target within 0.00001 % and
the entry (next open) within 0.012 % of the setup close; the four product
setups PineTS skipped each came while a PineTS trade was open. The five
rows above are among the 41. Details, the one compatibility change and the
Binance backtest: `value-pullback-v1-backtest-binance.md`.
