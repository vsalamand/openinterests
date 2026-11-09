# MVP 2 · tranche 3 — the funding publication lag (2026-09-28)

Mandate T3 §4 asks for the publication lag of Hyperliquid's
`fundingHistory` to be measured on the live endpoint, and recorded, before
it replaces the conservative margin (a rate keyed `h` usable from `h + 1 h`).

## Measurement

`scripts/machine/funding_lag.py` polled the public endpoint every 5 s from
30 s before three hour boundaries, for BTC, and noted when the rate keyed at
that boundary was first served. Raw results:
[`t3/funding-lag-2026-09-28.jsonl`](t3/funding-lag-2026-09-28.jsonl).

| hour (UTC) | first served after the hour | the row's own timestamp |
|---|---|---|
| 12:00 | 2.1 s | h + 54 ms |
| 13:00 | 2.1 s | h + 50 ms |
| 14:00 | 2.4 s | h + 70 ms |

With a 5 s polling step, these are upper bounds: the rate keyed `h` is
published within about 2.5 s after `h`.

## Decision on the margin

**The one-hour margin stays.** Every decision of the product is taken at a
full hour `T`. A rate keyed `T` is published a few seconds after `T`, so it
is never available at `T`; the latest rate a decision at `T` can see is the
one keyed `T − 1 h`, whatever the margin between the measured lag and one
hour. Replacing the margin by the measured lag would admit exactly the same
rows and add a dependence on the endpoint's timing. It would matter only for
a decision taken between full hours, which the product does not take.
