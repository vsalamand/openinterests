"""THE SIGNED SEQUENCES OF A GESTURE — trading plan, lots L2, L3; beta Mainnet mandate rev. 3 §6.2, §6.3, §6.4, §6.6.

« Place order », an immediate entry: (1) the market's leverage, isolated, read back; (2) the POSITION's stop and Target
together (`positionTpsl`, size 0, the Target at market — Vincent, 2026-11-17), read back listed by their cloids; (3) the
entry, `Ioc` at the quote's limit. A protection refused or not listed, the entry refused or filled not at all: what was
placed is cancelled within the same sequence — its stop and Target in one cancel (framing 66, revision 3) —, read back.
« Close »: reduce-only `Ioc` sized on a fresh read
of the position, read again, sent again while some remains (three at most); « Closed » once the position reads zero and
nothing of the sequence rests — the sequence then ended, nothing pending.

A LIMIT (lot L3, §6.3): (2) the position's stop ALONE (signed-trials gate S1: accepted flat, it sells exactly what is
held); (3) the `Gtc` limit with its ONLY Target attached (`normalTpsl`, at market; S2: accepted, waiting for the fill).
« Cancel » (§6.4): the rest of the limit first; flat, the stop and the attached Target then removed; filled in part, the
POSITION's Target placed, read back, then the attached one removed — the stop stays and covers what is held. « Close »
over a limit resting cancels its rest first, and closes without waiting for that cancel's outcome. « Set stop » (§6.6):
the position's stop alone, on a position without one — offered while new entries are paused.

THE MANAGEMENT GESTURES (lot L4, §6.4), each a sequence of `batchModify` on the orders as Hyperliquid lists them (the
same cloid kept: the feasibility found a moved position stop again by it): « Move stop » the position's stop, « Move
target » the position's Target or the one attached to the limit, « Modify order » of the Target alone its attached
Target. « MODIFY ORDER » OF THE LIMIT'S PRICE OR ITS STOP (the decision of 2026-11-23, after Codex adversarial reviews
of 8c38d1d7 and 8204fb1b: `batchModify` steps stopped half-way left a Target sized for another order): « Cancel », then
the limit placed again at the new figures (`replaced`) — its stop, then the limit and its attached Target in one
`order`, as « Place order » sends a limit (`relay._put`): stopped anywhere, the old order whole or no order of the
change.
« Reduce »: one reduce-only `Ioc` of the part, the position's stop following by itself.

Pure: the relay reads the facts, posts, writes the sequence (`orders.state`); this module decides. Each step is decided
on what Hyperliquid answers, order by order, then holds; an answer unread is never a refusal — the step is decided on
what Hyperliquid lists and holds, read once the action's own `expiresAfter` is past, when no late arrival can change it.

`facts`: `asset` and `szd` (the market's index and size decimals), `position` (signed, Decimal, 0 flat), `listed` (the
account's open orders on the market, `{oid: {"cloid", "pos": a position's TP/SL, "sl": a stop}}`), `leverage`
(`(value, cross)`), `mark` (the mid, Decimal or None)."""
from __future__ import annotations

import secrets
from decimal import ROUND_FLOOR, Decimal as D

from openinterests.execution.execution import ACCEPTED, REJECTED
from openinterests.execution.hl_transport import SLIPPAGE

from . import actions as A

LEVERAGE, PROTECT, ENTRY, UNPROTECT, CLOSE, REST = "leverage", "protect", "entry", "unprotect", "close", "rest"
#: « REMOVE STOP », « REMOVE TARGET »'S OWN STEP — never UNPROTECT, a cleanup any later press of the account carries out
#: (adversarial review of these gestures, finding 1: an interrupted removal signed by an unrelated press, hours later):
#: interrupted, it dies with its page, as « Set stop »'s
REMOVE = "remove"
MAX_CLOSES = 3
#: WHAT THE PAGE SAYS AT THE END (none when the position is open: the page shows it)
NOT_PLACED, STOP_REFUSED, NOT_FILLED = "Not placed", "Stop not placed", "Not filled"
#: AN ENTRY'S ORDER FILLED, ITS POSITION ALREADY GONE WHEN ITS OUTCOME WAS READ (review of 94ec11d4): what happened as far
#: as it is known — the Orders tab's own word for that order (`web_decide.order_status`), never « Not filled »
FILLED = "Filled"
CLOSED, NOT_CLOSED = "Closed", "Not closed"
CANCELLED, NOT_CANCELLED, NO_TARGET, STOP_SET = "Cancelled", "Not cancelled", "Target not placed", "Stop set"
#: « SET TARGET » PLACED ON THE POSITION IT PROTECTS (framing 74, §4.3)
TARGET_SET = "Target set"
#: « REMOVE STOP », « REMOVE TARGET » ON A POSITION HELD (Vincent, 2026-11-29; R8 §1.2, §2.1 corrected)
REMOVED = {"stop": "Stop removed", "target": "Target removed"}
#: ITS ORDER CHANGED ELSEWHERE BEFORE ITS CANCEL WAS SENT: nothing of it done
CHANGED = {"stop": "Stop changed - confirm again", "target": "Target changed - confirm again"}
NOTHING = "Nothing to protect"
#: THE MANAGEMENT GESTURES' ENDS (lot L4), the trader's words where it has them (`asset_page`, `moveNow`, `orderNow`)
MODIFY, REDUCE = "modify", "reduce"
MOVED = {"stop": ("Stop updated", "Stop not updated"), "target": ("Target updated", "Target not updated"),
         "order": ("Order updated", "Order not updated")}
NOT_FINISHED, REDUCED, NOT_REDUCED = "Order not finished", "Reduced", "Not reduced"
MIN_TEN = "Below Hyperliquid's $10 minimum"
#: AN EXIT ACTS ONLY ON WHAT ITS PRESS CONFIRMED (Vincent's objection to #1445, O2), the shape of the ticket's own « New
#: price - confirm again » (`web_decide.NEW_PRICE`): the position or its stop changed elsewhere since, nothing sent
POSITION_CHANGED, STOP_CHANGED = "Position changed - confirm again", "Stop changed - confirm again"
CONFIRM_AGAIN = (POSITION_CHANGED, STOP_CHANGED, CHANGED["target"])
#: AN ENTRY'S ENDS THAT LEAVE IT PLACED: its order or its position kept (`orders.state.opened`)
PLACED = (None, NO_TARGET)


def cloid() -> str:
    return "0x" + secrets.token_hex(16)


def _new(kind, step, coin, now_ms, **k) -> dict:
    return {"id": secrets.token_hex(16), "kind": kind, "step": step, "coin": coin, "at": now_ms, "tries": 0,
            "cloids": {}, "placed": [], **k}


def entry(plan: dict, now_ms: int) -> dict:
    """An entry, from the figures the ticket showed — `plan`: coin, long, qty, limit, stop, target (wire prices),
    leverage, quote; `gtc` a limit, its Target attached to it.
    ITS PROTECTIONS THOSE THE TRADE CARRIES (framing 74, lot 4): the Target optional (4A, no revision: R7 never requires
    one) — a Market's PROTECT places its stop alone, a limit rests alone (`grouping: "na"`); the stop optional only
    under R8 (4B, `revision.stop_optional`) — neither, no PROTECT at all: the leverage, then the entry. A protection the
    trade does not carry has no cloid: nothing of it is ever placed, read or removed."""
    stop, target = plan.get("stop"), plan.get("target")
    if not stop:
        from .revision import stop_optional
        if not stop_optional():
            raise ValueError("an entry without a stop: capital contract R7 §2.1")
    #: WHAT ITS PROTECT STEP PLACES: a limit's Target is attached to the limit itself, never placed before it
    guard = [k for k, v in (("stop", stop), ("target", None if plan.get("gtc") else target)) if v]
    return {**plan, **_new("entry", LEVERAGE, plan["coin"], now_ms), "guard": guard,
            "cloids": {**({"stop": cloid()} if stop else {}), **({"target": cloid()} if target else {}),
                       "entry": cloid()}}


def close(coin: str, now_ms: int, prior: "dict | None" = None, rest: "dict | None" = None) -> dict:
    """« Close » — always offered: an entry under way on the market gives way, what it placed cancelled after; a limit's
    record `rest` (`state.opened`), its rest cancelled first (§6.4), its orders removed once flat."""
    #: AN ENTRY UNDER WAY OR IN ITS RECOVERY (the framing's rule 6): ITS OWN LIMIT'S REST CANCELLED FIRST, as a record's —
    #: never a position closed while a limit of the entry can still fill
    prior = prior or {}
    entry = prior["cloids"].get("entry") if prior.get("kind") == "entry" and prior.get("gtc") else None
    rest_cloid = rest["cloids"]["entry"] if rest else entry
    #: EVERY ORDER OF THE SEQUENCE IT TAKES OVER (the framing's rule 6; Codex adversarial review of 78610d8a: a recovery
    #: keeping a fill removes its rest alone — copied, Close could say « Closed » with a Target of it resting): its
    #: entry's, its stop's, its Target's cloids — « Closed » only once none of them rests (`leftover`)
    placed = (set(prior.get("placed") or ()) | set((rest or {}).get("cloids", {}).values())
              | (set(prior.get("cloids", {}).values()) if prior.get("kind") == "entry" else set())
              | ({entry} if entry else set()))
    return _new("close", REST if rest_cloid else CLOSE, coin, now_ms, placed=sorted(placed),
                cloids={"rest": rest_cloid} if rest_cloid else {})


def cancel(coin: str, rest: dict, now_ms: int) -> dict:
    """« Cancel » a limit, from its record (`state.opened`): its rest; then flat, its stop and attached Target; in part,
    the position's Target, then the attached one."""
    c, k = rest["cloids"], cloid()
    #: A LIMIT WITHOUT A TARGET (framing 74, lot 4A): filled in part, nothing to place for the position — no PROTECT
    if not rest.get("target"):
        return _new("cancel", REST, coin, now_ms, long=rest["long"], target=None, guard=[], cloids={"rest": c["entry"]},
                    placed=sorted({x for x in (c.get("entry"), c.get("stop")) if x}))
    return _new("cancel", REST, coin, now_ms, long=rest["long"], target=rest["target"], guard=["target"],
                cloids={"rest": c["entry"], "attached": c["target"], "target": k},
                placed=sorted({x for x in (c["entry"], c.get("stop"), c["target"], k) if x}))


def stop(coin: str, long: bool, px: str, now_ms: int) -> dict:
    """« Set stop »: the position's stop alone, on a position held without one."""
    return _new("stop", PROTECT, coin, now_ms, long=long, stop=px, guard=["stop"], cloids={"stop": cloid()})


def target(coin: str, long: bool, px: str, now_ms: int) -> dict:
    """« Set Target » (framing 74, §4.3; R7 §1.2: a position, whatever its origin, may be protected): the position's
    Target alone (`positionTpsl`, size 0, at market), on a position held without one."""
    return _new("target", PROTECT, coin, now_ms, long=long, target=px, guard=["target"], cloids={"target": cloid()})


def remove(coin: str, long: bool, role: str, oid, now_ms: int) -> dict:
    """« Remove stop », « Remove Target » (Vincent, 2026-11-29: « Un stop ou une target sont optionnels et peuvent être
    supprimés après une entrée, même si un trader est en position »): the trigger Hyperliquid lists for the position,
    cancelled by its oid — that order alone —, read back gone."""
    return _new("remove", REMOVE, coin, now_ms, long=long, role=role, oids=[int(oid)], say=REMOVED[role])


def change(coin: str, long: bool, mods: list, now_ms: int, *, says: tuple, order: "dict | None" = None,
           risk=None) -> dict:
    """« Move stop », « Move target », « Modify order » (lot L4): `mods` in their order, each {"role": entry, stop or
    target, "px", "sz" (None: as listed)}; `order` the limit's record (`state.opened`) when the order on the book changes,
    `risk` the risk confirmed that bounds it (`bounded`)."""
    return _new("modify", MODIFY, coin, now_ms, long=long, mods=mods, i=0, says=list(says),
                **({"order": order, "cloids": {"rest": order["cloids"]["entry"]}, "risk": f"{risk}"} if order else {}))


def bounded(seq: dict, f: dict) -> bool:
    """THE LIMIT, ONCE ITS CURRENT MODIFICATION IS APPLIED, STILL WITHIN THE RISK CONFIRMED against the stop resting NOW
    (Codex adversarial review of 509f0bde: a stop removed or moved back elsewhere between two steps) — no stop, never."""
    m, e, s = seq["mods"][seq["i"]], find(f, "entry", seq["cloids"].get("rest")), find(f, "stop")
    if e is None or s is None:
        return False
    px, sz = (D(m["px"]), D(m["sz"])) if m["role"] == "entry" else (D(e[1]["px"]), D(e[1]["sz"]))
    return sz * abs(px - D(m["px"] if m["role"] == "stop" else s[1]["px"])) <= D(seq["risk"])


def reduce(coin: str, held, size, now_ms: int) -> dict:
    """« Reduce »: a reduce-only `Ioc` of `size` out of the `held` the page showed."""
    return _new("reduce", REDUCE, coin, now_ms, held=f"{held}", sz=f"{size}")


def modify_plan(*, long, limit, qty, stop, target, key, px, risk, szd, tsz=None) -> tuple:
    """« MODIFY ORDER » (§6.4), `(mods, "")` or `(None, why)`: its size the risk confirmed at its new prices; its steps
    ordered so that what can fill never risks more than `risk` — (1) the limit at its new price and THE LARGEST SIZE
    WHOSE RISK HOLDS UNDER THE OLD STOP AS UNDER THE NEW; (2) the stop; (3) the limit at the size aimed, if larger; the
    attached Target last — `tsz` its size, None without one — at its price and the final size (it follows the limit)."""
    e, s, t = (px if key == k else v for k, v in (("entry", limit), ("stop", stop), ("target", target)))
    side = 1 if long else -1
    if side * (s - e) >= 0 or t is not None and side * (t - e) <= 0:
        return None, "The stop and the Target must be either side of the entry."
    if key == "target":
        return ([{"role": "target", "px": _plain(t), "sz": None}], "") if tsz is not None else (None, MOVED["order"][1])
    step = D(1).scaleb(-int(szd))
    aim, first = ((risk / d).quantize(step, ROUND_FLOOR) for d in (abs(e - s), max(abs(e - stop), abs(e - s))))
    if first <= 0:
        return None, MIN_TEN
    mods = [{"role": "entry", "px": _plain(e), "sz": _plain(first)}] if (e, first) != (limit, qty) else []
    mods += [{"role": "stop", "px": _plain(s), "sz": None}] if s != stop else []
    mods += [{"role": "entry", "px": _plain(e), "sz": _plain(aim)}] if aim > first else []
    mods += [{"role": "target", "px": _plain(t), "sz": _plain(aim)}] if tsz is not None and (t != target or aim != tsz) else []
    return (mods, "") if mods else (None, MOVED["order"][1])


def relevel(*, long, limit, stop, target, key, px, qty) -> tuple:
    """AN ORDER ON THE BOOK, ITS STOP OR ITS TARGET SET WHERE IT HAS NONE, OR REMOVED (`px` None) — Vincent, 2026-11-29
    (« Un stop et une target peuvent être modifiés à tout moment. Même en pending order ou en position »; R8 §2.1
    corrected): `(its new figures, "")` or `(None, why)`, ITS SIZE THE ONE IT RESTS WITH (`qty`) — a stop set is judged
    against the max loss by the relay, a stop removed against the trading capital ÷ the price, as at the entry —; its
    other level as it rests; each on its side of the limit."""
    s, t = (px, target) if key == "stop" else (stop, px)
    side = 1 if long else -1
    if s is not None and side * (s - limit) >= 0 or t is not None and side * (t - limit) <= 0:
        return None, "The stop and the Target must be either side of the entry."
    if (s, t) == (stop, target):
        return None, MOVED["order"][1]
    return {"limit": _plain(limit), "stop": None if s is None else _plain(s), "target": None if t is None else _plain(t),
            "qty": _plain(qty)}, ""


def replaced(*, long, limit, stop, target, key, px, risk, szd, qty=None) -> tuple:
    """« MODIFY ORDER » OF A LIMIT'S PRICE OR ITS STOP (the decision of 2026-11-23: « Cancel », then the limit placed
    again), `(its new figures, "")` or `(None, why)`: the limit at `px` (`key` « entry ») or its stop at `px` (« stop »),
    its Target as it rests — none when it carries none (framing 74, lot 4A) —, its size THE RISK CONFIRMED AT THE NEW
    PRICES — never more —, on Hyperliquid's size step. A LIMIT WITHOUT A STOP (lot 4B, R8): its price alone changes, its
    size the one it rests with (`qty`) — no risk to keep; a stop is never added by « Modify order »."""
    side = 1 if long else -1
    if stop is None:
        if key != "entry" or qty is None:
            return None, MOVED["order"][1]
        if target is not None and side * (target - px) <= 0:
            return None, "The stop and the Target must be either side of the entry."
        if px == limit:
            return None, MOVED["order"][1]
        return {"limit": _plain(px), "stop": None, "target": None if target is None else _plain(target),
                "qty": _plain(qty)}, ""
    e, s = (px, stop) if key == "entry" else (limit, px)
    if side * (s - e) >= 0 or target is not None and side * (target - e) <= 0:
        return None, "The stop and the Target must be either side of the entry."
    if (e, s) == (limit, stop):
        return None, MOVED["order"][1]
    qty = (risk / abs(e - s)).quantize(D(1).scaleb(-int(szd)), ROUND_FLOOR)
    if qty <= 0:
        return None, MIN_TEN
    return {"limit": _plain(e), "stop": _plain(s), "target": None if target is None else _plain(target),
            "qty": _plain(qty)}, ""


def _plain(x) -> str:
    return f"{D(x).normalize():f}"


def find(f: dict, role: str, entry: "str | None" = None) -> "tuple | None":
    """`(oid, order)` of `role` as Hyperliquid lists it on the market: the entry by its cloid; the position's stop; the
    Target — the position's first, else the one attached to the limit — or None."""
    xs = sorted(f["listed"].items())
    got = ([x for x in xs if entry and x[1].get("cloid") == entry] if role == "entry" else
           [x for x in xs if x[1]["sl"] and x[1]["pos"]] if role == "stop" else
           sorted((x for x in xs if x[1].get("tp")), key=lambda x: not x[1]["pos"]))
    return got[0] if got else None


def moving(seq: dict, f: dict) -> "tuple | None":
    """`(oid, order)` THE CURRENT MODIFICATION ACTS ON. The order its page showed (`stop_was`, `named`): by its own id;
    once sent, the one that replaced it — its cloid's, or, without a cloid, one of its kind not listed at the press, at
    the price and size asked —, never another (one the same placed by a third hand in those seconds is not told apart:
    accepted, 2026-12-22). None named — a page from before, « Modify order » —: `find`'s."""
    m, was = seq["mods"][seq["i"]], seq.get("stop_was") or {}
    if not was.get("named"):
        return find(f, m["role"], seq["cloids"].get("rest"))
    o = f["listed"].get(was["oid"])
    if o is not None or not seq.get("sent"):
        return None if o is None else (was["oid"], o)
    return next(((i, x) for i, x in sorted(f["listed"].items()) if i not in was["beside"] and (
        x.get("cloid") == was["cloid"] if was["cloid"] else
        x.get("sl" if m["role"] == "stop" else "tp") and x["pos"] == was["pos"] and D(x["px"]) == D(m["px"])
        and D(x["sz"]) == D(m["sz"] or 0))), None)


def unlisted(seq: dict, got: "list | None", f: dict) -> bool:
    """A MOVE WITHOUT A CLOID, ACCEPTED (`got`; None: known already), ITS ORDER STILL LISTED UNDER THE ID IT REPLACED: a
    modification replaces it at once, so the listing is late — gone from it, it is not."""
    was = seq.get("stop_was") or {}
    return moving_stop(seq) and not was.get("cloid") and (got is None or got[0]["outcome"] == ACCEPTED) \
        and was.get("oid") in f["listed"] and not _holds(seq, f)


def _holds(seq: dict, f: dict) -> bool:
    """THE CURRENT MODIFICATION READ BACK: its order listed at its price, and at its size when it names one — the limit's
    always (what can fill), an attached Target's when Hyperliquid lists one."""
    m = seq["mods"][seq["i"]]
    x = moving(seq, f)
    return x is not None and D(x[1]["px"]) == D(m["px"]) and (
        m["sz"] is None or D(x[1]["sz"]) == D(m["sz"]) or m["role"] != "entry" and not D(x[1]["sz"]))


def stopped(seq: dict) -> tuple:
    return None, NOT_FINISHED if seq["i"] and seq.get("order") else seq["says"][1]


def _filled(seq: dict, f: dict) -> dict:
    """FILLED DURING THE CHANGE (§6.4, `trader.py:1407`): it stops; the rest cancelled as « Cancel » does — the stop kept,
    the position's Target placed at the attached one's price, that one removed; its end said « Order not updated »."""
    t = find(f, "target")
    rec = dict(seq["order"], target=t[1]["px"] if t else seq["order"]["target"])
    return dict(cancel(seq["coin"], rec, seq["at"]), gid=seq.get("gid"), over=MOVED["order"][1])


def kept(rec: dict, seq: dict, f: dict) -> dict:
    """A RECORD AFTER A CHANGE, as Hyperliquid now holds it: its Target; a limit's price, size and stop — never the
    initial stop of a position (« Move stop » moves the risk, never the R)."""
    e, s, t = (find(f, r, (rec.get("cloids") or {}).get("entry")) for r in ("entry", "stop", "target"))
    was = seq.get("stop_was") or {}
    if was.get("named") and seq["mods"][0]["role"] == "target":
        #: THE TARGET SHOWN MOVED: the record's follows when it is the position's own or the one it named, never another's
        t = moving(seq, f) if not seq["i"] and (
            was["pos"] or D(rec.get("target") or was["px"]) == D(was["px"])) else None
    out = dict(rec, **({"target": _plain(t[1]["px"])} if t else {}))
    if seq.get("order"):
        out.update({"limit": _plain(e[1]["px"]), "qty": _plain(e[1]["sz"])} if e else {},
                   **({"stop": _plain(s[1]["px"])} if s else {}))
    return out


def leftover(seq: dict, f: dict) -> list:
    """The oids still resting that the sequence must remove: what it placed — on a close, every TP/SL of the position —
    never an entry's stop that protects the position held now (`covers`)."""
    if seq["kind"] == "remove":
        #: « REMOVE STOP », « REMOVE TARGET »: the one order it names, while listed
        return sorted(o for o in seq["oids"] if o in f["listed"])
    keep = covers(seq, f)
    return sorted(oid for oid, o in f["listed"].items()
                  if oid not in keep and (o.get("cloid") in seq["placed"] or (seq["kind"] == "close" and o.get("pos"))))


def covers(seq: dict, f: dict) -> set:
    """AN ENTRY STOPPED AFTER ITS PROTECTIONS — interrupted, or refused at its relay —, A POSITION HELD ON ITS MARKET
    (Vincent, 2026-11-21: « je retiens le maintien des stops qui protègent effectivement la position actuelle, même
    ouverte ailleurs »): its stop kept when it protects that position — the position's own stop (size 0, its whole size),
    a stop still, on the side that closes it —, as « Set stop » keeps its own; its Target and anything else it placed removed.
    Nothing of its plan becomes the position's: its record is written only placed (`relay._put`)."""
    stop, held = seq["cloids"].get("stop"), f["position"]
    #: A FILL KEPT AS ITS OWN (`recover`, `keep`): ITS POSITION'S TARGET TOO, while it covers it (a market entry's,
    #: placed with its stop) — the position keeps its protections, never more than the ones that cover it; WITHOUT A
    #: STOP TOO (lot 4B, R8; adversarial review of R8's final text, finding 4: its Target cancelled for want of a stop)
    target = seq["cloids"].get("target") if seq.get("keep") else None
    if seq["kind"] != "entry" or not (stop or target) or not held:
        return set()
    #: ITS SIDE AS HYPERLIQUID LISTS IT NOW, never the plan's (Codex adversarial review of bd5fdd70: a stop modified
    #: elsewhere keeps its cloid) — a long's stop sells, a short's buys
    return {oid for oid, o in f["listed"].items()
            if o.get("pos") and o.get("b") is (held < 0) and (
                o.get("cloid") == stop and o.get("sl") or target and o.get("cloid") == target and o.get("tp"))}


def _rest(seq: dict, f: dict) -> list:
    """The rest of a limit the sequence cancels — by its own cloid only: an order without one is never it —: a limit's
    record's (`cloids.rest`), or an entry's own limit it is removing (`cloids.entry`, in what it removes)."""
    rest = seq["cloids"].get("rest")
    entry = seq["cloids"].get("entry") if seq["kind"] == "entry" and seq["cloids"].get("entry") in seq["placed"] else None
    return sorted(oid for oid, o in f["listed"].items() if o.get("cloid") and o.get("cloid") in (rest, entry))


def guard(seq: dict) -> list:
    """WHAT ITS PROTECT STEP PLACES — a sequence written before lot L3 has none named: an immediate entry's two (Codex
    adversarial review of 29dc247d: a sequence kept across the upgrade is recovered, never blocked). NAMED EMPTY, NONE
    (framing 74, lot 4: an entry without stop nor Target, a cancel with no Target to place): the key's absence decides,
    never its emptiness — an empty list read as the two would build a PROTECT of nothing and judge a bare limit « not
    placed as decided »."""
    return list(seq["guard"]) if "guard" in seq else ["stop", "target"]


def _protect_or_entry(seq: dict) -> str:
    """THE STEP AFTER AN ENTRY'S LEVERAGE: its protections — or, carrying none (lot 4B), its entry itself."""
    return PROTECT if guard(seq) else ENTRY


def _undo(seq: dict, say: str) -> tuple:
    return (dict(seq, step=UNPROTECT, say=say), None) if seq["placed"] else (None, say)


def undo(seq: dict, f: dict, say: str) -> tuple:
    """An entry refused (a check replayed at its fetch or its relay, our budget, the GO, its page gone): the one rule
    (`recover`), nothing of it kept."""
    return recover(seq, f, say)


def as_planned(o: "dict | None", seq: dict, k: str) -> bool:
    """THE PROTECTION `k` (« stop », « target ») LISTED AS ITS ENTRY PLANNED IT: the position's, of its kind, closing the
    side entered, at the trigger confirmed, of size 0 (the whole position)."""
    try:
        return bool(o) and bool(o.get("pos")) and bool(o.get("sl") if k == "stop" else o.get("tp")) \
            and o.get("b") is (not seq["long"]) and D(str(o["px"])) == D(str(seq[k])) and not D(str(o["sz"]))
    except (KeyError, TypeError, ArithmeticError, ValueError):
        return False


def observed_stop(seq: dict, f: dict) -> "str | None":
    """THE STOP AN ENTRY PLACED, AS HYPERLIQUID LISTS IT NOW — its trigger, a stop of the position on the side that closes
    it —, or None: none resting (the framing's rule 4: the stop observed, never the one confirmed in its place)."""
    o = next((o for o in f["listed"].values() if o.get("cloid") and o.get("cloid") == seq["cloids"].get("stop")), None)
    return _plain(o["px"]) if o and o.get("sl") and o.get("pos") and o.get("b") is (not seq["long"]) else None


def recover(seq: dict, f: dict, why: "str | None", *, own: bool = False) -> "tuple | None":
    """THE ONE RULE OF AN ENTRY DECIDED OFF ITS HAPPY PATH (the framing's « Règle de remise en ordre d'une entrée »; Codex
    adversarial reviews of 556c77f6 and 8a7fc502: one case at a time, a stop removed before a resting entry, an entry
    landed with no stop recorded as placed) — refused at its fetch or its relay for any reason, interrupted, decided
    past its expiry, posted by its page despite a refusal —, RE-READ AGAINST ITS PLAN on `f`: what rests, what filled
    (`own`: the position held is its own by its order), the protections really resting.
    1. Nothing refused (`why` None), its protections as planned, its limit resting or its position its own: None — its
       placement stands as decided.
    2. Otherwise nothing of it rests: its limit's rest on the book is removed; and with it, when nothing it filled is
       kept, everything it placed but the stop that covers a position held (`covers`).
    3. The order of the removal is fixed (`action`, `_rest`): THE ENTRY'S REST FIRST, read back gone, only then the
       protections — never a stop removed while an entry of the sequence rests.
    4. What filled as its own, under the position's own stop, is kept (never closed by us) and recorded with the stop
       actually resting (`keep`, `keep_stop`); the reason said.
    `(the sequence, what is said)` as `after` answers."""
    c = seq["cloids"]
    listed = {o.get("cloid"): o for o in f["listed"].values() if o.get("cloid")}
    rest = bool(seq.get("gtc")) and c.get("entry") in listed
    valid = all(as_planned(listed.get(c.get(k)), seq, k) for k in guard(seq))
    held = bool(f.get("position")) and bool(own or rest) and protects(seq, f) and f.get("continuous", True)
    if why is None and valid and (rest or held):
        return None
    stop = listed.get(c.get("stop"))
    reason = why or (STOP_CHANGED if stop is not None and not valid else NOT_PLACED)
    seen = observed_stop(seq, f)
    if held:
        keep = {"keep": True, **({"keep_stop": seen} if seen else {})}
        #: EVERY CLOID OF THE SEQUENCE IN WHAT ITS CLEANUP REMOVES (Codex adversarial review of f91ba37c: its limit alone,
        #: the position closed elsewhere before its rest's cancel left its stop behind): what still covers a position
        #: held is kept by `covers`, read at each step — never more
        return dict(seq, step=UNPROTECT, say=reason, placed=sorted(set(seq["placed"]) | set(c.values())), **keep), None
    #: FLAT AT THIS RE-READ (`flat`): a fill of its limit before its rest's cancel is attributed at the cleanup's end
    #: (rule 5, `relay._put`) — never a position held now and not proven its own
    #: ITS STOP AS OBSERVED NOW (`keep_stop`): the one a fill during its cleanup is recorded with when that cleanup removes
    #: it itself — covering nothing once flat again (rule 5)
    return _undo(dict(seq, placed=sorted(set(seq["placed"]) | (set(c.values()) & set(listed))),
                      **({"flat": True} if not f.get("position") else {}), **({"keep_stop": seen} if seen else {})),
                 reason)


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
        elif seq["step"] == UNPROTECT and seq["kind"] in ("stop", "target") and protects(seq, f) and leftover(seq, f):
            #: THE STOP OF A « SET STOP » PROTECTS A POSITION HELD AGAIN (Codex adversarial review of a332e5bb): its
            #: removal, decided flat, is never prepared, given nor relayed once one is held — kept, said; « SET TARGET »'S
            #: TARGET THE SAME (framing 74, §4.3)
            seq, say = None, STOP_SET if seq["kind"] == "stop" else TARGET_SET
        elif seq["step"] == UNPROTECT and not leftover(seq, f):
            seq, say = None, seq.get("say")
        elif seq["step"] == REMOVE and not leftover(seq, f):
            #: ITS ORDER GONE: REMOVED BY ITS CANCEL ONLY — never sent, gone otherwise (moved elsewhere: another oid;
            #: adversarial review of these gestures, finding 4), changed, said so, its record kept
            seq, say = None, seq["say"] if seq.get("sent") else CHANGED[seq["role"]]
        elif seq["step"] == MODIFY and seq.get("order") and f["position"]:
            seq, say = _filled(seq, f), None
        elif seq["step"] == MODIFY and seq["i"] >= len(seq["mods"]):
            seq, say = None, seq["says"][0]
        elif seq["step"] == MODIFY and _holds(seq, f):
            seq, say = dict(seq, i=seq["i"] + 1), None
        elif seq["step"] == MODIFY and (moving(seq, f) is None or moving(seq, f)[1].get("limit")):
            #: — OR OF THE LIMIT KIND (`relay.at_limit`), its trigger never sent again as one at market
            #: THE ORDER SHOWN GONE BEFORE ANYTHING WAS SENT: changed, said so
            seq, say = (None, CHANGED[seq["mods"][seq["i"]]["role"]]) if (seq.get("stop_was") or {}).get("named") \
                and not seq.get("sent") else stopped(seq)
        elif (seq["step"] == REST and not _rest(seq, f)
              or seq["step"] == PROTECT and seq["kind"] != "entry" and not f["position"]):
            seq, say = after(seq, None, f)
        elif seq["step"] == LEVERAGE and f["leverage"] == (int(seq["leverage"]), False):
            #: THE LEVERAGE ALREADY THE ONE WANTED, ISOLATED (the Testnet rehearsal of 2026-11-18: a send ≈ 1 s): nothing to
            #: change — its read-back's own test (`after`), passed on what is read now; the entry's relay reads it again
            seq, say = dict(seq, step=_protect_or_entry(seq)), None
        else:
            return seq, None
        if seq is None:
            return None, say


def protects(seq: dict, f: dict) -> bool:
    """THE STOP OF A « SET STOP » PROTECTS THE POSITION HELD NOW: one is held, on the side the stop was made for (a long's
    stop sells, a short's buys) — never one opened since on the other side."""
    return bool(f["position"]) and (f["position"] > 0) == bool(seq["long"])


def remains(seq: dict, f: dict) -> bool:
    """A CLOSE'S STEP ACTS ON WHAT REMAINS OF THE POSITION ITS PRESS CONFIRMED (Codex adversarial review of 00fa9b00):
    the same side, no larger, at the same entry price — never one opened since, larger or on the other side or at another
    price. Not proved the same: one closed and opened again elsewhere, the same side and entry price, no larger, is not
    told apart (no read names a position's identity). A close over a limit's rest: what the rest fills is its own — not
    judged (its record's). A sequence begun before this: not judged."""
    c = seq.get("confirmed")
    if not c or seq["cloids"].get("rest"):
        return True
    held, was, entry = f["position"], D(c[0]), D(c[1])
    return bool(held) and (held > 0) == (was > 0) and abs(held) <= abs(was) and f["entry"] == entry


def moving_stop(seq: dict) -> bool:
    """« Move stop » (lot L4), begun with what its press confirmed (`relay._manage`: the position, the stop's id, trigger
    and size) — « Move Target » too when its page named the order it showed."""
    return seq["kind"] == "modify" and seq["step"] == MODIFY and "stop_was" in seq


def on_position(seq: dict) -> bool:
    """« Reduce », « Set stop », « Move target », begun with the position their press confirmed (`relay._begin`,
    `relay._manage`: its signed size and entry price) — THEIR OWN STEP ONLY: what follows it on the read-back (a stop
    placed on a position closed meanwhile, removed) is never held back by it; a sequence begun before this: not judged."""
    own = {"reduce": REDUCE, "stop": PROTECT, "target": PROTECT, "remove": REMOVE, "modify": MODIFY}.get(seq["kind"])
    return own is not None and seq["step"] == own and "confirmed" in seq and not seq.get("order")


def fixed(seq: dict) -> bool:
    """AN ENTRY'S LEVERAGE, PROTECTIONS AND ENTRY: steps whose action and whose turn nothing read can change (`ready`
    passes them as they are, their action is the sequence's own figures) — the entry's relay reads its own checks."""
    return seq["kind"] == "entry" and seq["step"] in (LEVERAGE, PROTECT, ENTRY)


def still(seq: dict, sent: dict, f: dict) -> bool:
    """THE STEP PREPARED IS STILL THE ONE TO SEND on `f`, read at its relay (the next step prepared on the previous
    relay's read-back, the Testnet rehearsal of 2026-11-18): its sequence passes `ready` unchanged, and the action `f`
    calls for is the one prepared — the same orders, sizes, prices and ids; a reduce-only `Ioc`'s limit aside, the
    trader's bound past the mid at its preparation."""
    new, _say = ready(seq, f)
    if new is not seq:
        return False
    try:
        made, _seq = action(seq, f, expires_after=1)
    except (ArithmeticError, KeyError, TypeError, ValueError):
        return False
    return _essence(made.action) == _essence(sent)


def _essence(a: dict) -> list:
    out = shown(a)
    if a["type"] == "order":
        out[2] = [r[:2] + r[3:] if w["r"] and (w["t"].get("limit") or {}).get("tif") == "Ioc" else r
                  for r, w in zip(out[2], a["orders"])]
    return out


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
    if step == ENTRY and seq.get("gtc") and c.get("target"):
        return A.limit_with_target(a, long=seq["long"], size=seq["qty"], limit_px=seq["limit"], target_px=seq["target"],
                                   cloid=c["entry"], target_cloid=c["target"], expires_after=expires_after), seq
    if step == ENTRY and seq.get("gtc"):
        #: A LIMIT WITHOUT A TARGET (framing 74, lot 4A): the limit alone, `grouping: "na"`, resting until cancelled
        return A.orders([A.limit_order(a, is_buy=seq["long"], size=seq["qty"], limit_px=seq["limit"], tif="Gtc",
                                       cloid=c["entry"])], expires_after=expires_after), seq
    if step == ENTRY:
        return A.orders([A.limit_order(a, is_buy=seq["long"], size=seq["qty"], limit_px=seq["limit"], tif="Ioc",
                                       cloid=c["entry"])], expires_after=expires_after), seq
    if step == MODIFY:
        m = seq["mods"][seq["i"]]
        oid, o = moving(seq, f)
        w = (A.limit_order(a, is_buy=seq["long"], size=m["sz"], limit_px=m["px"], cloid=o.get("cloid"))
             if m["role"] == "entry" else
             #: AN ATTACHED TARGET KEEPS A SIZE OF ITS OWN: the one asked, else as listed, else its limit's (`order`)
             A.trigger_order(a, is_buy=not seq["long"], size=0 if o["pos"] else m["sz"] or (
                 o["sz"] if D(o["sz"]) else (seq.get("order") or {}).get("qty")), trigger_px=m["px"],
                             tpsl="sl" if m["role"] == "stop" else "tp", cloid=o.get("cloid")))
        return A.modify(oid, w, expires_after=expires_after), seq
    if step in (UNPROTECT, REST, REMOVE):
        #: A REST STILL RESTING IS REMOVED BEFORE ANY PROTECTION: never a stop gone while it can still fill — a limit's
        #: record's, or an entry's own limit (`recover`, rule 3)
        rest = _rest(seq, f)
        if step == UNPROTECT and seq["kind"] == "entry" and not rest:
            #: AN ENTRY'S PROTECTIONS REMOVED IN ONE CANCEL, its stop and its Target together (framing 66, revision 3:
            #: « retirées en une seule annulation » — two cancels, 2 s each, after a price past the limit): nothing of
            #: it rests on the book any more; each read back gone (`ready`), what one cancel left removed by the next
            return A.cancel(a, leftover(seq, f), expires_after=expires_after), seq
        return A.cancel(a, (rest or leftover(seq, f))[0], expires_after=expires_after), seq
    #: A CLOSE, ON THE POSITION READ NOW (`execution.close_position`): its size and side from that read only, its limit
    #: the trader's bound past the mid (`intention.representable_price`, rounded inside the bound); A REDUCE, its part
    from openinterests.execution.l4.intention import BUY, SELL, representable_price
    held = f["position"]
    px = representable_price(float(f["mark"]), side=BUY if held < 0 else SELL, sz_decimals=f["szd"],
                             ecart=D(str(SLIPPAGE))) if f.get("mark") else None
    if px is None:
        raise ValueError("the mid is not read")
    k = cloid()
    return (A.orders([A.limit_order(a, is_buy=held < 0, size=D(seq["sz"]) if step == REDUCE else abs(held),
                                    limit_px=D(str(px)), tif="Ioc",
                                    reduce_only=True, cloid=k)], expires_after=expires_after),
            dict(seq, cloids={**c, "close": k}))


def after(seq: dict, got: "list | None", f: dict) -> tuple:
    """`(the sequence, what is said)` once its step's action was relayed — `got` its orders' outcomes, None when unread
    (then `f` was read past the action's expiry); the sequence None when it has ended."""
    step, c, kind = seq["step"], seq["cloids"], seq["kind"]
    if step in (PROTECT, ENTRY):
        #: THE ORDERS LISTED, read only for the steps they decide (the read budget, `orders.budget`): an immediate entry is
        #: decided by its position
        ours = {o.get("cloid") for o in f["listed"].values()} if step == PROTECT or seq.get("gtc") else set()
    if step == LEVERAGE:
        return ((dict(seq, step=_protect_or_entry(seq)), None) if f["leverage"] == (int(seq["leverage"]), False)
                else (None, NOT_PLACED))
    if step == PROTECT:
        pair = tuple(c[k] for k in guard(seq))
        accepted = {x for x, o in zip(pair, got or ()) if o["outcome"] == ACCEPTED}
        refused = any(o["outcome"] == REJECTED for o in got or ())
        if kind != "entry" and not f["position"]:
            #: FLAT MEANWHILE, ITS STOP EXECUTED (Codex adversarial review of 49148025): nothing left to protect — what the
            #: gesture placed, or a cancel's every order, removed; never a protection left resting flat
            if kind == "cancel":
                return dict(seq, step=UNPROTECT, say=CANCELLED, flat=True), None
            return _undo(dict(seq, placed=list(pair)), NOTHING)
        if kind != "entry":
            #: « SET STOP », A CANCEL'S TARGET: listed is placed, an answer unread or not
            done = all(x in ours for x in pair) and (got is None or len(accepted) == len(pair))
            if kind == "stop":
                if done and not protects(seq, f):
                    #: « STOP SET » ONLY FOR THE POSITION IT PROTECTS (review of 05a3311b, 2026-11-20): one opened on the
                    #: other side meanwhile is not covered by it — removed, never said set; that position's own kept
                    return _undo(dict(seq, placed=[c["stop"]]), POSITION_CHANGED)
                return None, STOP_SET if done else STOP_REFUSED if refused else NOT_PLACED
            if kind == "target":
                if done and not protects(seq, f):
                    #: « TARGET SET » ONLY FOR THE POSITION IT PROTECTS (as « Set stop »'s): one turned meanwhile — removed
                    return _undo(dict(seq, placed=list(pair)), POSITION_CHANGED)
                return None, TARGET_SET if done else NO_TARGET
            return (dict(seq, step=UNPROTECT, placed=[c["attached"]], say=CANCELLED), None) if done else (None, NO_TARGET)
        seq = dict(seq, placed=sorted(accepted | {x for x in pair if x in ours}))
        if got is not None and len(accepted) == len(pair) and all(x in ours for x in pair):
            return dict(seq, step=ENTRY), None
        #: NEVER « STOP NOT PLACED » FOR A TARGET CARRIED ALONE (adversarial review of R8's final text, finding 5): the
        #: entry « Not placed » — never « Target not placed », an entry's end that leaves it placed (`PLACED`: its record
        #: written, its ticket consumed; the second adversarial pass on that correction)
        return _undo(seq, STOP_REFUSED if refused and "stop" in guard(seq) else NOT_PLACED)
    if step == ENTRY and seq.get("gtc"):
        #: A LIMIT IS PLACED once accepted, listed or filled — its stop then stays; else its stop is removed. FILLED BY ITS
        #: OWN ORDER ONLY (Codex adversarial review of bd5fdd70; Vincent, 2026-11-21: « n'adopte pas silencieusement
        #: l'ancien plan pour cette nouvelle position »): a position held, its answer unread, is the limit's when its order
        #: says so (`f["ours"]`, `relay._attribute`) — never a position opened elsewhere meanwhile
        #: NOR A POSITION ON THE OTHER SIDE, ITS ANSWER READ OR NOT (Codex adversarial passes on 4525f251 and d206d8d9):
        #: filled whole, then closed and a short opened elsewhere before its read-back — what it placed removed
        #: NOR ONE CLOSED AND OPENED AGAIN SINCE (Vincent, 2026-11-21, objection to #1466): its continuity proved by the
        #: account's fills (`relay._continuous`)
        accepted = got[0]["outcome"] == ACCEPTED if got else got is None and f.get("ours")
        #: A REST LISTED PROVES ITS ORDER, NOT THE POSITION HELD (Codex adversarial review of 1f963f8e): held, its
        #: continuity is required too — not proved, what it placed removed, its covering stop kept, no record
        ok = not f["position"] or protects(seq, f) and f.get("continuous", True)
        if (c["entry"] in ours or accepted) and ok:
            #: NO TARGET CARRIED (lot 4A): its one answer, never a second one read (`got[1]`) — placed, nothing missing
            if not c.get("target"):
                return None, None
            return None, None if c["target"] in ours or (got and len(got) > 1 and got[1]["outcome"] == ACCEPTED) \
                else NO_TARGET
        #: NOT ITS OWN: THE ONE RULE (`recover`) — its rest removed first, its attached Target with it, what filled keeping
        #: the stop that covers it (`covers`)
        return recover(seq, f, NOT_PLACED)
    if step == ENTRY:
        #: THE POSITION DECIDES, read after the answer (or past the expiry): open BY ITS ORDER — its answer accepted, else
        #: its order filled (`f["ours"]`) —, it is protected — placed; a position opened elsewhere is not its own, NOR ONE
        #: ON THE OTHER SIDE (Codex adversarial re-pass on 4525f251: filled, closed, a short opened elsewhere since):
        #: what it placed removed, its plan never that position's — « Not placed », its order having filled
        own = got[0]["outcome"] == ACCEPTED if got else got is None and f.get("ours")
        if f["position"] and own:
            #: AND STILL THE POSITION IT OPENED (Vincent, 2026-11-21, objection to #1466: closed and opened again on the
            #: same side since, its fills say it went through zero — `relay._continuous`)
            return (None, None) if protects(seq, f) and f.get("continuous", True) else recover(seq, f, NOT_PLACED)
        return recover(seq, f, NOT_FILLED)
    if step == MODIFY:
        if seq.get("order") and f["position"]:
            return _filled(seq, f), None
        if (got is None or got[0]["outcome"] == ACCEPTED) and _holds(seq, f):
            return dict(seq, i=seq["i"] + 1), None            # its end said by `ready`, once past the last
        return stopped(seq)
    if step == REDUCE:
        return None, REDUCED if abs(f["position"]) < D(seq["held"]) else NOT_REDUCED
    if step in (UNPROTECT, REMOVE):
        return ready(seq, f)
    if step == REST:
        if kind == "close":
            return dict(seq, step=CLOSE), None                 # the close never waits for its cancel (§6.4)
        if _rest(seq, f):
            tries = seq["tries"] + 1
            return (dict(seq, tries=tries), None) if tries < MAX_CLOSES else (None, NOT_CANCELLED)
        if f["position"]:
            #: FILLED IN PART, NO TARGET TO PLACE (lot 4A): its rest gone, its stop kept — « Cancelled », its record kept
            if not guard(seq):
                return dict(seq, step=UNPROTECT, placed=[], say=CANCELLED), None
            return dict(seq, step=PROTECT), None
        return (dict(seq, step=UNPROTECT, say=CANCELLED, flat=True), None) if leftover(seq, f) else (None, CANCELLED)
    if not f["position"]:
        return (dict(seq, step=UNPROTECT, say=CLOSED), None) if leftover(seq, f) else (None, CLOSED)
    tries = seq["tries"] + 1
    return (dict(seq, tries=tries), None) if tries < MAX_CLOSES else (None, NOT_CLOSED)


def shown(action: dict) -> list:
    """WHAT THE SIGNER COMPARES (`signer.src.js`, `summary`): market, side, price, size, reduce-only and trigger of every
    order, the cancels, the leverage — OUR SERVER'S SUMMARY, given to the page with the preparation (security review
    2026-11-18, I2): a substitution of the action between its preparation and its signature is refused; it is not a
    comparison with figures the page drew from its ticket."""
    t = action["type"]
    row = lambda w: [w["a"], w["b"], w["p"], w["s"], w["r"], (w["t"].get("trigger") or {}).get("triggerPx")]  # noqa: E731
    if t == "order":
        return [t, action["grouping"], [row(w) for w in action["orders"]]]
    if t == "batchModify":
        return [t, [[m["oid"], *row(m["order"])] for m in action["modifies"]]]
    if t == "cancel":
        return [t, [[x["a"], x["o"]] for x in action["cancels"]]]
    if t == "noop":
        return [t]
    return [t, action["asset"], action["leverage"], action["isCross"]]
