"""SHOWN = SENT (Vincent, 2026-10-12, TIA #70: the block showed 154.1 TIA, the trader sent 146.4).

A Testnet order's figures — its limit and its size — are computed ONCE, by the trader's own rule
(`testnet.entry_limit` / `short_entry_limit`, `testnet.size_at`), when Approve shows them: a QUOTE.
Confirm submits that quote; the service re-reads the book at the press and records it CONFIRMED only
while it can still be sent as it is — else it shows a new quote and asks Confirm again, nothing decided.
The trader sends exactly the confirmed quote, or nothing.

The quotes live in `<approval>/quotes.jsonl`, appended by the approval service (one writer), read by
the trader. A quote is never recomputed silently: a figure that would change is a new confirmation.
"""
from __future__ import annotations

import fcntl
import json
import time
import uuid
from decimal import Decimal as D
from pathlib import Path

from . import testnet as tn

FILE = "quotes.jsonl"
SHOWN, CONFIRMED = "shown", "confirmed"


def quote(plan: dict, *, book, sz_decimals: int, limit_px) -> "tuple[dict | None, str]":
    """`(quote, "")` at the book price read now (the ask for a long, the bid for a short), or
    `(None, why)` — the trader's rule exactly: limit 0.2 % beyond the book, never beyond the plan's
    limit; the size at that limit."""
    short = tn.is_short(plan)
    if short:
        first = tn.short_order_limit(book, sz_decimals)
        if first is None or first < float(limit_px):
            return None, f"the Testnet bid {tn._px(book)} is under the sell limit {tn._px(limit_px)}"
        limit = tn.short_entry_limit(book, sz_decimals, limit_px)
    else:
        first = tn.order_limit(book, sz_decimals)
        if first is None or first > float(limit_px):
            return None, f"the Testnet ask {tn._px(book)} is above the buy limit {tn._px(limit_px)}"
        limit = tn.entry_limit(book, sz_decimals, limit_px)
    if limit is None:
        return None, "the limit is not representable on this contract"
    size, why = tn.size_at(plan, limit, sz_decimals)
    if size is None:
        return None, why
    stop = D(str(plan["initial_stop"]))
    lim = D(str(limit))
    return {"limit_px": str(limit), "qty": str(size), "book": str(book), "side": "short" if short else "long",
            "base": str(plan["reference_capital_usd"]), "stop": str(stop),
            "risk_usd": str((size * abs(lim - stop)).quantize(D("0.01"))),
            "notional_usd": str((size * lim).quantize(D("0.01"))),
            #: THE RISK THE SIZE WAS COMPUTED ON, and where it comes from (Vincent, 2026-10-12): the strategy's
            #: share of the allocated capital, or the profile's max when smaller
            "risk_budget_usd": plan["risk_budget"]["usd"], "risk_source": plan["risk_budget"]["source"],
            "risk_basis": plan["risk_budget"]["basis"], "risk_allocated_usd": plan["risk_budget"]["allocated_usd"]}, ""


def sendable(q: dict, plan: dict, *, book, sz_decimals: int) -> str:
    """"" when the quote can be sent AS IT IS now, else why not: the book has moved past its limit
    (an IOC there would not fill), or the size the rule gives at its limit is not its size (the base, the
    profile's allocated capital or max risk — read with `plan` —, or the stop changed)."""
    lim = float(q["limit_px"])
    if q.get("side") == "short":
        if float(book) < lim:
            return f"the Testnet bid {tn._px(book)} is under the confirmed limit {tn._px(lim)}"
    elif float(book) > lim:
        return f"the Testnet ask {tn._px(book)} is above the confirmed limit {tn._px(lim)}"
    size, why = tn.size_at(plan, lim, sz_decimals)
    if size is None:
        return why
    if D(str(size)) != D(q["qty"]):
        return f"the size at the limit is now {size}, not {q['qty']}"
    return ""


def record(approval_dir, ident: str, q: dict, event: str, *, via: str, now_ms=None) -> dict:
    """Appends one quote line, under an exclusive lock (the service's presses are serialized too)."""
    assert event in (SHOWN, CONFIRMED)
    #: EACH SHOWN QUOTE HAS ITS OWN ID: the figures a page showed are named exactly (two may share a second);
    #: a confirmed one keeps the id of the shown one it confirms
    line = {"intention_id": ident, "event": event, "via": via,
            "at_ms": int(time.time() * 1000) if now_ms is None else int(now_ms),
            "id": q.get("id") or uuid.uuid4().hex, **{k: v for k, v in q.items() if k != "id"}}
    p = Path(approval_dir) / FILE
    with p.open("a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.write(json.dumps(line, sort_keys=True) + "\n")
            f.flush()
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    return line


def last(approval_dir, ident: str, event: str) -> "dict | None":
    """The latest quote of this event for this intention, or None (a torn last line is skipped)."""
    p = Path(approval_dir) / FILE
    try:
        text = p.read_text(encoding="utf-8")
    except OSError:
        return None
    found = None
    for raw in text.splitlines():
        try:
            l = json.loads(raw)
        except ValueError:
            continue
        if l.get("intention_id") == ident and l.get("event") == event:
            found = l
    return found
