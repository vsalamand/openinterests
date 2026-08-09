"""The intraday-2.0 managed walk — ONE implementation for gate and live.

The gate replays setups through this function on Binance 5m history; the
live resolver imports the SAME function when the product launches (round-2
amendment: "the replay and live must share one rule or the gate lies").

Management is intraday-EXPERIMENTAL (nothing inherited across the
friction boundary): BE — stop to entry+0.1R on a 5m CLOSE at/beyond
entry+1R (the moving candle's own dip is not an exit); time-scratch —
exit at market when no 5m close ≥ entry+0.5R printed within 3h of entry
(strict window: a close after a data gap spanning the deadline cannot
retroactively cancel the owed scratch). Intrabar order, fixed (round-3):
stop, then BE, then scratch, then target — conservative, identical in
replay and live. Each rule carries its own kill criterion at N=30
intraday fills; BE-only and partial-at-+1R run as virtual arms at
readout, from the raw excursions this walk preserves.
"""
from __future__ import annotations

from openinterests.intraday.session import SPAN_5M

#: The experimental management constants (INTRADAY-V2-SPEC rounds 1-2).
MGMT = {"be_r": 1.0, "be_offset_r": 0.1, "scratch_h": 3, "scratch_min_r": 0.5}

#: Frozen product friction, subtracted per FILL at analysis time (never
#: baked into r_gross — a gross-vs-net mismatch between arms is a
#: fabricated edge).
FRICTION_R = 0.20


def walk(setup: dict, candles: list, expiry_ts: int,
         mgmt: "dict | None" = None) -> "dict | None":
    """Resolve one setup over 5m candles. The setup's entry IS the close
    of its signal candle (5m-close fill semantics from birth — "touch"
    never applies), so the walk starts at the first candle opening at or
    after `setup["ts"]`. Returns {r_gross, exit_kind, exit_ts, mfe_r,
    mae_r} or None while the trade is still open at the data's edge.

    exit_kind: stop | be | scratch | target | expiry.
    """
    m = {**MGMT, **(mgmt or {})}
    entry, stop, target = setup["entry"], setup["stop"], setup["target"]
    sign = 1.0 if setup["direction"] == "long" else -1.0
    risk = abs(entry - stop)
    if not risk:
        return None
    t0 = setup["ts"]
    post = [c for c in candles if c["t"] >= t0 and c["t"] + SPAN_5M <= expiry_ts]

    def _r(px: float) -> float:
        return round(sign * (px - entry) / risk, 4)

    cur_stop, be_moved = stop, False
    reached_min = False
    # be_r / scratch_h set to None DISABLE the rule — the unmanaged
    # counterfactual the assumption audit compares against.
    deadline = (t0 + m["scratch_h"] * 3600
                if m.get("scratch_h") is not None else float("inf"))
    mfe = mae = 0.0
    last_close = None
    for c in post:
        end = c["t"] + SPAN_5M
        fav = float(c["h"]) if sign > 0 else float(c["l"])
        adv = float(c["l"]) if sign > 0 else float(c["h"])
        close = float(c["c"])
        last_close = close
        if _r(close) >= m["scratch_min_r"] and end <= deadline:
            reached_min = True
        if sign * (adv - cur_stop) <= 0:
            kind = "be" if be_moved else "stop"
            return {"r_gross": _r(cur_stop), "exit_kind": kind,
                    "exit_ts": end, "mfe_r": mfe, "mae_r": min(mae, _r(cur_stop))}
        if not reached_min and end >= deadline:
            return {"r_gross": _r(close), "exit_kind": "scratch",
                    "exit_ts": end, "mfe_r": max(mfe, 0.0), "mae_r": mae}
        if sign * (fav - target) >= 0:
            return {"r_gross": _r(target), "exit_kind": "target",
                    "exit_ts": end, "mfe_r": max(mfe, _r(target)), "mae_r": mae}
        if not be_moved and m.get("be_r") is not None \
                and _r(close) >= m["be_r"]:
            cur_stop, be_moved = entry + sign * m["be_offset_r"] * risk, True
        mfe, mae = max(mfe, _r(fav)), min(mae, _r(adv))
    # Expiry mark only when the data actually REACHES the expiry — a walk
    # ending at the edge of available history is still open, not expired.
    if post and last_close is not None \
            and post[-1]["t"] + 2 * SPAN_5M > expiry_ts:
        return {"r_gross": _r(last_close), "exit_kind": "expiry",
                "exit_ts": post[-1]["t"] + SPAN_5M, "mfe_r": mfe, "mae_r": mae}
    return None
