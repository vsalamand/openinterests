"""RULES v3 — AN ANTICIPATED ENTRY ON A CONFIRMED 4H STRUCTURE, pure.

Momentum Breakout Swing, rules v3 (Vincent, 2026-10-01, revised 2026-10-02;
`docs/machine/MOMENTUM-RULES-V3.md` is the contract). The plan no longer
waits for a 4h close above a pivot: the Daily context qualifies the
instrument, and a structure ALREADY CONFIRMED gives, before the move, a
conditional entry and its invalidation.

THE STRUCTURE, on closed 4h candles (a pivot is a candle whose high, or
low, is strictly beyond the two candles before and the two after; it is
confirmed once the second candle after it has closed):

    A  the most recent confirmed pivot low before B — where the leg started;
    B  the most recent confirmed pivot high, with no 4h close above it
       between its confirmation and the detection — THE ENTRY LEVEL: a
       conditional buy above it. The plan is sent BEFORE any 4h close above
       B and needs none: « never closed above » is B's history before the
       plan, not a condition on what follows;
    C  the most recent confirmed pivot low after B, higher than A (a higher
       low), with no 4h close below it since its confirmation — THE
       INVALIDATION: the stop lies one price step under it.

The last close lies between C and B: the move has not happened yet. Every
point is known at the detection; nothing is read from a candle to come.
One structure is (contract, B, C): it gives one plan, whatever the number of
detections that see it; a contract may hold several plans for distinct
structures.

Judged in this order, the first failure named:

    liquidity · Daily data · Daily context (50 EMA · RSI · ADX · 7-day
    outperformance) · 4h data · confirmed structure · 24 h cap · 7-day cap ·
    open interest · funding

Rules v2 and first-v3 criteria NOT kept: the close above the 20-day high
or above the pivot, the lower bounds of the 24 h (8 %) and 7-day (15 %)
changes, the 24 h outperformance, and the breakout candle's volume and
cleanliness — a candle that does not exist yet when the plan is sent.

Nothing here reads a file or the network.
"""
from __future__ import annotations

from decimal import Decimal

from . import indicators
from .scan import (ADX_FLOOR, CHANGE_24H, CHANGE_7D, FUNDING_EXTREME, FUNDING_LIMIT,
                   LIQUIDITY_FLOOR, RSI_BAND)

D = Decimal
RULES_VERSION = 3
FOUR_HOURS_MS = 14_400_000
DAY_MS = 86_400_000
PIVOT_SIDE = 2
#: The 24 h and 7-day changes on 4h candles: 6 and 42 candles back.
BACK_24H, BACK_7D = 6, 42
#: The 4h candles a detection reads: 30 days, for the 7-day change and the structure.
HISTORY_CANDLES = 180
#: NO CAP ON PLANS PER DETECTION (Vincent, 2026-10-08): every eligible structure is a plan;
#: the rank stays — the listing order. Rules up to 2026-10-08 issued six at most.
FORMER_PLANS_PER_DETECTION = 6
#: THE ENTRY ZONE'S CONVENTION (not an optimum): from the entry level up to
#: the lower of entry + 0.5 R and the price at which the stop would lie 10 %
#: away.
HALF_R = D("0.5")
MAX_STOP_DISTANCE = D("0.10")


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


def liquid(day_notional: Decimal) -> bool:
    return day_notional > LIQUIDITY_FLOOR


# -- the 4h structure ---------------------------------------------------------------------

def _pivots(candles: list, last: int) -> list:
    """Confirmed pivots (index, price, 'H' | 'L'), confirmed by candle `last`
    at the latest."""
    out = []
    for p in range(PIVOT_SIDE, last - PIVOT_SIDE + 1):
        around = candles[p - PIVOT_SIDE:p] + candles[p + 1:p + PIVOT_SIDE + 1]
        if all(candles[p]["h"] > k["h"] for k in around):
            out.append((p, candles[p]["h"], "H"))
        if all(candles[p]["l"] < k["l"] for k in around):
            out.append((p, candles[p]["l"], "L"))
    return out


def structure(candles: list, step: int = FOUR_HOURS_MS) -> "dict | None":
    """A, B, C of the module's docstring from closed 4h candles (the last is
    the latest closed), or None when the structure is not confirmed. ANY UNIT
    (timeframe mandate §6, 2026-10-17): the rule reads candles, never hours —
    `step`, the duration of one, only dates the confirmation, two candles
    after C: two days on Daily, two hours on 1h."""
    last = len(candles) - 1
    piv = _pivots(candles, last)
    highs = [p for p in piv if p[2] == "H"]
    if not highs:
        return None
    b = highs[-1]
    if any(k["c"] > b[1] for k in candles[b[0] + PIVOT_SIDE + 1:]):
        return None                                     # B already broken
    after = [p for p in piv if p[2] == "L" and p[0] > b[0]]
    before = [p for p in piv if p[2] == "L" and p[0] < b[0]]
    if not after or not before:
        return None
    c, a = after[-1], before[-1]
    if not c[1] > a[1]:
        return None                                     # no higher low
    if any(k["c"] < c[1] for k in candles[c[0] + PIVOT_SIDE + 1:]):
        return None                                     # C already broken
    close = candles[-1]["c"]
    if not c[1] < close < b[1]:
        return None
    t = lambda i: candles[i]["t"]
    return {"entry": b[1], "entry_at": t(b[0]), "low": c[1], "low_at": t(c[0]),
            "origin": a[1], "origin_at": t(a[0]),
            "confirmed_at": t(c[0] + PIVOT_SIDE) + step}


def structure_facts(candles: list) -> dict:
    """What the plan reads on the closed 4h candles; `indicators.TooShort`
    when the history is too short for the 7-day change."""
    indicators._need(candles, BACK_7D + 1, "4h history")
    k = candles[-1]
    return {"candle_ms": k["t"], "close": k["c"], "structure": structure(candles),
            "change_24h": indicators.change(candles, BACK_24H),
            "change_7d": indicators.change(candles, BACK_7D)}


def structure_reason(inst: dict) -> "str | None":
    """Every criterion after the Daily context, in order. `inst`: `facts`
    (structure_facts), `oi_now`, `oi_d3`, `funding`."""
    s = inst["facts"]
    if s["structure"] is None:
        return "no confirmed structure (pivot high, then a higher low, price between)"
    if s["change_24h"] > CHANGE_24H[1]:
        return "24 h change above 30 %"
    if s["change_7d"] > CHANGE_7D[1]:
        return "7-day change above 60 %"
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


def identity(coin: str, st: dict) -> str:
    """The structure's identity, one plan per (contract, B, C): the plan id."""
    from openinterests.orders import record as rec
    stamp = lambda ms: rec.iso(ms)[:13].replace("-", "").replace("T", "")
    return f"mbs-{coin}-{stamp(st['entry_at'])}-{stamp(st['low_at'])}"


# -- ranking and the entry zone ------------------------------------------------------

def rank(found: list) -> list:
    """The structures of one close in their listing order — the largest 24 h notional first,
    then the symbol — every one a plan: no cap since 2026-10-08 (Vincent)."""
    ordered = sorted(found, key=lambda c: (-c["day_notional"], c["coin"]))
    for i, c in enumerate(ordered):
        c["rank"] = i + 1
        c["state"] = "plan"
    return ordered


def max_price(entry: Decimal, stop: Decimal) -> tuple:
    """(the top of the entry zone, which bound gave it): the lower of entry
    + 0.5 R and stop ÷ 0.90."""
    by_r = entry + HALF_R * (entry - stop)
    by_stop = stop / (1 - MAX_STOP_DISTANCE)
    return (by_r, "plan price + 0.5 R") if by_r <= by_stop else (by_stop, "10 % stop limit")
