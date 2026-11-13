"""THE STANDARD READINGS (Trade Ideas mandate, `docs/machine/IDEAS-MANDATE.md` §2, §3): a reading is a named
combination of Data's measures — one definition, read by the Markets column that ranks it and by a strategy's
condition (`strategies` element `m.reading`). Data's rows say the trader's questions instead (`QUESTIONS`, below). The names are the desks' standard terms; they are
names of setups, not facts: open interest does not say who opens or closes, Binance's taker flows do not say which
market leads.

Each reading: the metric its column ranks (and in which order), and its conditions — every one to hold, at the
reading's period — in the columns' own shape (`columns.conditions_of`). Nothing here reads a file or the network."""
from __future__ import annotations


def _sign(metric: str, op: str) -> dict:
    return {"metric": metric, "op": op, "v": ["0"]}


#: FLOWS' SPOT FLOOR (metrics mandate §0quater.5): a spot volume of at least $1M over the period — a share of a few
#: thousand dollars reads nothing
SPOT_FLOOR = {"metric": "volume_spot", "op": "at_least", "v": ["1M"]}

#: name → (family, ranked metric, order, conditions)
READINGS = {
    "Long build-up": ("positioning", "price_change", "highest", (_sign("price_change", "above"), _sign("oi_change", "above"))),
    "Short build-up": ("positioning", "price_change", "lowest", (_sign("price_change", "below"), _sign("oi_change", "above"))),
    "Short covering": ("positioning", "price_change", "highest", (_sign("price_change", "above"), _sign("oi_change", "below"))),
    "Long unwinding": ("positioning", "price_change", "lowest", (_sign("price_change", "below"), _sign("oi_change", "below"))),
    "Spot bid": ("flows", "spot_cvd_pct", "highest", (_sign("spot_cvd_pct", "above"), _sign("cvd_perps", "below"), SPOT_FLOOR)),
    "Spot offer": ("flows", "spot_cvd_pct", "lowest", (_sign("spot_cvd_pct", "below"), _sign("cvd_perps", "above"), SPOT_FLOOR)),
    "Volume spike": ("activity", "volume_x", "highest", ({"metric": "volume_x", "op": "at_least", "v": ["2"]},)),
}
NAMES = tuple(READINGS)
#: WHAT A READING'S COLUMN SAYS UNDER ITS NAME (Vincent, 2026-11-12: « Spot bid en titre et les metrics en description »):
#: its measures, the facts its name stands for
FACTS = {"Long build-up": "Price ↑ · OI ↑", "Short build-up": "Price ↓ · OI ↑", "Short covering": "Price ↑ · OI ↓",
         "Long unwinding": "Price ↓ · OI ↓", "Spot bid": "Spot + · Perps − · Binance",
         "Spot offer": "Spot − · Perps + · Binance", "Volume spike": "Volume × ≥ 2"}
#: THE PERIODS A READING IS READ AT: the columns' timeframes
WINDOWS = ("1h", "4h", "24h", "7d")


#: EVERY MEASURE OF DATA A CONDITION READS (Vincent's GO, UX-I2: « Context et Setup doivent reprendre les familles,
#: mesures et lectures de Data »), by Data's family; the units a period does not change read their own
MEASURES = {"activity": ("volume_usd", "volume_spot", "volume_x", "volume_change", "spot_volume_change", "oi"),
            "price": ("price_change", "rsi", "adx"),
            "positioning": ("oi_change", "funding"),
            "flows": ("spot_cvd", "spot_cvd_pct", "cvd_perps"),
            "risk": ("volatility",)}
#: THE LEVELS OF DATA (`markets_facts.LEVELS`, `VWAPS`): the price against each, in % — Data's « price −4.4 % »
LEVELS = ("EMA 20 · 1D", "EMA 50 · 1D", "SMA 200 · 1D", "SMA 50 · 1W", "EMA 200 · 1W", "VWAP 1D", "VWAP 7D", "VWAP 30D")
#: a period read as its own unit: RSI and ADX on the period's candles (Data's rule), Funding per hour, the day's
#: volatility, open interest now
FIXED = {"funding": "%/h", "volatility": "1D", "oi": None}


#: THE QUESTION OF DATA EACH MEASURE IS SHOWN UNDER (framing 61, §2): a condition on it is grouped under the same one —
#: the spot volume beside the CVD it divides, the funding with the book, the dollars open with their change
QUESTION_OF = {"price_change": "price", "rsi": "price", "adx": "price",
               "volume_usd": "activity", "volume_x": "activity", "volume_change": "activity",
               "oi": "positioning", "oi_change": "positioning",
               "spot_cvd": "pressure", "spot_cvd_pct": "pressure", "cvd_perps": "pressure", "volume_spot": "pressure",
               "spot_volume_change": "pressure", "volatility": "volatility", "funding": "book"}
#: A NAMED READING'S QUESTION, by its family
READING_QUESTION = {"positioning": "positioning", "flows": "pressure", "activity": "activity"}


def family_of(c: dict) -> str:
    """THE QUESTION OF DATA A CONDITION READS (Vincent, 2026-11-13: « Conditions : ce qui doit être vrai, regroupé selon
    les familles de Data »; framing 61, §2: Data's families are its questions now): a reading's, a level's Price, a
    measure's — the question Data shows it under (`QUESTION_OF`)."""
    if c["element"] == "m.reading":
        return READING_QUESTION[READINGS[c["params"]["reading"]][0]]
    if c["element"] == "m.level":
        return "price"
    return QUESTION_OF.get(c["params"]["metric"], "price")


def family_name(fid: str) -> str:
    """The question's name as Data says it (« Positioning change », « Spot / perps pressure », « Book & funding »)."""
    return dict(QUESTIONS).get(fid, fid.capitalize())


def by_family(conditions) -> list:
    """`[(question, [conditions])]` in Data's order — Price · Activity · Positioning change · Spot / perps pressure ·
    Volatility · Book & funding (framing 61, §2); the strategy's page and the library follow it."""
    order = [q for q, _n in QUESTIONS]
    groups = {}
    for c in conditions:
        groups.setdefault(family_of(c), []).append(c)
    return [(family_name(f), groups[f]) for f in sorted(groups, key=lambda f: order.index(f) if f in order else 99)]


def unit_of(metric: str, window: str) -> "str | None":
    """The unit a measure is read in at Data's period `window` (`columns.value`'s window)."""
    from . import columns
    if metric in FIXED:
        return FIXED[metric]
    if metric in ("rsi", "adx"):
        return columns.CANDLE_WORD.get(window, window)
    return window


def measure(row: dict, metric: str, window: str):
    """A measure of Data on a market's row at the period `window` — one reading for the judge, the card and the
    Builder; None when not read."""
    from . import columns
    return columns.value(row, metric, unit_of(metric, window))


def level_gap(row: dict, level: str):
    """The price against a level of Data, in % (Data's « price −4.4 % »); None when either is not read."""
    from decimal import Decimal
    lv, mark = (row.get("levels") or {}).get(level), row.get("mark")
    if lv in (None, 0) or mark is None:
        return None
    return ((Decimal(str(mark)) / Decimal(str(lv)) - 1) * 100).quantize(Decimal("0.01"))


def where(name: str) -> list:
    """The reading's conditions, as a column's « Combined with » keeps them (each a fresh dict)."""
    return [dict(c, v=list(c["v"])) for c in READINGS[name][3]]


def column(name: str) -> dict:
    """The reading as a column of Markets: its ranked metric, its order, its conditions."""
    _family, metric, order, _ = READINGS[name]
    return {"metric": metric, "order": order, "where": where(name)}


def judge(f: dict, name: str, window: str) -> str:
    """A MARKET AGAINST A READING at `window`, on its row of Markets' facts (`columns.facts`): « in » (every condition
    read and held), « failed » (one read and not held), « unknown » (none failed, one not read). UNKNOWN is never FLAT:
    the column's own judge, `columns.status`, every condition at the reading's period."""
    from . import columns
    _family, metric, _order, conditions = READINGS[name]
    spec = {"metric": metric, "window": window, "where": [dict(c, window=window) for c in conditions]}
    return columns.status(f, spec)


# -- the trader's questions ------------------------------------------------------------------------------------------
#: ONE INTERPRETATION PER QUESTION (framing 61, §2, « Une interprétation par question, deux tons »; direction ratified by
#: Vincent on 2026-11-13: « interprétations repliées, valeurs dans le détail »): each question of the trader read from
#: ALL the fields its rule names and said in words — notable (its rule holds), usual (read, nothing unusual) or not
#: available (a field missing: never « usual » for a reading not made). Pure functions of a market's row of facts
#: (`columns.facts`) and a period: Data's rows today, Markets' columns and the ideas tomorrow, one definition.
#: Thresholds are the desks' conventions or Data's existing lines, never fitted to an episode.

#: THE QUESTIONS, in their fixed order — the same in Data, Markets and the ideas
QUESTIONS = (("price", "Price"), ("activity", "Activity"), ("positioning", "Positioning change"),
             ("pressure", "Spot / perps pressure"), ("volatility", "Volatility"), ("book", "Book & funding"))
#: THE THREE STATES: notable, usual, not available or not evaluated
HOT, USUAL, NA = "hot", "usual", "na"
NOT_AVAILABLE = "Not available"
#: Wilder's ADX bands (strength, never direction) and RSI extremes
FIRM, VERY_STRONG = 25, 50
OVERBOUGHT, OVERSOLD = 70, 30
#: Activity: the period's volume against its usual (`metrics.REGISTRY["volume_x"]`)
HEAVY, THIN = "1.5", "0.5"
#: Positioning: the open contracts' change on the period, in %
OI_MOVE = 2
#: Spot / perps pressure: each CVD's share of its own volume, in %
PRESSURE = 2
#: Volatility: the day's range against its 90 days (Data's existing line)
EXPANDING, COMPRESSED = "1.5", "0.7"
#: RSI's units, longest first: the longest that crosses an extreme is said, in words
RSI_UNITS = (("1W", "weekly"), ("1D", "daily"), ("4h", "4h"), ("1h", "1h"))
#: THE WARNING BEHIND POSITIONING'S ⓘ: what open interest does not say
POSITIONING_WARNING = ("Open interest counts open contracts. Every contract has a buyer and a seller: it does not say "
                       "who opens or closes them.")


def _d(x):
    from decimal import Decimal
    return None if x is None else Decimal(str(x))


def _at(f: dict, metric: str, unit: str):
    return _d((f.get(metric) or {}).get(unit))


def said(words: str, tone: str, line2: str = "") -> dict:
    """A question's interpretation: its words, their tone, Price's second line."""
    return {"words": words, "tone": tone, "line2": line2}


def times(x) -> str:
    """« 2.1× », « 21× », « 286× »: the multiple exact — one decimal under 10×, whole from 10× up."""
    from decimal import ROUND_HALF_UP, Decimal
    x = _d(x)
    one = x.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if one >= 10:
        return f"{x.quantize(Decimal('1'), rounding=ROUND_HALF_UP)}×"
    return f"{one}×" if one > 0 else "<0.1×"


def price(f: dict) -> dict:
    """PRICE: its position against EMA 20 and 50 (1D), its strength by ADX 14 (1D). « Downtrend / Uptrend · 1D » only
    when the price is on the same side of both averages AND the ADX says a trend (≥ 25); else « Below / Above its 20 &
    50-day averages », or « Between ». Line 2: the strength in Wilder's words; the SMA 200 only when it contradicts the
    position; the RSI's extreme on the longest unit that crosses one. Never « Downtrend » with « no clear trend »."""
    lv = f.get("levels") or {}
    mark, e20, e50 = _d(f.get("mark")), _d(lv.get("EMA 20 · 1D")), _d(lv.get("EMA 50 · 1D"))
    if mark is None or e20 is None or e50 is None:
        return said(NOT_AVAILABLE, NA)
    adx, sma = _at(f, "adx", "1D"), _d(lv.get("SMA 200 · 1D"))
    side = "down" if mark < e20 and mark < e50 else "up" if mark > e20 and mark > e50 else None
    trend = side is not None and adx is not None and adx >= FIRM
    if trend:
        words = "Downtrend · 1D" if side == "down" else "Uptrend · 1D"
    else:
        words = {"down": "Below", "up": "Above", None: "Between"}[side] + " its 20 & 50-day averages"
    more = []
    if adx is not None:
        more.append("no clear trend" if adx < FIRM else "firm trend" if adx < VERY_STRONG else "very strong trend")
    if sma is not None and side == "down" and mark > sma:
        more.append("still above its 200-day")
    if sma is not None and side == "up" and mark < sma:
        more.append("still below its 200-day")
    for unit, word in RSI_UNITS:
        r = _at(f, "rsi", unit)
        if r is not None and (r >= OVERBOUGHT or r <= OVERSOLD):
            more.append(f"{word} {'overbought' if r >= OVERBOUGHT else 'oversold'}")
            break
    return said(words, HOT if trend else USUAL, " · ".join(more))


def activity(f: dict, window: str) -> dict:
    """ACTIVITY: the period's volume against its usual — « Heavy volume · N× the usual » from 1.5×, « Thin volume · N×
    the usual » to 0.5×, else « Usual volume »."""
    x = _at(f, "volume_x", window)
    if x is None:
        return said(NOT_AVAILABLE, NA)
    if x >= _d(HEAVY):
        return said(f"Heavy volume · {times(x)} the usual", HOT)
    if x <= _d(THIN):
        return said(f"Thin volume · {times(x)} the usual", HOT)
    return said("Usual volume", USUAL)


def positioning(f: dict, window: str) -> dict:
    """POSITIONING CHANGE: open contracts moving 2 % or more on the period, with the price's direction — « Positions
    opening / closing into the rise / drop »; never « longs » or « shorts » (open interest does not say who). Else
    « Positioning steady »."""
    oi, px = _at(f, "oi_change", window), _at(f, "price_change", window)
    if oi is None:
        return said(NOT_AVAILABLE, NA)
    if abs(oi) < OI_MOVE:
        return said("Positioning steady", USUAL)
    into = "" if px is None or px == 0 else " into the rise" if px > 0 else " into the drop"
    return said(("Positions opening" if oi > 0 else "Positions closing") + into, HOT)


def spot_floor():
    """THE SPOT VOLUME UNDER WHICH A SPOT SHARE READS NOTHING, in dollars: `SPOT_FLOOR`'s (metrics mandate §0quater.5)."""
    from .columns import number
    return number(SPOT_FLOOR["v"][0])


def pressure(f: dict, window: str, *, spot=None, spot_volume=None) -> dict:
    """SPOT / PERPS PRESSURE (Binance): each CVD's share of its own volume, both 2 % or more — « Spot buying, perps
    selling », the inverse, « Buying on both », « Selling on both »; else « No clear pressure ». Under the spot floor
    (`SPOT_FLOOR`, $1M of spot volume on the period) or its volume not read, the spot share means nothing: not
    evaluated. `spot`, `spot_volume`: the browser's read, when the facts pass has none."""
    s = _d(spot) if spot is not None else _at(f, "spot_cvd_pct", window)
    vs = _d(spot_volume) if spot is not None else _at(f, "volume_spot", window)
    p = _at(f, "cvd_perps_pct", window)
    if s is None or p is None or vs is None or vs < spot_floor():
        return said(NOT_AVAILABLE, NA)
    if abs(s) < PRESSURE or abs(p) < PRESSURE:
        return said("No clear pressure", USUAL)
    if (s > 0) == (p > 0):
        return said("Buying on both" if s > 0 else "Selling on both", HOT)
    return said("Spot buying, perps selling" if s > 0 else "Spot selling, perps buying", HOT)


def volatility(f: dict) -> dict:
    """VOLATILITY: the day's range against its 90 days — « Volatility expanding » from 1.5×, « Volatility compressed »
    to 0.7×, else « Usual volatility »."""
    x = _at(f, "volatility_x", "90d")
    if x is None:
        return said(NOT_AVAILABLE, NA)
    if x >= _d(EXPANDING):
        return said("Volatility expanding", HOT)
    if x <= _d(COMPRESSED):
        return said("Volatility compressed", HOT)
    return said("Usual volatility", USUAL)


def book(f: dict, imbalance=None) -> dict:
    """BOOK & FUNDING: the book's imbalance within ±5 % in words, and who pays the funding — no comparison to any
    baseline (none applicable yet, HIP-3 markets included), so never notable. `imbalance`: the browser's read, in %."""
    parts = []
    im, fr = _d(imbalance), _d(f.get("funding"))
    if im is not None:
        parts.append("More bids than asks" if im > 0 else "More asks than bids" if im < 0 else "Bids and asks even")
    if fr is not None:
        parts.append("Longs pay" if fr > 0 else "Shorts pay" if fr < 0 else "Neither side pays")
    if not parts:
        return said(NOT_AVAILABLE, NA)
    return said(" · ".join([parts[0], *(p[0].lower() + p[1:] for p in parts[1:])]), USUAL)


def interpret(f: dict, window: str) -> list:
    """`[(id, question, interpretation)]` in the fixed order, at `window` for the period-bound questions; Spot / perps
    pressure unless the asset is known not to be « Crypto » (`has_pressure`)."""
    got = {"price": price(f), "activity": activity(f, window), "positioning": positioning(f, window),
           "pressure": pressure(f, window), "volatility": volatility(f), "book": book(f)}
    return [(q, name, got[q]) for q, name in QUESTIONS if q != "pressure" or has_pressure(f)]


def has_pressure(f: dict) -> bool:
    """SPOT / PERPS PRESSURE IS BINANCE'S, A CRYPTO'S: asked for a « Crypto » and for an asset whose type is not read (a
    late capture's) — unknown is not absent: its row stays, « Not available »."""
    return f.get("type") in ("Crypto", None)
