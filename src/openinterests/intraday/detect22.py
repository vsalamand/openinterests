"""Intraday-2.2 triggers — the selection-first forward lab.

docs/INTRADAY-2.2-SELECTION.md is the pre-registration (comex-scored
4/4/3, arbitrated by Vincent 2026-08-09: "Go sur les 3"). Two
deterministic reversal triggers, hold-hours exits, six arms at launch
(T1 sweep-reclaim + T3 capitulation fade, BTC/ETH, raw/selected) plus a
null arm per (asset, day). T2 absorption is FROZEN by the comex round —
not built.

Both triggers are FADES at structure: T1 reuses the entry mechanics of
2.0's `detect.detect_sweep_reclaim` (its best replay survivor, +0.38R
IS) widened to 2.2's own window and hold-hours exits; T3 redesigns
2.1's `detect_cascade` so the reversal may land anywhere in a 30-60min
window after the extreme-delta run, not only on the immediate next
candle (the spec's explicit fix for the original family's near-zero
detection rate).

Everything here is WITNESS ONLY — nothing publishes until a
pre-registered promotion read (pooled N>=40, per-arm N>=15, positive
selected-arm sign AND positive selection lift) and Vincent's explicit
go. `analysis.intraday22_read` (not yet built — there is no data to
read) will be the read script once fills accumulate.
"""
from __future__ import annotations

from openinterests.intraday.session import (
    DAY_S, SPAN_5M, pct_of, session_vwap, window,
)
from openinterests.intraday.detect21 import (
    DETECT21, MIN_STOP_PCT, _delta, _floor_stop,
)

#: T1 — free parameters first (simplicity cap: 2 beyond the frozen
#: constants). Depth/reclaim mechanics inherited from 2.0's Setup A;
#: exits widened for the 2-8h hold-hours identity (2.2 selection doc).
T1_PARAMS = {
    "depth_atr_frac": 0.3,
    "reclaim_min": 45,
    "depth_floor_pct": 0.05,
    "stop_buffer_pct": 0.05,
    "rr_lo": 2.5,          # constant: the spec's "target 2.5-3R" band
    "rr_hi": 3.0,
    "expiry_h": 8,         # constant: the spec's fixed hold-hours horizon
}

#: T3 — capitulation fade. Same cascade math as 2.1's F3 (move% +
#: extreme run-delta), redesigned reversal window (spec: "reversal
#: within 30-60min of an extreme-delta run, not the next candle").
T3_PARAMS = {
    "move_pct": 1.5,
    "casc_pct": 99,
    "move_n": 3,
    "stop_buffer_pct": 0.15,
    "min_stop_pct": 0.60,
    "min_rr": 1.2,
    "reversal_lo_min": 30,
    "reversal_hi_min": 60,
    "expiry_h": 8,
}


def _rr(entry: float, stop: float, target: float) -> "float | None":
    risk = abs(entry - stop)
    return abs(target - entry) / risk if risk else None


def detect_sweep_reclaim_v22(candles: list, state: dict,
                             params: "dict | None" = None) -> list:
    """T1. A session extreme (prior-day/Asia/London high or low) sweeps,
    fails to hold, and reclaims — the entry mechanics of 2.0's Setup A
    (its best OOS survivor), widened to 2.2's 07:00-21:00 detection
    window and an 8h hold instead of the same-session exit. Target is
    the nearest structural level (session VWAP, else prior-day POC)
    that clears a 2.5-3R gross band; the stop floors at MIN_STOP_PCT
    (0.40%, the fundability floor 2.1 already established)."""
    p = {**T1_PARAMS, **(params or {})}
    day = state["day"]
    refs = {"short": [v for v in (state.get("pdh"),
                                  (state.get("asia") or (None,))[0],
                                  (state.get("london") or (None,))[0]) if v],
            "long": [v for v in (state.get("pdl"),
                                 (state.get("asia") or (None, None))[1],
                                 (state.get("london") or (None, None))[1]) if v]}
    day_candles = window(candles, day, 0, DAY_S)
    detect_candles = window(candles, day, *DETECT21)
    out = []
    for side in ("short", "long"):
        sign = 1.0 if side == "short" else -1.0
        best = None
        for ref in refs[side]:
            hit = next(
                (i for i, c in enumerate(detect_candles)
                 if sign * ((float(c["h"]) if side == "short"
                             else float(c["l"])) - ref) > 0), None)
            if hit is None:
                continue
            s = detect_candles[hit]
            prev = [x for x in day_candles if x["t"] < s["t"]]
            if not prev or sign * (float(prev[-1]["c"]) - ref) >= 0:
                continue   # the tape was already beyond: not an extreme
            deadline = s["t"] + p["reclaim_min"] * 60
            swept, sweep_ext, reclaim = False, None, None
            for x in detect_candles[hit:]:
                if x["t"] + SPAN_5M > deadline:
                    break
                ext = float(x["h"]) if side == "short" else float(x["l"])
                sweep_ext = ext if sweep_ext is None else (
                    max(sweep_ext, ext) if side == "short"
                    else min(sweep_ext, ext))
                depth = max(ref * p["depth_floor_pct"] / 100,
                           ref * p["depth_atr_frac"] / 100)
                if sign * (ext - ref) >= depth:
                    swept = True
                if swept and sign * (float(x["c"]) - ref) < 0:
                    reclaim = x
                    break
            if not swept or reclaim is None:
                continue
            entry = float(reclaim["c"])
            stop = _floor_stop(
                entry, sweep_ext * (1 + sign * p["stop_buffer_pct"] / 100),
                MIN_STOP_PCT)
            vwap = session_vwap(day_candles, upto_ts=reclaim["t"] + SPAN_5M)
            target = None
            for cand in (vwap, (state.get("prior_profile") or {}).get("poc")):
                if cand is None:
                    continue
                if sign * (entry - cand) <= 0:
                    continue   # not "toward the opposite structure"
                rr = _rr(entry, stop, cand)
                if rr is not None and p["rr_lo"] <= rr <= p["rr_hi"]:
                    target = cand
                    break
            if target is None:
                continue
            setup = {
                "family": "sweep_reclaim_v22", "direction": side,
                "ts": reclaim["t"] + SPAN_5M, "entry": entry, "stop": stop,
                "target": round(target, 2), "ref": ref,
                "rr_gross": round(_rr(entry, stop, target), 2),
                "expiry_ts": reclaim["t"] + SPAN_5M + p["expiry_h"] * 3600,
                "arm": "raw", "grade": "B",
            }
            key = (s["t"], abs(ref - float(prev[-1]["c"])))
            if best is None or key < best[0]:
                best = (key, setup)
        if best:
            out.append(best[1])
    return out


def detect_capitulation_fade(candles: list, state: dict,
                             params: "dict | None" = None) -> list:
    """T3. A qualifying extreme-delta run (2.1's cascade math: >=move_pct%
    move in move_n candles, run delta beyond its own percentile) is
    tracked as a standing "capitulation event"; ANY later candle that
    lands 30-60 minutes after the run's end, flips the flow and closes
    favourably counts as the fade — not only the run's immediate next
    candle (the redesign the spec calls for: the original next-candle
    form almost never fired). One fill per direction per day, the
    earliest qualifying candle wins."""
    p = {**T3_PARAMS, **(params or {})}
    day = state["day"]
    deltas = state.get("delta_sorted") or []
    thr_sell = pct_of(deltas, 100 - p["casc_pct"])
    thr_buy = pct_of(deltas, p["casc_pct"])
    if thr_sell is None:
        return []
    day_candles = window(candles, day, 0, DAY_S)
    n = p["move_n"]
    runs = []
    for i in range(n, len(day_candles)):
        end_c = day_candles[i - 1]
        if not (day + DETECT21[0] <= end_c["t"] < day + DETECT21[1]):
            continue
        run = day_candles[i - n:i]
        move = (float(run[-1]["c"]) - float(run[0]["o"])) / float(run[0]["o"])
        run_delta = sum(_delta(x) or 0.0 for x in run)
        for side, sign, casc in (
                ("long", 1.0, move <= -p["move_pct"] / 100
                 and run_delta <= thr_sell),
                ("short", -1.0, move >= p["move_pct"] / 100
                 and run_delta >= thr_buy)):
            if not casc:
                continue
            wick = (min(float(x["l"]) for x in run) if side == "long"
                    else max(float(x["h"]) for x in run))
            runs.append({"end_ts": run[-1]["t"] + SPAN_5M, "side": side,
                        "sign": sign, "wick": wick,
                        "start": float(run[0]["o"])})
    out, done = [], set()
    for c in day_candles:
        # The RUN must form inside the session window (checked above); the
        # REVERSAL candle must not — a run ending near the 21:00 cutoff has
        # its 30-60min reversal window sit entirely past it, and clipping
        # here would silently drop exactly the late-session fades the
        # widened window was built to catch.
        d = _delta(c)
        if d is None:
            continue
        for r in runs:
            if r["side"] in done:
                continue
            lo = r["end_ts"] + p["reversal_lo_min"] * 60
            hi = r["end_ts"] + p["reversal_hi_min"] * 60
            if not (lo <= c["t"] < hi):
                continue
            sign = r["sign"]
            if sign * d <= 0 or sign * (float(c["c"]) - float(c["o"])) <= 0:
                continue   # the reversal candle must flip flow AND close
            entry = float(c["c"])
            stop = _floor_stop(
                entry, r["wick"] * (1 - sign * p["stop_buffer_pct"] / 100),
                p["min_stop_pct"])
            target = r["wick"] + sign * 0.5 * abs(r["start"] - r["wick"])
            risk = abs(entry - stop)
            if not risk or sign * (target - entry) <= 0:
                continue
            rr = abs(target - entry) / risk
            if rr < p["min_rr"]:
                continue
            done.add(r["side"])
            out.append({
                "family": "capitulation_fade", "direction": r["side"],
                "ts": c["t"] + SPAN_5M, "entry": entry, "stop": stop,
                "target": round(target, 2), "rr_gross": round(rr, 2),
                "expiry_ts": c["t"] + SPAN_5M + p["expiry_h"] * 3600,
                "arm": "raw", "grade": "B",
            })
    return out


FAMILIES22 = {
    "sweep_reclaim_v22": (detect_sweep_reclaim_v22, T1_PARAMS),
    "capitulation_fade": (detect_capitulation_fade, T3_PARAMS),
}
