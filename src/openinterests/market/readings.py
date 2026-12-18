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
         "Long unwinding": "Price ↓ · OI ↓", "Spot bid": "Spot + · Perps −",
         "Spot offer": "Spot − · Perps +", "Volume spike": "Volume × ≥ 2"}
#: THE PERIODS A READING IS READ AT: the columns' timeframes
WINDOWS = ("1h", "4h", "24h", "7d")


#: EVERY MEASURE OF DATA A CONDITION READS (Vincent's GO, UX-I2: « Context et Setup doivent reprendre les familles,
#: mesures et lectures de Data »), by Data's family; the units a period does not change read their own
MEASURES = {"activity": ("volume_usd", "volume_spot", "volume_x", "volume_change", "spot_volume_change", "oi"),
            "price": ("price_change", "rsi", "adx"),
            "positioning": ("oi_change", "funding"),
            "flows": ("spot_cvd", "spot_cvd_pct", "cvd_perps", "cvd_perps_pct"),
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
               "spot_cvd": "pressure", "spot_cvd_pct": "pressure", "cvd_perps": "pressure", "cvd_perps_pct": "pressure",
               "volume_spot": "pressure",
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
    from openinterests.app import columns
    if metric in FIXED:
        return FIXED[metric]
    if metric in ("rsi", "adx"):
        return columns.CANDLE_WORD.get(window, window)
    return window


def measure(row: dict, metric: str, window: str):
    """A measure of Data on a market's row at the period `window` — one reading for the judge, the card and the
    Builder; None when not read."""
    from openinterests.app import columns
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
    from openinterests.app import columns
    _family, metric, _order, conditions = READINGS[name]
    spec = {"metric": metric, "window": window, "where": [dict(c, window=window) for c in conditions]}
    return columns.status(f, spec, shown=False)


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
#: PRICE'S TREND (framing 61, « Règles de lecture tranchées après recherche »; StockCharts after Wilder): the ADX says a
#: trend from 25, +DI against −DI its direction; the close beyond the EMA 20 by half an ATR 14 filters the whipsaws
TREND_ADX, ATR_BUFFER = 20, "0.5"
#: STRETCHED: the close beyond the EMA 20 by two ATR or more — a Keltner channel's outer band (EMA 20 ± 2 ATR, Keltner
#: after Raschke, StockCharts' ChartSchool). Vincent on BTC, 2026-11-13: « on est limite en fin de downtrend » — the data
#: cannot say an end, it can say a move stretched far from its average and oversold
STRETCH_ATR = 2
#: Wilder's RSI extremes
OVERBOUGHT, OVERSOLD = 70, 30
#: Activity: the period's volume against its usual (`metrics.REGISTRY["volume_x"]`) — notable from 2× (StockCharts, RVOL:
#: « above 2 » sought); thin to 0.5×, said in grey (an inference, never notable)
HEAVY, THIN = "2", "0.5"
#: FUNDING, ONE RULE FOR EVERY MARKET (lot 2, third review): who pays and the rate a year; NOTABLE WHEN THE %/h SHOWN
#: (four decimals, as Markets and Data's detail write it) IS AT LEAST 0.0038 — 0.00375 %/h, the source's « above 0.03%
#: per 8h » (RECHERCHE-LECTURES.md, spark.money; its « roughly 40% annualized » is its own arithmetic: 0.03 × 3 × 365 =
#: 32.85 %), rounds half to even to 0.0038 (seventh review) —, three times Hyperliquid's base; main perps and HIP-3
FUNDING_HOT_RATE = "0.0000375"
#: Positioning: the open contracts' change on the period, in %
OI_MOVE = 2
#: Spot / perps pressure: each CVD's share of its own volume, in %
PRESSURE = 2
#: Volatility: the day's range against its 90 days (Data's existing line)
EXPANDING, COMPRESSED = "1.5", "0.7"
#: RSI's units, longest first: the longest that crosses an extreme is said, in words
#: (lot 2, second review: only the units Price's line speaks of — a weekly RSI of the last closed week can be six days old;
#: 1W and 1h stay in the detail)
RSI_UNITS = (("1D", "1D"), ("4h", "4H"))
#: THE WARNING BEHIND POSITIONING'S ⓘ: what open interest does not say
POSITIONING_WARNING = ("Open interest counts open contracts. Every contract has a buyer and a seller: it does not say "
                       "who opens or closes them.")


def _d(x):
    from decimal import Decimal
    return None if x is None else Decimal(str(x))


#: THE MEASURES JUDGED AS SHOWN (lot 2, fifth review, « one rule for every threshold »): the figure the trader reads —
#: `columns.shown`, Markets' rounding and Data's detail's —; prices (a close, an ATR) compared as read
AS_SHOWN = ("rsi", "adx", "di_plus", "di_minus", "volume_x", "oi_change", "price_change", "spot_cvd_pct", "cvd_perps_pct",
            "volume_spot", "volatility_x")


def _shown(metric: str, x):
    from openinterests.market.figures import as_shown
    if metric == "spot_volume_x":                     # the spot's ratio written as the perps' (framing 88, C13)
        metric = "volume_x"
    return as_shown(metric, x) if metric in AS_SHOWN else _d(x)


def _at(f: dict, metric: str, unit: str):
    return _shown(metric, (f.get(metric) or {}).get(unit))


def said(words: str, tone: str, line2: str = "", *, read: "bool | None" = None) -> dict:
    """A question's interpretation: its words, their tone, Price's second line; `read`, whether every field its rule
    names was read — by default, whether it is available (Price says « 4H not available » and is not read whole)."""
    return {"words": words, "tone": tone, "line2": line2, "read": tone != NA if read is None else read}


def times(x) -> str:
    """« 2.1× », « 21.4× », « 286× »: the multiple SAID AS MARKETS AND THE DETAIL SAY IT (`columns.value_text`, one decimal
    under 100×; lot 2 review: « 21× » beside Markets' « 21.4× » was one object, two figures); « <0.1× » under it."""
    from openinterests.market.figures import ratio_text
    x = _d(x)
    return "<0.1×" if x < _d("0.05") else ratio_text(x)


def trend(f: dict, unit: str) -> "str | None":
    """THE TREND ON ONE UNIT (« 1D » or « 4h »), the same rule on each: « up » iff close > EMA 20 > EMA 50, +DI > −DI,
    ADX 14 ≥ 20 (Wilder: under 20, no trend; the ADX lags — BTC down 9 % in a week read « no trend » at 23.4 against a
    threshold of 25, Vincent 2026-11-13) and the close at least half an ATR 14 above the EMA 20; « down » the mirror; else
    « none ». None when an
    input is not read — never guessed."""
    lv, tag = f.get("levels") or {}, "1D" if unit == "1D" else "4H"
    c, e20, e50 = _at(f, "close", unit), _d(lv.get(f"EMA 20 · {tag}")), _d(lv.get(f"EMA 50 · {tag}"))
    plus, minus, adx, atr = (_at(f, m, unit) for m in ("di_plus", "di_minus", "adx", "atr"))
    if None in (c, e20, e50, plus, minus, adx, atr):
        return None
    pad = atr * _d(ATR_BUFFER)
    if c > e20 > e50 and plus > minus and adx >= TREND_ADX and c >= e20 + pad:
        return "up"
    if c < e20 < e50 and minus > plus and adx >= TREND_ADX and c <= e20 - pad:
        return "down"
    return "none"


#: THE WORDS OF THE TWO UNITS (framing 61): the Daily's direction first, then 4H's — A TREND, NEVER A RECENT MOVE (lot 2,
#: third review: « falling on 4H » sat under a 4h tile of +1.7 %); « NO CONFIRMED TREND » (second review): the four
#: conditions do not all hold — never « no clear trend » beside an ADX ≥ 25 the detail shows
_TREND = {"up": "Uptrend", "down": "Downtrend", "none": "No confirmed trend"}
_4H = {"up": "4H uptrend", "down": "4H downtrend", "none": "no confirmed 4H trend"}


def price(f: dict) -> dict:
    """PRICE, ONE LINE, TWO UNITS (framing 61, « Règles de lecture tranchées après recherche »; Elder: the higher unit
    gives the direction, the lower the current trend): the Daily's trend and 4H's, `trend`'s rule on each — « Downtrend ·
    1D and 4H » when they agree, else « Uptrend 1D · 4H downtrend », « No confirmed trend 1D · 4H downtrend »,
    « Downtrend 1D · no confirmed 4H trend »; a unit not read — « … · 4H not available ». Line 2: the SMA 200 against
    the Daily's close, only when it contradicts its direction; the RSI's extreme on 1D or 4H. NOTABLE when a unit
    trends or line 2 says something (third review: never « Nothing unusual » above « daily overbought »)."""
    day, four = trend(f, "1D"), trend(f, "4h")
    if day is None and four is None:
        return said(NOT_AVAILABLE, NA)
    if day is None:
        words = f"1D not available · {_4H[four]}"
    elif four is None:
        words = f"{_TREND[day]} 1D · 4H not available"
    elif day == four:
        words = f"{_TREND[day]} · 1D and 4H"
    else:
        words = f"{_TREND[day]} 1D · {_4H[four]}"
    more = []
    sma = _d((f.get("levels") or {}).get("SMA 200 · 1D"))
    #: THE DAILY'S OWN CLOSE, the one its direction reads (lot 2, second review)
    now = _at(f, "close", "1D")
    if sma is not None and now is not None and day == "down" and now > sma:
        more.append("still above its 200-day")
    if sma is not None and now is not None and day == "up" and now < sma:
        more.append("still below its 200-day")
    #: THE RSI'S EXTREMES ON BOTH UNITS THE LINE SPEAKS OF, said once: « 1D and 4H oversold »
    for side, hit in (("overbought", lambda r: r >= OVERBOUGHT), ("oversold", lambda r: r <= OVERSOLD)):
        units = [word for unit, word in RSI_UNITS if _at(f, "rsi", unit) is not None and hit(_at(f, "rsi", unit))]
        if units:
            more.append(f"{' and '.join(units)} {side}")
    #: STRETCHED (Keltner's outer band): the Daily's close two ATR or more from its EMA 20, on the side of its trend
    e20, atr = _d((f.get("levels") or {}).get("EMA 20 · 1D")), _at(f, "atr", "1D")
    if None not in (now, e20, atr) and atr > 0:
        if day == "down" and now <= e20 - STRETCH_ATR * atr:
            more.append("stretched below its 20-day average")
        if day == "up" and now >= e20 + STRETCH_ATR * atr:
            more.append("stretched above its 20-day average")
    hot = "up" in (day, four) or "down" in (day, four) or bool(more)
    #: READ WHOLE ONLY WITH ITS RSI ON BOTH UNITS (Codex on a053415b: an RSI missing, its overbought/oversold never
    #: checked — « Nothing unusual » would claim it; UNKNOWN is never FLAT)
    rsi_read = all(_at(f, "rsi", unit) is not None for unit, _w in RSI_UNITS)
    return said(words, HOT if hot else USUAL, " · ".join(more), read=None not in (day, four) and rsi_read)


def activity(f: dict, window: str) -> dict:
    """ACTIVITY: the period's volume against its usual — « Heavy volume · N× the usual » from 2×, notable; « Thin
    volume · N× the usual » to 0.5×, in grey; else « Usual volume »."""
    x = _at(f, "volume_x", window)
    if x is None:
        return said(NOT_AVAILABLE, NA)
    if x >= _d(HEAVY):
        return said(f"Heavy volume · {times(x)} the usual", HOT)
    if x <= _d(THIN):
        #: UNUSUAL BY DEFINITION (fourth review): notable, it keeps « Nothing unusual » away
        return said(f"Thin volume · {times(x)} the usual", HOT)
    return said("Usual volume", USUAL)


def positioning(f: dict, window: str) -> dict:
    """POSITIONING CHANGE: open contracts moving 2 % or more on the period, as shown, with the price's direction —
    « OI rising / falling as price rises / falls » (Coinglass's own terms: « OI rising, price falling »); never « longs »
    or « shorts » (open interest does not say who). Else « Positioning steady »."""
    oi, px = _at(f, "oi_change", window), _at(f, "price_change", window)
    if oi is None:
        return said(NOT_AVAILABLE, NA)
    if abs(oi) < OI_MOVE:
        return said("Positioning steady", USUAL)
    into = "" if px is None or px == 0 else " as price rises" if px > 0 else " as price falls"
    return said(("OI rising" if oi > 0 else "OI falling") + into, HOT)


THIN_SPOT = "Spot volume too thin to read"


#: A TYPED AMOUNT'S SUFFIXES, as `app.columns.number` reads them (« 1M »)
_SUFFIX = {"K": 3, "M": 6, "B": 9}


def spot_floor():
    """THE SPOT VOLUME UNDER WHICH A SPOT SHARE READS NOTHING, in dollars: `SPOT_FLOOR`'s (metrics mandate §0quater.5).
    Read here, without the app's page modules, so that the pre-order review's map and worker judge the CVD tiles' rule
    from the decisions service's machine reads alone (design 2.1.0, AD-72); held equal to `app.columns.number` of the
    same text by a test."""
    from decimal import Decimal
    v = str(SPOT_FLOOR["v"][0]).strip()
    x = Decimal(v[:-1]).scaleb(_SUFFIX[v[-1].upper()]) if v[-1:].upper() in _SUFFIX else Decimal(v)
    #: WRITTEN AS THE PAGE'S PARSER WRITES IT (« 1000000 », never « 1E+6 »)
    return x.quantize(Decimal(1)) if x == x.to_integral_value() else x


def pressure(f: dict, window: str, *, spot=None, spot_volume=None) -> dict:
    """SPOT / PERPS PRESSURE (Binance): each CVD's share of its own volume, both 2 % or more — « Spot buying, perps
    selling », the inverse, « Buying on both », « Selling on both »; else « No clear pressure ». Under the spot floor
    (`SPOT_FLOOR`, $1M of spot volume on the period) the share means nothing — « Spot volume too thin to read », read
    and usual (third review); a share or a volume not read: « Not available ». `spot`, `spot_volume`: the browser's
    read, when the facts pass has none."""
    s = _shown("spot_cvd_pct", spot) if spot is not None else _at(f, "spot_cvd_pct", window)
    vs = _shown("volume_spot", spot_volume) if spot is not None else _at(f, "volume_spot", window)
    #: A MARKET COINBASE ALONE READS (framing 83, O74): its floor on the volume its share is of, Coinbase's
    if spot is None and vs is None and (f.get("spot_cvd_source") or {}).get(window) == "Coinbase":
        vs = _at(f, "spot_cvd_volume", window)
    p = _at(f, "cvd_perps_pct", window)
    if vs is not None and vs < spot_floor():
        #: A READING NOT MADE (fourth review): grey, and it keeps « Nothing unusual » away
        return said(THIN_SPOT, USUAL, read=False)
    if s is None or p is None or vs is None:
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


def a_year(fr) -> str:
    """« 10.5% APR », « over 1,000% APR »: an hourly rate's size a year, said EXACTLY AS THE HEADER AND THE DETAIL SAY IT
    (one decimal, « APR »; lot 2 review: « 11% a year » beside « 10.5% APR » was one object, two figures) — the sign is
    the payer's."""
    from openinterests.market.figures import pct
    #: NO CAP (fourth review): the figure exactly as `columns.pct` writes it in the header and the detail, always
    return f"{pct(abs(_d(fr)) * 24 * 365 * 100)} APR"


def book(f: dict, imbalance=None, *, coin: "str | None" = None) -> dict:
    """BOOK & FUNDING: the book's imbalance within ±5 % in words (never notable: no tested threshold), then the funding —
    ONE RULE FOR EVERY MARKET (lot 2, third and fourth reviews): who pays and its APR as the header writes it, « Longs
    pay · 10.5% APR », notable when the hourly rate is at least `FUNDING_HOT_RATE` (0.03 %/8h) either way.
    `imbalance`: the browser's read, in %; `coin` kept for the callers, the rule the same."""
    del coin
    parts, hot = [], False
    im, fr = _d(imbalance), _d(f.get("funding"))
    if im is not None:
        parts.append("More bids than asks" if im > 0 else "More asks than bids" if im < 0 else "Bids and asks even")
    if fr is not None:
        parts.append("Longs pay" if fr > 0 else "Shorts pay" if fr < 0 else "Neither side pays")
        if fr:
            parts.append(a_year(fr))
            #: AS SHOWN, the rate per hour at four decimals (sixth review), as Markets' filter judges it
            from openinterests.market.figures import as_shown
            hot = abs(as_shown("funding", fr * 100, "%/h")) >= _d(FUNDING_HOT_RATE) * 100
    if not parts:
        return said(NOT_AVAILABLE, NA)
    #: READ ONLY WHEN THE FUNDING IS (Codex on ace767f4): the book alone has no rule; a funding unread is a rule not
    #: evaluated — never « Nothing unusual » over it
    return said(" · ".join([parts[0], *(p[0].lower() + p[1:] for p in parts[1:])]), HOT if hot else USUAL,
                read=fr is not None)


# -- the Market data column's tiles (framing 88, §9 ter, C2) ---------------------------------------------------------
#: EACH TILE'S RULE, NAMED: Vol Perps `perps_activity`; Vol Spot `spot_activity`; CVD Spot and CVD Perps `pressure`
#: split, one word per market (`spot_pressure`, `perps_pressure`); OI `oi_quadrant` (C9); Funding and OB `book` split (`funding`,
#: `depth`); Volatility `volatility` (its word on `volatility_x`, never on the tile's figure — C6); RSI 14 · 1h `rsi`.
#: A new rule takes the thresholds of the existing one it extends.


def volume_word(x) -> dict:
    """A VOLUME TILE'S PILL (framing 88, C13: one reference per tile, the usual, as TradingView's RVOL): `activity`'s
    thresholds on the ratio the tile's figure says (« 17.1× usual »), in words only — « Heavy volume » from 2×, « Thin
    volume » to 0.5×, else « Usual volume »."""
    if x is None:
        return said(NOT_AVAILABLE, NA)
    if x >= _d(HEAVY):
        return said("Heavy volume", HOT)
    if x <= _d(THIN):
        return said("Thin volume", HOT)
    return said("Usual volume", USUAL)


def perps_activity(f: dict, window: str) -> dict:
    """VOL PERPS: Hyperliquid's volume against its usual (`volume_x`), `volume_word`."""
    return volume_word(_at(f, "volume_x", window))


def spot_activity(f: dict, window: str) -> dict:
    """VOL SPOT: Binance spot's volume against its usual (`spot_volume_x`, `closed_hours.volume_x` on Binance spot's
    hours, framing 88, C13), `volume_word`; never the period before."""
    return volume_word(_at(f, "spot_volume_x", window))


#: OPEN INTEREST AGAINST PRICE, COINGLASS'S FOUR READINGS (framing 88, C9, Vincent 2026-12-08: « OI falling as price
#: rises » in green while the OI fell): the word says the side — New longs and New shorts, money entering, in full
#: green and red; Short covering and Long liquidation, money leaving, in the same colours softened
QUADRANTS = {(True, True): ("New longs", "pos"), (True, False): ("Short covering", "pos soft"),
             (False, True): ("New shorts", "neg"), (False, False): ("Long liquidation", "neg soft")}


#: THE OI MOVING, NO SIDE NAMED (framing 88, C19): money entering or leaving, who it is not read
NEW_POSITIONS, POSITIONS_CLOSING = "New positions", "Positions closing"


def oi_quadrant(f: dict, window: str) -> dict:
    """THE OI TILE'S PILL: `positioning`'s threshold (`OI_MOVE`) and Coinglass's quadrant of the period's price and open
    interest (`QUADRANTS`), its colour in `side`; under 2 % « Positioning steady ». A SIDE NAMED ONLY WHEN THE PERPS'
    FLOW CARRIES IT (framing 88, C19, Vincent 2026-12-08, META xyz: « New longs » beside « Perps selling » — « soyons
    pragmatiques : il faut changer »): the OI rising, « New longs » with the price up AND CVD Perps buying, « New
    shorts » with the price down AND CVD Perps selling; falling, « Long liquidation » with the price down AND CVD Perps
    selling, « Short covering » with the price up AND CVD Perps buying; else — the price flat or unread, CVD Perps
    without a clear side or not read (`perps_pressure`, its volume under the floor among them) — « New positions » or
    « Positions closing », no side. THE BADGE NEVER NAMES A SIDE A TILE SHOWN CONTRADICTS; the flow is Binance's, the
    OI Hyperliquid's."""
    oi, px = _at(f, "oi_change", window), _at(f, "price_change", window)
    if oi is None:
        return said(NOT_AVAILABLE, NA)
    if abs(oi) < OI_MOVE:
        return said("Positioning steady", USUAL)
    ps = _pressure_of(perps_pressure(f, window))
    up = None if px is None or px == 0 else px > 0
    if up is None or ps is None or ps != (1 if up else -1):
        return said(NEW_POSITIONS if oi > 0 else POSITIONS_CLOSING, HOT)
    words, colour = QUADRANTS[(up, oi > 0)]
    return dict(said(words, HOT), side=colour)


def _pressure_of(r: dict) -> "int | None":
    """A CVD tile's pill as a side: +1 buying, −1 selling, 0 no clear pressure, None not read."""
    if not r["read"]:
        return None
    return 1 if r["words"].endswith("buying") else -1 if r["words"].endswith("selling") else 0


def combined(f: dict, window: str) -> "dict | None":
    """THE COMBINED LINE AT THE HEAD OF MARKET DATA (framing 88, C11, Vincent 2026-12-08: « la valeur d'interpréter une
    combinaison d'indicateurs »; rules: `v8c-lecture-combinee.md` §2, validated): the OI tile's quadrant (`oi_quadrant`)
    and who carries it — the CVD tiles' own pills (`perps_pressure`, `spot_pressure`), never a word against a tile —,
    whether the spot backs it (`spot_volume_x` at least 1×), the funding's hot rate for a crowded side. `{"words",
    "side"}` (« pos », « neg » or « »), or None: nothing to add, or an input not read (the price, the OI, a CVD, the
    spot under its floor)."""
    p, o = _at(f, "price_change", window), _at(f, "oi_change", window)
    ps, ss = _pressure_of(perps_pressure(f, window)), _pressure_of(spot_pressure(f, window))
    if None in (p, o, ps, ss) or p == 0 or abs(o) < OI_MOVE:
        return None
    fr = _d(f.get("funding"))
    from openinterests.market.figures import as_shown
    rate = None if fr is None else as_shown("funding", fr * 100, "%/h")
    hot = _d(FUNDING_HOT_RATE) * 100
    svx, vx = _at(f, "spot_volume_x", window), _at(f, "volume_x", window)
    backed = svx is not None and svx >= 1

    def spot(s):
        return "spot buying" if s == 1 else "spot selling" if s == -1 else "spot not following"
    words, side = None, ""
    if p > 0 and o > 0:                                         # New longs
        #: NEVER « CROWDED LONGS » WHILE THE PERPS SELL (framing 88, C19): the tile beside it says otherwise
        if rate is not None and rate >= hot and ss == -1 and ps != -1:
            words, side = "Crowded longs: funding high, spot selling", "neg"
        elif ss == 1:
            words = "Spot-backed rally" + (", perps buying too" if ps == 1 else ", perps selling" if ps == -1 else "")
            side = "pos" if backed else ""
        elif ps == 1:
            words = f"Leverage-led rally: perps buying, {spot(ss)}"
    elif p > 0:                                                 # Short covering
        if ps == 1:
            words, side = f"Short covering rally: perps buying back, {spot(ss)}", "pos" if ss == 1 and backed else ""
    elif o > 0:                                                 # New shorts
        if rate is not None and rate <= -hot and ss == 1 and ps != 1:
            words, side = "Crowded shorts: funding negative, spot buying", "pos"
        elif ss == -1:
            words = "Spot-backed drop" + (", perps selling too" if ps == -1 else ", perps buying" if ps == 1 else "")
            side = "neg" if backed else ""
        elif ps == -1:
            words = f"Leverage-led drop: perps selling, {spot(ss)}"
    elif ps == -1:                                              # Long liquidation
        words, side = f"Long liquidation sell-off: perps selling out, {spot(ss)}", "neg" if ss == -1 and backed else ""
    if words is None:
        return None
    if vx is not None and vx <= _d(THIN):
        words += ", thin volume"
    return {"words": words, "side": side}


def _one_side(share, market: str) -> dict:
    """One market's CVD share in words, on `pressure`'s threshold: « Spot buying » from 2 %, « Spot selling » to −2 %."""
    if share is None:
        return said(NOT_AVAILABLE, NA)
    if abs(share) < PRESSURE:
        return said("No clear pressure", USUAL)
    return said(f"{market} buying" if share > 0 else f"{market} selling", HOT)


def spot_pressure(f: dict, window: str, *, spot=None, spot_volume=None) -> dict:
    """CVD SPOT: `pressure`'s spot half — its share of its own volume, under the spot floor « Spot volume too thin to
    read ». `spot`, `spot_volume`: the browser's read, when the facts pass has none."""
    s = _shown("spot_cvd_pct", spot) if spot is not None else _at(f, "spot_cvd_pct", window)
    vs = _shown("volume_spot", spot_volume) if spot is not None else _at(f, "volume_spot", window)
    if spot is None and vs is None and (f.get("spot_cvd_source") or {}).get(window) == "Coinbase":
        vs = _at(f, "spot_cvd_volume", window)
    if vs is not None and vs < spot_floor():
        return said(THIN_SPOT, USUAL, read=False)
    return _one_side(None if vs is None else s, "Spot")


#: A PERPS FLOW TOO THIN TO SAY A SIDE (framing 88, C19): the spot's words for its own floor, the perps named
THIN_PERPS = "Perps volume too thin to read"


def perps_pressure(f: dict, window: str) -> dict:
    """CVD PERPS: `pressure`'s perps half — Binance USDⓈ-M's CVD share of its own volume. READ ONLY FROM THE SPOT'S
    FLOOR (framing 88, C19: `SPOT_FLOOR`, the same value, on Binance USDⓈ-M's volume of the period,
    `cvd_perps_volume`): under it « Perps volume too thin to read », not read — the OI's badge and the combined line
    name no side on it; its volume not read, « Not available »."""
    vp = _at(f, "cvd_perps_volume", window)
    if vp is not None and vp < spot_floor():
        return said(THIN_PERPS, USUAL, read=False)
    return _one_side(None if vp is None else _at(f, "cvd_perps_pct", window), "Perps")


def funding(f: dict) -> dict:
    """FUNDING: `book`'s funding half, its words and its threshold — « Longs pay · 10.5% APR »."""
    fr = _d(f.get("funding"))
    if fr is None:
        return said(NOT_AVAILABLE, NA)
    if not fr:
        return said("Neither side pays", USUAL)
    from openinterests.market.figures import as_shown
    hot = abs(as_shown("funding", fr * 100, "%/h")) >= _d(FUNDING_HOT_RATE) * 100
    return said(f"{'Longs pay' if fr > 0 else 'Shorts pay'} · {a_year(fr)}", HOT if hot else USUAL)


def depth(imbalance) -> dict:
    """OB ±5%: `book`'s depth half — the bids against the asks within 5 % of the price, never notable (no tested
    threshold). `imbalance`: the browser's read, in %."""
    im = _d(imbalance)
    if im is None:
        return said(NOT_AVAILABLE, NA)
    return said("More bids than asks" if im > 0 else "More asks than bids" if im < 0 else "Bids and asks even", USUAL)


def rsi(f: dict, unit: str = "1h", *, divergence: bool = True) -> dict:
    """RSI 14 · 1h: a regular divergence on its last two confirmed pivots (`divergence.last_regular`, the facts pass's
    `rsi_div`) — « Bullish divergence », « Bearish divergence » —, else its zone on Wilder's extremes: « Overbought » from
    70, « Oversold » to 30, else « Neutral ». `divergence` False: the zone alone."""
    div, x = _d((f.get("rsi_div") or {}).get(unit)) if divergence else None, _at(f, "rsi", unit)
    if div:
        return said("Bullish divergence" if div > 0 else "Bearish divergence", HOT)
    if x is None:
        return said(NOT_AVAILABLE, NA)
    if x >= OVERBOUGHT:
        return said("Overbought", HOT)
    if x <= OVERSOLD:
        return said("Oversold", HOT)
    return said("Neutral", USUAL)


def interpret(f: dict, window: str, *, coin: "str | None" = None, spot_market: "bool | None" = None) -> list:
    """`[(id, question, interpretation)]` in the fixed order, at `window` for the period-bound questions; Spot / perps
    pressure where it applies (`has_pressure`)."""
    got = {"price": price(f), "activity": activity(f, window), "positioning": positioning(f, window),
           "pressure": pressure(f, window), "volatility": volatility(f), "book": book(f, coin=coin)}
    return [(q, name, got[q]) for q, name in QUESTIONS if q != "pressure" or has_pressure(f, spot_market)]


def has_pressure(f: dict, spot_market: "bool | None" = None) -> bool:
    """SPOT / PERPS PRESSURE IS BINANCE'S, A CRYPTO'S WITH A SPOT MARKET THERE: no Binance spot market (`spot_market`
    False) — no question, as a HIP-3 market (third review); otherwise asked for a « Crypto » and for an asset whose type
    is not read (a late capture's) — unknown is not absent: its row stays, « Not available »."""
    return spot_market is not False and f.get("type") in ("Crypto", None)


def nothing_unusual(lines, window: str) -> "str | None":
    """THE NEUTRAL LINE (framing 61; TradingView's « Neutral »; lot 2, second review): « Nothing unusual over <period> »
    only when Price and every question that applies to the market are read whole — none « Not available », none
    partly read — and none fires its rule; None otherwise. `lines`: the period's interpretations (`interpret`)."""
    if not lines or any(r["tone"] == HOT or not r.get("read", r["tone"] != NA) for r in lines):
        return None
    return f"Nothing unusual over {window}"



# -- Markets' columns of Data's answers ------------------------------------------------------------------------------
#: THE SAME SYNTHESIS IN MARKETS (Vincent: « la même synthèse dans Markets, Data et les idées »; lot 2, fourth review):
#: a column per answer of Data's questions — its words its title, its rule the question's own thresholds, written as a
#: column's conditions so that Markets ranks and filters by them; never the named setups (`READINGS`, kept for the
#: strategies' own conditions)


def _at_least(metric: str, x) -> dict:
    return {"metric": metric, "op": "at_least", "v": [str(x)]}


def _at_most(metric: str, x) -> dict:
    return {"metric": metric, "op": "at_most", "v": [str(x)]}


#: words → (question, ranked metric, order, conditions)
ANSWERS = {
    "OI rising as price rises": ("positioning", "oi_change", "highest",
                                        (_at_least("oi_change", OI_MOVE), _sign("price_change", "above"))),
    "OI rising as price falls": ("positioning", "oi_change", "highest",
                                        (_at_least("oi_change", OI_MOVE), _sign("price_change", "below"))),
    "OI falling as price rises": ("positioning", "oi_change", "lowest",
                                        (_at_most("oi_change", -OI_MOVE), _sign("price_change", "above"))),
    "OI falling as price falls": ("positioning", "oi_change", "lowest",
                                        (_at_most("oi_change", -OI_MOVE), _sign("price_change", "below"))),
    "Spot buying, perps selling": ("pressure", "spot_cvd_pct", "highest",
                                   (_at_least("spot_cvd_pct", PRESSURE), _at_most("cvd_perps_pct", -PRESSURE), SPOT_FLOOR)),
    "Spot selling, perps buying": ("pressure", "spot_cvd_pct", "lowest",
                                   (_at_most("spot_cvd_pct", -PRESSURE), _at_least("cvd_perps_pct", PRESSURE), SPOT_FLOOR)),
    "Heavy volume": ("activity", "volume_x", "highest", (_at_least("volume_x", HEAVY),)),
}
#: WHAT AN ANSWER'S COLUMN SAYS UNDER ITS TITLE: its rule's measures
ANSWER_FACTS = {"OI rising as price rises": "OI % · up 2% and more · price up",
                "OI rising as price falls": "OI % · up 2% and more · price down",
                "OI falling as price rises": "OI % · down 2% and more · price up",
                "OI falling as price falls": "OI % · down 2% and more · price down",
                #: IN WORDS, NO VENUE (Markets M2: « jamais ≥ devant un chiffre », « sources derrière un ⓘ »)
                "Spot buying, perps selling": "Spot 2% and above · perps −2% and below",
                "Spot selling, perps buying": "Spot −2% and below · perps 2% and above",
                "Heavy volume": "Rel. volume · 2× and above"}
#: A SAVED COLUMN OF A NAMED SETUP opens as the answer that says it (Markets' views kept, fourth review)
FORMER = {"Long build-up": "OI rising as price rises", "Short build-up": "OI rising as price falls",
          "Short covering": "OI falling as price rises", "Long unwinding": "OI falling as price falls",
          "Spot bid": "Spot buying, perps selling", "Spot offer": "Spot selling, perps buying",
          "Volume spike": "Heavy volume"}


def answer_column(words: str) -> dict:
    """The answer as a column of Markets: its ranked metric, its order, its conditions (each a fresh dict)."""
    _q, metric, order, conditions = ANSWERS[words]
    return {"metric": metric, "order": order, "where": [dict(c, v=list(c["v"])) for c in conditions]}
