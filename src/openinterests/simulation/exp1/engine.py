"""The single resolution function (invariant 2) and the frozen execution
model (V5.2 partie 8). No mode branch: the future live executor imports
`resolve_trade` and the same constants.

Frozen conventions (annexe B-10, golden-pinned by tests/test_exp1_golden.py):
  - ATR14 = simple mean of the last 14 true ranges, signal bar included;
  - Donchian/SMA levels use the PRIOR window, current bar excluded;
  - entry at next 4h open, taker, slippage by liquidity-rank tier, adverse;
  - stop exit at level * (1 -/+ STOP_SLIP), adverse;
  - both-touched-in-one-bar -> the stop wins;
  - fees FEE_RT of notional per round trip (realistic), x2 pessimistic;
  - funding charged hourly at realized rates while the position is open.
"""
from __future__ import annotations

ATR_LEN = 14
FEE_RT = 0.0009            # 0.045%/side taker, round trip
SLIP = 0.0002              # rank 1-5 tier; tiers: see slip_for_rank
STOP_SLIP = 0.0005
#: fill models (V5.2 §8.5) — pessimistic doubles everything adverse
MODELS = {
    "optimistic":  dict(slip=0.0, stop_slip=0.0, fee=FEE_RT),
    "realistic":   dict(slip=None, stop_slip=STOP_SLIP, fee=FEE_RT),  # slip=tier
    "pessimistic": dict(slip=None, stop_slip=2 * STOP_SLIP, fee=2 * FEE_RT),
}


def slip_for_rank(rank: int, pessimistic: bool = False) -> float:
    """Deterministic slippage schedule (annexe F.1): 2/3/5 bp by rank tier."""
    bp = 2 if rank <= 5 else 3 if rank <= 15 else 5
    return bp * 1e-4 * (2 if pessimistic else 1)


def atr(cs: list, i: int, n: int = ATR_LEN) -> float:
    """Simple mean of the last n true ranges ending at bar i (inclusive)."""
    trs = []
    for j in range(max(1, i - n + 1), i + 1):
        pc = cs[j - 1]["c"]
        trs.append(max(cs[j]["h"] - cs[j]["l"],
                       abs(cs[j]["h"] - pc), abs(cs[j]["l"] - pc)))
    return sum(trs) / len(trs) if trs else 0.0


def donchian(cs: list, i: int, n: int, hi: bool) -> float:
    """Extreme of the PRIOR n bars (bars i-n .. i-1), current excluded."""
    w = cs[max(0, i - n):i]
    return max(b["h"] for b in w) if hi else min(b["l"] for b in w)


def sma_close(cs: list, i: int, n: int) -> float:
    w = cs[max(0, i - n):i]
    return sum(b["c"] for b in w) / len(w)


def resolve_trade(cs: list, *, entry_bar: int, side: int, stop_mult: float,
                  exit_kind: str, exit_len: int, expiry: int,
                  slip: float, stop_slip: float, fee_rt: float,
                  stop_model: str, funding=None) -> "dict | None":
    """Resolve ONE trade. `side` +1 long / -1 short. `exit_kind`:
    'donchian' (trailing opposite extreme, H1) or 'sma' (mean touch, H2)
    or 'none' (C0: expiry/regime exit only). Returns r_net, exit_bar,
    exit_kind, bars_held, and the per-day R marks {day_ts: r} needed for
    the portfolio daily series. None if the entry bar does not exist."""
    if entry_bar >= len(cs):
        return None
    sig = entry_bar - 1
    a = atr(cs, sig)
    if a <= 0:
        return None
    entry = cs[entry_bar]["o"] * (1 + side * slip)
    stop_dist = stop_mult * a
    stop0 = entry - side * stop_dist
    exit_px = exit_bar = None
    kind = "open"
    marks = {}
    prev_mark = entry
    for i in range(entry_bar, min(entry_bar + expiry, len(cs) - 1) + 1):
        b = cs[i]
        # trailing level (long: max(stop0, donchian low); short symmetric)
        level = stop0
        target = None
        if exit_kind == "donchian" and i > entry_bar:
            d = donchian(cs, i, exit_len, hi=(side < 0))
            level = max(level, d) if side > 0 else min(level, d)
        elif exit_kind == "sma" and i > entry_bar:
            target = sma_close(cs, i, exit_len)
        stopped = (b["l"] <= level if side > 0 else b["h"] >= level) \
            if stop_model == "intrabar" else \
            (b["c"] <= level if side > 0 else b["c"] >= level)
        targeted = target is not None and (
            (b["h"] >= target) if side > 0 else (b["l"] <= target))
        if stopped:                     # both touched -> stop wins
            ref = level if stop_model == "intrabar" else b["c"]
            exit_px = ref * (1 - side * stop_slip)
            exit_bar, kind = i, "stop"
        elif targeted:
            exit_px = target * (1 - side * slip)
            exit_bar, kind = i, "target"
        elif i == entry_bar + expiry or i == len(cs) - 1:
            exit_px = b["c"] * (1 - side * slip)
            exit_bar, kind = i, "expiry"
        # daily mark at each bar close (UTC date of bar OPEN time)
        day = (b["t"] // 86400) * 86400
        mark = exit_px if exit_px is not None else b["c"]
        marks[day] = marks.get(day, 0.0) + side * (mark - prev_mark) / stop_dist
        prev_mark = mark
        if funding is not None:
            hours = range(b["t"], b["t"] + 4 * 3600, 3600)
            f = -side * sum(funding.get(h, 0.0) for h in hours) \
                * entry / stop_dist
            marks[day] = marks.get(day, 0.0) + f
        if exit_px is not None:
            break
    fee_r = fee_rt * entry / stop_dist
    last_day = (cs[exit_bar]["t"] // 86400) * 86400 if exit_bar is not None \
        else (cs[-1]["t"] // 86400) * 86400
    marks[last_day] = marks.get(last_day, 0.0) - fee_r
    r_net = sum(marks.values())
    return {"r_net": r_net, "exit_bar": exit_bar, "exit_kind": kind,
            "bars_held": (exit_bar or len(cs) - 1) - entry_bar + 1,
            "entry_bar": entry_bar, "marks": marks}


def resolve_hold(cs: list, *, entry_bar: int, exit_bar: int, slip: float,
                 fee_rt: float, funding=None) -> "dict | None":
    """EXPERIMENT #2 resolution — a pure hold between two known bars.

    NO stop path exists in this function AT ALL (Vincent's arbitrage 5,
    2026-08-31, after the Exp1 implicit-stop deviation: `resolve_trade`
    sets level=stop0 unconditionally, so Exp1's C0 carried a stop its
    declaration denied — golden-pinned by test_no_stop_a_crash_does_not_exit).
    Exits are DECISIONS (regime flip, universe exit, delisting) known from
    signals, executed taker at the exit bar's open. 1R = 2.5*ATR14 at the
    signal bar is a sizing denominator only. Same function for backtest
    and live (invariant 2)."""
    if entry_bar >= len(cs) or entry_bar < 1:
        return None
    a = atr(cs, entry_bar - 1)
    if a <= 0:
        return None
    exit_bar = min(exit_bar, len(cs) - 1)
    entry = cs[entry_bar]["o"] * (1 + slip)
    stop_dist = 2.5 * a
    exit_px = cs[exit_bar]["o"] * (1 - slip)
    marks: dict = {}
    prev = entry
    for i in range(entry_bar, exit_bar + 1):
        b = cs[i]
        day = (b["t"] // 86400) * 86400
        mark = exit_px if i == exit_bar else b["c"]
        marks[day] = marks.get(day, 0.0) + (mark - prev) / stop_dist
        prev = mark
        if funding is not None and i < exit_bar:
            hours = range(b["t"], b["t"] + 4 * 3600, 3600)
            marks[day] = marks.get(day, 0.0) - sum(
                funding.get(h, 0.0) for h in hours) * entry / stop_dist
    last_day = (cs[exit_bar]["t"] // 86400) * 86400
    marks[last_day] = marks.get(last_day, 0.0) - fee_rt * entry / stop_dist
    return {"r_net": sum(marks.values()), "exit_bar": exit_bar,
            "entry_bar": entry_bar, "bars_held": exit_bar - entry_bar,
            "marks": marks}
