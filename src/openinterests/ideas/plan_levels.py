"""INDICATIVE TECHNICAL LEVELS OF A PLAN — Momentum Breakout Swing, pure.

Vincent's GO, 2026-10-01 (`docs/machine/MOMENTUM-KEY-LEVELS-FRAMING.md`
§5): the plan's dashboard page shows levels observed on the Hyperliquid
contract and the projected levels of one base. They are INDICATIVE: nothing is sold
there, and no filter, score, follow, +2R or 14-day exit depends on them.

From the contract's closed Daily candles up to the scan, all of them
Hyperliquid's:

- OBSERVED, exact and fixed once known: the previous ISO week's high and
  low (Monday 00:00 UTC), the previous calendar month's (UTC), every
  confirmed weekly swing high and low — a complete ISO week whose high
  (low) is strictly beyond the two complete weeks before and after it,
  confirmed once the second week after it has closed before the scan —
  and the contract's highest Daily high on Hyperliquid.
- PROJECTED: the extension of the 20-day base before the breakout day —
  A its lowest low, B its highest high (the 20-day high the breakout
  filter used): B + 1.0 × (B − A) and B + 1.618 × (B − A). A degenerate
  base reads « no reliable technical objective ».

Hyperliquid's own 1w and 1M candles are not used: its weeks open on
Thursday and its « months » are 30-day buckets.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from openinterests.orders import record as rec

D = Decimal
DAY_MS = 86_400_000
BASE_DAYS = 20
SWING_SIDE = 2
EXTENSIONS = (D("1.0"), D("1.618"))
SOURCE = "Hyperliquid Daily candles"
NO_OBJECTIVE = "no reliable technical objective"
KINDS = ("previous week high", "previous week low", "previous month high",
         "previous month low", "weekly swing high", "weekly swing low",
         "Hyperliquid all-time high")


def _day(t_ms: int) -> datetime:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc)


def _week_start(t_ms: int) -> int:
    d = _day(t_ms)
    monday = (d - timedelta(days=d.weekday())).replace(hour=0, minute=0, second=0,
                                                       microsecond=0)
    return int(monday.timestamp() * 1000)


def _month_start(t_ms: int) -> int:
    d = _day(t_ms).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return int(d.timestamp() * 1000)


def _periods(candles: list, start_of) -> list:
    """[(start_ms, [candles])] in order, grouped by period."""
    out = []
    for k in candles:
        s = start_of(k["t"])
        if out and out[-1][0] == s:
            out[-1][1].append(k)
        else:
            out.append((s, [k]))
    return out


def _extreme(group: list, high: bool) -> tuple:
    """(price, day) of the group's highest high (or lowest low), earliest day."""
    pick = max if high else min
    price = pick(D(k["h"] if high else k["l"]) for k in group)
    day = next(k["t"] for k in group if D(k["h"] if high else k["l"]) == price)
    return price, day


def _level(price, kind: str, at_ms: int) -> dict:
    return {"price": str(price), "kind": kind, "at": rec.iso(at_ms)}


def _complete_weeks(candles: list, decision_ms: int) -> list:
    """ISO weeks with their seven Daily candles, closed before the scan."""
    return [(s, g) for s, g in _periods(candles, _week_start)
            if len(g) == 7 and s + 7 * DAY_MS <= decision_ms]


def observed(candles: list, decision_ms: int) -> list:
    """Every observed level, as `{price, kind, at}`; `at` is the day of the
    extreme (for a swing, its week's day of the extreme)."""
    out = []
    weeks = _periods(candles, _week_start)
    closed = [(s, g) for s, g in weeks if s + 7 * DAY_MS <= decision_ms]
    if closed:
        _, g = closed[-1]
        for high in (True, False):
            p, day = _extreme(g, high)
            out.append(_level(p, "previous week high" if high else "previous week low", day))
    months = [(s, g) for s, g in _periods(candles, _month_start)
              if _month_start(s + 32 * DAY_MS) <= decision_ms]
    if months:
        _, g = months[-1]
        for high in (True, False):
            p, day = _extreme(g, high)
            out.append(_level(p, "previous month high" if high else "previous month low", day))
    full = _complete_weeks(candles, decision_ms)
    for i in range(SWING_SIDE, len(full) - SWING_SIDE):
        confirmed_at = full[i + SWING_SIDE][0] + 7 * DAY_MS
        if confirmed_at > decision_ms:
            continue
        around = full[i - SWING_SIDE:i] + full[i + 1:i + 1 + SWING_SIDE]
        for high in (True, False):
            p, day = _extreme(full[i][1], high)
            others = [_extreme(g, high)[0] for _, g in around]
            if (high and all(p > o for o in others)) or (not high and all(p < o for o in others)):
                out.append(_level(p, "weekly swing high" if high else "weekly swing low", day))
    if candles:
        p, day = _extreme(candles, True)
        out.append(_level(p, "Hyperliquid all-time high", day))
    return out


def projected(candles: list) -> "dict | None":
    """The 20-day-base extension, or None when the base is not reliable."""
    if len(candles) < BASE_DAYS + 1:
        return None
    base = candles[-BASE_DAYS - 1:-1]
    low, low_at = _extreme(base, False)
    high, high_at = _extreme(base, True)
    if high <= low:
        return None
    step = D(base[-1]["c"]).as_tuple().exponent
    q = D(1).scaleb(min(step, D(str(high)).as_tuple().exponent))
    return {"low": str(low), "low_at": rec.iso(low_at),
            "high": str(high), "high_at": rec.iso(high_at),
            "x1": str((high + EXTENSIONS[0] * (high - low)).quantize(q)),
            "x1618": str((high + EXTENSIONS[1] * (high - low)).quantize(q))}


def compute(candles: list, *, decision_ms: int) -> dict:
    """The plan's levels from the contract's closed Daily candles up to the
    scan, the breakout day last."""
    proj = projected(candles)
    return {"source": SOURCE, "history_days": len(candles),
            "history_from": rec.iso(candles[0]["t"]) if candles else None,
            "observed": observed(candles, decision_ms),
            "projected": proj, "projected_why": None if proj else NO_OBJECTIVE}


#: When two levels share a price, the more telling name keeps it.
PRIORITY = ("Hyperliquid all-time high", "weekly swing high", "weekly swing low",
            "previous month high", "previous month low", "previous week high",
            "previous week low")


def around(levels: dict, entry, n: int = 3) -> tuple:
    """(nearest `n` levels above the entry, nearest `n` below), each list
    nearest first, one row per price (the more telling name keeps it)."""
    entry = D(str(entry))
    seen, above, below = set(), [], []
    for lv in sorted(levels["observed"], key=lambda x: (abs(D(x["price"]) - entry),
                                                        PRIORITY.index(x["kind"]))):
        price = D(lv["price"])
        if price in seen or price == entry:
            continue
        seen.add(price)
        (above if price > entry else below).append(lv)
    return above[:n], below[:n]
