"""THE FACTS OF AN ORDER (epic-pre-order-review, technical design 2.0.0, S1.3; contract `fact`): one pure function per
catalogue id, registered by id, each reading the order as typed against the market map of its last close (S1.2), the
account's inputs (`preorder.account`) and the horizon read (`market.horizon`). A function returns whether the fact
applies to this order (`applicable`), whether its inputs were read (`read`, the series not read in `unread`), whether it
fired, its colour, the figures its row's slots show (`figures`, as written) and every value its trigger compared
(`values`, for the record and the loop).

Pure: no clock, no file, no network, no order path; it never refuses and never confirms (PO-INV-1, INV-8). Every
threshold is `preorder.rules`' or a tile's imported there (AD-63); every window is the horizon's (`horizon.WINDOWS`);
the levels are the map's, a level firing in one fact never fires in a later one (PO-REQ-15, AD-65). The words are the
catalogue's, filled (`catalogue.words`)."""
from __future__ import annotations

import statistics
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

from openinterests.account import profiles
from openinterests.market import horizon as hz
from openinterests.market import oi_levels, readings
#: THE MARKET HOURS (S5), loaded with the facts: their time zone is read once here, never while a fact runs
from openinterests.market import sessions
from openinterests.market.chart import price_decimals
from openinterests.preorder import book as bk
from openinterests.preorder import rules
from openinterests.spotting import detect

D = Decimal
H = 3_600_000
LONG, SHORT = "long", "short"
#: THE MAP'S SERIES BY THE NAME THE « NOT READ » ROW SAYS (`preorder.map`), and the account's (`preorder.account`)
CANDLES, CANDLES_4H, DAILY, FUNDING, LEVELS, BTC = "Candles", "4h candles", "Daily candles", "Funding", "Levels", "BTC"
FLOWS, OPEN_INTEREST, PREMIUM = "Flows", "Open interest", "Premium"
#: S5'S D11 (design 2.5.0, AD-95): the facts pass's kept hours
FLOW_HOURS = "Flow hours"
FILLS, HISTORY, POSITIONS = "Fills", "History", "Positions"
#: S5'S (design 2.5.0): the underlying's calendar (`market.sessions`), read at the order's instant; the book (S5.4)
MARKET_HOURS = "Market hours"
BOOK = "Book"
#: S7'S (design 2.8.0, AD-117 to AD-120): Hyperliquid's own flow, Binance's accounts ratio, Deribit's DVOL (the map's
#: `pmap.HL_FLOW`, `RATIO`, `DVOL`), and the macro releases' calendar read at the order's instant
HL_FLOW, RATIO, DVOL = "HL flow", "Accounts ratio", "DVOL"
EVENTS = "Events calendar"
READ = "read"
#: THE KEY LEVELS, by period (`detect.PERIOD_OF`); the candle series each ATR or pivot unit is read from
KEY = tuple(detect.PERIOD_OF)
SERIES_OF = {"1h": CANDLES, "4h": CANDLES_4H, "1d": DAILY, "1w": DAILY}
#: THE ONE UNIT WHOSE SINGLE PIVOT CAN BE A POOL, as the extreme of the map's 72 candles: the « 3-day » low or high
THREE_DAY_UNIT = "1h"
#: THE HISTORY'S SCALE WORD FOR A TREND UNIT (`profiles.trend_names`)
SCALE = {"4h": "4h", "1d": "1D"}
#: THE ORDER'S WORST FILL (PO-REQ-17's rule, kept for the record by PO-REQ-58): a Market at its cap, a Limit at its price
#: (`orders.manual.MARKET_CAP`'s 1 %), the stop at its price; the taker fee on both legs (`orders.fees.BASE_TAKER`)
MARKET_CAP = D("0.01")
TAKER = D("0.00045")
#: THE HISTORY'S WORD FOR A TRADE WITHOUT A STOP (`account.insights.WITHOUT_STOP`). These three are named here, not
#: imported: the facts load nothing of the orders nor of the account's reading modules; a test holds each equal
WITHOUT_STOP = "without a stop"


def _d(x) -> "D | None":
    return None if x is None or x == "" else D(str(x))


def _s(x) -> "str | None":
    return None if x is None else str(x)


# -- the figures as the rows write them ---------------------------------------------------------------------------------

def price_text(x) -> str:
    """A price as Hyperliquid quotes it (`chart.price_decimals`): « $656.60 »."""
    x = D(str(x))
    q = D(1).scaleb(-price_decimals(x))
    return f"${x.quantize(q, rounding=ROUND_HALF_UP):,}"


def range_text(x) -> str:
    """A range's end as I6 writes it (design 2.8.0, AD-113: the catalogue's « $658 to $664 today »): `price_text`, its
    trailing zeros dropped, so two prices and their session hold the row's 40 characters on the catalogue's figures:
    « $658 », « $664.5 », « $97,120 »."""
    t = price_text(x)
    return t.rstrip("0").rstrip(".") if "." in t else t


def money_text(x, *, cents: bool = True) -> str:
    """Dollars with the minus spelled: « −$13.95 », « −$84 »."""
    q = D(str(x)).quantize(D("0.01") if cents else D("1"), ROUND_HALF_UP)
    return ("−" if q < 0 else "") + f"${abs(q):,}"


def ratio_text(x) -> str:
    """A multiple at one decimal, a whole one without it: « 0.5 », « 1.4 », « 4 »; rounded as the tiles round theirs
    (`figures.as_shown`, half to even), so a row and a tile never write one multiple two ways."""
    q = D(str(x)).quantize(D("0.1"), ROUND_HALF_EVEN)
    return str(q.to_integral_value()) if q == q.to_integral_value() else str(q)


def share_text(x) -> str:
    """A share of the path in whole percent: « 40 »."""
    return str((D(str(x)) * 100).quantize(D("1"), ROUND_HALF_UP))


def usd_change_text(x) -> str:
    """Dollars added or removed, signed, to a tenth of their thousand, million or billion: « +$1.9M », « −$2.1M »."""
    x = D(str(x))
    a = abs(x)
    body = f"{a.quantize(D('1'), ROUND_HALF_UP)}"
    for size, suffix in ((D(10) ** 9, "B"), (D(10) ** 6, "M"), (D(10) ** 3, "K")):
        if a >= size:
            body = f"{(a / size).quantize(D('0.1'), ROUND_HALF_UP)}{suffix}"
            break
    return ("+" if x > 0 else "−" if x < 0 else "") + "$" + body


def usd_text(x) -> str:
    """Dollars resting in a book, to a tenth of their thousand, million or billion, a whole one without its tenth:
    « $42K », « $1.1M », « $950 » (I5, T3: « $42K bids for $60K », « $1.1M sell at $669.40 »)."""
    a = abs(D(str(x)))
    for size, suffix in ((D(10) ** 9, "B"), (D(10) ** 6, "M"), (D(10) ** 3, "K")):
        if a >= size:
            q = (a / size).quantize(D("0.1"), ROUND_HALF_UP)
            return f"${q.to_integral_value() if q == q.to_integral_value() else q}{suffix}"
    return f"${a.quantize(D('1'), ROUND_HALF_UP)}"


def r_text(x) -> str:
    """His net R over a set at one decimal, its sign spelled (G1's and PROFILE's proofs, PRD 4.5): « −4.5 », « +1.2 »."""
    q = D(str(x)).quantize(D("0.1"), ROUND_HALF_UP)
    return ("+" if q > 0 else "−" if q < 0 else "") + f"{abs(q)}"


def signed_pct_text(x) -> str:
    """A share already in percent as the tile shows it, its sign spelled: « −3.1% », « +3.1% »."""
    x = D(str(x))
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x)}%"


def ordinal(n: int) -> str:
    """« 1st », « 2nd », « 3rd », « 4th », « 11th »."""
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# -- the order's one R and its worst fill --------------------------------------------------------------------------------

def one_r(order: dict) -> "D | None":
    """THE ORDER'S 1R (PO-REQ-20, HR-REQ-16): size × |entry − stop|; None without a stop or a size."""
    entry, stop, size = _d(order.get("entry")), _d(order.get("stop")), _d(order.get("size"))
    if entry is None or stop is None or size is None:
        return None
    return size * abs(entry - stop)


def worst_fill(order: dict) -> "dict | None":
    """THE LOSS AT THE WORST FILL (PO-REQ-58): `{usd, r}` — the entry at its bound, the stop at its price, the taker fee
    on both legs; None without a stop or a size."""
    entry, stop, size = _d(order.get("entry")), _d(order.get("stop")), _d(order.get("size"))
    if entry is None or stop is None or size is None:
        return None
    long = order["side"] == LONG
    bound = entry * (1 + MARKET_CAP if long else 1 - MARKET_CAP) if order.get("type") == "market" else entry
    taker = _d(order.get("taker")) or TAKER
    usd = size * abs(bound - stop) + taker * size * (bound + stop)
    r = one_r(order)
    return {"usd": usd, "r": None if not r else usd / r}


# -- the context ---------------------------------------------------------------------------------------------------------

class Ctx:
    """ONE ORDER'S READING: the order, the map, the account, the horizon, the catalogue, and the levels already taken by
    an earlier fact (PO-REQ-15)."""

    def __init__(self, order: dict, m: dict, account: "dict | None", horizon: tuple, cat, live: "dict | None" = None):
        self.order, self.map, self.account, self.cat = order, m, account, cat
        #: WHAT IS READ AS OF THE ORDER'S INSTANT, outside the map (design 2.5.0: the predicted funding, AD-94; the
        #: book, AD-96)
        self.live = live or {}
        self.h, self.reason = horizon
        self.win = hz.WINDOWS[self.h]
        self.side = order["side"]
        if self.side not in (LONG, SHORT):
            raise ValueError(f"not a side: {self.side!r}")
        self.long = self.side == LONG
        self.coin = order["coin"]
        self.entry, self.stop, self.target = _d(order["entry"]), _d(order.get("stop")), _d(order.get("target"))
        self.style = order.get("style") or hz.DEFAULT_STYLE
        self.atr = {u: _d(v) for u, v in (m.get("atr") or {}).items()}
        #: THE ORDER'S INSTANT (design 2.5.0, AD-92): the review's, or a typical order's event close; None, not given
        self.at_ms = None if order.get("at_ms") is None else int(order["at_ms"])
        self.used: set = set()
        #: THE RSI DIVERGENCE'S ONE READING, shared by G14 and C1 (`_divergence`)
        self._momentum: "dict | None" = None

    def unread(self, *names) -> list:
        """The series among `names` the map or the account did not read."""
        inputs = dict(self.map.get("inputs") or {})
        inputs.update(((self.account or {}).get("inputs") or {}))
        out = []
        for n in names:
            st = inputs.get(n)
            state = st.get("state") if isinstance(st, dict) else st
            if state != READ and n not in out:
                out.append(n)
        return out

    def stop_atr(self, unit: str) -> "D | None":
        a = self.atr.get(unit)
        return None if self.stop is None or not a else abs(self.entry - self.stop) / a


def _fact(ctx: Ctx, fid: str, row: "dict | None", *, applicable: bool = True, unread=(), proof=(), fired: bool = False,
          colour: "str | None" = None, figures: "dict | None" = None, values: "dict | None" = None, unit: str = "",
          levels=(), left_kind: "str | None" = None, right_kind: "str | None" = None,
          link: "str | None" = None) -> dict:
    """One fact as the record keeps it. `unread`: the series it needs and did not read — it neither fires nor lets the
    tick show; `proof`: the series only its proof needs (the history) — it fires without its proof (PO-REQ-29, 67), and
    the « Not read » row names them alike. `link`: the Trade journal's filter its proof opens (`?f=<link>`: G1's set,
    PROFILE's profile; pre-order review S3.6), kept only on a fired fact."""
    read = not unread
    fired = bool(fired and applicable and read)
    if fired and levels:
        ctx.used.update(levels)
    named = list(unread) + [p for p in proof if p not in unread]
    return {"id": fid, "horizon": ctx.h, "applicable": applicable, "read": read or not applicable,
            "fired": fired, "colour": (colour or (row or {}).get("colour")) if fired else None,
            "figures": dict(figures or {}) if fired else {},
            "values": {k: _s(v) if isinstance(v, D) else v for k, v in (values or {}).items()},
            "unit": unit, "levels": list(levels) if fired else [], "unread": named if applicable else [],
            "left_kind": left_kind if fired else None, "right_kind": right_kind if fired else None,
            **({"link": link} if fired and link else {})}


def _na(ctx: Ctx, fid: str, why: str) -> dict:
    return _fact(ctx, fid, None, applicable=False, values={"why": why})


# -- the pools and the obstacles: the map's levels in force and its strict pivots (AD-64, AD-65) ------------------------

def _spec(*parts) -> tuple:
    """Pool names in order, once each."""
    out = []
    for p in parts:
        for x in p:
            if x not in out:
                out.append(x)
    return tuple(out)


def day_pools() -> tuple:
    return tuple(hz.WINDOWS[hz.INTRADAY]["pools"])


def wide_pools() -> tuple:
    """A swing's pools widened from the day's (I2 swing: « As intraday, the pools widened to … »)."""
    return _spec(hz.WINDOWS[hz.INTRADAY]["pools"], hz.WINDOWS[hz.SWING]["pools"])


def week_pools() -> tuple:
    """A swing's own pools, the week's and the month's (I3 swing, D3 swing): the swing's less the day's."""
    return tuple(p for p in hz.WINDOWS[hz.SWING]["pools"] if p not in hz.WINDOWS[hz.INTRADAY]["pools"])


def series_of(spec) -> list:
    """The series a pool spec reads: the levels and the 1h candles their sweep is judged on, each pivot unit's candles."""
    out = []
    for p in spec:
        got = [LEVELS, CANDLES] if p in KEY else [SERIES_OF[p.split("_", 1)[1]]]
        out += [g for g in got if g not in out]
    return out


def pools(ctx: Ctx, spec, high: bool) -> "tuple[list, list]":
    """`(pools, unknown)`: the REAL RESERVOIRS of `spec` on the side `high` (the table's « Pools and obstacles », Mary's
    `FIRE-RATES.md`, 2026-12-18): the map's unswept, unreclaimed key levels, the equal highs or lows (two pivots or
    more) of the units `spec` names, and a single 1h pivot only when it is the extreme of the 72 hours' candles (the
    map's `extremes_72h`), « 3-day low » or « 3-day high »; a single 4h pivot never (the week's and month's levels hold the swing's extremes).
    `unknown`, the key levels whose sweep was not judged (UNKNOWN is never FLAT). Each pool `{key, kind, name,
    price}`."""
    out, unknown = [], []
    for lv in ctx.map.get("levels") or ():
        n = lv["name"]
        if n not in spec or (n in detect.HIGHS) != high:
            continue
        if lv.get("swept") is None or lv.get("reclaimed") is None:
            unknown.append({"key": n, "price": D(str(lv["price"]))})
            continue
        if lv["swept"] or lv["reclaimed"]:
            continue
        out.append({"key": n, "kind": "level", "name": ctx.cat.level_name(n), "price": D(str(lv["price"]))})
    side = "high" if high else "low"
    for unit in ("1h", "4h"):
        singles = unit == THREE_DAY_UNIT and f"pivots_{unit}" in spec
        groups = f"equal_{unit}" in spec
        if not singles and not groups:
            continue
        ps = [p for p in (ctx.map.get("pivots") or {}).get(unit) or () if p["side"] == side]
        #: THE 72-HOUR EXTREME of the 1h candles (`preorder.map.extremes`), never the extreme among the pivots
        extreme = _d((ctx.map.get("extremes_72h") or {}).get(side))
        at = {p["open_ms"]: p for p in ps}
        #: EQUAL HIGHS OR LOWS, A GROUP BY THEIR LINKS (`equal_with`): one pool at the lower low (the higher high)
        parent = {t: t for t in at}

        def root(t):
            while parent[t] != t:
                t = parent[t]
            return t
        for p in ps:
            if p.get("equal_with") in at:
                parent[root(p["open_ms"])] = root(p["equal_with"])
        members: dict = {}
        for t in at:
            members.setdefault(root(t), []).append(at[t])
        for group in members.values():
            if len(group) >= 2 and groups:
                price = (max if high else min)(D(str(p["price"])) for p in group)
                first = min(p["open_ms"] for p in group)
                out.append({"key": f"equal_{unit}@{first}", "kind": "pivot",
                            "name": ctx.cat.level_name(f"equal_{side}", len(group)), "price": price})
            elif singles and len(group) == 1 and D(str(group[0]["price"])) == extreme:
                p = group[0]
                out.append({"key": f"pivot_{unit}@{p['open_ms']}", "kind": "pivot",
                            "name": ctx.cat.level_name(f"pivot_{side}"), "price": D(str(p["price"]))})
    return [p for p in out if p["key"] not in ctx.used], [u for u in unknown if u["key"] not in ctx.used]


def _beyond(ctx: Ctx, a, b) -> bool:
    """`a` lies on the losing side of `b` for the order (under it for a long)."""
    return a < b if ctx.long else a > b


# -- Stop (I1, I2, I3) ---------------------------------------------------------------------------------------------------

def i1(ctx: Ctx, fid="I1") -> dict:
    row = ctx.cat.row(fid, ctx.h)
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    x = ctx.stop_atr("1h")
    if x is None or ctx.unread(CANDLES):
        #: A STALE SERIES IS NOT READ (AT-17), its ATR still computed by the map notwithstanding
        return _fact(ctx, fid, row, unread=[CANDLES])
    #: ITS THRESHOLD the person's version may have moved (S3, `coach.versions`), else the rule's
    return _fact(ctx, fid, row, fired=x < ctx.cat.threshold("I1_ATR_1H", ctx.h, rules.I1_ATR_1H),
                 figures={"x": ratio_text(x)},
                 values={"stop_atr_1h": x, "stop_atr_4h": ctx.stop_atr("4h"), "stop_atr_1d": ctx.stop_atr("1d"),
                         "atr_1h": ctx.atr.get("1h")}, unit="ATR 14 1h")


def _stop_pool(ctx: Ctx, fid: str, spec, inside: bool) -> dict:
    """I2 (`inside`: the stop in front of a pool, within `I2_ZONE_ATR_1H`) and I3 (the stop just past it, within
    `I3_ATR_1H`): the pool nearest the stop, its distance in ATR 14 1h."""
    row = ctx.cat.row(fid, ctx.h)
    if row is None:
        return _na(ctx, fid, f"no {ctx.h} row")
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    a = ctx.atr.get("1h")
    unread = ctx.unread(*series_of(spec)) + ([] if a else [CANDLES])
    if unread:
        return _fact(ctx, fid, row, unread=sorted(set(unread), key=unread.index))
    found, unknown = pools(ctx, spec, high=not ctx.long)

    def dist(p):
        return (ctx.stop - p if ctx.long else p - ctx.stop) / a     # > 0: the stop in front of the pool

    def hit(p):
        d = dist(p)
        return 0 < d <= rules.I2_ZONE_ATR_1H if inside else -rules.I3_ATR_1H <= d < 0
    near = sorted((p for p in found if hit(p["price"])), key=lambda p: abs(dist(p["price"])))
    if not near:
        if any(hit(u["price"]) for u in unknown):
            return _fact(ctx, fid, row, unread=[CANDLES], values={"unknown": [u["key"] for u in unknown]})
        return _fact(ctx, fid, row, values={"atr_1h": a, "pools": len(found)}, unit="ATR 14 1h")
    p = near[0]
    d = abs(dist(p["price"]))
    #: I2 BY ITS BAND: red within 0.25 ATR, fixed; the amber band in the colour the person's version gives it (S3)
    band = ("red" if d <= rules.I2_RED_ATR_1H else "amber") if inside else None
    colour = ctx.cat.band_colour(fid, ctx.h, band) if band else None
    return _fact(ctx, fid, row, fired=True, colour=colour, figures={"level": p["name"], "price": price_text(p["price"])},
                 values={"pool": p["price"], "pool_key": p["key"], "distance_atr_1h": d, "atr_1h": a,
                         **({"band": band} if band else {})},
                 unit="ATR 14 1h", levels=[p["key"]])


def i2(ctx: Ctx) -> dict:
    return _stop_pool(ctx, "I2", day_pools() if ctx.h == hz.INTRADAY else wide_pools(), inside=True)


def i3(ctx: Ctx) -> dict:
    return _stop_pool(ctx, "I3", day_pools() if ctx.h == hz.INTRADAY else week_pools(), inside=False)


# -- Target (T1, T2, T5, NO-TARGET) --------------------------------------------------------------------------------------

def _path(ctx: Ctx, price) -> "D | None":
    """The share of the way from the entry to the target at `price`; None when it is not between them."""
    span = ctx.target - ctx.entry
    share = (price - ctx.entry) / span
    return share if 0 < share < 1 else None


def t1(ctx: Ctx) -> dict:
    """The first unswept key level of the horizon on the target's side in the first half of the path; from a version
    that reads the profiles (S6, design 2.8.0, AD-114), its node obstacles too (`t1_nodes`), each « Busy prices before
    target ». A level ahead fires whatever the profile; none ahead and the profile not read: « Profile » not read."""
    fid, row = "T1", ctx.cat.row("T1", ctx.h)
    if ctx.target is None:
        return _na(ctx, fid, "no target")
    spec = [p for p in (day_pools() if ctx.h == hz.INTRADAY else week_pools()) if p in KEY]
    unread = ctx.unread(*series_of(spec))
    if unread:
        return _fact(ctx, fid, row, unread=unread)
    found, unknown = pools(ctx, spec, high=ctx.long)
    found = [dict(p, left="level") for p in found]
    #: A NODE OBSTACLE ONLY ON A ROW THAT HAS ITS WORDS (`left_by.node`): v0005's T1 swing has none, its week's POC and
    #: VAH off Mary's target (design 2.8.0, AD-122, 2026-12-21): it reads as served, never « Profile » not read
    session, node_unread = _session(ctx) if "node" in (row.get("left_by") or {}) else (None, [])
    if session is not None:
        found += [p for p in t1_nodes(ctx, session) if p["key"] not in ctx.used]
    ahead = sorted(((s, p) for p in found if (s := _path(ctx, p["price"])) is not None and s <= rules.PATH_SHARE),
                   key=lambda x: x[0])
    if not ahead:
        if any((s := _path(ctx, u["price"])) is not None and s <= rules.PATH_SHARE for u in unknown):
            return _fact(ctx, fid, row, unread=[CANDLES])
        if node_unread:
            #: A NODE COULD BE THE OBSTACLE, ITS PROFILE NOT READ: never silent (UNKNOWN is never FLAT, AD-114)
            return _fact(ctx, fid, row, unread=node_unread)
        return _fact(ctx, fid, row, values={"obstacles": len(found)})
    s, p = ahead[0]
    node = p["left"] == "node"
    return _fact(ctx, fid, row, fired=True, figures={"price": price_text(p["price"]), "along": share_text(s)},
                 values={"obstacle": p["price"], "obstacle_key": p["key"], "along": s, **_named(p)},
                 unit="share of the path", levels=[p["key"]], left_kind="node" if node else None)


def _named(p: dict) -> dict:
    """AN OBSTACLE'S NAME AND KIND, recorded for the week's question (« Day's POC », « Yesterday's high », « 50-day
    average »; 99-pre-order-review-s5 `metric/rows.py`): never read by a rule."""
    if p.get("left") == "average":
        return {"obstacle_name": f"{average_days(p['name'])}-day average", "obstacle_kind": "average"}
    return {"obstacle_name": p.get("name"), "obstacle_kind": p.get("kind")}


def t2(ctx: Ctx) -> dict:
    """A MAJOR OBSTACLE of the horizon's own structure (the table's « Pools and obstacles »): intraday the day's (its key
    levels, equal highs or lows on 1h, the 3-day high or low), swing the week's (its and the month's levels, equal highs
    or lows on 4h, the long averages; the day's pivots do not count); more than `T2_CLEAR_ATR_1H` before the target,
    silent in the second half of the path, and beyond D3's zone, one ATR of the horizon's « ahead » unit from the entry
    (a pool there is D3's « High just above »; a long average there is said by neither, the table's rule: within one
    ATR of the entry it is the price's surroundings, not the path's obstacle)."""
    fid, row = "T2", ctx.cat.row("T2", ctx.h)
    if ctx.target is None:
        return _na(ctx, fid, "no target")
    spec = day_pools() if ctx.h == hz.INTRADAY else week_pools()
    unit = ctx.win["ahead"]
    a, ahead = ctx.atr.get("1h"), ctx.atr.get(unit)
    series = [*series_of(spec), *([DAILY] if ctx.h == hz.SWING else []), CANDLES, SERIES_OF[unit]]
    unread = ctx.unread(*series) + ([] if a else [CANDLES]) + ([] if ahead else [SERIES_OF[unit]])
    if unread:
        return _fact(ctx, fid, row, unread=sorted(set(unread), key=unread.index))
    found, _unknown = pools(ctx, spec, high=ctx.long)
    obstacles = [dict(p, left="level") for p in found]
    node_unread = []
    if ctx.h == hz.INTRADAY:
        #: S6 (design 2.8.0, AD-114): today's heavy nodes, its VAH (VAL) and its TPO POC, from a version that reads them
        session, node_unread = _session(ctx)
        if session is not None:
            obstacles += [p for p in t2_nodes(ctx, session) if p["key"] not in ctx.used]
    if ctx.h == hz.SWING:
        for av in ctx.map.get("averages") or ():
            if av["name"] in rules.T2_SWING_AVERAGES and f"avg:{av['name']}" not in ctx.used:
                obstacles.append({"key": f"avg:{av['name']}", "kind": "average", "name": av["name"],
                                  "price": D(str(av["price"])), "left": "average"})
    near = []
    for p in obstacles:
        s = _path(ctx, p["price"])
        if s is None or s > rules.PATH_SHARE or abs(ctx.target - p["price"]) <= rules.T2_CLEAR_ATR_1H * a:
            continue
        if abs(p["price"] - ctx.entry) <= rules.D3_ATR * ahead:
            continue
        near.append((s, p))
    if not near:
        if node_unread:
            return _fact(ctx, fid, row, unread=node_unread)
        return _fact(ctx, fid, row, values={"obstacles": len(obstacles)})
    s, p = min(near, key=lambda x: x[0])
    figures = {"price": price_text(p["price"]), "along": share_text(s)}
    if p["left"] == "average":
        #: THE AVERAGE NAMED BY ITS DAYS (v0003, PRD 4.5): « 50-day », « 200-day », « 7-day », « 30-day average »
        figures["days"] = average_days(p["name"])
    return _fact(ctx, fid, row, fired=True, figures=figures,
                 values={"obstacle": p["price"], "obstacle_key": p["key"], "along": s, **_named(p)},
                 unit="share of the path", levels=[p["key"]], left_kind=p["left"])


def average_days(name: str) -> str:
    """The days of one of T2's averages (`rules.T2_SWING_AVERAGES`): EMA 50 1D 50, SMA 200 1D 200, VWAP 7D 7, VWAP 30D
    30."""
    import re
    return re.search(r"\d+", name).group(0)


# -- S6: the volume and TPO profiles (design 2.8.0, AD-111 to AD-114) ---------------------------------------------------

#: THE MAP'S PROFILES (`preorder.map.PROFILE`), by the name the « Not read » row says
PROFILE = "Profile"
#: THE HORIZON'S SESSION (AD-111): today's for intraday, this week's for swing
SESSION_OF = {hz.INTRADAY: "day", hz.SWING: "week"}
SESSION_WORDS = {hz.INTRADAY: "today", hz.SWING: "this week"}
SESSION_S = {"day": 86_400, "week": 604_800}


def _session(ctx: Ctx) -> "tuple[dict | None, list]":
    """`(session, unread)`: the map's profile of the horizon's session (`{start_s, current, previous, naked_poc}`,
    `current` None in its first unit), from a version that reads the profiles only (`reads.profiles`); `(None, [])`
    for a version that does not, so a served fact reads as before."""
    if not ctx.cat.reads("profiles"):
        return None, []
    if ctx.unread(PROFILE):
        return None, [PROFILE]
    s = (ctx.map.get("profiles") or {}).get(SESSION_OF[ctx.h])
    return (s, []) if s else (None, [PROFILE])


def _px(x) -> D:
    return D(str(x))


#: A NODE'S SESSION AS THE WEEK'S QUESTION NAMES IT (« Day's POC $182.90 », 99-pre-order-review-s5 `metric/rows.py`)
NODE_WHEN = {"day": "Day's", "week": "Week's", "prev day": "Yesterday's", "prev week": "Last week's"}


def _node(tag: str, start: int, price, kind: str = "HVN", prev: bool = False) -> dict:
    """A NODE OBSTACLE, KEYED BY ITS SESSION AND ITS PRICE (finding 3 of the 2.8.0 review): a heavy node's peak at the
    POC's row is the POC, one obstacle, so T2 never says again the price T1 said (PO-REQ-15). `kind` in the volume
    profile's standard terms (POC, VAH, VAL, HVN; « TPO POC », « TPO HVN »), recorded for the week's question only: the
    key never names it."""
    p = _px(price)
    return {"key": f"node:{tag}@{start}@{p}", "price": p, "left": "node", "kind": kind,
            "name": f"{NODE_WHEN[('prev ' if prev else '') + tag]} {kind}"}


def t1_nodes(ctx: Ctx, s: dict) -> list:
    """T1'S NODE OBSTACLES (AD-114; `CATALOGUE.md`'s T1 rows): intraday today's and yesterday's volume POC; swing the
    week's POC and the week's VAH with the entry under it (VAL over it for a short)."""
    tag, start = SESSION_OF[ctx.h], s["start_s"]
    cur = (s.get("current") or {}).get("volume")
    prev = (s.get("previous") or {}).get("volume")
    out = [] if cur is None else [_node(tag, start, cur["poc"], "POC")]
    if ctx.h == hz.INTRADAY and prev is not None:
        out.append(_node(tag, start - SESSION_S[tag], prev["poc"], "POC", prev=True))
    if ctx.h == hz.SWING and cur is not None:
        if ctx.long and ctx.entry < _px(cur["vah"]):
            out.append(_node(tag, start, cur["vah"], "VAH"))
        if not ctx.long and ctx.entry > _px(cur["val"]):
            out.append(_node(tag, start, cur["val"], "VAL"))
    return out


def t2_nodes(ctx: Ctx, s: dict) -> list:
    """T2 INTRADAY'S NODE OBSTACLES (AD-114; `CATALOGUE.md`'s T2 intraday row: heavy node, POC, VAH, TPO POC): today's
    volume and TPO heavy nodes, each at its fullest row's middle, the volume POC, its VAH (VAL for a short), the TPO
    POC."""
    if not s.get("current"):
        return []
    tag, start = SESSION_OF[ctx.h], s["start_s"]
    vol, tp = s["current"]["volume"], s["current"].get("tpo")
    out = [_node(tag, start, n[2]) for n in vol.get("heavy") or ()]
    out += [_node(tag, start, vol["poc"], "POC"),
            _node(tag, start, vol["vah"] if ctx.long else vol["val"], "VAH" if ctx.long else "VAL")]
    if tp:
        out += [_node(tag, start, n[2], "TPO HVN") for n in tp.get("heavy") or ()]
        out.append(_node(tag, start, tp["poc"], "TPO POC"))
    return out


#: I6'S RANGE IN THE VOLUME PROFILE'S STANDARD TERMS, recorded for the week's question
RANGE_KIND = {"value area": "VA", "heavy node": "HVN", "TPO heavy node": "TPO HVN"}


def i6(ctx: Ctx) -> dict:
    """I6 (AD-113; `CATALOGUE.md`: « inside today's value area or a heavy node of today's volume or TPO profile, its far
    edge beyond the stop »): the stop strictly inside the session's busiest prices, the first of its volume value area,
    a volume heavy node, a TPO heavy node. Not applicable in the session's first unit (« no profile yet »)."""
    fid, row = "I6", ctx.cat.row("I6", ctx.h)
    if row is None:
        return _na(ctx, fid, f"no {ctx.h} row")
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    s, unread = _session(ctx)
    if s is None:
        return _fact(ctx, fid, row, unread=unread or [PROFILE])
    if not s.get("current"):
        return _na(ctx, fid, "no profile yet")
    vol, tp = s["current"]["volume"], s["current"].get("tpo") or {}
    ranges = [("value area", vol["val"], vol["vah"]),
              *(("heavy node", n[0], n[1]) for n in vol.get("heavy") or ()),
              *(("TPO heavy node", n[0], n[1]) for n in tp.get("heavy") or ())]
    for kind, low, high in ranges:
        low, high = _px(low), _px(high)
        if low < ctx.stop < high:
            return _fact(ctx, fid, row, fired=True, figures={"low": range_text(low), "high": range_text(high)},
                         values={"range": kind, "kind": RANGE_KIND[kind], "low": low, "high": high,
                                 "session_start_s": s["start_s"]},
                         unit="price")
    return _fact(ctx, fid, row, values={"ranges": len(ranges)}, unit="price")


def t6(ctx: Ctx) -> dict:
    """T6 (AD-113): the share of the path from the entry to the target inside the session's volume heavy nodes, at
    `rules.T6_SHARE` or more."""
    fid, row = "T6", ctx.cat.row("T6", ctx.h)
    if row is None:
        return _na(ctx, fid, f"no {ctx.h} row")
    if ctx.target is None:
        return _na(ctx, fid, "no target")
    s, unread = _session(ctx)
    if s is None:
        return _fact(ctx, fid, row, unread=unread or [PROFILE])
    if not s.get("current"):
        return _na(ctx, fid, "no profile yet")
    low, high = min(ctx.entry, ctx.target), max(ctx.entry, ctx.target)
    if high <= low:
        return _fact(ctx, fid, row, values={"path": "none"})
    inside = D(0)
    for n in s["current"]["volume"].get("heavy") or ():
        a, z = max(low, _px(n[0])), min(high, _px(n[1]))
        if z > a:
            inside += z - a
    share = inside / (high - low)
    vol = s["current"]["volume"]
    return _fact(ctx, fid, row, fired=share >= rules.T6_SHARE, figures={"pct": share_text(share)},
                 values={"share": share, "session_start_s": s["start_s"], "inside": inside, "path": high - low,
                         "poc": _px(vol["poc"]), "vah": _px(vol["vah"]), "val": _px(vol["val"])},
                 unit="share of the path")


def t5(ctx: Ctx) -> dict:
    """Intraday (recorded only): the target further than ATR 14 1D less today's range so far; swing: at one ATR 14 1W or
    more."""
    fid, row = "T5", ctx.cat.row("T5", ctx.h)
    if ctx.target is None:
        return _na(ctx, fid, "no target")
    path = abs(ctx.target - ctx.entry)
    if ctx.h == hz.INTRADAY:
        a, day = ctx.atr.get("1d"), _d((ctx.map.get("day") or {}).get("range"))
        unread = ctx.unread(DAILY, CANDLES) + ([] if a else [DAILY])
        if unread:
            return _fact(ctx, fid, row, unread=sorted(set(unread), key=unread.index))
        room = a - day
        x = path / room if room > 0 else None
        return _fact(ctx, fid, row, fired=path > room, figures={} if x is None else {"x": ratio_text(x)},
                     values={"path": path, "room": room, "atr_1d": a, "day_range": day}, unit="day's room left")
    a = ctx.atr.get("1w")
    if not a or ctx.unread(DAILY):
        return _fact(ctx, fid, row, unread=[DAILY])
    x = path / a
    return _fact(ctx, fid, row, fired=x >= rules.T5_ATR_1W, figures={"x": ratio_text(x)},
                 values={"path_atr_1w": x, "atr_1w": a}, unit="ATR 14 1W")


def no_target(ctx: Ctx) -> dict:
    fid = "NO-TARGET"
    return _fact(ctx, fid, ctx.cat.row(fid, ctx.h), fired=ctx.target is None, colour="white",
                 values={"style": ctx.style})


# -- Volatility (I7, G12) ------------------------------------------------------------------------------------------------

def _i7_wide(ctx: Ctx):
    """I7's multiple: the version's (design 2.7.0, AD-99: 2.0 from v0004, `I7_VOLATILITY_X@<horizon>`), else the
    Volatility tile's « Expanding » (`rules.WIDE`), as v0001 to v0003 judge it; never moved by a person's night."""
    return ctx.cat.packaged_threshold("I7_VOLATILITY_X", ctx.h, rules.WIDE)


def i7(ctx: Ctx) -> dict:
    fid, row = "I7", ctx.cat.row("I7", ctx.h)
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    if ctx.h == hz.INTRADAY:
        a, usual = ctx.atr.get("1h"), _d(ctx.map.get("atr1h_median_30d"))
        if not a or not usual or ctx.unread(CANDLES):
            return _fact(ctx, fid, row, unread=[CANDLES])
        x, stop = a / usual, ctx.stop_atr("1h")
        #: JUDGED AS THE VOLATILITY TILE JUDGES ITS MULTIPLE: on the figure shown (one decimal)
        shown = readings._shown("volatility_x", x)
        return _fact(ctx, fid, row, fired=shown >= _i7_wide(ctx) and stop < rules.I7_STOP_ATR_1H,
                     figures={"x": ratio_text(x)},
                     values={"atr_1h_x_usual": x, "shown": shown, "atr_1h": a, "usual_hour": usual,
                             "stop_atr_1h": stop},
                     unit="ATR 14 1h against its 30-day median")
    vx, a = _d(ctx.map.get("volatility_x_90d")), ctx.atr.get("1d")
    if vx is None or not a or ctx.unread(DAILY):
        return _fact(ctx, fid, row, unread=[DAILY])
    shown, stop = readings._shown("volatility_x", vx), ctx.stop_atr("1d")
    return _fact(ctx, fid, row, fired=shown >= _i7_wide(ctx) and stop < rules.I7_STOP_ATR_1D,
                 figures={"x": ratio_text(stop)},
                 values={"volatility_x_90d": vx, "shown": shown, "stop_atr_1d": stop, "atr_1d": a},
                 unit="Volatility tile, 90 days")


def g12(ctx: Ctx) -> dict:
    """Swing only: the Volatility tile compressed, the stop at one hour's move or more but under a usual hour's."""
    fid, row = "G12", ctx.cat.row("G12", ctx.h)
    if row is None:
        return _na(ctx, fid, f"no {ctx.h} row")
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    vx, a, usual = _d(ctx.map.get("volatility_x_90d")), ctx.atr.get("1h"), _d(ctx.map.get("atr1h_median_30d"))
    unread = ([DAILY] if vx is None or ctx.unread(DAILY) else []) + \
        ([CANDLES] if not a or not usual or ctx.unread(CANDLES) else [])
    if unread:
        return _fact(ctx, fid, row, unread=unread)
    dist = abs(ctx.entry - ctx.stop)
    shown = readings._shown("volatility_x", vx)
    fired = shown <= rules.CALM and dist >= rules.G12_FROM_ATR_1H * a and dist < usual
    return _fact(ctx, fid, row, fired=fired, figures={"x": ratio_text(dist / usual)},
                 values={"volatility_x_90d": vx, "shown": shown, "stop_atr_1h": dist / a, "stop_usual_hours": dist / usual,
                         "usual_hour": usual, "atr_1h": a}, unit="a usual hour (ATR 14 1h, 30-day median)")


# -- Trend (D7, G10, G5) -------------------------------------------------------------------------------------------------

def _against_strong(ctx: Ctx, fid: str, state: "dict | None", series: str) -> dict:
    row = ctx.cat.row(fid, ctx.h)
    unit = ctx.win["trend_unit"]
    st = (state or {}).get(unit) or {}
    name, adx = st.get(ctx.side), _d(st.get("adx"))
    if name is None or adx is None or ctx.unread(series):
        return _fact(ctx, fid, row, unread=[series])
    names = profiles.trend_names(SCALE[unit])
    against = name in (names[2], names[4])
    shown = readings._shown("adx", adx)
    return _fact(ctx, fid, row, fired=against and shown >= rules.STRONG_ADX,
                 values={"state": st.get("name"), "name": name, "adx": adx, "adx_shown": shown, "unit": unit},
                 unit=f"trend {unit}")


def d7(ctx: Ctx) -> dict:
    return _against_strong(ctx, "D7", ctx.map.get("state"), SERIES_OF[ctx.win["trend_unit"]])


def g10(ctx: Ctx) -> dict:
    """BTC's state against the side, for a crypto market other than BTC (a market of Hyperliquid's main dex)."""
    if ctx.coin == "BTC" or ":" in ctx.coin:
        return _na(ctx, "G10", "BTC itself, or not a crypto market")
    if ctx.map.get("btc_state") is None:
        return _fact(ctx, "G10", ctx.cat.row("G10", ctx.h), unread=[BTC])
    return _against_strong(ctx, "G10", ctx.map.get("btc_state"), BTC)


def g5(ctx: Ctx) -> dict:
    """The close beyond the EMA 20 by the tiles' stretch on the side of the order, in a market with no trend."""
    fid, row = "G5", ctx.cat.row("G5", ctx.h)
    unit = ctx.win["no_trend_unit"]
    st = (ctx.map.get("state") or {}).get(unit) or {}
    close, e20, atr, adx = (_d(st.get(k)) for k in ("close", "ema20", "atr", "adx"))
    if None in (close, e20, adx) or not atr or ctx.unread(SERIES_OF[unit]):
        return _fact(ctx, fid, row, unread=[SERIES_OF[unit]])
    #: THE STRETCH AS THE STATE JUDGES IT (`interpretation.state`): the close's distance to its EMA 20 in ATR, unrounded
    #: (the map's `stretch_atr` is quantized for the record only)
    stretch = (close - e20) / atr
    signed = stretch if ctx.long else -stretch
    shown = readings._shown("adx", adx)
    return _fact(ctx, fid, row, fired=signed >= rules.STRETCH and shown < rules.NO_TREND_ADX,
                 figures={"x": ratio_text(abs(stretch))},
                 values={"stretch_atr": stretch, "adx": adx, "adx_shown": shown, "unit": unit, "close": close,
                         "ema20": e20, "atr": atr}, unit=f"ATR 14 {unit}")


# -- Momentum (G14, C1): the RSI divergence (design 2.9.0, AD-123; PRD 4.6, PO-REQ-114 to PO-REQ-119) -----------------

#: A UNIT AS THE ROW'S NAME WRITES IT (« Bearish RSI div 4h », « Bullish RSI div 1D »; round 29)
RSI_UNIT = {"1h": "1h", "4h": "4h", "1d": "1D"}
#: EACH UNIT'S JUDGEMENT, recorded (PO-REQ-119): a young market, its series not read, no divergence, one ended by a close
#: beyond its second pivot, one silenced by a strong trend against it, one standing
NOT_APPLICABLE, NOT_READ_UNIT, NONE, ENDED, STRONG_TREND, STANDING = (
    "not applicable", "not read", "none", "ended", "strong trend", "standing")
BULLISH, BEARISH = "bullish", "bearish"


def _divergence(ctx: Ctx) -> dict:
    """THE RSI DIVERGENCE OF THE ORDER'S HORIZON, ONE READING FOR G14 AND C1: each unit of `ctx.win["momentum"]` judged
    on the map's `momentum` (`divergence.standing` on the map's own closed candles): not applicable under the facts pass's 50 candles,
    not read with its series, ended, silenced « strong trend » when D7's own state (`trend_unit`: ADX 14 as D7 reads it at
    `rules.STRONG_ADX` or more) runs against it by +DI against −DI, else standing. The higher standing unit is said, else
    the lower; a unit not read above the one standing leaves the reading unread, as does D7's state not read under a
    divergence it would judge. `{said: unit | None, side, unread: [series], applicable, values}`."""
    if ctx._momentum is not None:
        return ctx._momentum
    units, tunit = tuple(ctx.win["momentum"]), ctx.win["trend_unit"]
    mom = ctx.map.get("momentum") or {}
    st = (ctx.map.get("state") or {}).get(tunit) or {}
    adx, di = _d(st.get("adx")), st.get("di")
    trend_read = st.get("name") is not None and adx is not None and di is not None and not ctx.unread(SERIES_OF[tunit])
    shown = readings._shown("adx", adx) if adx is not None else None
    plus, minus = (_d(di[0]), _d(di[1])) if trend_read else (None, None)
    judged, missing, unread = {}, {}, []
    for unit in units:
        m = mom.get(unit)
        if m == NOT_APPLICABLE:
            state = NOT_APPLICABLE
        elif unit not in mom or ctx.unread(SERIES_OF[unit]):
            state, missing[unit] = NOT_READ_UNIT, SERIES_OF[unit]
        elif m is None or m.get("side") is None:
            state = NONE
        elif m.get("ended"):
            state = ENDED
        elif not trend_read:
            #: D7'S STATE NOT READ UNDER A DIVERGENCE IT WOULD JUDGE: unread, as D7 is
            state, missing[unit] = NOT_READ_UNIT, SERIES_OF[tunit]
        elif shown >= rules.STRONG_ADX and (plus > minus if m["side"] == BEARISH else minus > plus):
            state = STRONG_TREND
        else:
            state = STANDING
        judged[unit] = state
    #: THE HIGHER UNIT FIRST: the first standing is said; a unit not read before it leaves the reading unread
    said = None
    for unit in reversed(units):
        if judged[unit] == NOT_READ_UNIT:
            unread = [missing[unit]]
            break
        if judged[unit] == STANDING:
            said = unit
            break
    side = mom[said]["side"] if said else None
    values = {"units": {u: {"state": judged[u], "standing": mom.get(u)} for u in units}, "said": said,
              "silence": [u for u in units if judged[u] == STRONG_TREND], "trend_unit": tunit, "adx": adx,
              "adx_shown": shown, "di_plus": None if di is None else di[0], "di_minus": None if di is None else di[1]}
    got = {"said": said, "side": side, "unread": unread,
           "applicable": any(judged[u] != NOT_APPLICABLE for u in units), "values": values}
    ctx._momentum = got
    return got


def _momentum_fact(ctx: Ctx, fid: str, against: bool) -> dict:
    """G14 (`against`: a bearish divergence said for a long, a bullish one for a short) or C1 (on the order's side):
    its proof the unit said and its second pivot's price; its level, that unit and pivot's time, so a new pivot is a new
    divergence for the novelty step (PO-REQ-111, PO-REQ-117)."""
    row = ctx.cat.row(fid, ctx.h)
    if row is None:
        return _na(ctx, fid, f"no {ctx.h} row")
    d = _divergence(ctx)
    if not d["applicable"]:
        return _na(ctx, fid, "fewer closed candles than the RSI divergence reads on every unit")
    if d["unread"]:
        return _fact(ctx, fid, row, unread=d["unread"], values=d["values"])
    if d["said"] is None:
        return _fact(ctx, fid, row, values=d["values"], unit="RSI 14")
    bearish_said = d["side"] == BEARISH
    fired = bearish_said == ctx.long if against else bearish_said != ctx.long
    second = ctx.map["momentum"][d["said"]]["second"]
    return _fact(ctx, fid, row, fired=fired, figures={"unit": RSI_UNIT[d["said"]], "price": price_text(second["price"])},
                 values=d["values"], unit=f"RSI 14 {d['said']}", levels=[f"rsi_{d['said']}@{second['t']}"])


def g14(ctx: Ctx) -> dict:
    """G14 (PO-REQ-117): the RSI divergence said runs against the order, amber in Momentum."""
    return _momentum_fact(ctx, "G14", against=True)


def c1(ctx: Ctx) -> dict:
    """C1 (PO-REQ-118): the RSI divergence said runs with the order; white, drawn last and never alone (round 29,
    `select` step 10)."""
    return _momentum_fact(ctx, "C1", against=False)


# -- Levels (D3, G6) -----------------------------------------------------------------------------------------------------

def d3(ctx: Ctx) -> dict:
    """An untested high just above a long's entry (a low below a short's), within one ATR of the horizon's unit ahead."""
    fid, row = "D3", ctx.cat.row("D3", ctx.h)
    spec = day_pools() if ctx.h == hz.INTRADAY else week_pools()
    unit = ctx.win["ahead"]
    a = ctx.atr.get(unit)
    unread = ctx.unread(*series_of(spec)) + ([] if a else [SERIES_OF[unit]])
    if unread:
        return _fact(ctx, fid, row, unread=sorted(set(unread), key=unread.index))
    found, unknown = pools(ctx, spec, high=ctx.long)

    def gap(p):
        return (p - ctx.entry) if ctx.long else (ctx.entry - p)
    near = sorted((p for p in found if 0 < gap(p["price"]) <= rules.D3_ATR * a), key=lambda p: gap(p["price"]))
    if not near:
        if any(0 < gap(u["price"]) <= rules.D3_ATR * a for u in unknown):
            return _fact(ctx, fid, row, unread=[CANDLES])
        return _fact(ctx, fid, row, values={"atr": a, "unit": unit})
    p = near[0]
    return _fact(ctx, fid, row, fired=True, figures={"level": p["name"], "price": price_text(p["price"])},
                 values={"level": p["price"], "level_key": p["key"], "gap_atr": gap(p["price"]) / a, "unit": unit,
                         "atr": a},
                 unit=f"ATR 14 {unit}", levels=[p["key"]])


def g6(ctx: Ctx) -> dict:
    """A key low broken and held in the last hours with a long's entry under it, within one ATR of the horizon's unit
    ahead, not reclaimed since (a key high and a short in mirror)."""
    fid, row = "G6", ctx.cat.row("G6", ctx.h)
    unit = ctx.win["ahead"]
    a = ctx.atr.get(unit)
    unread = ctx.unread(LEVELS, SERIES_OF[unit]) + ([] if a or ctx.unread(SERIES_OF[unit]) else [SERIES_OF[unit]])
    if unread:
        return _fact(ctx, fid, row, unread=unread)
    close = int(ctx.map["close_ms"])
    since = close - rules.G6_HOURS[ctx.h] * H
    events = ctx.map.get("events") or ()
    found = []
    for e in events:
        name = e["level"]
        if e["kind"] != detect.BREAK_HOLD or not since < int(e["close_ms"]) <= close or name in ctx.used:
            continue
        if (name in detect.HIGHS) == ctx.long:
            continue
        price = D(str(e["price"]))
        gap = (price - ctx.entry) if ctx.long else (ctx.entry - price)
        if not 0 < gap <= rules.G6_ATR * a:
            continue
        if any(x["kind"] == detect.RECLAIM and x["level"] == name and int(x["close_ms"]) > int(e["close_ms"])
               for x in events):
            continue
        found.append((int(e["close_ms"]), name, price, gap))
    if not found:
        return _fact(ctx, fid, row, values={"events": len(events)})
    t, name, price, gap = max(found)
    return _fact(ctx, fid, row, fired=True, figures={"price": price_text(price)},
                 values={"level": price, "level_key": name, "broken_close_ms": t, "gap_atr": gap / a, "unit": unit,
                         "atr": a},
                 unit=f"ATR 14 {unit}", levels=[name])


# -- Liquidations and rules on the order's own liquidation (I4, G11, UR-2) -----------------------------------------------

#: THE MARKET'S LIQUIDATIONS BY PRICE (S9, AD-124), by the name the « Not read » row says
LIQUIDATIONS = "Liquidations"


def i4(ctx: Ctx) -> dict:
    """I4 (AD-124; `CATALOGUE.md`: « Observed long liquidations summing 1 % or more of OI lie between the entry and the
    stop or within 0.5 ATR 1h beyond it »): the longs' for a long, the shorts' for a short, on the document the pull
    keeps (`market.oi_levels`), as of the order's instant. The proof is the fullest 0.5 % row there, its dollars at its
    price, never the sum at one price. A market whose liquidations are not collected (no document, or under half of its
    open interest read): not applicable; a document over an hour old: « Liquidations » not read."""
    fid, row = "I4", ctx.cat.row("I4", ctx.h)
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    doc = ctx.live.get("liquidations")
    share = ((doc or {}).get("coverage") or {}).get("share")
    if share is None or share < oi_levels.MIN_SHARE:
        return _na(ctx, fid, "liquidations not collected for this market")
    if ctx.at_ms is None:
        return _na(ctx, fid, "no instant")
    a = ctx.atr.get("1h")
    if not a or ctx.unread(CANDLES):
        return _fact(ctx, fid, row, unread=[CANDLES])
    if oi_levels.state(doc, ctx.at_ms)[0] == oi_levels.NOT_READ:
        return _fact(ctx, fid, row, unread=[LIQUIDATIONS], values={"as_of_ms": doc["as_of_ms"]})
    zone = rules.I4_ATR_1H * a
    far = ctx.stop - zone if ctx.long else ctx.stop + zone
    got = oi_levels.between(doc, "long_liq" if ctx.long else "short_liq", float(min(ctx.entry, far)),
                            float(max(ctx.entry, far)))
    held, top = D(str(got["share"])), got["top"] or {}
    return _fact(ctx, fid, row, fired=held >= rules.I4_OI_SHARE,
                 figures={"usd": usd_text(top["usd"]), "price": price_text(top["price"])} if top else None,
                 values={"liquidated_usd": got["usd"], "oi_share": held, "top_usd": top.get("usd"),
                         "top_price": _s(top.get("price")), "zone_far": far, "atr_1h": a, "as_of_ms": doc["as_of_ms"]},
                 unit="share of the open interest liquidated from the entry to 0.5 ATR 14 1h beyond the stop")


def _liquidation(ctx: Ctx) -> "D | None":
    """THE TICKET'S « Liq. price » (AD-71): `margin.liquidation(entry, leverage, max_leverage, short=…)`, computed by the
    caller that holds the ticket and given as the order's `liquidation`; the package imports nothing of the execution."""
    return _d(ctx.order.get("liquidation"))


def g11(ctx: Ctx) -> dict:
    fid, row = "G11", ctx.cat.row("G11", ctx.h)
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    liq = _liquidation(ctx)
    if liq is None:
        return _na(ctx, fid, "no liquidation price")
    a = ctx.atr.get("1h")
    if not a or ctx.unread(CANDLES):
        return _fact(ctx, fid, row, unread=[CANDLES])
    if not _beyond(ctx, liq, ctx.stop):
        #: BEFORE THE STOP: THE TICKET'S SERVED REFUSAL stands as it is; no row (PO-REQ-25)
        return _fact(ctx, fid, row, values={"liquidation": liq, "refused": True})
    gap = abs(ctx.stop - liq)
    return _fact(ctx, fid, row, fired=gap <= rules.G11_ATR_1H * a, figures={"price": price_text(liq)},
                 values={"liquidation": liq, "gap_atr_1h": gap / a, "atr_1h": a}, unit="ATR 14 1h")


def ur2(ctx: Ctx) -> dict:
    """Funding at the rate in force, paid by the order's side over the horizon's hours, moves the liquidation toward the
    entry by that amount: past the stop, red (AD-71)."""
    fid, row = "UR-2", ctx.cat.row("UR-2", ctx.h)
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    liq = _liquidation(ctx)
    if liq is None:
        return _na(ctx, fid, "no liquidation price")
    rate = _d((ctx.map.get("funding_in_force") or {}).get("rate"))
    if rate is None or ctx.unread(FUNDING):
        return _fact(ctx, fid, row, unread=[FUNDING])
    hours = int(ctx.win["funding_to_liq_h"])
    if not _beyond(ctx, liq, ctx.stop):
        return _fact(ctx, fid, row, values={"liquidation": liq, "refused": True})
    pays = rate > 0 if ctx.long else rate < 0
    paid = abs(rate) * hours * ctx.entry if pays else D(0)
    moved = liq + paid if ctx.long else liq - paid
    return _fact(ctx, fid, row, fired=not _beyond(ctx, moved, ctx.stop),
                 values={"liquidation": liq, "rate": rate, "hours": hours, "paid_per_unit": paid, "moved": moved},
                 unit="price")


# -- Your day, your habits, the rules (Y1, G1, UR-1, UR-3, UR-4) ---------------------------------------------------------

def y1(ctx: Ctx) -> dict:
    fid, row = "Y1", ctx.cat.row("Y1", ctx.h)
    acc = ctx.account
    if acc is None or ctx.unread(FILLS) or acc.get("entries_today") is None:
        return _fact(ctx, fid, row, unread=[FILLS])
    before = int(acc["entries_today"])
    figures, values, proof = {"nth": ordinal(before + 1)}, {"entries_today": before}, []
    net = _d(acc.get("closed_today_net"))
    worst = worst_fill(ctx.order)
    if net is None:
        #: ITS PROOF NAMED ONLY WHEN IT FIRES (as UR-1's and UR-3's): a silent Y1 withholds no tick
        proof = [HISTORY] if before >= 1 else []
    elif worst is not None:
        day = net - worst["usd"]
        figures["usd"] = money_text(day)
        values.update(closed_today_net=net, worst_fill_usd=worst["usd"], day_if_stopped=day)
    return _fact(ctx, fid, row, fired=before >= 1, figures=figures, values=values, unit="entries since 00:00 UTC",
                 proof=proof)


def g1(ctx: Ctx) -> dict:
    """A target under one usual day's move on a Swing Profile: its market proof, the target in ATR 14 1D (PO-REQ-83)."""
    fid, row = "G1", ctx.cat.row("G1", hz.SWING)
    if ctx.target is None:
        return _na(ctx, fid, "no target")
    if ctx.style != hz.SWING:
        return _na(ctx, fid, "the Profile reads intraday")
    a = ctx.atr.get("1d")
    if not a or ctx.unread(DAILY) or ctx.reason not in (hz.TARGET_FAR, hz.TARGET_NEAR):
        return _fact(ctx, fid, row, unread=[DAILY])
    x = abs(ctx.target - ctx.entry) / a
    figures, values, kind = {"x": ratio_text(x)}, {"target_atr_1d": x, "atr_1d": a, "reason": ctx.reason}, "market"
    #: FROM S3, HIS R OVER ONE SET (AD-82, PO-REQ-83): « −4.5R on 8 trades », the record's `g1` that the Trade journal's
    #: « Target too close · n » lists; the set empty or the record not read, the market figure stays (« G1 without a
    #: past »), never another account's figure
    got = (_record(ctx) or {}).get("g1")
    if isinstance(got, dict) and int(got.get("n") or 0) > 0 and got.get("r") is not None:
        figures.update(r=r_text(got["r"]), n=str(int(got["n"])))
        values.update(set_n=int(got["n"]), set_r=_d(got["r"]))
        kind = "r"
    #: HIS R PROOF OPENS THE TRADE JOURNAL ON THAT SET (S3.6: `?f=g1`, the chip « Target too close · n »); the market
    #: figure opens nothing
    return _fact(ctx, fid, row, fired=ctx.reason == hz.TARGET_NEAR, figures=figures, values=values, unit="ATR 14 1D",
                 right_kind=kind, link=G1_FILTER if kind == "r" else None)


#: THE TRADE JOURNAL'S FILTER OF G1'S SET (`app.your_trades.filters`)
G1_FILTER = "g1"


def _record(ctx: Ctx) -> "dict | None":
    acc = ctx.account or {}
    return acc.get("record") if not ctx.unread(HISTORY) else None


def ur1(ctx: Ctx) -> dict:
    """No stop; its proof, the history's trades without a stop: their net and count (PO-REQ-28, 29)."""
    fid, row = "UR-1", ctx.cat.row("UR-1", ctx.h)
    if ctx.stop is not None:
        return _fact(ctx, fid, row)
    rec = _record(ctx)
    if rec is None:
        return _fact(ctx, fid, row, fired=True, proof=[HISTORY])
    mine = [t for t in rec.get("trades") or () if t.get("stop") == WITHOUT_STOP]
    if not mine:
        return _fact(ctx, fid, row, fired=True, values={"trades": 0})
    net = sum((D(str(t["net"])) for t in mine), D(0))
    return _fact(ctx, fid, row, fired=True, figures={"usd": money_text(net, cents=False), "n": str(len(mine))},
                 values={"trades": len(mine), "net": net})


#: UR-3'S PROOF: the history's one-dimension profile « Added to losers » (`profiles.DIMENSIONS`)
ADDED = [["added", profiles.VOCABULARY["added"][0]]]


def ur3(ctx: Ctx) -> dict:
    fid, row = "UR-3", ctx.cat.row("UR-3", ctx.h)
    acc = ctx.account
    if acc is None or ctx.unread(POSITIONS):
        return _fact(ctx, fid, row, unread=[POSITIONS])
    pos = acc.get("position")
    if not pos or pos.get("side") != ctx.side or _d(pos.get("unrealized")) is None \
            or _d(pos["unrealized"]) >= 0:
        return _fact(ctx, fid, row, values={"position": None if not pos else pos.get("side")})
    rec = _record(ctx)
    values = {"unrealized": _d(pos["unrealized"])}
    if rec is None:
        return _fact(ctx, fid, row, fired=True, proof=[HISTORY], values=values)
    listed = ((rec.get("profiles") or {}).get("costs") or []) + ((rec.get("profiles") or {}).get("pays") or [])
    got = next((p for p in listed if p.get("key") == ADDED), None)
    if got is None:
        return _fact(ctx, fid, row, fired=True, values=values)
    return _fact(ctx, fid, row, fired=True, figures={"usd": money_text(got["dollars"], cents=False),
                                                     "n": str(got["n"])},
                 values={**values, "profile_trades": got["n"], "profile_net": got["dollars"]})


def ur4(ctx: Ctx) -> dict:
    """The Profile's trades-per-day limit passed by this entry: Risk's count, from the ledger's one function."""
    fid, row = "UR-4", ctx.cat.row("UR-4", ctx.h)
    acc = ctx.account
    if acc is None or ctx.unread(FILLS) or acc.get("trades_opened_today") is None:
        return _fact(ctx, fid, row, unread=[FILLS])
    limit = (acc.get("limits") or {}).get("trades_per_day")
    if limit is None:
        return _na(ctx, fid, "no trades-per-day limit set")
    if ctx.unread(POSITIONS):
        #: WHETHER THIS ENTRY OPENS FROM ZERO is unknown: never read as flat (review of 17e304b8)
        return _fact(ctx, fid, row, unread=[POSITIONS])
    count = int(acc["trades_opened_today"]) + (1 if not acc.get("position") else 0)
    return _fact(ctx, fid, row, fired=count > int(limit), figures={"count": str(count), "limit": str(limit)},
                 values={"count": count, "limit": int(limit)}, unit="trades opened since 00:00 UTC")


# -- Flow and Positioning (S2: D1, D4, D8, D9, G3, G4, D2, D6, G2; design 2.1.0, AD-72 to AD-75) ------------------------
# Every judgement is a tile's, called: the CVD pills (`perps_pressure`, `spot_pressure`: the share as shown, its floor),
# the OI pill (`positioning`: `OI_MOVE`), the volume pill (`volume_word`: `HEAVY`), the funding pill (`funding`: the hot
# rate as shown). A condition already false decides a fact, read; « not read » only when the result hangs on a series
# not read (AD-75).

def profile_fact(ctx: Ctx) -> dict:
    """PROFILE (Profile family, AD-80, PO-REQ-43 to PO-REQ-48): the costliest of the account's What costs profiles whose
    values all equal the order's and that meets the rule (`coach.candidates.profile`); its title the profile's name in
    the present or his own, its proof « −xR on n trades » when every trade of it has *stop known*, else What costs'
    dollars. The history not read: not read, never silent."""
    fid, row = "PROFILE", ctx.cat.row("PROFILE", ctx.h)
    rec = _record(ctx)
    if ctx.account is None or rec is None:
        return _fact(ctx, fid, row, unread=[HISTORY])
    from openinterests.coach import candidates
    acc = ctx.account
    values = candidates.order_values(ctx.coin, ctx.side, acc.get("now_ms"), ctx.map.get("state"))
    got = candidates.profile(rec, values, acc.get("now_ms") or 0, acc.get("names"))
    said = {"order": values, "matched": got["matched"]}
    p = got["fired"]
    if p is None:
        return _fact(ctx, fid, row, values=said)
    figures = {"name": p["title"], "usd": money_text(p["dollars"]), "n": str(p["n"])}
    if p["r"] is not None:
        figures["r"] = r_text(p["r"])
    #: ITS PROOF OPENS THE TRADE JOURNAL ON THE PROFILE'S TRADES (S3.6: What costs' own filter, `?f=p-…`)
    return _fact(ctx, fid, row, fired=True, figures=figures, values=dict(said, profile=p), unit="trades",
                 right_kind="r" if p["r"] is not None else "usd", link=p.get("filter"))


#: THE ATR A MOVE IS SAID IN: « an hour's move » on 1h, « a day's move » on 24h (`horizon.WINDOWS`' `move`)
MOVE_ATR = {"1h": "1h", "24h": "1d"}


def _all(*conds) -> "tuple[bool | None, list]":
    """`(result, series not read)` of conditions that must all hold, each `(True | False | None, series)`: False as soon
    as one is false, whatever is unknown; None, with the series, when none is false and one is unknown."""
    if any(v is False for v, _n in conds):
        return False, []
    unknown = []
    for v, n in conds:
        if v is None and n not in unknown:
            unknown.append(n)
    return (None, unknown) if unknown else (True, [])


def _any(*conds) -> "bool | None":
    """One of conditions holds: True as soon as one does; None when none does and one is unknown."""
    if any(v is True for v in conds):
        return True
    return None if any(v is None for v in conds) else False


def _sign(pill: dict) -> "int | None":
    """A CVD tile's pill as a side: +1 buying, −1 selling, 0 no clear side or a volume under its floor (« too thin to
    read »: the fact stays silent, PO-REQ-38), None not read."""
    if pill["words"] in (readings.THIN_PERPS, readings.THIN_SPOT):
        return 0
    if pill["tone"] == readings.NA:
        return None
    return 1 if pill["words"].endswith("buying") else -1 if pill["words"].endswith("selling") else 0


def _row(ctx: Ctx) -> "dict | None":
    """The facts pass's flows of the coin, None when not read."""
    f = ctx.map.get("flow")
    return None if f is None or ctx.unread(FLOWS) else f.get("row") or {}


def perps_side(ctx: Ctx, w: str) -> "int | None":
    row = _row(ctx)
    return None if row is None else _sign(readings.perps_pressure(row, w))


def spot_side(ctx: Ctx, w: str) -> "int | None":
    row = _row(ctx)
    return None if row is None else _sign(readings.spot_pressure(row, w))


def _share(ctx: Ctx, metric: str, w: str) -> "D | None":
    row = _row(ctx)
    return None if row is None else readings._shown(metric, ((row.get(metric) or {}).get(w)))


def move(ctx: Ctx, w: str) -> "dict | None":
    """The map's own move on `w` (`preorder.map.moves`): `{pct, usd, volume_x}` in Decimals, None when not read."""
    m = (ctx.map.get("moves") or {}).get(w)
    if m is None or ctx.unread(CANDLES):
        return None
    return {k: _d(v) for k, v in m.items()}


def price_way(ctx: Ctx, w: str) -> "int | None":
    """+1 up, −1 down, 0 flat: the price's change on `w` as the tiles show it."""
    m = move(ctx, w)
    if m is None or m["pct"] is None:
        return None
    x = readings._shown("price_change", m["pct"])
    return 1 if x > 0 else -1 if x < 0 else 0


def heavy(ctx: Ctx, w: str) -> "bool | None":
    """The Vol Perps tile's « Heavy volume » on `w`."""
    m = move(ctx, w)
    if m is None or m["volume_x"] is None:
        return None
    return readings.volume_word(readings._shown("volume_x", m["volume_x"]))["words"] == "Heavy volume"


def oi_way(ctx: Ctx, w: str) -> "int | None":
    """+1 « OI rising », −1 « OI falling », 0 « Positioning steady »: the OI tile's rule on `w`."""
    oi = ctx.map.get("oi")
    if oi is None or ctx.unread(OPEN_INTEREST) or (oi.get("change") or {}).get(w) is None:
        return None
    words = readings.positioning({"oi_change": {w: oi["change"][w]}}, w)["words"]
    return 1 if words.startswith("OI rising") else -1 if words.startswith("OI falling") else 0


def oi_usd(ctx: Ctx, w: str) -> "D | None":
    return _d(((ctx.map.get("oi") or {}).get("usd") or {}).get(w))


def oi_pct(ctx: Ctx, w: str) -> "D | None":
    """The OI's change on `w` in percent as the OI tile shows it, recorded for the week's question (never a rule's)."""
    return readings._shown("oi_change", ((ctx.map.get("oi") or {}).get("change") or {}).get(w))


def move_pct(ctx: Ctx, w: str) -> "D | None":
    """The price's change on `w` in percent as the tiles show it, recorded for the week's question (never a rule's)."""
    m = move(ctx, w)
    return None if m is None or m["pct"] is None else readings._shown("price_change", m["pct"])


def pays_hot(ctx: Ctx, rate) -> "bool | None":
    """The order's side pays `rate` (an hourly rate; positive, longs pay) and the Funding tile calls it hot."""
    if rate is None:
        return None
    rate = D(str(rate))
    pays = rate > 0 if ctx.long else rate < 0
    return pays and readings.funding({"funding": rate})["tone"] == readings.HOT


#: THE PREDICTED RATE'S FRESHNESS AT THE ORDER'S INSTANT (PO-REQ-32): bound 5 minutes, not read at 10 (AD-94)
PREDICTED_BOUND_MS, PREDICTED_STALE_MS = 5 * 60_000, 10 * 60_000


def predicted(ctx: Ctx) -> "tuple[D | None, dict]":
    """`(rate, values)`: Hyperliquid's predicted hourly rate for the hour under way as of the order's instant (`live`),
    when the version reads it (`reads.predicted_funding`); None, with the reason in `values`, when the version does not
    read it (no values: v0001 to v0003 unchanged), on a builder's market (`predictedFundings` lists the first dex
    only), or when no read holds it within 10 minutes (the rate now decides alone, AD-94)."""
    if not ctx.cat.reads("predicted_funding"):
        return None, {}
    if ":" in ctx.coin:
        return None, {"predicted": "not listed for a builder's market"}
    got = ctx.live.get("predicted")
    if not got or got.get("rate") is None:
        return None, {"predicted": "not read"}
    age = int(got.get("age_ms") or 0)
    if age >= PREDICTED_STALE_MS:
        return None, {"predicted": "not read", "predicted_age_ms": age}
    return D(str(got["rate"])), {"rate_predicted": D(str(got["rate"])), "predicted_age_ms": age}


def _perps(ctx: Ctx) -> bool:
    return bool(ctx.map.get("perps_market"))


def d11(ctx: Ctx) -> dict:
    """PRICE AT A NEW EXTREME WITHOUT THE FLOW BEHIND IT (CATALOGUE.md D11, design 2.5.0, AD-95): over the last 24 closed
    candles of the horizon's unit (1h intraday, 4h swing), the window's highest high is in its last `D11_RECENT`
    candles, above every earlier one; the perps CVD summed from the window's start to that candle stays below its own
    highest over the earlier candles; the entry within one ATR 14 1h of that high. A short in mirror, on lows."""
    fid, row = "D11", ctx.cat.row("D11", ctx.h)
    if not _perps(ctx):
        return _na(ctx, fid, "no Binance perps contract (until S7)")
    unit = "1h" if ctx.h == hz.INTRADAY else "4h"
    w = None if ctx.unread(FLOW_HOURS) else (ctx.map.get("flow_hours") or {}).get(unit)
    if not isinstance(w, list):
        return _fact(ctx, fid, row, unread=[FLOW_HOURS], values={"unit": unit, "why": w})
    atr = _d((ctx.map.get("atr") or {}).get("1h"))
    if atr is None or ctx.unread(CANDLES):
        return _fact(ctx, fid, row, unread=[CANDLES])
    sign = 1 if ctx.long else -1
    #: THE LONG'S HIGHS; THE SHORT'S LOWS, NEGATED, SO THAT ONE RULE READS BOTH
    ext = [sign * D(k["h"] if ctx.long else k["l"]) for k in w]
    cvd, run = [], D(0)
    for k in w:
        run += sign * D(k["delta"])
        cvd.append(run)
    earlier = len(w) - rules.D11_RECENT
    top = max(range(len(w)), key=lambda i: (ext[i], i))
    new = top >= earlier and ext[top] > max(ext[:earlier])
    fading = cvd[top] < max(cvd[:earlier])
    price = sign * ext[top]
    near = abs(ctx.entry - price) <= atr
    values = {"unit": unit, "extreme": price, "extreme_t": w[top]["t"], "new_extreme": new, "cvd_at_extreme": sign * cvd[top],
              "cvd_earlier_peak": sign * max(cvd[:earlier]), "atr_1h": atr, "entry_within_atr": near}
    return _fact(ctx, fid, row, fired=bool(new and fading and near), values=values)


def hl_collected(ctx: Ctx) -> bool:
    """The coin's Hyperliquid flow is collected for this map (AD-117): read, or said not read; else not applicable."""
    return ctx.map.get("hl_flow") is not None or HL_FLOW in (ctx.map.get("inputs") or {})


def hl_flow(ctx: Ctx, w: str) -> "dict | None":
    """HYPERLIQUID'S OWN CVD ON `w` (AD-117): `{share, volume, side}`, the share `(buy − sell) ÷ (buy + sell)` in percent
    as a tile rounds it, the side by the CVD tiles' rule (`readings.PRESSURE`, a volume under `readings.spot_floor()`
    naming none, PO-REQ-38); None when « HL flow » or the window is not read."""
    f = ctx.map.get("hl_flow")
    win = None if f is None or ctx.unread(HL_FLOW) else f.get(w)
    if win is None:
        return None
    buy, sell = _d(win["buy"]), _d(win["sell"])
    volume = buy + sell
    share = readings._shown("cvd_perps_pct", (buy - sell) / volume * 100) if volume else D(0)
    side = 0 if volume < readings.spot_floor() or abs(share) < readings.PRESSURE else 1 if share > 0 else -1
    return {"share": share, "volume": volume, "side": side, "gaps": win.get("gaps")}


def d1(ctx: Ctx) -> dict:
    """Perps CVD against the order on the flow's window and the OI rising on the OI's: new positions against it. On a
    market Binance lists no perps contract (stock perps), Hyperliquid's own CVD in its place, with D1's words (AD-117,
    the catalogue's D10 row)."""
    fid, row = "D1", ctx.cat.row("D1", ctx.h)
    if not _perps(ctx):
        if hl_collected(ctx):
            return _d1_hl(ctx, fid, row)
        return _na(ctx, fid, "no Binance perps contract (until S7)")
    w, wo = ctx.win["flow"], ctx.win["oi"]
    ps, od = perps_side(ctx, w), oi_way(ctx, wo)
    against = -1 if ctx.long else 1
    got, unread = _all((None if ps is None else ps == against, FLOWS), (None if od is None else od == 1, OPEN_INTEREST))
    usd = oi_usd(ctx, wo)
    values = {"perps_side": ps, "cvd_perps_pct": _share(ctx, "cvd_perps_pct", w), "oi_way": od, "oi_usd": usd,
              "oi_pct": oi_pct(ctx, wo), "flow_window": w, "oi_window": wo}
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    return _fact(ctx, fid, row, fired=got, figures={} if usd is None else {"usd": usd_change_text(usd)}, values=values,
                 unit=f"perps CVD share {w}, OI {wo}")


def _d1_hl(ctx: Ctx, fid: str, row: dict) -> dict:
    """D1 on Hyperliquid's own CVD (AD-117): its side on the flow's window against the order and the OI rising."""
    w, wo = ctx.win["flow"], ctx.win["oi"]
    hl, od = hl_flow(ctx, w), oi_way(ctx, wo)
    against = -1 if ctx.long else 1
    got, unread = _all((None if hl is None else hl["side"] == against, HL_FLOW),
                       (None if od is None else od == 1, OPEN_INTEREST))
    usd = oi_usd(ctx, wo)
    values = {"source": "hyperliquid", "hl_side": None if hl is None else hl["side"],
              "hl_cvd_pct": None if hl is None else hl["share"], "hl_volume": None if hl is None else hl["volume"],
              "oi_way": od, "oi_usd": usd, "oi_pct": oi_pct(ctx, wo), "flow_window": w, "oi_window": wo}
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    return _fact(ctx, fid, row, fired=got, figures={} if usd is None else {"usd": usd_change_text(usd)}, values=values,
                 unit=f"Hyperliquid CVD share {w}, OI {wo}")


def d10(ctx: Ctx) -> dict:
    """D10 (AD-117; `CATALOGUE.md`: « Hyperliquid's own CVD share on 1h (24h swing) at −2 % or less, its volume $1M or
    more »): Hyperliquid's own takers against the order on the flow-alone window; a short in mirror. A coin not
    collected: not applicable."""
    fid, row = "D10", ctx.cat.row("D10", ctx.h)
    if not hl_collected(ctx):
        return _na(ctx, fid, "Hyperliquid's flow not collected for this market")
    w = ctx.win["flow_alone"]
    hl = hl_flow(ctx, w)
    if hl is None:
        return _fact(ctx, fid, row, unread=[HL_FLOW], values={"window": w})
    values = {"hl_cvd_pct": hl["share"], "hl_volume": hl["volume"], "window": w, "gaps": hl["gaps"]}
    return _fact(ctx, fid, row, fired=hl["side"] == (-1 if ctx.long else 1),
                 figures={"share": signed_pct_text(hl["share"])}, values=values, unit=f"Hyperliquid CVD share {w}")


def g13(ctx: Ctx) -> dict:
    """G13 (AD-118; `CATALOGUE.md`: « Binance long and short accounts ratio in its 30-day top tenth for a long (bottom
    tenth for a short) »): the last closed hour's ratio at or above the 90th percentile of its 30 days' hours (the
    share of them at or under it, `rules.G13_PERCENTILE` or more); a short in mirror. Binance lists none: not
    applicable."""
    fid, row = "G13", ctx.cat.row("G13", ctx.h)
    r = ctx.map.get("ratio")
    if r is None and RATIO not in (ctx.map.get("inputs") or {}):
        return _na(ctx, fid, "no Binance perps contract")
    if r is None or ctx.unread(RATIO):
        return _fact(ctx, fid, row, unread=[RATIO])
    share = _d(r["at_or_under"] if ctx.long else r["at_or_over"])
    return _fact(ctx, fid, row, fired=share >= rules.G13_PERCENTILE,
                 values={"ratio": r["last"], "share": share, "hours": r["hours"], "t_ms": r["t_ms"]},
                 unit="share of the 30 days' hours the ratio is at the extreme of")


def i8(ctx: Ctx) -> dict:
    """I8 (AD-119; `CATALOGUE.md`: « DVOL in its top 20% over 30 days, and the implied move (DVOL/√8760 an hour
    intraday, DVOL/√365 a day swing) larger than the stop distance »): with a stop, DVOL's last close ranked
    `rules.I8_RANK` or higher among the 720 hours before it, and its implied move over the horizon's unit larger than
    the stop's distance in percent of the entry. BTC and ETH only; no stop: not applicable."""
    fid, row = "I8", ctx.cat.row("I8", ctx.h)
    v = ctx.map.get("dvol")
    if v is None and DVOL not in (ctx.map.get("inputs") or {}):
        return _na(ctx, fid, "no DVOL for this market")
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    if v is None or ctx.unread(DVOL) or v.get("rank") is None:
        return _fact(ctx, fid, row, unread=[DVOL])
    dvol, rank = _d(v["last"]), _d(v["rank"])
    per, root = ("an hour", D(8_760)) if ctx.h == hz.INTRADAY else ("a day", D(365))
    implied = dvol / root.sqrt()
    distance = abs(ctx.entry - ctx.stop) / ctx.entry * 100
    shown = implied.quantize(D("0.1"), ROUND_HALF_EVEN)
    return _fact(ctx, fid, row, fired=rank >= rules.I8_RANK and implied > distance,
                 figures={"pct": f"{shown}", "per": per},
                 values={"dvol": dvol, "rank": rank, "implied_pct": implied, "stop_pct": distance, "t_ms": v["t_ms"]},
                 unit=f"implied move % {per}")


def g8(ctx: Ctx) -> dict:
    """G8 (AD-120; `CATALOGUE.md`: « an earnings report for the stock perp's company, or a CPI, payrolls or FOMC release,
    within 24 h (7 days swing) of the entry »): the nearest macro release after the order's instant within the horizon's
    window, on every market. Earnings are not read (no free source proven): on a stock perp with no release in the
    window G8 is not applicable, never silent. Outside the calendar's years: « Events calendar » not read."""
    from openinterests.market import macro
    fid, row = "G8", ctx.cat.row("G8", ctx.h)
    at = ctx.at_ms if ctx.at_ms is not None else int(ctx.map.get("close_ms") or 0)
    span = rules.G8_HOURS[ctx.h] * H
    if not macro.covered(at) or not macro.covered(at + span):
        return _fact(ctx, fid, row, unread=[EVENTS], values={"at_ms": at})
    nxt = macro.next_within(at, span)
    stock = ctx.map.get("market_class") == "Stocks"
    if nxt is None:
        if stock:
            return _na(ctx, fid, "earnings not read (no free source)")
        return _fact(ctx, fid, row, fired=False, values={"at_ms": at})
    when_ms, name = nxt
    words = macro.in_text(name, when_ms - at)
    event, _in, when = words.partition(" in ")
    return _fact(ctx, fid, row, fired=True, figures={"event": event, "when": when},
                 values={"release": name, "release_ms": when_ms, "at_ms": at}, unit="the release's distance")


def d4(ctx: Ctx) -> dict:
    """Recorded only: perps CVD against the order on the flow-alone window (D1 over it, PO-REQ-75)."""
    fid, row = "D4", ctx.cat.row("D4", ctx.h)
    if not _perps(ctx):
        return _na(ctx, fid, "no Binance perps contract (until S7)")
    w = ctx.win["flow_alone"]
    ps, share = perps_side(ctx, w), _share(ctx, "cvd_perps_pct", w)
    values = {"perps_side": ps, "cvd_perps_pct": share, "window": w}
    if ps is None:
        return _fact(ctx, fid, row, unread=[FLOWS], values=values)
    return _fact(ctx, fid, row, fired=ps == (-1 if ctx.long else 1),
                 figures={} if share is None else {"share": signed_pct_text(share)}, values=values,
                 unit=f"perps CVD share {w}")


def d8(ctx: Ctx) -> dict:
    """Spot and perps CVD both against the order (Mary, round 28: as UC5), crypto with a spot market."""
    fid, row = "D8", ctx.cat.row("D8", ctx.h)
    if not ctx.map.get("spot_market") or not _perps(ctx):
        return _na(ctx, fid, "no spot market, or no Binance perps contract")
    w = ctx.win["flow"]
    ss, ps = spot_side(ctx, w), perps_side(ctx, w)
    against = -1 if ctx.long else 1
    got, unread = _all((None if ss is None else ss == against, FLOWS), (None if ps is None else ps == against, FLOWS))
    values = {"spot_side": ss, "perps_side": ps, "spot_cvd_pct": _share(ctx, "spot_cvd_pct", w),
              "cvd_perps_pct": _share(ctx, "cvd_perps_pct", w), "window": w}
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    return _fact(ctx, fid, row, fired=got, values=values, unit=f"CVD shares {w}")


def d9(ctx: Ctx) -> dict:
    """The move's window against the order on heavy volume (the Vol Perps tile's), its size in ATR of its unit."""
    fid, row = "D9", ctx.cat.row("D9", ctx.h)
    w = ctx.win["move"]
    way, big, m = price_way(ctx, w), heavy(ctx, w), move(ctx, w)
    a = ctx.atr.get(MOVE_ATR[w])
    got, unread = _all((None if way is None else way == (-1 if ctx.long else 1), CANDLES), (big, CANDLES))
    values = {"price_way": way, "heavy": big, "pct": None if m is None else m["pct"],
              "usd": None if m is None else m["usd"], "volume_x": None if m is None else m["volume_x"], "window": w}
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    if got and not a:
        return _fact(ctx, fid, row, unread=[SERIES_OF[MOVE_ATR[w]]], values=values)
    x = abs(m["usd"]) / a if got else None
    values["move_atr"] = x
    if got:
        values["atr"] = a
    return _fact(ctx, fid, row, fired=got, figures={} if x is None else {"x": ratio_text(x)}, values=values,
                 unit=f"price {w} in ATR 14 {MOVE_ATR[w]}, Volume ×")


def g3(ctx: Ctx) -> dict:
    """A move in the order's direction on perps buying while spot sells (a long's; a short's mirrored)."""
    fid, row = "G3", ctx.cat.row("G3", ctx.h)
    if not ctx.map.get("spot_market") or not _perps(ctx):
        return _na(ctx, fid, "no spot market, or no Binance perps contract")
    w = ctx.win["flow"]
    with_ = 1 if ctx.long else -1
    way, ps, ss = price_way(ctx, w), perps_side(ctx, w), spot_side(ctx, w)
    got, unread = _all((None if way is None else way == with_, CANDLES), (None if ps is None else ps == with_, FLOWS),
                       (None if ss is None else ss == -with_, FLOWS))
    values = {"price_way": way, "perps_side": ps, "spot_side": ss, "spot_cvd_pct": _share(ctx, "spot_cvd_pct", w),
              "cvd_perps_pct": _share(ctx, "cvd_perps_pct", w), "window": w, "move_pct": move_pct(ctx, w)}
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    return _fact(ctx, fid, row, fired=got, values=values, unit=f"price and CVD shares {w}")


def g4(ctx: Ctx) -> dict:
    """The order's side pays hot funding (now or its 24 h mean) while the OI rises: a crowd it joins."""
    fid, row = "G4", ctx.cat.row("G4", ctx.h)
    wo = ctx.win["oi"]
    od = oi_way(ctx, wo)
    now = None if ctx.unread(FUNDING) else (ctx.map.get("funding_in_force") or {}).get("rate")
    mean = ctx.map.get("funding_mean_24h")
    pred, pred_values = predicted(ctx)
    #: THE PREDICTED RATE ADDS A WAY TO FIRE, never one to be unread: absent, G4 reads as v0003 does (AD-94)
    pays = _any(pays_hot(ctx, now), pays_hot(ctx, mean), bool(pred is not None and pays_hot(ctx, pred)))
    got, unread = _all((None if od is None else od == 1, OPEN_INTEREST), (pays, FUNDING))
    usd = oi_usd(ctx, wo)
    values = {"oi_way": od, "oi_usd": usd, "rate_now": _d(now), "rate_mean_24h": _d(mean), "oi_window": wo,
              "oi_pct": oi_pct(ctx, wo), **pred_values}
    #: THE RATE THAT FIRED, the first the side pays hot of now, the 24 h mean, the predicted (the week's question)
    hot = next((k for k, r in (("now", now), ("mean_24h", mean), ("predicted", pred)) if pays_hot(ctx, r)), None)
    if hot is not None:
        values["rate_fired"] = hot
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    return _fact(ctx, fid, row, fired=got, figures={} if usd is None else {"usd": usd_change_text(usd)}, values=values,
                 unit=f"OI {wo}, funding per hour")


def d2(ctx: Ctx) -> dict:
    """Recorded only, the ticket's « Funding » row says it (PO-REQ-72): the funding the order's side pays, in R at its
    stop — intraday at the hot rate, per hour; swing over a day, from `D2_DAY_R`. The rate now; from a version that
    reads it (S5, AD-94), the predicted rate too: intraday « now or predicted next », its R on the larger the side pays;
    swing summed over 24 h at the predicted rate."""
    fid, row = "D2", ctx.cat.row("D2", ctx.h)
    if ctx.stop is None or ctx.stop == ctx.entry:
        return _na(ctx, fid, "no stop")
    now = None if ctx.unread(FUNDING) else _d((ctx.map.get("funding_in_force") or {}).get("rate"))
    pred, pred_values = predicted(ctx)
    if now is None and pred is None:
        return _fact(ctx, fid, row, unread=[FUNDING], values=pred_values)
    sign = 1 if ctx.long else -1
    if ctx.h == hz.INTRADAY:
        #: THE LARGER THE SIDE PAYS of the rates read
        rate = max((r for r in (now, pred) if r is not None), key=lambda r: sign * r)
    else:
        rate = pred if pred is not None else now
    pays = rate > 0 if ctx.long else rate < 0
    hour_r = abs(rate) * ctx.entry / abs(ctx.entry - ctx.stop)
    values = {"rate": rate, "r_per_hour": hour_r, "pays": pays}
    if pred_values:
        values.update(rate_now=now, **pred_values)
    if ctx.h == hz.INTRADAY:
        fired = _any(pays_hot(ctx, now), bool(pred is not None and pays_hot(ctx, pred)))
        if fired is None:
            return _fact(ctx, fid, row, unread=[FUNDING], values=values)
        return _fact(ctx, fid, row, fired=fired, figures={"r": str(hour_r.quantize(D("0.01"), ROUND_HALF_UP))},
                     values=values, unit="R per hour at the stop")
    day_r = 24 * hour_r
    values["r_per_day"] = day_r
    return _fact(ctx, fid, row, fired=pays and day_r >= rules.D2_DAY_R,
                 figures={"r": str(day_r.quantize(D("0.1"), ROUND_HALF_UP))}, values=values, unit="R per day at the stop")


def d6(ctx: Ctx) -> dict:
    """The perp's premium over its oracle in the top tenth of its 7 days, paid by the order's side (the bottom tenth for
    a short), and at least `D6_MIN_PCT`."""
    fid, row = "D6", ctx.cat.row("D6", ctx.h)
    p = ctx.map.get("premium")
    if p is None or ctx.unread(PREMIUM):
        return _fact(ctx, fid, row, unread=[PREMIUM])
    now, top, bottom = D(str(p["now"])), _d(p.get("p90")), _d(p.get("p10"))
    pct = now * 100
    paid = pct >= rules.D6_MIN_PCT if ctx.long else -pct >= rules.D6_MIN_PCT
    tenth = top if ctx.long else bottom
    values = {"premium_pct": pct, "p90_pct": None if top is None else top * 100,
              "p10_pct": None if bottom is None else bottom * 100, "hours": p.get("hours")}
    #: UNDER ITS FLOOR THE PREMIUM DECIDES D6 WITHOUT ITS 7 DAYS (AD-75, review of a9416a64)
    got, unread = _all((paid, PREMIUM), (None if tenth is None else (now >= tenth if ctx.long else now <= tenth), PREMIUM))
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    return _fact(ctx, fid, row, fired=got, figures={"pct": str(abs(pct).quantize(D("0.01"), ROUND_HALF_UP))},
                 values=values, unit="premium over the oracle, 7 days of hours")


def g2(ctx: Ctx) -> dict:
    """The move in the order's direction made by the other side leaving: the OI falling, perps CVD with the move."""
    fid, row = "G2", ctx.cat.row("G2", ctx.h)
    if not _perps(ctx):
        return _na(ctx, fid, "no Binance perps contract (until S7)")
    w = ctx.win["move"]
    with_ = 1 if ctx.long else -1
    way, od, ps = price_way(ctx, w), oi_way(ctx, w), perps_side(ctx, w)
    got, unread = _all((None if way is None else way == with_, CANDLES),
                       (None if od is None else od == -1, OPEN_INTEREST), (None if ps is None else ps == with_, FLOWS))
    usd = oi_usd(ctx, w)
    values = {"price_way": way, "oi_way": od, "oi_usd": usd, "perps_side": ps,
              "cvd_perps_pct": _share(ctx, "cvd_perps_pct", w), "window": w, "oi_pct": oi_pct(ctx, w),
              "move_pct": move_pct(ctx, w)}
    if got is None:
        return _fact(ctx, fid, row, unread=unread, values=values)
    return _fact(ctx, fid, row, fired=got, figures={} if usd is None else {"usd": usd_change_text(usd)}, values=values,
                 unit=f"price, OI and perps CVD share {w}")


# -- Session (S5: G7, G9; design 2.5.0, AD-92, AD-93) ---------------------------------------------------------------------
# The underlying's hours (`market.sessions`) at the order's instant, never at the map's close: the open can be 40
# minutes away while the close is 50 minutes old.

def _hours_kind(ctx: Ctx, fid: str, wanted) -> "tuple[str | None, dict | None]":
    """`(kind, None)` of the market's hours (`map.market_hours`) when among `wanted`; else `(None, fact)`: not applicable
    for a market without them (Crypto, a stock listed abroad), not read (« Market hours ») when a builder's market's
    class is not read or the instant is not in the calendar."""
    row = ctx.cat.row(fid, ctx.h)
    if row is None:
        return None, _na(ctx, fid, f"no {ctx.h} row")
    if ctx.map.get("market_type") is None and ":" in ctx.coin:
        #: A BUILDER'S MARKET WHOSE TYPE IS NOT READ may be a stock: UNKNOWN is never FLAT (a type read with no class,
        #: Pre-IPO or Rates, has no hours: not applicable below)
        return None, _fact(ctx, fid, row, unread=[MARKET_HOURS], values={"why": "market class not read"})
    kind = ctx.map.get("market_hours")
    if kind not in wanted:
        return None, _na(ctx, fid, f"no {'/'.join(wanted)} hours: {kind}")
    if ctx.at_ms is None or not sessions.covered(ctx.at_ms):
        return None, _fact(ctx, fid, row, unread=[MARKET_HOURS], values={"at_ms": ctx.at_ms})
    return kind, None


def g7(ctx: Ctx) -> dict:
    """Swing only: the underlying's weekend or holiday close within `G7_HOURS` of the order, or the underlying closed for
    one now (« Closes in 0h »: from the last session before a weekend or a holiday until the next open, a Friday's
    evening to Monday's open included); a market whose hours the calendar holds (`map.market_hours`)."""
    fid = "G7"
    kind, done = _hours_kind(ctx, fid, (sessions.US_CASH, sessions.FUTURES, sessions.FX))
    if done is not None:
        return done
    row = ctx.cat.row(fid, ctx.h)
    closed = sessions.closed_long(kind, ctx.at_ms)
    close = None if closed else sessions.next_long_close(kind, ctx.at_ms)
    if not closed and close is None:
        return _fact(ctx, fid, row, unread=[MARKET_HOURS], values={"at_ms": ctx.at_ms})
    hours = 0 if closed else (close - ctx.at_ms) // H
    within = closed or close - ctx.at_ms <= rules.G7_HOURS * H
    #: THE REOPEN AFTER THAT CLOSE, recorded for the week's question (« Closed until Monday 14:30 UTC »): never a rule's
    reopen = sessions.session_start_after(kind, ctx.at_ms if closed else close)
    return _fact(ctx, fid, row, fired=within, figures={"h": str(hours)},
                 values={"kind": kind, "closed": closed, "close_ms": close, "hours": hours, "reopen_ms": reopen},
                 unit="hours to the close")


def g9(ctx: Ctx) -> dict:
    """Intraday only: a stock perp, the US cash open within `G9_MINUTES`, the stop under one ATR 14 1h of the US
    session's hours (`map.atr_1h_us`)."""
    fid = "G9"
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    kind, done = _hours_kind(ctx, fid, (sessions.US_CASH,))
    if done is not None:
        return done
    row = ctx.cat.row(fid, ctx.h)
    opens = sessions.session_start_after(kind, ctx.at_ms)
    if opens is None:
        return _fact(ctx, fid, row, unread=[MARKET_HOURS], values={"at_ms": ctx.at_ms})
    minutes = (opens - ctx.at_ms) // 60_000
    soon = not sessions.in_session(kind, ctx.at_ms) and opens - ctx.at_ms <= rules.G9_MINUTES * 60_000
    values = {"open_ms": opens, "minutes": minutes}
    if not soon:
        #: THE OPEN FAR OFF DECIDES IT, its ATR unread or not (AD-75)
        return _fact(ctx, fid, row, values=values)
    us = _d(ctx.map.get("atr_1h_us"))
    if not us or ctx.unread(CANDLES):
        return _fact(ctx, fid, row, unread=[CANDLES], values=values)
    x = abs(ctx.entry - ctx.stop) / us
    return _fact(ctx, fid, row, fired=x < rules.G9_ATR_1H_US, figures={"min": str(minutes)},
                 values={**values, "stop_atr_1h_us": x, "atr_1h_us": us}, unit="ATR 14 1h, US-session hours")


# -- The book (S5.4: I5, D5, T3; design 2.5.0, AD-96 to AD-98) ------------------------------------------------------------
# The reads the decisions service kept (`preorder.book.Books.of`, given as `live["book"]`), judged at the order's instant:
# a read 10 s old or more is « not read » (PO-REQ-32), and so is a fact whose price lies beyond the deepest level read
# (AD-97). Intraday only in S5: a version holds no swing row of them (I5's 24 h depth waits for S6), so they do not
# apply there.

#: THE BOOK'S FACTS, the ones `book_needs` reads for
BOOK_FACTS = ("I5", "D5", "T3")


def _book_reads(ctx: Ctx) -> list:
    """The kept reads younger than `book.STALE_MS` at the order's instant, newest first; none without an instant, and
    never one dated more than `book.CLOCK_SLACK_MS` after it (the clock stepped back: not read, never fresh)."""
    if ctx.at_ms is None:
        return []
    return [r for r in (ctx.live.get("book") or {}).get("reads") or ()
            if -bk.CLOCK_SLACK_MS <= ctx.at_ms - int(r["t_ms"]) < bk.STALE_MS]


def _book(ctx: Ctx, prices_of, step_at_most=None) -> "tuple[dict | None, dict]":
    """`(read, values)`: the newest fresh read that reaches every price `prices_of(read)` names (None: the fact cannot
    be judged on that read), its step at most `step_at_most` when given; `(None, why)` when no fresh read does — the
    fact is « not read », « Book »."""
    reads = _book_reads(ctx)
    if not reads:
        newest = next(iter((ctx.live.get("book") or {}).get("reads") or ()), None)
        age = None if newest is None or ctx.at_ms is None else ctx.at_ms - int(newest["t_ms"])
        return None, {"book": "not read", "book_age_ms": age}
    coarse = False
    for r in reads:
        prices = prices_of(r)
        if prices is not None and all(bk.reaches(r, p) for p in prices):
            if step_at_most is not None and bk.read_step(r) > step_at_most:
                coarse = True
                continue
            return r, {"book_age_ms": ctx.at_ms - int(r["t_ms"]), "book_nsig": r["nsig"], "book_step": bk.read_step(r)}
    return None, {"book": "too coarse" if coarse else "not deep enough",
                  "book_age_ms": ctx.at_ms - int(reads[0]["t_ms"])}


def _book_row(ctx: Ctx, fid: str) -> "tuple[dict | None, dict | None]":
    row = ctx.cat.row(fid, ctx.h)
    if row is None:
        return None, _na(ctx, fid, f"no {ctx.h} row")
    a = ctx.atr.get("1h")
    if not a or ctx.unread(CANDLES):
        return None, _fact(ctx, fid, row, unread=[CANDLES])
    return row, None


def _usd(levels) -> D:
    return sum((px * sz for px, sz in levels), D(0))


def i5(ctx: Ctx) -> dict:
    """The size resting within `I5_ZONE_ATR_1H` beyond the stop (the bids under a long's, the asks over a short's), in
    dollars at each level's price, below the order's own size at its stop: the stop fills worse (AD-97). Judged on the
    newest fresh read whose step is at most half the zone, the zone widened by half a step (`bound: zone`); else, the
    aggregations being powers of ten, on the newest that reaches, every level a whole step around the zone counted, an
    upper bound of the depth (`bound: upper`): I5 then fires only when even that bound is below the order."""
    fid = "I5"
    if ctx.stop is None:
        return _na(ctx, fid, "no stop")
    size = _d(ctx.order.get("size"))
    if not size:
        return _na(ctx, fid, "no size")
    row, done = _book_row(ctx, fid)
    if done is not None:
        return done
    if ctx.h == hz.SWING:
        return i5_swing(ctx, row, size)
    zone = rules.I5_ZONE_ATR_1H * ctx.atr["1h"]
    far = ctx.stop - zone if ctx.long else ctx.stop + zone
    read, values = _book(ctx, lambda r: [ctx.stop, far], step_at_most=rules.I5_STEP_OF_ZONE * zone)
    bound = "zone"
    if read is None and values.get("book") == "too coarse":
        read, values = _book(ctx, lambda r: [ctx.stop, far])
        bound = "upper"
    if read is None:
        return _fact(ctx, fid, row, unread=[BOOK], values=values)
    side = "bids" if ctx.long else "asks"
    resting = _usd(bk.within(read, side, min(far, ctx.stop), max(far, ctx.stop), whole_step=bound == "upper"))
    order = size * ctx.stop
    return _fact(ctx, fid, row, fired=resting < order, figures={"usd": usd_text(resting), "order": usd_text(order)},
                 values={**values, "resting_usd": resting, "order_usd": order, "zone_far": far, "side": side,
                         "bound": bound},
                 unit="dollars resting beyond the stop")


#: I5 SWING'S KEPT DEPTH (`preorder.depth`), by the name the « Not read » row says (AD-116)
BOOK_DEPTH = "Book depth"
#: TWO KEPT READS THIS CLOSE ARE ONE ROUND OF THE KEEPER (its n3 and its n2)
ROUND_MS = 60_000


def _rounds(reads: list) -> list:
    """The kept reads grouped by the keeper's round, oldest first, each round finest first."""
    out = []
    for r in sorted(reads, key=lambda r: int(r["t_ms"])):
        if out and int(r["t_ms"]) - int(out[-1][0]["t_ms"]) < ROUND_MS:
            out[-1].append(r)
        else:
            out.append([r])
    return [sorted(g, key=lambda r: -(r["nsig"] or 99)) for g in out]


def i5_swing(ctx: Ctx, row: dict, size: D) -> dict:
    """I5 SWING (design 2.8.0, AD-116): the zone AD-97 judges, placed on each read the keeper kept over the last 24
    hours relative to its own mid (the stop's offset from the entry kept), on the finest of its round that reaches it;
    the median of the dollars resting there over the reads that reach, below the order's size at its stop. Fewer than
    `DEPTH_MIN_READS` rounds kept: not applicable (« without it, intraday only »); kept, but fewer than that many
    reaching the zone, or the newest read `DEPTH_STALE_S` old or more: « Book depth » not read."""
    fid = "I5"
    if ctx.at_ms is None:
        return _na(ctx, fid, "no instant")
    kept = [r for r in (ctx.live.get("depth") or {}).get("reads") or ()
            if -bk.CLOCK_SLACK_MS <= ctx.at_ms - int(r["t_ms"]) < 24 * 3_600_000]
    if not kept:
        return _na(ctx, fid, "no depth kept")
    newest = max(int(r["t_ms"]) for r in kept)
    if ctx.at_ms - newest >= rules.DEPTH_STALE_S * 1000:
        return _fact(ctx, fid, row, unread=[BOOK_DEPTH], values={"depth_age_ms": ctx.at_ms - newest})
    zone = rules.I5_ZONE_ATR_1H * ctx.atr["1h"]
    offset = ctx.stop - ctx.entry
    side = "bids" if ctx.long else "asks"
    sizes, bounds = [], {"zone": 0, "upper": 0}
    rounds = _rounds(kept)
    if len(rounds) < rules.DEPTH_MIN_READS:
        #: WITHOUT ITS 12 HOURS, INTRADAY ONLY (Mary, round 28): not applicable on swing
        return _na(ctx, fid, f"{len(rounds)} depth rounds kept")
    for group in rounds:
        for r in group:
            m = bk.mid(r)
            if m is None:
                continue
            stop = m + offset
            far = stop - zone if ctx.long else stop + zone
            if not (bk.reaches(r, stop) and bk.reaches(r, far)):
                continue
            upper = bk.read_step(r) > rules.I5_STEP_OF_ZONE * zone
            sizes.append(_usd(bk.within(r, side, min(far, stop), max(far, stop), whole_step=upper)))
            bounds["upper" if upper else "zone"] += 1
            break
    if len(sizes) < rules.DEPTH_MIN_READS:
        #: KEPT BUT TOO SHALLOW FOR THIS STOP (AD-97's « not deep enough »): not read, never silent (finding 10)
        return _fact(ctx, fid, row, unread=[BOOK_DEPTH], values={"book": "not deep enough", "reaching": len(sizes),
                                                                 "rounds": len(rounds)})
    resting = statistics.median(sizes)
    order = size * ctx.stop
    return _fact(ctx, fid, row, fired=resting < order, figures={"usd": usd_text(resting), "order": usd_text(order)},
                 values={"resting_usd": resting, "order_usd": order, "reads": len(sizes), "bounds": bounds,
                         "side": side, "depth_age_ms": ctx.at_ms - newest},
                 unit="median dollars resting beyond the stop over 24 hours")


def d5(ctx: Ctx) -> dict:
    """Within `D5_ZONE_ATR_1H` of the mid, the size against the order (the asks for a long, the bids for a short)
    `D5_TIMES` the size with it or more, in dollars."""
    fid = "D5"
    row, done = _book_row(ctx, fid)
    if done is not None:
        return done
    zone = rules.D5_ZONE_ATR_1H * ctx.atr["1h"]

    def ends(r):
        m = bk.mid(r)
        return None if m is None else [m - zone, m + zone]
    read, values = _book(ctx, ends)
    if read is None:
        return _fact(ctx, fid, row, unread=[BOOK], values=values)
    m = bk.mid(read)
    bids, asks = _usd(bk.within(read, "bids", m - zone, m)), _usd(bk.within(read, "asks", m, m + zone))
    against, with_ = (asks, bids) if ctx.long else (bids, asks)
    x = against / with_ if with_ else None
    fired = against > 0 and (x is None or x >= rules.D5_TIMES)
    return _fact(ctx, fid, row, fired=fired, figures={} if x is None else {"x": ratio_text(x)},
                 values={**values, "mid": m, "bids_usd": bids, "asks_usd": asks, "times": x, "zone": zone},
                 unit="size against over size with, within half an hour's move of the mid")


def _walls(read: dict, side: str, low, high) -> list:
    """The levels of `side` strictly between `low` and `high` holding `T3_TIMES` the median size of the side's levels
    read or more, `(price, size)`; none on a side of fewer than three levels."""
    sizes = sorted(sz for _px, sz in read[side])
    if len(sizes) < 3:
        return []
    n = len(sizes)
    median = sizes[n // 2] if n % 2 else (sizes[n // 2 - 1] + sizes[n // 2]) / 2
    if median <= 0:
        return []
    half = bk.read_step(read) / 2
    return [(px, sz) for px, sz in read[side]
            if D(str(low)) - half < px < D(str(high)) + half and sz >= rules.T3_TIMES * median]


def t3(ctx: Ctx) -> dict:
    """A WALL BEFORE THE TARGET (AD-98): a level between the entry and the target (the asks for a long, the bids for a
    short) holding `T3_TIMES` the median size of its side's levels or more, on the newest read AND on a read 25 to 35 s
    older at the same aggregation, there at that multiple too. No older read: silent and read, `{wall: candidate}`."""
    fid = "T3"
    if ctx.target is None:
        return _na(ctx, fid, "no target")
    row, done = _book_row(ctx, fid)
    if done is not None:
        return done
    if not _beyond(ctx, ctx.entry, ctx.target):
        return _na(ctx, fid, "the target not ahead of the entry")
    read, values = _book(ctx, lambda r: [ctx.entry, ctx.target])
    if read is None:
        return _fact(ctx, fid, row, unread=[BOOK], values=values)
    side = "asks" if ctx.long else "bids"
    low, high = min(ctx.entry, ctx.target), max(ctx.entry, ctx.target)
    walls = sorted(_walls(read, side, low, high), key=lambda w: abs(w[0] - ctx.entry))
    if not walls:
        return _fact(ctx, fid, row, values={**values, "walls": 0})
    lo_ms, hi_ms = int(read["t_ms"]) - bk.OLDER_MS[1], int(read["t_ms"]) - bk.OLDER_MS[0]
    older = [r for r in (ctx.live.get("book") or {}).get("reads") or ()
             if r["nsig"] == read["nsig"] and lo_ms <= int(r["t_ms"]) <= hi_ms]
    if not older:
        return _fact(ctx, fid, row, values={**values, "wall": "candidate", "walls": len(walls)})
    before = min(older, key=lambda r: abs(int(read["t_ms"]) - int(r["t_ms"]) - 30_000))
    there = {px for px, _sz in _walls(before, side, low, high)}
    confirmed = [w for w in walls if w[0] in there]
    values.update(walls=len(walls), confirmed=len(confirmed), older_ms=int(before["t_ms"]))
    if not confirmed:
        return _fact(ctx, fid, row, values={**values, "wall": "not confirmed"})
    px, sz = confirmed[0]
    return _fact(ctx, fid, row, fired=True, figures={"usd": usd_text(px * sz), "price": price_text(px)},
                 values={**values, "wall_price": px, "wall_size": sz, "wall_usd": px * sz}, unit="book level")


def book_needs(order: dict, m: dict, horizon: tuple, catalogue) -> "dict | None":
    """HOW FAR THE BOOK MUST REACH FOR THIS ORDER (AD-96's `want`): `{low, high}`, the farthest prices its book facts
    read — the entry ± D5's zone (the mid's proxy), the stop's zone's far end, the target — and `stop`, I5's zone alone,
    read at its own finer aggregation; None when the version holds no book row for the horizon, or the hour's ATR is
    not in the map (the facts then read no book)."""
    #: I5 SWING READS THE KEPT DEPTH, never the live book (design 2.8.0, AD-116)
    live_ids = [f for f in BOOK_FACTS if not (f == "I5" and horizon[0] == hz.SWING)]
    if not any(catalogue.row(f, horizon[0]) for f in live_ids):
        return None
    a = _d((m.get("atr") or {}).get("1h"))
    entry = _d(order.get("entry"))
    if not a or entry is None:
        return None
    prices = [entry - rules.D5_ZONE_ATR_1H * a, entry + rules.D5_ZONE_ATR_1H * a]
    stop, target = _d(order.get("stop")), _d(order.get("target"))
    zone = rules.I5_ZONE_ATR_1H * a
    if stop is not None:
        prices += [stop - zone, stop + zone]
    if target is not None:
        prices.append(target)
    needs = {"low": str(min(prices)), "high": str(max(prices))}
    if stop is not None and "I5" in live_ids and catalogue.row("I5", horizon[0]):
        #: I5'S ZONE, READ AT ITS OWN FINER AGGREGATION (its step at most half the zone, `rules.I5_STEP_OF_ZONE`)
        needs["stop"] = {"low": str(stop - zone), "high": str(stop + zone)}
    return needs


#: ONE FUNCTION PER CATALOGUE ID (contract `fact`); `evaluate` runs them in the catalogue's order, so a level firing in
#: an earlier family is never fired again by a later one (PO-REQ-15)
FACTS = {"I1": i1, "I2": i2, "I3": i3, "T1": t1, "T2": t2, "T5": t5, "NO-TARGET": no_target, "I7": i7, "G12": g12,
         "D7": d7, "G10": g10, "G5": g5, "D3": d3, "G6": g6, "G11": g11, "Y1": y1, "G1": g1, "UR-1": ur1,
         "UR-2": ur2, "UR-3": ur3, "UR-4": ur4,
         "D1": d1, "D4": d4, "D8": d8, "D9": d9, "G3": g3, "G4": g4, "D2": d2, "D6": d6, "G2": g2,
         "PROFILE": profile_fact, "D11": d11,
         "G7": g7, "G9": g9, "I5": i5, "D5": d5, "T3": t3,
         "I6": i6, "T6": t6, "D10": d10, "G13": g13, "I8": i8, "G8": g8,
         "G14": g14, "C1": c1, "I4": i4}
#: BUILT AHEAD OF THEIR VERSION (AD-62): a fact no packaged version names yet runs nowhere. S6's I6 and T6 (design
#: 2.8.0, AD-113) until v0005 (AD-121): none since
AHEAD = ()


#: NOT APPLICABLE ON A SPOTTED EVENT'S TYPICAL ORDER (PRD 4.5 « The spotting link », PO-REQ-100; design 2.4.0, AD-86):
#: the account's facts, since no account placed it, and G11 and UR-2, since it has no leverage
#: and I5, since it has no size (design 2.5.0, AD-100)
TYPICAL_NA = ("Y1", "G1", "UR-1", "UR-2", "UR-3", "UR-4", "PROFILE", "G11", "I5")
TYPICAL = "typical order"


def evaluate(order: dict, m: dict, account: "dict | None", horizon: tuple, catalogue, *, typical: bool = False,
             live: "dict | None" = None) -> list:
    """EVERY FACT OF THE CATALOGUE VERSION ON THIS ORDER (contract `fact`), fired or not, in the catalogue's order.
    `order`: `{coin, side: long|short, type: market|limit, entry, stop?, target?, size?, liquidation?, taker?,
    style?, at_ms?}`, `at_ms` the order's instant (the market hours' facts, S5), `liquidation` the ticket's « Liq. price » (`margin.liquidation`, by the caller); `m`: the market map (S1.2); `account`: `preorder.account`'s inputs, or None (not read);
    `horizon`: `market.horizon.read`'s `(value, reason)`. `typical`: a spotted event's typical order (S4), the market
    facts only — each of `TYPICAL_NA` not applicable, never « not read » (no account given). `live`: what is read as of
    the order's instant, `{predicted: {rate, t_ms, age_ms} | None, book: preorder.book.Books.of(...)}` (design 2.5.0,
    AD-94, AD-96)."""
    if typical and account is not None:
        raise ValueError("a typical order is reviewed with no account")
    ctx = Ctx(order, m, account, horizon, catalogue, live)
    out = []
    for fid in catalogue.ids:
        fn = FACTS.get(fid)
        if fn is None:
            continue
        out.append(_na(ctx, fid, TYPICAL) if typical and fid in TYPICAL_NA else fn(ctx))
    return out
