"""THE RECOMMENDATIONS IN TELEGRAM, ON MOMENTUM'S VALIDATED PATH (Vincent, 2026-10-10: « tous les
parcours de Momentum sont standardisés pour être appliqués à toutes les stratégies ; Momentum
était simplement un premier exemple »; execution mandate, lot 3 brought forward).

Each pass (a 4h close, or a scan with « Send ») of an active strategy sends ONE list in the
validated grammar — the strategy and the moment, the validity, why no order can be sent, one
line per market — with an « Open <coin> » button per recommendation still to decide. Each
recommendation is proposed in the approval registry (`intentions.jsonl`) under its strategy's
own key (`rec:<strategy id>`), so the approval service opens its card on demand, in the
validated card grammar (Price, Entry, Stop loss, Target, RR, Size, Risk). The card carries no
button while no order can be sent: a recommendation is not an order (execution mandate §5).

The list and the card say the recommendation's own figures — its worst entry, stop, Target,
size and risk as the document engine computed them — never Momentum's fixed risk."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path
from zoneinfo import ZoneInfo

from openinterests.research import exit_rules as xr
from openinterests.research import recaps
from openinterests.research import recommendations as recs
from openinterests.research.machine.execution import client_id
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4.intention import sealed
from openinterests.research.machine.l4.lifecycle import PROPOSEE
from openinterests.research.machine.l4.proposal import Proposer, _nonce
from openinterests.research.momentum_breakout import telegram as tg
from openinterests.research.momentum_breakout import ui
from openinterests.research.paper.model import intention_id, label, local_time, signal_number, utc
from openinterests.research.paper.telegram_text import _b, esc

log = logging.getLogger(__name__)

KEY = "rec:"
PREFIX = "paper-rec"
NETWORK = "paper"


def _circuit() -> str:
    """The circuit's network (Mainnet readiness plan, M1): the network a recommendation's order goes to."""
    from openinterests.research.momentum_breakout import network
    return network.current()
LISTS = "telegram/lists.json"
#: THE LIST AFTER ITS CARDS' PICTURES (Vincent, 2026-10-16: a card opened right after its list waited up to ~45 s for
#: the pictures, drawn beside it): a new list's recommendations each with its picture, or seen by a pictures' run that
#: has ended (`chart.pictures_settled`) — drawn, failed or skipped alike —; never longer than the pictures unit's own
#: timeout (`deploy/openinterests-momentum-charts.service`), counted from the list's first wait (`HELD`); a list whose
#: validity would end during that wait leaves at once. A run that ended after the list's pass without seeing it (its
#: request absorbed by a run already going) is followed by ONE new run, asked by the notifier (review of #991)
PICTURES_WAIT_S = 300
HELD = "telegram/held.json"
INTENTIONS = "intentions.jsonl"
PARIS = ZoneInfo("Europe/Paris")
#: A MANUAL TRADE'S SHEET NAMES IT « manual <id> » (manual trade process mandate §1.1): read by the same predicate
_REC_RE = re.compile(r"^(?:recommendation|manual) (\S+) · ")
#: A list is kept up to date while one of its recommendations can still be decided.
KEEP_MS = 3 * 24 * 3600 * 1000
HOUR_MS = 3600 * 1000


def strategy_key(strategy_id: str) -> str:
    return f"{KEY}{strategy_id}"


def is_recommendation(proposee) -> bool:
    """A proposal of the common circuit's records: a strategy's recommendation, or a manual trade (its key `MANUAL_KEY`,
    under the same prefix, so that the nine readers recognise it by the same predicates — mandate §1.1)."""
    return isinstance(proposee, dict) and str(proposee.get("strategy_id", "")).startswith(KEY)


#: A MANUAL TRADE'S PROPOSAL KEY (manual trade process mandate §1.1): « manual » is reserved — no strategy takes it
#: (`strategies.store.RESERVED`)
MANUAL_KEY = f"{KEY}manual"


def is_manual(proposee) -> bool:
    return isinstance(proposee, dict) and proposee.get("strategy_id") == MANUAL_KEY


def rec_id_of(proposee: dict) -> "str | None":
    m = _REC_RE.match(str(proposee.get("objective", "")))
    return m.group(1) if m else None


def _ms(iso: str) -> int:
    return int(datetime.strptime(iso[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp() * 1000)


def _paris_hm(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).astimezone(PARIS).strftime("%H:%M")


def _decimals(r: dict) -> int:
    return tg._decimals(r["entry"]["worst_entry"], r["stop"], r["target"]["price"], r["entry"].get("reference_price"))


def _long(r: dict) -> bool:
    return r["direction"] == "long"


def figures(r: dict, quote: "dict | None" = None) -> dict:
    """The recommendation's own figures, at its worst entry (its size and risk as computed) — or, once
    quoted (shown = sent, 2026-10-12), the order's exact limit, size and risk."""
    limit, stop, target = D(r["entry"]["worst_entry"]), D(r["stop"]), D(r["target"]["price"])
    qty, loss = D(r["risk"]["size"]), D(r["risk"]["loss"])
    rr = recs.rr(r)
    if quote is not None:
        limit, qty, loss = D(quote["limit_px"]), D(quote["qty"]), D(quote["risk_usd"])
        rr = None if limit == stop else (abs(target - limit) / abs(limit - stop)).quantize(D("0.1"))
    return {"limit": limit, "stop": stop, "target": target, "qty": qty, "loss": loss, "rr": rr,
            "notional": qty * limit, "stop_pct": ((stop - limit) / limit * 100).quantize(D("0.1")),
            "risk_pct": (D(r["risk"]["per_plan"]) * 100).normalize(),
            #: WHAT THE RISK IS MEASURED ON: once quoted, the order's own basis (« 1 % of $400 », « max $5 »,
            #: Vincent 2026-10-12); before, the recommendation's share of its base
            "basis": (quote or {}).get("risk_basis") or f"{(D(r['risk']['per_plan']) * 100).normalize():f}%"}


def _signed_pct(x: D) -> str:
    return f"{'+' if x >= 0 else '−'}{abs(x)}%"


def strategy_name_of(proposee: dict) -> str:
    """The strategy's name, as the proposal's objective sealed it."""
    m = re.match(r"^recommendation \S+ · (.+?) v\d+ [0-9a-f]+ · ", str(proposee.get("objective", "")))
    return m.group(1) if m else ""


def card(r: dict, number: int, **kw) -> str:
    """The card (`_card`); a recommendation of a version with roles (lot 6a) adds its three lines — « Context »,
    « Trigger », « Abstains when » — before the page's link. Without roles, the card as before."""
    if r.get("origin") == recs.MANUAL:
        #: A MANUAL TRADE HAS NO CARD (arbitrage A, ratified 2026-11-02): nothing is written, nothing is sent — its page
        #: is its only surface
        return ""
    text, said = _card(r, number, **kw), r.get("roles")
    if said and r.get("waiting"):
        #: A PREPARED ENTRY'S TRIGGER IS ITS OWN LINE (review of 86252c6a): never repeated as « Entry » at its foot
        said = [x for x in said if x[0] != "Entry"]
    if not said:
        return text
    lines = "\n".join(f"{_b(esc(word))} {esc(' · '.join(texts))}" for word, texts in said)
    link = text.rfind("\n\n<a href=")
    return text + "\n\n" + lines if link < 0 else text[:link] + "\n\n" + lines + text[link:]


def _card(r: dict, number: int, *, price=None, off: "str | None", page_url=None, testnet=None, plan=None) -> str:
    """THE CARD — Momentum's validated card itself (`momentum_breakout/telegram.plan_card`), the strategy named
    first (Vincent, 2026-10-10/11): the same figures as the trade page (the size rule at the price now). A short,
    which Momentum's card does not know, keeps the same grammar. ONE RR AND ONE SIZE AT ONE PRICE, both sides
    (grouped validation, 2026-10-15: PAXG's card ≈ 0.208 PAXG · $861 at RR 8.2 beside its page's 0.12 PAXG · $498):
    the page's own figures (`tg.numbers`, `tg.rr_line`) at the price the card shows."""
    from openinterests.research import recommendations as _recs
    view = _recs.as_fiche(r, number=number)
    view["approval"] = None
    #: THE ORDER'S RISK, as the service read it from the profile with the card (Vincent, 2026-10-12), and the asset's
    #: daily volatility read with it (Portfolio mandate rev. 3 §1.6): the card's size is the page's
    read = (testnet or {}).get("plan") or plan or {}
    for k in ("risk_budget", "risk_unset", "vol_1d"):
        if read.get(k):
            view[k] = read[k]
    if _long(r):
        body = tg.plan_card(view, number, page_url=page_url, price=price,
                            testnet={"proposee": {}, "busy": testnet.get("busy")} if testnet else None,
                            off=None if testnet else (off or tg.NO_ORDER_DEFAULT), live_rr=True)
        return "\n".join([_b(esc(r["strategy"]["name"])), body])
    coin, n = r["instrument"], tg.numbers(view, price=price)
    side = tg.side_word(r)
    #: THE STRATEGY FIRST, on its own line (Vincent, 2026-10-10: « identifier facilement la stratégie »)
    lines = [_b(esc(r["strategy"]["name"])),
             _b(f"{label(number)} {coin} · {side}") + esc((f" · {_shown()} order" if _shown() else " · order") if testnet else " · recommendation")]
    if not recs.endless(r):                            # no duration (Builder cadrage 42, § 2): no « Valid until »
        lines.append(f"⏰ Valid until {_b(tg._deadline(r['valid_until_ms'], _ms(r['issued_at'])))}")
    if r.get("status") != "open":
        lines.append(_b("⛔ " + esc(f"Closed: the recommendation {r.get('status')}.")))
    elif testnet:
        #: THE TESTNET ORDER CARD (execution mandate lot 3): Momentum's refusals, on the plan view
        state = tg.approval_refusal(testnet["plan"], price, testnet=True)
        if state and state.startswith("Closed"):
            lines.append(_b("⛔ " + esc(state)))
        elif testnet.get("busy"):
            lines.append(_b("⛔ " + esc(f"Not executable now: {testnet['busy']}.")))
        elif state:
            lines.append(_b("⚠️ " + esc(state)))
    elif off:
        lines.append(_b("⛔ " + esc(f"No order can be sent: {off}.")))
    lines.append("")
    if price is not None:
        lines.append(f"Price {_b(tg.px(price[0]))} "
                     + esc(f"· {local_time(price[1] // 1000)}" + ("" if testnet or not _shown() else " · Mainnet")))
    else:
        lines.append(esc("Price unavailable"))
    if view.get("wait") or view.get("limit_order"):
        #: A PREPARED ENTRY (M3, lot P4): its page's words, at its own price
        o = (view.get("wait") or {}).get("order") or view.get("limit_order")
        lines += tg.prepared_lines(view, tg.numbers(view, price=None if o is None else (D(str(o["price"])), 0)))
        return "\n".join(lines + (["", f'<a href="{esc(page_url)}">Plan ›</a>'] if page_url else []))
    lines.append(f"Entry {_b(esc(tg.market_entry(view, n['limit'])))}")
    lines.append(f"Stop loss {_b(tg.px(n['stop']))} " + esc(f"· {_signed_pct(n['stop_pct'])}"))
    lines.append(f"Target {_b(tg.px(n['target']))} " + esc(f"· {r['target']['kind']}"))
    if xr.kind(r.get("exit_rule")) != xr.HOLD:                      # a hold's card is today's (revision 2)
        lines.append(f"Exit rule {_b(xr.text(r.get('exit_rule')))}")
    lines.append(tg.rr_line(view, n))
    if n["qty"] is None:
        #: no size: what is missing, never a zero (Vincent, 2026-10-12)
        lines.append(f"Size {_b('—')} " + esc(f"· {n['no_size']}"))
    else:
        notional = f"${n['notional'].quantize(D(1)):,}"
        lines.append(f"Size {_b(esc(f'≈ {tg.qty_text(n['qty'])} {coin}'))} "
                     + esc(f"· {notional}" + (" · set at Confirm" if testnet else "")))
    #: NO RISK LINE (Vincent, 2026-10-13): the stop loss states it, as on the web block
    if page_url:
        lines += ["", f'<a href="{esc(page_url)}">Plan ›</a>']
    return "\n".join(lines)


_PAGE_RE = re.compile(r" · page (\S+)$")


def page_of(proposee: dict) -> "str | None":
    m = _PAGE_RE.search(str(proposee.get("objective", "")))
    return m.group(1) if m else None


def trade_lines(r: dict, price=None, *, testnet: bool = False, quote: "dict | None" = None) -> list:
    """The card's figures, both directions: Price, Entry, Stop loss, Target, RR, Size, Risk — the quote's
    exact ones once quoted."""
    d, coin, n = _decimals(r), r["instrument"], figures(r, quote)
    lines = []
    if price is not None:
        lines.append(f"Price {_b(tg.px(price[0]))} "
                     + esc(f"· {local_time(price[1] // 1000)}" + ("" if testnet or not _shown() else " · Mainnet")))
    else:
        lines.append(esc("Price unavailable"))
    lines.append(f"Entry {_b(esc(('≤ ' if _long(r) else '≥ ') + tg.px(n['limit'])))}")
    lines.append(f"Stop loss {_b(tg.px(n['stop']))} " + esc(f"· {_signed_pct(n['stop_pct'])}"))
    lines.append(f"Target {_b(tg.px(n['target']))} " + esc(f"· {r['target']['kind']}"))
    where = "the buy limit" if _long(r) else "the sell limit"
    if n["rr"] is not None:
        lines.append(f"RR {_b(esc(str(n['rr'])))} " + esc(f"· from {where} {tg.px(n['limit'])}"))
    notional = f"${n['notional'].quantize(D(1)):,}"
    if quote is not None:
        lines.append(f"Size {_b(esc(f'{tg.qty_text(n['qty'])} {coin}'))} " + esc(f"· {notional}"))
    else:
        lines.append(f"Size {_b(esc(f'≈ {tg.qty_text(n['qty'])} {coin}'))} "
                     + esc(f"· {notional}" + (" · set at Confirm" if testnet else "")))
    return lines


def short_confirmation(r: dict, number: int, *, price, until_ts, quote: "dict | None" = None) -> str:
    """A SHORT's confirmation screen, in Momentum's grammar (`testnet.confirmation`): the order Confirm
    sends — exactly the quote shown (2026-10-12), a sale at its limit at least."""
    coin = r["instrument"]
    lines = [_b(f"Confirm {label(number)} {coin}?") + esc(f" · {_shown()} order" if _shown() else ""), "", esc(tg.side_word(r, quote))]
    from openinterests.research.momentum_breakout import testnet as tn
    from openinterests.orders import sizing
    view = tn.prepared_view({"recommendation": r})
    if view.get("wait") and not view["wait"].get("order"):
        #: B'S LEVERAGE IS SET ON THE ORDER SENT AT ITS TRIGGER (independent review of 04b4952a): its side alone
        lines[-1] = esc(tg.side_word(r))
    if (view.get("wait") or view.get("limit_order")) and quote is not None:
        #: A PREPARED ENTRY (M3, lot P4): its page's words — its condition, its limit, its Target's rule
        from openinterests.research import recommendations as _recs
        fiche = dict(_recs.as_fiche(r), **view)
        if price is not None:
            lines.append(f"Price {_b(tg.px(price[0]))} " + esc(f"· {local_time(price[1] // 1000, seconds=True)}"))
        lines += tg.prepared_lines(fiche, tg.numbers(fiche, price=(D(str(quote["limit_px"])), 0),
                                                     quantity=quote["qty"]))
        if until_ts:
            lines += ["", f"⏰ Confirm within 60 s, by {_b(local_time(until_ts, seconds=True))}"]
        return "\n".join(lines)
    #: THE ORDER IN THE CARD'S LINES, as a long's confirmation (Vincent, 2026-10-13): Price, Entry, Size, then
    #: Stop loss, Target, RR — the size once
    got = trade_lines(r, price, testnet=True, quote=quote)
    n = figures(r, quote)
    #: AS A LONG'S CONFIRMATION (Vincent, 2026-10-13): the price's time to the second, the RR « at » the limit
    if price is not None:
        got[0] = f"Price {_b(tg.px(price[0]))} " + esc(f"· {local_time(price[1] // 1000, seconds=True)}")
    got = [f"RR {_b(esc(str(n['rr'])))} " + esc(f"at {tg.px(n['limit'])}") if l.startswith("RR ") else l
           for l in got]
    lines += got[:2] + got[-1:] + got[2:-1]
    lines.append("")
    if until_ts:
        lines.append(f"⏰ Confirm within 60 s, by {_b(local_time(until_ts, seconds=True))}")
    if quote is None:
        lines.append(esc("Confirm reads the bid again and sells at that price at least; nothing under it, "
                         "the rest cancelled."))
    elif lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def _state(r: dict, now_ms: int) -> str:
    if r["status"] == "open" and r["valid_until_ms"] > now_ms:
        return "to decide"
    return "expired" if r["status"] in ("open", "expired") else r["status"]


#: THE EVENT OF THE PRICE A RECOMMENDATION WAS SENT AT (swing trader experience mandate, lot 3)
SIGNAL_PRICE = "signal_price"


def list_rr(r: dict, price) -> "D | None":
    """THE LIST'S RR AT THE PRICE READ WHEN IT IS SENT (Vincent, 2026-10-15; grouped validation: kPEPE's list read
    2.0, its card 4.2, its page 5.5): the card's and the page's own function (`ui.rr_now`); none read, no RR — never
    one at another price."""
    from openinterests.research.momentum_breakout import ui
    #: A LIMIT RESTING FROM CONFIRM (M3, lot P4; independent review, 2026-10-20): its RR at its limit, as Markets says it
    if r.get("order") and not r.get("waiting"):
        return ui.rr_now(recs.as_plan(r), D(str(r["order"]["price"])))
    return None if price is None else ui.rr_now(recs.as_plan(r), price)


def row_off(proposee: dict) -> "str | None":
    """WHY THIS PROPOSITION CAN SEND NO ORDER, compact (Vincent, 2026-10-16): its proposal's reason without the
    market it already names — « not listed on Testnet »; None for a Testnet order."""
    if proposee.get("network") != NETWORK:
        return None
    why = str(proposee.get("order_type", "")).partition(" — ")[2]
    coin = f"{proposee.get('coin')} is "
    return (why[len(coin):] if why.startswith(coin) else why) or None


def side_name(r: dict) -> str:
    return "Long" if _long(r) else "Short"


def strategy_label(r: dict) -> str:
    """The strategy's name on a list's line, the side said once after the market: « Pullback in a trend · Long »
    reads « Pullback in a trend »."""
    name, tail = r["strategy"]["name"], f" · {side_name(r)}"
    return name[:-len(tail)] if name.endswith(tail) else name


def _until(t_ms: int, ref_ms: int) -> str:
    """A line's own validity, short: an hour alone on the list's day, « Sat 02:00 » otherwise."""
    day = datetime.fromtimestamp(ref_ms / 1000, timezone.utc).astimezone(PARIS).date()
    at = datetime.fromtimestamp(t_ms / 1000, timezone.utc).astimezone(PARIS)
    return at.strftime("%H:%M") if at.date() == day else at.strftime("%a %H:%M")


def list_validity(rows: list) -> "int | None":
    """The list's validity: the one most of its markets still to decide share (the earliest among equals); None when
    none is to decide."""
    got = [x["r"]["valid_until_ms"] for x in rows if x["state"] == "to decide"]
    return min(set(got), key=lambda v: (-got.count(v), v)) if got else None


def _heads(rows: list) -> dict:
    """The rows under their subheader — one per strategy and side —, in the list's order."""
    heads = {}
    for x in rows:
        heads.setdefault((x["r"]["strategy"]["id"], x["r"]["direction"]), []).append(x)
    return heads


#: THE CHANGES A CLOSE'S LIST SAYS (lot 5): armed, invalidated, expired — the full state lives on Markets
WATCHING_EVENTS = ("armed", "invalidated", "expired")


def followed(root) -> "set | None":
    """THE STRATEGIES NOTIFIED (Vincent, 2026-11-14: « Unfollow retire du Playbook et coupe les notifications »): those
    followed once the user has chosen — an unfollowed strategy's lists and Watching never sent, its recommendations
    kept as written —, every one before any choice (`store.chosen`: nothing changed unasked)."""
    from openinterests.research.strategies import store
    return store.chosen(root)


def watching_changed(root) -> dict:
    """{close iso: [« AAVE · Pullback in a trend · armed »]} from the armed markets' cycle (`armed.LOG`), in its order;
    a strategy's name read once, its id when unread; an unfollowed strategy's never said (`followed`)."""
    from openinterests.research.strategies import armed, store
    names, out, on = {}, {}, followed(root)
    for e in armed.cycle(root):
        if e.get("event") not in WATCHING_EVENTS or (on is not None and e["strategy"] not in on):
            continue
        sid = e["strategy"]
        if sid not in names:
            try:
                names[sid] = store.name(root, sid)
            except Exception:                              # noqa: BLE001 — the id stands for an unread name
                names[sid] = sid
        out.setdefault(e["close"], []).append(f"{e['coin']} · {names[sid]} · {e['event']}")
    return out


def list_text(group: dict, rows: list, *, now_ms: int, url=None, off: "str | None" = None) -> str:
    """ONE LIST PER PASS FOR EVERY STRATEGY, WITHOUT REPETITION (Vincent, 2026-10-16), in the validated grammar
    (`telegram.scan_list`): the moment, the list's validity once, why no order can be sent once when every market
    shares one reason; then ONE subheader per strategy and side — « Pullback in a trend · Long » — and its markets
    under it, each with its RR, its validity only when it differs from the list's, and its own reason, compact, when
    the reasons differ. `off`: a reason given for the whole list (a list sent before 2026-10-16)."""
    return part_text(group, rows, rows, url=url, off=off, first=True, last=True)


def part_text(group: dict, rows: list, part: list, *, url=None, off: "str | None" = None, first: bool,
              last: bool) -> str:
    """ONE MESSAGE OF A LIST (review of #989, I-1): the list's grammar over the rows of `part` alone — the close's
    header on the first message only, each subheader again where its markets continue, Markets › on the last. The
    validity, the shared reason and each subheader's validity are the WHOLE list's (`rows`), so a list said in
    several messages reads as one. `part_text(g, rows, rows, first=True, last=True)` is the list, unchanged."""
    until = list_validity(rows)
    #: A RECAP'S LINES COME FROM SEVERAL CLOSES (Notifications framing, rev 2.1): the list's deadline only when every
    #: line to decide shares it; otherwise each strategy's, or each line's, in the list's own words
    differ = bool(group.get("recap")) and len({x["r"]["valid_until_ms"] for x in rows if x["state"] == "to decide"}) > 1
    until = None if differ else until
    offs = {x.get("off") for x in rows}
    common = off or (next(iter(offs)) if len(offs) == 1 else None)
    lines = []
    if first:
        lines.append(_b(group["moment"]))
        if until is not None:
            if until < recs.NO_END_MS:                 # no duration (Builder cadrage 42, § 2): no « Valid until »
                lines.append(f"⏰ Valid until {_b(tg._deadline(until, group['at_ms']))}")
        elif not differ and not (group.get("recap") and not rows):  # a recap of Watching alone: nothing to decide
            lines.append(esc("All decided"))
        if common:
            lines.append(_b("⛔ " + esc(f"Recommendations only: no order can be sent ({common}).")))
    every = _heads(rows)
    for head, xs in _heads(part).items():
        #: A VALIDITY ALL ITS MARKETS SHARE, said once on the subheader when it differs from the list's
        own = {x["r"]["valid_until_ms"] for x in every[head] if x["state"] == "to decide"}
        mine = next(iter(own)) if len(own) == 1 else until
        #: ITS UNITS AFTER THE SIDE, compact (designer review, 2026-10-18): « Pullback in a trend · Long · Daily → 1H »
        pair = ui.unit_pair(xs[0]["r"])
        lines += ["", _b(f"{strategy_label(xs[0]['r'])} · {side_name(xs[0]['r'])}" + (f" · {pair}" if pair else ""))
                  + (esc(f" · until {_until(mine, group['at_ms'])}") if mine != until and mine < recs.NO_END_MS else "")]
        for x in xs:
            r, state = x["r"], tg.STATES.get(x["state"], "")
            if x["state"] == "to decide" and r["valid_until_ms"] != mine and r["valid_until_ms"] < recs.NO_END_MS:
                state = f"until {_until(r['valid_until_ms'], group['at_ms'])}"
            rr = x.get("rr")
            #: A LIMIT FROM CONFIRM SAYS IT ON ITS LINE (the four journeys' review, 2026-10-29), as on Markets
            limit = ([f"Limit {tg.px((r.get('order') or {})['price'])}"]
                     if (r.get("order") or {}).get("kind") == "limit" and not r.get("waiting") else [])
            tail = limit + ([f"RR {rr}"] if rr is not None else []) + ([state] if state else [])
            if not common and x.get("off") and x["state"] == "to decide":
                tail.append(f"⛔ {x['off']}")
            lines.append(_b(r["instrument"]) + (esc(" · " + " · ".join(tail)) if tail else ""))
    if last and group.get("watching"):
        #: THE APP'S WORD (Vincent, 2026-10-18): « Watching », each line its change — armed, invalidated, expired
        lines += ["", _b("Watching")] + [esc(x) for x in group["watching"]]
    if last and url:
        lines += ["", f'<a href="{esc(str(url).rstrip("/"))}/markets/">Markets ›</a>']
    return "\n".join(lines[1:] if not first and lines[:1] == [""] else lines)


#: TELEGRAM'S LIMITS, WITH MARGINS (review of #989, I-1): a message's text is at most 4,096 UTF-16 units once its
#: entities are parsed, a keyboard at most 100 buttons. The HTML is measured — never shorter than what Telegram counts
#: —, and each line keeps room for what a later edit may add to it (« · until Sat 02:00 », a state).
MAX_UNITS = 3600
LINE_ROOM = 24
MAX_BUTTONS = 80


def _units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _fits(group, rows, part, *, url, off, first) -> bool:
    return len(part) <= MAX_BUTTONS and (
        _units(part_text(group, rows, part, url=url, off=off, first=first, last=True)) + LINE_ROOM * len(part)
        <= MAX_UNITS)


def in_order(rows: list) -> list:
    """The rows in the order the list says them: by subheader, then as given."""
    return [x for xs in _heads(rows).values() for x in xs]


def split(group: dict, rows: list, new: list, *, url=None, off: "str | None" = None, last: "list | None" = None,
          first: bool = True) -> "tuple[list, list]":
    """WHERE A LIST'S NEW ROWS GO, WITHOUT ANY FILTER OR CAP (Vincent: « aucun nouveau filtre ni plafond »): onto the
    list's `last` message while it stays within Telegram's limits, the rest into new messages, cut in the list's
    order. `rows`: every row of the list (its context). Returns (the rows added to `last`, the new messages' rows)."""
    kept, parts = list(last or []), []
    onto = []
    for x in in_order(new):
        if parts:
            if _fits(group, rows, parts[-1] + [x], url=url, off=off, first=False):
                parts[-1].append(x)
            else:
                parts.append([x])
        elif not kept or _fits(group, rows, kept + [x], url=url, off=off, first=first):
            kept.append(x)
            onto.append(x)
        else:
            parts.append([x])
    return onto, parts


def list_parts(group: dict, rows: list, *, now_ms: int, url=None, off: "str | None" = None) -> list:
    """THE LIST AS ITS MESSAGES: `[(text, rows)]` — one message, the list unchanged, while it fits; else consecutive
    messages of the same grammar, each within Telegram's limits (review of #989, I-1)."""
    ordered = in_order(rows)
    if _fits(group, ordered, ordered, url=url, off=off, first=True):
        return [(list_text(group, rows, now_ms=now_ms, url=url, off=off), rows)]
    first, more = split(group, ordered, ordered[1:], url=url, off=off, last=ordered[:1])
    parts = [[ordered[0], *first], *more]
    return [(part_text(group, ordered, p, url=url, off=off, first=i == 0, last=i == len(parts) - 1), p)
            for i, p in enumerate(parts)]


def _order(r: dict) -> tuple:
    """A list's lines: by strategy, then by market."""
    return (strategy_label(r), r["strategy"]["id"], r["instrument"], r["id"])


def _buttons(rows: list) -> list:
    """THE LIST'S OPEN BUTTONS, one per proposition in the list's order (Vincent, 2026-10-16): named by the market,
    by its side too when the market is listed twice, by its strategy when that is not enough — never two alike."""
    def name(x, how):
        r = x["r"]
        return r["instrument"] + ("" if how == 0 else f" · {side_name(r)}" if how == 1 else f" · {strategy_label(r)}")
    out = []
    for x in rows:
        how = 0
        while how < 2 and sum(name(y, how) == name(x, how) for y in rows) > 1:
            how += 1
        out.append({**x, "coin": name(x, how)})
    return out


def _trade_href(coin: str, number: int) -> str:
    """The trade page's address — Momentum's frozen template, every strategy's (Vincent, 2026-10-11)."""
    from openinterests.research.momentum_breakout import ui
    return ui.trade_href(coin, number)


#: THE PROPOSAL OF AN ENTRY CHOSEN AT THE TRADE SAYS SO in its objective (Builder cadrage 42, § 5): its card then shows
#: « Approve Market · Define Entry · Reject » (`machine/l4/emission._clavier`)
CHOSEN_AT_THE_TRADE = " · entry chosen at the trade"


def chooses(r: dict) -> bool:
    """An entry at once whose limits its engine priced: Market, or a limit chosen on its page."""
    return r.get("entry_options") is not None and not (r.get("waiting") or r.get("order"))


def proposal(r: dict, number: int, now_s: int, *, off: str, url=None) -> dict:
    """The 23-field sealed proposal, from the recommendation alone (execution mandate §3.2). A MANUAL TRADE's is sealed
    on the circuit only (`testnet_proposal`): it has no figures of its own before the Profile sizes it."""
    if r.get("origin") == recs.MANUAL:
        if off:
            raise ValueError(f"a manual trade is proposed as an order only ({off})")
        return _manual_base(r, number, now_s, url=url)
    key, n = strategy_key(r["strategy"]["id"]), figures(r)
    s = r["strategy"]
    return sealed({
        "account": f"{NETWORK} — no order account, no key",
        "cloid": client_id(key, r["instrument"], number, "open"), "coin": r["instrument"],
        "exposure_after": "none",
        "expected_return": f"Target {r['target']['price']} · {r['target']['kind']}",
        "fees": "taker 0.045% at entry and at exit (estimate)",
        "funded_capital": str(r["risk"]["base_amount"]),
        "funding": "hourly funding, as Hyperliquid pays it",
        "hash": "", "intention_id": intention_id(number, now_s, PREFIX),
        "limit_px": r["entry"]["worst_entry"], "network": NETWORK,
        "not_after": utc(r["valid_until_ms"] // 1000), "not_before": utc(now_s),
        "notional_estimate": str(n["notional"]),
        "objective": (f"recommendation {r['id']} · {s['name']} v{s['version']} {s['sha256'][:12]}"
                      + ("" if recs.endless(r) else f" · valid until {r['valid_until']}")
                      #: AN ENTRY CHOSEN AT THE TRADE (Builder cadrage 42, § 5): its card's « Define Entry » opens its page
                      + (CHOSEN_AT_THE_TRADE if chooses(r) else "")
                      #: A WAIT'S PAGE IS ITS OWN (the four journeys' review, 2026-10-29): its order's messages link it
                      + (f" · page {str(url).rstrip('/')}"
                         f"{ui.wait_href(r['id']) if r.get('waiting') else _trade_href(r['instrument'], number)}"
                         if url else "")),
        "order_type": f"none — {off}", "quantity": str(r["risk"]["size"]),
        "reason": "\n".join([f"{s['name']} · {r['direction']}",
                             *[f"• {v['element']} {v.get('value')}" for v in r.get("verdicts", [])]]),
        "risk_to_stop": str(r["risk"]["loss"]), "side": "buy" if _long(r) else "sell",
        "stop_rule": f"{r['stop']} · the strategy's stop, never moved",
        "unbounded_residual": f"none — {NETWORK}",
    })


def _manual_base(r: dict, number: int, now_s: int, *, url=None) -> dict:
    """A MANUAL TRADE'S SHEET BEFORE THE CIRCUIT'S FIELDS (mandate §1.1): « manual <id> · <side> », its page named; its
    figures — size, risk, value — are the order's, set by `testnet_proposal` from the Profile."""
    return {"cloid": client_id(MANUAL_KEY, r["instrument"], number, "open"), "coin": r["instrument"], "hash": "",
            "funding": "hourly funding, as Hyperliquid pays it", "intention_id": intention_id(number, now_s, PREFIX),
            "not_after": utc(r["valid_until_ms"] // 1000), "not_before": utc(now_s),
            "objective": (f"manual {r['id']} · {r['direction']}"
                          + (f" · page {str(url).rstrip('/')}{_trade_href(r['instrument'], number)}" if url else "")),
            "reason": f"Manual · {r['direction']}", "side": "buy" if _long(r) else "sell"}


from openinterests.research.activations import DIRECTIONS  # noqa: E402 — the circuit's, one definition


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.research.momentum_breakout import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.research.momentum_breakout import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.prefix()


def testnet_proposal(r: dict, number: int, now_s: int, *, account: str, sz_decimals: int, url=None, root=None):
    """THE TESTNET ORDER PROPOSAL of a recommendation, typed as Momentum's (`testnet.fiche_for`): the
    caps the order is sent within — a float limit (the worst entry, representable, rounded down) and a
    float quantity cap — or `(None, why)`. Its size is re-computed at the send (lot 4)."""
    from openinterests.research.momentum_breakout import testnet as tn
    from openinterests.orders import sizing
    from openinterests.research.paper.model import fmt_usd
    if r["direction"] not in DIRECTIONS:
        return None, f"{r['direction']} orders are not delivered yet"
    from openinterests.research.momentum_breakout import profile
    #: THE ORDER'S RISK, READ FROM THE PROFILE (Vincent, 2026-10-12): none set, no order proposed
    plan = profile.attach(root, recs.as_plan(r)) if root is not None else recs.as_plan(r)
    #: A MANUAL TRADE IS SIZED AT ITS SEND, AT THE LIMIT THE QUOTE SENDS (the size rule, `quotes.quote`): its sheet asks
    #: the size at the price it was prepared at, as its sealed quantity is (`quantity_cap`) — never at the worst entry
    #: its 1 % cap allows, which refused an order whose quote was above Hyperliquid's minimum (scene S-A, 2026-11-19);
    #: the quote, at its own limit, refuses what the rule refuses there. A manual limit is sized at its limit, as before
    market = r.get("origin") == recs.MANUAL and not r.get("order")
    size, why = (sizing.size_at(plan, plan["execution"]["suggested"]["entry_price"], sz_decimals) if market
                 else sizing.size_for(plan, sz_decimals))
    if size is None:
        return None, why
    limit, cap = sizing.max_price(plan, sz_decimals), sizing.quantity_cap(plan, sz_decimals)
    if limit is None:
        return None, f"the {'sell' if r['direction'] == 'short' else 'buy'} limit is not representable on this contract"
    prepared = _prepared_limit(r, plan, limit, sz_decimals,
                               moved=recs.entry_price(root, r["id"]) if root is not None else None)
    if prepared is not None and prepared[0] is None:
        return None, prepared[1]
    base = proposal(r, number, now_s, off="", url=url)
    #: THE RISK ON THE ALLOCATED CAPITAL the profile gives (swing product mandate, lot 4), as `size_for` sized it
    risk = D(str(plan["risk_budget"]["usd"])).quantize(D("0.01"))
    #: WHAT THE SIZE IS TAKEN ON: a strategy's share of the base re-read; A MANUAL TRADE's, the Profile's max (§1.2)
    sized = (f"sized at most ${risk:,.2f} at risk ({plan['risk_budget']['basis']})" if r.get("origin") == recs.MANUAL
             else f"sized {(D(r['risk']['per_plan']) * 100).normalize():f}% at risk")
    fiche = dict(base, hash="")
    fiche.update({
        "account": account, "network": _circuit(),
        "order_type": ((f"limit IOC 0.2% under the {_where()} bid read when the order leaves, at least the sell "
                        if r["direction"] == "short" else
                        f"limit IOC 0.2% over the {_where()} ask read when the order leaves, at most the buy ")
                       + f"limit; {sized} at that limit on the base re-read then; any quantity "
                         f"not filled at once is cancelled"),
        "limit_px": limit, "quantity": float(cap),
        #: THE VALUE CAP IS THE ALLOCATED CAPITAL (Vincent, 2026-10-13), as `quantity_cap` seals it — a manual trade
        #: without one (R6 §2.2), its sealed quantity at its limit
        "notional_estimate": f"at most {fmt_usd(sizing.allocated(plan) or D(str(cap)) * D(str(limit)))}",
        "risk_to_stop": str(risk), "funded_capital": str(plan["risk_budget"]["allocated_usd"] or "not set"),
        "exposure_after": f"at most {cap} {r['instrument']} {r['direction']}, on {_where()}",
        #: THE RULE AFTER THE FILL, SEALED (lot 6b): approving the order approves it; a hold adds nothing
        "expected_return": (f"the position {'bought back' if r['direction'] == 'short' else 'sold'} at the Target "
                            f"{r['target']['price']}, or it exits at the stop" + xr.sealed(r.get("exit_rule"))),
        "fees": f"Hyperliquid {_pre()}taker fee on each fill, read from the fills",
        "stop_rule": f"{r['stop']} · a stop order is placed on {_where()} as soon as any quantity is filled, "
                     f"sized to the position",
        #: TRUE ON ITS NETWORK ONLY (M1): Testnet's funds are no capital; Mainnet's are
        "unbounded_residual": ("Testnet funds — no real capital" if _said() == "Testnet"
                               else "real capital — a gap past the stop is not bounded"),
    })
    if prepared is not None:
        px, qty = prepared
        side = "sell" if r["direction"] == "short" else "buy"
        fiche.update({
            "order": "limit", "tif": "Gtc", "limit_px": px, "quantity": float(qty),
            "order_type": (f"limit Gtc to {side} at {px}{_on_level(r)}, resting on {_where()} until filled, cancelled"
                           + (f", or {cancelled_if(r)}" if r.get("origin") == recs.MANUAL
                              else f" or the recommendation's validity{_contract_words(r)}")
                           + f"; {sized} at that price; the stop attached"),
            "exposure_after": f"{qty} {r['instrument']} {r['direction']} once filled, on {_where()}",
        })
    return sealed(fiche), ""


def waiting_proposal(w: dict, number: int, now_s: int, *, account: str, sz_decimals: int, url=None, root=None):
    """THE SHEET OF A WAIT (Mainnet readiness plan, M3, lot P3), what Approve and Confirm decide before the trigger:
    B — at once after the trigger, `once · Ioc`, its CAPS (the price at most the trigger's level plus its share, the
    size at most the risk at that cap); C — a limit placed at the trigger close, `limit · Gtc`, its EXACT price and
    the size at it; both with `send_after` naming the configuration and the entry's unit. `(sheet, "")` or
    `(None, why)`. Valid until the wait ends."""
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    from openinterests.research.momentum_breakout import profile
    from openinterests.research.momentum_breakout import testnet as tn
    from openinterests.orders import sizing
    base, why = testnet_proposal({k: v for k, v in w.items() if k != "order"}, number, now_s, account=account,
                                 sz_decimals=sz_decimals, url=url, root=root)
    if base is None:
        return None, why
    plan = profile.attach(root, recs.as_plan(w)) if root is not None else recs.as_plan(w)
    short, tf = w["direction"] == "short", w["trigger"].get("timeframe") or w["configuration"]["timeframe"]
    after = {"configuration": str(w["configuration"]["id"]), "timeframe": tf}
    order = w.get("order")
    if order is None:
        px = base["limit_px"]
        kind, tif, how = "once", "Ioc", f"at once after the {tf} close that passes the trigger, at {'least' if short else 'most'} {px}"
    else:
        px = representable_price(float(D(str(order["price"]))), side=SELL if short else BUY,
                                 sz_decimals=sz_decimals, ecart=D(0))
        if px is None:
            return None, "the limit price is not representable on this contract"
        kind, tif, how = "limit", "Gtc", f"a limit Gtc at {px} placed after the {tf} close that passes the trigger"
    moved = recs.entry_price(root, w["id"]) if root is not None else None
    if moved is not None:
        #: THIS TRADE'S PRICE SET ON ITS PAGE (M3, lot P4): B's cap, C's limit — never beyond the plan's cap
        got = representable_price(float(moved), side=SELL if short else BUY, sz_decimals=sz_decimals, ecart=D(0))
        if got is None:
            return None, "the price set is not representable on this contract"
        if (got < base["limit_px"]) if short else (got > base["limit_px"]):
            return None, f"the price set {got} is beyond the plan's {'floor' if short else 'cap'} {base['limit_px']}"
        px = got
        how = how.replace(str(base["limit_px"]), str(px)) if order is None else \
            f"a limit Gtc at {px} placed after the {tf} close that passes the trigger"
    qty, why = sizing.size_at(plan, px, sz_decimals)
    if qty is None:
        return None, why
    fiche = dict(base, hash="")
    fiche.update({"order": kind, "tif": tif, "send_after": after, "limit_px": px, "quantity": float(qty),
                  "order_type": f"{how}; sized at most the risk at that price; nothing on {_where()} before"})
    return sealed(fiche), ""


def prepared_sheet(r: dict, number: int, now_s: int, *, account: str, sz_decimals: int, url=None, root=None):
    """A PREPARED ENTRY'S SHEET (M3, lot P4): a wait's (B, C), or A's limit resting from Confirm."""
    return (waiting_proposal if r.get("waiting") else testnet_proposal)(
        r, number, now_s, account=account, sz_decimals=sz_decimals, url=url, root=root)


def propose_wait(root, approval, w: dict, *, account: str, sz_decimals: int, now_ms: int, url=None) -> dict:
    """A WAIT PROPOSED (Mainnet readiness plan, M3): its sheet written under the next number, without Telegram — a
    wait is opened from Watching; the proposal line, or a refusal."""
    from openinterests.research.machine.execution import ExecutionRefusal
    lines = registry.read(Path(approval) / INTENTIONS)
    if lines["verdict"] not in (registry.INTACT, registry.ABSENT):
        raise ExecutionRefusal(f"the intentions' register is {lines['verdict']}")
    number = max([signal_number(l.get("intention_id", "")) or 0 for l in lines.get("lines") or ()
                  if l.get("event") == PROPOSEE], default=0) + 1
    fiche, why = prepared_sheet(w, number, now_ms // 1000, account=account, sz_decimals=sz_decimals, url=url,
                                root=root)
    if fiche is None:
        raise ExecutionRefusal(why)
    key = MANUAL_KEY if w.get("origin") == recs.MANUAL else strategy_key(w["strategy"]["id"])
    writer = Proposer(Path(approval) / INTENTIONS, strategy_id=key, nonces=_nonce)
    try:
        return writer.propose(fiche, boundary=number)
    finally:
        writer.close()


def propose_manual(root, approval, m: dict, *, account: str, sz_decimals: int, now_ms: int, url=None) -> dict:
    """A MANUAL TRADE PROPOSED AT ITS APPROVE (manual trade process mandate §1.1): its sheet under the next number, as
    a prepared entry's is, without Telegram — no card proposes a manual trade (§1.6); the proposal line, or a
    refusal. Its number is its trade page's from then on."""
    return propose_wait(root, approval, m, account=account, sz_decimals=sz_decimals, now_ms=now_ms, url=url)


def wait_sheet_current(line: dict, w: dict, *, now_s: int, account: str, sz_decimals: int, root=None) -> bool:
    """WHETHER A WAIT'S PROPOSAL STILL STATES ITS FIGURES (M3, lot P4): the sheet the wait gives now, under the same
    number, sends the same order — price, size, stop, how, when and until. A wait whose figures moved since is
    proposed anew."""
    fiche, _why = prepared_sheet(w, signal_number(line["intention_id"]), now_s,
                                 account=account, sz_decimals=sz_decimals, root=root)
    keys = ("coin", "side", "limit_px", "quantity", "order", "tif", "send_after", "stop_rule", "not_after")
    return fiche is not None and all(fiche.get(k) == line.get(k) for k in keys)


def cancelled_if(r: dict) -> str:
    """WHAT ENDS A LIMIT NOT FILLED, IN ONE LINE (Builder cadrage 42, § 1, « Cancelled if »): a version in the new form,
    its contract's ends (R1) — « 1H close < 3.3 · Target or stop first »; a version before, its own — « not filled by
    Sun 4 Oct 02:00 » (§ 4: no new end applies to it in silence)."""
    ends = r.get("ends") or {}
    if ends.get("contract"):
        return " · ".join([_at_quote(x["words"]) for x in ends.get("fails") or ()] + ["Target or stop first"])
    return f"not filled by {tg._deadline(r['valid_until_ms'], _ms(r['issued_at']))}"


def _at_quote(words: str) -> str:
    """AN END'S LEVEL AS HYPERLIQUID QUOTES IT (lot B4's review: « 1H close < 3.3 » beside a plan in « $3.3000 »): the
    price that closes the words, at the market's own decimals — « 1H close < 3.3000 »."""
    from openinterests.research.momentum_breakout import chart
    head, _, px = words.rpartition(" ")
    try:
        x = D(px)
    except Exception:                                    # noqa: BLE001 — words without a price stay as they are
        return words
    return f"{head} {x.quantize(D(1).scaleb(-chart.price_decimals(x)))}"


def _contract_words(r: dict) -> str:
    return f", or {cancelled_if(r)}" if (r.get("ends") or {}).get("contract") else ""


def _on_level(r: dict) -> str:
    """THE KEY LEVEL THE LIMIT IS ON, SEALED WITH IT (the automatic key level, 2026-10-27): « on the Weekly high of
    20 Oct » — approving the order approves that level; « » for any other limit."""
    level = (r.get("order") or {}).get("level") or {}
    return f" on the {level['words']}" if level.get("words") else ""


def _prepared_limit(r: dict, plan: dict, cap_px: float, sz_decimals: int, moved=None) -> "tuple | None":
    """A · A LIMIT RESTING FROM CONFIRM (Mainnet readiness plan, M3): the recommendation's entry `order`
    `{"kind": "limit", "price"}` gives the exact price, known and confirmed at Confirm — `(price, quantity)` at
    that price by the size rule, or `(None, why)`; None for today's immediate entry. The three bounds held together:
    Long, the price at most the plan's buy limit and above the stop; Short, at least the sell limit and under it."""
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    from openinterests.research.momentum_breakout import testnet as tn
    from openinterests.orders import sizing
    order = r.get("order")
    if order is None:
        return None
    if not isinstance(order, dict) or order.get("kind") != "limit" or order.get("send_after"):
        return None, f"the entry order {order!r} is not delivered yet"
    short = r["direction"] == "short"
    try:
        #: THIS TRADE'S PRICE SET ON ITS PAGE (M3, lot P4), within the same three bounds
        px = representable_price(float(D(str(moved if moved is not None else order["price"]))),
                                 side=SELL if short else BUY, sz_decimals=sz_decimals, ecart=D(0))
    except (KeyError, ArithmeticError, TypeError, ValueError):
        px = None
    if px is None:
        return None, "the limit price is not representable on this contract"
    if (px < cap_px) if short else (px > cap_px):
        where = "under the plan's sell" if short else "above the plan's buy"
        return None, f"the limit {px} is {where} limit {cap_px}"
    #: THE STOP'S SIDE AND THE SIZE AT THAT PRICE: the size rule's own (`size_at` refuses a price not beyond the stop)
    qty, why = sizing.size_at(plan, px, sz_decimals)
    return (px, qty) if qty is not None else (None, why)


#: WHY A RECOMMENDATION WAS ONLY THAT, while it lasted: once the circuit can take it, it is proposed
#: anew as a Testnet order (Momentum's `notify._upgrade`, BRENTOIL 2026-10-04)
#: the circuit's network, as each says it (M1; Mainnet never named, Vincent 2026-10-19), and the words of M1 part 4
TRANSIENT = tuple(x for pre, where in (("Testnet ", "Testnet"), ("", "Hyperliquid"), ("Mainnet ", "Mainnet"))
                  for x in (f"{pre}orders are off", f"{pre}orders are not authorized", f"{where} could not be read"))
AGAIN = "again-requests.jsonl"
AGAIN_STATE = "telegram/again.json"


#: AN ATTEMPT NOT ENDED: still to decide, or approved and still being carried out (`recommendations.outstanding`)
TO_DECIDE, IN_FLIGHT = "it is still to decide", "its approval is still being carried out"


def again_refusal(r: dict, events, *, decided, trades, now_ms: int, attempt: str) -> "str | None":
    """THE ATTEMPTS' RULE (execution mandate §3.5, ratified 2026-10-10): a new attempt only when the last
    one is terminal with ZERO filled size — rejected, or approved and never executed (`no_trade`, or
    `closed` « not filled » in the trader's log) —; never while its outcome is unknown, never after any
    fill (partial included: at most one position per recommendation), never past its validity."""
    if any(e.get("kind") == "filled" for e in events):
        return "a trade was taken on it"
    if r["status"] != "open":
        return f"the recommendation {r['status']}"
    if now_ms >= r["valid_until_ms"]:
        return "the recommendation expired"
    if decided == "refusée":
        return None
    if decided != "approuvée":
        return TO_DECIDE
    mine = [l for l in trades if l.get("intention_id") == attempt]
    if any(l.get("event") == "entry" for l in mine):
        return "a trade was taken on it"
    if any(l.get("event") == "no_trade" or (l.get("event") == "closed" and l.get("outcome") == "not filled")
           for l in mine):
        return None
    return IN_FLIGHT


def no_order_reason(root, now_ms: int) -> str:
    """Why no order can be sent through a recommendation now (execution mandate §5: none can,
    until the common circuit is delivered and its GO given)."""
    from openinterests.research.momentum_breakout import trader
    state = trader.read_state(root, now_ms)
    if not state:
        return f"{_pre()}orders are off"
    if not state.get("open"):
        return f"{_pre()}orders are not authorized"
    return "the common order circuit is not delivered yet"


def _list_off(proposals) -> "str | None":
    """THE LIST'S ⛔ LINE (Vincent, 2026-10-11: corrected): said only when NO recommendation of the list can
    send an order — never while one of them is a Testnet order — with their reasons."""
    ps = list(proposals)
    if not ps or any(p.get("network") != NETWORK for p in ps):
        return None
    why = sorted({str(p.get("order_type", "")).partition(" — ")[2] for p in ps} - {""})
    return "; ".join(why) or None


def _testnet_reader():
    def read(body):
        from openinterests.research.machine.l4.service import testnet_reader
        return testnet_reader()(body)
    return read


def _sha(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()


def _messages(shown: dict) -> list:
    """A list's messages, in order: its record is its first message (`message_id`, `text`, `keys`), `more` the next
    ones (review of #989, I-1) — a list sent in one message has none, as every list before."""
    return [shown, *shown.get("more", [])]


def _recs_of(shown: dict, n: int) -> list:
    """The recommendations the `n`-th message of a list lists: a next message's own; the first, the list's others."""
    if n:
        return shown["more"][n - 1]["recs"]
    others = {i for m in shown.get("more", []) for i in m["recs"]}
    return [i for i in shown.get("recs", []) if i not in others]


class Notifier:
    """One run: a list per pass of an active strategy, its recommendations proposed on it, the
    lists kept up to date. Writes `intentions.jsonl` through the shared proposer only."""

    def __init__(self, *, root, approval_dir, transport, jeton, chat, now_ms: int, url=None, testnet_info=None,
                 render=None, pictures_wait_s: "int | None" = None, pictures=None):
        self.root, self.approval = Path(root), Path(approval_dir)
        #: how long a new list waits for its cards' pictures (`PICTURES_WAIT_S` in production), None: never; `pictures`
        #: the pictures' unit (`chart.PicturesUnit` in production), asked a run when one ended without the list's
        self.pictures_wait_s, self.pictures = pictures_wait_s, pictures
        self._held_bad = False
        #: THE PAGES BEFORE THE BUTTONS (Vincent, 2026-10-11: « Plan » opened a 404 — the card came before its page):
        #: once proposals are written, their trade pages are written, and only then do the lists get their buttons
        self._render = render
        self._testnet_info = testnet_info or _testnet_reader()
        self.transport, self.jeton, self.chat, self.now_ms, self.url = transport, jeton, chat, now_ms, url
        self.sent = []
        self._read_px = {}

    def _lists_path(self) -> Path:
        return self.root / recs.DIR / LISTS

    def _lists(self) -> dict:
        p = self._lists_path()
        return json.loads(p.read_text()) if p.exists() else {}

    def _save(self, lists: dict) -> None:
        p = self._lists_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(lists))
        os.replace(tmp, p)

    def _registry(self) -> list:
        etat = registry.read(self.approval / INTENTIONS)
        return list(etat["lines"]) if etat["verdict"] == registry.INTACT else []

    def _circuit(self) -> dict:
        """The circuit as the trader states it, and Testnet's contracts when it is open."""
        from openinterests.research.momentum_breakout import trader
        state = trader.read_state(self.root, self.now_ms)
        out = {"state": state, "sizes": None}
        if state and state.get("open"):
            try:
                meta = self._testnet_info({"type": "meta"})
                out["sizes"] = {a["name"]: int(a["szDecimals"]) for a in meta["universe"]}
            except Exception:                              # noqa: BLE001
                out["sizes"] = None
        return out

    def _fiche(self, r: dict, number: int, circuit: dict) -> dict:
        """A Testnet order proposal when the circuit can take this recommendation; else the
        recommendation's proposal, saying why — reasons in Momentum's notifier's order."""
        state, sizes = circuit["state"], circuit["sizes"]
        now_s = self.now_ms // 1000
        if not state:
            why = f"{_pre()}orders are off"
        elif sizes is not None and r["instrument"] not in sizes:
            why = f"{r['instrument']} is not listed on {_where()}"
        elif not state.get("open"):
            why = f"{_pre()}orders are not authorized"
        elif sizes is None:
            why = f"{_where()} could not be read"
        else:
            fiche, why = testnet_proposal(r, number, now_s, account=state["account"],
                                          sz_decimals=sizes[r["instrument"]], url=self.url, root=self.root)
            if fiche is not None:
                return fiche
        return proposal(r, number, now_s, off=why, url=self.url)

    def _blocked(self, lines: list, key: str, coin: str, rec_id: str) -> "str | None":
        """ONE LIVE PROPOSAL PER (strategy, market), never replaced implicitly (review 2026-10-10): the
        intention of ANOTHER recommendation still live or in flight on this market blocks this one."""
        from openinterests.research.machine.l4.lifecycle import EN_VOL, VIVANTE, fin_locale
        etat = {"verdict": registry.INTACT, "lines": lines}
        for l in lines:
            if l.get("event") != PROPOSEE or l.get("strategy_id") != key or l.get("coin") != coin:
                continue
            if rec_id_of(l) == rec_id:
                continue
            if fin_locale(etat, l["intention_id"])["fin"] in (VIVANTE, EN_VOL):
                return f"another recommendation of this strategy on {coin} is still to decide or in flight"
        return None

    def _groups(self, rs: list) -> dict:
        """The recommendations by pass: ONE LIST PER CLOSE FOR EVERY STRATEGY (Vincent, 2026-10-16: « une liste
        par stratégie par clôture → beaucoup de messages »; an hourly close since the timeframe mandate, §4: « Close ·
        11:00 Paris »), a scan's by its instant — each line a proposition, in the order of its strategy, then of its
        market."""
        from openinterests.research.strategies import engine
        scans = {c.get("at") for c in engine.closes(self.root) if c.get("status") == "manual"}
        out = {}
        for r in rs:
            scan = r["issued_at"] in scans
            key = f"scan@{r['issued_at']}" if scan else f"close@{r['close']}"
            g = out.setdefault(key, {"at_ms": _ms(r["issued_at"]), "recs": [],
                                     "moment": (f"Scan · {_paris_hm(_ms(r['issued_at']))} Paris" if scan
                                                else f"Close · {_paris_hm(_ms(r['close']))} Paris")})
            g["at_ms"] = min(g["at_ms"], _ms(r["issued_at"]))
            g["recs"].append(r)
        for g in out.values():
            g["recs"].sort(key=_order)
        #: WHAT CHANGED IN WHAT IS WATCHED AT THAT CLOSE (swing trader experience mandate, lot 5): its own group
        changed = watching_changed(self.root)
        for key, g in out.items():
            if key.startswith("close@"):
                g["watching"] = changed.get(key[len("close@"):], [])
        return out

    def run(self) -> dict:
        out = {"lists": [], "proposed": [], "refreshed": [], "errors": []}
        lines = self._registry()
        ours = {rec_id_of(l): l for l in lines if l.get("event") == PROPOSEE and is_recommendation(l)}
        every = [r for r in recs.read(self.root) if r.get("telegram") is not False]
        fresh = [r for r in every if r["status"] == "open" and r["valid_until_ms"] > self.now_ms and r["id"] not in ours]
        lists = self._lists()
        circuit = self._circuit()
        off = no_order_reason(self.root, self.now_ms)
        numbers = [signal_number(l.get("intention_id", "")) or 0 for l in lines]
        held, waiting = self._held(), {}
        #: WHEN THE LISTS LEAVE (Notifications framing, rev 2.1): at each close as before, or one recap per chosen slot
        groups, slot = self._schedule(self._groups(fresh), recaps.read(self.root))
        slot_held = False
        for key, g in sorted(groups.items(), key=lambda kv: kv[1]["at_ms"]):
            #: ONLY WHAT CAN BE DECIDED IS LISTED (Momentum's frozen rule, Vincent 2026-10-11): a recommendation
            #: waiting behind a live proposal of its strategy on its market is never a row without a button,
            #: and a pass with nothing to decide sends no list
            free, taken = [], set()
            for r in g["recs"]:
                key_ = strategy_key(r["strategy"]["id"])
                why = self._blocked(lines, key_, r["instrument"], r["id"]) or (
                    f"another recommendation of this strategy on {r['instrument']} is on this list"
                    if (key_, r["instrument"]) in taken else None)
                if why:
                    if not any(e.get("kind") == "not proposed" for e in recs.events_of(self.root, r["id"])):
                        recs.note(self.root, r["id"], {"kind": "not proposed", "why": why, "at_ms": self.now_ms})
                    continue
                taken.add((key_, r["instrument"]))
                free.append(r)
            if not free:
                if (key.startswith("slot@") or g.get("alone")) and g.get("watching") and key not in lists:
                    self._watching_alone(key, g, lists, out)
                continue
            if self._waits(key, free, held, waiting):
                slot_held = slot_held or key.startswith("slot@")
                continue
            g["recs"] = free
            n = max(numbers, default=0)
            planned = {}
            for r in g["recs"]:
                n += 1
                planned[r["id"]] = n
            numbers.append(n)
            #: EACH PROPOSAL IS BUILT BEFORE THE LIST: the list says, as the cards, whether an order can be sent
            built = {r["id"]: self._fiche(r, planned[r["id"]], circuit) for r in g["recs"]}
            #: THE RR AT THE PRICE READ NOW, each row on the network it is for, kept with the list (Vincent, 2026-10-15)
            rrs = self._rrs(g["recs"], built)
            rows = [{"r": r, "number": planned[r["id"]], "state": "to decide", "nonce": None, "rr": rrs[r["id"]],
                     "off": row_off(built[r["id"]])} for r in g["recs"]]
            #: THE MESSAGE THAT LISTS EACH PROPOSITION (review of #989, I-1): its proposal names that one
            where = self._place(key, g, rows, lists, ours, built, every, out)
            if g.get("recap") and key in lists:            # what its later edits rebuild it from
                lists[key]["recap"] = {k: g[k] for k in ("moment", "at_ms", "watching")}
                self._save(lists)
            #: EACH PROPOSAL UNDER ITS OWN STRATEGY'S KEY, every one naming the list's message (2026-10-16); one whose
            #: message was not sent is not proposed: the next pass lists it
            g["recs"] = [r for r in g["recs"] if r["id"] in where]
            #: THE SIGNAL'S PRICE (swing trader experience mandate §1, lot 3): the price the list's RR was read at, noted
            #: once on each recommendation SENT — the trade's « since signal » measures from it
            for r in g["recs"]:
                px = self._read_px.get(r["id"])
                if px is not None and not any(e.get("kind") == SIGNAL_PRICE for e in recs.events_of(self.root, r["id"])):
                    recs.note(self.root, r["id"], {"kind": SIGNAL_PRICE, "price": str(px), "at_ms": self.now_ms})
            for sid in dict.fromkeys(r["strategy"]["id"] for r in g["recs"]):
                writer = None
                try:
                    writer = Proposer(self.approval / INTENTIONS, strategy_id=strategy_key(sid), nonces=_nonce)
                    for r in (x for x in g["recs"] if x["strategy"]["id"] == sid):
                        try:
                            line = writer.propose(built[r["id"]],
                                                  boundary=planned[r["id"]], message_id=where[r["id"]])
                        except Exception as exc:           # noqa: BLE001 — the next run proposes it
                            log.error("proposal of %s failed: %s", r["id"], exc)
                            out["errors"].append((r["id"], str(exc)[:200]))
                            continue
                        ours[r["id"]] = line
                        lines.append(line)
                        out["proposed"].append(r["id"])
                except Exception as exc:                   # noqa: BLE001 — the registry is busy: next run
                    out["errors"].append((f"{key} {sid}", str(exc)[:200]))
                finally:
                    if writer is not None:
                        writer.close()
        if slot is not None and not slot_held:
            recaps.mark(self.root, [slot["key"], *slot["earlier"]], at_ms=self.now_ms, slot_ms=slot["at_ms"],
                        sent=any(k == f"slot@{slot['key']}" for k in out["lists"]))
        if waiting != held or self._held_bad:
            self._write(HELD, waiting)
        self._upgrade(lines, ours, every, circuit, out)
        self._again(lines, ours, {r["id"]: r for r in every}, circuit, out)
        self._refresh(lists, ours, {r["id"]: r for r in every}, off, out)
        return out

    def _pass_done(self, close_ms: int) -> bool:
        from openinterests.research.strategies import engine
        return any(c.get("close_ms") == close_ms and c.get("status") == "done" for c in engine.closes(self.root))

    def _schedule(self, groups: dict, prefs: dict) -> tuple:
        """`(groups to send now, the slot or None)`. A Builder scan always now. Every strategy followed at the global
        preference's moments: no per-strategy « In recaps » switch any more (Vincent, 2026-11-14), a former list never
        read. At each close: today's lists — those held by a former schedule leave as one, with the latest close's.
        At chosen times: nothing but the slot due, one recap of what is decidable now from the closes up to it — the
        trade page's own `stale_ms` — and what changed in Watching since the previous recap."""
        scans = {k: g for k, g in groups.items() if k.startswith("scan@")}
        #: UNFOLLOW CUTS THE NOTIFICATIONS (Vincent, 2026-11-14; Codex adversarial review of 98f31fd7): an unfollowed
        #: strategy's rows never listed, at each close or at chosen times — its recommendations untouched
        on = followed(self.root)
        closes = {k: dict(g, recs=[r for r in g["recs"] if on is None or r["strategy"]["id"] in on])
                  for k, g in groups.items() if not k.startswith("scan@")}
        closes = {k: g for k, g in closes.items() if g["recs"]}
        if prefs["mode"] != "times":
            set_at = prefs.get("set_at_ms") or 0
            if set_at and len(closes) > 1 and any(_ms(r["issued_at"]) < set_at for g in closes.values()
                                                  for r in g["recs"]):
                last = max(closes, key=lambda k: closes[k]["at_ms"])
                closes = {last: dict(closes[last], recs=sorted((r for g in closes.values() for r in g["recs"]),
                                                               key=_order),
                                     watching=[x for k in sorted(closes) for x in closes[k].get("watching", [])])}
            #: WATCHING ALONE AT A CLOSE (Vincent, 2026-10-30, « watching-alone »): the latest close's changes with nothing
            #: to decide — the recaps' message, once; never an older close's (no catch-up)
            changed = watching_changed(self.root)
            last = max((c for c in changed if self.now_ms - HOUR_MS < _ms(c) <= self.now_ms), key=_ms, default=None)
            if last is not None and f"close@{last}" not in closes:
                closes[f"close@{last}"] = {"at_ms": _ms(last), "recs": [], "watching": changed[last], "alone": True,
                                           "moment": f"Close · {_paris_hm(_ms(last))} Paris"}
            return {**scans, **closes}, None
        slot = recaps.due(prefs, now_ms=self.now_ms, done_keys=set(recaps.done(self.root)), pass_done=self._pass_done)
        if slot is None:
            return scans, None
        from openinterests.research.strategies import trade_top
        #: THE SLOT'S WINDOW BY PRODUCTION TIME, never the notifier's pass: a close up to the slot, produced by its end
        end = slot["at_ms"] + recaps.WAIT_MS
        rs = [r for g in closes.values() for r in g["recs"] if _ms(r["close"]) <= slot["at_ms"]
              and _ms(r["issued_at"]) <= end and trade_top.stale_ms(self.root, r["instrument"], now_ms=self.now_ms) is None]
        since, last = recaps.last_sent_ms(self.root) or prefs.get("set_at_ms", 0), {}
        for close, xs in sorted(watching_changed(self.root).items()):
            if since < _ms(close) <= slot["at_ms"]:
                last.update({x.rsplit(" · ", 1)[0]: x for x in xs})
        g = {"at_ms": slot["at_ms"], "recs": sorted(rs, key=_order), "recap": True,
             "moment": f"Recap · {slot['hm']} Paris", "watching": list(last.values())}
        return {**scans, f"slot@{slot['key']}": g}, slot

    def _watching_alone(self, key: str, g: dict, lists: dict, out) -> None:
        """WATCHING ALONE (Notifications framing, rev 2.1; at each close, Vincent 2026-10-30): a configuration armed — a
        wait to authorise —, invalidated or expired since the last recap or at the close, said even with nothing to
        decide; no button. A recap and a close's list alike."""
        text = part_text(dict(g, recap=True), [], [], url=self.url, first=True, last=True)
        for mid in self._send_parts(key, [(text, [])], out):
            lists[key] = {"message_id": mid, "text": _sha(text), "keys": _sha(None), "at": self.now_ms, "recs": [],
                          "rr": {}, **({"recap": {k: g[k] for k in ("moment", "at_ms", "watching")}}
                                       if key.startswith("slot@") else {})}  # a close's list keeps its own grammar
            out["lists"].append(key)
            self._save(lists)

    def _held(self) -> dict:
        """The lists held for their pictures: `{key: {since, asked}}`. Unreadable or invalid: none held, said once
        and written again valid — never a pass lost."""
        p = self.root / recs.DIR / HELD
        try:
            doc = json.loads(p.read_text())
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as exc:
            doc = exc
        if not isinstance(doc, dict):
            log.warning("%s unreadable (%s): no list held, written again", p, str(doc)[:120])
            self._held_bad = True
            return {}
        out = {}
        for k, v in doc.items():
            try:
                out[str(k)] = {"since": int(v["since"]), "asked": v.get("asked")} if isinstance(v, dict) \
                    else {"since": int(v), "asked": None}
            except (KeyError, TypeError, ValueError):
                self._held_bad = True
        return out

    def _write(self, name: str, doc: dict) -> None:
        p = self.root / recs.DIR / name
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(doc))
        os.replace(tmp, p)

    def _waits(self, key: str, rs: list, held: dict, waiting: dict) -> bool:
        """A list held for its cards' pictures (`PICTURES_WAIT_S`): True while one of `rs` is not settled and the
        bound, counted from the list's first wait, has not passed."""
        from openinterests.research.momentum_breakout import chart
        if self.pictures_wait_s is None or chart.pictures_settled(self.root, [r["id"] for r in rs]):
            return False
        entry = held.get(key) or {"since": self.now_ms, "asked": None}
        until = entry["since"] + self.pictures_wait_s * 1000
        #: the bound passed, or a validity ending before it: the list leaves now, never after its markets
        if self.now_ms >= until or min(r["valid_until_ms"] for r in rs) <= until:
            return False
        run = chart.last_run(self.root)
        #: A RUN ENDED AFTER THE PASS WITHOUT SEEING IT, none going: one run asked — once per run's end, so a run
        #: that saw the list (failures included) settles it and none is asked again
        if (self.pictures is not None and run is not None and run["ended_ms"] != entry["asked"]
                and run["ended_ms"] >= max(_ms(r["issued_at"]) for r in rs) and not self.pictures.active()):
            try:
                self.pictures.start()
            except Exception as exc:                       # noqa: BLE001 — the bound still sends the list
                log.error("pictures' run not asked for %s: %s: %s", key, type(exc).__name__, exc)
            entry = {**entry, "asked": run["ended_ms"]}
        waiting[key] = entry
        return True

    def _send_parts(self, key: str, texts: list, out) -> list:
        """Each message sent in turn, `[message_id]` of those sent. A REFUSED MESSAGE NEVER STOPS THE PASS (review of
        #989, I-1): logged with its close and the propositions it leaves waiting, the rest of this list waits for
        the next pass, which lists them — never swallowed."""
        sent = []
        for i, (text, part) in enumerate(texts):
            try:
                rendu = self.transport.send_message(self.jeton, self.chat, text, html=True)
            except Exception as exc:                       # noqa: BLE001 — the next pass sends it
                waiting = sum(len(p) for _, p in texts[i:])
                log.error("list %s: message %d of %d not sent, %d propositions wait for the next pass: %s",
                          key, i + 1, len(texts), waiting, exc)
                out["errors"].append((key, str(exc)[:200]))
                break
            self.sent.append(text)
            sent.append(rendu["message_id"])
        return sent

    def _place(self, key, g, rows, lists, ours, built, every, out) -> dict:
        """`{rec id: message id}`: the message of the list that lists each row — a new list in as many messages as
        Telegram's limits ask (`list_parts`); a list already sent takes its new rows on its last message while it
        fits, in new messages after it otherwise. Recorded as each message is sent."""
        rr_of = {x["r"]["id"]: None if x["rr"] is None else str(x["rr"]) for x in rows}
        if key not in lists:
            texts = list_parts(g, rows, now_ms=self.now_ms, url=self.url)
            sent = self._send_parts(key, texts, out)
            where = {}
            for i, (mid, (text, part)) in enumerate(zip(sent, texts)):
                ids = [x["r"]["id"] for x in part]
                if i == 0:
                    lists[key] = {"message_id": mid, "text": _sha(text), "keys": _sha(None), "at": self.now_ms,
                                  "recs": ids, "rr": {}}
                    out["lists"].append(key)
                else:
                    lists[key].setdefault("more", []).append({"message_id": mid, "text": _sha(text),
                                                              "keys": _sha(None), "recs": ids})
                    lists[key]["recs"] = lists[key]["recs"] + ids
                lists[key]["rr"].update({i_: rr_of[i_] for i_ in ids})
                where.update(dict.fromkeys(ids, mid))
            if sent:
                self._save(lists)
            return where
        shown = lists[key]
        messages = _messages(shown)
        where = {i: m["message_id"] for n, m in enumerate(messages) for i in _recs_of(shown, n)}
        new = [x for x in rows if x["r"]["id"] not in where]
        if not new:
            return where
        #: THE LIST'S ROWS AS SENT, its new ones among them, to measure where the new ones fit
        by_id = {r["id"]: r for r in every}
        ctx = [{"r": by_id[i], "state": "to decide", "rr": self._kept_rr(shown, by_id[i]),
                "off": row_off(ours.get(i) or built.get(i) or {})} for i in shown["recs"] if i in by_id] + new
        ctx = in_order(sorted(ctx, key=lambda x: _order(x["r"])))
        last = [x for x in ctx if x["r"]["id"] in set(_recs_of(shown, len(messages) - 1))]
        onto, more = split(g, ctx, new, url=self.url, last=last, first=len(messages) == 1)
        ids = [x["r"]["id"] for x in onto]
        if len(messages) > 1:
            messages[-1]["recs"] = messages[-1]["recs"] + ids
        shown["recs"] = shown["recs"] + ids
        where.update(dict.fromkeys(ids, messages[-1]["message_id"]))
        texts = [(part_text(g, ctx, p, url=self.url, first=False, last=True), p) for p in more]
        for mid, (text, p) in zip(self._send_parts(key, texts, out), texts):
            got = [x["r"]["id"] for x in p]
            shown.setdefault("more", []).append({"message_id": mid, "text": _sha(text), "keys": _sha(None),
                                                 "recs": got})
            shown["recs"] = shown["recs"] + got
            ids += got
            where.update(dict.fromkeys(got, mid))
        kept = shown.setdefault("rr", {})
        kept.update({i: rr_of[i] for i in ids if i not in kept})
        self._save(lists)
        return where

    def _rrs(self, rs: list, built: dict) -> dict:
        """`{rec id: RR or None}` at the price read now: Testnet's mark for a Testnet order (one read), the latest
        capture's Mainnet mark otherwise — the prices its card reads (`Service._prix_testnet`, `_recommendation`)."""
        from openinterests.market import capture
        from openinterests.research.momentum_breakout import testnet as tn
        from openinterests.orders import sizing
        test, main = None, None
        out = {}
        for r in rs:
            price = None
            try:
                if built[r["id"]].get("network") == _circuit():
                    if test is None:
                        meta, ctxs = self._testnet_info({"type": "metaAndAssetCtxs"})
                        test = {a["name"]: c.get("markPx") for a, c in zip(meta["universe"], ctxs)}
                    price = test.get(r["instrument"])
                else:
                    if main is None:
                        main = (capture.latest(self.root, now_ms=self.now_ms) or {}).get("ctx") or {}
                    price = (main.get(r["instrument"]) or [None, None])[1]
            except Exception:                              # noqa: BLE001 — unread: no RR on the row
                price = None
            out[r["id"]] = list_rr(r, price)
            self._read_px[r["id"]] = price
        return out

    def _next(self, lines) -> int:
        return max([signal_number(l.get("intention_id", "")) or 0 for l in lines if l.get("event") == PROPOSEE],
                   default=0) + 1

    def _propose_anew(self, r, old, lines, ours, circuit, kind, out, **note) -> "dict | None":
        """A NEW ATTEMPT on the same list, under a NEW number — never a rewrite: the former proposal of
        this recommendation is replaced in the registry (same key and market), and the record says so."""
        number = self._next(lines)
        fiche = self._fiche(r, number, circuit)
        writer = Proposer(self.approval / INTENTIONS, strategy_id=strategy_key(r["strategy"]["id"]), nonces=_nonce)
        try:
            line = writer.propose(fiche, boundary=number, message_id=old["message_id"])
        finally:
            writer.close()
        lines.append(line)
        ours[r["id"]] = line
        recs.note(self.root, r["id"], {"kind": kind, "from": old["intention_id"], "to": line["intention_id"],
                                       "at_ms": self.now_ms, **note})
        out.setdefault(kind, []).append(r["id"])
        return line

    def _upgrade(self, lines, ours, every, circuit, out) -> None:
        """A RECOMMENDATION BECOMES AN ORDER once the circuit can take it: its proposal, made as a
        recommendation for a passing reason, still to decide, is proposed anew as a Testnet order."""
        from openinterests.research.machine.l4.lifecycle import VIVANTE, fin_locale
        etat = {"verdict": registry.INTACT, "lines": lines}
        for r in every:
            old = ours.get(r["id"])
            if old is None or old.get("network") != NETWORK or r["status"] != "open" or r["valid_until_ms"] <= self.now_ms:
                continue
            if old.get("order_type", "").partition(" — ")[2] not in TRANSIENT:
                continue
            if fin_locale(etat, old["intention_id"])["fin"] != VIVANTE:
                continue
            probe = self._fiche(r, self._next(lines), circuit)
            if probe.get("network") == NETWORK:
                continue                                   # still no order possible: a later run
            try:
                self._propose_anew(r, old, lines, ours, circuit, "upgraded", out)
            except Exception as exc:                       # noqa: BLE001 — the next run retries
                out["errors"].append((r["id"], str(exc)[:200]))

    def _again(self, lines, ours, by_id, circuit, out) -> None:
        """Each request to decide a recommendation again (its page's « Propose again »), handled once."""
        from openinterests.research.momentum_breakout import trader
        got = registry.read(self.approval / AGAIN)
        if got["verdict"] != registry.INTACT:
            return
        path = self.root / recs.DIR / AGAIN_STATE
        handled = json.loads(path.read_text()) if path.exists() else {}
        decisions = registry.read(self.approval / "decisions.jsonl").get("lines", ())
        trades = registry.read(trader.paths(self.root)["trades"]).get("lines") or ()
        by_attempt = {l["intention_id"]: rid for rid, l in ours.items()}
        changed = False
        for q in got["lines"]:
            if q.get("event") != "again_requested" or q.get("request_id") in handled:
                continue
            rid = by_attempt.get(q.get("intention_id"))
            if rid is None or rid not in by_id:
                continue                                   # not a recommendation's: Momentum's notifier
            old = ours[rid]
            decided = next((d["event"] for d in reversed(decisions) if d.get("intention_id") == old["intention_id"]
                            and d.get("event") in ("approuvée", "refusée")), None)
            why = again_refusal(by_id[rid], recs.events_of(self.root, rid), decided=decided, trades=trades,
                                now_ms=self.now_ms, attempt=old["intention_id"])
            if why is None:
                try:
                    line = self._propose_anew(by_id[rid], old, lines, ours, circuit, "proposed again", out,
                                              request=q["request_id"])
                    handled[q["request_id"]] = f"#{signal_number(line['intention_id'])}"
                except Exception as exc:                   # noqa: BLE001
                    out["errors"].append((rid, str(exc)[:200]))
                    continue
            else:
                handled[q["request_id"]] = f"not proposed: {why}"
            changed = True
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(json.dumps(handled))
            os.replace(tmp, path)

    def _pages_written(self, out) -> bool:
        """The trade pages written now, once per run, before any button is added (Vincent, 2026-10-11)."""
        if self._render is None:
            return True
        if "pages" not in out:
            try:
                self._render()
                out["pages"] = ["written"]
            except Exception as exc:                       # noqa: BLE001
                log.error("pages not written before the buttons: %s", exc)
                out["errors"].append(("pages", str(exc)[:200]))
                out["pages"] = []
        return bool(out["pages"])

    @staticmethod
    def _kept_rr(shown: dict, r: dict):
        """The RR a list was sent with: its own, kept; a list sent before 2026-10-15 keeps the RR it showed then."""
        if r["id"] in shown.get("rr", {}):
            got = shown["rr"][r["id"]]
            return None if got is None else D(got)
        return recs.rr(r)

    def _refresh(self, lists, ours, by_id, off, out) -> None:
        """Each recent list says its recommendations' states and keeps a button only for one still
        to decide. Edited only when it changed."""
        changed = False
        for key, shown in lists.items():
            if self.now_ms - shown["at"] > KEEP_MS:
                continue
            rs = [by_id[i] for i in shown.get("recs", []) if i in by_id]
            #: A ROW ONLY FOR A RECOMMENDATION PROPOSED: one waiting behind another has none (Vincent, 2026-10-11)
            rs = [r for r in rs if r["id"] in ours]
            if not rs:
                continue
            g = self._groups(rs)
            g = next(iter(g.values())) if len(g) == 1 else None
            if shown.get("recap"):                          # a recap: its own moment, its closes together
                g = dict(shown["recap"], recap=True, recs=sorted(rs, key=_order))
            if g is None:
                continue
            rows = [{"r": r, "number": signal_number(ours[r["id"]]["intention_id"]) if r["id"] in ours else None,
                     "state": _state(r, self.now_ms),
                     "nonce": ours.get(r["id"], {}).get("nonce"),
                     "coin": r["instrument"], "rr": self._kept_rr(shown, r), "off": row_off(ours[r["id"]])}
                    for r in g["recs"]]
            #: EACH MESSAGE OF THE LIST WITH ITS OWN ROWS AND THEIR BUTTONS (review of #989, I-1): a proposition stays
            #: on the message its proposal names; one message is the list as before
            named = {x["r"]["id"]: x for x in _buttons([x for x in rows if x["nonce"]])}
            ordered, messages = in_order(rows), _messages(shown)
            edited = False
            for n, m in enumerate(messages):
                ids = set(_recs_of(shown, n))
                part = [x for x in ordered if x["r"]["id"] in ids]
                if n and not part:
                    continue
                text = part_text(g, ordered, part, url=self.url, first=n == 0, last=n == len(messages) - 1)
                keyboard = tg.list_keyboard([named[x["r"]["id"]] for x in rows
                                             if x["r"]["id"] in ids and x["r"]["id"] in named])
                if _sha(text) == m["text"] and _sha(keyboard) == m["keys"]:
                    continue
                try:
                    if _sha(text) != m["text"]:
                        self.transport.edit_message_text(self.jeton, self.chat, m["message_id"], text, html=True)
                        m["text"], m["keys"] = _sha(text), None
                        changed = edited = True
                    if _sha(keyboard) != m["keys"]:
                        if keyboard and not self._pages_written(out):
                            continue                       # no button before its page: the next run retries
                        self.transport.edit_message_reply_markup(self.jeton, self.chat, m["message_id"],
                                                                 reply_markup=keyboard or {"inline_keyboard": []})
                        m["keys"] = _sha(keyboard)
                        changed = edited = True
                except Exception as exc:                   # noqa: BLE001 — the next run retries
                    log.error("list %s: message %d of %d not updated (%d propositions): %s",
                              key, n + 1, len(messages), len(part), exc)
            if edited:
                out["refreshed"].append(key)
        if changed:
            self._save(lists)
