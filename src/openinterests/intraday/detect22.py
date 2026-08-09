"""Intraday-2.2 — the selection-first forward lab's triggers and axes.

docs/INTRADAY-2.2-SELECTION.md (comex 4/4/3, amendments folded) is the
pre-registration. Two REVERSAL triggers at structure with hold-hours
geometry, a six-axis confluence layer measured in PAIRS (every raw
trigger journals; its selected twin journals only when the score
passes), and a deterministic null arm as the zero line.

The empirical priors behind every constant: the profitable HL cohort
(PF 1.90) wins at 31% by payoff asymmetry, holds 2-8h, enters AGAINST
short-term flow, and never averages down (the losing cohort's 7.5
adds/trip is the anti-pattern) — hence one entry, no adds, 8h expiry,
asymmetric targets.
"""
from __future__ import annotations

import hashlib

from openinterests.intraday.detect import detect_sweep_reclaim
from openinterests.intraday.session import SPAN_5M, pct_of, window

#: Hold-hours geometry shared by the 2.2 arms.
EXPIRY_H = 8
MIN_STOP_PCT = 0.40

#: T3 capitulation fade — the cascade redesigned with a TIME ALLOWANCE
#: (2.1's funnel: demanding the flow flip on the very next candle killed
#: 17 of 27 real cascades; the pros' reversals take minutes, not one bar).
T3_PARAMS = {"move_pct": 1.2, "casc_pct": 99,     # free
             "move_n": 3, "flip_window_n": 12,     # <=60min to flip
             "stop_buffer_pct": 0.15, "min_stop_pct": 0.60, "min_rr": 1.2}

#: The six frozen selection axes (comex: capped at 6, frozen 90 days
#: from 2026-08-09; smart-money may REPLACE the weakest axis only after
#: its pre-registered ablation). A setup is SELECTED at score >= 4.
SELECT_MIN = 4


def detect_t1_sweep(candles: list, state: dict) -> list:
    """T1 — the 2.0 sweep-reclaim (our best replay survivor), re-framed
    hold-hours: 8h expiry from the signal, stop floored to fundability.
    The CVD-confirmation split becomes the pairs' job — every setup is
    kept and tagged raw here; selection decides the twin."""
    out = []
    for s in detect_sweep_reclaim(candles, state):
        entry, stop = s["entry"], s["stop"]
        dist = abs(entry - stop)
        floor = entry * MIN_STOP_PCT / 100
        if dist < floor:
            sign = 1.0 if stop > entry else -1.0
            stop = entry + sign * floor
        out.append({**s, "family": "t1_sweep", "stop": round(stop, 2),
                    "arm": "raw", "expiry_ts": s["ts"] + EXPIRY_H * 3600})
    return out


def detect_t3_capitulation(candles: list, state: dict,
                           params: "dict | None" = None) -> list:
    """T3 — capitulation fade: an extreme-delta run of >= move_pct% in
    move_n candles, then the FIRST flow-flip close (candle delta against
    the run, close beyond the prior candle) within flip_window_n candles.
    Target = 50% retrace of the run; stop beyond the wick."""
    p = {**T3_PARAMS, **(params or {})}
    day = state["day"]
    deltas = state.get("delta_sorted") or []
    thr_sell = pct_of(deltas, 100 - p["casc_pct"])
    thr_buy = pct_of(deltas, p["casc_pct"])
    if thr_sell is None:
        return []
    day_candles = window(candles, day, 0, 24 * 3600)
    out, done = [], set()
    n = p["move_n"]
    for i in range(n, len(day_candles)):
        run = day_candles[i - n:i]
        move = (float(run[-1]["c"]) - float(run[0]["o"])) / float(run[0]["o"])
        run_delta = sum((2 * float(c.get("tb") or 0) - float(c.get("v") or 0))
                        for c in run)
        for side, sign, casc in (
                ("long", 1.0, move <= -p["move_pct"] / 100
                 and run_delta <= thr_sell),
                ("short", -1.0, move >= p["move_pct"] / 100
                 and run_delta >= thr_buy)):
            if side in done or not casc:
                continue
            wick = (min(float(x["l"]) for x in run) if side == "long"
                    else max(float(x["h"]) for x in run))
            start = float(run[0]["o"])
            # The flip window: first candle whose OWN delta goes against
            # the run AND whose close crosses back over the prior close.
            for j in range(i, min(i + p["flip_window_n"], len(day_candles))):
                c = day_candles[j]
                d = 2 * float(c.get("tb") or 0) - float(c.get("v") or 0)
                prev_close = float(day_candles[j - 1]["c"])
                if sign * d <= 0 or sign * (float(c["c"]) - prev_close) <= 0:
                    continue
                entry = float(c["c"])
                stop = wick * (1 - sign * p["stop_buffer_pct"] / 100)
                floor = entry * p["min_stop_pct"] / 100
                if abs(entry - stop) < floor:
                    stop = entry - sign * floor
                target = wick + sign * 0.5 * abs(start - wick)
                risk = abs(entry - stop)
                if not risk or sign * (target - entry) <= 0 \
                        or abs(target - entry) / risk < p["min_rr"]:
                    break   # this flip cannot pay — the episode is spent
                done.add(side)
                out.append({"family": "t3_capitulation", "direction": side,
                            "ts": c["t"] + SPAN_5M, "entry": entry,
                            "stop": round(stop, 2),
                            "target": round(target, 2),
                            "rr_gross": round(abs(target - entry) / risk, 2),
                            "arm": "raw", "grade": "B",
                            "expiry_ts": c["t"] + SPAN_5M + EXPIRY_H * 3600})
                break
    return out


def confluence(setup: dict, state: dict, flow: "dict | None" = None) -> tuple:
    """(score, detail) over the six frozen axes — every input CAUSAL at
    the signal time. `flow` carries the intraday series the caller
    computed: {perp_delta_1h, spot_delta_1h, oi_delta_1h_pct,
    funding_sign, funding_pctile, ls_pctile} (None = axis unjudgeable,
    counts as unfavorable — the bias is toward the raw arm)."""
    f = flow or {}
    sign = 1.0 if setup["direction"] == "long" else -1.0
    detail = {}
    # 1. regime: yesterday's label ranging (mean-reversion friendly).
    detail["regime"] = state.get("regime_prior") == "ranging"
    # 2. structure: the trigger sits AT a prior-day level or day extreme.
    entry = setup["entry"]
    levels = [state.get("pdh"), state.get("pdl"), state.get("pdc")]
    prof = state.get("prior_profile") or {}
    levels += [prof.get("poc"), prof.get("vah"), prof.get("val")]
    ref = setup.get("ref")
    if ref is not None:
        levels.append(ref)
    detail["structure"] = any(
        lv is not None and abs(entry - lv) / entry <= 0.003 for lv in levels)
    # 3. positioning: funding sign OPPOSITE the trade (the crowd pays us)
    #    and stretched (>= 70th pctile of |rate|).
    fs, fp = f.get("funding_sign"), f.get("funding_pctile")
    detail["funding"] = (fs is not None and fp is not None
                        and fs * sign < 0 and fp >= 70)
    # 4. OI: deleveraging over the last hour (forced flow exhausting).
    oi = f.get("oi_delta_1h_pct")
    detail["oi"] = oi is not None and oi < 0
    # 5. perp CVD: entering AGAINST the 1h perp taker delta (the
    #    profitable cohort's signature).
    pd = f.get("perp_delta_1h")
    detail["perp_cvd"] = pd is not None and pd * sign < 0
    # 6. spot/perp divergence: spot flow NOT confirming the perp flow
    #    (divergence), or spot flow already with the trade.
    sd = f.get("spot_delta_1h")
    detail["spot_perp_div"] = (sd is not None and pd is not None
                              and (sd * pd < 0 or sd * sign > 0))
    return sum(1 for v in detail.values() if v), detail


def null_setup(day: int, asset: str, candles: list) -> "dict | None":
    """The zero line (comex amendment 3): ONE deterministic pseudo-random
    entry per asset per day — hash-seeded (replay-stable, no randomness
    at runtime), median geometry (0.6% stop, 1.8R target, 8h expiry),
    inside 07:00-19:00 so the 8h horizon fits the tape."""
    h = hashlib.sha256(f"{day}:{asset}:null".encode()).digest()
    minute = (h[0] * 256 + h[1]) % (12 * 60)          # 07:00 + [0, 12h)
    t = day + 7 * 3600 + minute * 60
    t -= t % 300
    c = next((x for x in candles if x["t"] == t), None)
    if c is None:
        return None
    direction = "long" if h[2] % 2 == 0 else "short"
    sign = 1.0 if direction == "long" else -1.0
    entry = float(c["c"])
    stop = entry * (1 - sign * 0.006)
    return {"family": "null", "direction": direction, "ts": t + SPAN_5M,
            "entry": entry, "stop": round(stop, 2),
            "target": round(entry + sign * 1.8 * abs(entry - stop), 2),
            "rr_gross": 1.8, "arm": "null", "grade": "C",
            "expiry_ts": t + SPAN_5M + EXPIRY_H * 3600}
