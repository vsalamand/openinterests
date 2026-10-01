"""RULES v3 — THE 4H PIVOT BREAKOUT IN A DAILY CONTEXT, pure.

Momentum Breakout Swing, rules v3 (Vincent, 2026-10-01;
`docs/machine/MOMENTUM-RULES-V3.md` is the contract). One detection after
each 4-hour close judges every liquid perpetual in this order, and names
the FIRST criterion an instrument fails:

    liquidity · Daily data · Daily context (50 EMA · RSI · ADX · 7-day
    outperformance) · 4h data · confirmed pivot · close above the pivot ·
    24 h cap · 7-day cap · cleanliness · open interest · funding ·
    4h volume

The Daily context comes from the last Daily candle CLOSED before the 4h
signal candle opened; it describes the regime, not the move. The level is
the most recent confirmed 4h pivot high, known before the signal candle
opened; the costly 15-minute reads of the volume come last.

Rules v2 criteria NOT kept: the close above the 20-day high, the lower
bounds of the 24 h (8 %) and 7-day (15 %) changes, the 24 h
outperformance, and the Daily breakout candle's volume and cleanliness
(replaced by the 4h candle's). Kept as in v2: liquidity, the 50 EMA, RSI
and ADX bands, the 7-day outperformance, open interest rising over 72 h,
the funding thresholds, the upper bounds of the changes.

Nothing here reads a file or the network.
"""
from __future__ import annotations

from decimal import Decimal

from . import indicators, volume
from .scan import (ADX_FLOOR, BODY_MIN, CHANGE_24H, CHANGE_7D, FUNDING_EXTREME,
                   FUNDING_LIMIT, LIQUIDITY_FLOOR, RSI_BAND, WICK_MAX)

D = Decimal
RULES_VERSION = 3
FOUR_HOURS_MS = 14_400_000
FIFTEEN_MS = 900_000
DAY_MS = 86_400_000
#: A PIVOT HIGH: a 4h candle whose high is strictly above the two candles
#: before it and the two after; confirmed at the close of the second after.
PIVOT_SIDE = 2
#: The 24 h and 7-day changes on 4h candles: 6 and 42 candles back.
BACK_24H, BACK_7D = 6, 42
#: The 4h candles a detection reads: 30 days, for the 7-day change and a pivot.
HISTORY_CANDLES = 180
#: The breakout candle's quote volume against the 20 previous 4h candles.
VOLUME_PREVIOUS = 20
PLANS_PER_DETECTION = 6
#: THE IMMEDIATE ENTRY'S CONVENTION (not an optimum): approvable up to the
#: lower of the plan price + 0.5 R and the price at which the stop would lie
#: 10 % away.
HALF_R = D("0.5")
MAX_STOP_DISTANCE = D("0.10")
LEVEL_KIND = "confirmed 4h pivot high"


# -- the Daily context ----------------------------------------------------------------

def daily_context(candles: list) -> dict:
    """The Daily values the context reads, from CLOSED Daily candles (the
    last one is the context's day); `indicators.TooShort` when too short."""
    candles = candles[-indicators.WINDOW:]
    indicators._need(candles, indicators.MIN_CANDLES, "Daily history")
    return {"day_ms": candles[-1]["t"], "close": candles[-1]["c"],
            "ema_50": indicators.ema_last(candles, 50),
            "rsi_14": indicators.rsi_last(candles, 14),
            "adx_14": indicators.adx_last(candles, 14),
            "change_7d": indicators.change(candles, 7)}


def outperformance_7d(coin: str, ctx: dict, comparators: dict) -> dict:
    """{comparator: gap over seven days} for each comparator beaten."""
    out = {}
    for name in indicators.comparators(coin):
        theirs = comparators.get(name)
        if theirs is not None and ctx["change_7d"] > theirs:
            out[name] = ctx["change_7d"] - theirs
    return out


def context_reason(coin: str, ctx: dict, comparators: dict) -> "str | None":
    """The first Daily context criterion failed, or None."""
    if not ctx["close"] > ctx["ema_50"]:
        return "below the 50 EMA"
    if not RSI_BAND[0] <= ctx["rsi_14"] <= RSI_BAND[1]:
        return "RSI out of band"
    if not ctx["adx_14"] > ADX_FLOOR:
        return "ADX ≤ 22"
    if not any(c in comparators for c in indicators.comparators(coin)):
        return "comparator candle not served"
    if not outperformance_7d(coin, ctx, comparators):
        return "no 7-day outperformance"
    return None


# -- the 4h signal ----------------------------------------------------------------------

def pivot_level(candles: list) -> "tuple | None":
    """(level, pivot candle opening) of the most recent pivot high confirmed
    before the LAST candle opened, if no close has gone above it since its
    confirmation; None otherwise. `candles` are closed 4h candles, oldest
    first, contiguous; the last is the candle judged."""
    last = len(candles) - 1
    for p in range(last - PIVOT_SIDE - 1, PIVOT_SIDE - 1, -1):
        high = candles[p]["h"]
        around = candles[p - PIVOT_SIDE:p] + candles[p + 1:p + PIVOT_SIDE + 1]
        if all(high > k["h"] for k in around):
            unbroken = all(k["c"] <= high for k in candles[p + PIVOT_SIDE + 1:last])
            return (high, candles[p]["t"]) if unbroken else None
    return None


def signal_facts(candles: list) -> dict:
    """What the signal reads on the last 4h candle; `indicators.TooShort`
    when the history is too short for the 7-day change."""
    indicators._need(candles, BACK_7D + 1, "4h history")
    k = candles[-1]
    pivot = pivot_level(candles)
    clean = indicators.cleanliness(k)
    return {"candle_ms": k["t"], "open": k["o"], "high": k["h"], "low": k["l"],
            "close": k["c"],
            "level": None if pivot is None else pivot[0],
            "pivot_ms": None if pivot is None else pivot[1],
            "change_24h": indicators.change(candles, BACK_24H),
            "change_7d": indicators.change(candles, BACK_7D),
            "body": None if clean is None else clean[0],
            "upper_wick": None if clean is None else clean[1]}


def signal_reason(inst: dict) -> "str | None":
    """Every criterion after the Daily context but the 4h volume, in order.
    `inst`: `signal` (signal_facts), `oi_now`, `oi_d3`, `funding`."""
    s = inst["signal"]
    if s["level"] is None:
        return "no confirmed 4h pivot high"
    if not s["close"] > s["level"]:
        return "no 4h close above the pivot"
    if s["change_24h"] > CHANGE_24H[1]:
        return "24 h change above 30 %"
    if s["change_7d"] > CHANGE_7D[1]:
        return "7-day change above 60 %"
    if s["body"] is None or s["body"] < BODY_MIN or s["upper_wick"] > WICK_MAX:
        return "breakout not clean"
    if inst["oi_d3"] is None:
        return "Hyperliquid open-interest history missing"
    if not inst["oi_now"] > inst["oi_d3"]:
        return "open interest not rising"
    f = inst["funding"]
    if f is None:
        return "funding unknown"
    if f >= FUNDING_EXTREME:
        return "funding extreme"
    if f >= FUNDING_LIMIT:
        return "funding above threshold"
    return None


def liquid(day_notional: Decimal) -> bool:
    return day_notional > LIQUIDITY_FLOOR


# -- the 4h quote volume, bounded exactly from 15-minute candles ---------------------

def _places(values) -> int:
    return max((-v.as_tuple().exponent for v in values), default=0)


def window_bounds(fifteen: list, *, v_4h: Decimal) -> tuple:
    """Σ v × low ≤ quote volume ≤ Σ v × high over one 4h candle's sixteen
    15-minute candles; `volume.Incomplete` unless their base volumes add up
    to the 4h candle's — at the precision they are served with (Hyperliquid
    serves some 4h volumes with float noise, 2112755.6000000001 for
    2112755.60: 161 of 168 equal exactly, the other 7 by that noise only,
    eight contracts, 2026-10-01)."""
    if len(fifteen) != FOUR_HOURS_MS // FIFTEEN_MS:
        raise volume.Incomplete(f"{len(fifteen)} fifteen-minute candles in a 4h candle")
    total = sum((k["v"] for k in fifteen), D(0))
    places = _places([k["v"] for k in fifteen])
    if v_4h.quantize(D(10) ** -places) != total:
        raise volume.Incomplete(f"fifteen-minute volume {total} ≠ 4h volume {v_4h}")
    return (sum((k["v"] * k["l"] for k in fifteen), D(0)),
            sum((k["v"] * k["h"] for k in fifteen), D(0)))


def volume_ratio(candles_4h: list, fifteen: list) -> "tuple | None":
    """Bounds of the last 4h candle's quote volume over the average of the
    20 before it. `candles_4h` ends with the signal candle and holds at
    least 21; `fifteen` covers their span. `volume.Incomplete` when a
    window does not add up."""
    if len(candles_4h) < VOLUME_PREVIOUS + 1:
        raise volume.Incomplete("fewer than 21 4h candles")
    bounds = []
    for k in candles_4h[-VOLUME_PREVIOUS - 1:]:
        part = [x for x in fifteen if k["t"] <= x["t"] < k["t"] + FOUR_HOURS_MS]
        bounds.append(window_bounds(part, v_4h=k["v"]))
    return volume.ratio_bounds(bounds[-1], bounds[:-1])


# -- ranking and the immediate entry's bound -------------------------------------------

def rank(signals: list) -> list:
    """More than six signals at one close (rare): the six with the highest
    lower volume bound, then the largest 24 h notional, then the symbol."""
    ordered = sorted(signals, key=lambda c: (-c["volume_bounds"][0], -c["day_notional"],
                                             c["coin"]))
    for i, c in enumerate(ordered):
        c["rank"] = i + 1
        c["state"] = "plan" if i < PLANS_PER_DETECTION else "candidate"
    return ordered


def max_price(entry: Decimal, stop: Decimal) -> tuple:
    """(the highest price at which the immediate entry stays valid, which
    bound gave it): the lower of entry + 0.5 R and stop ÷ 0.90."""
    by_r = entry + HALF_R * (entry - stop)
    by_stop = stop / (1 - MAX_STOP_DISTANCE)
    return (by_r, "plan price + 0.5 R") if by_r <= by_stop else (by_stop, "10 % stop limit")
