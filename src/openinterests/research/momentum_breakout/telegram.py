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

NEVER IN A TEXT: a target, a partial exit, a forecast reward-to-risk. The
card states the SL as trading platforms do — its price, its distance from
the entry, the capital risked there — and the +2R price with its exact
effect (Vincent, 2026-09-30).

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
from openinterests.research.paper.telegram_text import NOT_DURABLE, TERMINE, _b, _tete, esc

from . import facts as why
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

def view_from_fiche(fiche: dict, page_url=None) -> dict:
    """The view of a plan fiche; `page_url` its page on the dashboard."""
    return {
        "instrument": fiche["instrument"], "facts": why.criteria(fiche),
        "entry": fiche["entry"]["price"],
        "stop": fiche["initial_stop"], "risk_pct": fiche["risk_pct"],
        "risk_ref_usd": fiche["risk_ref_usd"], "capital": fiche["reference_capital_usd"],
        "plus_2r": fiche["activation_2r_price"],
        "size": fiche["size_ref"], "expires_ms": rec.ms(fiche["signal_expires_at"]),
        "ref_ms": rec.ms(fiche["entry"]["at"]), "page_url": page_url,
        "journal_url": _journal(page_url), **_window_of_fiche(fiche),
    }


def _window_of_fiche(fiche: dict) -> dict:
    w = fiche.get("entry_window")
    if w is None:
        return {}
    t = fiche.get("target")
    return {"pivot": w["level"], "max_price": w["max_price"], "max_basis": w["max_basis"],
            "plan_at_ms": rec.ms(fiche["entry"]["at"]),
            **({"target": t["price"], "target_kind": t["kind"],
                "target_day": t["level_at"][:10], "target_r": t["r_from_plan"]} if t else {})}


def _journal(page_url):
    """The plan's page in the Journal, next to its plan page: where its
    execution is declared, then its position followed."""
    return page_url.replace("/plan-", "/fiche-") if page_url else None


_PLUS_2R_RE = re.compile(r"\+2R (\S+) starts a trailing stop")
_UNTIL_RE = re.compile(r"valid until (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)")
_PAGE_RE = re.compile(r" · page (\S+) · plan ")
_WINDOW_RE = re.compile(r" · pivot (\S+) · max (\S+) \(([^)]+)\) · plan price at (\S+)")
_TARGET_RE = re.compile(r" · target (\S+) \(([^,]+), (\d{4}-\d\d-\d\d)\) (\S+)R")


def view(proposee: dict) -> dict:
    """What every plan text needs, from the 23-field L4 fiche that
    `intention.fiche_for` wrote. A field it cannot read raises ValueError,
    never a plausible default."""
    plus = _PLUS_2R_RE.search(str(proposee["objective"]))
    until = _UNTIL_RE.search(str(proposee["objective"]))
    if not plus or not until:
        raise ValueError("objective does not carry +2R and its validity")
    page = _PAGE_RE.search(str(proposee["objective"]))
    risk = Decimal(str(proposee["risk_to_stop"]))
    capital = Decimal(str(proposee["funded_capital"]))
    facts = [x[2:] for x in str(proposee["reason"]).split("\n")[1:] if x.startswith("• ")]
    if not facts or capital <= 0:
        raise ValueError("reason or funded capital unreadable")
    return {
        "instrument": proposee["coin"], "facts": facts,
        "entry": str(proposee["limit_px"]),
        "stop": str(proposee["stop_rule"]).split(" · ")[0],
        "risk_pct": str((risk / capital * 100).quantize(Decimal("0.01"))),
        "risk_ref_usd": str(risk), "capital": str(capital), "plus_2r": plus.group(1),
        "size": str(proposee["quantity"]),
        "expires_ms": parse_utc(until.group(1)) * 1000,
        "ref_ms": parse_utc(proposee["not_before"]) * 1000,
        "page_url": page.group(1) if page else None,
        "journal_url": _journal(page.group(1)) if page else None,
        **_window_of_objective(str(proposee["objective"])),
    }


def _window_of_objective(objective: str) -> dict:
    """Rules v3: the pivot, the maximum price, its basis and the plan
    price's instant, as `intention.fiche_for` wrote them; {} for rules v2."""
    m = _WINDOW_RE.search(objective)
    if not m:
        return {}
    out = {"pivot": m.group(1), "max_price": m.group(2), "max_basis": m.group(3),
           "plan_at_ms": rec.ms(m.group(4))}
    t = _TARGET_RE.search(objective)
    if t:
        out.update(target=t.group(1), target_kind=t.group(2), target_day=t.group(3),
                   target_r=t.group(4))
    return out


def is_momentum(proposee) -> bool:
    return isinstance(proposee, dict) and proposee.get("strategy_id") == STRATEGY_ID


def number_of(proposee: dict) -> int:
    return signal_number(proposee["intention_id"])


def _deadline(t_ms: int, ref_ms: int) -> str:
    """An hour alone on the day it is read, the day with it otherwise."""
    day = datetime.fromtimestamp(ref_ms / 1000, timezone.utc).astimezone(PARIS).date()
    at = datetime.fromtimestamp(t_ms / 1000, timezone.utc).astimezone(PARIS)
    return at.strftime("%H:%M") if at.date() == day else at.strftime("%a %-d %b, %H:%M")


# -- the scan list: one message per scan with a plan to act on -------------------

#: THE GESTURE THAT OPENS A PLAN'S CARD from its button on the list; the
#: approval service answers it (`machine/l4/cards.py`).
OPEN = "o"
#: A decided plan's state on the list, in words; a plan still to decide has
#: none.
STATES = {"approved": "approved", "rejected": "rejected", "expired": "expired",
          "entry closed": "closed"}
_OPENING = re.compile(r"^(.*?) · .*\((\d\d:\d\d) Paris\)$")


def _opening(label_: str) -> str:
    """« US open · Wed 30 Sep, 09:30 New York (15:30 Paris) » → « US open · 15:30 Paris »."""
    m = _OPENING.match(label_)
    return f"{m.group(1)} · {m.group(2)} Paris" if m else label_


def scan_list(scan: dict, rows: list, *, url=None) -> str:
    """The plans one can act on, to compare and open: one line each, in the
    scan's order, with the same three indicators; no score, no candidate
    without a plan (the Screener keeps them and their reasons).

    THE VALIDITY READS AS ON THE CARD, once when the plans still to decide
    share it (the same scan's plans do); should they differ, each says its
    own. `rows` are in the scan's order: `coin`, `number` (None for a
    candidate), `state`, `expires_ms`, `metrics`."""
    plans = [r for r in rows if r["number"] is not None]
    open_ = [r for r in plans if r["state"] == "to decide"]
    shared = len({r["expires_ms"] for r in open_}) == 1
    lines = [_b(f"{NAME} · {_opening(scan['label'])}")]
    if open_ and shared:
        lines.append(f"⏰ Valid until {_b(_deadline(open_[0]['expires_ms'], scan['decision_ms']))}")
    elif not open_:
        lines.append(esc("All decided"))
    off = {r.get("no_order") for r in plans}
    if plans and None not in off:
        #: NO ORDER POSSIBLE, said before any action (Vincent, 2026-10-02).
        lines.append(_b("⛔ " + esc("Recommendations only: no order can be sent ("
                                    + "; ".join(sorted(off)) + ").")))
    lines.append("")
    for r in plans:
        state = STATES.get(r["state"], "")
        if r["state"] == "to decide" and not shared:
            state = f"until {_deadline(r['expires_ms'], scan['decision_ms'])}"
        lines.append(_b(r["coin"]) + esc(f" · {r['metrics']}" + (f" · {state}" if state else "")))
    legend = why.LEGEND_V3 if scan.get("rules_version") == 3 else why.LEGEND
    lines += ["", f"<i>{esc(legend)}</i>"]
    if url:
        lines.append(f'<a href="{esc(str(url).rstrip("/"))}/scan-{esc(scan["scan_id"])}.html">'
                     f"Screener ›</a>")
    return "\n".join(lines)


def list_keyboard(rows: list) -> "dict | None":
    """One button per plan still to decide, in the scan's order, two per line.
    The coin names it: the plan's number is on its card, where it is decided."""
    boutons = [{"text": f"Open {r['coin']}", "callback_data": f"{OPEN}:{r['nonce']}"}
               for r in rows if r["number"] is not None and r["state"] == "to decide"]
    if not boutons:
        return None
    return {"inline_keyboard": [boutons[i:i + 2] for i in range(0, len(boutons), 2)]}


# -- the card, opened on demand ----------------------------------------------------

#: THE EXIT AS DECIDED (mandate): +2R starts the trailing stop and sells
#: nothing; the trade ends at the stop or after 14 days. No target exists
#: (Vincent, 2026-09-30: a target from the contract's key levels is a
#: separate chantier), so the card names none — and never +2R as one.
PLUS_2R_EFFECT = "trailing stop starts, nothing sold · exit at the stop or after 14 days"


def _capital(amount: str) -> str:
    return f"${Decimal(amount).quantize(Decimal('1')):,}"


def _stop_distance(v: dict) -> str:
    entry, stop = Decimal(v["entry"]), Decimal(v["stop"])
    return f"−{((entry - stop) / entry * 100).quantize(Decimal('0.01'))} %"


def _signed(x: Decimal) -> str:
    return f"{'+' if x >= 0 else '−'}{abs(x).quantize(Decimal('0.01'))} %"


def _price(v: dict, price) -> str:
    """The current price when the card is opened — the reference follow's
    latest mark, at most 10 s old — with its time and its gap to the entry;
    otherwise said unavailable, never an older price shown as current."""
    if price is None:
        return esc("Price unavailable")
    mark, at_ms = price
    gap = (Decimal(mark) - Decimal(v["entry"])) / Decimal(v["entry"]) * 100
    ref = "plan price" if "pivot" in v else "entry"
    return (f"{'Price now' if 'pivot' in v else 'Price'} {_b(esc(str(mark)))} "
            + esc(f"at {local_time(at_ms // 1000, seconds=True)} · {_signed(gap)} vs {ref}"))


def _criteria(lines: list) -> list:
    """« Group: values » → the group in bold above its values."""
    out = []
    for line in lines:
        group, _, values = line.partition(": ")
        out += ["", _b(group), esc(values[:1].upper() + values[1:])] if values \
            else ["", esc(line)]
    return out


#: RULES v3: no forced exit after 14 days; a third sold at the Target.
PLUS_2R_EFFECT_TARGET = ("trailing stop starts on the rest, nothing sold there · exit at "
                         "the stop, no time limit")
#: WHY A RULES-v3 PLAN IS CLOSED FOR GOOD, by the state of its entry.
CLOSED_WHY = {
    "invalidated": "the price reached the stop: the plan is invalidated",
    "target reached": "the Target was reached: the occasion is closed for good",
    "expired before entry": "the signal expired before any entry"}


def approval_refusal(fiche: dict, price) -> "str | None":
    """Why Approve (or Confirm) is refused NOW on a rules-v3 plan, or None:
    the plan closed for good (invalidated, Target reached once, expired, or
    ended), no current price, the price at the stop, at the Target, or above
    the entry zone's top. Before the entry level is crossed the plan is
    conditional, and approvable."""
    w = fiche["entry_window"]
    if w["state"] in CLOSED_WHY:
        return f"Closed: {CLOSED_WHY[w['state']]}."
    if fiche["status"] == "closed":
        return "Closed: the plan has ended."
    if price is None:
        return "No current price: Approve is refused until one is read."
    mark = Decimal(str(price[0]))
    if mark <= Decimal(fiche["initial_stop"]):
        return f"Price {mark} at or under the stop {fiche['initial_stop']}: invalidated."
    t = fiche.get("target")
    if t and mark >= Decimal(t["price"]):
        return f"Target {t['price']} reached (price {mark}): the occasion is closed."
    if mark > Decimal(w["max_price"]):
        return (f"Price {mark} is above the max price {w['max_price']}: Approve is refused "
                f"while it stays there.")
    #: THE MAINNET RISK BENCHMARKS ALERT, NEVER REFUSE (Vincent, 2026-10-02).
    return None


def _paris_hm(iso_text: str) -> str:
    return _paris(iso_text)


def _day(iso_day: str) -> str:
    return datetime.strptime(iso_day, "%Y-%m-%d").strftime("%-d %b %Y")


def _r_signed(r: str) -> str:
    x = Decimal(r)
    return f"{'+' if x >= 0 else '−'}{abs(x)}R"


def _card(v: dict, number: int, price=None, window=None) -> str:
    """What a trader decides on, in the trading platforms' own terms: the
    instrument, its side and validity; the current price, the entry, the SL
    with its distance and the capital risked there, the +2R price and what
    it does; the plan's page; then every criterion of the signal with its
    value, in the Screener's four groups."""
    lines = [
        _b(f"{label(number)} {v['instrument']} · LONG"),
        f"⏰ Valid until {_b(_deadline(v['expires_ms'], v['ref_ms']))}", "",
        _price(v, price), f"Entry ≈ {_b(esc(v['entry']))}",
        f"SL {_b(esc(v['stop']))} " + esc(f"({_stop_distance(v)})"),
        esc(f"Risk −{_dollars(v['risk_ref_usd'])} · {v['risk_pct']} % of capital"),
        f"+2R {_b(esc(v['plus_2r']))}: " + esc(PLUS_2R_EFFECT)]
    if v.get("page_url"):
        lines.append(f'<a href="{esc(v["page_url"])}">Plan ›</a>')
    return "\n".join(lines + _criteria(v["facts"]))


def card(fiche: dict, number: int, page_url=None, price=None) -> str:
    """The card of a plan fiche — the same text the approval service shows."""
    if fiche.get("entry_window") is not None:
        return plan_card(fiche, number, page_url=page_url, price=price)
    return _card(view_from_fiche(fiche, page_url), number, price)


def card_view(v: dict, number: int, price=None) -> str:
    """The card the approval service sends for a rules-v2 plan; `price` is
    `(mark, at_ms)` read then, or None."""
    return _card(v, number, price)


def _r_to(target, price, stop) -> "str | None":
    p, st = Decimal(str(price)), Decimal(str(stop))
    if p <= st:
        return None
    return _r_signed(str(((Decimal(target) - p) / (p - st)).quantize(Decimal("0.01"))))


#: THE CARD'S CONTRACT (Vincent, 2026-10-02, the HBAR card): decide fast on a
#: phone. What the trader authorizes and its numbers only — the price now
#: with its time and network, the order Confirm sends (or why none can be),
#: the stop, the Target, the risk, the validity, the plan's page. The
#: criteria, the levels before the Target and +2R live on the plan's page.
#: Reference: docs/machine/MOMENTUM-TELEGRAM-UX.md; protected by
#: tests/test_momentum_ux_contract.py.
NO_ORDER_DEFAULT = "Testnet orders are off"


def _r1(r) -> str:
    x = Decimal(str(r)).quantize(Decimal("0.1"))
    return f"{'+' if x >= 0 else '−'}{abs(x)}"


def limit_text(proposee: dict, fiche: dict) -> str:
    """The order's limit, written at the plan's precision when it is the
    plan's max price (0.1129 is shown 0.11290, as on the plan)."""
    limit, top = proposee["limit_px"], fiche["entry_window"]["max_price"]
    return top if Decimal(str(limit)) == Decimal(top) else str(limit)


def no_order_reason(proposee: dict) -> str:
    """Why a recommendation's proposal sends no order: the notifier's words in
    its sealed order type (« none — <why> »), else the default."""
    text = str(proposee.get("order_type", ""))
    head, sep, why_ = text.partition(" — ")
    if head == "none" and sep and why_ and not why_.startswith("paper"):
        return why_
    return NO_ORDER_DEFAULT


def plan_card(fiche: dict, number: int, *, page_url=None, price=None, testnet=None,
              off=None) -> str:
    """THE RULES-v3 CARD, short. `price` is `(mark, at_ms)`: Testnet's for a
    Testnet order (`testnet = {"proposee", "busy"}`), else Mainnet's;
    `off` says why no order can be sent (a recommendation, no button)."""
    from . import targets
    from .testnet import qty_text
    w, t = fiche["entry_window"], fiche["target"]
    stop, top = Decimal(fiche["initial_stop"]), Decimal(w["max_price"])
    head = "Testnet order" if testnet else "recommendation"
    lines = [_b(f"{label(number)} {fiche['instrument']} · LONG") + esc(f" · {head}"),
             f"⏰ Valid until {_b(_deadline(rec.ms(fiche['signal_expires_at']), rec.ms(fiche['entry']['at'])))}"]
    state = approval_refusal(fiche, price)
    if state and state.startswith("Closed"):
        lines.append(_b("⛔ " + esc(state)))
    elif not testnet:
        lines.append(_b("⛔ " + esc(f"No order can be sent: {off or NO_ORDER_DEFAULT}.")))
    elif testnet.get("busy"):
        lines.append(_b("⛔ " + esc(f"Not executable now: {testnet['busy']}.")))
    elif state:
        lines.append(_b("⚠️ " + esc(state)))
    lines.append("")
    network = "Testnet" if testnet else "Mainnet"
    if price is None:
        lines.append(esc(f"{network} price unavailable"))
    else:
        lines.append(f"Price now {_b(esc(str(price[0])))} "
                     + esc(f"· {local_time(price[1] // 1000, seconds=True)} · {network}"))
    if testnet:
        p = testnet["proposee"]
        lines.append(esc("At Confirm: buy ") + _b(esc(qty_text(p["quantity"])))
                     + esc(" at ") + _b(esc(f"≤ {limit_text(p, fiche)}"))
                     + esc(", at once; the rest is cancelled"))
    else:
        lines.append(f"Max price {_b(esc(w['max_price']))}")
    lines.append(f"SL {_b(esc(fiche['initial_stop']))} · Target {_b(esc(t['price']))}"
                 + esc(", a third sold there"))
    lines.append(esc(f"Risk ≤ −{_dollars(fiche['risk_ref_usd'])} · "
                     f"{qty_text(fiche['risk_pct'])} % of capital at the max price"))
    rs = []
    if price is not None and stop < Decimal(str(price[0])) < Decimal(t["price"]):
        rs.append(f"{targets.r_shown(t, price[0], stop)} now")
    rs.append(f"{targets.r_shown(t, top, stop)} at the max price")
    lines.append(esc("R to the Target ≈ " + " · ".join(rs)))
    x = fiche.get("exposure_at_press")
    if x and x["over"]:
        #: THE MAINNET BENCHMARKS ALERT, NEVER REFUSE — shown only when gone over.
        lines.append(_b("⚠️ Mainnet risk alert: " + esc(" · ".join(x["over"]))))
    if page_url:
        lines.append(f'<a href="{esc(page_url)}">Plan ›</a>')
    return "\n".join(lines)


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
        declare = (f'<a href="{esc(v["journal_url"])}">Declare it once traded ›</a>'
                   if v.get("journal_url") else esc("Once traded, declare it in the Journal."))
        return "\n".join([_b(f"{n} {v['instrument']} · approved"),
                          esc("No order sent. ") + declare])
    return _b(f"{n} {v['instrument']} · rejected") + esc(" · no position")


def closed_view(fiche: dict, number: int) -> str:
    """Rules v3: the card once the plan closed for good, and why."""
    w = fiche["entry_window"]
    at_ms = rec.ms(w["closed_at"])
    return "\n".join([
        _b(f"{label(number)} {fiche['instrument']} · closed {_deadline(at_ms, at_ms)}"),
        esc(f"{CLOSED_WHY[w['state']][:1].upper()}{CLOSED_WHY[w['state']][1:]}"
            f" (price {w['closed_price']}).")])


def expired_view(v: dict, number: int, *, at_ts) -> str:
    """The card folded once its window closed without a decision."""
    return (_b(f"{label(number)} {v['instrument']} · expired "
               f"{_deadline(at_ts * 1000, at_ts * 1000)}") + esc(" · no position"))


def position_view(fiche: dict, number: int, *, journal_url=None) -> str:
    """The card once its execution is declared: a position now exists, the
    one the trader declared — never before (an approval is not a trade)."""
    d = fiche["execution"]["declared"]
    lines = [_b(f"{label(number)} {fiche['instrument']} · position"),
             esc(f"Entry {d['entry_price']} · size {d['size']} · {d['venue']}")]
    if journal_url:
        lines.append(f'<a href="{esc(journal_url)}">View position ›</a>')
    return "\n".join(lines)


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
