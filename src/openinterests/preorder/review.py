"""ONE REVIEW OF THE ORDER AS TYPED (epic-pre-order-review, technical design 2.0.0, S1.4: AD-33, AD-43; contract
`review_answer`): the horizon read, every fact of the catalogue version, the selection into rows, their HTML and the
state's hash. It asks the map of the last close (`preorder.worker.Worker.map`: memory and files, never a read, never a
build) and computes in Python; nothing here reads the network, takes a lock or waits. While no map of this close nor
of the one before is held, the review is pending.

The rows are drawn by S1.5 under « Place order »; the HTML is the rows' plain markup, its styles the page's."""
from __future__ import annotations

import hashlib
import html as _html
import json

from openinterests.market import horizon as hz
from openinterests.preorder import book as bk
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import map as pmap
from openinterests.preorder import record
from openinterests.preorder.select import select

#: THE TICKET'S FIELDS A REVIEW IS OF (contract `trace_line.drawn.ticket`)
FIELDS = ("side", "type", "entry", "stop", "target", "size", "leverage")


def _s(x) -> "str | None":
    return None if x is None else str(x)


#: WHAT THE USER TYPED FOR THIS TRADE THAT SIZES IT: the risk chosen, the leverage chosen (the draft's `risk`, `lev`)
TYPED = ("risk_typed", "leverage_typed")


def ticket_of(order: dict) -> dict:
    """The ticket's fields as the record keeps them, each a string or None; `size_typed`, whether its size was typed;
    `risk_typed` and `leverage_typed`, the risk and leverage chosen for this trade, None when the Profile's are in force
    — so a Market's size or leverage changed by them is a change, never the book's (reviews of 2e912f64)."""
    return {**{k: _s(order.get(k)) for k in FIELDS + TYPED}, "size_typed": bool(order.get("size_typed"))}


def moving(ticket: dict) -> tuple:
    """THE FIELDS A MARKET'S BOOK MOVES, not typed: its price, and its size and leverage when the risk sized it."""
    if ticket.get("type") != "market":
        return ()
    return ("entry",) if ticket.get("size_typed") else ("entry", "size", "leverage")


def hash_of(ticket: dict, shown) -> str:
    """THE STATE'S HASH (contract `trace_line.hash`): sha256 of the ticket's fields and the rows shown. A Market's
    figures the book moves (`moving`) leave it, so a book that moves is not a new state (adversarial reviews of
    1de0a541 and d15c1a82); the rows those figures fill still are. A book fact's proof leaves it too (S5.4: its figures
    move with each read, every 5 s): its row, its title and its colour stay in it."""
    fields = {**ticket, **dict.fromkeys(moving(ticket))}
    rows = [{k: (None if k == "right" and r.get("id") in fx.BOOK_FACTS else r.get(k))
             for k in ("id", "left", "right", "colour")} for r in shown or ()]
    return hashlib.sha256(json.dumps({"ticket": fields, "shown": rows}, sort_keys=True).encode()).hexdigest()


#: WHERE A PROOF'S FILTER OPENS THE TRADE JOURNAL (`app.your_trades.JOURNAL`, from the page's root)
JOURNAL = "portfolio/journal/"


#: BEFORE THE ROWS OF A REVIEW READ ON A PARTIAL MAP (`worker.Worker.first`): the page asks again until the whole one. A
#: comment: nothing drawn, no part of the state's hash nor of the record
MORE = "<!--more-->"


def rows_html(shown, partial: bool = False) -> str:
    """The rows' markup: one block per row, its consequence left and its proof right, in its colour's class; a proof
    with a filter (G1's R, PROFILE's; S3.6) a link to the Trade journal on those trades. `partial`: the series still
    being read are « Checking… », never « Not read », which is a read that failed; the record keeps the row as selected."""
    out = []
    for r in shown or ():
        if partial and r.get("id") == cm.NOT_READ:
            r = dict(r, left="Checking\u2026")
        right = _html.escape(r.get("right") or "")
        if r.get("link") and right:
            right = f'<a href="{_html.escape(JOURNAL + "?f=" + str(r["link"]))}">{right}</a>'
        out.append(f'<div class="rv-row rv-{_html.escape(str(r.get("colour") or "white"))}" data-id="'
                   f'{_html.escape(str(r.get("id")))}"><span class="rv-l">{_html.escape(r.get("left") or "")}</span>'
                   f'<span class="rv-r">{right}</span></div>')
    return "".join(out)


def _inputs(m: dict, account: "dict | None") -> dict:
    """Every series the review read, the map's and the account's, with its state (contract `market_map.inputs`)."""
    got = {k: dict(v) if isinstance(v, dict) else {"state": v} for k, v in (m.get("inputs") or {}).items()}
    for k, v in ((account or {}).get("inputs") or {}).items():
        got[k] = dict(v) if isinstance(v, dict) else {"state": v}
    return got


def _book_input(live: "dict | None", now_ms: int) -> dict:
    """The book's state as the record keeps a series' (contract `market_map.inputs`): read when its newest kept read is
    under `book.STALE_MS` old at the review's instant (S5.4, AD-96)."""
    newest = next(iter(((live or {}).get("book") or {}).get("reads") or ()), None)
    if newest is None:
        return {"state": "not_read", "why": "no read kept"}
    age = int(now_ms) - int(newest["t_ms"])
    return {"state": "read" if -bk.CLOCK_SLACK_MS <= age < bk.STALE_MS else "not_read", "age_s": round(age / 1000, 1)}


def run(order: dict, now_ms: int, *, maps, account: "dict | None", catalogue, said=None, ranks=None,
        live: "dict | None" = None) -> dict:
    """THE REVIEW OF `order` (`facts.evaluate`'s order: `{coin, side, type, entry, stop?, target?, size?, leverage?,
    liquidation?}`, the liquidation the ticket's « Liq. price » by the caller), at `now_ms`. `maps`: what answers
    `map(coin, now_ms)` from memory (the worker); `account`: `preorder.account`'s inputs; `said`: the rows already said
    today (`record.said_today`); `live`: what is read as of `now_ms` outside the map, `{book, now}` (S5.4: the desk's
    `Books.of`, no read; `now`, the page's figures: `map.at_instant`). Returns `{pending: True}` while no map serves, else `{pending: False, horizon, facts,
    shown, dropped, worst_fill, map_close_ms, inputs, catalogue, said, ticket, hash, html, book_needs}`, `book_needs`
    how far the book must reach for the version's book facts (`facts.book_needs`; None: none applies)."""
    m = maps.map(order["coin"], now_ms)
    if m is None:
        return {"pending": True}
    #: THE OPEN INTEREST, THE PRICE'S CHANGE AND THE FLOWS THE PAGE SHOWS AT THIS INSTANT (`live`'s `now`)
    live = dict(live or {})
    m = pmap.at_instant(m, live.pop("now", None), now_ms)
    #: THE PROFILE'S STYLE AS SET (S5, PO-REQ-82), never a « swing » written here: the horizon's without a target to
    #: judge by, and G1's, which does not run on Intraday (PO-REQ-83)
    style = (account or {}).get("style")
    horizon = hz.read(order.get("target"), order["entry"], (m.get("atr") or {}).get("1d"), style)
    #: THE ORDER AT THE REVIEW'S INSTANT (design 2.5.0, AD-92): the market hours' facts read it, never the map's close
    timed = dict(order, at_ms=int(now_ms))
    #: WHAT IS READ AS OF THE REVIEW'S OWN INSTANT (design 2.5.0, AD-94): the predicted funding, only for a version that
    #: reads it (no file opened for v0001 to v0003); beside the book the caller gave (S5.4, AD-96)
    predicted = (maps.live(order["coin"], now_ms) if hasattr(maps, "live") and catalogue.reads("predicted_funding")
                 else None)
    live = {**(predicted or {}), **(live or {})} or None
    facts = fx.evaluate(dict(timed, style=style) if style else timed, m, account, horizon, catalogue, live=live)
    sel = select(facts, catalogue, ranks, side=order["side"], said=said)
    shown = [dict(r) for r in sel["rows"]]
    ticket = ticket_of(order)
    worst = fx.worst_fill(order)
    needs = fx.book_needs(order, m, horizon, catalogue)
    inputs = _inputs(m, account)
    if needs is not None:
        inputs[fx.BOOK] = _book_input(live, now_ms)
    return {"pending": False, "horizon": {"value": horizon[0], "reason": horizon[1]}, "facts": facts, "shown": shown,
            "dropped": sel["dropped"], "worst_fill": None if worst is None else {k: _s(v) for k, v in worst.items()},
            "map_close_ms": m.get("close_ms"), "inputs": inputs, "catalogue": catalogue.version,
            "said": list(said) if said is not None else None, "ticket": ticket, "hash": hash_of(ticket, shown),
            "html": (MORE if m.get("partial") else "") + rows_html(shown, bool(m.get("partial")) and not m.get("failed")), "flagged": record.flagged(shown), "book_needs": needs}
