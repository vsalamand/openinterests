"""Inference (V5.2 partie 5): one primary quantity (R_an on the portfolio
daily series), one instrument (stationary bootstrap), maxDD on 365-day
resampled paths. No trade-level inference ever."""
from __future__ import annotations

import math
import random

DAY = 86400
REPS = 10_000


def daily_series(marks_list: list, start: int, end: int) -> list:
    """Sum per-trade daily marks into one portfolio series over [start,end)."""
    agg: dict = {}
    for marks in marks_list:
        for day, r in marks.items():
            if start <= day < end:
                agg[day] = agg.get(day, 0.0) + r
    days = range(start - start % DAY, end, DAY)
    return [agg.get(d, 0.0) for d in days]


def r_an(series: list) -> float:
    return 365.0 * (sum(series) / len(series)) if series else 0.0


def sharpe(series: list) -> float:
    n = len(series)
    if n < 2:
        return 0.0
    m = sum(series) / n
    v = sum((x - m) ** 2 for x in series) / (n - 1)
    return (m / math.sqrt(v)) * math.sqrt(365.0) if v > 0 else 0.0


def max_dd(series: list) -> float:
    peak = eq = dd = 0.0
    for x in series:
        eq += x
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    return dd


def _stationary_blocks(n: int, L: float, rng) -> list:
    """Index sequence of length n: stationary bootstrap (Politis-Romano),
    geometric block lengths with mean L, wrap-around."""
    idx = []
    while len(idx) < n:
        start = rng.randrange(n)
        blen = 1 + int(math.log(1 - rng.random()) / math.log(1 - 1.0 / L)) \
            if L > 1 else 1
        for k in range(blen):
            idx.append((start + k) % n)
            if len(idx) == n:
                break
    return idx


def bootstrap(series: list, L: float, stat, reps: int = REPS,
              seed: int = 20260831, path_len: "int | None" = None) -> list:
    """Sorted bootstrap distribution of `stat` over resampled paths.
    `path_len` fixes the resampled path length (365 for maxDD — V5.2 §5.1);
    default: the series' own length."""
    rng = random.Random(seed)
    n = len(series)
    m = path_len or n
    out = []
    for _ in range(reps):
        idx = _stationary_blocks(m, L, rng)
        out.append(stat([series[i % n] for i in idx]))
    out.sort()
    return out


def pct(dist: list, q: float) -> float:
    return dist[min(len(dist) - 1, max(0, int(q * len(dist))))]
