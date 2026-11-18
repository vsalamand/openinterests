"""THE SIGNED SEQUENCES OF A GESTURE — trading plan, lots L2, L3; beta Mainnet mandate rev. 3 §6.2, §6.3, §6.4, §6.6.

« Place order », an immediate entry: (1) the market's leverage, isolated, read back; (2) the POSITION's stop and Target
together (`positionTpsl`, size 0, the Target at market — Vincent, 2026-11-17), read back listed by their cloids; (3) the
entry, `Ioc` at the quote's limit. A protection refused or not listed, the entry refused or filled not at all: what was
placed is cancelled within the same sequence, each cancel read back. « Close »: reduce-only `Ioc` sized on a fresh read
of the position, read again, sent again while some remains (three at most); « Closed » once the position reads zero and
nothing of the sequence rests — the sequence then ended, nothing pending.

A LIMIT (lot L3, §6.3): (2) the position's stop ALONE (signed-trials gate S1: accepted flat, it sells exactly what is
held); (3) the `Gtc` limit with its ONLY Target attached (`normalTpsl`, at market; S2: accepted, waiting for the fill).
« Cancel » (§6.4): the rest of the limit first; flat, the stop and the attached Target then removed; filled in part, the
POSITION's Target placed, read back, then the attached one removed — the stop stays and covers what is held. « Close »
over a limit resting cancels its rest first, and closes without waiting for that cancel's outcome. « Set stop » (§6.6):
the position's stop alone, on a position without one — offered while new entries are paused.

Pure: the relay reads the facts, posts, writes the sequence (`orders.state`); this module decides. Each step is decided
on what Hyperliquid answers, order by order, then holds; an answer unread is never a refusal — the step is decided on
what Hyperliquid lists and holds, read once the action's own `expiresAfter` is past, when no late arrival can change it.

`facts`: `asset` and `szd` (the market's index and size decimals), `position` (signed, Decimal, 0 flat), `listed` (the
account's open orders on the market, `{oid: {"cloid", "pos": a position's TP/SL, "sl": a stop}}`), `leverage`
(`(value, cross)`), `mark` (the mid, Decimal or None)."""
from __future__ import annotations

import secrets
from decimal import Decimal as D

from openinterests.research.machine.execution import ACCEPTED, REJECTED
from openinterests.research.machine.hl_transport import SLIPPAGE

from . import actions as A

LEVERAGE, PROTECT, ENTRY, UNPROTECT, CLOSE, REST = "leverage", "protect", "entry", "unprotect", "close", "rest"
MAX_CLOSES = 3
#: WHAT THE PAGE SAYS AT THE END (none when the position is open: the page shows it)
NOT_PLACED, STOP_REFUSED, NOT_FILLED = "Not placed", "Stop not placed", "Not filled"
CLOSED, NOT_CLOSED = "Closed", "Not closed"
CANCELLED, NOT_CANCELLED, NO_TARGET, STOP_SET = "Cancelled", "Not cancelled", "Target not placed", "Stop set"
NOTHING = "Nothing to protect"
#: AN ENTRY'S ENDS THAT LEAVE IT PLACED: its order or its position kept (`orders.state.opened`)
PLACED = (None, NO_TARGET)


def cloid() -> str:
    return "0x" + secrets.token_hex(16)


def _new(kind, step, coin, now_ms, **k) -> dict:
    return {"id": secrets.token_hex(16), "kind": kind, "step": step, "coin": coin, "at": now_ms, "tries": 0,
            "cloids": {}, "placed": [], **k}


def entry(plan: dict, now_ms: int) -> dict:
    """An entry, from the figures the ticket showed — `plan`: coin, long, qty, limit, stop, target (wire prices),
    leverage, quote; `gtc` a limit, its Target attached to it."""
    return {**plan, **_new("entry", LEVERAGE, plan["coin"], now_ms), "guard": ["stop"] if plan.get("gtc") else
            ["stop", "target"], "cloids": {"stop": cloid(), "target": cloid(), "entry": cloid()}}


def close(coin: str, now_ms: int, prior: "dict | None" = None, rest: "dict | None" = None) -> dict:
    """« Close » — always offered: an entry under way on the market gives way, what it placed cancelled after; a limit's
    record `rest` (`state.opened`), its rest cancelled first (§6.4), its orders removed once flat."""
    placed = set((prior or {}).get("placed") or ()) | set((rest or {}).get("cloids", {}).values())
    return _new("close", REST if rest else CLOSE, coin, now_ms, placed=sorted(placed),
                cloids={"rest": rest["cloids"]["entry"]} if rest else {})


def cancel(coin: str, rest: dict, now_ms: int) -> dict:
    """« Cancel » a limit, from its record (`state.opened`): its rest; then flat, its stop and attached Target; in part,
    the position's Target, then the attached one."""
    c, k = rest["cloids"], cloid()
    return _new("cancel", REST, coin, now_ms, long=rest["long"], target=rest["target"], guard=["target"],
                cloids={"rest": c["entry"], "attached": c["target"], "target": k},
                placed=sorted({c["entry"], c["stop"], c["target"], k}))


def stop(coin: str, long: bool, px: str, now_ms: int) -> dict:
    """« Set stop »: the position's stop alone, on a position held without one."""
    return _new("stop", PROTECT, coin, now_ms, long=long, stop=px, guard=["stop"], cloids={"stop": cloid()})


def leftover(seq: dict, f: dict) -> list:
    """The oids still resting that the sequence must remove: what it placed — on a close, every TP/SL of the position."""
    return sorted(oid for oid, o in f["listed"].items()
                  if o.get("cloid") in seq["placed"] or (seq["kind"] == "close" and o.get("pos")))


def _rest(seq: dict, f: dict) -> list:
    """The rest of a limit the sequence cancels — by its own cloid only: an order without one is never it."""
    rest = seq["cloids"].get("rest")
    return sorted(oid for oid, o in f["listed"].items() if rest and o.get("cloid") == rest)


def guard(seq: dict) -> list:
    """WHAT ITS PROTECT STEP PLACES — a sequence written before lot L3 has none named: an immediate entry's two (Codex
    adversarial review of 29dc247d: a sequence kept across the upgrade is recovered, never blocked)."""
    return seq.get("guard") or ["stop", "target"]


def _undo(seq: dict, say: str) -> tuple:
    return (dict(seq, step=UNPROTECT, say=say), None) if seq["placed"] else (None, say)


def undo(seq: dict, f: dict, say: str) -> tuple:
    """An entry refused before it is sent (a check replayed at the relay): what the sequence placed, removed."""
    return _undo(dict(seq, placed=sorted(set(seq["placed"]) | {o["cloid"] for o in f["listed"].values()
                                                                if o.get("cloid") in seq["cloids"].values()})), say)


def ready(seq: dict, f: dict) -> tuple:
    """`(the sequence, what is said)` before its step is prepared: a close of nothing left, a removal with nothing left
    to remove, a rest no longer resting — passed; ended (None). A close's removal finding a position again — its rest
    refilled after a cancel refused (Codex adversarial review of 29dc247d) — closes it again once that rest is gone:
    « Closed » is said flat only."""
    while True:
        if seq["step"] == CLOSE and not f["position"]:
            seq, say = (dict(seq, step=UNPROTECT, say=CLOSED), None) if leftover(seq, f) else (None, CLOSED)
        elif seq["step"] == UNPROTECT and seq["kind"] == "close" and f["position"] and not _rest(seq, f):
            seq, say = dict(seq, step=CLOSE), None
        elif seq["step"] == UNPROTECT and not leftover(seq, f):
            seq, say = None, seq.get("say")
        elif (seq["step"] == REST and not _rest(seq, f)
              or seq["step"] == PROTECT and seq["kind"] != "entry" and not f["position"]):
            seq, say = after(seq, None, f)
        else:
            return seq, None
        if seq is None:
            return None, say


def action(seq: dict, f: dict, *, expires_after: int) -> tuple:
    """`(the action of the step, the sequence with what it names)` — the step made ready (`ready`) first."""
    a, step, c = f["asset"], seq["step"], seq["cloids"]
    if step == LEVERAGE:
        return A.update_leverage(a, int(seq["leverage"]), expires_after=expires_after), seq
    if step == PROTECT:
        g = guard(seq)
        return A.position_protections(a, long=seq["long"], stop_px=seq["stop"] if "stop" in g else None,
                                      target_px=seq["target"] if "target" in g else None,
                                      stop_cloid=c.get("stop") if "stop" in g else None,
                                      target_cloid=c.get("target") if "target" in g else None,
                                      expires_after=expires_after), seq
    if step == ENTRY and seq.get("gtc"):
        return A.limit_with_target(a, long=seq["long"], size=seq["qty"], limit_px=seq["limit"], target_px=seq["target"],
                                   cloid=c["entry"], target_cloid=c["target"], expires_after=expires_after), seq
    if step == ENTRY:
        return A.orders([A.limit_order(a, is_buy=seq["long"], size=seq["qty"], limit_px=seq["limit"], tif="Ioc",
                                       cloid=c["entry"])], expires_after=expires_after), seq
    if step in (UNPROTECT, REST):
        #: A REST STILL RESTING IS REMOVED BEFORE ANY PROTECTION: never a stop gone while it can still fill
        return A.cancel(a, (_rest(seq, f) or leftover(seq, f))[0], expires_after=expires_after), seq
    #: A CLOSE, ON THE POSITION READ NOW (`execution.close_position`): its size and side from that read only, its limit
    #: the trader's bound past the mid (`intention.representable_price`, rounded inside the bound)
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    held = f["position"]
    px = representable_price(float(f["mark"]), side=BUY if held < 0 else SELL, sz_decimals=f["szd"],
                             ecart=D(str(SLIPPAGE))) if f.get("mark") else None
    if px is None:
        raise ValueError("the mid is not read")
    k = cloid()
    return (A.orders([A.limit_order(a, is_buy=held < 0, size=abs(held), limit_px=D(str(px)), tif="Ioc",
                                    reduce_only=True, cloid=k)], expires_after=expires_after),
            dict(seq, cloids={**c, "close": k}))


def after(seq: dict, got: "list | None", f: dict) -> tuple:
    """`(the sequence, what is said)` once its step's action was relayed — `got` its orders' outcomes, None when unread
    (then `f` was read past the action's expiry); the sequence None when it has ended."""
    step, c, kind = seq["step"], seq["cloids"], seq["kind"]
    ours = {o.get("cloid") for o in f["listed"].values()}
    if step == LEVERAGE:
        return (dict(seq, step=PROTECT), None) if f["leverage"] == (int(seq["leverage"]), False) else (None, NOT_PLACED)
    if step == PROTECT:
        pair = tuple(c[k] for k in guard(seq))
        accepted = {x for x, o in zip(pair, got or ()) if o["outcome"] == ACCEPTED}
        refused = any(o["outcome"] == REJECTED for o in got or ())
        if kind != "entry" and not f["position"]:
            #: FLAT MEANWHILE, ITS STOP EXECUTED (Codex adversarial review of 49148025): nothing left to protect — what the
            #: gesture placed, or a cancel's every order, removed; never a protection left resting flat
            if kind == "cancel":
                return dict(seq, step=UNPROTECT, say=CANCELLED, flat=True), None
            return _undo(dict(seq, placed=[c["stop"]]), NOTHING)
        if kind != "entry":
            #: « SET STOP », A CANCEL'S TARGET: listed is placed, an answer unread or not
            done = all(x in ours for x in pair) and (got is None or len(accepted) == len(pair))
            if kind == "stop":
                return None, STOP_SET if done else STOP_REFUSED if refused else NOT_PLACED
            return (dict(seq, step=UNPROTECT, placed=[c["attached"]], say=CANCELLED), None) if done else (None, NO_TARGET)
        seq = dict(seq, placed=sorted(accepted | {x for x in pair if x in ours}))
        if got is not None and len(accepted) == len(pair) and all(x in ours for x in pair):
            return dict(seq, step=ENTRY), None
        return _undo(seq, STOP_REFUSED if refused else NOT_PLACED)
    if step == ENTRY and seq.get("gtc"):
        #: A LIMIT IS PLACED once accepted, listed or filled — its stop then stays; else its stop is removed
        if f["position"] or c["entry"] in ours or (got and got[0]["outcome"] == ACCEPTED):
            return None, None if c["target"] in ours or (got and got[1]["outcome"] == ACCEPTED) else NO_TARGET
        return _undo(dict(seq, placed=sorted(set(seq["placed"]) | ({c["target"]} & ours))), NOT_PLACED)
    if step == ENTRY:
        #: THE POSITION DECIDES, read after the answer (or past the expiry): open, it is protected — placed
        return (None, None) if f["position"] else _undo(seq, NOT_FILLED)
    if step == UNPROTECT:
        return ready(seq, f)
    if step == REST:
        if kind == "close":
            return dict(seq, step=CLOSE), None                 # the close never waits for its cancel (§6.4)
        if _rest(seq, f):
            tries = seq["tries"] + 1
            return (dict(seq, tries=tries), None) if tries < MAX_CLOSES else (None, NOT_CANCELLED)
        if f["position"]:
            return dict(seq, step=PROTECT), None
        return (dict(seq, step=UNPROTECT, say=CANCELLED, flat=True), None) if leftover(seq, f) else (None, CANCELLED)
    if not f["position"]:
        return (dict(seq, step=UNPROTECT, say=CLOSED), None) if leftover(seq, f) else (None, CLOSED)
    tries = seq["tries"] + 1
    return (dict(seq, tries=tries), None) if tries < MAX_CLOSES else (None, NOT_CLOSED)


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
