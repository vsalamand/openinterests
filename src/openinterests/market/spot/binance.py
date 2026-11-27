"""BINANCE SPOT KLINES, BACKFILLED AND KEPT CURRENT (swing product mandate, lot 5, Annexe B).

`GET /api/v3/klines`: twelve fields per candle, among them the volume (5), the quote volume (7), the
trade count (8) and the taker buy base volume (9) — the taker side, exact per candle. 1 000 candles a
request, weight 2. The weight limit per minute is read from `exchangeInfo`, never assumed; the
collector spends at most a quarter of it, paced evenly, so the product's other Binance reads keep
their room.

Each series (pair × 1d, 4h, 1h) starts at the first candle Binance serves, from its listing on: as far
back as the source allows. A cursor per series makes every run resume where the last one stopped; a
run spends at most `max_requests`, the rest waits for the next run. Closed candles only; a hole
between two served candles is a gap, recorded and never filled.
"""
from __future__ import annotations

import json
import time
import urllib.request
from decimal import Decimal, InvalidOperation

from openinterests.market.binance import SPOT_HOST
from openinterests.market.spot import lists, store

VENUE = "binance-spot"
KLINES = f"{SPOT_HOST}/api/v3/klines"
#: one symbol's exchangeInfo carries the same rateLimits; the full one is 17.7 MB (measured 2026-10-13)
INFO = f"{SPOT_HOST}/api/v3/exchangeInfo?symbol=BTCUSDT"
PERIODS = ("1d", "4h", "1h")
LIMIT, WEIGHT, SHARE = 1000, 2, 4
WHY = "not served by Binance spot"


def _get(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "openinterests"}),
                                timeout=20) as r:
        return json.load(r)


def weight_per_minute(get=_get) -> int:
    """The REQUEST_WEIGHT limit per minute that `exchangeInfo` serves."""
    limits = get(INFO)["rateLimits"]
    return next(int(x["limit"]) for x in limits if x["rateLimitType"] == "REQUEST_WEIGHT"
                and x["interval"] == "MINUTE" and int(x["intervalNum"]) == 1)


def pause(limit: int) -> float:
    """Seconds between two klines requests: a quarter of the weight limit, spread over the minute."""
    return 60.0 / (limit / SHARE / WEIGHT)


def values(row: list) -> dict:
    volume, buy, quote, buy_quote = Decimal(row[5]), Decimal(row[9]), Decimal(row[7]), Decimal(row[10])
    return {"volume": row[5], "quote_volume": row[7], "taker_buy": row[9], "taker_sell": str(volume - buy),
            "taker_buy_quote": row[10], "taker_sell_quote": str(quote - buy_quote), "trades": int(row[8])}


def series(root, pair: str, period: str, *, now_ms: int, get, sleep, budget: list) -> int:
    """Bring one series up to its last closed candle, or until the run's budget is spent; the number of
    records written."""
    state = store.cursor(root, VENUE, period, pair)
    start, written = (state or {}).get("next_open_ms", 0), 0
    while budget[0] > 0 and start + store.PERIODS[period] <= now_ms:
        budget[0] -= 1
        rows = get(f"{KLINES}?symbol={pair}&interval={period}&startTime={start}&limit={LIMIT}")
        sleep()
        served = {int(r[0]): values(r) for r in rows}
        first = start if state else min(served, default=start)
        records, nxt = store.assemble(VENUE, pair, period, served, start_ms=first, now_ms=now_ms, why=WHY)
        if nxt is None:
            break
        written += store.append(root, records, now_ms=now_ms)
        state = {"next_open_ms": nxt}
        store.set_cursor(root, VENUE, period, pair, state)
        if len(rows) < LIMIT:
            break
        start = nxt
    return written


def collect(root, *, now_ms: int, get=_get, sleep=time.sleep, max_requests: int = 2000,
            pairs: "list | None" = None) -> dict:
    """One run over every pair of `binance_spot.json` and every period: {written, requests, failed}."""
    limit = weight_per_minute(get)
    gap = pause(limit)
    budget = [max_requests]
    pairs = pairs if pairs is not None else sorted({p for p, _ in lists.LISTS[VENUE]["symbols"].values()})
    out = {"written": 0, "failed": [], "weight_limit": limit}
    for period in PERIODS:
        for pair in pairs:
            try:
                out["written"] += series(root, pair, period, now_ms=now_ms, get=get,
                                         sleep=lambda: sleep(gap), budget=budget)
            except (OSError, ValueError, KeyError, IndexError, TypeError, InvalidOperation) as exc:
                out["failed"].append(f"{pair} {period} ({type(exc).__name__})")
    out["requests"] = max_requests - budget[0]
    return out
