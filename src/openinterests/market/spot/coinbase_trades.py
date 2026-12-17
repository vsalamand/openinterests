"""COINBASE TRADES, FOR THE TAKER SIDE (swing product mandate, lot 5, §0bis.3, Annexe B).

Coinbase's candles carry no side; its trades do. Exchange's public `products/{id}/trades`, 1 000 a page.
Coinbase's reference: « The side of a trade indicates the maker order side. The maker order is the order
that was open on the order book. A buy side indicates a down-tick because the maker was a buy order and
their order was removed. A sell side indicates an up-tick. » So a « sell » print is an aggressive BUY,
a « buy » print an aggressive SELL (5 000 BTC-USD trades of 2026-10-14: 693 « sell » against 168 « buy »
on up-ticks, 711 « buy » against 57 « sell » on down-ticks).

From now on only, never a massive backfill, for the products of the versioned, costed list
`coinbase_trades.json`, each polled at its own interval. A cursor per product holds the last trade id
read and the UTC hour being summed. Trade ids are consecutive per product, so a poll reads FORWARD from
the cursor, `after=<cursor + 1 001>` giving exactly the next 1 000 trades, at most MAX_PAGES a poll.
Measured 2026-10-14 on BTC-USD, HBAR-USD and PAXG-USD: a cursor of 1, 3, 7, 30 and 365 days ago still
pages exactly. A poll that falls behind (budget spent, 429, 5xx, an unreadable answer) loses nothing: the
cursor stays, the period from the hour being summed is PENDING CATCH-UP, said in the status file, and the
next polls resume it. An hour is closed when a later trade is read, or a minute after its end once the
poll has reached the newest trade; it is written as one `coinbase` 1h measure (taker buy and sell in base
and quote units, count); an hour without a trade is a measure of zero volume. Only ids that Coinbase's
answer itself skips are a gap, unrecoverable, recorded with those ids. The 4h measure is the sum of its
four closed UTC hours, or a gap when one of them is.
"""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.market.spot import lists, store

VENUE = "coinbase"
TRADES = "https://api.exchange.coinbase.com/products/{}/trades?limit=1000"
PAGE = 1000
LIST = json.loads((lists._HERE / "coinbase_trades.json").read_text(encoding="utf-8"))
H, FOUR = store.PERIODS["1h"], store.PERIODS["4h"]
MAX_PAGES, SETTLE_MS, PAUSE = 50, 60_000, 0.25
MISSING = "an hour of this 4h period is missing"
SUMS = ("volume", "quote_volume", "taker_buy", "taker_sell", "taker_buy_quote", "taker_sell_quote")
FAILURES = (OSError, ValueError, KeyError, TypeError, IndexError, InvalidOperation)


def _get(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "openinterests"}),
                                timeout=20) as r:
        return json.load(r)


def _ms(text: str) -> int:
    return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() * 1000)


def _s(d: Decimal) -> str:
    return format(d, "f")


def _empty(open_ms: int) -> dict:
    return {"open_ms": open_ms, "buy": "0", "sell": "0", "buy_quote": "0", "sell_quote": "0", "n": 0}


def _measure(product: str, hour: dict) -> dict:
    buy, sell = Decimal(hour["buy"]), Decimal(hour["sell"])
    bq, sq = Decimal(hour["buy_quote"]), Decimal(hour["sell_quote"])
    return store.measure(VENUE, product, "1h", hour["open_ms"], volume=_s(buy + sell), quote_volume=_s(bq + sq),
                         taker_buy=hour["buy"], taker_sell=hour["sell"], taker_buy_quote=hour["buy_quote"],
                         taker_sell_quote=hour["sell_quote"], trades=hour["n"])


def add(hour: dict, trade: dict) -> None:
    """One trade into its hour: a maker « sell » (up-tick) is an aggressive buy."""
    size = Decimal(trade["size"])
    key = "buy" if trade["side"] == "sell" else "sell"
    hour[key] = _s(Decimal(hour[key]) + size)
    hour[key + "_quote"] = _s(Decimal(hour[key + "_quote"]) + size * Decimal(trade["price"]))
    hour["n"] += 1


def _close(product: str, hour: dict, until_ms: int, records: list) -> dict:
    while hour["open_ms"] + H <= until_ms:
        records.append(_measure(product, hour))
        hour = _empty(hour["open_ms"] + H)
    return hour


def poll(root, product: str, *, now_ms: int, get, sleep, max_pages: int = MAX_PAGES) -> dict:
    """One poll, forward from the cursor: {records, requests, caught_up, error}. What was read before an
    error is kept; the rest waits for the next poll."""
    state = store.cursor(root, VENUE, "trades", product)
    if state is None:                      # from now on: the next full hour is the first one summed
        page = get(TRADES.format(product))
        sleep(PAUSE)
        start = ((_ms(page[0]["time"]) if page else now_ms) // H + 1) * H
        store.set_cursor(root, VENUE, "trades", product, {
            "last_id": page[0]["trade_id"] if page else 0, "polled_ms": now_ms, "hour": _empty(start)})
        return {"records": [], "requests": 1, "caught_up": True, "error": None}
    last, hour = state["last_id"], state["hour"]
    expected = state.get("next_id", last + 1)    # the next id to sum; `last`: where the next window starts
    records, sent, caught_up, error = [], 0, False, None
    while sent < max_pages:
        ceiling = last + PAGE              # the window this page covers: ids last+1 .. ceiling
        try:
            sent += 1
            page = get(TRADES.format(product) + f"&after={ceiling + 1}")
            sleep(PAUSE)
            new = sorted(((t["trade_id"], _ms(t["time"]), t) for t in page if t["trade_id"] > last),
                         key=lambda x: x[0])
            top = new[-1][0] if new else last
            if top < ceiling and (not new or hour["open_ms"] + H <= now_ms - SETTLE_MS):
                # the window not full at its top, and an hour would close by time: is it the newest trade?
                sent += 1
                head = get(TRADES.format(product))
                sleep(PAUSE)
                newest = max((t["trade_id"] for t in head), default=0)
                if newest > ceiling and not new:
                    last = ceiling         # the window empty, trades beyond it: absent from Coinbase's answer
                    continue
                if newest > top:           # trades beyond the window's top: read on
                    ceiling = None
        except FAILURES as exc:
            error = f"{type(exc).__name__}{f' {exc.code}' if hasattr(exc, 'code') else ''}"
            break
        for tid, at, trade in new:
            if tid != expected:            # ids Coinbase's own answer skips: unrecoverable, said with them
                resume = (at // H + 1) * H
                records.append(store.gap(VENUE, product, "1h", hour["open_ms"], resume,
                                         f"trade ids {expected}..{tid - 1} absent from Coinbase's answer"))
                hour = _empty(resume)
            hour = _close(product, hour, at, records)
            if at >= hour["open_ms"]:
                add(hour, trade)
            expected = tid + 1
        last = max(last, top)
        if ceiling is not None and top < ceiling:      # the window not full at its top: the newest is read
            caught_up = True
            break
    if caught_up:
        hour = _close(product, hour, now_ms - SETTLE_MS, records)
    records += four_hours(root, product, records)
    store.append(root, records, now_ms=now_ms)
    store.set_cursor(root, VENUE, "trades", product, {"last_id": last, "next_id": expected,
                                                      "polled_ms": now_ms, "hour": hour})
    return {"records": records, "requests": sent, "caught_up": caught_up, "error": error}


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
            total = {f: _s(sum(Decimal(h[f]) for h in hours)) for f in SUMS
                     if all(h.get(f) is not None for h in hours)}
            out.append(store.measure(VENUE, product, "4h", end - FOUR, **total,
                                     trades=sum(h["trades"] for h in hours)))
        elif any(t in measures or any(g["gap_from_ms"] <= t < g["gap_to_ms"] for g in gaps) for t in opens):
            out.append(store.gap(VENUE, product, "4h", end - FOUR, end, MISSING))
    return out


def status_path(root) -> Path:
    return Path(root) / VENUE / "trades" / "status.json"


def read_status(root) -> dict:
    path = status_path(root)
    empty = {"schema": "openinterests-spot-status/1", "updated_ms": None, "markets": {}}
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def _market_status(root, product: str, before: dict, got: "dict | None", now_ms: int) -> dict:
    """One market's line: last success, cursor, state, last error, and its gaps — the pending catch-up
    first (the period not yet closed when the market is behind or failing), then the recorded ones."""
    state = store.cursor(root, VENUE, "trades", product) or {}
    out = {"last_success_ms": before.get("last_success_ms"), "last_error": before.get("last_error"),
           "cursor": {"last_id": state.get("last_id"), "hour_open_ms": (state.get("hour") or {}).get("open_ms")},
           "state": before.get("state", "current")}
    if got is not None:
        if got["error"]:
            out["last_error"] = {"at_ms": now_ms, "why": got["error"]}
            out["state"] = "failing"
        else:
            out["last_success_ms"] = now_ms
            out["state"] = "current" if got["caught_up"] else "catching up"
    gaps = [{"from_ms": g["gap_from_ms"], "to_ms": g["gap_to_ms"], "reason": g["why"], "status": "unrecoverable"}
            for g in store.read(root, VENUE, "1h", product)[1]]
    if out["state"] != "current" and out["cursor"]["hour_open_ms"] is not None:
        why = out["last_error"]["why"] if out["state"] == "failing" else f"more than {MAX_PAGES} pages behind"
        gaps.insert(0, {"from_ms": out["cursor"]["hour_open_ms"], "to_ms": now_ms, "status": "pending catch-up",
                        "reason": why})
    out["gaps"] = gaps
    return out


#: THE PRODUCTS SPOTTING WATCHES (epic-spotting-notifications, AD-4), written by its run: `{products: [...], t_ms}`
WATCHED = "watched.json"


def watched(root, *, now_ms: "int | None" = None) -> frozenset:
    """The products of the markets spotting watches, made due at the first run after each 1h close; none once its
    last run is two hours old (spotting stopped)."""
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    try:
        doc = json.loads((status_path(root).parent / WATCHED).read_text(encoding="utf-8"))
        if now_ms - int(doc.get("t_ms") or 0) > 2 * H:
            return frozenset()
        return frozenset(str(p) for p in doc.get("products") or ())
    except (OSError, ValueError, AttributeError, TypeError):
        return frozenset()


def collect(root, *, now_ms: int, get=_get, sleep=time.sleep, products: "dict | None" = None,
            hourly: frozenset = frozenset()) -> dict:
    """One run: every product of the list whose interval has elapsed, each isolated from the others;
    the status file rewritten. {written, requests, polled, failed}. `hourly`: products also due at the first run
    after each 1h close (spotting's, `watched`)."""
    products = products if products is not None else {p["product"]: p["every_minutes"]
                                                       for p in LIST["products"].values()}
    status, out = read_status(root), {"written": 0, "requests": 0, "polled": 0, "failed": []}
    for product, every in sorted(products.items()):
        state, got = store.cursor(root, VENUE, "trades", product), None
        before = status["markets"].get(product, {})
        due = not state or before.get("state", "current") != "current" or \
            now_ms - state["polled_ms"] >= every * 60_000 - SETTLE_MS or \
            (product in hourly and state["polled_ms"] // H < now_ms // H)
        if due:
            out["polled"] += 1
            try:
                got = poll(root, product, now_ms=now_ms, get=get, sleep=sleep)
            except FAILURES as exc:       # the first read of a new market: nothing to keep
                got = {"records": [], "requests": 1, "caught_up": False, "error": type(exc).__name__}
            out["written"] += len(got["records"])
            out["requests"] += got["requests"]
            if got["error"]:
                out["failed"].append(f"{product} ({got['error']})")
        status["markets"][product] = _market_status(root, product, before, got, now_ms)
    status["updated_ms"] = now_ms
    path = status_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.with_suffix(".tmp").write_text(json.dumps(status, indent=1, sort_keys=True), encoding="utf-8")
    path.with_suffix(".tmp").replace(path)
    return out
