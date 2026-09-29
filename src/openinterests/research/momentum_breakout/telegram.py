"""THE TELEGRAM TEXTS OF MOMENTUM BREAKOUT SWING — pure.

Mandate §7 and the early UX review (v4). Values already on a plan fiche
(`record.py`) or a scan record (`run.py`) become message bodies; nothing
here reads, sends or decides. The two-press flow stays the production one:
the buttons « Approve trade » / « Reject » then « Confirm » / « Reject », the
60-second window and the decision records are the approval service's.

WHAT IS NEW: the short announcement of new plans, the card's content, the
+2R message of a taken trade, and the /scan reply. An empty scan sends
nothing (`announcement` returns None); a trailing raise sends nothing.

WHAT IS THE PRODUCTION'S, rebuilt here only because it names BTC: the
production `confirmation`, `decided` and `ended` print `MARKET` ("BTC-PERP")
on their market line. The versions below keep their exact shape — header,
one bullet « Loss at stop » (no target line, since a plan has none),
« ⏰ Confirm by », « No decision is recorded for #n yet. » (the plan's reference
follow already runs, so « Nothing is followed » would be false); the result line,
« pending — fee rate or funding not recorded yet » while a component is
missing — with the plan's own instrument.

NEVER IN A TEXT: a target, a partial exit, a forecast reward-to-risk, the
entry-to-stop distance (`stop_distance_pct` stays internal).

WIRED THROUGH A VIEW (step 4). The approval service renders a proposal from
its 23-field L4 fiche only, never from the plan store: `view(proposee)`
recovers from those fields what a card needs, and the card, confirmation,
decided and expired texts take that view. `view_from_fiche` builds the same
view from a plan fiche, so a text is the same whichever source it came
from. This module imports no registry writer: `machine/l4/rendering.py`
imports it.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from openinterests.research.paper.model import (fmt_r, fmt_usd, label, local_time,
                                                parse_utc, signal_number)
from openinterests.research.paper.telegram_text import (A_APPROUVER, A_CONFIRMER, APPROUVE,
                                                        NO_POSITION, NON_PRIS, NOT_DURABLE,
                                                        TERMINE, _b, _tete, esc)

from . import record as rec

PARIS = ZoneInfo("Europe/Paris")
NAME = "Momentum Breakout"
#: THE L4 IDENTITY of every Momentum Breakout proposal: the registry key
#: (`paper:<strategy>`, as the pilot's own) and the intention id prefix.
STRATEGY_ID = "paper:momentum-breakout-swing"
INTENTION_PREFIX = "paper-momentum-breakout-swing"
PLUS_2R = "+2R REACHED"
TRAILING_RULE = ("Trailing from +2R: the higher of the 4h 10 EMA and the lowest low of the "
                 "last three 4h candles; it never goes down.")
PENDING = "Result: pending — fee rate or funding not recorded yet"
DECIDED = ("Decided. Nothing is traded for you: once you have traded, declare "
           "your execution in the Journal.")
EXIT_WORDS = {"initial stop": "Initial stop", "trailing stop": "Trailing stop",
              "stop crossed during interruption": "Stop crossed during an interruption",
              "14-day limit": "14-day limit"}


def _s(at: str) -> int:
    """An ISO instant of a fiche, in seconds."""
    return rec.ms(at) // 1000


def _paris_ms(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).astimezone(PARIS) \
        .strftime("%a %-d %b, %H:%M")


def _paris(at: str) -> str:
    return _paris_ms(rec.ms(at))


def _market(v: dict, *, name: bool = False) -> str:
    """The market line; `v` is a plan fiche or a view, both carry `instrument`."""
    return esc(f"{v['instrument']}-PERP · LONG" + (f" · {NAME}" if name else ""))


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


# -- the view: what a card needs, from a plan fiche or from an L4 proposal ------

def view_from_fiche(fiche: dict) -> dict:
    s = fiche["score"]
    volume = Decimal(s["relative_volume_estimate"]["value"]).normalize()
    return {
        "instrument": fiche["instrument"], "entry": fiche["entry"]["price"],
        "stop": fiche["initial_stop"], "risk_pct": fiche["risk_pct"],
        "risk_ref_usd": fiche["risk_ref_usd"], "plus_2r": fiche["activation_2r_price"],
        "size": fiche["size_ref"], "expires_ms": rec.ms(fiche["signal_expires_at"]),
        "why": [f"Clean close above its 20-day high, volume ≈{volume}× average",
                f"Beats {s['comparator']} over 24 h and 7 days; Hyperliquid OI up since D−3"],
    }


_PLUS_2R_RE = re.compile(r"\+2R (\S+) starts a trailing stop")
_UNTIL_RE = re.compile(r"valid until (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)")


def view(proposee: dict) -> dict:
    """What every plan text needs, from the 23-field L4 fiche that
    `intention.fiche_for` wrote. A field it cannot read raises ValueError,
    never a plausible default."""
    plus = _PLUS_2R_RE.search(str(proposee["objective"]))
    until = _UNTIL_RE.search(str(proposee["objective"]))
    if not plus or not until:
        raise ValueError("objective does not carry +2R and its validity")
    risk = Decimal(str(proposee["risk_to_stop"]))
    capital = Decimal(str(proposee["funded_capital"]))
    why = [x[2:] for x in str(proposee["reason"]).split("\n")[1:] if x.startswith("• ")]
    if len(why) != 2 or capital <= 0:
        raise ValueError("reason or funded capital unreadable")
    return {
        "instrument": proposee["coin"], "entry": str(proposee["limit_px"]),
        "stop": str(proposee["stop_rule"]).split(" · ")[0],
        "risk_pct": str((risk / capital * 100).quantize(Decimal("0.01"))),
        "risk_ref_usd": str(risk), "plus_2r": plus.group(1),
        "size": str(proposee["quantity"]),
        "expires_ms": parse_utc(until.group(1)) * 1000, "why": why,
    }


def is_momentum(proposee) -> bool:
    return isinstance(proposee, dict) and proposee.get("strategy_id") == STRATEGY_ID


def number_of(proposee: dict) -> int:
    return signal_number(proposee["intention_id"])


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


def _card(v: dict, number: int, validity: str, approve_by_ts=None) -> str:
    plan = "\n".join([
        f"Entry        ≈ {v['entry']}",
        f"Stop           {v['stop']}",
        f"Risk at stop   {v['risk_pct']} % · 1R {_dollars(v['risk_ref_usd'])}",
        "               before fees and gaps",
        f"+2R            {v['plus_2r']}  trailing starts",
        f"Size           {v['size']}"])
    lines = [
        _b(f"{A_APPROUVER} · {label(number)}"),
        _market(v, name=True), "",
        *[esc(f"• {w}") for w in v["why"]],
        f"<pre>{esc(plan)}</pre>",
        esc(TRAILING_RULE),
        f"<i>{esc(validity)}</i>",
    ]
    if approve_by_ts is not None:
        lines += ["", f"⏰ Approve by {_b(local_time(approve_by_ts))}."]
    return "\n".join(lines)


def card(fiche: dict, number: int, *, approve_by_ts=None) -> str:
    """The plan to approve: why, the plan block, the trailing rule, its validity."""
    return _card(view_from_fiche(fiche), number,
                 f"Valid until {_paris(fiche['signal_expires_at'])} Paris.", approve_by_ts)


def card_view(v: dict, number: int) -> str:
    """The card the approval service shows: approving is possible until the
    signal expires, which is the proposal's own deadline (a date, since it
    is up to two days away)."""
    return _card(v, number, f"Approve before {_paris_ms(v['expires_ms'])} Paris, "
                            f"when the signal expires.")


def confirmation(fiche: dict, number: int, *, until_ts) -> str:
    """The production confirmation's content: the loss at stop and the deadline."""
    return confirmation_view(view_from_fiche(fiche), number, until_ts=until_ts)


def confirmation_view(v: dict, number: int, *, until_ts) -> str:
    n = label(number)
    return "\n".join([
        _b(f"{A_CONFIRMER} · {n}"), _market(v), "",
        esc(f"• Loss at stop: {fmt_usd(-Decimal(v['risk_ref_usd']))} (1 R), "
            f"before fees, funding and gaps"), "",
        f"⏰ Confirm by {_b(local_time(until_ts, seconds=True))}.",
        esc(f"No decision is recorded for {n} yet.")])


def decided_view(v: dict, number: int, *, approved: bool, durable: bool,
                 at_ts=None) -> str:
    """The production acknowledgement's shape, on the plan's instrument: an
    approval is a decision, not a trade."""
    n = label(number)
    quand = local_time(at_ts, seconds=True) if at_ts is not None else ""
    if not durable:
        return _tete("NOT RECORDED", n, quand) + "\n" + esc(NOT_DURABLE)
    if approved:
        return "\n".join([_tete(APPROUVE, n, quand), _market(v), "", esc(DECIDED)])
    return "\n".join([_tete(NON_PRIS, n, quand), _market(v), "",
                      esc(f"Rejected. {NO_POSITION}")])


def expired_view(v: dict, number: int, *, at_ts) -> str:
    """The card once its approval window closed without a decision."""
    return "\n".join([_tete(NON_PRIS, label(number), f"expired {_paris_ms(at_ts * 1000)}"),
                      _market(v), "",
                      esc(f"Not approved before the signal expired. {NO_POSITION}")])


# -- a taken trade ----------------------------------------------------------------

def plus_2r(fiche: dict, number: int) -> str:
    level = fiche["trailing"]["level"]
    now = (f"Trailing stop active, now {level}." if level is not None
           else "Trailing stop active from the next 4h close.")
    return "\n".join([
        _b(f"{PLUS_2R} · {label(number)}"), _market(fiche), "",
        esc(f"{now} It only moves up; you won't get a message each time it does.")])


def ended(fiche: dict, number: int, *, url=None, which: str = "trade_result",
          page: "str | None" = None) -> str:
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
        target = page or f"trade-{int(number)}.html"
        text += (f'\n\n<a href="{esc(str(url).rstrip("/"))}/{esc(target)}">'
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
