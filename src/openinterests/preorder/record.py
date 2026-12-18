"""THE REVIEW'S RECORD (epic-pre-order-review, technical design 2.0.0, S1.4: AD-40 to AD-43; contract `trace_line` and
`outcome`): one JSON line per event in `<account folder>/preorder/reviews-<YYYY-MM>.jsonl`, appended under an exclusive
lock (`spotting.store.append`), each account's in its own network folder (PO-REQ-63).

- DRAWN: a review computed for the ticket as typed, written when the ticket's fields, the facts fired or the rows shown
  change; every fact computed, fired or not, the rows shown, those dropped with their step, the catalogue version, the
  horizon, the loss at the worst fill, the alert the page came from (PO-REQ-09, 58, 61, 86, 107).
- HELD: the drawn state still shown three seconds later, a settled state (PO-REQ-58), with the session it belongs to.
- OUTCOME: a ticket session that showed a flag, ended: sent, changed (then sent) or abandoned (PO-REQ-60, 62), with the
  sent entry's cloid, what S3's `coach.join` reads (coach spine AD-58).

A SESSION opens at the first settled state with a flag; its key is `<coin>@<t_ms of that drawn line>`, the original
order. It ends at the first entry the app journaled on that market within 60 minutes of its last settled state, or 60
minutes after that state with none (PRD « Measure »). THE STATE AT THE PRESS is the last drawn line before the
journaled entry's instant (PO-REQ-59): nothing on the press path writes (AD-42, AD-43).

`outcomes`, `said_today` and the session's rules are pure; `Tail` reads the month's lines once, then only what was
appended since."""
from __future__ import annotations

import json
import threading
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

DIR = "preorder"
#: THE LINES' SCHEMA (contract `trace_line`, v: 1)
V = 1
DRAWN, HELD, OUTCOME = "drawn", "held", "outcome"
SENT, CHANGED, ABANDONED, OPEN = "sent", "changed", "abandoned", "open"
#: A SESSION ENDS 60 MINUTES AFTER ITS LAST SETTLED STATE WITHOUT AN ENTRY (PO-REQ-60)
SESSION_MS = 60 * 60_000
#: THE ROWS THAT ARE A FLAG (a status row, white, is none)
FLAGS = ("red", "amber")
DAY_MS = 86_400_000
#: WHAT THE ROUTE READS BACK OF THE RECORD AT A REQUEST: two days, the day's sends and any session still under way;
#: an older session's outcome is the night's (S3)
LOOKBACK_MS = 2 * DAY_MS


def path_of(folder, t_ms: int) -> Path:
    """The month's file of the account's folder (`history.folder`), by the line's UTC month."""
    return Path(folder) / DIR / f"reviews-{time.strftime('%Y-%m', time.gmtime(int(t_ms) // 1000))}.jsonl"


def append(folder, line: dict) -> None:
    from openinterests.spotting import store
    store.append(path_of(folder, line["t_ms"]), line)


def flagged(shown) -> bool:
    return any(r.get("colour") in FLAGS for r in shown or ())


def fired_ids(facts) -> list:
    return sorted(f["id"] for f in facts or () if f.get("fired"))


# -- what is kept in memory of a line ----------------------------------------------------------------------------------

def light(line: dict) -> "dict | None":
    """A LINE AS THE ROUTE READS IT BACK: everything but the facts' values and figures, which only S3 reads; `fired` the
    ids of the facts that fired."""
    if not isinstance(line, dict) or line.get("kind") not in (DRAWN, HELD, OUTCOME):
        return None
    try:
        out = {"kind": line["kind"], "t_ms": int(line["t_ms"]), "coin": line.get("coin"),
               "session": line.get("session"), "hash": line.get("hash")}
    except (KeyError, TypeError, ValueError):
        return None
    if line["kind"] == DRAWN:
        out.update(ticket=dict(line.get("ticket") or {}), shown=list(line.get("shown") or ()),
                   fired=fired_ids(line.get("facts")), alert_id=line.get("alert_id"))
    elif line["kind"] == OUTCOME:
        out.update(original_t_ms=line.get("original_t_ms"), outcome=line.get("outcome"), entry=line.get("entry"))
    return out


class Tail:
    """EACH MONTH'S FILE READ ONCE, THEN ONLY WHAT WAS APPENDED SINCE: the light lines by path. One for the service, every
    account's paths apart; a file shorter than read (replaced) is read again whole."""

    def __init__(self):
        self._files: dict = {}
        self._lock = threading.Lock()

    def _read(self, path: Path) -> list:
        with self._lock:
            offset, kept = self._files.get(path, (0, []))
        try:
            size = path.stat().st_size
        except FileNotFoundError:
            return []
        if size < offset:
            offset, kept = 0, []
        if size > offset:
            with path.open("rb") as f:
                f.seek(offset)
                chunk = f.read(size - offset)
            #: ONLY WHOLE LINES: a line being appended is read at the next request
            end = chunk.rfind(b"\n") + 1
            new = []
            for raw in chunk[:end].splitlines():
                try:
                    got = light(json.loads(raw))
                except ValueError:
                    continue
                if got is not None:
                    new.append(got)
            kept, offset = kept + new, offset + end
            with self._lock:
                self._files[path] = (offset, kept)
        return kept

    def lines(self, folder, since_ms: int, now_ms: int) -> list:
        """The light lines of the account's folder from `since_ms` to `now_ms`, in their order; the months between."""
        paths, t = [], int(since_ms)
        while True:
            p = path_of(folder, t)
            if p not in paths:
                paths.append(p)
            if t >= now_ms:
                break
            t = min(t + DAY_MS, int(now_ms))
        out = [x for p in paths for x in self._read(p) if int(since_ms) <= x["t_ms"] <= int(now_ms)]
        self._forget(paths)
        return sorted(out, key=lambda x: x["t_ms"])

    def _forget(self, keep: list) -> None:
        """Months older than those just read, for the same folder, dropped from memory."""
        folders = {p.parent for p in keep}
        with self._lock:
            for p in [p for p in self._files if p.parent in folders and p not in keep and p.name < min(
                    k.name for k in keep)]:
                self._files.pop(p, None)


# -- the sessions, their outcomes, what was already said --------------------------------------------------------------

def _d(x) -> "Decimal | None":
    if x is None or x == "":
        return None
    try:
        return Decimal(str(x))
    except (InvalidOperation, ValueError):
        return None


def _entries(journaled, coin: str) -> list:
    """The entries the app journaled on `coin` (`orders.state.State.journaled`'s, as `[{coin, at, long, cloid, ...}]`),
    by their instant."""
    rows = journaled.values() if isinstance(journaled, dict) else (journaled or ())
    return sorted((e for e in rows if isinstance(e, dict) and e.get("coin") == coin and e.get("at") is not None),
                  key=lambda e: int(e["at"]))


def same_order(original: dict, sent: dict) -> bool:
    """THE ORDER SENT EQUALS THE ORIGINAL (PRD « Measure »): side, type, Limit price, stop, target and size — two
    tickets as the record keeps them. What a Market's book moves is never compared: its price, its mark of the instant;
    its size when the Profile's risk sized it on both (the same order at another price; reviews of d15c1a82)."""
    if original.get("side") != sent.get("side") or original.get("type") != sent.get("type"):
        return False
    if original.get("type") == "limit" and _d(original.get("entry")) != _d(sent.get("entry")):
        return False
    if bool(original.get("size_typed")) != bool(sent.get("size_typed")):
        return False
    sized = original.get("type") == "market" and not original.get("size_typed")
    #: THE RISK AND THE LEVERAGE CHOSEN FOR THE TRADE are typed: a change of either is one (reviews of 2e912f64)
    keys = ("stop", "target", "risk_typed", "leverage_typed") + (() if sized else ("size",))
    return all(_d(original.get(k)) == _d(sent.get(k)) for k in keys)


def press_state(drawn: list, entry: dict) -> "dict | None":
    """THE STATE AT THE PRESS OF A JOURNALED ENTRY (PO-REQ-59): the last drawn line on its market before its instant,
    on its side — the ticket as sent. The journal's own line is not: the relay rewrites it after the send (a target
    set, a stop removed, a limit modified: `state.put`'s `opened`; reviews of 1de0a541). Another side's: none."""
    at, side = int(entry["at"]), "long" if entry.get("long") else "short"
    press = next((x for x in reversed(drawn) if x["t_ms"] <= at), None)
    if press is None or (press.get("ticket") or {}).get("side") != side:
        return None
    return press


def sessions(lines) -> dict:
    """`{key: {coin, original_t_ms, settled: [t_ms], original: drawn line | None, outcome: line | None}}` in their
    order: each session the lines name, its settled states, its original order's drawn line and its outcome written."""
    out: dict = {}
    drawn = {(x["coin"], x["t_ms"]): x for x in lines if x["kind"] == DRAWN}
    for x in lines:
        key = x.get("session")
        if not key:
            continue
        coin, _, t = str(key).rpartition("@")
        try:
            t = int(t)
        except ValueError:
            continue
        s = out.setdefault(key, {"coin": coin, "original_t_ms": t, "settled": [t], "original": drawn.get((coin, t)),
                                 "outcome": None})
        if x["kind"] == HELD and x["t_ms"] not in s["settled"]:
            s["settled"].append(x["t_ms"])
        elif x["kind"] == OUTCOME:
            s["outcome"] = x
    return out


def outcome_of(s: dict, journaled, now_ms: int, drawn: "list | None" = None) -> dict:
    """ONE SESSION'S OUTCOME: the first entry on its market after its original within 60 minutes of the settled state
    before it, sent when the state at its press is the original order and the journal's type (`gtc`, written at the
    send, never rewritten) is its type, else changed (no press state on its side: changed); none, and 60 minutes past
    its last settled state, abandoned; else still open. `drawn`: the market's drawn lines, the press states. The limit,
    accepted: a stop or a size changed and pressed before its own review was recorded (in flight, pending, failed) is
    read at the last state recorded, the one before the change."""
    settled = sorted(s["settled"])
    original = (s.get("original") or {}).get("ticket") or {}
    for e in _entries(journaled, s["coin"]):
        at = int(e["at"])
        if at <= s["original_t_ms"]:
            continue
        before = [t for t in settled if t <= at]
        if before and at - before[-1] <= SESSION_MS:
            press = press_state(drawn or [], e)
            ticket = (press or {}).get("ticket") or {}
            sent = (press is not None and same_order(original, ticket)
                    and bool(e.get("gtc")) == (ticket.get("type") == "limit"))
            return {"outcome": SENT if sent else CHANGED, "entry": {"cloid": e.get("cloid"), "at": at}}
        break
    if int(now_ms) - settled[-1] > SESSION_MS:
        return {"outcome": ABANDONED, "entry": None}
    return {"outcome": OPEN, "entry": None}


def outcomes(lines, journaled, now_ms: int) -> list:
    """EVERY SESSION'S OUTCOME NOT WRITTEN YET (contract `outcome`, pure, AD-42): `[{session, original_t_ms, outcome:
    sent|changed|abandoned|open, entry: {cloid, at} | None, alert_id}]`. `journaled` None — the account's journal not
    read —: none, never « abandoned » for want of a read."""
    if journaled is None:
        return []
    out = []
    for key, s in sessions(lines).items():
        if s["outcome"] is not None:
            continue
        got = outcome_of(s, journaled, now_ms, _drawn(lines, s["coin"]))
        out.append({"session": key, "original_t_ms": s["original_t_ms"], **got,
                    "alert_id": (s.get("original") or {}).get("alert_id")})
    return out


def open_session(lines, coin: str, journaled, now_ms: int) -> "str | None":
    """The session under way on `coin`, if any: its last one, with no outcome and still open. The journal not read
    (None): none — whether an entry ended it is unknown, and a state is never joined to a session that may be over."""
    if journaled is None:
        return None
    for key, s in reversed(list(sessions(lines).items())):
        if s["coin"] != coin:
            continue
        if s["outcome"] is not None:
            return None
        got = outcome_of(s, journaled, now_ms)
        return key if got["outcome"] == OPEN else None
    return None


def _drawn(lines, coin: str) -> list:
    return [x for x in lines if x["kind"] == DRAWN and x["coin"] == coin]


def last_drawn(lines, coin: str) -> "dict | None":
    return next((x for x in reversed(lines) if x["kind"] == DRAWN and x["coin"] == coin), None)


def held_already(lines, coin: str, drawn: dict) -> bool:
    """A held line already written for this drawn state."""
    return any(x["kind"] == HELD and x["coin"] == coin and x["t_ms"] >= drawn["t_ms"] and x.get("hash") == drawn["hash"]
               for x in lines)


def said_today(lines, coin: str, journaled, now_ms: int) -> "list | None":
    """THE FLAG ROWS ALREADY SAID TODAY ON `coin` (`select`'s `said`, PO-REQ-111): the rows of the state at the press of
    each entry the app journaled on that market since 00:00 UTC (`press_state`, PO-REQ-59: the one the user read as he
    sent, on its side, drawn today — a state of yesterday was not said today), each with its order's side. `journaled` None: None —
    the journal not read is nothing said, every row shown."""
    if journaled is None:
        return None
    day = int(now_ms) // DAY_MS * DAY_MS
    drawn = _drawn(lines, coin)
    out = []
    for e in _entries(journaled, coin):
        if int(e["at"]) < day:
            continue
        press = press_state(drawn, e)
        if press is None or press["t_ms"] < day:
            continue
        side = (press.get("ticket") or {}).get("side")
        for r in press.get("shown") or ():
            if r.get("colour") in FLAGS:
                out.append({"id": r["id"], "horizon": r.get("horizon"), "side": side, "levels": list(r.get("levels") or ()),
                            "left": r.get("left"), "right": r.get("right")})
    return out
