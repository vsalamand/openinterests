"""THE SHARED MEASURES OF TRADING SYSTEM NO. 1 — pure, in Decimal (lot C1: openinterests-reviews,
77-trade-like-a-machine/v2/18-passage-opus-mesures.md; the formulas, 03-specifications-des-moteurs.md).

The one module the system's engines read their measures from, computed once and the same way everywhere. What the
product already computes is imported, never copied: the EMA and the Wilder ATR and true range (`indicators`), the
swing pivots (`strategies/sweep.py`, the one public copy of the three, with any strength and its confirmation timing).

CONVENTIONS, those of `indicators` (its header), kept as they are:
- a candle is `{t, o, h, l, c, v}`, values in Decimal, `t` the opening in UTC milliseconds; a list runs oldest first;
- CLOSED CANDLES ONLY, judged against a reference instant passed as an argument: a candle of duration `step` is closed
  iff `t + step − 1 < instant`. `require_closed` is the guard a caller runs before any measure; it refuses a candle
  still open and a series with a hole, at its end included (its last candle must be the last one closed). No measure here reads the clock, a file or the network, or imports an order or
  an account module (`tests/test_ideas_measures.py` says so);
- the EMA is seeded by the SMA of its first n closes, Wilder by the mean of its first period;
- too short a history raises `TooShort`; a value that the candles cannot yield (a reference without range) raises
  `NotEvaluable`: never a guessed value, never a pass, never a fail. `TooShort` (the indicators') is NOT a subclass
  of `NotEvaluable`: a caller catches both.

THE MEASURES ADDED HERE, as the specification reads them:
- `sma_last`: the mean of the last n closes;
- `low_before`: the lowest low of the n candles BEFORE the last (`indicators.high_before`'s mirror; the inline
  `m.breakdown_low` of `strategies/evaluate.py`);
- `heikin_ashi`: close (o + h + l + c) / 4; open the mean of the previous HA open and close, the first one seeded by
  (o + c) / 2 of the first real candle; high max(h, HA open, HA close); low min(l, HA open, HA close). Read for a colour
  and a shape, never a price: every level comes from the real candles;
- `overlap_mean`: over the last n candles, the part of each candle's range [l, h] it shares with the previous
  candle's range, over its own range — a candle without range counts 1 when its price lies within the previous range,
  0 otherwise — then the mean (n + 1 candles needed);
- `relative_strength` (M2): `(ΔA ÷ ATR_A) − (ΔR ÷ ATR_R)` over a window from candle d (excluded) to candle f
  (included): ΔA and ΔR the close-to-close moves of the asset and its reference, the ATRs Wilder's KNOWN AT CANDLE d,
  in the window's unit;
- `student_t_quantile`: the quantile of Student's t that the theoretical results' one interval reads
  (`ideas/theoretical.py`).
"""
from __future__ import annotations

import math
from decimal import Decimal

from .indicators import TooShort, _need, atr_last, ema_last, high_before, true_range
from .strategies.sweep import last_pivot, pivots

__all__ = ["Gap", "NotClosed", "NotEvaluable", "TooShort", "atr_last", "ema_last", "heikin_ashi", "high_before",
           "last_pivot", "low_before", "overlap_mean", "pivots", "relative_strength", "require_closed", "sma_last",
           "student_t_quantile", "true_range"]


class NotEvaluable(Exception):
    """The candles given cannot yield this value: « not evaluable », never a pass nor a fail."""


class NotClosed(NotEvaluable):
    """A candle is still open at the reference instant."""


class Gap(NotEvaluable):
    """The series is not contiguous: a candle is missing, repeated or out of order."""


def require_closed(candles: list, step: int, instant: int) -> list:
    """THE GUARD BEFORE ANY MEASURE: `candles` (of duration `step` ms) unchanged when every one is closed at `instant`
    (`t + step − 1 < instant`), each follows the previous by exactly `step`, and the last is the last candle closed at
    `instant` (the next one, `t + step`, is not closed yet); else `NotClosed` or `Gap`."""
    for a, b in zip(candles, candles[1:]):
        if b["t"] - a["t"] != step:
            raise Gap(f"candle {b['t']} after {a['t']}: {step} ms expected")
    if candles and candles[-1]["t"] + 2 * step - 1 < instant:
        raise Gap(f"candle {candles[-1]['t'] + step} is closed at {instant} and missing")
    for k in candles:
        if not k["t"] + step - 1 < instant:
            raise NotClosed(f"candle {k['t']} is not closed at {instant}")
    return candles


def sma_last(candles: list, n: int) -> Decimal:
    _need(candles, n, f"SMA {n}")
    return sum((k["c"] for k in candles[-n:]), Decimal(0)) / n


def low_before(candles: list, n: int) -> Decimal:
    _need(candles, n + 1, f"{n}-candle low")
    return min(k["l"] for k in candles[-1 - n:-1])


def heikin_ashi(candles: list) -> list:
    _need(candles, 1, "Heikin-Ashi")
    out, ha_o, ha_c = [], None, None
    for k in candles:
        ha_o = (k["o"] + k["c"]) / 2 if ha_o is None else (ha_o + ha_c) / 2
        ha_c = (k["o"] + k["h"] + k["l"] + k["c"]) / 4
        out.append({"t": k["t"], "o": ha_o, "h": max(k["h"], ha_o, ha_c), "l": min(k["l"], ha_o, ha_c), "c": ha_c,
                    "v": k["v"]})
    return out


def _overlap(prev: dict, k: dict) -> Decimal:
    rng = k["h"] - k["l"]
    if rng == 0:
        return Decimal(1) if prev["l"] <= k["l"] <= prev["h"] else Decimal(0)
    shared = min(k["h"], prev["h"]) - max(k["l"], prev["l"])
    return max(shared, Decimal(0)) / rng


def overlap_mean(candles: list, n: int) -> Decimal:
    _need(candles, n + 1, f"overlap of {n} candles")
    last = candles[-1 - n:]
    return sum((_overlap(prev, k) for prev, k in zip(last, last[1:])), Decimal(0)) / n


def _normalised_move(candles: list, d: int, f: int, n: int, what: str) -> Decimal:
    at = {k["t"]: i for i, k in enumerate(candles)}
    for t in (d, f):
        if t not in at:
            raise TooShort(f"{what}: no candle opening at {t}")
    atr = atr_last(candles[:at[d] + 1], n)
    if atr == 0:
        raise NotEvaluable(f"{what}: ATR {n} is 0 at {d}")
    return (candles[at[f]]["c"] - candles[at[d]]["c"]) / atr


def relative_strength(asset: list, reference: list, d: int, f: int, n: int = 14) -> Decimal:
    """M2's relative strength over the window from the candle opening at `d` (excluded) to the one opening at `f`
    (included), the Wilder ATR n of each series known at `d`."""
    if not d < f:
        raise ValueError(f"window from {d} to {f} is empty")
    return _normalised_move(asset, d, f, n, "asset") - _normalised_move(reference, d, f, n, "reference")


# -- Student's t, for the theoretical results' one interval ------------------------------------------------------------

def _betacf(a: float, b: float, x: float) -> float:
    """The continued fraction of the regularized incomplete beta function (modified Lentz)."""
    tiny, eps = 1e-300, 1e-16
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)), -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1 + aa * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + aa / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1) < eps:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def _t_cdf(t: float, df: int) -> float:
    tail = 0.5 * _betainc(df / 2, 0.5, df / (df + t * t))
    return 1 - tail if t >= 0 else tail


def student_t_quantile(p, df: int) -> Decimal:
    """The `p`-quantile (½ < p < 1) of Student's t with `df` degrees of freedom: bisection on its distribution
    function, computed in binary floats and returned to 9 decimals (t(0.975, 1) = 12.706204736, t(0.975, 2) =
    4.302652730)."""
    p = float(p)
    if not 0.5 < p < 1 or df < 1:
        raise ValueError("a quantile above the median, with at least one degree of freedom")
    lo, hi = 0.0, 1.0
    while _t_cdf(hi, df) < p:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _t_cdf(mid, df) < p else (lo, mid)
    return Decimal(repr((lo + hi) / 2)).quantize(Decimal("1e-9"))
