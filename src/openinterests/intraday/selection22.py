"""Intraday-2.2 selection layer — the confluence score over T1/T3 signals.

docs/INTRADAY-2.2-SELECTION.md, comex amendment #6 (Grok, adopted): six
axes, frozen 90 days — regime, structure-distance, funding/OI percentile,
L/S, perp CVD, spot/perp CVD divergence. Every trigger journals in PAIRS
(raw = fires unconditionally, selected = fires only when the confluence
score agrees) plus a NULL arm (random-entry, same hours distribution and
exit geometry) — the zero line that quantifies true lift.

Nothing here decides whether a trigger PUBLISHES: T1/T3 always journal
raw, and this module only adds the `selected`/axis breakdown alongside
it. Promotion (raw+selected both counted toward a candidate publishing
with the EXPLORATORY flag) needs the pre-registered read at pooled N>=40
and Vincent's explicit go — analysis.intraday22_read, not yet built.

SELECT_MIN_AGREE is a documented FIRST-PASS threshold (majority + 1 of
6), not a fitted number — there is no data yet to fit it on. The spec's
own path for improving it: "the selection layer is LEARNED, not
hand-tuned" at a round boundary, once forward fills exist.
"""
from __future__ import annotations

from openinterests.intraday.session import SPAN_5M, cvd

#: Confluence axes frozen 90 days from launch (comex amendment #6). A 7th
#: (smart-money) enters only after its own ablation on forward fills,
#: replacing the weakest axis — never extending the list past 6.
AXES = ("regime", "structure", "funding_oi", "ls", "perp_cvd", "cvd_divergence")

SELECT_MIN_AGREE = 4     # of 6 — first-pass majority+1, see module docstring

#: Structure-distance: the entry must sit AT a real level, not in a void.
STRUCTURE_MAX_PCT = 0.30

#: "Elevated" percentile floors for the positioning axes (funding/OI
#: crowding, L/S extremity) — matches the swing pipeline's own |z|/pctile
#: convention (30-70th is noise).
FUNDING_OI_ELEVATED_PCTILE = 70.0
LS_EXTREME_LO_PCTILE = 20.0
LS_EXTREME_HI_PCTILE = 80.0


def _structure_levels(state: dict) -> list:
    levels = []
    for key in ("pdh", "pdl"):
        v = state.get(key)
        if v:
            levels.append(float(v))
    for key in ("asia", "london"):
        pair = state.get(key)
        if pair:
            levels += [float(x) for x in pair if x]
    prof = state.get("prior_profile") or {}
    for key in ("poc", "vah", "val"):
        v = prof.get(key)
        if v:
            levels.append(float(v))
    return levels


def _structure_axis(entry: float, state: dict) -> "float | None":
    """Nearest structural level's distance from entry, in percent — None
    when the state carries no reference at all (never a silent pass)."""
    levels = _structure_levels(state)
    if not levels or not entry:
        return None
    return min(abs(entry - lv) / entry * 100 for lv in levels)


def confluence_score(setup: dict, state: dict, *,
                     window_candles_perp: "list | None" = None,
                     window_candles_spot: "list | None" = None,
                     funding_pctile: "float | None" = None,
                     oi_pctile: "float | None" = None,
                     ls_pctile: "float | None" = None) -> dict:
    """Six votes, each `{"value": ..., "agrees": bool | None}` — None when
    the axis is unjudgeable (missing data), which never counts as a vote
    either way. `window_candles_perp`/`_spot` = the ~1h of 5m candles
    immediately BEFORE the signal (causal: the setup's own pre-history,
    never candles at or after `setup["ts"]`).

    Both T1 and T3 are FADES (mean-reversion at structure): the votes
    below are written for that shared thesis, not two different rulebooks
    per trigger — a future trigger with a different thesis needs its own
    vote functions, not a branch here."""
    sign = 1.0 if setup["direction"] == "long" else -1.0
    axes: dict = {}

    axes["regime"] = {"value": state.get("regime"),
                      "agrees": (state.get("regime") == "ranging")
                      if state.get("regime") is not None else None}

    dist = _structure_axis(setup["entry"], state)
    axes["structure"] = {"value": dist,
                         "agrees": (dist <= STRUCTURE_MAX_PCT)
                         if dist is not None else None}

    if funding_pctile is None and oi_pctile is None:
        axes["funding_oi"] = {"value": None, "agrees": None}
    else:
        elevated = ((funding_pctile or 0) >= FUNDING_OI_ELEVATED_PCTILE
                   or (oi_pctile or 0) >= FUNDING_OI_ELEVATED_PCTILE)
        axes["funding_oi"] = {"value": {"funding_pctile": funding_pctile,
                                        "oi_pctile": oi_pctile},
                              "agrees": elevated}

    axes["ls"] = {"value": ls_pctile,
                 "agrees": (ls_pctile <= LS_EXTREME_LO_PCTILE
                            or ls_pctile >= LS_EXTREME_HI_PCTILE)
                 if ls_pctile is not None else None}

    # Perp CVD: the pre-signal window should carry the crowd's own
    # aggression AGAINST the fade direction (exhaustion, not confirmation)
    # — the delta ran the SAME way the price did, opposite the trade.
    perp = cvd(window_candles_perp) if window_candles_perp else None
    axes["perp_cvd"] = {"value": perp,
                        "agrees": (sign * perp < 0) if perp is not None
                        else None}

    # Spot/perp divergence: spot did NOT confirm the perp-driven move —
    # a leverage-only push is exactly what a reversal thesis wants to see.
    spot = cvd(window_candles_spot) if window_candles_spot else None
    if perp is None or spot is None:
        axes["cvd_divergence"] = {"value": None, "agrees": None}
    else:
        divergent = (perp > 0) != (spot > 0)
        axes["cvd_divergence"] = {"value": {"perp": perp, "spot": spot},
                                  "agrees": divergent}

    votes = [a["agrees"] for a in axes.values() if a["agrees"] is not None]
    n_agree = sum(1 for v in votes if v)
    return {"axes": axes, "n_agree": n_agree, "n_judged": len(votes),
            "selected": n_agree >= SELECT_MIN_AGREE}


def null_entry(day: int, asset: str, family: str, ref_setup: dict) -> dict:
    """The null arm (comex amendment #3, Grok): same hours distribution
    and exit geometry as a real signal, entry time and direction only
    randomized — the zero line real lift is measured against.

    Deterministic, not `random` (this journal must be exactly
    reproducible from its inputs, the same discipline Workflow scripts
    and the shadow-cards module already follow): the entry offset and
    direction are drawn from a hash of (day, asset, family), not a
    process-seeded RNG. `ref_setup` supplies the R-multiple geometry
    (stop%, target R:R, expiry) of the real signal it rides alongside —
    the null arm answers "would ANY trade with this risk/reward have
    worked here", not "is this a good setup"."""
    import hashlib
    h = hashlib.sha256(f"{day}:{asset}:{family}:null".encode()).digest()
    # Entry somewhere in the 07:00-21:00 window, at a 5m boundary.
    n_slots = (21 - 7) * 12
    slot = int.from_bytes(h[:4], "big") % n_slots
    entry_ts = day + 7 * 3600 + slot * SPAN_5M
    direction = "long" if h[4] % 2 == 0 else "short"
    sign = 1.0 if direction == "long" else -1.0
    stop_pct = abs(ref_setup["entry"] - ref_setup["stop"]) / ref_setup["entry"]
    rr = ref_setup.get("rr_gross") or 2.0
    return {"family": f"{family}_null", "direction": direction,
            "ts": entry_ts, "entry": None,   # priced by the caller at fill
            "stop_pct": stop_pct, "rr_gross": rr,
            "expiry_ts": entry_ts + (ref_setup.get("expiry_ts", entry_ts)
                                     - ref_setup["ts"]),
            "sign": sign, "arm": "null"}


def price_null_entry(null: dict, candles: list) -> "dict | None":
    """Turn `null_entry()`'s shape into a full, priceable setup once real
    candles exist for its drawn timestamp. None when no candle opens
    exactly there (a data gap simply drops that day's null slot — never
    a shifted, no-longer-random substitute)."""
    c = next((x for x in candles if x["t"] == null["ts"]), None)
    if c is None:
        return None
    entry = float(c["c"])
    sign = null["sign"]
    stop = entry * (1 - sign * null["stop_pct"])
    risk = abs(entry - stop)
    target = entry + sign * null["rr_gross"] * risk
    return {**null, "entry": entry, "stop": round(stop, 2),
            "target": round(target, 2)}
