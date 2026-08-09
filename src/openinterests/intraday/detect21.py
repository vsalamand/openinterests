"""Intraday-2.1 setup families — the flow-first portfolio, one per regime.

docs/INTRADAY-2.1-RESEARCH.md is the proposal of record (Grok/Gemini
practitioner consultation + the 2.0 gate's own findings). Four families:

  F1 absorption reversal   (range)  — extreme taker pressure into a band
                                      edge that does NOT move price
  F2 vwap break + cvd      (trend)  — impulse the flow funds
  F3 liquidation cascade   (shock)  — forced-seller exhaustion snaps back
  F4 funding-extreme fade  (time)   — crowded leverage pays the timestamp

Design rules carried from 2.0's lessons: percentile thresholds (never
absolute levels), flow conditions INSIDE the trigger, 2 free parameters
per family, minimum-stop guard (a stop under MIN_STOP_PCT is widened to
it — friction below that floor is unfundable), one setup per direction
per family per day. Detection window 07:00-21:00 UTC (F4 acts at the
00/08/16 funding timestamps by nature).

Every function is pure over (candles, state[, extra]) and replayed
verbatim by the gate — detector code IS the product code.
"""
from __future__ import annotations

from openinterests.intraday.session import (
    DAY_S, SPAN_5M, pct_of, session_vwap, vwap_band, window,
)

#: 2.1 detection window (both consult voices: 13:00-21:00 misses ~40% of
#: European taker volume). The 13:00 brief slot is a reader-layer fact
#: and does not move.
DETECT21 = (7 * 3600, 21 * 3600)

#: Minimum stop distance, % of entry — under it, per-trade friction
#: (~0.115% RT) exceeds ~0.29R and the setup is unfundable (both voices:
#: 0.40-0.45%). A structural stop tighter than this is WIDENED to it.
MIN_STOP_PCT = 0.40

F1_PARAMS = {"bb_k": 2.0, "delta_pct": 95,      # free
             "bb_n": 20, "stop_buffer_pct": 0.10, "min_rr": 2.0}
F2_PARAMS = {"vol_mult": 1.8, "band_k": 1.0,    # free
             "break_n": 24, "cvd_ma": 10, "vol_ma": 20, "target_r": 2.5,
             # Assumption-audit switch (2026-08-09, Vincent: "il y a un
             # truc qui ne marche pas dans la conception"): with
             # prior_regime the family uses YESTERDAY'S router label —
             # causal from 00:00 — and may trade the whole 07-21 window
             # instead of only post-IB. Tests the "amputated morning"
             # hypothesis without touching the entry logic.
             "prior_regime": False}
F3_PARAMS = {"move_pct": 1.5, "casc_pct": 99,   # free
             "move_n": 3, "stop_buffer_pct": 0.15, "min_stop_pct": 0.60,
             "min_rr": 1.2}
#: Iteration 2 (research mode, counted): center moved to the 95th
#: percentile — iteration 1 showed a monotone gradient along fund_pct
#: (85 negative → 95 positive), consistent with the consultation's own
#: claim that only TRUE funding extremes pay.
F4_PARAMS = {"fund_pct": 95, "entry_min": 30,   # free
             "stop_pct": 0.70, "target_r": 1.8, "horizon_h": 4}


def _floor_stop(entry: float, stop: float, floor_pct: float) -> float:
    """Widen a structural stop to the fundability floor, preserving side."""
    sign = 1.0 if stop < entry else -1.0   # long: stop below entry
    dist = abs(entry - stop)
    floor = entry * floor_pct / 100
    return stop if dist >= floor else entry - sign * floor


def _delta(c: dict) -> "float | None":
    if c.get("tb") is None:
        return None
    return 2 * float(c["tb"]) - float(c.get("v") or 0)


def detect_absorption(candles: list, state: dict,
                      params: "dict | None" = None) -> list:
    """F1 — range. Price at/beyond the outer Bollinger band on extreme
    taker delta, but the candle CLOSES back inside: the aggressors were
    absorbed. Fade toward session VWAP."""
    p = {**F1_PARAMS, **(params or {})}
    day = state["day"]
    deltas = state.get("delta_sorted") or []
    thr_hi = pct_of(deltas, p["delta_pct"])
    thr_lo = pct_of(deltas, 100 - p["delta_pct"])
    if thr_hi is None:
        return []
    day_candles = window(candles, day, 0, DAY_S)
    out, done = [], set()
    for i, c in enumerate(day_candles):
        if not (day + DETECT21[0] <= c["t"] < day + DETECT21[1]):
            continue
        closes = [float(x["c"]) for x in day_candles[max(0, i - p["bb_n"]):i]]
        if len(closes) < p["bb_n"]:
            continue
        mid = sum(closes) / len(closes)
        std = (sum((x - mid) ** 2 for x in closes) / len(closes)) ** 0.5
        if not std:
            continue
        upper, lower = mid + p["bb_k"] * std, mid - p["bb_k"] * std
        d = _delta(c)
        if d is None:
            continue
        for side, band, thr in (("short", upper, thr_hi),
                                ("long", lower, thr_lo)):
            if side in done:
                continue
            sign = 1.0 if side == "short" else -1.0
            ext = float(c["h"]) if side == "short" else float(c["l"])
            if sign * (ext - band) < 0:            # band not reached
                continue
            if sign * d < abs(thr):                # delta not extreme
                continue
            if sign * (float(c["c"]) - band) >= 0:  # no close back inside
                continue
            entry = float(c["c"])
            stop = _floor_stop(entry,
                               ext * (1 + sign * p["stop_buffer_pct"] / 100),
                               MIN_STOP_PCT)
            vwap = session_vwap(day_candles, upto_ts=c["t"] + SPAN_5M)
            if vwap is None or sign * (entry - vwap) <= 0:
                continue
            risk = abs(entry - stop)
            if abs(entry - vwap) / risk < p["min_rr"]:
                continue
            done.add(side)
            # One family per regime (iteration 2 — the design said it,
            # the code now enforces it): absorption is the RANGE family;
            # trending days journal to the witness arm.
            arm = "product" if state.get("regime") == "ranging" else "witness"
            out.append({"family": "absorption", "direction": side,
                        "ts": c["t"] + SPAN_5M, "entry": entry, "stop": stop,
                        "target": round(vwap, 2),
                        "rr_gross": round(abs(entry - vwap) / risk, 2),
                        "arm": arm, "grade": "B"})
    return out


def detect_vwap_break(candles: list, state: dict,
                      params: "dict | None" = None) -> list:
    """F2 — trend. A 2h-extreme break closing beyond VWAP + k·σ, with the
    session CVD above its own MA and volume expansion: the impulse the
    flow funds. Stop at the VWAP (frozen at entry), fixed-R target."""
    p = {**F2_PARAMS, **(params or {})}
    day = state["day"]
    day_candles = window(candles, day, 0, DAY_S)
    out, done = [], set()
    cvd_run, cvd_hist = 0.0, []
    for i, c in enumerate(day_candles):
        d = _delta(c)
        cvd_run += d or 0.0
        cvd_hist.append(cvd_run)
        if not (day + DETECT21[0] <= c["t"] < day + DETECT21[1]):
            continue
        if i < p["break_n"] or len(cvd_hist) <= p["cvd_ma"] or d is None:
            continue
        band = vwap_band(day_candles, upto_ts=c["t"] + SPAN_5M)
        if band is None:
            continue
        vwap, sigma = band
        vols = [float(x.get("v") or 0)
                for x in day_candles[max(0, i - p["vol_ma"]):i]]
        vol_ok = vols and float(c.get("v") or 0) >= p["vol_mult"] * (
            sum(vols) / len(vols))
        cvd_ma = sum(cvd_hist[-p["cvd_ma"] - 1:-1]) / p["cvd_ma"]
        # CAUSALITY (comex round 1, ChatGPT's leak hunt — confirmed): the
        # regime label reads the IB (13:30-14:30) and the 14:30 VWAP, so a
        # setup BEFORE 14:30 would be classified with future data. The
        # trend family therefore trades only once its router input is
        # closed: from the IB end — UNLESS prior_regime is on, which uses
        # yesterday's label (causal from 00:00) over the full window.
        if not p["prior_regime"] and c["t"] < day + 14 * 3600 + 1800:
            continue
        prior = day_candles[i - p["break_n"]:i]
        hi2h = max(float(x["h"]) for x in prior)
        lo2h = min(float(x["l"]) for x in prior)
        close = float(c["c"])
        for side, sign, broke, cvd_ok in (
                ("long", 1.0, close > hi2h, cvd_run > cvd_ma),
                ("short", -1.0, close < lo2h, cvd_run < cvd_ma)):
            if side in done or not broke or not vol_ok or not cvd_ok:
                continue
            if sign * (close - (vwap + sign * p["band_k"] * sigma)) < 0:
                continue
            stop = _floor_stop(close, vwap, MIN_STOP_PCT)
            risk = abs(close - stop)
            done.add(side)
            # One family per regime (iteration 2): the impulse family
            # trades TRENDING sessions only. Label source per the audit
            # switch: today's (post-IB, causal there) or yesterday's
            # (causal all day).
            label = (state.get("regime_prior") if p["prior_regime"]
                     else state.get("regime"))
            arm = "product" if label == "trending" else "witness"
            out.append({"family": "vwap_break", "direction": side,
                        "ts": c["t"] + SPAN_5M, "entry": close, "stop": stop,
                        "target": round(close + sign * p["target_r"] * risk, 2),
                        "rr_gross": p["target_r"],
                        "arm": arm, "grade": "B"})
    return out


def detect_cascade(candles: list, state: dict,
                   params: "dict | None" = None,
                   stats: "dict | None" = None) -> list:
    """F3 — shock. A ≥move_pct% run in move_n candles on cascade-extreme
    delta, then a reversal candle whose OWN delta flips: forced-seller
    (or buyer) exhaustion. Target = 50% retrace of the run. `stats`
    collects the rejection funnel (research mode: iteration 1 returned
    ZERO setups in every cell — the funnel says which clause starves)."""
    p = {**F3_PARAMS, **(params or {})}

    def _count(key):
        if stats is not None:
            stats[key] = stats.get(key, 0) + 1
    day = state["day"]
    deltas = state.get("delta_sorted") or []
    thr_sell = pct_of(deltas, 100 - p["casc_pct"])
    thr_buy = pct_of(deltas, p["casc_pct"])
    if thr_sell is None:
        return []
    day_candles = window(candles, day, 0, DAY_S)
    out, done = [], set()
    n = p["move_n"]
    for i, c in enumerate(day_candles):
        if not (day + DETECT21[0] <= c["t"] < day + DETECT21[1]) or i < n:
            continue
        run = day_candles[i - n:i]
        move = (float(run[-1]["c"]) - float(run[0]["o"])) / float(run[0]["o"])
        run_delta = sum(_delta(x) or 0.0 for x in run)
        d = _delta(c)
        if d is None:
            continue
        for side, sign, casc in (
                ("long", 1.0, move <= -p["move_pct"] / 100
                 and run_delta <= thr_sell),
                ("short", -1.0, move >= p["move_pct"] / 100
                 and run_delta >= thr_buy)):
            if side in done:
                continue
            if abs(move) >= p["move_pct"] / 100 and not casc:
                _count("move_without_delta")
            if not casc:
                continue
            _count("cascades")
            if sign * d <= 0 or sign * (float(c["c"]) - float(c["o"])) <= 0:
                _count("no_flow_flip")
                continue   # the reversal candle must flip the flow AND close
            entry = float(c["c"])
            wick = (min(min(float(x["l"]) for x in run), float(c["l"]))
                    if side == "long" else
                    max(max(float(x["h"]) for x in run), float(c["h"])))
            stop = _floor_stop(entry,
                               wick * (1 - sign * p["stop_buffer_pct"] / 100),
                               p["min_stop_pct"])
            start = float(run[0]["o"])
            target = wick + sign * 0.5 * abs(start - wick)
            risk = abs(entry - stop)
            if not risk or sign * (target - entry) <= 0:
                _count("bounce_past_target")
                continue
            if abs(target - entry) / risk < p["min_rr"]:
                _count("rr_too_low")
                continue
            done.add(side)
            out.append({"family": "cascade", "direction": side,
                        "ts": c["t"] + SPAN_5M, "entry": entry, "stop": stop,
                        "target": round(target, 2),
                        "rr_gross": round(abs(target - entry) / risk, 2),
                        "arm": "product", "grade": "B"})
    return out


def detect_funding_fade(candles: list, state: dict,
                        funding: "dict | None" = None,
                        params: "dict | None" = None) -> list:
    """F4 — time/positioning. |funding| beyond its trailing percentile at
    a 00/08/16 UTC timestamp: the crowded side pays. Fade it on the first
    5m close AGAINST the crowd inside the entry window. Fixed geometry
    (stop_pct / target_r), own short horizon (`horizon_h`, stamped on the
    setup as `expiry_ts`). `funding` = {ts_of_event: {"rate": x, "thr": p}}
    computed by the caller from the funding-history cache."""
    p = {**F4_PARAMS, **(params or {})}
    day = state["day"]
    out = []
    for ev_ts, info in sorted((funding or {}).items()):
        rate, thr = info.get("rate"), info.get("thr")
        if rate is None or thr is None or abs(rate) < thr:
            continue
        side = "short" if rate > 0 else "long"   # fade the crowded side
        sign = 1.0 if side == "long" else -1.0
        # POST-settlement only (code-review 2026-08-09): the settled rate
        # exists at ev_ts, not before — a pre-settlement entry replayed
        # with it is lookahead the live runner can never reproduce.
        lo, hi = ev_ts, ev_ts + p["entry_min"] * 60
        for c in candles:
            if not (lo <= c["t"] and c["t"] + SPAN_5M <= hi):
                continue
            if sign * (float(c["c"]) - float(c["o"])) <= 0:
                continue   # need a close moving WITH the fade direction
            entry = float(c["c"])
            stop = entry * (1 - sign * p["stop_pct"] / 100)
            risk = abs(entry - stop)
            out.append({"family": "funding_fade", "direction": side,
                        "ts": c["t"] + SPAN_5M, "entry": entry, "stop": stop,
                        "target": round(entry + sign * p["target_r"] * risk, 2),
                        "rr_gross": p["target_r"], "arm": "product",
                        "grade": "B",
                        "expiry_ts": c["t"] + SPAN_5M + p["horizon_h"] * 3600})
            break   # one entry per funding event
    return out


FAMILIES21 = {
    "absorption": (detect_absorption, F1_PARAMS,
                   [{"bb_k": k, "delta_pct": q}
                    for k in (1.5, 2.0, 2.5) for q in (90, 95, 97)]),
    "vwap_break": (detect_vwap_break, F2_PARAMS,
                   [{"vol_mult": v, "band_k": k}
                    for v in (1.4, 1.8, 2.2) for k in (0.5, 1.0, 1.5)]),
    "cascade": (detect_cascade, F3_PARAMS,
                [{"move_pct": m, "casc_pct": q}
                 for m in (1.0, 1.5, 2.0) for q in (95, 99, 99.5)]),
    "funding_fade": (detect_funding_fade, F4_PARAMS,
                     [{"fund_pct": q, "entry_min": w}
                      for q in (92, 95, 97) for w in (15, 30, 45)]),
}
