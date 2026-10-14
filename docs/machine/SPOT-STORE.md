# Spot store — what it holds, what must be backed up

Swing product mandate (`docs/machine/SWING-PRODUCT-MANDATE.md`), lot 5. Collected and stored only:
nothing in the product reads it, no strategy criterion uses it. Vincent, 2026-10-14: the long-run aim
is an aggregated spot taker flow, Binance spot + Coinbase; the perps flow never enters a strategy
criterion; the first service collects **Coinbase spot trades only** (no candle collection, no
backfill).

## Layout

Root: `$OI_SPOT_DIR`, `/var/lib/openinterests/spot` on the VPS.

| Path | What | Rewritten or appended |
|---|---|---|
| `coinbase/1h/<PRODUCT>.jsonl.gz`, `coinbase/4h/<PRODUCT>.jsonl.gz` | one line per closed UTC hour (4h = sum of its four hours): taker buy and sell in base and quote units, trade count; and the unrecoverable gaps | appended |
| `coinbase/trades/<PRODUCT>.cursor.json` | the cursor: last trade id read, next id expected, the hour being summed, last poll | rewritten each poll |
| `coinbase/trades/status.json` | per market: `last_success_ms`, `last_error` (`at_ms`, `why`), `cursor` (`last_id`, `hour_open_ms`), `state` (`current`, `catching up`, `failing`), `gaps` (`from_ms`, `to_ms`, `reason`, `status`: `pending catch-up` or `unrecoverable`) | rewritten each run |
| `binance-spot/…`, `coinbase-candles/…` | klines and candles, only when `scripts/machine/spot_collect.py` runs (no unit runs it today) | appended |

A cursor without its store, or the store without its cursors, is not a backup: the hour being summed
lives only in the cursor. Back up the whole `coinbase/` tree together.

## Size, for the off-VPS daily backup

Measured 2026-10-13/14 with the store's own writes: about 6 kB per product and day (24 one-hour and
6 four-hour lines, one gzip member per write). For the 64 products of `coinbase_trades.json`:
**about 384 kB a day, 140 MB a year**, plus 64 cursors (about 20 kB, rewritten) and `status.json`
(about 13 kB, rewritten). The planned off-VPS daily backup must include `/var/lib/openinterests/spot`;
a daily copy of the whole tree is under 1 MB a day of new data. The trades themselves are not kept,
only their hourly sums: what is not collected within Coinbase's pagination reach (a year or more,
measured below) cannot be rebuilt later from this store.

## Recovery and gaps

Trade ids are consecutive per product; the collector reads forward from its cursor
(`after=<cursor + 1 001>`). Measured 2026-10-14 on BTC-USD, HBAR-USD and PAXG-USD: a cursor of 1, 3,
7, 30 and 365 days ago still returns exactly the next 1 000 trades. So a market that falls behind or
fails (429, 5xx, unreadable answer) is `pending catch-up` in `status.json`, its hours stay open, and the
following runs fill them — nothing is lost while the outage stays within that reach. Only ids Coinbase's
own answer skips are an `unrecoverable` gap, recorded in the store with those ids.
