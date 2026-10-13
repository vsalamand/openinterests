"""THE COMPARABLE DEFINITION (swing product mandate, lot 5, Annexe B), a library only — nothing reads it
in the product. Never two raw CVDs side by side: one unit per venue, one volume per venue.

Per closed UTC candle and per venue: delta = taker buy − taker sell, in base units, divided by the
candle's volume — between −1 and +1 — with its source, its period, its close instant, its dollar
volume and its gaps. For an asset on several spots, the spot reading is the sum of the venues' deltas
weighted by their dollar volumes, NAMED AS SUCH, and each venue stays readable alone. The perps read
the same way from Binance USDⓈ-M klines, at the same close instant. The open interest beside them is
Hyperliquid's, from the seven-day capture; a period it does not cover is said, never zero.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from openinterests.research.spot import lists, store

NAMES = {"binance-usdm": "Binance USDⓈ-M", "coinbase-candles": "Coinbase candles",
         **{v: n for v, (n, _) in lists.VENUES.items()}}
WEIGHTED = "Spot, volume-weighted sum of {}"
NO_SIDE = "no taker side in these candles"
NO_OI = "no comparable open interest for this period (Hyperliquid captures are kept seven days)"


def venue_delta(m: dict) -> dict:
    """One venue's normalized taker delta for one closed candle (a store measure)."""
    out = {"source": f"{NAMES[m['venue']]} {m['market']}", "venue": m["venue"], "period": m["period"],
           "close_ms": m["close_ms"], "volume_usd": None, "delta": None, "why": None}
    try:
        out["volume_usd"] = None if m.get("quote_volume") is None else Decimal(m["quote_volume"])
        if m.get("taker_buy") is None or m.get("taker_sell") is None:
            out["why"] = NO_SIDE
            return out
        buy, sell = Decimal(m["taker_buy"]), Decimal(m["taker_sell"])
    except (InvalidOperation, TypeError):
        out["why"] = "unreadable measure"
        return out
    if buy + sell <= 0:
        out["why"] = "no volume in this candle"
        return out
    out["delta"] = (buy - sell) / (buy + sell)
    return out


def perps_delta(row: list, period: str, symbol: str) -> dict:
    """The same reading for a Binance USDⓈ-M kline row (twelve fields: volume at 5, quote volume at 7,
    taker buy base at 9), closed at open + period like every spot measure."""
    volume, buy = Decimal(row[5]), Decimal(row[9])
    return venue_delta(store.measure("binance-usdm", symbol, period, int(row[0]), volume=str(volume),
                                     quote_volume=row[7], taker_buy=str(buy), taker_sell=str(volume - buy)))


def at(root, venue: str, market: str, period: str, close_ms: int) -> dict:
    """A venue's reading of one candle from the store: its delta, or why there is none — a gap is
    said as recorded, a candle never collected is said as such; neither is filled."""
    open_ms = close_ms - store.PERIODS[period]
    measures, gaps = store.read(root, venue, period, market)
    if open_ms in measures:
        return venue_delta(measures[open_ms])
    hole = next((g for g in gaps if g["gap_from_ms"] <= open_ms < g["gap_to_ms"]), None)
    why = f"gap: {hole['why']}" if hole else "not collected"
    return {"source": f"{NAMES[venue]} {market}", "venue": venue, "period": period, "close_ms": close_ms,
            "volume_usd": None, "delta": None, "why": why}


def weighted(readings: list) -> dict:
    """The volume-weighted sum of the venues that have a delta, named with them; None when none has."""
    usable = [r for r in readings if r["delta"] is not None and r["volume_usd"]]
    name = WEIGHTED.format(" and ".join(r["source"] for r in usable) or "no venue")
    if not usable:
        return {"name": name, "delta": None, "volume_usd": None, "why": "no spot venue has a delta"}
    total = sum(r["volume_usd"] for r in usable)
    return {"name": name, "delta": sum(r["delta"] * r["volume_usd"] for r in usable) / total,
            "volume_usd": total, "why": None}


def spot(root, coin: str, period: str, close_ms: int) -> dict:
    """The spot reading of a Hyperliquid contract for one closed candle: each venue alone, and their
    volume-weighted sum; « not covered by Binance/Coinbase » when no list maps it."""
    found = lists.sources(coin)
    if not found:
        return {"coin": coin, "close_ms": close_ms, "coverage": lists.NOT_COVERED, "venues": [], "weighted": None}
    venues = [at(root, v, pair, period, close_ms) for v, (pair, _) in found.items()]
    return {"coin": coin, "close_ms": close_ms, "coverage": lists.coverage(coin), "venues": venues,
            "weighted": weighted(venues)}


def open_interest(capture_root, coin: str, open_ms: int, close_ms: int) -> dict:
    """Hyperliquid's open interest at the candle's open and close, from the captures admitted within
    ±10 minutes of each; a period without both is said, never zero."""
    from openinterests.research.momentum_breakout import capture
    first = capture.open_interest_at(capture_root, coin, open_ms)
    last = capture.open_interest_at(capture_root, coin, close_ms)
    if first is None or last is None:
        return {"open": None, "close": None, "change": None, "why": NO_OI}
    return {"open": first[0], "close": last[0], "change": last[0] - first[0], "why": None}
