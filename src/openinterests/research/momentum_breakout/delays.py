"""THE DELAY RECORD OF RULES-v3 RECOMMENDATIONS — read-only, pure.

Vincent, 2026-10-01: once rules v3 run, record in normal operation how long
each step takes and which plans became impossible to execute. For each
rules-v3 plan, from what the system already writes:

    signal close (the 4h candle)  → candle served by Hyperliquid (detection
    record) → detection read → plan written → sent in Telegram → card
    opened → decision → execution declared

with, apart, the entry's closure at the pivot and the first mark above the
maximum price (the follow), and whether the plan was still executable when
it was decided. The decision instant is the notifier's (within a minute of
the press); an instant not recorded reads None, never estimated.

`reads(ledger_lines)` measures the shared read budget from its ledger: the
heaviest rolling minute and each reader's total.
"""
from __future__ import annotations

from . import record as rec


def _ms(text):
    return None if text is None else rec.ms(text)


def _s(a, b):
    """Seconds from a to b, or None when either is unknown."""
    return None if a is None or b is None else round((b - a) / 1000, 1)


def plan_row(fiche: dict, scan: "dict | None", card_at: "int | None") -> dict:
    s, w = fiche["signal"], fiche["entry_window"]
    close = _ms(s["close_at"])
    served = (scan or {}).get("reads", {}).get("candle_served_ms")
    detected, written = _ms(fiche["scan_at"]), _ms(fiche["entry"]["at"])
    sent = _ms((fiche["approval"] or {}).get("sent_at"))
    decided = _ms(fiche["decision"]["at"])
    declared = fiche["execution"]["declared"]
    filled = _ms(declared["at"]) if declared else None
    closed = _ms(w["closed_at"])
    if fiche["decision"]["choice"] == "pending":
        at_decision = "not decided"
    elif closed is not None and decided is not None and closed <= decided:
        at_decision = "entry already closed at the pivot"
    else:
        at_decision = "executable as far as recorded"
    return {
        "plan_id": fiche["plan_id"], "coin": fiche["instrument"],
        "choice": fiche["decision"]["choice"],
        "close_to_served_s": _s(close, served), "close_to_detected_s": _s(close, detected),
        "close_to_written_s": _s(close, written), "close_to_sent_s": _s(close, sent),
        "sent_to_opened_s": _s(sent, card_at), "opened_to_decided_s": _s(card_at, decided),
        "close_to_decided_s": _s(close, decided), "decided_to_filled_s": _s(decided, filled),
        "entry_closed_after_s": _s(close, closed),
        "first_above_max_after_s": _s(close, _ms(w["first_above_max_at"])),
        "at_decision": at_decision,
        "off_plan": (declared or {}).get("off_plan") or [],
    }


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def summary(rows: list) -> dict:
    keys = ("close_to_served_s", "close_to_detected_s", "close_to_written_s",
            "close_to_sent_s", "sent_to_opened_s", "opened_to_decided_s",
            "close_to_decided_s", "decided_to_filled_s")
    return {
        "plans": len(rows),
        "median": {k: _median(r[k] for r in rows) for k in keys},
        "never_opened": sum(1 for r in rows if r["sent_to_opened_s"] is None),
        "entry_closed": sum(1 for r in rows if r["entry_closed_after_s"] is not None),
        "decided_after_closure": sum(1 for r in rows
                                     if r["at_decision"] == "entry already closed at the pivot"),
        "went_above_max": sum(1 for r in rows if r["first_above_max_after_s"] is not None),
        "off_plan_fills": sum(1 for r in rows if r["off_plan"]),
    }


def reads(lines: list) -> dict:
    """The heaviest rolling minute of the shared budget and each reader's total."""
    spends = sorted((float(x["t"]), int(x["w"]), x["who"]) for x in lines)
    peak, at, j, window = 0, None, 0, 0
    for i, (t, w, _who) in enumerate(spends):
        window += w
        while spends[j][0] <= t - 60:
            window -= spends[j][1]
            j += 1
        if window > peak:
            peak, at = window, t
    totals = {}
    for _t, w, who in spends:
        totals[who] = totals.get(who, 0) + w
    return {"peak_minute_weight": peak, "peak_at": at, "by_reader": totals,
            "total": sum(totals.values())}
