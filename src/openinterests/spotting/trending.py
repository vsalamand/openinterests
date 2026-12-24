"""THE HOME'S « TRENDING » (framing 109-spotting, SOLUTION.md; Vincent, 2026-12-23), THE RULE ALONE: which markets moved most
unusually over the last 24 hours, crypto and TradFi apart. Pure: no file, no network, no clock; `scan` reads and writes.

AN HOUR is judged at its close `t` on seven figures (`FIGURES`), each against the same hour of the days before
(`same_hours`): every day in crypto; in TradFi the days of the same kind, trading or closed, at the same New York hour. Its
z is the distance from their mean, the hour itself included, in standard deviations; under ten values, none.

ITS STRENGTH (`strength`) is its three strongest readings still true, +2 for a level crossed and still held, +2 for an RSI
divergence formed that hour and still standing. A market shows its strongest hour of the last four, an older one only when
it has none (`best`); a company once; ten a list, the first five then the next five, each five by recency, then by how much
of it is unusual (`ranked`).

THE CARD (`strip`): always the same five themes, each its value and its z, as that hour read them, true since or not."""
from __future__ import annotations

import math
import statistics
from datetime import datetime, timedelta
from functools import lru_cache

from openinterests.ideas.strategies import levels as lv
from openinterests.ideas.strategies.divergence import last_regular
from openinterests.market import readings
from openinterests.market.sessions import NY, NYSE_HOLIDAYS
from openinterests.spotting import detect as dt

H, DAY = dt.H, dt.DAY
CRYPTO, TRADFI = CLASSES = ("Crypto", "TradFi")
#: AN HOUR IS JUDGED FROM THIS MANY DOLLARS TRADED; no floor on the day
HOUR_USD = 1e6
#: THE HOURS A MARKET IS SHOWN FOR, and those that pass before any older one
SHOWN_HOURS, RECENT_HOURS = 24, 4
#: THE FIGURES OF AN HOUR, in the order they are kept: price (log return), volume (dollars), range (log of its percent),
#: open interest (contracts, %), funding (%/h), Binance's net taker dollars on perps and on spot
PRICE, VOLUME, RANGE, OI, FUNDING, PERPS, SPOT = FIGURES = range(7)
#: THE SAME HOURS BEFORE: 19 at most, 9 at least (ten with the hour itself), looked for this many days back
BEFORE, BEFORE_MIN, DAYS_BACK = 19, 9, 44
#: A DEVIATION NEVER UNDER THIS, so that a figure that hardly moves is not unusual at its first step
LEAST_DEVIATION = {OI: 0.1, FUNDING: 0.0003}
#: A READING SHOWN AS UNUSUAL, in standard deviations
UNUSUAL = 2
#: WHAT A LEVEL CROSSED, OR A DIVERGENCE FORMED, ADDS
MARK = 2
#: THE FUNDING THAT COUNTS (the asset page's « hot »), as this module's %/h
FUNDING_COUNTS = float(readings.FUNDING_HOT_RATE) * 100
ROWS, FIRST = 10, 5
#: TWO NAMES OF ONE COMPANY (SK Hynix in Seoul and on Nasdaq; Anthropic's two contracts)
SAME = {"SKHY": "SKHX", "ANTH": "ANT"}
LEVEL_NAMES = {"PDH": "Prev day High", "PDL": "Prev day Low", "PWH": "Prev week High", "PWL": "Prev week Low",
               "PMH": "Prev month High", "PML": "Prev month Low"}
#: OF TWO LEVELS CROSSED IN THE HOUR: the break first, then the sweep; then the longer period
WORD_RANK = {"Broke": 3, "Swept": 2, "Reclaimed": 1, "Lost": 1}
PERIOD_RANK = {"Monthly": 3, "Weekly": 2, "Daily": 1}


# -- the same hours before -----------------------------------------------------------------------------------------------

def _trading(day) -> bool:
    return day.weekday() < 5 and day not in NYSE_HOLIDAYS


@lru_cache(maxsize=256)
def same_hours(cls: str, t: int) -> tuple:
    """The closes of the same hour on the days before the close `t`, newest first. TradFi: the New York hour (a clock
    change moves it in UTC), on the days of the same kind as its own."""
    if cls != TRADFI:
        return tuple(t - k * DAY for k in range(1, DAYS_BACK + 1))
    at = datetime.fromtimestamp((t - H) / 1000, NY)
    kind, out = _trading(at.date()), []
    for k in range(1, DAYS_BACK + 1):
        day = at.date() - timedelta(days=k)
        if _trading(day) == kind:
            out.append(int(datetime.combine(day, at.time(), tzinfo=NY).timestamp() * 1000) + H)
    return tuple(out)


def z(n: int, now: "float | None", before: list) -> "float | None":
    """`now` against the same hours before, itself included; None when unread, or with under `BEFORE_MIN` of them."""
    if now is None or len(before) < BEFORE_MIN:
        return None
    xs = [*before[:BEFORE], now]
    deviation = max(statistics.pstdev(xs), LEAST_DEVIATION.get(n, 0))
    return (now - statistics.fmean(xs)) / deviation if deviation > 1e-12 else None


class Figures:
    """ONE MARKET'S FIGURES AT ANY CLOSE, from what is kept. `candles`: closed 1h candles, from after a split (`since`: the
    first one's open, None when the series is whole). `captures`: `{close: (contracts, funding %/h)}`, the last capture at
    or before each close. `oi_usd`: `{hour's open: open interest in dollars at its end}`, for the closes no capture covers.
    `paid`: `{close: funding %/h}`. `perps`, `spot`: `{hour's open: net taker dollars}`."""

    def __init__(self, candles=(), *, since=None, captures=None, oi_usd=None, paid=None, perps=None, spot=None):
        self.candles = {int(k["t"]): k for k in candles}
        self.since, self.captures, self.oi_usd = since, captures or {}, oi_usd or {}
        self.paid, self.perps, self.spot = paid or {}, perps or {}, spot or {}

    def _captured(self, t: int):
        return (self.captures.get(t) or (None, None))[0]

    def _kept(self, t: int):
        usd, k = self.oi_usd.get(t - H), self.candles.get(t - H)
        return float(usd) / float(k["c"]) if usd and k and k["c"] > 0 else None

    def contracts(self, t: int) -> "float | None":
        got = self._captured(t)
        return self._kept(t) if got is None else got

    def at(self, n: int, t: int) -> "float | None":
        if n in (PRICE, VOLUME, RANGE):
            k = self.candles.get(t - H)
            if k is None:
                return None
            o, h, l, c, v = (float(k[x]) for x in "ohlcv")
            return math.log(c / o) if n == PRICE else v * c if n == VOLUME else math.log(max((h / l - 1) * 100, .01))
        if n == OI:
            if self.since is not None and t - H < self.since:
                return None                                         # its contracts were counted on another scale
            #: BOTH ENDS FROM ONE SOURCE: a change is never the gap between two
            for source in (self._captured, self._kept):
                a, b = source(t - H), source(t)
                if a and b is not None:
                    return (b / a - 1) * 100
            return None
        if n == FUNDING:
            #: THE RATE PAID; where it is not read yet, the one in force just before the payment
            got = self.paid.get(t)
            return (self.captures.get(t) or (None, None))[1] if got is None else got
        return (self.perps if n == PERPS else self.spot).get(t - H)

    def before(self, cls: str, n: int, t: int) -> list:
        out = []
        for x in same_hours(cls, t):
            v = self.at(n, x)
            if v is not None:
                out.append(v)
                if len(out) == BEFORE:
                    break
        return out


# -- the level of an hour --------------------------------------------------------------------------------------------------

def price_text(x) -> str:
    """A price as the app writes it, a decimal string: five significant figures, whole dollars from $10,000."""
    x = float(x)
    if x >= 10_000:
        return f"{x:.0f}"
    if x >= 1:
        return f"{x:.{5 - len(str(int(x)))}f}"
    text = f"{x:.6f}"
    while text.endswith("0") and len(text.split(".")[1]) > 4:
        text = text[:-1]
    return text


def _swept(name: str, candles: dict, daily: list, t: int) -> bool:
    """Is the hour closed at `t` the level's sweep as spotting tells it (`detect`), the first event of its period?"""
    state, events = {}, []
    for x in range(lv.period_start(dt.PERIOD_OF[name], t - H) + H, t + H, H):
        two = [candles[o] for o in (x - 2 * H, x - H) if o in candles]
        events, state = dt._level_events(state, "", two, daily, x)
    return any(e["kind"] == dt.RECLAIM and any(level["name"] == name for level in e["levels"]) for e in events)


def _key_level(candles: dict, daily: list, t: int) -> "dict | None":
    k, b = candles.get(t - H), candles.get(t - 2 * H)
    if k is None or b is None:
        return None
    got = []
    for level in dt.levels_at(daily, t - H) or ():
        name, x = level["name"], dt.Decimal(level["price"])
        high, was, now = name in dt.HIGHS, b["c"], k["c"]
        if was <= x < now:
            word = "Broke" if high else "Reclaimed"
        elif was >= x > now:
            word = "Lost" if high else "Broke"
        elif (k["h"] > x > now and now < k["o"] if high else k["l"] < x < now and now > k["o"]) \
                and _swept(name, candles, daily, t):
            word = "Swept"
        else:
            continue
        got.append((WORD_RANK[word], PERIOD_RANK[dt.PERIOD_OF[name]], word, name, x))
    if not got:
        return None
    _, _, word, name, x = max(got)
    #: THE SIDE THE PRICE MUST STAY ON: above a high broken, a low reclaimed or swept; else under
    over = word == ("Broke" if name in dt.HIGHS else "Reclaimed") or (word == "Swept" and name not in dt.HIGHS)
    return {"words": f"{word} {LEVEL_NAMES[name]}", "price": price_text(x), "x": float(x), "over": over, "name": name}


def _position_level(candles: dict, levels: "dict | None", t: int) -> "dict | None":
    """The open interest wall, or the liquidation level, that the hour went through whole, the larger in dollars.
    `levels`: the market's four as they were kept when the hour opened (`oi_levels.levels`)."""
    k = candles.get(t - H)
    if k is None or not levels:
        return None
    o, c = float(k["o"]), float(k["c"])
    up, got = c >= o, []
    for kind, words in (("wall", "Broke OI wall"), ("liq", "Hit liquidation cluster")):
        x = levels.get(f"{kind}_{'above' if up else 'below'}")
        if x and (o < x["low"] and c > x["high"] if up else o > x["high"] and c < x["low"]):
            got.append((x["usd"], words, x["price"]))
    if not got:
        return None
    _, words, x = max(got)
    #: LIQUIDATIONS THAT WENT OFF ARE A PAST FACT: no side to hold
    return {"words": words, "price": price_text(x), "x": float(x), "over": None if words.startswith("Hit") else up,
            "name": None}


def level_of(candles: dict, daily: list, position_levels: "dict | None", t: int) -> "dict | None":
    """THE LEVEL OF THE HOUR closed at `t`: the previous day's, week's or month's it crossed, else the positions'."""
    return _key_level(candles, daily, t) or _position_level(candles, position_levels, t)


def holds(level: "dict | None", t: int, now: "float | None", see: int) -> bool:
    """Is the level of the hour closed at `t` still true at `see`: the price on the side it was crossed to, its day, week
    or month not over (its name would say another price)."""
    if level is None or now is None:
        return False
    if level["over"] is None:
        return True
    if level["name"] is not None:
        period = dt.PERIOD_OF[level["name"]]
        if lv.period_start(period, t - H) != lv.period_start(period, see - 1):
            return False
    return now > level["x"] if level["over"] else now < level["x"]


# -- a market ----------------------------------------------------------------------------------------------------------------

def judged(cls: str, figures: Figures, daily: list, position_levels: "dict | None", t: int) -> "dict | None":
    """THE HOUR CLOSED AT `t`, AS IT IS KEPT; None when under `HOUR_USD`. `times`: its volume over the average of the same
    hours before."""
    now = [figures.at(n, t) for n in FIGURES]
    if now[VOLUME] is None or now[VOLUME] < HOUR_USD:
        return None
    before = [figures.before(cls, n, t) for n in FIGURES]
    k = figures.candles[t - H]
    usual = statistics.fmean(before[VOLUME]) if before[VOLUME] else 0
    return {"t": t, "o": float(k["o"]), "c": float(k["c"]), "now": now, "z": [z(n, now[n], before[n]) for n in FIGURES],
            "times": now[VOLUME] / usual if usual else None, "oi_from": figures.contracts(t - H),
            "level": level_of(figures.candles, daily, position_levels, t)}


def with_flow(cls: str, hour: dict, figures: Figures) -> dict:
    """`hour` with Binance's two flows read again, the rest as judged."""
    now, zs = list(hour["now"]), list(hour["z"])
    for n in (PERPS, SPOT):
        now[n] = figures.at(n, hour["t"])
        zs[n] = z(n, now[n], figures.before(cls, n, hour["t"]))
    return dict(hour, now=now, z=zs)


def divergence(candles: list, close: int) -> "list | None":
    """`[words, the close that formed it]` of the RSI divergence standing at `close` on the closed 1h candles and formed in
    the 24 hours before; None otherwise."""
    end = next((i + 1 for i in range(len(candles) - 1, -1, -1) if candles[i]["t"] == close - H), 0)
    side = last_regular(candles[:end]) if end else None
    k = close
    while side and k > close - DAY and last_regular(candles[:end - (close - k) // H - 1]) == side:
        k -= H
    return [f"{side.capitalize()} RSI divergence", k] if side and k > close - DAY else None


def day_usd(daily: list) -> "float | None":
    """The median dollars of the last seven closed days: which contract of a company is its row."""
    got = [float(k["v"] * k["c"]) for k in daily[-7:]]
    return statistics.median(got) if len(got) >= 3 else None


# -- what is still true, and the order ----------------------------------------------------------------------------------------

def _shown(x: "float | None") -> "float | None":
    return None if x is None else round(x, 1) + 0.0


def _flow(hour: dict) -> int:
    """The stronger of the two flows, perps when neither is told."""
    return max((n for n in (PERPS, SPOT) if hour["z"][n] is not None), key=lambda n: abs(hour["z"][n]), default=PERPS)


def strength(market: dict, hour: dict, see: int) -> "tuple[float, bool, float]":
    """`(strength, its level still true, the sum of its readings)` of an hour at `see`. A reading counts only while the
    price, or the open contracts, is still on that side of where the hour started; the range stands for the price when it
    is the stronger; a volume under its usual, an open interest or a funding too small to say anything, for nothing."""
    p, v, r, oi, funding, _, _ = hour["z"]
    now, got = market["now"], []
    if p is not None and r is not None:
        if r > abs(p):
            got.append(r)
        elif now is not None and (now - hour["o"]) * (hour["c"] - hour["o"]) > 0:
            got.append(abs(p))
    if v is not None:
        got.append(max(v, 0))
    if oi is not None and abs(hour["now"][OI]) >= readings.OI_MOVE and hour["oi_from"] and market["oi_now"] \
            and (market["oi_now"] - hour["oi_from"]) * oi > 0:
        got.append(abs(oi))
    if funding is not None and abs(hour["now"][FUNDING]) >= FUNDING_COUNTS:
        got.append(abs(funding))
    flow = hour["z"][_flow(hour)]
    if flow is not None:
        got.append(abs(flow))
    total, held = sum(sorted(got, reverse=True)[:3]), holds(hour["level"], hour["t"], now, see)
    formed = bool(market["rsi"]) and market["rsi"][1] == hour["t"]
    return round(total + MARK * held + MARK * formed, 6), held, total


def _signed(x: float, text: str) -> str:
    return ("+" if x > 0 else "\u2212" if x < 0 else "") + text


def _dollars(x: float) -> str:
    x = abs(x)
    return next((f"${x / d:.1f}{u}" for d, u in ((1e9, "B"), (1e6, "M"), (1e3, "K")) if x >= d), f"${x:.0f}")


def _percent(x: float) -> str:
    x = round(x, 1)
    return _signed(x, f"{abs(x):,.1f}%")


def _yearly(rate: float) -> str:
    x = rate * 24 * 365
    return ("\u2212" if round(x, 1) < 0 else "") + f"{abs(x):,.1f}%"


def _times(x: float) -> str:
    return f"{x:,.0f}\u00d7" if round(x, 1) >= 10 else f"{x:.1f}\u00d7"


def strip(hour: dict) -> list:
    """THE CARD'S FIVE LINES. A value or a z not read is None, never a zero."""
    n = _flow(hour)
    now = hour["now"]
    five = (("OI", OI, now[OI], _percent),
            ("Price", PRICE, (hour["c"] / hour["o"] - 1) * 100, _percent),
            ("CVD perps" if n == PERPS else "CVD spot", n, now[n], lambda x: _signed(x, _dollars(x))),
            ("Volume", VOLUME, hour["times"], _times),
            ("Funding APR", FUNDING, now[FUNDING], _yearly))
    out = []
    for label, i, x, text in five:
        shown = _shown(hour["z"][i])
        out.append({"label": label, "value": None if x is None else text(x), "z": shown,
                    "strong": shown is not None and abs(shown) >= UNUSUAL})
    return out


def best(market: dict, see: int) -> "tuple | None":
    """`(key, hour, its level still true)` of the hour a market is shown by; None when it has none within 24 hours."""
    close, got = see // H * H, None
    for hour in market["hours"]:
        if not close - SHOWN_HOURS * H < hour["t"] <= close:
            continue
        s, held, total = strength(market, hour, see)
        key = (hour["t"] > close - RECENT_HOURS * H, s, hour["t"], total)
        if got is None or key > got[0]:
            got = (key, hour, held)
    return got


def company(coin: str) -> str:
    name = coin.split(":")[-1]
    return SAME.get(name, name)


def contracts(cls: str, markets: dict) -> dict:
    """`markets` with, of each TradFi company, its most traded contract alone (`day_usd`): the Home's rows and the Telegram
    messages (`ring`) choose here."""
    if cls != TRADFI:
        return markets
    out = {}
    for c in sorted(markets, key=lambda c: (-(markets[c].get("day_usd") or 0), c)):
        out.setdefault(company(c), c)
    return {c: markets[c] for c in out.values()}


def ranked(cls: str, markets: dict, see: int) -> list:
    """THE ROWS OF ONE CLASS AT `see`, as the record writes them. `markets`: `{coin: {day_usd, now: its price, oi_now: its
    open contracts, rsi: (`divergence`), hours: [(`judged`)]}}`."""
    got = {c: b for c, m in markets.items() if (b := best(m, see)) is not None}
    got = {c: got[c] for c in contracts(cls, {c: markets[c] for c in got})}
    ten = sorted(got, key=lambda c: got[c][0], reverse=True)[:ROWS]
    out = []
    for c in ten:
        (recent, s, _, _), hour, held = got[c]
        five = strip(hour)
        marks = sum(x["strong"] for x in five) + held
        level, rsi = hour["level"], markets[c]["rsi"]
        out.append(((not recent, -marks, -max(abs(x["z"] or 0) for x in five), -s),
                    {"coin": c, "hour_from_ms": hour["t"] - H, "hour_to_ms": hour["t"], "strip": five,
                     "level": {"words": level["words"], "price": level["price"]} if held else None,
                     "level_strong": held, "rsi": rsi[0] if rsi else None}))
    return [row for i in range(0, ROWS, FIRST) for _, row in sorted(out[i:i + FIRST], key=lambda x: x[0])]


def record(lists: dict, *, close_ms: int, written_ms: int) -> dict:
    """THE RECORD THE HOME READS (`<root>/spotting/trending.json`): nothing else of the scan is read by a page."""
    return {"v": 1, "close_ms": close_ms, "written_ms": written_ms, "lists": {c: lists.get(c) or [] for c in CLASSES}}
