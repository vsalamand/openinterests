"""COINBASE CANDLES, FOR THE VOLUME (swing product mandate, lot 5, Annexe B).

Advanced Trade's public `market/products/{id}/candles`, ONE_HOUR and FOUR_HOUR (aligned on the UTC
grid, verified 2026-10-13), fewer than 350 candles a request — 300 here. A candle carries start, low,
high, open, close and the base volume only: no taker side (that is in the trades,
`spot.coinbase_trades`), no quote volume. Stored under the venue `coinbase-candles`.

Coinbase serves no candle for a period without trades, so a period is judged only once it is SETTLED
(closed five minutes ago): a settled period without a candle is a gap, recorded and never filled.
Each series is kept current forward from its cursor, and backfilled backward window by window until a
whole window serves nothing — the start of the product's history as far as the source has it.
Requests are paced at four a second, under the public ten.
"""
from __future__ import annotations

import json
import time
import urllib.request

from openinterests.research.spot import lists, store

VENUE = "coinbase-candles"
CANDLES = "https://api.coinbase.com/api/v3/brokerage/market/products/{}/candles?start={}&end={}&granularity={}"
GRANULARITY = {"1h": "ONE_HOUR", "4h": "FOUR_HOUR"}
WINDOW, SETTLE_MS, PAUSE = 300, 5 * 60_000, 0.25
WHY = "no candle served by Coinbase"


def _get(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "openinterests"}),
                                timeout=20) as r:
        return json.load(r)


def _served(get, product: str, period: str, first: int, end: int) -> dict:
    url = CANDLES.format(product, first // 1000, end // 1000, GRANULARITY[period])
    return {int(c["start"]) * 1000: {"volume": c["volume"]} for c in get(url)["candles"]
            if first <= int(c["start"]) * 1000 < end}


def _judge(product: str, period: str, served: dict, first: int, end: int) -> list:
    """Every period of [first, end) as a measure when served, as a gap otherwise (runs merged)."""
    step, records, hole = store.PERIODS[period], [], None
    for t in range(first, end, step):
        if t in served:
            if hole is not None:
                records.append(store.gap(VENUE, product, period, hole, t, WHY))
                hole = None
            records.append(store.measure(VENUE, product, period, t, **served[t]))
        elif hole is None:
            hole = t
    if hole is not None:
        records.append(store.gap(VENUE, product, period, hole, end, WHY))
    return records


def _state(root, product: str, period: str, settled: int) -> dict:
    return store.cursor(root, VENUE, period, product) or {
        "next_open_ms": settled, "back_open_ms": settled, "back_done": False}


def forward(root, product: str, period: str, *, now_ms: int, get, sleep, budget: list) -> int:
    """Bring a series up to its last settled period; the records written."""
    step = store.PERIODS[period]
    settled = (now_ms - SETTLE_MS) // step * step
    state, written = _state(root, product, period, settled), 0
    while budget[0] > 0 and state["next_open_ms"] < settled:
        first = state["next_open_ms"]
        end = min(first + WINDOW * step, settled)
        budget[0] -= 1
        served = _served(get, product, period, first, end)
        sleep(PAUSE)
        written += store.append(root, _judge(product, period, served, first, end), now_ms=now_ms)
        state["next_open_ms"] = end
        store.set_cursor(root, VENUE, period, product, state)
    return written


def backward(root, product: str, period: str, *, now_ms: int, get, sleep, budget: list) -> int:
    """Backfill a series window by window until a whole window serves nothing; the records written."""
    step = store.PERIODS[period]
    state, written = _state(root, product, period, (now_ms - SETTLE_MS) // step * step), 0
    while budget[0] > 0 and not state["back_done"]:
        end = state["back_open_ms"]
        budget[0] -= 1
        served = _served(get, product, period, end - WINDOW * step, end)
        sleep(PAUSE)
        if served:
            written += store.append(root, _judge(product, period, served, min(served), end), now_ms=now_ms)
            state["back_open_ms"] = min(served)
        else:
            state["back_done"] = True
        store.set_cursor(root, VENUE, period, product, state)
    return written


def collect(root, *, now_ms: int, get=_get, sleep=time.sleep, max_requests: int = 1500,
            products: "list | None" = None) -> dict:
    """One run over every product of `coinbase_usd.json`: every series brought forward first, then
    backfilled with the budget left; {written, requests, failed}."""
    budget = [max_requests]
    products = products if products is not None else sorted(p for p, _ in lists.LISTS["coinbase"]["symbols"].values())
    out = {"written": 0, "failed": []}
    for step in (forward, backward):
        for period in ("4h", "1h"):
            for product in products:
                try:
                    out["written"] += step(root, product, period, now_ms=now_ms, get=get, sleep=sleep, budget=budget)
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    out["failed"].append(f"{product} {period} {step.__name__} ({type(exc).__name__})")
    out["requests"] = max_requests - budget[0]
    return out
