"""The two intraday-2.0 setup families — deterministic, pure, parameterized.

Setup detection is CODE, never the model (spec "Delivery"). Each detector
returns setup dicts shaped like card plans; the gate replays these exact
functions on Binance 5m history, and the live product will call the same
ones — one implementation, or the gate lies.

A setup failing its confirmation (CVD/volume) is returned with arm
"witness" (grade C — H-I2's comparison arm); Setup B in a ranging session
likewise. The caller journals witness setups and publishes nothing.

Simplicity cap (round-3): ≤ 2 free parameters per family beyond the frozen
session constants — A: sweep depth (ATR fraction) + reclaim window;
B: retest tolerance + volume multiple. Everything else is a constant.
"""
from __future__ import annotations

from openinterests.intraday.session import (
    DAY_S, DETECT, IB, IB_RETEST_CUTOFF, SPAN_5M, atr_5m, cvd, session_vwap,
    window,
)

#: Setup A — sweep-reclaim (mean reversion). Free parameters first.
A_PARAMS = {
    "depth_atr_frac": 0.3,     # sweep depth = max(floor, frac*ATR(5m,14))
    "reclaim_min": 45,         # reclaim window, minutes from the sweep start
    "depth_floor_pct": 0.05,   # constant: the absolute sweep-depth floor
    "stop_buffer_pct": 0.05,   # constant: stop beyond the sweep extreme
    "min_rr_gross": 2.5,       # constant: gross R:R at emission
}

#: Setup B — IB break-retest (continuation).
#:
#: BUILD-TIME AMENDMENT (2026-08-09, flagged for Vincent's validation):
#: the spec's stop at the IB MIDPOINT is arithmetically incompatible with
#: its own R:R ≥ 2.5 bar — with stop = mid-IB and target = 1×IB from the
#: edge, the best possible gross ratio (entry exactly at the edge) is
#: (1×W) / (0.5×W) = 2.0. As written, Setup B could never emit and the
#: gate would kill the family for arithmetic, not market, reasons. The
#: stop moves to edge − 0.25×IB (long): a hold that gives back a quarter
#: of the IB has failed — same thesis, geometry that can clear its bar
#: (RR 4.0 at the edge, ≥2.5 up to ~0.1×IB of entry slippage). A
#: CONSTANT, not a grid axis: the simplicity cap keeps B's free
#: parameters at retest_tol_pct + vol_mult.
B_PARAMS = {
    "retest_tol_pct": 0.10,    # how close to the broken edge a retest is
    "vol_mult": 1.5,           # break volume vs session 5m median
    "min_rr_gross": 2.5,       # constant
    "ib_min_frac_datr": 0.5,   # constant: IB narrower than this x daily ATR
                               # is noise — Setup B invalid (round-3)
    "stop_frac_ib": 0.25,      # constant: stop = edge -/+ this x IB width
}


def _rr(entry: float, stop: float, target: float) -> "float | None":
    risk = abs(entry - stop)
    return abs(target - entry) / risk if risk else None


def detect_sweep_reclaim(candles: list, state: dict,
                         params: "dict | None" = None) -> list:
    """Setup A. The tape runs the stops beyond an obvious session extreme
    (prior-day/Asia/London high or low), fails, and rotates back through
    value. One setup per direction per day.

    Each reference is examined INDEPENDENTLY from its first in-window
    crossing (code-review 2026-08-09: testing "beyond the tape" against
    the previous close mid-run discarded every multi-candle sweep — the
    classic two-candle stop-run never detected). A sweep = the run from
    the crossing reaches ref + depth within the reclaim window; the
    reclaim = the first 5m close back inside, the crossing candle's own
    close included (the archetypal single-candle V-wick IS its own
    reclaim). Among qualifying refs per side, the earliest sweep start
    wins; ties go to the nearest ref (the spec's "nearest qualifying")."""
    p = {**A_PARAMS, **(params or {})}
    day = state["day"]
    refs = {"short": [v for v in (state.get("pdh"),
                                  (state.get("asia") or (None,))[0],
                                  (state.get("london") or (None,))[0]) if v],
            "long": [v for v in (state.get("pdl"),
                                 (state.get("asia") or (None, None))[1],
                                 (state.get("london") or (None, None))[1]) if v]}
    day_candles = window(candles, day, 0, DAY_S)
    detect_candles = window(candles, day, *DETECT)
    out = []
    for side in ("short", "long"):
        sign = 1.0 if side == "short" else -1.0   # sweep direction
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
            atr = atr_5m(day_candles, s["t"])
            depth = max(ref * p["depth_floor_pct"] / 100,
                        p["depth_atr_frac"] * atr if atr else 0.0)
            deadline = s["t"] + p["reclaim_min"] * 60
            swept, sweep_ext, reclaim, path = False, None, None, []
            for x in detect_candles[hit:]:
                if x["t"] + SPAN_5M > deadline:
                    break
                path.append(x)
                ext = float(x["h"]) if side == "short" else float(x["l"])
                sweep_ext = ext if sweep_ext is None else (
                    max(sweep_ext, ext) if side == "short"
                    else min(sweep_ext, ext))
                if sign * (ext - ref) >= depth:
                    swept = True
                if swept and sign * (float(x["c"]) - ref) < 0:
                    reclaim = x
                    break
            if not swept or reclaim is None:
                continue   # no reclaim = a breakout: this family never chases
            entry = float(reclaim["c"])
            stop = sweep_ext * (1 + sign * p["stop_buffer_pct"] / 100)
            vwap = session_vwap(day_candles,
                                upto_ts=reclaim["t"] + SPAN_5M)
            target = None
            for cand in (vwap, (state.get("prior_profile") or {}).get("poc")):
                if cand is None:
                    continue
                if sign * (entry - cand) > 0 \
                        and (_rr(entry, stop, cand) or 0) >= p["min_rr_gross"]:
                    target = cand
                    break
            if target is None:
                continue   # cannot pay 2.5R gross -> observation only
            # Confirmation, both spec branches: net path delta opposite the
            # sweep, OR effort-unrewarded AT the extreme (the extreme
            # candle's own delta opposite the sweep — the deterministic
            # form of "the extreme makes a lower high/low in CVD terms").
            delta = cvd(path)
            ext_candle = max(path, key=lambda x: sign * (
                float(x["h"]) if side == "short" else float(x["l"])))
            ext_delta = cvd([ext_candle])
            confirmed = (delta is not None and sign * delta < 0) \
                or (ext_delta is not None and sign * ext_delta < 0)
            setup = {
                "family": "sweep_reclaim", "direction": side,
                "ts": reclaim["t"] + SPAN_5M, "entry": entry, "stop": stop,
                "target": round(target, 2), "ref": ref,
                "rr_gross": round(_rr(entry, stop, target), 2),
                "arm": "product" if confirmed else "witness",
                "grade": "B" if confirmed else "C",
            }
            key = (s["t"], abs(ref - float(prev[-1]["c"])))
            if best is None or key < best[0]:
                best = (key, setup)
        if best:
            out.append(best[1])
    return out


def _closes_15m(candles: list) -> list:
    """15m closes from aligned 5m triplets: (end_ts, close). A partial
    bucket never closes — the retest hold demands a FULL 15m candle."""
    buckets: dict = {}
    for c in candles:
        buckets.setdefault(c["t"] - (c["t"] % 900), []).append(c)
    out = []
    for b, cs in sorted(buckets.items()):
        if len(cs) == 3:
            out.append((b + 900, float(sorted(cs, key=lambda x: x["t"])[-1]["c"])))
    return out


def detect_ib_break_retest(candles: list, state: dict,
                           params: "dict | None" = None) -> list:
    """Setup B. The NYSE first hour's range breaks on a 5m close, the
    break HOLDS its retest (15m close back beyond the edge before 17:00),
    and the session trends. Long and short are mutually exclusive — the
    first break wins the day. Forbidden in ranging regime (router): the
    setup is returned with arm "witness" so H-I2's mirror is measured."""
    p = {**B_PARAMS, **(params or {})}
    day, ib = state["day"], state.get("ib")
    if not ib:
        return []
    ib_hi, ib_lo = ib
    datr = state.get("daily_atr")
    if datr and (ib_hi - ib_lo) < p["ib_min_frac_datr"] * datr:
        return []   # micro-IB: its "break" is noise (round-3)
    day_candles = window(candles, day, 0, DAY_S)
    post_ib = [c for c in day_candles if c["t"] >= day + IB[1]]
    brk = side = None
    for c in post_ib:
        if float(c["c"]) > ib_hi:
            brk, side = c, "long"
            break
        if float(c["c"]) < ib_lo:
            brk, side = c, "short"
            break
    if brk is None:
        return []
    sign = 1.0 if side == "long" else -1.0
    edge = ib_hi if side == "long" else ib_lo
    # "The session's 5m median" = the NY session (13:00 on), not 13 hours
    # of overnight tape — an Asia-deflated median stops filtering anything
    # (code-review 2026-08-09).
    session_before = [c for c in day_candles
                      if day + DETECT[0] <= c["t"] < brk["t"]]
    vols = sorted(float(c.get("v") or 0) for c in session_before)
    med = vols[len(vols) // 2] if vols else 0.0
    delta = cvd([brk])
    confirmed = (med > 0 and float(brk.get("v") or 0) >= p["vol_mult"] * med
                 and delta is not None and sign * delta > 0)
    # Retest: back within tol of the edge, then a 15m close beyond it.
    touched = None
    for c in post_ib:
        if c["t"] <= brk["t"] or c["t"] + SPAN_5M > day + IB_RETEST_CUTOFF:
            continue
        near = float(c["l"]) if side == "long" else float(c["h"])
        if sign * (near - edge) <= edge * p["retest_tol_pct"] / 100:
            touched = c
            break
    if touched is None:
        return []
    # 15m closes over the FULL post-IB tape, then filtered to those ending
    # at/after the touch: slicing the candle list at the touch left 2-of-3
    # buckets incomplete and dropped genuinely complete 15m candles
    # whenever the touch was not 15m-aligned (code-review 2026-08-09).
    hold = None
    for end, close in _closes_15m([c for c in post_ib
                                   if c["t"] + SPAN_5M
                                   <= day + IB_RETEST_CUTOFF]):
        if end <= touched["t"]:
            continue
        if sign * (close - edge) > 0:
            hold = (end, close)
            break
    if hold is None:
        return []
    entry = hold[1]
    stop = edge - sign * p["stop_frac_ib"] * (ib_hi - ib_lo)
    target = edge + sign * (ib_hi - ib_lo)
    rr = _rr(entry, stop, target)
    if not rr or rr < p["min_rr_gross"]:
        return []
    arm = "product"
    grade = "B" if confirmed else "C"
    if state.get("regime") == "ranging":
        arm = "witness"    # the router's ban, measured not assumed
    elif not confirmed:
        arm = "witness"
    return [{"family": "ib_break_retest", "direction": side, "ts": hold[0],
             "entry": entry, "stop": stop, "target": round(target, 2),
             "ref": edge, "rr_gross": round(rr, 2), "arm": arm,
             "grade": grade}]
