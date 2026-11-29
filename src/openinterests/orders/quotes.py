"""SHOWN = SENT (Vincent, 2026-10-12, TIA #70: the block showed 154.1 TIA, the trader sent 146.4).

A Testnet order's figures — its limit and its size — are computed ONCE, by the trader's own rule
(`sizing.entry_limit` / `short_entry_limit`, `sizing.size_at`), when Approve shows them: a QUOTE.
Confirm submits that quote; the service re-reads the book at the press and records it CONFIRMED only
while it can still be sent as it is — else it shows a new quote and asks Confirm again, nothing decided.
The trader sends exactly the confirmed quote, or nothing.

THE QUOTE CARRIES ITS ISOLATED LEVERAGE (Vincent, 2026-10-13): the margin rule's (`margin.choose`: the
highest, at most 10×, whose estimated liquidation lies beyond the stop, its margin covered by the account's
free margin read at that moment, as the trader reads it) — the leverage the block and the Telegram
confirmation show, and the one the order is sent at; another one at Confirm or at the send is Confirm again.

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

from openinterests.execution import margin as mg
from openinterests.execution import testnet as tn

from . import entry_rr, sizing


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.execution import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.execution import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.execution import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.execution import network
    return network.prefix()

FILE = "quotes.jsonl"
SHOWN, CONFIRMED = "shown", "confirmed"


def _leverage(qty, limit, plan, free, max_leverage) -> "tuple[int | None, str]":
    """The isolated leverage of an order of `qty` at `limit` on `free` (`margin.choose`: the highest whose
    estimated liquidation lies beyond the plan's stop, at most the leverage chosen for the trade, then the margin it
    needs), or (None, why)."""
    return mg.choose(notional=D(str(qty)) * D(str(limit)), limit=limit, stop=plan.get("initial_stop") or None,
                     short=sizing.is_short(plan), free=free, max_leverage=max_leverage,
                     at_most=plan.get("forced_leverage"))


def _above_sealed(size, sealed_qty, *, capital: bool = True) -> str:
    """THE SEALED FICHE'S QUANTITY CAP (Vincent, 2026-10-13): sealed on the allocated capital when the order was
    proposed; a size above it — the allocation raised since — would be refused by the runner at the send. Without a
    trading capital (R6 §2.2), sealed at the price the trade was prepared at: the book moved toward the stop."""
    if sealed_qty is None or D(str(size)) <= D(str(sealed_qty)):
        return ""
    return (f"the size {size} is above the {D(str(sealed_qty)).normalize():f} sealed when this order was proposed: "
            + ("the allocated capital changed since" if capital else "the price moved toward the stop"))


def _not_sealed(size, sealed_qty) -> str:
    """A PREPARED LIMIT'S SIZE IS THE SEALED ONE, exactly (Mainnet readiness plan, M3): a Profile changed since is
    never a resized order — the authorisation is refused with its reason, a new card asks Confirm again."""
    if sealed_qty is not None and D(str(size)) == D(str(sealed_qty)):
        return ""
    return (f"the size at the limit is now {size}, not the {D(str(sealed_qty)).normalize():f} sealed: "
            "the profile changed since — a new card asks Confirm again")


def quote(plan: dict, *, book, sz_decimals: int, limit_px, free, max_leverage,
          sealed_qty=None, prepared=None) -> "tuple[dict | None, str]":
    """`(quote, "")` at the book price read now (the ask for a long, the bid for a short), or
    `(None, why)` — the trader's rule exactly: limit 0.2 % beyond the book, never beyond the plan's
    limit, its RR not under the strategy's minimum at entry; the size at that limit, within the sealed
    fiche's quantity `sealed_qty`; the isolated leverage by the margin rule on the free margin `free`
    (`margin.choose`)."""
    short = sizing.is_short(plan)
    if prepared:
        #: A PREPARED LIMIT (Mainnet readiness plan, M3): its price is the sealed one, exactly — never the book's —
        #: and its size the sealed one, exactly; it rests, so the book does not bound it
        limit = float(limit_px)
    elif short:
        first = sizing.short_order_limit(book, sz_decimals)
        if first is None or first < float(limit_px):
            return None, f"the {_pre()}bid {tn._px(book)} is under the sell limit {tn._px(limit_px)}"
        limit = sizing.short_entry_limit(book, sz_decimals, limit_px)
    else:
        first = sizing.order_limit(book, sz_decimals)
        if first is None or first > float(limit_px):
            return None, f"the {_pre()}ask {tn._px(book)} is above the buy limit {tn._px(limit_px)}"
        limit = sizing.entry_limit(book, sz_decimals, limit_px)
    if limit is None:
        return None, "the limit is not representable on this contract"
    #: THE STRATEGY'S MINIMUM RR AT ENTRY AT THE QUOTE'S EXACT LIMIT (Vincent, 2026-10-16): no quote under it
    why = entry_rr.rr_refusal(plan, limit)
    if why:
        return None, why
    size, why = sizing.size_at(plan, limit, sz_decimals)
    if size is None:
        return None, why
    why = (_not_sealed(size, sealed_qty) if prepared
           else _above_sealed(size, sealed_qty, capital=sizing.allocated(plan) is not None))
    if why:
        return None, why
    lev, why = _leverage(size, limit, plan, free, max_leverage)
    if lev is None:
        return None, why
    #: WITHOUT A STOP (framing 74, lot 4B, R8): no stop, no risk — the quote says none, never a figure made up
    stop = None if plan.get("initial_stop") in (None, "") else D(str(plan["initial_stop"]))
    lim = D(str(limit))
    return {"limit_px": str(limit), "qty": str(size), "book": str(book), "side": "short" if short else "long",
            "leverage": lev, "margin": mg.ISOLATED,
            #: THE BASE THE VALUE IS CAPPED ON: the allocated capital (Vincent, 2026-10-13)
            "base": None if sizing.allocated(plan) is None else format(sizing.allocated(plan), "f"),
            "stop": None if stop is None else str(stop),
            "risk_usd": None if stop is None else str((size * abs(lim - stop)).quantize(D("0.01"))),
            "notional_usd": str((size * lim).quantize(D("0.01"))),
            #: THE RISK THE SIZE WAS COMPUTED ON, and where it comes from (Vincent, 2026-10-12): the strategy's
            #: share of the allocated capital, or the profile's max when smaller
            "risk_budget_usd": plan["risk_budget"]["usd"], "risk_source": plan["risk_budget"]["source"],
            "risk_basis": plan["risk_budget"]["basis"], "risk_allocated_usd": plan["risk_budget"]["allocated_usd"],
            #: THE SHEET'S TIF (M3): Gtc a limit that rests (A, C), Ioc an entry at once after the trigger (B)
            **({"tif": prepared if isinstance(prepared, str) else "Gtc"} if prepared else {}),
            #: THE VOLATILITY THE SIZE WAS READ WITH (R6 §2.2, framing 61 §5.1, S5): « lue à la cotation et gelée avec
            #: elle » — a number, or None when unreadable, never a guessed value (`frozen`)
            **({"vol_1d": plan["vol_1d"]} if "vol_1d" in plan else {})}, ""


def frozen(plan: dict, q: "dict | None") -> dict:
    """THE VOLATILITY FROZEN WITH THE QUOTE (R6 §2.2: « La volatilité est lue à la cotation et gelée avec elle »;
    framing 61 §5.1, S5): `plan` with the daily volatility its confirmed quote `q` was sized with — None included —, so
    that the Daily candle changing at 00:00 UTC never resizes, refuses nor cancels the order; a quote recorded before the
    rule carries none and the plan's own, read now, stays (a rule deployed never judges an earlier order)."""
    if not q or "vol_1d" not in q:
        return plan
    return dict(plan, vol_1d=q["vol_1d"])


def past_limit(q: dict, book) -> bool:
    """THE BOOK PAST THE QUOTE'S CONFIRMED LIMIT — the ask above it for a long, the bid under it for a short: an IOC there
    would not fill (`sendable`). A prepared order (`tif`: a limit rests, or B waits its trigger) has no book bound (M3)."""
    if q.get("tif"):
        return False
    lim = float(q["limit_px"])
    return float(book) < lim if q.get("side") == "short" else float(book) > lim


def sendable(q: dict, plan: dict, *, book, sz_decimals: int, free, max_leverage, sealed_qty=None) -> str:
    """"" when the quote can be sent AS IT IS now, else why not: the RR at its limit is under the strategy's minimum
    at entry, or the book has moved past its limit
    (an IOC there would not fill), or the size the rule gives at its limit is not its size (the
    profile's allocated capital — the value cap — or max risk, read with `plan`, or the stop changed), or it is
    above the sealed fiche's quantity `sealed_qty`, or the isolated
    leverage the margin rule gives now (on the free margin `free`) is not its leverage."""
    #: THE STRATEGY'S MINIMUM RR AT ENTRY AT ITS EXACT LIMIT (Vincent, 2026-10-16): never sent, never modified
    why = entry_rr.rr_refusal(plan, q["limit_px"])
    if why:
        return why
    lim = float(q["limit_px"])
    #: NEVER AN ORDER THAT OPENS PAST ITS OWN STOP (decision B, to ratify by Vincent; GPT review of UX-I2): the book read
    #: at the send — the ask for a long, the bid for a short — at or beyond the plan's stop is refused, whatever the order;
    #: a move after this read is not covered
    stop = plan.get("initial_stop")
    if stop is not None and book is not None:
        short = q.get("side") == "short"
        if (float(book) >= float(stop)) if short else (float(book) <= float(stop)):
            return (f"the {_pre()}{'bid' if short else 'ask'} {tn._px(book)} is "
                    f"{'at or above' if short else 'at or under'} the stop {tn._px(stop)}")
    if past_limit(q, book):
        return (f"the {_pre()}bid {tn._px(book)} is under the confirmed limit {tn._px(lim)}" if q.get("side") == "short"
                else f"the {_pre()}ask {tn._px(book)} is above the confirmed limit {tn._px(lim)}")
    size, why = sizing.size_at(plan, lim, sz_decimals)
    if size is None:
        return why
    if D(str(size)) != D(q["qty"]):
        return f"the size at the limit is now {size}, not {q['qty']}"
    why = (_not_sealed(q["qty"], sealed_qty) if q.get("tif") == "Gtc"
           else _above_sealed(q["qty"], sealed_qty, capital=sizing.allocated(plan) is not None))
    if why:
        return why
    lev, why = _leverage(q["qty"], q["limit_px"], plan, free, max_leverage)
    if lev is None:
        return why
    if lev != q.get("leverage"):
        return f"the leverage is now {lev}× isolated, not {q.get('leverage') or '—'}×"
    return ""


def engaged_margin(approval_dir, *, root=None, exclude=None) -> "D | None":
    """THE MARGIN OF THE AUTHORISATIONS NOTHING HOLDS ON THE EXCHANGE YET (Mainnet readiness plan, M3): a wait's
    authorisation (B or C) approved, not sent, not revoked, rests nowhere before its trigger — Hyperliquid reserves
    nothing for it, so its confirmed figures' margin (value ÷ leverage) is taken from the free margin read at any
    other Confirm and send. An order resting (A) is not counted: the exchange already holds its margin (measured,
    P1). `exclude`: the authorisation being quoted. None when the registers cannot be read — never assumed zero."""
    from openinterests.ideas import recommendations as recs
    from openinterests.notify import recommendations as rt
    from openinterests.execution.l4 import registry
    from openinterests.execution.l4.lifecycle import VIVANTE, fin_locale
    try:
        lines = registry.read(Path(approval_dir) / "intentions.jsonl")
        decisions = registry.read(Path(approval_dir) / "decisions.jsonl")
        if lines["verdict"] not in (registry.INTACT, registry.ABSENT) or \
                decisions["verdict"] not in (registry.INTACT, registry.ABSENT):
            return None
        approved = {d.get("intention_id") for d in decisions.get("lines") or () if d.get("event") == "approuvée"}
        total = D(0)
        for p in lines.get("lines") or ():
            ident = p.get("intention_id")
            if p.get("event") != "proposée" or not p.get("send_after") or ident == exclude or ident not in approved:
                continue
            if fin_locale(lines, ident)["fin"] != VIVANTE:
                continue                                # sent, expired or invalidated: nothing engaged here
            if root is not None and rt.is_recommendation(p) and recs.revoked(root, rt.rec_id_of(p)):
                continue
            q = last(approval_dir, ident, CONFIRMED)
            if q and q.get("leverage"):
                total += D(str(q["notional_usd"])) / D(str(q["leverage"]))
        return total
    except Exception:                                   # noqa: BLE001 — unread: unknown, never zero
        return None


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
