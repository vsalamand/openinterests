"""THE TICKET FILLED FROM A LIVE EVENT (epic-spotting-notifications, story 7.3; technical design AD-16, AD-21; contract
`ticket_fill`): pure functions, no clock, no file, no network — the route reads, these judge.

- `ended_at`: when the event ended, judged on the kept 1h closes and funding means up to now (`detect.alive`), None
  while it lives: exact in the minutes between a close and the run that rewrites `live.json` (AD-21);
- `fill`: the stop and the target the event gives for the side the ticket holds — a level event's stop one price step
  beyond its candles' adverse extreme, a funding flip's the nearest key level against the side; the target the first
  key level beyond the price on the side, or none — or why none is set (`stop_passed`, `no_stop_level`).

Nothing here sizes, saves or sends: the route saves through `Desk.prepare`, the ticket's one save path, and the ticket
sizes it by its own rule (`sizing.size_at`)."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from openinterests.spotting import detect as dt

H = dt.H
#: THE FOUR REFUSALS OF A PRESS (contract `ticket_fill.response`), in the order AD-16 checks them
CHANGED, ENDED, STOP_PASSED, NO_STOP_LEVEL = "changed", "ended", "stop_passed", "no_stop_level"
#: HYPERLIQUID'S PRICE RULE, `execution.l4.intention.representable_price`'s: five significant figures, at most
#: 6 − szDecimals decimals, an integer always allowed (named here: a reader of prices imports no order module)
SIGNIFICANT, DECIMAL_BUDGET = 5, 6


def price_step(price: Decimal, sz_decimals: int) -> Decimal:
    """AD-16: THE SMALLEST INCREMENT `representable_price` ALLOWS AT `price` for the market's size decimals — $0.01 on
    SOL at $181.96, $1 on BTC at $101,498 (an integer is always a price)."""
    digits = Decimal(price).adjusted() + 1
    return Decimal(1).scaleb(-min(max(SIGNIFICANT - digits, 0), DECIMAL_BUDGET - int(sz_decimals)))


def _closes(candles: list) -> list:
    return [(int(k["t"]) + H, k["c"]) for k in candles]


def _means(funding: dict, after_ms: int, until_ms: int) -> list:
    """`[(close_ms, mean)]`: the 24-hour mean at each 1h close after `after_ms` up to `until_ms`, where it is judged."""
    out = []
    for c in range(int(after_ms) + H, int(until_ms) + 1, H):
        mean, _ = dt.funding_mean(funding, c)
        if mean is not None:
            out.append((c, mean))
    return out


def ended_at(event: dict, candles: list, funding: dict, now_ms: int) -> "int | None":
    """WHEN THE EVENT ENDED (SP-REQ-33, AD-16 step 2): None while `detect.alive` holds at `now_ms`; else the first later
    1h close that undid it, else its close plus 24 hours. `candles`: the market's kept closed 1h candles; `funding`:
    `{paid, in_force}` as the run keeps it (a level event reads no funding)."""
    close = int(event["close_ms"])
    flip = event["kind"] == dt.FUNDING_FLIP
    closes = [] if flip else _closes(candles)
    means = _means(funding or {}, close, now_ms) if flip else []
    if dt.alive(event, closes, means, int(now_ms)):
        return None
    end = min(int(now_ms), close + dt.LIFE_MS)
    for t in range(close + H, end + 1, H):
        if not dt.alive(event, closes, means, t):
            return t
    return close + dt.LIFE_MS


def end_text(end_ms: int, now_ms: int) -> str:
    """`asset.chip.ended`'s `{end}`: « 19:00 UTC » when the event ended this UTC day, the date alone, « Dec 15 », when
    earlier."""
    end = datetime.fromtimestamp(end_ms / 1000, timezone.utc)
    if end.date() == datetime.fromtimestamp(now_ms / 1000, timezone.utc).date():
        return end.strftime("%H:%M UTC")
    return f"{end.strftime('%b')} {end.day}"


def _event_candles(event: dict, candles: list) -> "list | None":
    """THE CANDLES THE EVENT WAS JUDGED ON: the closed hour for a sweep, the two closed hours of a break that held; None
    when one is not kept."""
    by_t = {int(k["t"]): k for k in candles}
    n = 2 if event["kind"] == dt.BREAK_HOLD else 1
    got = [by_t.get(int(event["close_ms"]) - i * H) for i in range(1, n + 1)]
    return None if any(k is None for k in got) else got


def _adverse(event: dict, candles: list, long: bool) -> "Decimal | None":
    """THE EVENT CANDLES' EXTREME AGAINST THE SIDE: their low for a Long, their high for a Short; from the record's own
    `extreme` when it is that side's and the candles are not kept; None otherwise."""
    used = _event_candles(event, candles)
    if used is not None:
        return min(Decimal(str(k["l"])) for k in used) if long else max(Decimal(str(k["h"])) for k in used)
    if event.get("extreme") is not None and event.get("move") == (dt.UP if long else dt.DOWN):
        return Decimal(str(event["extreme"]))
    return None


def fill(event: dict, side: str, mid: Decimal, levels: list, sz_decimals: int, candles: list,
         entry: "Decimal | None" = None) -> dict:
    """AD-16 STEPS 4 AND 5: `{stop, target}` (Decimal; `target` None when no key level lies beyond the price on the side,
    SP-REQ-29), or `{refused: no_stop_level}` (a funding flip with no key level against the side, SP-REQ-30), or
    `{refused: stop_passed, stop}` (the price at or beyond the stop, SP-REQ-31), or `{unread: True}` (a level event
    whose candles are not kept: nothing to measure the stop from). `levels`: the key levels in force now
    (`levels.key_levels`), `[{name, price}]`; `mid`: the price the ticket reads; `entry`: a Limit ticket's own price —
    the stop then on the right side of both (a Long's under the price and the entry, a Short's over both: the ticket's
    own rule, `manual.build`, refuses any other), the target beyond both."""
    long = side == "long"
    mid = Decimal(str(mid))
    if entry is not None:
        #: A LIMIT'S LEVELS JUDGED FROM ITS FURTHEST PRICE ON THE STOP'S SIDE AND ON THE TARGET'S (review of 9a06df9a)
        entry = Decimal(str(entry))
        near, far = (min(mid, entry), max(mid, entry)) if long else (max(mid, entry), min(mid, entry))
    else:
        near = far = mid
    prices = [Decimal(str(x["price"])) for x in levels or ()]
    if event["kind"] == dt.FUNDING_FLIP:
        against = [p for p in prices if (p < near if long else p > near)]
        if not against:
            return {"refused": NO_STOP_LEVEL}
        stop = max(against) if long else min(against)
    else:
        extreme = _adverse(event, candles, long)
        if extreme is None:
            return {"unread": True}
        step = price_step(extreme, sz_decimals)
        stop = extreme - step if long else extreme + step
    if (near <= stop) if long else (near >= stop):
        return {"refused": STOP_PASSED, "stop": stop}
    beyond = [p for p in prices if (p > far if long else p < far)]
    return {"stop": stop, "target": (min(beyond) if long else max(beyond)) if beyond else None}
