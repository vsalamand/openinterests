"""Point-in-time universe (V5.2 partie 7, annexe B-9).

Membership: the top N=25 perps by 30-day median daily USD volume at week
start, among coins with >= 180 CLOSED 1d bars at that date. Depth and
listing come from the 1d series (the 4h window start is a retention
artifact — using it would silently exclude the oldest names). Delisted
coins qualify for every week they cleared the bar. Membership gates NEW
ENTRIES only.
"""
from __future__ import annotations

DAY = 86400
WEEK = 7 * DAY
TOP_N = 25
MIN_1D_BARS = 180


def weekly_membership(daily: dict, week_start: int, top_n: int = TOP_N) -> list:
    """Coins in the universe for the week starting at `week_start` (Monday
    00:00 UTC, epoch sec). Uses ONLY 1d bars whose t < week_start (closed).
    Returns coins sorted by rank. Pure function of (daily, week_start):
    the prefix-invariance test relies on it."""
    scored = []
    for coin, rows in daily.items():
        closed = [r for r in rows if r["t"] < week_start - DAY + 1]
        if len(closed) < MIN_1D_BARS:
            continue
        if closed[-1]["t"] < week_start - 8 * DAY:   # delisted before t
            continue
        last30 = closed[-30:]
        if len(last30) < 30:
            continue
        vols = sorted(r["v"] * r["c"] for r in last30)
        med = vols[len(vols) // 2]
        if med <= 0:
            continue
        scored.append((coin, med))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return [c for c, _ in scored[:top_n]]


def membership_table(daily: dict, start: int, end: int,
                     top_n: int = TOP_N) -> dict:
    """{week_start: [coins]} for every Monday in [start, end)."""
    # first Monday >= start (1970-01-05 was a Monday: epoch 4*DAY)
    w = start + ((4 * DAY - start) % WEEK)
    out = {}
    while w < end:
        out[w] = weekly_membership(daily, w, top_n)
        w += WEEK
    return out
