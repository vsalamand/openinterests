"""THE ONE DEFINITION OF AN EVENT (technical design AD-2): a pure function over one market's closed 1h candles, its Daily
candles (the key levels of Markets, `levels.key_levels`) and its kept hourly funding. No clock, no file, no network: the
run, the replay command and the asset page all ask this module.

Events (epic PRD, « Rules, edge cases and failure modes »):
- swept then reclaimed: a closed 1h candle's wick passes a key level strictly and its close does not;
- broken and held: two consecutive closed 1h candles close beyond a key level, the event at the second close, both
  judged against the levels in force at the second candle;
- funding flip: the 24-hour mean of the hourly funding sits outside the ±0.0005 %/h dead zone with the sign opposite to
  the last flip recorded (story 7.7: a sign that turned back inside the cooldown and holds is recorded at its end).
A level gives one event per period (its day, ISO week or month); one event spends every level it names. One funding flip
per market per 24 hours."""
from __future__ import annotations

import hashlib
from decimal import Decimal

from openinterests.ideas.strategies import levels as lv
from openinterests.market import readings

H = 3_600_000
DAY = 24 * H
#: THE FUNDING'S DEAD ZONE, AS A RATE PER HOUR (0.0005 %/h)
DEAD_ZONE = Decimal("0.000005")
FUNDING_HOURS = 24
FUNDING_COOLDOWN_MS = DAY
LIFE_MS = DAY
#: SPENT LEVELS ARE KEPT FOR THE LONGEST PERIOD, A MONTH, AND A FEW DAYS MORE
SPENT_KEPT_MS = 40 * DAY

RECLAIM, BREAK_HOLD, FUNDING_FLIP = "reclaim", "break_hold", "funding_flip"
KINDS = (RECLAIM, BREAK_HOLD, FUNDING_FLIP)
#: THE SCAN'S MESSAGE (`spotting.ring`), no event of this module: in an account's log beside the alerts, counted apart
TRENDING = "trending"
HIGHS = ("PDH", "PWH", "PMH")
PERIOD_OF = {"PDH": "Daily", "PDL": "Daily", "PWH": "Weekly", "PWL": "Weekly", "PMH": "Monthly", "PML": "Monthly"}
UP, DOWN = "up", "down"


def event_id(coin: str, kind: str, names, close_ms: int) -> str:
    """The first 16 hex of sha256 of `coin|kind|level names joined by +|close_ms` (contract `event_record`)."""
    return hashlib.sha256(f"{coin}|{kind}|{'+'.join(names)}|{close_ms}".encode()).hexdigest()[:16]


def _spent_key(name: str, at_ms: int) -> str:
    return f"{name}@{lv.period_start(PERIOD_OF[name], at_ms)}"


def _has_day_before(daily: list, at_ms: int) -> bool:
    want = at_ms // DAY * DAY - DAY
    return any(int(k["t"]) == want for k in daily)


def levels_at(daily: list, at_ms: int) -> "list | None":
    """The key levels in force at `at_ms` (a candle's open), or None when the Daily candles lack the closed day before
    it: no level event is then judged (AD-2)."""
    if not _has_day_before(daily, at_ms):
        return None
    return lv.key_levels(daily, [], at_ms=at_ms)


def _beyond(name: str, price: Decimal, close: Decimal) -> bool:
    return close > price if name in HIGHS else close < price


def _level_events(state: dict, coin: str, candles: list, daily: list, close_ms: int) -> "tuple[list, dict]":
    by_t = {int(k["t"]): k for k in candles}
    c, prev = by_t.get(close_ms - H), by_t.get(close_ms - 2 * H)
    if c is None:
        return [], state
    levels = levels_at(daily, close_ms - H)
    if levels is None:
        return [], state
    spent = set(state.get("spent") or ())
    found: dict = {}
    for lvl in levels:
        name, price = lvl["name"], Decimal(lvl["price"])
        if _spent_key(name, int(c["t"])) in spent:
            continue
        high = name in HIGHS
        wick = c["h"] > price if high else c["l"] < price
        if wick and not _beyond(name, price, c["c"]):
            kind, used = RECLAIM, [c]
        elif prev is not None and _beyond(name, price, prev["c"]) and _beyond(name, price, c["c"]):
            kind, used = BREAK_HOLD, [prev, c]
        else:
            continue
        found.setdefault((kind, lvl["price"], high), []).append((name, used))
    events = []
    for (kind, price, high), named in found.items():
        names = [n for n, _ in named]
        used = named[0][1]
        move = (DOWN if high else UP) if kind == RECLAIM else (UP if high else DOWN)
        extreme = max(k["h"] for k in used) if move == DOWN else min(k["l"] for k in used)
        events.append({
            "id": event_id(coin, kind, names, close_ms), "coin": coin, "kind": kind,
            "levels": [{"name": n, "price": price} for n in names],
            "close_ms": close_ms, "close": str(c["c"]), "extreme": str(extreme), "move": move,
            "mean_rate": None, "bridged_hour_ms": None,
        })
        spent.update(_spent_key(n, int(c["t"])) for n in names)
    floor = close_ms - SPENT_KEPT_MS
    kept = sorted(k for k in spent if int(k.split("@")[1]) >= floor)
    return events, dict(state, spent=kept)


def funding_mean(funding: dict, close_ms: int) -> "tuple[Decimal | None, int | None]":
    """`(mean, bridged hour)`: the mean of the 24 hourly paid rates up to the hour of `close_ms`. One hour missing is
    bridged by its rate in force (AD-6), and named; two or more missing, or one with no rate in force: `(None, None)`."""
    paid, in_force = funding.get("paid") or {}, funding.get("in_force") or {}
    hours = [close_ms - i * H for i in range(FUNDING_HOURS)]
    missing = [h for h in hours if h not in paid]
    if len(missing) > 1 or (missing and missing[0] not in in_force):
        return None, None
    rates = [Decimal(str(paid[h])) if h in paid else Decimal(str(in_force[h])) for h in hours]
    return sum(rates) / FUNDING_HOURS, (missing[0] if missing else None)


def _sign(mean: Decimal) -> int:
    return 1 if mean > DEAD_ZONE else -1 if mean < -DEAD_ZONE else 0


def seeded(state: dict, written: list, close_ms: int) -> dict:
    """A STATE WRITTEN BEFORE STORY 7.7 (no `flip_sign`), FIRST JUDGED AT `close_ms`: while its cooldown is still ahead,
    the sign of its market's last funding flip written (`written`: the market's events as written, oldest first), since
    its `sign` follows the mean through a cooldown; a cooldown ended, or no flip written, its `sign` (story 7.7,
    « Seeded »: no flip at that close, never an alert for a change days old). A state with no sign: as it is."""
    if "flip_sign" in state or state.get("sign") is None:
        return state
    until = state.get("cooldown_ms")
    flips = [e for e in written if e.get("kind") == FUNDING_FLIP and e.get("mean_rate") is not None]
    if until is None or close_ms >= until or not flips:
        return dict(state, flip_sign=state["sign"])
    return dict(state, flip_sign=_sign(Decimal(str(flips[-1]["mean_rate"]))))


def _funding_events(state: dict, coin: str, candles: list, funding: dict, close_ms: int) -> "tuple[list, dict]":
    mean, bridged = funding_mean(funding, close_ms)
    if mean is None:
        return [], state
    s = _sign(mean)
    if s == 0:
        return [], state
    #: STORY 7.7 (SP-OQ-9, Vincent 2026-12-16): COMPARED WITH THE SIGN OF THE LAST FLIP RECORDED (`flip_sign`), NOT THE
    #: LAST SIGN SEEN (`sign`, which follows the mean through the cooldown): a sign that turned back inside the cooldown
    #: and holds is recorded at its end. A state written before 7.7 is seeded by the run (`seeded`), else takes its
    #: `sign`; a market's first sign sets both
    last, until = state.get("flip_sign", state.get("sign")), state.get("cooldown_ms")
    state = dict(state, sign=s, flip_sign=s if last is None else last)
    if last is None or s == last or (until is not None and close_ms < until):
        return [], state
    close = next((k["c"] for k in candles if int(k["t"]) == close_ms - H), None)
    event = {
        "id": event_id(coin, FUNDING_FLIP, [], close_ms), "coin": coin, "kind": FUNDING_FLIP, "levels": [],
        "close_ms": close_ms, "close": None if close is None else str(close), "extreme": None, "move": None,
        "mean_rate": str(mean), "bridged_hour_ms": bridged,
    }
    return [event], dict(state, flip_sign=s, cooldown_ms=close_ms + FUNDING_COOLDOWN_MS)


def detect(state: dict, coin: str, candles_1h: list, daily: list, funding: dict, close_ms: int) -> "tuple[list, dict]":
    """`(events, state)` of one market at the 1h close `close_ms`.

    `state`: the market's own (`{spent: [...], sign, flip_sign, cooldown_ms}`), `{}` for a market newly watched.
    `candles_1h`: closed 1h candles `{t, o, h, l, c, v}` (Decimal), `t` the open time; the candle of this close and the
    one before are read. `daily`: closed Daily candles. `funding`: `{paid: {hour_ms: rate}, in_force: {hour_ms: rate}}`,
    each hour the one its rate is paid at."""
    state = dict(state or {})
    if not any(int(k["t"]) == close_ms - H for k in candles_1h):
        return [], state
    events, state = _level_events(state, coin, candles_1h, daily, close_ms)
    flips, state = _funding_events(state, coin, candles_1h, funding, close_ms)
    return events + flips, state


def alive(event: dict, closes_after: list, means_after: list, now_ms: int) -> bool:
    """IS THE EVENT STILL ALIVE AT `now_ms` (SP-REQ-10)? It ends after 24 hours, or at the first later 1h close (a
    level event: `closes_after`, `[(close_ms, close)]`) or funding mean (a flip: `means_after`, `[(close_ms, mean)]`)
    that undoes it, whichever comes first."""
    if now_ms >= event["close_ms"] + LIFE_MS:
        return False
    later = lambda rows: [(t, Decimal(str(x))) for t, x in rows if event["close_ms"] < t <= now_ms]  # noqa: E731
    if event["kind"] == FUNDING_FLIP:
        turned = _sign(Decimal(event["mean_rate"]))
        return not any(_sign(m) == -turned for _, m in later(means_after))
    name, price = event["levels"][0]["name"], Decimal(event["levels"][0]["price"])
    for _, close in later(closes_after):
        if event["kind"] == RECLAIM and _beyond(name, price, close):
            return False
        if event["kind"] == BREAK_HOLD and not _beyond(name, price, close):
            return False
    return True


def agrees(event: dict, spot: "dict | None") -> bool:
    """DOES SPOT AGREE WITH THE EVENT'S MOVE (SP-REQ-08, SP-REQ-09)? By the CVD Spot tile's rule (technical design of
    the pre-order review, AD-69; `readings.spot_pressure`): its share as the tile shows it at `readings.PRESSURE` or more
    in the move's direction, and the tile's volume (`floor_volume_usd`: Binance spot's, Coinbase's on a market Coinbase
    alone reads) as shown at `readings.spot_floor()` or more; never for a funding flip, which has no move, nor without
    spot or its volume."""
    if event.get("move") is None or not spot or spot.get("floor_volume_usd") is None:
        return False
    volume, delta = Decimal(str(spot["volume_usd"])), Decimal(str(spot["delta_usd"]))
    if volume <= 0 or readings._shown("volume_spot", spot["floor_volume_usd"]) < readings.spot_floor():
        return False
    share = readings._shown("spot_cvd_pct", delta / volume * 100)
    return share >= readings.PRESSURE if event["move"] == UP else share <= -readings.PRESSURE
