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

BY_QUALITY = "by setup quality"
#: SAID ONCE ON EVERY LIST (Vincent, 2026-09-30): the ranking is the setup's
#: quality under the rules, not a forecast of the result.
NOT_A_FORECAST = "Ranked by setup quality under the rules; this does not forecast the final R."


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


def _out_of_100(score) -> str:
    return f"{score}/100"


# -- the scan list: one message per scan with candidates -------------------------

#: THE GESTURE THAT OPENS A PLAN'S CARD from its button on the list; the
#: approval service answers it (`machine/l4/cards.py`).
OPEN = "o"
BEYOND = "beyond the 6 plans of a scan"
STATES = {"to decide": "", "approved": " · approved", "rejected": " · rejected",
          "expired": " · expired"}


def _plans(n: int) -> str:
    return f"{n} plan{'' if n == 1 else 's'}"


def scan_list(scan: dict, rows: list, *, url=None) -> str:
    """Every instrument that passed the filters: the plans by setup quality —
    rank, score, the facts that explain it, state — then the candidates with
    no plan and the recorded reason. `rows` are in rank order: `coin`,
    `score`, `number` (None for a candidate), `state`, `reason`,
    `expires_ms`, and for a plan `rank`, `of`, `facts`."""
    plans = sorted((r for r in rows if r["number"] is not None), key=lambda r: r["rank"])
    others = [r for r in rows if r["number"] is None]
    open_ = [r for r in plans if r["state"] == "to decide"]
    n = len(rows)
    count = (f"{n} instrument{'s pass' if n > 1 else ' passes'} the filters · "
             + (f"{_plans(len(open_))} to decide" if open_ else
                "no plan left to decide" if plans else "no plan"))
    lines = [_b(f"{NAME} · {scan['label']}"), esc(count)]
    if plans:
        lines += ["", _b(f"Plans, {BY_QUALITY}")]
        for r in plans:
            lines.append(_b(f"{r['rank']}/{r['of']} · #{r['number']} {r['coin']}")
                         + esc(f" · {_out_of_100(r['score'])}{STATES[r['state']]}"))
            lines += [esc(x) for x in r["facts"]]
        lines.append(f"<i>{esc(NOT_A_FORECAST)}</i>")
    if others:
        lines += ["", _b("Candidates, no plan")]
        lines += [esc(f"• {r['coin']} · {_out_of_100(r['score'])} · {r['reason']}")
                  for r in others]
    if open_:
        until = min(r["expires_ms"] for r in open_)
        lines += ["", f"⏰ Decide by {_b(_deadline(until, scan['decision_ms']))} Paris"]
    if url:
        lines += [f'<a href="{esc(str(url).rstrip("/"))}/scan-{esc(scan["scan_id"])}.html">'
                  f"Details in the Screener ›</a>"]
    return "\n".join(lines)


def list_keyboard(rows: list) -> "dict | None":
    """One button per plan still to decide, in rank order, two per line."""
    plans = sorted((r for r in rows if r["number"] is not None and r["state"] == "to decide"),
                   key=lambda r: r["rank"])
    boutons = [{"text": f"#{r['number']} {r['coin']} ›",
                "callback_data": f"{OPEN}:{r['nonce']}"} for r in plans]
    if not boutons:
        return None
    return {"inline_keyboard": [boutons[i:i + 2] for i in range(0, len(boutons), 2)]}


# -- the card, opened on demand ----------------------------------------------------

def _capital(amount: str) -> str:
    return f"${Decimal(amount).quantize(Decimal('1')):,}"


def _card(v: dict, number: int) -> str:
    """Read at a glance: why it ranks there, then entry, stop, the plan's own
    risk at the stop, what +2R does, the deadline. The detailed trailing rule
    lives on the strategy page the card links to."""
    head = esc(f"{v['instrument']}-PERP · LONG · {_out_of_100(v['score'])}")
    if v["rank"] is not None:
        head += esc(f" · rank {v['rank']}/{v['of']}")
    lines = [_b(f"{A_APPROUVER} · {label(number)}"), head,
             *[esc(x) for x in v["facts"]], "",
             f"<b>Entry</b> ≈ {esc(v['entry'])} {esc('(reference plan)')}",
             f"<b>Stop</b> {esc(v['stop'])}",
             f"<b>Risk at stop</b> {esc(_dollars(v['risk_ref_usd']))} · "
             f"{esc(v['risk_pct'])} % of {esc(_capital(v['capital']))}, before fees and gaps",
             f"<b>+2R</b> {esc(v['plus_2r'])}: trailing stop starts, nothing is sold",
             f"⏰ Approve by {_b(_deadline(v['expires_ms'], v['ref_ms']))} Paris"]
    if v.get("rules_url"):
        lines += ["", f'<a href="{esc(v["rules_url"])}">Trailing rule ›</a>']
    return "\n".join(lines)


def card(fiche: dict, number: int, explained=None, rules_url=None) -> str:
    """The card of a plan fiche — the same text the approval service shows."""
    return _card(view_from_fiche(fiche, explained, rules_url), number)


def card_view(v: dict, number: int) -> str:
    """The card the approval service sends when its button is pressed."""
    return _card(v, number)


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
