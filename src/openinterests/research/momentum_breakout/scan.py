"""THE SCAN'S VERDICTS AND RANKING — Momentum Breakout Swing, pure.

Mandate §1 (filters, all mandatory) and §4 (score), rules v2 (Vincent,
2026-09-30: no market-cap criterion). `judge` returns the
named exclusion of the FIRST filter an instrument fails, or None when it
passes them all, in this order:

    liquidity · Daily data · 24 h change ·
    7-day change · breakout · cleanliness · 50 EMA · RSI · ADX ·
    relative strength · open interest · funding · breakout volume

(the costly intraday reads of the breakout volume come last, so they are
made only for instruments that passed everything else). `score` applies
Vincent's six scales, bounded and linear; `rank` orders by the unrounded
score, then 24-hour notional volume, then symbol; every one is a plan (no cap since 2026-10-08).
When BTC and ETH give the same outperformance sub-score, BTC is shown.

An instrument is a dict of values already read (see `passing` in
`tests/test_momentum_scan.py`); nothing here reads the network.
"""
from __future__ import annotations

from decimal import Decimal

from openinterests.research.momentum_breakout import indicators
from openinterests.market import volume

D = Decimal
LIQUIDITY_FLOOR = D("5000000")
CHANGE_24H = (D("0.08"), D("0.30"))
CHANGE_7D = (D("0.15"), D("0.60"))
BODY_MIN, WICK_MAX = D("0.60"), D("0.30")
RSI_BAND = (D("55"), D("75"))
ADX_FLOOR = D("22")
FUNDING_LIMIT, FUNDING_EXTREME = D("0.0001"), D("0.00015")      # hourly, +0.01 % / +0.015 %
#: No cap on plans per scan since 2026-10-08 (Vincent): every eligible candidate is a plan.


def _in(value, band) -> bool:
    return band[0] <= value <= band[1]


def _beaten(inst: dict) -> dict:
    """{comparator: (gap_24h, gap_7d)} for the comparators beaten on both horizons."""
    mine = (inst["daily"]["change_24h"], inst["daily"]["change_7d"])
    out = {}
    for name in indicators.comparators(inst["coin"]):
        theirs = inst["comparators"].get(name)
        if theirs is not None and indicators.beats(mine, theirs):
            out[name] = (mine[0] - theirs[0], mine[1] - theirs[1])
    return out


def outperformance(inst: dict, comparator: str) -> "tuple | None":
    """(gap 24 h, gap 7 days) over the comparator the score retained, for the
    card (display only); None when it is not beaten on both horizons."""
    return _beaten(inst).get(comparator)


def judge(inst: dict) -> "str | None":
    return judge_before_volume(inst) or volume_reason(inst["volume"])


def volume_reason(ratio) -> "str | None":
    verdict = volume.verdict(ratio)
    if verdict == "fail":
        return "volume below 1.8×"
    if verdict == "undetermined":
        return "quote volume undetermined"
    return None


def judge_before_volume(inst: dict) -> "str | None":
    """Every filter but the breakout volume, whose intraday reads are costly."""
    if inst["day_notional"] <= LIQUIDITY_FLOOR:
        return "24 h volume ≤ $5 M"
    if inst["daily_error"]:
        return inst["daily_error"]
    d = inst["daily"]
    if not _in(d["change_24h"], CHANGE_24H):
        return "24 h change out of band"
    if not _in(d["change_7d"], CHANGE_7D):
        return "7-day change out of band"
    if not d["breakout"]:
        return "no breakout"
    if d["body"] is None or d["body"] < BODY_MIN or d["upper_wick"] > WICK_MAX:
        return "breakout not clean"
    if not d["close"] > d["ema_50"]:
        return "below the 50 EMA"
    if not _in(d["rsi_14"], RSI_BAND):
        return "RSI out of band"
    if not d["adx_14"] > ADX_FLOOR:
        return "ADX ≤ 22"
    if not any(c in inst["comparators"] for c in indicators.comparators(inst["coin"])):
        return "comparator candle not served"
    if not _beaten(inst):
        return "no outperformance"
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


def _scale(x: Decimal, x0: Decimal, x1: Decimal, points: Decimal) -> Decimal:
    """Linear from x0 (0 point) to x1 (`points`), bounded; x1 < x0 allowed."""
    t = (x - x0) / (x1 - x0)
    return points * min(max(t, D(0)), D(1))


def score(inst: dict) -> dict:
    """Vincent's six factors, for an instrument that passed every filter."""
    d = inst["daily"]
    est = volume.estimate(inst["volume"])
    sub = {name: _scale(g24, D(0), D("0.10"), D(10)) + _scale(g7, D(0), D("0.20"), D(10))
           for name, (g24, g7) in _beaten(inst).items()}
    comparator = max(sub, key=lambda n: (sub[n], n == "BTC"))
    factors = {
        "relative_volume": _scale(est["value"], D("1.8"), D("3.0"), D(25)),
        "cleanliness": _scale(d["body"], D("0.60"), D("1"), D(10))
                       + _scale(d["upper_wick"], D("0.30"), D("0"), D(10)),
        "outperformance": sub[comparator],
        "adx": _scale(d["adx_14"], D("22"), D("40"), D(15)),
        "open_interest": _scale(inst["oi_now"] / inst["oi_d3"] - 1, D(0), D("0.20"), D(10)),
        "funding": _scale(inst["funding"], FUNDING_LIMIT, D(0), D(10)),
    }
    total = sum(factors.values(), D(0))
    return {"total": round(total, 1), "total_unrounded": total, "comparator": comparator,
            "factors": factors, "relative_volume_estimate": est}


def rank(candidates: list) -> list:
    ordered = sorted(candidates, key=lambda c: (-c["score"]["total_unrounded"],
                                                -c["day_notional"], c["coin"]))
    for i, c in enumerate(ordered):
        c["rank"] = i + 1
        c["state"] = "plan"
    return ordered
