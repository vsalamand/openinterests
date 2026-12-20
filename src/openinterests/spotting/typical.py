"""A SPOTTED EVENT'S TYPICAL ORDER, REVIEWED AT ITS CLOSE (epic-pre-order-review, PRD 4.5 « The spotting link »,
PO-REQ-99 to PO-REQ-101; technical design 2.4.0, AD-85 to AD-87; contract `typical_line`).

- THE TYPICAL ORDER (AD-85) is the order the event's « Set Long stop & target » or « Set Short stop & target » would
  fill, by the spotting PRD's « Ticket from the event » table, as one pure function: the side of the event's move (a
  funding flip, one Long and one Short, each its own line); the event's close at market; the stop one price step
  beyond the event candles' adverse extreme, or for a flip the nearest key level against the side; the target the
  first key level beyond the close on the side, none when there is none; no size (no market fact reads one). The key
  levels are those in force at the close, as the market map holds them (`detect.levels_at`).
- ITS REVIEW (AD-86): every fact of the catalogue given (the followed account's person's) on the market map of the
  event's close, read as swing whatever the target's distance, the account's facts and G11 not applicable
  (`facts.evaluate(..., typical=True)`), then the selection with nothing said: the rows it would show, shown to no one.

Pure but for `map_of`, the map of a coin at a close that the caller builds (`scripts/machine/spotting.py`, AD-87: its
candles as of the close, no capture after it): no clock, no file, no network here."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.market import horizon as hz
from openinterests.market.chart import price_decimals
from openinterests.preorder import facts as fx
from openinterests.preorder import record
from openinterests.preorder.select import select
from openinterests.spotting import detect

V = 1
LONG, SHORT = "long", "short"
#: EVERY TYPICAL ORDER IS READ AS SWING (PO-REQ-100), its reason recorded with it
REASON = "typical"
HORIZON = (hz.SWING, REASON)
#: WHY A SIDE HAS NO ORDER (contract `typical_line.skipped`): never a guessed order
NO_STOP_LEVEL, NO_CLOSE, LEVELS_NOT_READ, STOP_PASSED = "no_stop_level", "no_close", "levels_not_read", "stop_passed"
MAP_NOT_BUILT, REVIEW_FAILED = "map_not_built", "review_failed"
#: THE MAP'S LEVELS SERIES (`preorder.map.LEVELS`)
LEVELS = "Levels"


def step(price: D) -> D:
    """One price step at `price`: one unit of its quoted decimals (`chart.price_decimals`: five significant figures,
    six decimals at most)."""
    return D(1).scaleb(-price_decimals(price))


def sides(event: dict) -> list:
    """The sides an event's button fills: its move's (up Long, down Short); a funding flip, both."""
    if event["kind"] == detect.FUNDING_FLIP:
        return [LONG, SHORT]
    return [LONG if event.get("move") == detect.UP else SHORT]


def orders(event: dict, levels: "list | None") -> list:
    """`[{side, order, skipped}]`, one per side (AD-85): `order` `{side, type: market, entry, stop, target}` as strings
    (target None when no key level lies beyond the close), or None with `skipped` its reason. `levels`: the key levels
    in force at the event's close, `[{name, price}]` (swept or not: the table says « key level »); None, not read."""
    out = []
    close = event.get("close")
    if close is None:
        return [{"side": s, "order": None, "skipped": NO_CLOSE} for s in sides(event)]
    if levels is None:
        return [{"side": s, "order": None, "skipped": LEVELS_NOT_READ} for s in sides(event)]
    c = D(str(close))
    prices = sorted({D(str(lv["price"])) for lv in levels})
    above = [p for p in prices if p > c]
    below = [p for p in prices if p < c]
    for side in sides(event):
        long = side == LONG
        target = (above[0] if above else None) if long else (below[-1] if below else None)
        if event["kind"] == detect.FUNDING_FLIP:
            stop = (below[-1] if below else None) if long else (above[0] if above else None)
            if stop is None:
                out.append({"side": side, "order": None, "skipped": NO_STOP_LEVEL})
                continue
        else:
            x = D(str(event["extreme"]))
            stop = x - step(x) if long else x + step(x)
            if (stop >= c) if long else (stop <= c):
                out.append({"side": side, "order": None, "skipped": STOP_PASSED})
                continue
        out.append({"side": side, "skipped": None, "order": {
            "side": side, "type": "market", "entry": str(close), "stop": str(stop),
            "target": None if target is None else str(target)}})
    return out


def _line(event: dict, side: str, now_ms: int, **kw) -> dict:
    """One typical order's line (contract `typical_line`), market-level, no address."""
    out = {"v": V, "t_ms": int(now_ms), "event_id": event["id"], "coin": event["coin"], "kind": event["kind"],
           "close_ms": int(event["close_ms"]), "side": side, "order": None, "skipped": None,
           "horizon": {"value": HORIZON[0], "reason": HORIZON[1]}, "catalogue": None, "map_close_ms": None,
           "inputs": {}, "facts": [], "shown": [], "dropped": [], "flagged": False}
    out.update(kw)
    return out


def review(event: dict, m: dict, catalogue, now_ms: int, live_of=None) -> list:
    """THE EVENT'S TYPICAL ORDERS REVIEWED ON `m`, the market map of its close (AD-86): one line per side."""
    if int(m.get("close_ms") or 0) != int(event["close_ms"]):
        raise ValueError(f"the map's close {m.get('close_ms')} is not the event's {event['close_ms']}")
    #: THE KEY LEVELS' PRICES come from the Daily candles alone: held when the map lists them, even with their spent
    #: state not read (the facts reading them then say so); none listed and the series not read, no order
    read = ((m.get("inputs") or {}).get(LEVELS) or {}).get("state") == "read"
    listed = [{"name": lv["name"], "price": lv["price"]} for lv in m.get("levels") or ()]
    levels = listed if listed or read else None
    out = []
    for got in orders(event, levels):
        side, order = got["side"], got["order"]
        base = {"catalogue": catalogue.version, "map_close_ms": m.get("close_ms"),
                "inputs": {k: dict(v) if isinstance(v, dict) else {"state": v}
                           for k, v in (m.get("inputs") or {}).items()}}
        if order is None:
            out.append(_line(event, side, now_ms, skipped=got["skipped"], **base))
            continue
        reads = live_of is not None and catalogue.reads("predicted_funding")
        #: AT THE EVENT'S CLOSE (design 2.5.0, AD-92): the market hours read then, never a later instant
        facts = fx.evaluate(dict(order, coin=event["coin"], at_ms=int(event["close_ms"])), m, None, HORIZON, catalogue,
                            typical=True, live=live_of(event["coin"], int(event["close_ms"])) if reads else None)
        sel = select(facts, catalogue, None, side=side, said=None)
        shown = [{k: r.get(k) for k in ("id", "left", "right", "colour")} for r in sel["rows"]]
        out.append(_line(event, side, now_ms, order=order, facts=facts, shown=shown, dropped=sel["dropped"],
                         flagged=record.flagged(shown), **base))
    return out


def review_events(events: list, map_of, catalogue, now_ms: int, live_of=None) -> list:
    """THE CLOSE'S EVENTS REVIEWED (AD-86, AD-87): one map per coin and close, `map_of(coin, close_ms)`, shared by its
    events; a map that cannot be built is said on its events' lines (`map_not_built: <why>`), never a stop."""
    out, maps = [], {}
    for e in events or ():
        key = (e["coin"], int(e["close_ms"]))
        if key not in maps:
            try:
                maps[key] = map_of(*key)
            except Exception as exc:                    # noqa: BLE001 — a map not built is said, never a stop
                maps[key] = f"{MAP_NOT_BUILT}: {type(exc).__name__}: {exc}"[:200]
        m = maps[key]
        if isinstance(m, str):
            out += [_line(e, s, now_ms, skipped=m, catalogue=catalogue.version) for s in sides(e)]
            continue
        try:
            #: `live_of(coin, close_ms)`: what a review reads as of its instant, here the event's close (AD-94)
            out += review(e, m, catalogue, now_ms, live_of)
        except Exception as exc:                        # noqa: BLE001 — one event's review never stops the others
            why = f"{REVIEW_FAILED}: {type(exc).__name__}: {exc}"[:200]
            out += [_line(e, s, now_ms, skipped=why, catalogue=catalogue.version) for s in sides(e)]
    return out
