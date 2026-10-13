"""COINBASE TRADES, FOR THE TAKER SIDE (swing product mandate, lot 5, §0bis.3, Annexe B).

Coinbase's candles carry no side; its trades do. Exchange's public `products/{id}/trades`, 1 000 a page,
newest first, `after=<trade id>` for the page before. A trade's `side` is the MAKER's: « sell » is an
up-tick, the taker BOUGHT; « buy » is a down-tick, the taker sold.

From now on only, never a massive backfill, for the products of the versioned, costed list
`coinbase_trades.json` (`scripts/spot/coinbase_trades_list.py`), each polled at its own interval. A
cursor per product holds the last trade id read and the UTC hour being summed. Trade ids are
consecutive, so a poll that reaches back to the cursor has seen every trade: an hour is closed when a
later trade is seen or a minute after its end, and written as one `coinbase` 1h measure (taker buy and
sell in base units, quote volume, count); an hour without a trade is a measure of zero volume. A poll
that cannot reach the cursor within its page budget records the hours it could not see as a gap, never
filled. The 4h measure is the sum of its four closed UTC hours, or a gap when one of them is missing.
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime
from decimal import Decimal

from openinterests.research.spot import lists, store

VENUE = "coinbase"
TRADES = "https://api.exchange.coinbase.com/products/{}/trades?limit=1000"
LIST = json.loads((lists._HERE / "coinbase_trades.json").read_text(encoding="utf-8"))
H, FOUR = store.PERIODS["1h"], store.PERIODS["4h"]
MAX_PAGES, SETTLE_MS, PAUSE = 50, 60_000, 0.25
BEHIND = f"trades not read: more than {MAX_PAGES} pages behind the cursor"
MISSING = "an hour of this 4h period is missing"


def _get(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "openinterests"}),
                                timeout=20) as r:
        return json.load(r)


def _ms(text: str) -> int:
    return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)


def _s(d: Decimal) -> str:
    return format(d, "f")


def _empty(open_ms: int) -> dict:
    return {"open_ms": open_ms, "buy": "0", "sell": "0", "quote": "0", "n": 0}


def _measure(product: str, hour: dict) -> dict:
    buy, sell = Decimal(hour["buy"]), Decimal(hour["sell"])
    return store.measure(VENUE, product, "1h", hour["open_ms"], volume=_s(buy + sell), quote_volume=hour["quote"],
                         taker_buy=hour["buy"], taker_sell=hour["sell"], trades=hour["n"])


def add(hour: dict, trade: dict) -> None:
    """One trade into its hour: a maker « sell » is a taker buy."""
    size = Decimal(trade["size"])
    key = "buy" if trade["side"] == "sell" else "sell"
    hour[key] = _s(Decimal(hour[key]) + size)
    hour["quote"] = _s(Decimal(hour["quote"]) + size * Decimal(trade["price"]))
    hour["n"] += 1


def poll(root, product: str, *, now_ms: int, get, sleep) -> "tuple[list, int]":
    """One poll of a product: (records written, requests sent)."""
    state = store.cursor(root, VENUE, "trades", product)
    pages = [get(TRADES.format(product))]
    sleep(PAUSE)
    if state is None:                      # from now on: the next full hour is the first one summed
        newest = pages[0][0] if pages[0] else None
        start = (((_ms(newest["time"]) if newest else now_ms) // H) + 1) * H
        store.set_cursor(root, VENUE, "trades", product, {"last_id": newest["trade_id"] if newest else 0,
                                                          "polled_ms": now_ms, "hour": _empty(start)})
        return [], 1
    last = state["last_id"]
    while pages[-1] and pages[-1][-1]["trade_id"] > last + 1 and len(pages) < MAX_PAGES:
        pages.append(get(TRADES.format(product) + f"&after={pages[-1][-1]['trade_id']}"))
        sleep(PAUSE)
    new = sorted((t for page in pages for t in page if t["trade_id"] > last), key=lambda t: t["trade_id"])
    records, hour = [], state["hour"]
    if new and new[0]["trade_id"] > last + 1:          # the cursor not reached: the unseen hours are a gap
        resume = (_ms(new[0]["time"]) // H + 1) * H
        records.append(store.gap(VENUE, product, "1h", hour["open_ms"], resume, BEHIND))
        hour = _empty(resume)
    for t in new:
        at = _ms(t["time"])
        while at >= hour["open_ms"] + H:
            records.append(_measure(product, hour))
            hour = _empty(hour["open_ms"] + H)
        if at >= hour["open_ms"]:
            add(hour, t)
    while hour["open_ms"] + H + SETTLE_MS <= now_ms:
        records.append(_measure(product, hour))
        hour = _empty(hour["open_ms"] + H)
    records += four_hours(root, product, records)
    store.append(root, records, now_ms=now_ms)
    store.set_cursor(root, VENUE, "trades", product, {"last_id": new[-1]["trade_id"] if new else last,
                                                      "polled_ms": now_ms, "hour": hour})
    return records, len(pages)


def four_hours(root, product: str, records: list) -> list:
    """The 4h records completed by these 1h records: the sum of its four closed hours, else a gap."""
    ends = [r.get("close_ms", r.get("gap_to_ms")) for r in records]
    bounds = range(-(-min(ends, default=1) // FOUR) * FOUR, max(ends, default=0) + 1, FOUR)
    if not bounds:
        return []
    measures, gaps = store.read(root, VENUE, "1h", product)
    measures.update({r["open_ms"]: r for r in records if "open_ms" in r})
    gaps = gaps + [r for r in records if "gap_from_ms" in r]
    out = []
    for end in bounds:
        opens = [end - FOUR + i * H for i in range(4)]
        if all(t in measures for t in opens):
            hours = [measures[t] for t in opens]
            total = {f: _s(sum(Decimal(h[f]) for h in hours))
                     for f in ("volume", "quote_volume", "taker_buy", "taker_sell")}
            out.append(store.measure(VENUE, product, "4h", end - FOUR, **total,
                                     trades=sum(h["trades"] for h in hours)))
        elif any(t in measures or any(g["gap_from_ms"] <= t < g["gap_to_ms"] for g in gaps) for t in opens):
            out.append(store.gap(VENUE, product, "4h", end - FOUR, end, MISSING))
    return out


def collect(root, *, now_ms: int, get=_get, sleep=time.sleep, products: "dict | None" = None) -> dict:
    """One run: every product of the list whose interval has elapsed; {written, requests, failed}."""
    products = products if products is not None else {p["product"]: p["every_minutes"]
                                                       for p in LIST["products"].values()}
    out = {"written": 0, "requests": 0, "failed": []}
    for product, every in sorted(products.items()):
        state = store.cursor(root, VENUE, "trades", product)
        if state and now_ms - state["polled_ms"] < every * 60_000 - SETTLE_MS:
            continue
        try:
            records, sent = poll(root, product, now_ms=now_ms, get=get, sleep=sleep)
            out["written"] += len(records)
            out["requests"] += sent
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            out["failed"].append(f"{product} ({type(exc).__name__})")
    return out
