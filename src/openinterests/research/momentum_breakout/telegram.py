"""THE TELEGRAM TEXTS OF MOMENTUM BREAKOUT SWING — pure, not wired.

Mandate §7 and the early UX review (v4). Values already on a plan fiche
(`record.py`) or a scan record (`run.py`) become message bodies; nothing
here reads, sends or decides. The two-press flow stays the production one:
the buttons « Approve trade » / « Reject » then « Confirm » / « Reject », the
60-second window and the decision records are the approval service's.

WHAT IS NEW: the short announcement of new plans, the card's content, the
+2R message of a taken trade, and the /scan reply. An empty scan sends
nothing (`announcement` returns None); a trailing raise sends nothing.

WHAT IS THE PRODUCTION'S, rebuilt here only because it names BTC: the
production `confirmation` and `ended` print `MARKET` ("BTC-PERP") on their
market line. `confirmation` and `ended` below keep their exact shape —
header, one bullet « Loss at stop » (no target line, since a plan has
none), « ⏰ Confirm by », « Nothing is followed for #n yet. »; the result
line, « pending — fee rate or funding not recorded yet » while a component
is missing — with the plan's own instrument.

NEVER IN A TEXT: a target, a partial exit, a forecast reward-to-risk, the
entry-to-stop distance (`stop_distance_pct` stays internal).
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from openinterests.research.paper.model import fmt_r, fmt_usd, label, local_time
from openinterests.research.paper.telegram_text import (A_APPROUVER, A_CONFIRMER, TERMINE,
                                                        _b, esc)

from . import record as rec

PARIS = ZoneInfo("Europe/Paris")
NAME = "Momentum Breakout"
PLUS_2R = "+2R REACHED"
TRAILING_RULE = ("Trailing from +2R: the higher of the 4h 10 EMA and the lowest low of the "
                 "last three 4h candles; it never goes down.")
PENDING = "Result: pending — fee rate or funding not recorded yet"
EXIT_WORDS = {"initial stop": "Initial stop", "trailing stop": "Trailing stop",
              "stop crossed during interruption": "Stop crossed during an interruption",
              "14-day limit": "14-day limit"}


def _s(at: str) -> int:
    """An ISO instant of a fiche, in seconds."""
    return rec.ms(at) // 1000


def _paris(at: str) -> str:
    return datetime.fromtimestamp(rec.ms(at) / 1000, timezone.utc).astimezone(PARIS) \
        .strftime("%a %-d %b, %H:%M")


def _market(fiche: dict, *, name: bool = False) -> str:
    return esc(f"{fiche['instrument']}-PERP · LONG" + (f" · {NAME}" if name else ""))


def _dollars(amount: str) -> str:
    """`75.00` → `$75`, `74.70` → `$74.70`: whole dollars read without cents."""
    q = Decimal(amount).quantize(Decimal("0.01"))
    return f"${q:.0f}" if q == q.to_integral_value() else f"${q:.2f}"


def held(seconds: int) -> str:
    """Minutes, then hours, then days from 48 hours: a swing is read in days."""
    if seconds < 3600:
        return f"{max(1, round(seconds / 60))} min"
    if seconds < 48 * 3600:
        return f"{round(seconds / 3600)} h"
    return f"{seconds // 86400} d"


# -- new plans ------------------------------------------------------------------

def announcement(scan: dict, fiches: list) -> "str | None":
    """The short announcement of a scan's new plans; None when there are none."""
    if not fiches:
        return None
    ordered = sorted(fiches, key=lambda f: f["rank"])
    names = ", ".join(f"{f['instrument']} (score {f['score']['total']})" for f in ordered)
    n = len(ordered)
    return (_b(f"{NAME} · {scan['label']}") + "\n"
            + esc(f"{n} new plan{'s' if n > 1 else ''}: {names}. "
                  f"The card{'s follow' if n > 1 else ' follows'}."))


def card(fiche: dict, number: int, *, approve_by_ts=None) -> str:
    """The plan to approve: why, the plan block, the trailing rule, its validity."""
    s = fiche["score"]
    volume = Decimal(s["relative_volume_estimate"]["value"]).normalize()
    valid = f"Valid until {_paris(fiche['signal_expires_at'])} Paris."
    plan = "\n".join([
        f"Entry        ≈ {fiche['entry']['price']}",
        f"Stop           {fiche['initial_stop']}",
        f"Risk at stop   {fiche['risk_pct']} % · 1R {_dollars(fiche['risk_ref_usd'])}",
        "               before fees and gaps",
        f"+2R            {fiche['activation_2r_price']}  trailing starts",
        f"Size           {fiche['size_ref']}"])
    lines = [
        _b(f"{A_APPROUVER} · {label(number)}"),
        _market(fiche, name=True), "",
        esc(f"• Clean close above its 20-day high, volume ≈{volume}× average"),
        esc(f"• Beats {s['comparator']} over 24 h and 7 days; Hyperliquid OI up since D−3"),
        f"<pre>{esc(plan)}</pre>",
        esc(TRAILING_RULE),
        f"<i>{esc(valid)}</i>",
    ]
    if approve_by_ts is not None:
        lines += ["", f"⏰ Approve by {_b(local_time(approve_by_ts))}."]
    return "\n".join(lines)


def confirmation(fiche: dict, number: int, *, until_ts) -> str:
    """The production confirmation's content: the loss at stop and the deadline."""
    n = label(number)
    return "\n".join([
        _b(f"{A_CONFIRMER} · {n}"), _market(fiche), "",
        esc(f"• Loss at stop: {fmt_usd(-Decimal(fiche['risk_ref_usd']))} (1 R), "
            f"before fees, funding and gaps"), "",
        f"⏰ Confirm by {_b(local_time(until_ts, seconds=True))}.",
        esc(f"Nothing is followed for {n} yet.")])


# -- a taken trade ----------------------------------------------------------------

def plus_2r(fiche: dict, number: int) -> str:
    level = fiche["trailing"]["level"]
    now = (f"Trailing stop active, now {level}." if level is not None
           else "Trailing stop active from the next 4h close.")
    return "\n".join([
        _b(f"{PLUS_2R} · {label(number)}"), _market(fiche), "",
        esc(f"{now} It only moves up; you won't get a message each time it does.")])


def ended(fiche: dict, number: int, *, url=None, which: str = "trade_result") -> str:
    """The end of a taken trade (or, with `which="result"`, of the plan's
    reference outcome): the result as it stands, never a final R invented."""
    result = fiche[which]
    exit_ = result["exit"]
    cause = EXIT_WORDS[exit_["reason"]]
    if result["state"] == "final":
        line = f"Result: {fmt_usd(result['net_usd'])} ({fmt_r(result['final_r_net'])})"
    elif result["state"] == "incomplete":
        line = f"Result: incomplete — {result['incomplete_reason']}"
    else:
        line = PENDING
    declared = fiche["execution"]["declared"]
    start = declared["at"] if which == "trade_result" and declared else fiche["entry"]["at"]
    lines = [_b(f"{TERMINE} · {cause} · {label(number)}"), _market(fiche, name=True), "",
             esc(line),
             esc(f"{cause} at {exit_['price']} · {local_time(_s(exit_['at']), seconds=True)}"
                 f" · held {held(_s(exit_['at']) - _s(start))}")]
    text = "\n".join(lines)
    if url:
        text += (f'\n\n<a href="{esc(str(url).rstrip("/"))}/trade-{int(number)}.html">'
                 f'View trade ›</a>')
    return text


# -- /scan -------------------------------------------------------------------------

def scan_reply(scan: "dict | None") -> str:
    """The /scan answer: the latest dated result, never a new scan."""
    if scan is None:
        return "No scan yet. The first runs at the next opening."
    n, plans = len(scan["candidates"]), scan.get("plans_issued", 0)
    if n == 0:
        what = "no candidate"
    else:
        what = (f"{n} candidate{'s' if n > 1 else ''}, "
                f"{plans} plan{'' if plans == 1 else 's'}")
    return esc(f"Latest scan: {scan['label']} · {what}. Details on the dashboard.")
