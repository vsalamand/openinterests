"""THE SIGNED SEQUENCES OF A GESTURE — trading plan, lot L2; beta Mainnet mandate rev. 3 §6.2, §6.3, §6.4, §6.6.

« Place order », an immediate entry: (1) the market's leverage, isolated, read back; (2) the POSITION's stop and Target
together (`positionTpsl`, size 0, the Target at market — Vincent, 2026-11-17), read back listed by their cloids; (3) the
entry, `Ioc` at the quote's limit. A protection refused or not listed, the entry refused or filled not at all: what was
placed is cancelled within the same sequence, each cancel read back. « Close »: reduce-only `Ioc` sized on a fresh read
of the position, read again, sent again while some remains (three at most); « Closed » once the position reads zero and
nothing of the sequence rests — the sequence then ended, nothing pending.

Pure: the relay reads the facts, posts, writes the sequence (`orders.state`); this module decides. Each step is decided
on what Hyperliquid answers, order by order, then holds; an answer unread is never a refusal — the step is decided on
what Hyperliquid lists and holds, read once the action's own `expiresAfter` is past, when no late arrival can change it.

`facts`: `asset` and `szd` (the market's index and size decimals), `position` (signed, Decimal, 0 flat), `listed` (the
account's open orders on the market, `{oid: {"cloid", "pos": a position's TP/SL}}`), `leverage` (`(value, cross)`),
`mark` (the mid, Decimal or None)."""
from __future__ import annotations

import secrets
from decimal import Decimal as D

from openinterests.research.machine.execution import ACCEPTED, REJECTED
from openinterests.research.machine.hl_transport import SLIPPAGE

from . import actions as A

LEVERAGE, PROTECT, ENTRY, UNPROTECT, CLOSE = "leverage", "protect", "entry", "unprotect", "close"
MAX_CLOSES = 3
#: EACH STEP'S WORD ON THE TICKET (UX-B1, 06)
WORDS = {LEVERAGE: "Leverage", PROTECT: "Stop", ENTRY: "Order"}
#: WHAT THE PAGE SAYS AT THE END (none when the position is open: the page shows it)
NOT_PLACED, STOP_REFUSED, NOT_FILLED = "Not placed", "Stop not placed", "Not filled"
CLOSED, NOT_CLOSED = "Closed", "Not closed"


def cloid() -> str:
    return "0x" + secrets.token_hex(16)


def entry(plan: dict, now_ms: int) -> dict:
    """An immediate entry, from the figures the ticket showed — `plan`: coin, long, qty, limit, stop, target (wire
    prices), leverage, quote."""
    return {**plan, "id": secrets.token_hex(16), "kind": "entry", "step": LEVERAGE, "at": now_ms, "tries": 0,
            "cloids": {"stop": cloid(), "target": cloid(), "entry": cloid()}, "placed": []}


def close(coin: str, now_ms: int, prior: "dict | None" = None) -> dict:
    """« Close » — always offered: an entry under way on the market gives way, what it placed cancelled after."""
    return {"id": secrets.token_hex(16), "kind": "close", "step": CLOSE, "coin": coin, "at": now_ms, "tries": 0,
            "cloids": {}, "placed": list((prior or {}).get("placed") or ())}


def leftover(seq: dict, f: dict) -> list:
    """The oids still resting that the sequence must remove: what it placed — on a close, every TP/SL of the position."""
    return sorted(oid for oid, o in f["listed"].items()
                  if o.get("cloid") in seq["placed"] or (seq["kind"] == "close" and o.get("pos")))


def _undo(seq: dict, say: str) -> tuple:
    return (dict(seq, step=UNPROTECT, say=say), None) if seq["placed"] else (None, say)


def undo(seq: dict, f: dict, say: str) -> tuple:
    """An entry refused before it is sent (a check replayed at the relay): what the sequence placed, removed."""
    return _undo(dict(seq, placed=sorted(set(seq["placed"]) | {o["cloid"] for o in f["listed"].values()
                                                                if o.get("cloid") in seq["cloids"].values()})), say)


def ready(seq: dict, f: dict) -> tuple:
    """`(the sequence, what is said)` before its step is prepared: a close of nothing left, a removal with nothing left
    to remove, ended (None)."""
    if seq["step"] == CLOSE and not f["position"]:
        return (dict(seq, step=UNPROTECT, say=CLOSED), None) if leftover(seq, f) else (None, CLOSED)
    if seq["step"] == UNPROTECT and not leftover(seq, f):
        return None, seq.get("say")
    return seq, None


def action(seq: dict, f: dict, *, expires_after: int) -> tuple:
    """`(the action of the step, the sequence with what it names)` — the step made ready (`ready`) first."""
    a, step = f["asset"], seq["step"]
    if step == LEVERAGE:
        return A.update_leverage(a, int(seq["leverage"]), expires_after=expires_after), seq
    if step == PROTECT:
        c = seq["cloids"]
        return A.position_protections(a, long=seq["long"], stop_px=seq["stop"], target_px=seq["target"],
                                      stop_cloid=c["stop"], target_cloid=c["target"], expires_after=expires_after), seq
    if step == ENTRY:
        return A.orders([A.limit_order(a, is_buy=seq["long"], size=seq["qty"], limit_px=seq["limit"], tif="Ioc",
                                       cloid=seq["cloids"]["entry"])], expires_after=expires_after), seq
    if step == UNPROTECT:
        return A.cancel(a, leftover(seq, f)[0], expires_after=expires_after), seq
    #: A CLOSE, ON THE POSITION READ NOW (`execution.close_position`): its size and side from that read only, its limit
    #: the trader's bound past the mid (`intention.representable_price`, rounded inside the bound)
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    held = f["position"]
    px = representable_price(float(f["mark"]), side=BUY if held < 0 else SELL, sz_decimals=f["szd"],
                             ecart=D(str(SLIPPAGE))) if f.get("mark") else None
    if px is None:
        raise ValueError("the mid is not read")
    c = cloid()
    return (A.orders([A.limit_order(a, is_buy=held < 0, size=abs(held), limit_px=D(str(px)), tif="Ioc",
                                    reduce_only=True, cloid=c)], expires_after=expires_after),
            dict(seq, cloids={**seq["cloids"], "close": c}))


def after(seq: dict, got: "list | None", f: dict) -> tuple:
    """`(the sequence, what is said)` once its step's action was relayed — `got` its orders' outcomes, None when unread
    (then `f` was read past the action's expiry); the sequence None when it has ended."""
    step, c = seq["step"], seq["cloids"]
    ours = {o.get("cloid") for o in f["listed"].values()}
    if step == LEVERAGE:
        return (dict(seq, step=PROTECT), None) if f["leverage"] == (int(seq["leverage"]), False) else (None, NOT_PLACED)
    if step == PROTECT:
        pair = (c["stop"], c["target"])
        accepted = {x for x, o in zip(pair, got or ()) if o["outcome"] == ACCEPTED}
        seq = dict(seq, placed=sorted(accepted | {x for x in pair if x in ours}))
        if got is not None and len(accepted) == 2 and all(x in ours for x in pair):
            return dict(seq, step=ENTRY), None
        return _undo(seq, STOP_REFUSED if any(o["outcome"] == REJECTED for o in got or ()) else NOT_PLACED)
    if step == ENTRY:
        #: THE POSITION DECIDES, read after the answer (or past the expiry): open, it is protected — placed
        return (None, None) if f["position"] else _undo(seq, NOT_FILLED)
    if step == UNPROTECT:
        return (seq, None) if leftover(seq, f) else (None, seq.get("say"))
    if not f["position"]:
        return (dict(seq, step=UNPROTECT, say=CLOSED), None) if leftover(seq, f) else (None, CLOSED)
    tries = seq["tries"] + 1
    return (dict(seq, tries=tries), None) if tries < MAX_CLOSES else (None, NOT_CLOSED)


def marks(seq: dict) -> str:
    """« Leverage ✓ · Stop ✓ · Order … » (UX-B1, 06): an entry's steps done, and the one under way."""
    steps = (LEVERAGE, PROTECT, ENTRY)
    if seq["step"] not in steps:
        return ""
    i = steps.index(seq["step"])
    return " · ".join([f"{WORDS[s]} ✓" for s in steps[:i]] + [f"{WORDS[steps[i]]} …"])


def shown(action: dict) -> list:
    """WHAT THE SIGNER COMPARES (`signer.src.js`, `summary`): market, side, price, size, reduce-only and trigger of every
    order, the cancels, the leverage."""
    t = action["type"]
    if t == "order":
        return [t, action["grouping"], [[w["a"], w["b"], w["p"], w["s"], w["r"],
                                         (w["t"].get("trigger") or {}).get("triggerPx")] for w in action["orders"]]]
    if t == "cancel":
        return [t, [[x["a"], x["o"]] for x in action["cancels"]]]
    return [t, action["asset"], action["leverage"], action["isCross"]]
