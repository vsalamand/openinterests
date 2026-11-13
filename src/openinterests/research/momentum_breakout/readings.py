"""THE STANDARD READINGS (Trade Ideas mandate, `docs/machine/IDEAS-MANDATE.md` §2, §3): a reading is a named
combination of Data's measures — one definition, read by the Markets column that ranks it, by Data's « Readings » block
and by a strategy's condition (`strategies` element `m.reading`). The names are the desks' standard terms; they are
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


def family_of(c: dict) -> str:
    """THE DATA FAMILY A CONDITION READS (Vincent, 2026-11-13: « Conditions : ce qui doit être vrai, regroupé selon les
    familles de Data »): a reading's own, a level's Price, a measure's — the family Data shows it under."""
    if c["element"] == "m.reading":
        return READINGS[c["params"]["reading"]][0]
    if c["element"] == "m.level":
        return "price"
    m = c["params"]["metric"]
    return next((f for f, ms in MEASURES.items() if m in ms), "price")


def family_name(fid: str) -> str:
    from .metrics import FAMILIES
    return next((f["name"] for f in FAMILIES if f["id"] == fid), fid.capitalize())


def by_family(conditions) -> list:
    """`[(family name, [conditions])]` in Data's order — its families, Price last (the asset page's Data, UX-I2)."""
    from .metrics import FAMILIES
    order = [f["id"] for f in sorted(FAMILIES, key=lambda x: x["id"] == "price")]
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
