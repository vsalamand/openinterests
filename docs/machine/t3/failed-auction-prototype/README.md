# Failed-auction prototype — technical evidence only (2026-09-28)

Kept as **technical proof**. **Not a UX direction** (Vincent, 2026-09-28):
the consolidated prototype was judged too loaded — creating a specialist
had become a research tool to learn. No interface mandate follows from it;
a much more sober path is to be designed and tested before any construction.

## What the calculations established

- **The product's Range Reclaim rule and outcome engine can be ported
  exactly.** `rule_and_engine_port.js`, run on the same Hyperliquid BTC hours,
  reproduces the product's replay with yesterday's range judged on 4-hour
  candles: the same 14 trades, 1 won, −10.33 R (`check_port_against_product.py`).
  With the target moved to yesterday's value centre (estimated), the same
  3 trades and −2.90 R as the Python computation (`v2.py`, `scenes.py`).
- **Results on the same window, illustrative only** (the data served to
  write the rules; no edge is claimed):

| Reference, judged candle, stop range | Trades | Won | Net |
|---|---|---|---|
| Yesterday's range, 4 h, 1–5 % (the product) | 14 | 1 | −10.33 R |
| Same, target yesterday's value centre (est.) | 3 | 0 | −2.90 R |
| Yesterday's range, 1 h, 0.3–3 % | 61 | 10 | −31.62 R |
| Last week's range, 4 h, 1–5 % | 8 | 1 | −4.90 R |
| Yesterday's value area edges (est.), 1 h, 0.3–3 % | 47 | 8 | −32.96 R |

- **Two real scenes** used by the first prototype: 18 Sep 2026 04:00 UTC
  (first attempt above yesterday's high 77,150, closed beyond: accepted,
  silent) and 25 Sep 2026 12:00 UTC (first attempt above 84,925, closed back
  at 84,567: failed; card with target 82,835 at 1.99× the risk; with the
  value target 84,275 only 0.30×: silent; the card's trade ended on its
  invalidation at −0.54 R).
- **Vincent's domain rule for a future design:** the judged timeframe
  follows the reference — previous day's range on 15-minute or 1-hour
  candles, previous week's range on 4-hour candles. The data held today are
  hourly: 15-minute candles are not integrated.
- The value centre and area are **estimated from hourly candles** (volume
  spread evenly over each candle's range, 50 $ bins, 70 % area) — never a
  profile of trades.

## Inputs

The last 5,000 hourly BTC candles and funding served by Hyperliquid, read
2026-09-28 (4 Mar → 28 Sep 2026); sha256 of the read
`45e2a572614147b2b0484393a91670164fbeb5164ea39f275dbb8ede5e575d70`. The
data are not archived here: a later read serves a later window.

## Files

`scan.py` (v1 verdicts at every 4-hour decision) · `v2.py` (value-centre
variant) · `scenes.py` (the two scenes, the v1/v2 replay) ·
`rule_and_engine_port.js` (the port, with the timeframe and reference
generalisation) · `check_port_against_product.py` (the equivalence check).
They are scratch computations, not product code, and no test runs them.
