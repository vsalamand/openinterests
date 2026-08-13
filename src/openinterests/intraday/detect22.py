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

#: T2 absorption at structure — the range family REDEFINED off the dead
#: 2.1 Bollinger form (docs/INTRADAY-2.2-T2-T4.md): frozen structure
#: anchor (prior-day H/L/VAH/VAL), one-candle effort-vs-result signal,
#: prior-day POC target. Comex round-1 amendments folded: the extreme
#: must PENETRATE the level by >= break_min_pct and the close must
#: reclaim >= reclaim_min_pct inside (no wick-graze ambiguity); when
#: the POC cannot pay min_rr the target falls back to the OPPOSITE
#: value edge before the setup is disqualified.
#: Round-2 amendment (Gemini): max_stop_pct caps the aberrant-wick
#: case — an absorption whose wick would demand a stop wider than
#: 1.5% is an event, not a trade.
T2_PARAMS = {"delta_pct": 95, "break_min_pct": 0.05,
             "reclaim_min_pct": 0.05, "stop_buffer_pct": 0.10,
             "min_stop_pct": 0.60, "max_stop_pct": 1.5, "min_rr": 1.2}

#: T4 impulse-pullback continuation — the momentum family, distinct
#: from the dead break/cross families: flow-driven impulse, retrace to
#: a measured discount, resumption WITH flow, measured-move target.
#: Comex round-1 amendments folded: the impulse threshold is
#: VOL-NORMALIZED (max of the floor and the trailing-14d 90th pctile
#: of 6-candle moves, `state["move6_p90"]`) and the resumption must
#: break the prior candle's EXTREME, not merely its close.
T4_PARAMS = {"move_floor_pct": 0.8, "move_n": 6, "flow_pct": 95,
             "retr_lo": 0.38, "retr_hi": 0.62, "window_n": 24,
             "passive_frac": 0.5, "stop_buffer_pct": 0.15,
             "min_stop_pct": 0.60, "min_rr": 1.2}


def detect_t1_sweep(candles: list, state: dict,
                    params: "dict | None" = None) -> list:
    """T1 — the 2.0 sweep-reclaim (our best replay survivor), re-framed
    hold-hours: 8h expiry from the signal, stop floored to fundability.
    The CVD-confirmation split becomes the pairs' job — every setup is
    kept and tagged raw here; selection decides the twin.

    `params` forwards to `detect_sweep_reclaim`'s own A_PARAMS overlay
    (depth_atr_frac, reclaim_min) — added 2026-08-11 for the grid-veto
    re-test: the first 2.2 veto pass (death #7) tested exactly ONE point
    of that 2-parameter space, and sweep-reclaim was the 2.0 gate's best
    replay survivor (+0.38R) under a different hold assumption."""
    out = []
    for s in detect_sweep_reclaim(candles, state, params=params):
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


def detect_t2_absorption(candles: list, state: dict,
                         params: "dict | None" = None) -> list:
    """T2 — absorption at structure (range family). The candle's extreme
    reaches a frozen prior-day level (H/L/VAH/VAL) on an extreme taker
    delta pressing INTO it, and the candle closes back on the inside:
    the aggressors were absorbed at structure. Fade toward the prior-day
    POC. One candle carries signal AND confirmation (the 2.1 funnel
    lesson: a second-candle demand kills most real episodes)."""
    p = {**T2_PARAMS, **(params or {})}
    day = state["day"]
    deltas = state.get("delta_sorted") or []
    thr_hi = pct_of(deltas, p["delta_pct"])
    thr_lo = pct_of(deltas, 100 - p["delta_pct"])
    if thr_hi is None:
        return []
    prof = state.get("prior_profile") or {}
    poc = prof.get("poc") or state.get("pdc")
    if poc is None:
        return []
    ups = [lv for lv in (state.get("pdh"), prof.get("vah")) if lv]
    downs = [lv for lv in (state.get("pdl"), prof.get("val")) if lv]
    out, done = [], set()
    for c in window(candles, day, 0, 24 * 3600):
        d = 2 * float(c.get("tb") or 0) - float(c.get("v") or 0)
        close = float(c["c"])
        for side, levels in (("short", ups), ("long", downs)):
            if side in done or not levels:
                continue
            sign = 1.0 if side == "long" else -1.0
            press = d >= thr_hi if side == "short" else d <= thr_lo
            if not press:
                continue
            ext = float(c["l"]) if side == "long" else float(c["h"])
            lv = min(levels, key=lambda x: abs(ext - x))
            # Round-1 amendment: penetration AND reclaim, both buffered —
            # a wick that grazes the level is not an absorption event.
            pierced = sign * (lv - ext) >= lv * p["break_min_pct"] / 100
            reclaimed = sign * (close - lv) >= lv * p["reclaim_min_pct"] / 100
            if not (pierced and reclaimed):
                continue
            stop = ext * (1 - sign * p["stop_buffer_pct"] / 100)
            floor = close * p["min_stop_pct"] / 100
            if abs(close - stop) < floor:
                stop = close - sign * floor
            risk = abs(close - stop)
            if not risk or risk > close * p["max_stop_pct"] / 100:
                continue   # aberrant wick: an event, not a trade
            # Target: prior-day POC; when the POC cannot pay, the
            # opposite value edge (round-1 amendment) — then give up.
            far = prof.get("val") if side == "short" else prof.get("vah")
            target = None
            for cand in (poc, far):
                if cand is None or sign * (cand - close) <= 0:
                    continue
                if abs(cand - close) / risk >= p["min_rr"]:
                    target = float(cand)
                    break
            if target is None:
                continue   # unpayable at this structure: no setup
            done.add(side)
            out.append({"family": "t2_absorption", "direction": side,
                        "ts": c["t"] + SPAN_5M, "entry": close,
                        "stop": round(stop, 2), "target": round(target, 2),
                        "rr_gross": round(abs(target - close) / risk, 2),
                        "ref": lv, "arm": "raw", "grade": "B",
                        "expiry_ts": c["t"] + SPAN_5M + EXPIRY_H * 3600})
    return out


#: T5 — the LONG-GAMMA LIQUIDITY SWEEP. The only setup three of four
#: panel voices proposed independently, on 2026-08-11, without seeing
#: each other's answers: a fade off an OBSERVED Hyperliquid liquidation
#: zone, in a long-gamma regime, targeting the prior-day POC. Gemini
#: named it; Fable and ChatGPT built the same shape from different
#: starting points.
#:
#: Two things make it worth a slot rather than being one more idea.
#: First, the reference is not a chart level anybody can draw — it is
#: where large accounts on a specific venue ACTUALLY get liquidated,
#: served by that venue's own engine. Two voices called that this
#: project's only real informational advantage. Second, the liquidity
#: sweep is the single ICT concept all four voices agreed has a causal
#: mechanism rather than a vocabulary: stops exist, and we can see them.
#:
#: The long-gamma condition is NOT an axis here — the family selector
#: enforces it upstream (GAMMA_FAMILIES), because dealer gamma decides
#: which kind of day it is, not how good one setup is.
#: `min_rr` is 1.2, the SAME bar as T2 and T3 rather than the 2.5 one
#: voice suggested. A family whose bar differs from its siblings' cannot
#: be compared with them, and a higher bar chosen today is one more
#: chosen constant in a project that has already paid twice for those
#: (-0.15R, SELECT_MIN=4). If T5 needs a wider target to pay, the
#: forward will say so — that is the measurement, not the assumption.
T5_PARAMS = {"break_min_pct": 0.05, "reclaim_min_pct": 0.05,
             "reclaim_window_n": 12, "stop_buffer_pct": 0.15,
             "min_stop_pct": 0.60, "max_stop_pct": 1.5, "min_rr": 1.2}


def detect_t5_liq_sweep(candles: list, state: dict,
                        params: "dict | None" = None) -> list:
    """T5 — price runs an observed liquidation cluster, fails, reclaims.

    `state["liq_below_px"]` / `["liq_above_px"]` are the biggest observed
    zones by notional on each side, from the Hyperliquid clearinghouse.
    Absent them the family simply does not fire: an unobserved level is
    not a weak signal, it is no signal, and inventing a modelled cluster
    here would trade the whole point of the family away.

    Geometry mirrors T2 so the two are comparable — penetrate by
    `break_min_pct`, reclaim by `reclaim_min_pct`, stop beyond the sweep
    extreme, target the prior-day POC with the opposite value edge as
    fallback. What differs is the REFERENCE and only the reference,
    which is exactly what makes it a test of the reference.
    """
    p = {**T5_PARAMS, **(params or {})}
    day = state["day"]
    prof = state.get("prior_profile") or {}
    poc = prof.get("poc") or state.get("pdc")
    if poc is None:
        return []
    refs = {"long": state.get("liq_below_px"),
            "short": state.get("liq_above_px")}
    out, done = [], set()
    day_candles = window(candles, day, 0, 24 * 3600)
    for i, c in enumerate(day_candles):
        for side in ("long", "short"):
            lv = refs.get(side)
            if side in done or not lv:
                continue
            sign = 1.0 if side == "long" else -1.0
            ext = float(c["l"]) if side == "long" else float(c["h"])
            # The sweep: the zone is PENETRATED, not merely touched.
            if sign * (lv - ext) < lv * p["break_min_pct"] / 100:
                continue
            # The reclaim: the first close back inside, within the
            # window. The sweeping candle's own close counts — the
            # single-candle V through a liquidation cluster is the
            # archetype, not an edge case.
            entry = entry_ts = None
            for j in range(i, min(i + p["reclaim_window_n"],
                                  len(day_candles))):
                close = float(day_candles[j]["c"])
                if sign * (close - lv) >= lv * p["reclaim_min_pct"] / 100:
                    entry, entry_ts = close, day_candles[j]["t"]
                    break
            if entry is None:
                continue
            stop = ext * (1 - sign * p["stop_buffer_pct"] / 100)
            floor = entry * p["min_stop_pct"] / 100
            if abs(entry - stop) < floor:
                stop = entry - sign * floor
            risk = abs(entry - stop)
            if not risk or risk > entry * p["max_stop_pct"] / 100:
                continue   # the sweep was an event, not a trade
            far = prof.get("val") if side == "short" else prof.get("vah")
            target = None
            for cand in (poc, far):
                if cand is None or sign * (cand - entry) <= 0:
                    continue
                if abs(cand - entry) / risk >= p["min_rr"]:
                    target = float(cand)
                    break
            if target is None:
                continue
            done.add(side)
            out.append({"family": "t5_liq_sweep", "direction": side,
                        "ts": entry_ts + SPAN_5M, "entry": entry,
                        "stop": round(stop, 2), "target": round(target, 2),
                        "rr_gross": round(abs(target - entry) / risk, 2),
                        "ref": lv, "arm": "raw", "grade": "B",
                        "expiry_ts": entry_ts + SPAN_5M + EXPIRY_H * 3600})
    return out


def detect_t4_pullback(candles: list, state: dict,
                       params: "dict | None" = None) -> list:
    """T4 — impulse-pullback continuation (momentum family): a
    flow-driven impulse (move_n candles >= move_pct% with run delta
    beyond the flow percentile WITH the move), a PASSIVE retrace into
    the 38-62% zone, then the first candle resuming with flow (own
    delta with the impulse, close crossing the prior close). Measured-
    move target from the pullback extreme. A retrace beyond 62%, an
    aggressive counter-flow, or an unpayable resumption spends the
    episode."""
    p = {**T4_PARAMS, **(params or {})}
    day = state["day"]
    deltas = state.get("delta_sorted") or []
    thr_hi = pct_of(deltas, p["flow_pct"])
    thr_lo = pct_of(deltas, 100 - p["flow_pct"])
    if thr_hi is None:
        return []
    # Round-1 amendment: the impulse threshold breathes with the tape —
    # the trailing-14d 90th percentile of 6-candle moves, floored.
    move_min = max(p["move_floor_pct"] / 100, state.get("move6_p90") or 0.0)
    day_candles = window(candles, day, 0, 24 * 3600)
    out, done = [], set()
    n = p["move_n"]
    for i in range(n, len(day_candles)):
        run = day_candles[i - n:i]
        move = (float(run[-1]["c"]) - float(run[0]["o"])) / float(run[0]["o"])
        run_delta = sum((2 * float(c.get("tb") or 0) - float(c.get("v") or 0))
                        for c in run)
        for side, sign, casc in (
                ("long", 1.0, move >= move_min and run_delta >= thr_hi),
                ("short", -1.0, move <= -move_min and run_delta <= thr_lo)):
            if side in done or not casc:
                continue
            imp_hi = max(float(x["h"]) for x in run)
            imp_lo = min(float(x["l"]) for x in run)
            height = imp_hi - imp_lo
            if not height:
                continue
            edge = imp_hi if side == "long" else imp_lo
            zone_near = edge - sign * p["retr_lo"] * height
            zone_far = edge - sign * p["retr_hi"] * height
            touched = False
            pull_ext = None
            pull_flow = 0.0
            for j in range(i, min(i + p["window_n"], len(day_candles))):
                c = day_candles[j]
                d = 2 * float(c.get("tb") or 0) - float(c.get("v") or 0)
                ext = float(c["l"]) if side == "long" else float(c["h"])
                pull_ext = ext if pull_ext is None else (
                    min(pull_ext, ext) if side == "long"
                    else max(pull_ext, ext))
                if sign * (pull_ext - zone_far) < 0:
                    break   # retrace beyond 62%: the impulse failed
                if sign * (pull_ext - zone_near) <= 0:
                    touched = True
                prev = day_candles[j - 1]
                prev_edge = float(prev["h"]) if side == "long" \
                    else float(prev["l"])
                # Round-1 amendment: the resumption breaks the prior
                # candle's EXTREME (a close merely above the prior close
                # is chop, not resumption).
                resumes = (touched and sign * d > 0
                           and sign * (float(c["c"]) - prev_edge) > 0)
                if not resumes:
                    pull_flow += d
                    continue
                if sign * pull_flow < -p["passive_frac"] * abs(run_delta):
                    break   # counter-attack, not a pullback
                entry = float(c["c"])
                stop = pull_ext * (1 - sign * p["stop_buffer_pct"] / 100)
                floor = entry * p["min_stop_pct"] / 100
                if abs(entry - stop) < floor:
                    stop = entry - sign * floor
                target = pull_ext + sign * height
                risk = abs(entry - stop)
                if not risk or sign * (target - entry) <= 0 \
                        or abs(target - entry) / risk < p["min_rr"]:
                    break   # this resumption cannot pay — episode spent
                done.add(side)
                # episode_ts (round-2, ChatGPT): the impulse's first
                # candle — the audit key for multi-impulse days even
                # while dedupe stays per-day.
                out.append({"family": "t4_pullback", "direction": side,
                            "ts": c["t"] + SPAN_5M, "entry": entry,
                            "stop": round(stop, 2),
                            "target": round(target, 2),
                            "rr_gross": round(abs(target - entry) / risk, 2),
                            "episode_ts": run[0]["t"],
                            "arm": "raw", "grade": "B",
                            "expiry_ts": c["t"] + SPAN_5M
                            + EXPIRY_H * 3600})
                break
    return out


def confluence(setup: dict, state: dict, flow: "dict | None" = None,
               candles: "list | None" = None) -> tuple:
    """(score, detail) over the six axes — every input CAUSAL at the
    signal time. `flow` carries the intraday series the caller computed:
    {perp_delta_1h, spot_delta_1h, oi_delta_1h_pct, funding_sign,
    funding_pctile, ls_pctile}.

    TRI-STATE since intraday-2.3 (2026-08-11, panel 4/4 + Vincent's go):
    an axis is True (favorable), False (judged and hostile) or **None
    (unjudgeable — the input was absent)**. Until now an absent input
    returned False, which meant a flow outage read as a hostile tape:
    the layer partly measured how often the infrastructure captured data
    rather than the quality of a setup. `select_verdict` below drops the
    unjudgeable axes from the denominator instead.

    `score` counts only the True axes, so a caller reading the score
    alone is unchanged; the decision is what moved.
    """
    f = flow or {}
    sign = 1.0 if setup["direction"] == "long" else -1.0
    detail = {}
    # 1. regime: yesterday's label ranging (mean-reversion friendly).
    #    None when the prior day carries no label — a missing regime is
    #    not a trending one.
    detail["regime"] = (None if state.get("regime_prior") is None
                        else state.get("regime_prior") == "ranging")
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
    detail["funding"] = (None if fs is None or fp is None
                         else (fs * sign < 0 and fp >= 70))
    # 4. OI: deleveraging over the last hour (forced flow exhausting).
    oi = f.get("oi_delta_1h_pct")
    detail["oi"] = None if oi is None else oi < 0
    # 5. perp CVD: entering AGAINST the 1h perp taker delta (the
    #    profitable cohort's signature).
    pd = f.get("perp_delta_1h")
    detail["perp_cvd"] = None if pd is None else pd * sign < 0
    # 6. spot/perp divergence: spot flow NOT confirming the perp flow
    #    (divergence), or spot flow already with the trade.
    sd = f.get("spot_delta_1h")
    detail["spot_perp_div"] = (None if sd is None or pd is None
                               else (sd * pd < 0 or sd * sign > 0))
    # 7. VOLUME — effort versus result (intraday-2.4). The grid's first
    #    defect by unanimous panel verdict: nothing looked at volume at
    #    all. For a FADE the favorable shape is ABSORPTION — heavy volume
    #    that fails to move price, i.e. someone large is filling against
    #    the move. Percentiles rather than the 1.5x-2.5x medians each
    #    voice picked: the same claim, scale-free across BTC and ETH.
    vol_p, rng_p = bar_pctiles(setup, state, candles)
    detail["volume"] = (None if vol_p is None
                        else (vol_p >= VOL_PCTILE and rng_p <= RANGE_PCTILE))
    # 8. SPOT in LEVEL (intraday-2.4). Axis 6 reads spot only RELATIVE to
    #    the perp; nothing read spot conviction itself. The Coinbase
    #    premium is the panel's candidate (3 voices of 4) — US spot
    #    demand, and a slow-moving daily value, so it conditions the day
    #    more than the bar. SIGN ONLY: a deadband would be a chosen
    #    constant and this project has paid twice for those.
    prem = f.get("coinbase_premium_pct")
    detail["spot_premium"] = None if prem is None else prem * sign > 0
    return sum(1 for v in detail.values() if v is True), detail


def confluence_momentum(setup: dict, state: dict,
                        flow: "dict | None" = None,
                        candles: "list | None" = None) -> tuple:
    """(score, detail) for the MOMENTUM family's selected twin — the
    mirror of `confluence` (comex round-1, all three Risk seats: the
    mean-reversion axes would structurally anti-select a continuation
    trade, killing the paired measurement at birth). Same shape, same
    SELECT_MIN, same unjudgeable-counts-unfavorable bias, frozen on the
    same 90-day clock. Two selection layers, each measured against its
    own raw arm — never against each other's."""
    f = flow or {}
    sign = 1.0 if setup["direction"] == "long" else -1.0
    detail = {}
    # 1. regime: yesterday's label trending (continuation-friendly).
    detail["regime"] = (None if state.get("regime_prior") is None
                        else state.get("regime_prior") == "trending")
    # 2. structure: unchanged — the pullback holds AT structure.
    entry = setup["entry"]
    levels = [state.get("pdh"), state.get("pdl"), state.get("pdc")]
    prof = state.get("prior_profile") or {}
    levels += [prof.get("poc"), prof.get("vah"), prof.get("val")]
    ref = setup.get("ref")
    if ref is not None:
        levels.append(ref)
    detail["structure"] = any(
        lv is not None and abs(entry - lv) / entry <= 0.003 for lv in levels)
    # 3. positioning: the crowd is NOT yet stretched with the trade —
    #    funding with the direction is fine only while un-crowded.
    fs, fp = f.get("funding_sign"), f.get("funding_pctile")
    detail["funding"] = (None if fs is None or fp is None
                         else not (fs * sign > 0 and fp >= 70))
    # 4. OI: building over the last hour (new money joins the move).
    oi = f.get("oi_delta_1h_pct")
    detail["oi"] = None if oi is None else oi > 0
    # 5. perp CVD: entering WITH the 1h perp taker delta.
    pd = f.get("perp_delta_1h")
    detail["perp_cvd"] = None if pd is None else pd * sign > 0
    # 6. spot/perp: spot flow confirms the trade (real demand, not
    #    perp-only leverage).
    sd = f.get("spot_delta_1h")
    detail["spot_confirm"] = None if sd is None else sd * sign > 0
    # 7. VOLUME — the MIRROR of the fade's absorption: for a continuation
    #    the favorable shape is EXPANSION, heavy volume that DOES move
    #    price. Same distributions, opposite range condition.
    vol_p, rng_p = bar_pctiles(setup, state, candles)
    detail["volume"] = (None if vol_p is None
                        else (vol_p >= VOL_PCTILE
                              and rng_p >= 100 - RANGE_PCTILE))
    # 8. SPOT in LEVEL — unchanged across grids: real demand on the side
    #    of the trade is favorable whether we are fading or following.
    prem = f.get("coinbase_premium_pct")
    detail["spot_premium"] = None if prem is None else prem * sign > 0
    return sum(1 for v in detail.values() if v is True), detail


#: The proportional bar. The 6 is HISTORICAL — the denominator that
#: defined the share when the grid had six axes — not the current axis
#: count, which is eight since intraday-2.4. Holding the SHARE while the
#: axis set grows keeps "4 of 6" and "6 of 8" the same demand, so the
#: threshold stays the single open question chantier A' measures forward
#: instead of moving underneath it every time an axis lands.
SELECT_SHARE = SELECT_MIN / 6


def is_frontier(score: int, n_judged: int) -> bool:
    """Is this setup within one axis of its own bar?

    The frontier band is the only place a threshold change can flip a
    decision, so it is the N a threshold verdict actually rests on
    (Fable: "vos bras partagent 90% de leurs setups"). Under the
    tri-state denominator it CANNOT be a fixed pair of scores: two
    setups with different judgeable counts face different bars, so
    "score is 3 or 4" stopped meaning anything the moment an axis could
    be unjudgeable. It is computed against each setup's own bar instead.
    """
    return abs(score - SELECT_SHARE * n_judged) <= 1

#: Floor of judgeable axes. Below it a setup is refused for INSUFFICIENT
#: DATA rather than selected on a lucky 2-of-2 — the failure mode a
#: proportional bar opens and the old all-or-nothing rule did not have.
MIN_JUDGEABLE = 4


def select_verdict(score: int, detail: dict) -> tuple:
    """(selected, reason, n_judged) — the intraday-2.3 decision rule.

    Three changes, all from the 2026-08-11 panel and all arbitrated by
    Vincent ("ok je valide go"):

    **Structure is a VETO, not one point of six** (3 voices of 4). A
    setup that is not AT a level is not a weaker setup, it is a
    different thing: *"la localisation n'est pas négociable en
    intraday"*. Under the old count it could be selected on four flow
    axes while sitting nowhere.

    **Unjudgeable axes leave the DENOMINATOR** (4 of 4 to kill the old
    rule, 3 of 4 on this replacement). Counting an absent input as
    hostile made the layer partly measure how often the infrastructure
    captured flow — *"si les flux tombent lors des pics de volatilité,
    la sélection filtre la qualité du réseau, pas la qualité du
    setup"*.

    **A floor on judgeable axes**, because the proportional bar opens a
    failure the old rule could not have: 2 favorable out of 2 judged is
    100% and means nothing.

    The SHARE is unchanged at 4/6. The threshold is the question
    chantier A' measures forward, and moving the denominator and the bar
    in one step would leave neither readable.
    """
    n_judged = sum(1 for v in detail.values() if v is not None)
    if detail.get("structure") is not True:
        return False, "structure veto", n_judged
    if n_judged < MIN_JUDGEABLE:
        return False, f"insufficient data ({n_judged} judgeable axes)", n_judged
    if score < SELECT_SHARE * n_judged:
        return False, None, n_judged
    return True, None, n_judged


#: Gamma regimes and the family each one ALLOWS. Unanimous (4/4): the
#: dealers' hedging regime is not a confluence point, it decides WHICH
#: KIND of setup the day offers — *"le GEX ne bouge pas en 5 minutes…
#: n'en fais pas un point de score, c'est un filtre amont"*. Long gamma
#: means dealers sell strength and buy weakness, compressing the tape:
#: fades work, continuations do not. Short gamma is the mirror.
GAMMA_FAMILIES = {"long": ("t1_sweep_cvd", "t2_absorption",
                           "t3_capitulation", "t5_liq_sweep"),
                  "short": ("t4_pullback",)}


def gamma_regime(gex_musd_1pct: "float | None") -> "str | None":
    """'long' | 'short' | None (unknown — every family stays allowed).

    None is deliberately PERMISSIVE where the confluence axes are
    strict. A selector that silently blocked every setup when Deribit
    was unreachable would turn a data outage into a no-trade day, which
    is the same conflation of infrastructure with signal the tri-state
    rewrite just removed one level down.
    """
    if gex_musd_1pct is None:
        return None
    return "long" if gex_musd_1pct > 0 else "short"


def family_allowed(family: str, regime: "str | None") -> bool:
    return regime is None or family in GAMMA_FAMILIES.get(regime, ())


#: A candidate axis is "on" at these bars of the trailing distribution:
#: heavy volume that fails to move price is the absorption shape all four
#: panel voices converged on (their thresholds ranged 1.5x to 2.5x the
#: 20-day median; percentiles say the same thing scale-free).
VOL_PCTILE = 80
RANGE_PCTILE = 40


def bar_pctiles(setup: dict, state: dict, candles: list) -> tuple:
    """(vol_pctile, range_pctile) of the signal bar in the trailing
    14-day distributions, or (None, None) when either is unavailable.

    ONE implementation, read by the scored volume axis and by
    `probe_axes` alike — two ways of locating the same bar in the same
    distribution is the stale-twin defect this project keeps paying for.
    """
    ts = setup.get("ts")
    bar = next((c for c in candles or [] if c["t"] == ts), None)
    vols, ranges = state.get("vol_sorted"), state.get("range_sorted")
    if bar is None or not vols or not ranges:
        return None, None
    vol = float(bar.get("v") or 0)
    rng = float(bar["h"]) - float(bar["l"])
    return (round(100 * sum(1 for v in vols if v <= vol) / len(vols), 1),
            round(100 * sum(1 for r in ranges if r <= rng) / len(ranges), 1))


def probe_axes(setup: dict, state: dict, candles: list,
               flow: "dict | None" = None) -> dict:
    """Candidate confluence axes — COMPUTED and JOURNALED, never scored.

    The 2026-08-11 panel scored the live six-axis grid 2.6/5 and converged
    hard on what it lacks. But the axes are frozen 90 days from
    2026-08-09, and the SELECT_MIN threshold read pre-registered the day
    before measures THE CURRENT GRID — rewriting it now would break both,
    and four convergent opinions are not a measurement.

    So this instruments instead of deciding. Every value is causal at the
    signal bar and rides the raw card's context, which means the redesign
    can later be judged on data rather than on a vote — and the sharpest
    disagreement of the round becomes decidable: on the OI axis one voice
    holds that a FALLING OI means the squeeze already happened and the
    signal should be a RISING OI (trapped latecomers), while another
    holds falling is right and only needs an amplitude floor. Opposite
    signs on the same input; `oi_delta_1h_pct` is journaled raw so the
    tape can settle it.

    Nothing here changes a single emission decision.
    """
    out: dict = {}
    vol_p, rng_p = bar_pctiles(setup, state, candles)
    if vol_p is not None:
        out["vol_pctile"], out["range_pctile"] = vol_p, rng_p
    f = flow or {}
    # The premium's MAGNITUDE rides here while the scored axis reads its
    # SIGN only: a deadband would be a chosen constant, and this project
    # has paid twice for chosen constants (-0.15R, SELECT_MIN=4). Journal
    # the number, measure the deadband later, assume nothing now.
    if f.get("coinbase_premium_pct") is not None:
        out["coinbase_premium_pct"] = f["coinbase_premium_pct"]
    if f.get("oi_delta_1h_pct") is not None:
        out["oi_delta_1h_pct"] = f["oi_delta_1h_pct"]
    return out


def unjudgeable(detail: dict) -> int:
    """How many axes could not be JUDGED, read off the detail itself.

    This replaced a `missing_axes(flow)` that inspected the flow dict and
    inferred the count. The two agreed until the grid grew: the volume
    axis needs candles and the trailing distributions, not flow, so the
    inference silently under-counted by one the moment intraday-2.4
    landed — caught by the test asserting the two agreed, which is
    exactly why that test existed. Now there is one source of truth: the
    detail the scoring function actually produced.

    The count matters because "unjudgeable" and "hostile" were the same
    value until intraday-2.3, which meant a flow outage read as a hostile
    tape — the layer partly measured how often the infrastructure
    captured data rather than the quality of a setup.
    """
    return sum(1 for v in detail.values() if v is None)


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


# ===================================================================
# T6 / T7 / T8 — the families harvested from X (stage 1 → stage 3).
#
# Vincent, 2026-08-13: *« Ok go pour les 3 nouvelles familles »*. All
# three come from `data/idea_pool.jsonl`, captured by `harvest_x.py`
# from named accounts on 2026-08-13 — the first time a mechanism reaches
# a detector through the discovery stage rather than through a panel
# consultation. That is the cycle closing for the first time.
#
# THEY READ OPEN INTEREST, WHICH THE DETECTORS NEVER DID
# ------------------------------------------------------
# T1-T5 read candles and daily structure. These three read POSITIONING —
# open interest, funding — which lived only in the SELECTION layer
# (`flow_at`). So `state` now carries `oi_series` and `funding_series`,
# and every read here is CAUSAL by construction: only rows stamped at or
# before the candle's close, never the series as a whole. The router
# lookahead that manufactured a +0.50R edge in 2.1 was exactly this
# mistake, and it is why the filtering is in one helper rather than
# repeated three times.
#
# A CONSEQUENCE, STATED RATHER THAN DISCOVERED LATER: the veto replay
# builds its states from candles alone, so it carries no OI and no
# funding. These three families therefore CANNOT be veto-replayed —
# finding R-03 one family further on. They launch forward-only, as
# witness arms, and the pre-registration says so.

#: T6 — CVD/OI divergence. "When CVD rises while open interest falls,
#: the move tends to lack follow-through because it reflects position
#: COVERING rather than fresh directional positioning"
#: (@doctororderflow). The fade is the trade: buying that closes shorts
#: has no new seller to squeeze.
#:
#: DERIVED OPERATING WINDOW, written down because a family that silently
#: never fires looks identical to one that is broken. The fade targets
#: the window's MIDPOINT, so the reward is half the window's range,
#: while the risk is floored at `min_stop_pct`. The setup can only pay
#: `min_rr` when
#:
#:     half-range >= min_rr * min_stop_pct = 1.2 * 0.60% = 0.72%
#:
#: i.e. the 12-candle window must span more than ~1.44%. Below that the
#: floor dominates the geometry and T6 correctly emits nothing. This is
#: a property of the design, not a threshold anyone chose, and it is
#: stated here so nobody debugs a silence that is arithmetic.
T6_PARAMS = {"win_n": 12, "delta_pct": 90, "oi_drop_pct": 0.5,
             "stop_buffer_pct": 0.15, "min_stop_pct": 0.60, "min_rr": 1.2}

#: T7 — crowded positioning. "Elevated positive funding combined with
#: rising open interest faster than spot creates crowded longs
#: vulnerable to downside squeezes" (@freebirds0, @nadcrt). Fade the
#: crowd: the spread between OI growth and price growth is the crowding.
T7_PARAMS = {"win_n": 24, "funding_pct": 80, "spread_pct": 1.0,
             "stop_buffer_pct": 0.15, "min_stop_pct": 0.60, "min_rr": 1.5}

#: T8 — compression between opposing liquidation clusters. "Price
#: compressed between large opposing liquidation clusters while open
#: interest is elevated tends to produce a sharp non-gradual cascade
#: once one side of liquidity is triggered" (@szarketh, @ssang105).
#: The only one of the three that plays EXPANSION rather than a fade,
#: and the only one whose reference is Hyperliquid's own engine — the
#: same reference T5 uses, read the opposite way round.
#:
#: DERIVED OPERATING WINDOW, same discipline as T6. The target is one
#: band width beyond the broken edge — the standard measured move for a
#: range break — and the risk is floored at `min_stop_pct`, so
#:
#:     band >= min_rr * min_stop_pct + break_min_pct
#:          = 1.5 * 0.60% + 0.05% = 0.95%
#:
#: The break distance belongs in that sum and my first derivation left
#: it out: entry is BEYOND the edge, so it eats into the reward and adds
#: to the risk at the same time. `band_pct` caps the other end at 1.20%,
#: so T8 operates in a NARROW band of bands — **[0.95%, 1.20%]**, which
#: the aperture widens to [0.935%, 1.56%].
#:
#: That is tight, and it is reported rather than fixed. The binding
#: constraint is `min_stop_pct`, which is GEOMETRY and frozen: widening
#: it would buy setups by funding worse ones. Tighter coils exist and
#: are real; this family cannot fund them. Expect few T8 setups, and
#: read a silent T8 as arithmetic rather than as a bug.
T8_PARAMS = {"band_pct": 1.2, "oi_pct": 80, "win_n": 24,
             "break_min_pct": 0.05, "stop_buffer_pct": 0.15,
             "min_stop_pct": 0.60, "min_rr": 1.5}


def _series_at(rows: list, ts: int, key: str) -> "float | None":
    """The last value of a positioning series CLOSED at or before `ts`.

    One helper, because causality repeated three times is causality
    broken once. `<=` and not `<`: a row stamped exactly at the candle's
    close is information the close already contained.
    """
    best = None
    for row in rows or []:
        t = row.get("t")
        if t is None or t > ts:
            continue
        value = row.get(key)
        if value is not None:
            best = float(value)
    return best


def _oi_change_pct(state: dict, frm: int, to: int) -> "float | None":
    """OI change in percent between two instants, or None if either end
    is unknown. None, never zero: an unknown change is not a flat one,
    and a zero would read as "positioning did not move"."""
    a = _series_at(state.get("oi_series"), frm, "oi_btc")
    b = _series_at(state.get("oi_series"), to, "oi_btc")
    if a is None or b is None or a <= 0:
        return None
    return 100.0 * (b / a - 1.0)


def _plan(close: float, stop: float, target: float, p: dict) -> "dict | None":
    """The shared geometry gate: stop floor, risk, R:R. Returns the
    fundable numbers or None. Written once so the three families cannot
    drift apart on the economics — the aperture freezes these keys
    precisely because they decide quality rather than discovery."""
    sign = 1.0 if target > close else -1.0
    floor = close * p["min_stop_pct"] / 100
    if abs(close - stop) < floor:
        stop = close - sign * floor
    risk = abs(close - stop)
    if not risk:
        return None
    rr = abs(target - close) / risk
    if rr < p["min_rr"]:
        return None
    return {"entry": close, "stop": round(stop, 4),
            "target": round(target, 4), "rr_gross": round(rr, 2)}


def detect_t6_cvd_oi(candles: list, state: dict,
                     params: "dict | None" = None) -> list:
    """T6 — aggressive flow into falling open interest: a fade.

    Over `win_n` candles the cumulative taker delta clears its
    `delta_pct` percentile in one direction AND price makes the window's
    extreme in that direction, while open interest DROPS by at least
    `oi_drop_pct`. Buying that closes shorts leaves nobody to squeeze,
    so the extreme is faded back toward the window's midpoint.
    """
    p = {**T6_PARAMS, **(params or {})}
    day, out, done = state["day"], [], set()
    deltas = state.get("delta_sorted") or []
    thr_hi = pct_of(deltas, p["delta_pct"])
    thr_lo = pct_of(deltas, 100 - p["delta_pct"])
    if thr_hi is None or not state.get("oi_series"):
        return []
    bars = window(candles, day, 0, 24 * 3600)
    n = int(p["win_n"])
    for i in range(n, len(bars)):
        win = bars[i - n:i + 1]
        c = win[-1]
        if any(b.get("tb") is None for b in win):
            continue          # no taker split on this venue: not judgeable
        cum = sum(2 * float(b["tb"]) - float(b.get("v") or 0) for b in win)
        hi = max(float(b["h"]) for b in win)
        lo = min(float(b["l"]) for b in win)
        mid = (hi + lo) / 2
        oi_chg = _oi_change_pct(state, win[0]["t"], c["t"])
        if oi_chg is None or oi_chg > -p["oi_drop_pct"]:
            continue          # positioning did not shrink: not covering
        close = float(c["c"])
        for side, pressed in (("short", cum >= thr_hi * n),
                              ("long", cum <= thr_lo * n)):
            if side in done or not pressed:
                continue
            at_extreme = (float(c["h"]) >= hi if side == "short"
                          else float(c["l"]) <= lo)
            if not at_extreme:
                continue
            sign = -1.0 if side == "short" else 1.0
            stop = (hi if side == "short" else lo) * \
                (1 - sign * p["stop_buffer_pct"] / 100)
            plan = _plan(close, stop, mid, p)
            if plan is None:
                continue
            done.add(side)
            out.append({"family": "t6_cvd_oi", "direction": side,
                        "ts": c["t"] + SPAN_5M, "arm": "raw", "grade": "B",
                        "ref": round(mid, 4), "oi_change_pct": round(oi_chg, 3),
                        "expiry_ts": c["t"] + SPAN_5M + EXPIRY_H * 3600,
                        **plan})
    return out


def detect_t7_crowded(candles: list, state: dict,
                      params: "dict | None" = None) -> list:
    """T7 — crowded positioning: fade the side the funding is paying for.

    Funding at or beyond its `funding_pct` percentile, and open interest
    growing FASTER than price by `spread_pct` over `win_n` candles. The
    spread is the crowding: leverage arriving without the price to show
    for it. Target the window's opposite extreme.
    """
    p = {**T7_PARAMS, **(params or {})}
    day, out, done = state["day"], [], set()
    if not state.get("oi_series") or not state.get("funding_series"):
        return []
    bars = window(candles, day, 0, 24 * 3600)
    n = int(p["win_n"])
    rates = sorted(abs(float(r["fr"])) for r in state["funding_series"]
                   if r.get("fr") is not None)
    thr = pct_of(rates, p["funding_pct"])
    if thr is None:
        return []
    for i in range(n, len(bars)):
        win = bars[i - n:i + 1]
        c = win[-1]
        rate = _series_at(state["funding_series"], c["t"], "fr")
        if rate is None or abs(rate) < thr:
            continue
        oi_chg = _oi_change_pct(state, win[0]["t"], c["t"])
        o = float(win[0]["o"])
        if oi_chg is None or not o:
            continue
        close = float(c["c"])
        px_chg = 100.0 * (close / o - 1.0)
        # Crowding is DIRECTIONAL: positive funding crowds longs, and
        # the leverage has to be arriving faster than the price it buys.
        side = "short" if rate > 0 else "long"
        if side in done:
            continue
        if oi_chg - abs(px_chg) < p["spread_pct"]:
            continue
        hi = max(float(b["h"]) for b in win)
        lo = min(float(b["l"]) for b in win)
        sign = -1.0 if side == "short" else 1.0
        stop = (hi if side == "short" else lo) * \
            (1 - sign * p["stop_buffer_pct"] / 100)
        plan = _plan(close, stop, lo if side == "short" else hi, p)
        if plan is None:
            continue
        done.add(side)
        out.append({"family": "t7_crowded", "direction": side,
                    "ts": c["t"] + SPAN_5M, "arm": "raw", "grade": "B",
                    "funding_rate": rate, "oi_change_pct": round(oi_chg, 3),
                    "expiry_ts": c["t"] + SPAN_5M + EXPIRY_H * 3600,
                    **plan})
    return out


def detect_t8_liq_compression(candles: list, state: dict,
                              params: "dict | None" = None) -> list:
    """T8 — coiled between opposing liquidation clusters: an expansion.

    Price sits inside a band no wider than `band_pct` bounded by the two
    OBSERVED Hyperliquid clusters, open interest is at or beyond its
    `oi_pct` percentile over the session, and a 5m close breaks an edge.
    Trade WITH the break, into the cluster the break runs at: that is
    where the stops are, and it is why the move is non-gradual.

    The mirror of T5, on the same reference. T5 fades a cluster that was
    swept and reclaimed; T8 rides the sweep that has not happened yet.
    Both live or die on the same data advantage, which is the point of
    running them together.
    """
    p = {**T8_PARAMS, **(params or {})}
    day, out, done = state["day"], [], set()
    below, above = state.get("liq_below_px"), state.get("liq_above_px")
    if below is None or above is None or not state.get("oi_series"):
        return []
    below, above = float(below), float(above)
    if above <= below:
        return []
    mid = (above + below) / 2
    if 100.0 * (above - below) / mid > p["band_pct"]:
        return []             # not compressed: no coil to release
    bars = window(candles, day, 0, 24 * 3600)
    n = int(p["win_n"])
    ois = sorted(v for v in (_series_at(state["oi_series"], b["t"], "oi_btc")
                             for b in bars) if v is not None)
    thr = pct_of(ois, p["oi_pct"])
    if thr is None:
        return []
    for i in range(n, len(bars)):
        c = bars[i]
        oi_now = _series_at(state["oi_series"], c["t"], "oi_btc")
        if oi_now is None or oi_now < thr:
            continue          # no fuel: a quiet range, not a coil
        close = float(c["c"])
        for side, edge in (("long", above), ("short", below)):
            if side in done:
                continue
            sign = 1.0 if side == "long" else -1.0
            broke = sign * (close - edge) >= edge * p["break_min_pct"] / 100
            if not broke:
                continue
            # Stop back INSIDE the band — a break that returns inside has
            # failed by construction, which is the cleanest invalidation
            # this family can have.
            stop = mid
            # Target: one band width beyond the edge. The cluster is the
            # fuel, not the destination; stopping AT it would target the
            # exact price where the cascade begins.
            target = edge + sign * (above - below)
            plan = _plan(close, stop, target, p)
            if plan is None:
                continue
            done.add(side)
            out.append({"family": "t8_liq_compression", "direction": side,
                        "ts": c["t"] + SPAN_5M, "arm": "raw", "grade": "B",
                        "ref": round(edge, 4),
                        "expiry_ts": c["t"] + SPAN_5M + EXPIRY_H * 3600,
                        **plan})
    return out
