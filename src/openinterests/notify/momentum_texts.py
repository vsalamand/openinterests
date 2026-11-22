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

from openinterests.simulation.model import fmt_r, fmt_usd, label, local_time, parse_utc, signal_number
from openinterests.simulation.telegram_text import NOT_DURABLE, TERMINE, _b, _tete, esc

from openinterests.orders import entry_rr
from openinterests.ideas import facts as why
from openinterests.orders import record as rec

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

def _share_of(fiche: dict) -> str:
    from openinterests.account.profile import share_text
    return share_text(fiche, fiche["risk_ref_usd"])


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
    #: RULES v3: NO LEGEND — the line reads by itself (Vincent, 2026-10-02).
    if scan.get("rules_version") != 3:
        lines += ["", f"<i>{esc(why.LEGEND)}</i>"]
    if url:
        lines += ["", f'<a href="{esc(str(url).rstrip("/"))}/scan-{esc(scan["scan_id"])}.html">'
                      f"Screener ›</a>"]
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
    return f"−{((entry - stop) / entry * 100).quantize(Decimal('0.01'))}%"


def _signed(x: Decimal) -> str:
    return f"{'+' if x >= 0 else '−'}{abs(x).quantize(Decimal('0.01'))}%"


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
    "expired before entry": "the signal expired before any entry",
    "withdrawn": "the plan was withdrawn: issued under a superseded rule"}


def approval_refusal(fiche: dict, price, *, testnet: bool = False) -> "str | None":
    """Why Approve (or Confirm) is refused NOW on a rules-v3 plan, or None:
    the plan closed for good (invalidated, Target reached once, expired, or
    ended), no current price, the price at the stop, at the Target, or above
    the entry zone's top, or an RR under the strategy's minimum at entry.
    Before the entry level is crossed the plan is conditional, and approvable."""
    w = fiche["entry_window"]
    if w["state"] in CLOSED_WHY:
        return f"Closed: {CLOSED_WHY[w['state']]}."
    if fiche["status"] == "closed":
        return "Closed: the plan has ended."
    if price is None:
        return "No current price: Approve is refused until one is read."
    mark = Decimal(str(price[0]))
    t = fiche.get("target")
    if fiche.get("direction") == "short":
        #: A SHORT (execution mandate lot 5): the stop above, the Target below, the minimum sell price
        stop = Decimal(fiche["initial_stop"])
        if mark >= stop:
            return (f"Not executable now: the price here, {mark}, is at or over the plan's stop {fiche['initial_stop']}."
                    if testnet else f"Price {mark} at or over the stop {fiche['initial_stop']}: invalidated.")
        if t and mark <= Decimal(t["price"]):
            return (f"Not executable now: the price here, {mark}, is at or under the Target {t['price']}."
                    if testnet else f"Target {t['price']} reached (price {mark}): the occasion is closed.")
        if mark < Decimal(w["max_price"]) and not fiche.get("manual_limit"):
            return (f"Price {mark} is under the sell limit {w['max_price']}: Approve is refused "
                    f"while it stays there.")
        return entry_rr.rr_refusal(fiche, mark)
    if testnet and (mark <= Decimal(fiche["initial_stop"]) or (t and mark >= Decimal(t["price"]))):
        #: TESTNET'S PRICE, NOT THE PLAN'S (Vincent, 2026-10-04, BRENTOIL): the
        #: plan's levels are Mainnet's; a Testnet price outside them refuses the
        #: Testnet order without saying the plan is over.
        side = (f"at or under the plan's stop {fiche['initial_stop']}"
                if mark <= Decimal(fiche["initial_stop"]) else f"at or over the Target {t['price']}")
        return (f"Not executable now: the price here, {mark}, is {side} — the plan's "
                f"levels are Mainnet's.")
    if mark <= Decimal(fiche["initial_stop"]):
        return f"Price {mark} at or under the stop {fiche['initial_stop']}: invalidated."
    if t and mark >= Decimal(t["price"]):
        return f"Target {t['price']} reached (price {mark}): the occasion is closed."
    #: A MANUAL LIMIT (A3, ratified 2026-11-01): it rests at its own price, a limit crossing the price accepted
    if mark > Decimal(w["max_price"]) and not fiche.get("manual_limit"):
        return (f"Price {mark} is above the buy limit {w['max_price']}: Approve is refused "
                f"while it stays there.")
    #: THE STRATEGY'S MINIMUM RR AT ENTRY, at this price (Vincent, 2026-10-16); none set, no control.
    #: THE MAINNET RISK BENCHMARKS ALERT, NEVER REFUSE (Vincent, 2026-10-02).
    return entry_rr.rr_refusal(fiche, mark)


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
        esc(f"Risk −{_dollars(v['risk_ref_usd'])} · " + (v.get("share") or f"{v['risk_pct']}% of capital")),
        f"+2R {_b(esc(v['plus_2r']))}: " + esc(PLUS_2R_EFFECT)]
    if v.get("page_url"):
        lines.append(f'<a href="{esc(v["page_url"])}">Plan ›</a>')
    return "\n".join(lines + _criteria(v["facts"]))


def card(fiche: dict, number: int, page_url=None, price=None) -> str:
    """The card of a plan fiche — the same text the approval service shows."""
    if fiche.get("entry_window") is not None:
        return plan_card(fiche, number, page_url=page_url, price=price)
    #: the 1R as a share of the allocated capital the plan was read with (Vincent, 2026-10-13)
    return _card(dict(view_from_fiche(fiche, page_url), share=_share_of(fiche)), number, price)


def card_view(v: dict, number: int, price=None) -> str:
    """The card the approval service sends for a rules-v2 plan; `price` is
    `(mark, at_ms)` read then, or None."""
    return _card(v, number, price)


def _r_to(target, price, stop) -> "str | None":
    p, st = Decimal(str(price)), Decimal(str(stop))
    if p <= st:
        return None
    return _r_signed(str(((Decimal(target) - p) / (p - st)).quantize(Decimal("0.01"))))


#: THE MESSAGE GRAMMAR (Vincent, 2026-10-03 — validated states and principles,
#: docs/machine/MOMENTUM-TELEGRAM-UX.md): labelled lines in a fixed order —
#: Price, Entry, Stop loss, Target, RR, Size, Risk —, prices at the plan's
#: precision with thousands separators and never a « .0 », the network named
#: once, a blank line before every link. Every screen fills these slots; none
#: writes its own sentences. RR and risk are said at the price now and at the
#: worst price allowed, the buy limit.
NO_ORDER_DEFAULT = "Testnet orders are off"


def qty_text(x) -> str:
    """A quantity as a trader reads it: 212, never 212.0 or 2.12E+2."""
    return format(Decimal(str(x)).normalize(), "f")


def _decimals(*values) -> int:
    """The plan's price precision: the most decimals any of its prices needs."""
    out = 0
    for v in values:
        if v is None:
            continue
        exp = Decimal(str(v)).normalize().as_tuple().exponent
        out = max(out, -exp if exp < 0 else 0)
    return out


def price_text(value, decimals: int) -> str:
    """84978.0 → 84,978 · 0.1129 at 5 decimals → 0.11290."""
    q = Decimal(str(value)).quantize(Decimal(1).scaleb(-decimals))
    return f"{q:,.{decimals}f}"


def px(value) -> str:
    """A PRICE ON TELEGRAM AS ON THE WEB PAGES (Vincent, 2026-10-13): its decimals adapt to the price —
    five significant figures, six decimals at most (`chart.price_decimals`) —, thousands separated."""
    from openinterests.market.chart import price_decimals
    return price_text(value, price_decimals(value))


def plan_decimals(fiche: dict) -> int:
    w, t = fiche["entry_window"], fiche.get("target") or {}
    return _decimals(w["level"], w["max_price"], fiche["initial_stop"], t.get("price"))


def _size_decimals(fiche: dict) -> int:
    """The contract's size step, as the plan wrote its size: « 0.50 » is two
    decimals (AAVE), never normalised to one — an estimate on a coarser step
    would show less than the order buys."""
    exp = Decimal(str(fiche["size_ref"])).as_tuple().exponent
    return -exp if exp < 0 else 0


def numbers(fiche: dict, *, price, quantity=None) -> dict:
    """Every figure a screen shows, from the plan and the price now: the
    plan's RR (`targets.plan_rr`) and the size rule's estimate (Vincent,
    2026-10-04) — the size 1 % at risk at the price shown, or at the buy
    limit when there is none or it is above; Confirm sets the real one at
    the ask read then. `quantity`: a size already known."""
    from openinterests.ideas import targets
    from openinterests.orders.sizing import size_at
    w, t = fiche["entry_window"], fiche["target"]
    stop, limit, target = (Decimal(str(x)) for x in (fiche["initial_stop"], w["max_price"],
                                                      t["price"]))
    p = None if price is None else Decimal(str(price[0]))
    #: BOTH SIDES (2026-10-12): a short's limit is a floor, its stop above
    short = fiche.get("direction") == "short"
    inside = (p is not None and (limit <= p < stop if short else stop < p <= limit))
    basis = p if inside else limit
    #: NO SIZE, NO FIGURE (Vincent, 2026-10-12): without a profile the size is unknown — never 0
    why = ""
    if quantity is None:
        quantity, why = size_at(fiche, basis, _size_decimals(fiche))
    qty = None if quantity is None else Decimal(str(quantity))
    out = {"limit": limit, "stop": stop, "target": target, "qty": qty, "basis": basis, "no_size": why,
           "at_limit": basis == limit and p != limit, "notional": None if qty is None else qty * basis,
           "risk": None if qty is None else qty * abs(basis - stop), "plan": targets.plan_rr(fiche),
           "stop_pct": ((stop - basis) / basis * 100).quantize(Decimal("0.1"))}
    if p is not None:
        out["price"], out["at_ms"] = p, price[1]
    return out


def risk_basis(fiche: dict, risk) -> str:
    """WHAT THE ORDER'S RISK IS MEASURED ON (Vincent, 2026-10-12): « 1 % of $400 », « max $5 » — the profile's
    budget read with the figures; without one, why no size (never a default); a plan read without the profile
    (a Mainnet recommendation), its share of the reference capital."""
    if fiche.get("risk_budget"):
        return fiche["risk_budget"]["basis"]
    if fiche.get("risk_unset"):
        return fiche["risk_unset"]
    return f"{risk_pct_text(fiche, risk)}%"


def risk_pct_text(fiche: dict, risk) -> str:
    """THE REAL SHARE OF CAPITAL AT RISK (Vincent, 2026-10-04): « 1 » at the
    rule's 1 %, « 0.7 » when the order's value is capped at the capital and
    the stop is closer — never « 1 % » for less."""
    #: OF THE ALLOCATED CAPITAL when the profile was read with the figures (swing product mandate, lot 4)
    base = (fiche.get("risk_budget") or {}).get("allocated_usd") or fiche["reference_capital_usd"]
    pct = (Decimal(str(risk)) / Decimal(str(base)) * 100).quantize(Decimal("0.1"))
    return "1" if pct == 1 else format(pct.normalize(), "f")


def _money(x: Decimal) -> str:
    q = Decimal(str(x)).quantize(Decimal("0.01"))
    return f"${q:,.2f}"


def rr_line(fiche: dict, n: dict) -> str:
    """THE RR AT THE PRICE THE CARD SHOWS (grouped validation, 2026-10-15: kPEPE's list, card and page read 2.0, 4.2
    and 5.5 — the worst entry, the detection, the price now): `ui.rr_now`, the page's own function (Vincent,
    2026-10-13: the RR of an order sent at the price shown), at the price of `numbers` — or at the limit when no
    price was read, named so; « — » once the price has crossed the stop, as on the page."""
    from openinterests.app import ui
    p = n.get("price")
    rr = ui.rr_now(fiche, p if p is not None else n["limit"])
    where = "" if p is not None else esc(f" · from the {'sell' if ui.is_short(fiche) else 'buy'} limit {px(n['limit'])}")
    return f"RR {_b(esc(str(rr)) if rr is not None else '—')}" + where


def _names_mainnet() -> bool:
    """A Testnet circuit may name Mainnet — its prices are Mainnet's —; a Mainnet one never names itself (Vincent,
    2026-10-19)."""
    from openinterests.execution import network as net
    return net.shown() is not None


def trade_lines(fiche: dict, n: dict, *, network: "str | None", live_rr: bool = False) -> list:
    """The slots, in their order. `network` names the price's source when the
    header does not already say it. `live_rr`: the RR at the price shown (`rr_line`), every strategy's on the
    common path; without it, a former Momentum plan's own RR (`targets.plan_rr`)."""
    coin = fiche["instrument"]
    out = []
    if "price" in n:
        out.append(f"Price {_b(px(n['price']))} "
                   #: the price's source named on Testnet only: Mainnet is never named on Mainnet (Vincent, 2026-10-19)
                   + esc(f"· {local_time(n['at_ms'] // 1000)}" + (f" · {network}" if network and _names_mainnet()
                                                                    else "")))
    else:
        out.append(esc("Price unavailable"))
    if fiche.get("wait") or fiche.get("limit_order"):
        #: A PREPARED ENTRY (M3, lot P4): its page's figures, at its own price — never the price now's
        o = (fiche.get("wait") or {}).get("order") or fiche.get("limit_order")
        return out + prepared_lines(fiche, numbers(fiche, price=None if o is None else
                                                   (Decimal(str(o["price"])), n.get("at_ms") or 0)))
    out.append(f"Entry {_b(esc(market_entry(fiche, n['limit'])))}")
    out.append(f"Stop loss {_b(px(n['stop']))} " + esc(f"· {_signed_pct(n['stop_pct'])}"))
    #: THE KEY LEVEL NAMED, short (Vincent, 2026-10-03); a projection says it is one.
    t = fiche["target"]
    kind = t["kind"] + (" · price discovery" if t.get("source") == "Hyperliquid 4h structure"
                        else "")
    out.append(f"Target {_b(px(n['target']))} " + esc(f"· {kind}"))
    #: THE RULE AFTER THE FILL (lot 6b), only when one is added to the stop and the Target (revision 2)
    from openinterests.ideas import exit_rules as xr
    if xr.kind(fiche.get("exit_rule")) != xr.HOLD:
        out.append(f"Exit rule {_b(xr.text(fiche.get('exit_rule')))}")
    #: ONE RR PER PLAN, named by the price it is measured from (Vincent, 2026-10-03).
    from openinterests.ideas.targets import RR_FROM
    rr = n["plan"]
    out.append(rr_line(fiche, n) if live_rr else f"RR {_b(esc(str(rr['rr'])))} "
               + esc(f"· from {RR_FROM[rr['basis']]} {px(rr['price'])}"))
    #: THE SIZE RULE (Vincent, 2026-10-04): an estimate at the price shown;
    #: Confirm sets the size at the ask read then.
    if n["qty"] is None:
        #: no size: what is missing, never a zero (Vincent, 2026-10-12)
        out.append(f"Size {_b('—')} " + esc(f"· {n['no_size'] or risk_basis(fiche, 0)}"))
        return out
    size = f"≈ {qty_text(n['qty'])} {coin}"
    notional = f"${Decimal(str(n['notional'])).quantize(Decimal(1)):,}"
    #: « set at Confirm » only where a Confirm exists: an order card, not a recommendation.
    out.append(f"Size {_b(esc(size))} " + esc(f"· {notional}" + ("" if network else " · set at Confirm")))
    #: NO RISK LINE (Vincent, 2026-10-13): the stop loss states it, as on the web block
    return out


def trigger_line(fiche: dict) -> str:
    """A WAIT'S TRIGGER LINE (reviews of 86252c6a), the page's words (`trade_view.trigger_words`): B's threshold
    in bold, « Trigger <b>1H close &gt; 12.000</b> »; a fixed level's name, then its price; a mobile one's rule alone. « »
    once triggered or cancelled."""
    w = fiche.get("wait") or {}
    if not w or w.get("triggered_ms") or w.get("revoked"):
        return ""
    words = w.get("words") or "its trigger"
    if not w.get("sealed") or not w.get("level"):
        return f"Trigger {_b(words)}"
    level = px(Decimal(str(w["level"])))
    if w.get("kind") == "b":
        return f"Trigger {_b(words.rsplit(' ', 1)[0] + ' ' + level)}"
    return f"Trigger {_b(words)}" + esc(f" · {level}")


def prepared_lines(fiche: dict, n: dict) -> list:
    """A PREPARED ENTRY'S ORDER, IN ITS PAGE'S WORDS (M3, lot P4): a wait's Trigger first, its own line — its condition,
    its level (review of cf158885) —; then A « 3.4000 · limit »; B « ≤ 3.5333 », its Max size, its Target its rule
    (« 2R from the fill ») and no RR — its fill unknown; C its exact limit. `n` at its own price (`numbers`)."""
    from openinterests.ideas import exit_rules as xr
    from openinterests.app import ui
    coin, w = fiche["instrument"], fiche.get("wait")
    o = (w or {}).get("order") or fiche.get("limit_order")
    out = [x for x in (trigger_line(fiche),) if x]
    from openinterests.app.trade_view import level_tail
    out += [f"Entry {_b(px(n['basis']))}" + esc(" · limit" + level_tail(fiche.get("limit_order"))) if o else
            f"Entry {_b(esc(('≥ ' if ui.is_short(fiche) else '≤ ') + px(n['basis'])))}",
            f"Stop loss {_b(px(n['stop']))} " + esc(f"· {_signed_pct(n['stop_pct'])}")]
    t = fiche["target"]
    out.append(f"Target {_b(px(n['target']))} " + esc(f"· {t['kind']}") if o else
               f"Target {_b(esc(str(t.get('kind', '')).replace(' ', '') + ' from the fill'))}")
    if xr.kind(fiche.get("exit_rule")) != xr.HOLD:
        out.append(f"Exit rule {_b(xr.text(fiche.get('exit_rule')))}")
    if o:
        rr = ui.rr_now(fiche, n["basis"])
        out.append(f"RR {_b(esc(str(rr)) if rr is not None else '—')} " + esc(f"at {px(n['basis'])}"))
    if n["qty"] is None:
        out.append(f"Size {_b('—')} " + esc(f"· {n['no_size'] or risk_basis(fiche, 0)}"))
        return out
    notional = f"${Decimal(str(n['notional'])).quantize(Decimal(1)):,}"
    size = f"{qty_text(n['qty'])} {coin}"
    out.append(f"{'Size' if o else 'Max size'} {_b(esc(size))} " + esc(f"· {notional}"))
    return out


def _signed_pct(x: Decimal) -> str:
    return f"{'+' if x >= 0 else '−'}{abs(x)}%"


def no_order_reason(proposee: dict) -> str:
    """Why a recommendation's proposal sends no order: the notifier's words in
    its sealed order type (« none — <why> »), else the default."""
    text = str(proposee.get("order_type", ""))
    head, sep, why_ = text.partition(" — ")
    if head == "none" and sep and why_ and not why_.startswith("paper"):
        return why_
    return NO_ORDER_DEFAULT


def side_word(f: dict, quote: "dict | None" = None) -> str:
    """LONG AND SHORT AT A GLANCE (Vincent, 2026-10-13) — Telegram has no colours: 🟢 Long, 🔴 Short; with a
    quote, its isolated leverage (the one the order is sent at)."""
    word = "🔴 Short" if f.get("direction") == "short" else "🟢 Long"
    lev = (quote or {}).get("leverage")
    return f"{word} · {lev}× isolated" if lev else word



def market_entry(fiche, limit) -> str:
    """THE ENTRY AT ONCE'S WORDS (Builder cadrage 42, § 5): an entry chosen at the trade says Market and its bound —
    « Market · max $3.4569 », « Market · min » for a sell —; any other card « ≤ $3.4569 », as validated."""
    from openinterests.app import ui
    short = ui.is_short(fiche)
    if fiche.get("entry_options") is not None:
        return f"Market · {'min' if short else 'max'} {px(limit)}"
    return ("≥ " if short else "≤ ") + px(limit)

def plan_card(fiche: dict, number: int, *, page_url=None, price=None, testnet=None,
              off=None, live_rr: bool = False) -> str:
    """THE RULES-v3 CARD, in the message grammar. `price` is `(mark, at_ms)`:
    Testnet's for a Testnet order (`testnet = {"proposee", "busy"}`), else
    Mainnet's; `off` says why no order can be sent (no button then); `live_rr`, the RR at that price
    (`trade_lines`)."""
    head = "Testnet order" if testnet else "recommendation"
    lines = [_b(f"{label(number)} {fiche['instrument']} · {side_word(fiche)}") + esc(f" · {head}")]
    if not fiche.get("no_end"):                         # no duration (Builder cadrage 42, § 2): no « Valid until »
        lines.append(f"⏰ Valid until {_b(_deadline(rec.ms(fiche['signal_expires_at']), rec.ms(fiche['entry']['at'])))}")
    state = approval_refusal(fiche, price, testnet=bool(testnet))
    if state and state.startswith("Closed"):
        lines.append(_b("⛔ " + esc(state)))
    elif not testnet:
        lines.append(_b("⛔ " + esc(f"No order can be sent: {off or NO_ORDER_DEFAULT}.")))
    elif testnet.get("busy"):
        lines.append(_b("⛔ " + esc(f"Not executable now: {testnet['busy']}.")))
    elif state:
        lines.append(_b("⚠️ " + esc(state)))
    lines.append("")
    n = numbers(fiche, price=price)
    lines += trade_lines(fiche, n, network=None if testnet else "Mainnet", live_rr=live_rr)
    x = fiche.get("exposure_at_press")
    if x and x["over"]:
        #: THE MAINNET BENCHMARKS ALERT, NEVER REFUSE — shown only when gone over.
        lines.append(_b(("⚠️ Mainnet risk alert: " if _names_mainnet() else "⚠️ Risk alert: ")
                        + esc(" · ".join(x["over"]))))
    if page_url:
        lines += ["", f'<a href="{esc(page_url)}">Plan ›</a>']
    return "\n".join(lines)


def _r1(r) -> str:
    x = Decimal(str(r)).quantize(Decimal("0.1"))
    return f"{'+' if x >= 0 else '−'}{abs(x)}"


def limit_text(proposee: dict, fiche: dict) -> str:
    """The order's limit at the plan's precision (0.1129 → 0.11290)."""
    return px(proposee["limit_px"])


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


def replaced_view(fiche: dict, old: int, new: int) -> str:
    """A recommendation's card once its plan is proposed anew as a Testnet
    order (Vincent, 2026-10-04): where to decide it now."""
    return (_b(f"{label(old)} {fiche['instrument']} · replaced by {label(new)}")
            + "\n" + esc(f"Testnet orders are possible again: open {label(new)} from the list "
                          f"above, or decide it on its page."))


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
    from openinterests.ideas import targets
    d = fiche["execution"]["declared"]
    rr = (f" · RR {targets.plan_rr(fiche)['rr']}"
          if fiche.get("target") and fiche.get("entry_window") else "")
    #: THE CARD'S GRAMMAR (Vincent, 2026-10-06): a label, its figure in bold
    rr = (f" · RR <b>{esc(targets.plan_rr(fiche)['rr'])}</b>"
          if fiche.get("target") and fiche.get("entry_window") else "")
    lines = [_b(f"{label(number)} {fiche['instrument']} · Position open") + esc(f" · {d['venue']}"), "",
             f"Entry <b>{esc(d['entry_price'])}</b> · size <b>{esc(d['size'])}</b>{rr}"]
    if journal_url:
        lines += ["", f'<a href="{esc(journal_url)}">View position ›</a>']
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

def pass_reply(entry: "dict | None", now_ms: "int | None" = None) -> str:
    """THE /SCAN ANSWER (timeframe mandate §5, lot 6): the engine's last pass that judged a strategy in service,
    dated in the lists' words — never a new scan (`recommendations.last_pass`): its hour alone on the day it is
    asked, « Sat 22:00 » before (Vincent, checkpoint C: never an hour that reads as today's when it is not)."""
    if entry is None:
        return "No scan yet."
    at = datetime.fromtimestamp(int(entry["close_ms"]) / 1000, timezone.utc).astimezone(PARIS)
    today = now_ms is not None and at.date() == datetime.fromtimestamp(now_ms / 1000, timezone.utc).astimezone(PARIS).date()
    at = at.strftime("%H:%M" if today or now_ms is None else "%a %H:%M")
    n = int(entry.get("issued") or 0)
    what = "no recommendation" if n == 0 else f"{n} recommendation{'s' if n > 1 else ''}"
    return esc(f"Latest scan: Close · {at} Paris · {what}. Details on the dashboard.")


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
