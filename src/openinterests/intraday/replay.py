"""The intraday-2.0 managed walk — ONE implementation for gate and live.

The gate replays setups through this function on Binance 5m history; the
live resolver imports the SAME function when the product launches (round-2
amendment: "the replay and live must share one rule or the gate lies").

PHASE 1a (roadmap v4): management is EXTRACTED into a policy object
(`openinterests.intraday.policy.PolicyV1`) passed as an argument. The
walk keeps everything mechanical — candle windowing, R conversion,
stop/target geometry, MFE/MAE bookkeeping, the expiry mark — and asks the
policy for every management decision, at the exact points the inline code
used to decide. Invariant 2 is untouched: this stays the one resolution
function imported by the gate (veto22) and the live resolver, with no
conditional branch on the mode. `mgmt=` keeps working and builds a
PolicyV1 — the callers (resolver's hashed card management, veto22's
UNMANAGED) did not move.

The management itself (unchanged, now stated in policy.py): BE — stop to
entry+0.1R on a 5m CLOSE at/beyond entry+1R (the moving candle's own dip
is not an exit); time-scratch — exit at market when no 5m close ≥
entry+0.5R printed within 3h of entry (strict window: a close after a
data gap spanning the deadline cannot retroactively cancel the owed
scratch). Intrabar order, fixed (round-3): stop, then scratch, then
target, then the BE move — conservative, identical in replay and live.
Each rule carries its own kill criterion at N=30 intraday fills; BE-only
and partial-at-+1R run as virtual arms at readout, from the raw
excursions this walk preserves.
"""
from __future__ import annotations

from openinterests.intraday.policy import MGMT, PolicyV1  # noqa: F401 — MGMT re-exported
from openinterests.intraday.session import SPAN_5M

#: Frozen product friction, subtracted per FILL at analysis time (never
#: baked into r_gross — a gross-vs-net mismatch between arms is a
#: fabricated edge).
FRICTION_R = 0.20


def walk(setup: dict, candles: list, expiry_ts: int,
         mgmt: "dict | None" = None, policy=None) -> "dict | None":
    """Resolve one setup over 5m candles. The setup's entry IS the close
    of its signal candle (5m-close fill semantics from birth — "touch"
    never applies), so the walk starts at the first candle opening at or
    after `setup["ts"]`. Returns {r_gross, exit_kind, exit_ts, mfe_r,
    mae_r} or None while the trade is still open at the data's edge.

    exit_kind: stop | be | scratch | target | expiry.

    `policy` wins over `mgmt`; absent both, PolicyV1 with its defaults —
    exactly the old behavior.
    """
    pol = policy if policy is not None else PolicyV1(mgmt)
    entry, stop, target = setup["entry"], setup["stop"], setup["target"]
    sign = 1.0 if setup["direction"] == "long" else -1.0
    risk = abs(entry - stop)
    if not risk:
        return None
    t0 = setup["ts"]
    post = [c for c in candles if c["t"] >= t0 and c["t"] + SPAN_5M <= expiry_ts]

    def _r(px: float) -> float:
        return round(sign * (px - entry) / risk, 4)

    cur_stop = stop
    st = pol.open(t0)
    mfe = mae = 0.0
    last_close = None
    for c in post:
        end = c["t"] + SPAN_5M
        fav = float(c["h"]) if sign > 0 else float(c["l"])
        adv = float(c["l"]) if sign > 0 else float(c["h"])
        close = float(c["c"])
        last_close = close
        pol.note_close(st, _r(close), end)
        if sign * (adv - cur_stop) <= 0:
            return {"r_gross": _r(cur_stop), "exit_kind": pol.stop_kind(st),
                    "exit_ts": end, "mfe_r": mfe, "mae_r": min(mae, _r(cur_stop))}
        if pol.scratch_due(st, end):
            return {"r_gross": _r(close), "exit_kind": "scratch",
                    "exit_ts": end, "mfe_r": max(mfe, 0.0), "mae_r": mae}
        if sign * (fav - target) >= 0:
            return {"r_gross": _r(target), "exit_kind": "target",
                    "exit_ts": end, "mfe_r": max(mfe, _r(target)), "mae_r": mae}
        off = pol.stop_offset_r(st, _r(close))
        if off is not None:
            cur_stop = entry + sign * off * risk
        mfe, mae = max(mfe, _r(fav)), min(mae, _r(adv))
    # Expiry mark only when the data actually REACHES the expiry — a walk
    # ending at the edge of available history is still open, not expired.
    if post and last_close is not None \
            and post[-1]["t"] + 2 * SPAN_5M > expiry_ts:
        return {"r_gross": _r(last_close), "exit_kind": "expiry",
                "exit_ts": post[-1]["t"] + SPAN_5M, "mfe_r": mfe, "mae_r": mae}
    return None
