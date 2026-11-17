"""QUOTE-VOLUME BOUNDS — Momentum Breakout Swing, mandate §1 and §3bis.

Hyperliquid serves no quote volume per candle; its candles carry `v` in
base units, and base volume × close only estimates a day's quote volume
(−3.5 % to +6.7 % measured on 2026-09-28, flattering a breakout day). Every
trade inside a candle traded between its low and high, so over a UTC day's
candles

    Σ v × low  ≤  quote volume  ≤  Σ v × high

exactly. The breakout day is bounded from its 1-minute candles, each of the
20 previous days from its 15-minute candles. A day counts only if its
intraday base volumes add up EXACTLY to its Daily candle's (checked on 154
days across seven perpetuals on 2026-09-29, all equal): that proves no
candle is missing.

The filter passes when the ratio's lower bound is ≥ 1.8, fails when its
upper bound is below, and is undetermined otherwise. The score reads the
midpoint, labelled an estimate.
"""
from __future__ import annotations

from decimal import Decimal

THRESHOLD = Decimal("1.8")
PREVIOUS_DAYS = 20
DAY_MS = 86_400_000


class Incomplete(Exception):
    """A day's intraday candles do not add up to its Daily volume."""


def day_bounds(candles: list, *, daily_v: Decimal) -> tuple:
    if sum((k["v"] for k in candles), Decimal(0)) != daily_v:
        raise Incomplete(f"intraday volume ≠ Daily volume {daily_v}")
    return (sum((k["v"] * k["l"] for k in candles), Decimal(0)),
            sum((k["v"] * k["h"] for k in candles), Decimal(0)))


def ratio_bounds(breakout: tuple, previous: list) -> "tuple | None":
    """(low, high) of breakout ÷ mean(previous); None when the previous days
    carry no volume at all."""
    n = Decimal(len(previous))
    mean_low = sum((p[0] for p in previous), Decimal(0)) / n
    mean_high = sum((p[1] for p in previous), Decimal(0)) / n
    if mean_low == 0 or mean_high == 0:
        return None
    return breakout[0] / mean_high, breakout[1] / mean_low


def verdict(ratio: "tuple | None") -> str:
    if ratio is None:
        return "undetermined"
    if ratio[0] >= THRESHOLD:
        return "pass"
    if ratio[1] < THRESHOLD:
        return "fail"
    return "undetermined"


def estimate(ratio: tuple) -> dict:
    return {"value": (ratio[0] + ratio[1]) / 2, "kind": "estimate",
            "low": ratio[0], "high": ratio[1]}


def quote_volume_ratio(breakout_day_ms: int, daily_v: dict, fetch) -> "tuple | None":
    """Bounds of the breakout day's quote volume over the 20 previous days'
    average. `daily_v` maps each day's opening to its Daily base volume;
    `fetch(interval, start_ms, end_ms)` returns closed candles in that span.
    Raises `Incomplete` when a day does not add up."""
    b = day_bounds(fetch("1m", breakout_day_ms, breakout_day_ms + DAY_MS),
                   daily_v=daily_v[breakout_day_ms])
    first = breakout_day_ms - PREVIOUS_DAYS * DAY_MS
    fifteen = fetch("15m", first, breakout_day_ms)
    previous = []
    for d in range(PREVIOUS_DAYS):
        start = first + d * DAY_MS
        day = [k for k in fifteen if start <= k["t"] < start + DAY_MS]
        if start not in daily_v:
            raise Incomplete(f"no Daily candle opening {start}")
        previous.append(day_bounds(day, daily_v=daily_v[start]))
    return ratio_bounds(b, previous)
