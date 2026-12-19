"""THE REPLAY OF HIS OWN ORDERS (epic-pre-order-review PO-REQ-64, « Measure »; coach spine AD-59; technical design 2.2.0,
AD-79): what an order he typed and did not send would have done, on Hyperliquid's 15-minute candles from its instant.

ONLY HIS ORDERS: `replay` accepts an `Order`, built only by `from_session` (a review session's original order,
abandoned, or changed and not sent) — never an event, a strategy, a market or a fact (P3: no edge research). Each with
its own stop and target.

THE RULE (PRD « Measure », « Replay rule »):
- a Market fills at the recorded entry at its instant; a Limit when a candle trades through its price (beyond it, not
  at it) within 24 hours, else « not filled » (counted apart, R zero);
- from the fill, the first of the stop or the target touched closes it; both in one candle, the stop counts first; in
  a Limit's fill candle, its stop only;
- the candles not read from its instant (the first one more than 15 minutes after it): « candles not read », waiting;
- without a target: closed at the close after the account's winners' median holding time over its last 30 closed
  trades (3 days under 10 winners); a target never touched: closed at the close after 7 days (intraday reading) or 21
  days (swing reading);
- the taker fee on both legs; the hourly funding in force on the notional held (not read: said, not counted);
- R = its result in dollars ÷ the order's 1R; without a stop, no R: dollars only.
The candles are read before (one `candleSnapshot` of 15m, about 52 days); a replay whose exit is past the last candle
read is « open », never guessed. Nothing is kept but the result. Pure."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal as D

M15, H, DAY = 15 * 60_000, 3_600_000, 86_400_000
#: A LIMIT NOT FILLED WITHIN THIS LONG IS « NOT FILLED »
LIMIT_WITHIN_MS = DAY
#: A TARGET NEVER TOUCHED: CLOSED AFTER THIS LONG, by the horizon read
TARGET_CUT_MS = {"intraday": 7 * DAY, "swing": 21 * DAY}
#: NO TARGET: THE WINNERS' MEDIAN HOLDING TIME over the last 30 closed trades; under 10 winners, 3 days
WINNERS_OF, WINNERS_FROM, NO_TARGET_DEFAULT_MS = 30, 10, 3 * DAY
#: THE TAKER FEE ON EACH LEG (`orders.fees.BASE_TAKER`, as `preorder.facts.TAKER`)
TAKER = D("0.00045")
FILLED, NOT_FILLED, OPEN, UNREAD = "filled", "not filled", "open", "candles not read"
STOP, TARGET, TIME = "stop", "target", "time"
#: THE ORIGINALS REPLAYED (spine AD-59): from his review sessions; the circuit breaker's refused orders and structure
#: management's comparison will be built by their own epics, never from an event
SOURCES = ("abandoned", "changed")


@dataclass(frozen=True)
class Order:
    """ONE ORDER OF HIS, as he typed it. Built only by `from_session`."""
    coin: str
    side: str
    type: str
    entry: D
    stop: "D | None"
    target: "D | None"
    size: D
    at_ms: int
    horizon: str
    source: str
    session: str


def _d(x) -> "D | None":
    return None if x is None or x == "" else D(str(x))


def from_session(session: dict) -> "Order | None":
    """THE ORIGINAL ORDER OF A REVIEW SESSION ENDED abandoned, or changed and not sent: `session` `{session, outcome,
    original: its drawn line}`; None for any other session, or an original without its entry or its size."""
    if session.get("outcome") not in SOURCES:
        return None
    line = session.get("original") or {}
    t = line.get("ticket") or {}
    entry, size = _d(t.get("entry")), _d(t.get("size"))
    if entry is None or size is None or size <= 0 or t.get("side") not in ("long", "short") \
            or t.get("type") not in ("market", "limit"):
        return None
    return Order(coin=line["coin"], side=t["side"], type=t["type"], entry=entry, stop=_d(t.get("stop")),
                 target=_d(t.get("target")), size=size, at_ms=int(line["t_ms"]),
                 horizon=(line.get("horizon") or {}).get("value") or "swing", source=session["outcome"],
                 session=str(session.get("session")))


def one_r(order: Order) -> "D | None":
    return None if order.stop is None else order.size * abs(order.entry - order.stop)


def winners_hold_ms(trades) -> int:
    """THE ACCOUNT'S WINNERS' MEDIAN HOLDING TIME over its last 30 closed trades (`{opened_ms, closed_ms, net}`), 3 days
    under 10 winners."""
    import statistics
    last = sorted(trades or (), key=lambda t: -int(t["closed_ms"]))[:WINNERS_OF]
    held = [int(t["closed_ms"]) - int(t["opened_ms"]) for t in last if D(str(t["net"])) > 0]
    return int(statistics.median(held)) if len(held) >= WINNERS_FROM else NO_TARGET_DEFAULT_MS


def _funding(order: Order, from_ms: int, to_ms: int, rates) -> "D | None":
    """The funding the order's side pays (−) or receives (+) on its notional at entry for every hour in [from, to):
    `rates` `{time_ms: rate}` (a rate's time taken to its hour: Hyperliquid's carry a few milliseconds); no hour in
    between, 0; None not read, or an hour missing."""
    h = (from_ms // H + 1) * H
    if h >= to_ms:
        return D(0)
    if rates is None:
        return None
    by_hour = {int(t) // H * H: r for t, r in rates.items()}
    sign = D(1) if order.side == "long" else D(-1)
    total = D(0)
    while h < to_ms:
        r = by_hour.get(h)
        if r is None:
            return None
        total -= sign * D(str(r)) * order.entry * order.size
        h += H
    return total


def replay(order: Order, candles, *, hold_ms: int, rates=None, taker: D = TAKER) -> dict:
    """WHAT `order` WOULD HAVE DONE on `candles` (15m, `{t, o, h, l, c}`, open time in ms, oldest first; only those
    opening at or after its instant are read): `{status: filled|not filled|open, reason: stop|target|time|None,
    fill_ms, exit_ms, exit, usd, r, funding: read?}`. `hold_ms` the account's winners' median (`winners_hold_ms`)."""
    if not isinstance(order, Order):
        raise TypeError("only his own orders are replayed (coach spine AD-59)")
    long = order.side == "long"
    rows = sorted((k for k in candles or () if int(k["t"]) >= order.at_ms), key=lambda k: int(k["t"]))
    out = {"status": OPEN, "reason": None, "fill_ms": None, "exit_ms": None, "exit": None, "usd": None, "r": None,
           "funding": None}
    #: THE CANDLES FROM ITS INSTANT, or none read: the first one opens within 15 minutes after it (the snapshot keeps
    #: about 52 days) — never a later start taken for its instant
    if not rows or int(rows[0]["t"]) > order.at_ms + M15:
        return dict(out, status=UNREAD)
    i = 0
    if order.type == "market":
        fill_ms = order.at_ms
    else:
        fill_ms = None
        while i < len(rows) and int(rows[i]["t"]) < order.at_ms + LIMIT_WITHIN_MS:
            k = rows[i]
            #: TRADED THROUGH, not touched
            if (D(str(k["l"])) < order.entry) if long else (D(str(k["h"])) > order.entry):
                fill_ms = int(k["t"])
                break
            i += 1
        if fill_ms is None:
            if rows and int(rows[-1]["t"]) + M15 >= order.at_ms + LIMIT_WITHIN_MS:
                return dict(out, status=NOT_FILLED, usd=D(0), r=D(0) if order.stop is not None else None)
            return out
    out["fill_ms"] = fill_ms
    cut = fill_ms + (TARGET_CUT_MS.get(order.horizon, TARGET_CUT_MS["swing"]) if order.target is not None
                     else int(hold_ms))
    exit_px, exit_ms, reason = None, None, None
    for n, k in enumerate(rows[i:]):
        t, low, high = int(k["t"]), D(str(k["l"])), D(str(k["h"]))
        if order.stop is not None and ((low <= order.stop) if long else (high >= order.stop)):
            exit_px, exit_ms, reason = order.stop, t + M15, STOP
            break
        #: A LIMIT'S FILL CANDLE: its stop counts, its target never (the high may have come before the fill)
        limit_fill = order.type == "limit" and n == 0
        if order.target is not None and not limit_fill and (
                (high >= order.target) if long else (low <= order.target)):
            exit_px, exit_ms, reason = order.target, t + M15, TARGET
            break
        if t + M15 >= cut:
            exit_px, exit_ms, reason = D(str(k["c"])), t + M15, TIME
            break
    if exit_px is None:
        return out
    sign = D(1) if long else D(-1)
    gross = sign * (exit_px - order.entry) * order.size
    fees = taker * order.size * (order.entry + exit_px)
    paid = _funding(order, fill_ms, exit_ms, rates)
    usd = gross - fees + (paid or D(0))
    risk = one_r(order)
    return {"status": FILLED, "reason": reason, "fill_ms": fill_ms, "exit_ms": exit_ms, "exit": exit_px, "usd": usd,
            "r": None if not risk else usd / risk, "funding": paid is not None}
