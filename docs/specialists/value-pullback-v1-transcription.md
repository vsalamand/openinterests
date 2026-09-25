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

## The Strategy Tester's side — to fill

Chart `HYPERLIQUID:BTCUSDC.P`, 1h, script `value-pullback-v1.pine`, default
inputs. In « List of trades », the entry comment reads `L stop … target …`.
With the default fill setting, TradingView enters at the OPEN of the candle
after the setup candle: compare its entry with the close above (0.05 %),
and the stop and target of the comment with the table (0.1 %).

| # | Entry time (TV) | Side | Entry | Stop (comment) | Target (comment) | Verdict |
|---|---|---|---|---|---|---|
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |
| 4 | | | | | | |
| 5 | | | | | | |

Also note: does TradingView take trades the product does not list, or skip
some it lists, between 2026-07-02 and today (outside the busy periods)?
Each difference is named here before the backtest summary is trusted.
