"""THE TELEGRAM TEXTS OF MOMENTUM BREAKOUT SWING — pure.

Mandate §7 and the early UX review (v4). Values already on a plan fiche
(`record.py`) or a scan record (`run.py`) become message bodies; nothing
here reads, sends or decides. The two-press flow stays the production one:
the buttons « Approve trade » / « Reject » then « Confirm » / « Reject », the
60-second window and the decision records are the approval service's.

WHAT IS NEW: the scan list — ONE message per scan with candidates, every
instrument that passed the filters by score, the plans proposed apart from
the candidates with no plan, and one button per plan still to decide — the
short card a button opens, the +2R message of a taken trade, and the /scan
reply. An empty scan sends nothing; a trailing raise sends nothing
(Vincent, 2026-09-30: the overview first, a card only when chosen).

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
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from openinterests.research.paper.model import (fmt_r, fmt_usd, label, local_time,
                                                parse_utc, signal_number)
from openinterests.research.paper.telegram_text import NOT_DURABLE, TERMINE, _b, _tete, esc

from . import record as rec

PARIS = ZoneInfo("Europe/Paris")
NAME = "Momentum Breakout"
#: THE L4 IDENTITY of every Momentum Breakout proposal: the registry key
#: (`paper:<strategy>`, as the pilot's own) and the intention id prefix.
STRATEGY_ID = "paper:momentum-breakout-swing"
INTENTION_PREFIX = "paper-momentum-breakout-swing"
PLUS_2R = "+2R REACHED"
PENDING = "Result: pending — fee rate or funding not recorded yet"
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

BY_QUALITY = "by setup quality"


def view_from_fiche(fiche: dict, explained=None, rules_url=None) -> dict:
    """The view of a plan fiche; `explained` is its `facts.explain` entry."""
    return {
        "instrument": fiche["instrument"], "score": fiche["score"]["total"],
        "rank": explained["rank"] if explained else None,
        "of": explained["of"] if explained else None,
        "facts": list(explained["facts"]) if explained else [],
        "entry": fiche["entry"]["price"],
        "stop": fiche["initial_stop"], "risk_pct": fiche["risk_pct"],
        "risk_ref_usd": fiche["risk_ref_usd"], "capital": fiche["reference_capital_usd"],
        "plus_2r": fiche["activation_2r_price"],
        "size": fiche["size_ref"], "expires_ms": rec.ms(fiche["signal_expires_at"]),
        "ref_ms": rec.ms(fiche["entry"]["at"]), "rules_url": rules_url,
    }


_PLUS_2R_RE = re.compile(r"\+2R (\S+) starts a trailing stop")
_UNTIL_RE = re.compile(r"valid until (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)")
_RULES_RE = re.compile(r" · rules (\S+) · plan ")
_HEAD_RE = re.compile(r" · rank (\d+)/(\d+) " + BY_QUALITY + r" · score (\S+)$")


def view(proposee: dict) -> dict:
    """What every plan text needs, from the 23-field L4 fiche that
    `intention.fiche_for` wrote. A field it cannot read raises ValueError,
    never a plausible default."""
    plus = _PLUS_2R_RE.search(str(proposee["objective"]))
    until = _UNTIL_RE.search(str(proposee["objective"]))
    if not plus or not until:
        raise ValueError("objective does not carry +2R and its validity")
    rules = _RULES_RE.search(str(proposee["objective"]))
    risk = Decimal(str(proposee["risk_to_stop"]))
    capital = Decimal(str(proposee["funded_capital"]))
    lines = str(proposee["reason"]).split("\n")
    head = _HEAD_RE.search(lines[0])
    facts = [x[2:] for x in lines[1:] if x.startswith("• ")]
    if not head or not 1 <= len(facts) <= 2 or capital <= 0:
        raise ValueError("reason or funded capital unreadable")
    return {
        "instrument": proposee["coin"], "score": head.group(3),
        "rank": int(head.group(1)), "of": int(head.group(2)), "facts": facts,
        "entry": str(proposee["limit_px"]),
        "stop": str(proposee["stop_rule"]).split(" · ")[0],
        "risk_pct": str((risk / capital * 100).quantize(Decimal("0.01"))),
        "risk_ref_usd": str(risk), "capital": str(capital), "plus_2r": plus.group(1),
        "size": str(proposee["quantity"]),
        "expires_ms": parse_utc(until.group(1)) * 1000,
        "ref_ms": parse_utc(proposee["not_before"]) * 1000,
        "rules_url": rules.group(1) if rules else None,
    }


def is_momentum(proposee) -> bool:
    return isinstance(proposee, dict) and proposee.get("strategy_id") == STRATEGY_ID


def number_of(proposee: dict) -> int:
    return signal_number(proposee["intention_id"])


def _deadline(t_ms: int, ref_ms: int) -> str:
    """An hour alone on the day it is read, the day with it otherwise."""
    day = datetime.fromtimestamp(ref_ms / 1000, timezone.utc).astimezone(PARIS).date()
    at = datetime.fromtimestamp(t_ms / 1000, timezone.utc).astimezone(PARIS)
    return at.strftime("%H:%M") if at.date() == day else at.strftime("%a %-d %b, %H:%M")


def _score(score) -> str:
    """The score as a whole number out of 100: a decimal is noise to choose."""
    return f"{Decimal(str(score)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)}/100"


# -- the scan list: one message per scan with candidates -------------------------

#: THE GESTURE THAT OPENS A PLAN'S CARD from its button on the list; the
#: approval service answers it (`machine/l4/cards.py`).
OPEN = "o"
BEYOND = "beyond the 6 plans of a scan"
#: A plan's state on the list, in words. The folded card, not the list, says
#: that no order was sent: the state is not repeated in two messages.
STATES = {"to decide": "to decide", "approved": "approved", "rejected": "rejected",
          "expired": "expired"}
#: The recorded reasons, short enough for one line each.
SHORT = {"stop beyond 10 %": "stop > 10 %", "plan already active": "plan already active",
         BEYOND: "beyond the top 6",
         "not sent: the reference follow did not take it": "follow not started",
         "not sent: the signal expired first": "signal expired"}
_OPENING = re.compile(r"^(.*?) · .*\((\d\d:\d\d) Paris\)$")


def _opening(label_: str) -> str:
    """« US open · Wed 30 Sep, 09:30 New York (15:30 Paris) » → « US open · 15:30 Paris »."""
    m = _OPENING.match(label_)
    return f"{m.group(1)} · {m.group(2)} Paris" if m else label_


def scan_list(scan: dict, rows: list, *, url=None) -> str:
    """Every instrument that passed the filters, for choosing what to open:
    how many plans and how many still to decide, the plans ranked by setup
    quality — rank, coin, score, ONE fact, state — then the candidates with
    no plan, one per line with the recorded reason.

    ONE DEADLINE, NAMED ONCE when the plans still to decide share it (the
    same scan's plans do): each plan can be approved until its signal
    expires. Should they differ, each plan says its own, and the head none.
    `rows` are in rank order: `coin`, `score`, `number` (None for a
    candidate), `state`, `reason`, `expires_ms`, and for a plan `rank`,
    `of`, `facts`."""
    plans = sorted((r for r in rows if r["number"] is not None), key=lambda r: r["rank"])
    others = [r for r in rows if r["number"] is None]
    open_ = [r for r in plans if r["state"] == "to decide"]
    shared = len({r["expires_ms"] for r in open_}) == 1
    lines = [_b(NAME), esc(_opening(scan["label"])), ""]
    if open_:
        head = f"{_plans(len(plans))} · {len(open_)} to decide"
        lines.append(esc(head) + (
            f" · ⏰ by {_b(_deadline(open_[0]['expires_ms'], scan['decision_ms']))}"
            if shared else ""))
    elif plans:
        lines.append(esc(f"{_plans(len(plans))} · all decided"))
    else:
        lines.append(esc(f"No plan · {len(others)} candidate{'' if len(others) == 1 else 's'}"))
    if plans:
        lines += ["", _b(f"Plans, ranked {BY_QUALITY}")]
    for r in plans:
        state = STATES[r["state"]]
        if r["state"] == "to decide" and not shared:
            state += f" by {_deadline(r['expires_ms'], scan['decision_ms'])}"
        lines += ["", _b(f"{r['rank']} · {r['coin']}") + esc(f" · {_score(r['score'])}"),
                  esc(" · ".join([*r["facts"][:1], state]))]
    if others:
        lines += ["", _b("No plan")]
        lines += [esc(f"{r['coin']} · {SHORT.get(r['reason'], r['reason'])}") for r in others]
    if url:
        lines += ["", f'<a href="{esc(str(url).rstrip("/"))}/scan-{esc(scan["scan_id"])}.html">'
                      f"Screener ›</a>"]
    return "\n".join(lines)


def _plans(n: int) -> str:
    return f"{n} plan{'' if n == 1 else 's'}"


def list_keyboard(rows: list) -> "dict | None":
    """One button per plan still to decide, in rank order, two per line. The
    coin names it: the plan's number is on its card, where it is decided."""
    plans = sorted((r for r in rows if r["number"] is not None and r["state"] == "to decide"),
                   key=lambda r: r["rank"])
    boutons = [{"text": f"Open {r['coin']}", "callback_data": f"{OPEN}:{r['nonce']}"}
               for r in plans]
    if not boutons:
        return None
    return {"inline_keyboard": [boutons[i:i + 2] for i in range(0, len(boutons), 2)]}


# -- the card, opened on demand ----------------------------------------------------

def _capital(amount: str) -> str:
    return f"${Decimal(amount).quantize(Decimal('1')):,}"


def _card(v: dict, number: int) -> str:
    """Three questions, in order — at what price, for what risk, what next —
    then the deadline right above the buttons: the same one the list names,
    the signal's expiry. The detailed trailing rule lives on the strategy
    page the card links to."""
    head = f"Rank {v['rank']}/{v['of']} · {_score(v['score'])}" if v["rank"] \
        else _score(v["score"])
    if v["facts"]:
        head += f" · {v['facts'][0]}"
    deadline = f"⏰ Decide by {_b(_deadline(v['expires_ms'], v['ref_ms']))}"
    if v.get("rules_url"):
        deadline += f' · <a href="{esc(v["rules_url"])}">Trailing rule ›</a>'
    return "\n".join([
        _b(f"{label(number)} {v['instrument']} · LONG"), esc(head), "",
        esc(f"Ref. entry {v['entry']} · Stop {v['stop']}"),
        esc(f"Risk {_dollars(v['risk_ref_usd'])} · {v['risk_pct']} % of "
            f"{_capital(v['capital'])}"),
        f"<i>{esc('before fees and gaps')}</i>", "",
        esc(f"+2R {v['plus_2r']}: trailing stop starts, nothing sold"), "",
        deadline])


def card(fiche: dict, number: int, explained=None, rules_url=None) -> str:
    """The card of a plan fiche — the same text the approval service shows."""
    return _card(view_from_fiche(fiche, explained, rules_url), number)


def card_view(v: dict, number: int) -> str:
    """The card the approval service sends when its button is pressed."""
    return _card(v, number)


def confirmation(fiche: dict, number: int, *, until_ts) -> str:
    """The second screen: the loss at the stop and the 60-second window."""
    return confirmation_view(view_from_fiche(fiche), number, until_ts=until_ts)


def confirmation_view(v: dict, number: int, *, until_ts) -> str:
    """ITS OWN WINDOW, NAMED AS SUCH: 60 seconds from Approve, not the
    signal's expiry the card and the list name."""
    n = label(number)
    return "\n".join([
        _b(f"Confirm {n} {v['instrument']}?"),
        esc(f"Loss at stop {fmt_usd(-Decimal(v['risk_ref_usd']))} (1R), "
            f"before fees, funding and gaps"),
        f"⏰ Confirm within 60 s, by {_b(local_time(until_ts, seconds=True))}",
        esc(f"No decision is recorded for {n} yet.")])


def decided_view(v: dict, number: int, *, approved: bool, durable: bool,
                 at_ts=None) -> str:
    """The card folded to its decision: an approval is a decision, never a
    trade — it says that no order was sent."""
    n = label(number)
    quand = local_time(at_ts, seconds=True) if at_ts is not None else ""
    if not durable:
        return _tete("NOT RECORDED", n, quand) + "\n" + esc(NOT_DURABLE)
    if approved:
        return "\n".join([_b(f"{n} {v['instrument']} · approved"),
                          esc("No order sent. Once traded, declare it in the Journal.")])
    return _b(f"{n} {v['instrument']} · rejected") + esc(" · no position")


def expired_view(v: dict, number: int, *, at_ts) -> str:
    """The card folded once its window closed without a decision."""
    return (_b(f"{label(number)} {v['instrument']} · expired "
               f"{_deadline(at_ts * 1000, at_ts * 1000)}") + esc(" · no position"))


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
