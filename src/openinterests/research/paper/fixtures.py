"""TEST SCENARIOS — a synthetic journal, the same engine, marked Test everywhere.

The rare journeys of the validation session (a stop, an exit by the rule, a
rejection with its reason, an expiry, an invalidation, a status unknown, a
pause) cannot be waited for on the live market. This module writes, offline
and deterministically, the INPUT lines a pilot would have recorded over a
synthetic BTC series and a scripted set of decisions, then lets the one
engine derive everything. The site built from it says TEST on every page and
never touches the live journal or the approval registries.

`Partially filled` and `Stop not confirmed` are interface fixtures only: they
cannot occur in paper, and the dashboard renders them from `STATE_FIXTURES`.
"""
from __future__ import annotations

import math

from ..machine.l4.intention import sealed
from . import derive as dv
from .model import APPROVED, DRIVER_V1, HOUR_S, REJECTED, driver, parse_utc

T0 = parse_utc("2026-09-08T00:00:00Z")
FIRST, LAST = 200, 352
HIDDEN = (349, 350, 351)
#: WHERE THE SEGMENT CHANGES. Before it, `driver-ema-v1` and its trades
#: without a target; from it, `driver-ema-v2` and its take profit. Nothing of
#: the first segment is rewritten — that is the point of the fixture.
V2_AT = T0 + 285 * HOUR_S
ADDRESS = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"
#: The scripted decision of each signal, by number: approve (with the mid
#: read at confirmation), reject with a reason, or nothing (it expires, or
#: the next cross invalidates it).
SCRIPT = {1: ("approve", None), 2: ("reject", "Market context"), 3: (None, None),
          4: ("approve", None), 5: (None, None), 6: ("approve", None),
          7: ("reject", "Risk"), 8: ("approve", None), 9: ("approve", None),
          10: ("approve", None)}


def closes(n=LAST + 1) -> list:
    """A sine around 100 000 (a cross every 18 h, stops out of reach), a
    two-hour crash at 262–263 — the long of 257 is stopped, and the short of
    263 is invalidated by the long of 264, the very next decision — then,
    under `driver-ema-v2`, a rally that reaches a 2 R take profit."""
    out = []
    for k in range(n):
        c = 100000 + 900 * math.sin(2 * math.pi * k / 36)
        if k in (262, 263):
            c -= 2600
        if k >= 300:
            c += 260 * (min(k, 324) - 299) - 700 * (min(k, 340) - 324 if k > 324 else 0) + 600 * max(0, k - 340)
        out.append(round(c))
    return out


def _candle(series, k):
    o = series[k - 1] if k else series[0]
    c = series[k]
    return [T0 + k * HOUR_S, str(o), str(max(o, c) + 40), str(min(o, c) - 40), str(c), "12.5"]


def journal(*, paused: bool = False, driver_bytes: bytes) -> list:
    """The input lines of the test journal, in recording order."""
    series = closes()
    st = dv.State(driver_bytes)
    lignes = []

    def rec(body):
        lignes.append(body)
        dv.apply(st, body)

    rec({"event": "run", "t": T0 + FIRST * HOUR_S + 70})
    rec({"event": "candles", "closed": [_candle(series, k) for k in range(FIRST)],
         "current_open": None, "t_read": T0 + FIRST * HOUR_S + 70, "source": "candleSnapshot"})
    for k in range(FIRST, LAST):
        now = T0 + (k + 1) * HOUR_S + 70
        vus = len(st.signals)
        rec({"event": "run", "t": now})
        if now >= V2_AT and st.driver == DRIVER_V1:
            #: THE PILOT OPENS THE SEGMENT, exactly as it does in production.
            rec({"event": "driver", "driver": driver(), "t": now})
        visibles = [_candle(series, j) for j in range(k + 1)
                    if j not in HIDDEN and T0 + j * HOUR_S not in st.candles]
        rec({"event": "candles", "closed": visibles,
             "current_open": [T0 + (k + 1) * HOUR_S, str(series[k])],
             "t_read": now, "source": "candleSnapshot"})
        rec({"event": "funding", "rates": [[T0 + (k + 1) * HOUR_S, "0.0000125"]],
             "t_read": now, "source": "fundingHistory"})
        rec({"event": "fees", "rate": "0.00045", "address": ADDRESS, "t_read": now,
             "source": "userFees.userCrossRate"})
        rec({"event": "mid", "price": str(series[k] + 30), "t_read": now, "source": "allMids"})
        rec({"event": "tick", "t": T0 + (k + 1) * HOUR_S, "at": now})
        for sig in st.signals[vus:]:
            fiche = sealed(dv.fiche_of(sig, now_ts=now, fees=st.fees[-1]))
            rec({"event": "proposed", "n": sig["n"], "intention_id": fiche["intention_id"],
                 "message_id": 9000 + sig["n"], "nonce": f"test-{sig['n']}",
                 "fiche": fiche, "t": now})
            geste, motif = SCRIPT.get(sig["n"], (None, None))
            quand = now + 200
            if geste == "approve":
                rec({"event": "run", "t": quand})
                rec({"event": "decided", "intention_id": fiche["intention_id"],
                     "decision": APPROVED, "seen_at": quand, "not_consumed": None,
                     "consumed": {"t": quand, "mid": {"price": str(series[k] + 45),
                                                      "t_read": quand, "source": "allMids"}}})
            elif geste == "reject":
                rec({"event": "run", "t": quand})
                rec({"event": "decided", "intention_id": fiche["intention_id"],
                     "decision": REJECTED, "seen_at": quand})
                rec({"event": "motif", "intention_id": fiche["intention_id"],
                     "motif": motif, "seen_at": quand + 30})
    if paused:
        fin = T0 + LAST * HOUR_S + 600
        rec({"event": "run", "t": fin})
        rec({"event": "l4_state", "verdict": "indéterminé",
             "why": "journal inconsistent (decisions.jsonl indéterminé)", "t": fin})
    return lignes


def snapshot(*, paused: bool = False, driver_bytes: bytes) -> dict:
    return dv.derive(journal(paused=paused, driver_bytes=driver_bytes), driver_bytes)


#: The two states that cannot occur in paper, as the UX canvas draws them.
STATE_FIXTURES = {
    "partial": {
        "title": "Partially filled — 0.0035 of 0.00584 BTC executed",
        "rows": [("Requested", "0.00584 BTC", "IOC limit 86 040"),
                 ("Executed", "0.0035 BTC · avg 85 651", "notional ≈ 300 $"),
                 ("Remaining", "0.00234 BTC · cancelled", "IOC · no retry before the next decision"),
                 ("Stop", "83 938 · covers 0.0035 BTC", "Paper stop active · −2 % from entry"),
                 ("Modelled loss at stop", "−6.0 $ · 0.60 R", "on the executed quantity"),
                 ("Automatic action", "None pending", "treated as a full position of 0.0035 BTC")],
        "status": "Partially filled", "risk": "−6.00 $", "risk_sub": "0.60 R on the executed quantity",
    },
    "stop-not-confirmed": {
        "title": "Position open — stop NOT confirmed",
        "rows": [("Position", "Open · BTC-PERP LONG 0.00584 BTC", "filled at 85 646"),
                 ("Stop", "83 933 · not acknowledged", "unprotected for 00:02:14"),
                 ("Safety action", "Re-sending stop · attempt 2 / 3", "started 2 min ago"),
                 ("Next escalation", "at 3 min", "reduce-only flat, then System paused"),
                 ("Action expected", "None from you", "the system closes the position itself if the stop is not confirmed"),
                 ("Risk to stops", "Unbounded", "Not protected · a position without a confirmed stop")],
        "status": "Not protected · stop not confirmed", "risk": "Unbounded", "risk_sub": "1 position not protected",
    },
}
