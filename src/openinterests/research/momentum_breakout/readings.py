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
