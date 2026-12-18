"""MARKETS' MEASURES OVER THE LAST N CLOSED HOURS (D5, validated by Vincent 2026-11-09): the price's change and Volume ×
(metrics mandate rev. 3, §1.3) on Hyperliquid's closed 1h candles, its Daily for Volume × 7d.

Moved here from the hourly facts pass (`markets_facts`, which imports them back unchanged) so that the market reading
of Trading Intelligence (lot 1, `market/market_reading.py`) computes them as the pass does without loading the pass's
readers or the strategy engine. Pure: no file, no network, no clock; the end of the window is passed in."""
from __future__ import annotations

from decimal import Decimal as D

H = 3_600_000
DAY = 24 * H
#: « 4h » IS THE LAST 4 HOURS (D5, validated by Vincent 2026-11-09): every change and every sum of Markets over the last
#: N closed hours — Markets' own definition; the strategies keep theirs (the Builder's judge, untouched)
HOURS = {"1h": 1, "4h": 4, "24h": 24, "7d": 168}
#: VOLUME × (metrics mandate rev. 3, §1.3): the perps' volume of the period against its usual for this market — in 1h,
#: 4h and 24h each closed hour against the median of the same UTC hour on the days of the same kind AS THAT HOUR
#: (Monday to Friday, or Saturday and Sunday) among the `USUAL_DAYS` before, at least `USUAL_MIN` of them; in 7d the
#: last 168 hours against the median of the `WEEK_BLOCKS` closed 7-day blocks before (Daily candles), at least
#: `WEEK_MIN`. Volume × close, numerator and denominator alike; the 1h candles kept suffice (24 + 13 × 24 ≤ `KEEP`)
VOLUME_X = ("1h", "4h", "24h", "7d")
USUAL_DAYS, USUAL_MIN = 13, 3
WEEK_BLOCKS, WEEK_MIN = 12, 6


def _hours(end: int, n: int, *, back: int = 0) -> list:
    """The open times of the `n` closed hours before `end` (and, `back` windows earlier, the ones before them)."""
    return [end - (back * n + i + 1) * H for i in range(n)][::-1]


def _weekend(t: int) -> bool:
    """Is the UTC day of `t` a Saturday or a Sunday? (1970-01-01 was a Thursday.)"""
    return (t // DAY + 3) % 7 >= 5


def _median(xs: list) -> D:
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def price_change(by: dict, end: int, n: int) -> tuple:
    """`(%, "")` or `(None, why)`: the last of the `n` closed hours before `end` closed against the close of the hour
    before them — Markets' Price % over the window, from the 1h candles by open time `by`."""
    need = _hours(end, n) + [end - (n + 1) * H]
    if not by or not all(t in by for t in need):
        return None, "an hour missing in the window"
    return (by[end - H]["c"] / by[end - (n + 1) * H]["c"] - 1) * 100, ""


def volume_x(usd_at: dict, end: int, n: int) -> tuple:
    """`(ratio, "")` or `(None, why)`: the `n` closed hours before `end` over the sum of their usuals — each hour's the
    median of the same UTC hour on the days of the same kind as that hour, among the `USUAL_DAYS` before (§1.3)."""
    now_sum = usual_sum = D(0)
    for t in _hours(end, n):
        if t not in usd_at:
            return None, "an hour missing in the window"
        same = [usd_at[u] for u in (t - d * DAY for d in range(1, USUAL_DAYS + 1))
                if u in usd_at and _weekend(u) == _weekend(t)]
        if len(same) < USUAL_MIN:
            return None, f"fewer than {USUAL_MIN} comparable hours in two weeks"
        now_sum += usd_at[t]
        usual_sum += _median(same)
    if not usual_sum:
        return None, "no usual volume"
    return now_sum / usual_sum, ""


def hour_usd(hours: list) -> dict:
    """{opening: volume × close} of 1h candles — Volume ×'s dollars, as Markets measures them (§1.3)."""
    return {int(k["t"]): k["v"] * k["c"] for k in hours}


def volume_x_kept(hours: list, end: int, n: int) -> tuple:
    """`(ratio, "")` or `(None, why)`: Volume × over the `n` closed hours before `end`, from 1h candles, kept at three
    decimals — the value Markets shows and ranks on (moved from `kept_candles`, which imports it back)."""
    x, why = volume_x(hour_usd(hours), end, n)
    return (None, why) if x is None else (x.quantize(D("0.001")), "")


def volume_x_week(usd_at: dict, daily, end: int) -> tuple:
    """`(ratio, "")` or `(None, why)`: the last 168 closed hours over the median of the `WEEK_BLOCKS` closed 7-day
    blocks of Daily candles before them, without overlap (§1.3)."""
    hours = _hours(end, 168)
    if not all(t in usd_at for t in hours):
        return None, "an hour missing in the window"
    if isinstance(daily, str) or not daily:
        return None, daily if isinstance(daily, str) else "no Daily candles"
    by_day = {int(k["t"]): k["v"] * k["c"] for k in daily}
    edge = hours[0] // DAY * DAY
    blocks = []
    for b in range(WEEK_BLOCKS):
        days = [edge - (b * 7 + i + 1) * DAY for i in range(7)]
        if all(d in by_day for d in days):
            blocks.append(sum((by_day[d] for d in days), D(0)))
    if len(blocks) < WEEK_MIN:
        return None, f"fewer than {WEEK_MIN} weeks before"
    usual = _median(blocks)
    if not usual:
        return None, "no usual volume"
    return sum((usd_at[t] for t in hours), D(0)) / usual, ""
