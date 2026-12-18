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
from openinterests.preorder import facts as fx
from openinterests.preorder import record
from openinterests.preorder.select import select

#: THE TICKET'S FIELDS A REVIEW IS OF (contract `trace_line.drawn.ticket`)
FIELDS = ("side", "type", "entry", "stop", "target", "size", "leverage")


def _s(x) -> "str | None":
    return None if x is None else str(x)


def ticket_of(order: dict) -> dict:
    """The ticket's fields as the record keeps them, each a string or None."""
    return {k: _s(order.get(k)) for k in FIELDS}


def hash_of(ticket: dict, shown) -> str:
    """THE STATE'S HASH (contract `trace_line.hash`): sha256 of the ticket's fields and the rows shown. A Market's
    price is the book's of each drawing, not a field typed: it leaves the hash, so a book that moves a tick is not a new
    state (adversarial review of 1de0a541); the rows its figures fill still are."""
    fields = dict(ticket, entry=None) if ticket.get("type") == "market" else ticket
    rows = [{k: r.get(k) for k in ("id", "left", "right", "colour")} for r in shown or ()]
    return hashlib.sha256(json.dumps({"ticket": fields, "shown": rows}, sort_keys=True).encode()).hexdigest()


def rows_html(shown) -> str:
    """The rows' markup: one block per row, its consequence left and its proof right, in its colour's class."""
    out = []
    for r in shown or ():
        out.append(f'<div class="rv-row rv-{_html.escape(str(r.get("colour") or "white"))}" data-id="'
                   f'{_html.escape(str(r.get("id")))}"><span class="rv-l">{_html.escape(r.get("left") or "")}</span>'
                   f'<span class="rv-r">{_html.escape(r.get("right") or "")}</span></div>')
    return "".join(out)


def _inputs(m: dict, account: "dict | None") -> dict:
    """Every series the review read, the map's and the account's, with its state (contract `market_map.inputs`)."""
    got = {k: dict(v) if isinstance(v, dict) else {"state": v} for k, v in (m.get("inputs") or {}).items()}
    for k, v in ((account or {}).get("inputs") or {}).items():
        got[k] = dict(v) if isinstance(v, dict) else {"state": v}
    return got


def run(order: dict, now_ms: int, *, maps, account: "dict | None", catalogue, said=None, ranks=None) -> dict:
    """THE REVIEW OF `order` (`facts.evaluate`'s order: `{coin, side, type, entry, stop?, target?, size?, leverage?,
    liquidation?}`, the liquidation the ticket's « Liq. price » by the caller), at `now_ms`. `maps`: what answers
    `map(coin, now_ms)` from memory (the worker); `account`: `preorder.account`'s inputs; `said`: the rows already said
    today (`record.said_today`). Returns `{pending: True}` while no map serves, else `{pending: False, horizon, facts,
    shown, dropped, worst_fill, map_close_ms, inputs, catalogue, said, ticket, hash, html}`."""
    m = maps.map(order["coin"], now_ms)
    if m is None:
        return {"pending": True}
    horizon = hz.read(order.get("target"), order["entry"], (m.get("atr") or {}).get("1d"), None)
    facts = fx.evaluate(order, m, account, horizon, catalogue)
    sel = select(facts, catalogue, ranks, side=order["side"], said=said)
    shown = [dict(r) for r in sel["rows"]]
    ticket = ticket_of(order)
    worst = fx.worst_fill(order)
    return {"pending": False, "horizon": {"value": horizon[0], "reason": horizon[1]}, "facts": facts, "shown": shown,
            "dropped": sel["dropped"], "worst_fill": None if worst is None else {k: _s(v) for k, v in worst.items()},
            "map_close_ms": m.get("close_ms"), "inputs": _inputs(m, account), "catalogue": catalogue.version,
            "said": list(said) if said is not None else None, "ticket": ticket, "hash": hash_of(ticket, shown),
            "html": rows_html(shown), "flagged": record.flagged(shown)}
