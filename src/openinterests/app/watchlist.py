"""THE WATCHLIST (framing 90, lot 2; Vincent, 2026-12-09: « quand j'arrive sur une page asset, je vais pouvoir avoir un
petit bouton étoile […] ce qui permet de la retrouver facilement, directement dans la page home »; mock-ups validated:
« OK, pour moi, c'est bon, je valide les maquettes »).

The assets an account starred, in the order it starred them, kept in its own `profile.json` (`watchlist`, beside
Markets' setting) — so the same list on a phone and a computer, one list per network as every account file. Nothing
else reads it than the Home and the star: no order, card or strategy.

- One writer at a time (`profile.locked`); a change built on a version that is no longer the one kept is refused
  (`columns.Stale`), the list kept returned — never a list overwritten by another page or device.
- A visitor has no list: the routes are an account's own (`request.OWN`, 401 for nobody), its folder the one the request
  names (`files.mine`) — never another account's.
- A list that no longer reads is set aside (`watchlist_unreadable`), never overwritten silently."""
from __future__ import annotations

import json
import os
from pathlib import Path

from openinterests.app.columns import Stale

KEY = "watchlist"
#: AT MOST THIS MANY STARRED ASSETS: a list, not a second Markets
MAX = 100


def _clean(x) -> list:
    """The list as kept: names of markets, each once, `MAX` at most; anything else refused (ValueError)."""
    if not isinstance(x, list) or len(x) > MAX:
        raise ValueError("a list of markets")
    out = []
    for c in x:
        if not isinstance(c, str) or not c or len(c) > 40:
            raise ValueError("a market's name")
        if c not in out:
            out.append(c)
    return out


#: THE AGENT'S MARKETS, APART FROM THE STARRED ONES (story 8.2, AD-1): `watchlist.agent`, `[{coin, criterion, at_ms,
#: reason}]` in the order added; `coins` stays the user's stars. One version (`set_at_ms`) covers both
AGENT = "agent"


def _read(doc: dict) -> tuple:
    """`(starred, the agent's rows, version)` of the list kept in a profile; `([], [], None)` when there is none. An
    agent's row that does not read, or on a starred market, is left out: it never costs the stars."""
    w = doc.get(KEY)
    if not isinstance(w, dict):
        return [], [], None
    starred, picks = _clean(w.get("coins") or []), {}
    for p in w.get(AGENT) if isinstance(w.get(AGENT), list) else ():
        if isinstance(p, dict) and isinstance(p.get("coin"), str) and p["coin"] and p["coin"] not in starred:
            picks.setdefault(p["coin"], p)
    return starred, list(picks.values()), w.get("set_at_ms")


def _whole(starred, picks) -> list:
    """The whole list: the starred markets in the order starred, then the agent's in the order added (AW-REQ-36)."""
    return [*starred, *(p["coin"] for p in picks)]


def _given(starred, picks, v) -> dict:
    """THE LIST AS ITS READERS GET IT: `{coins, v}`, and `agent` (`{coin: {criterion, at_ms, reason}}`) only while the
    agent has a market on it, so that every other account's answers stay as they were, byte for byte."""
    return {"coins": _whole(starred, picks), "v": v,
            **({AGENT: {p["coin"]: {k: p.get(k) for k in ("criterion", "at_ms", "reason")} for p in picks}}
               if picks else {})}


def load(root) -> dict:
    """THE ACCOUNT'S LIST (`_given`): `{"coins": [...], "v": <version or None>}`, starred first, then the agent's,
    named in `agent`; one that no longer reads, empty."""
    from openinterests.account import profile
    try:
        got = _read(profile._doc(root) or {})
    except (ValueError, TypeError, AttributeError):
        got = [], [], None
    return _given(*got)


def load_strict(root) -> dict:
    """THE LIST FOR THE AGENT'S PASS: as `load`, but a profile or a list that does not read raises (`profile.Unread`,
    `ValueError`), never taken for an empty list."""
    from openinterests.account import profile
    return _given(*_read(profile.to_write(root)))


def may_remove(coin: str, listed, protected) -> bool:
    """MAY THE AGENT REMOVE THIS MARKET? The one place that says it (AW-REQ-32; AW-OQ-1 open): on the list and not
    protected. `protected` is today the starred markets, the star being the pin; a separate pin would give its own."""
    return coin in listed and coin not in protected


def period(root) -> str:
    """THE WATCHLIST'S PERIOD AS KEPT (`set_tf`), 24h until chosen or when it no longer reads."""
    from openinterests.account import profile
    try:
        return _tf(profile._doc(root) or {})
    except (ValueError, TypeError, AttributeError, OSError):
        return DEFAULT_TF


#: THE WATCHLIST'S OWN PERIOD (framing 90, lot 4; Vincent, 2026-12-09: « je pense qu'il en faut un pour chacun. Pour
#: Watchlist et un pour Market »): one of Markets' four, kept with the list — 24h until chosen
TIMEFRAMES = ("1h", "4h", "24h", "7d")
DEFAULT_TF = "24h"


def _tf(doc) -> str:
    w = doc.get(KEY) if isinstance(doc, dict) else None
    tf = w.get("tf") if isinstance(w, dict) else None
    return tf if tf in TIMEFRAMES else DEFAULT_TF


def set_tf(root, tf: str) -> dict:
    """THE WATCHLIST'S PERIOD CHOSEN (the Home's menu): written beside the list under the profile's lock, the list and its
    version untouched — a period is no change of the list, a star built on it is never refused for it; a profile that is
    not read, refused (`profile.Unread`), nothing written."""
    if tf not in TIMEFRAMES:
        raise ValueError("a period: " + ", ".join(TIMEFRAMES))
    _beside(root, "tf", tf)
    return {**load(root), "tf": period(root)}


def _beside(root, key: str, value) -> None:
    """One setting kept beside the list (its period, the digest's opening), under the profile's lock, the list and its
    version untouched; a profile that is not read, refused (`profile.Unread`), nothing written."""
    from openinterests.account import profile
    with profile.locked(root):
        whole = profile.to_write(root)
        kept = whole.get(KEY) if isinstance(whole.get(KEY), dict) else {"coins": []}
        if kept.get(key) != value:
            profile._atomic(profile.profile_path(root), {**whole, KEY: {**kept, key: value}})


def seen(root, *, at_ms: int) -> dict:
    """THE DIGEST OPENED (AW-REQ-43): its instant kept beside the list (`seen_ms`), no change of the list, no line."""
    _beside(root, "seen_ms", int(at_ms))
    return load(root)


def star(root, coin: str, on: bool, *, base, at_ms: int) -> dict:
    """`coin` starred (`on`) or not, the rest of the list as kept: refused (`Stale`) when built on a version (`base`) that
    is not the one kept; a star already as asked changes nothing; a profile that is not read, refused (`profile.Unread`), nothing
    written. The list as written — by the one write function (`change`), which logs it."""
    if not isinstance(coin, str) or not coin or len(coin) > 40:
        raise ValueError("a market's name")
    return change(root, [{"coin": coin, "change": "add" if on else "remove"}], by="user", base=base, at_ms=at_ms)


#: EVERY CHANGE OF THE LIST, LOGGED (epic agent-watchlist, story S1; AW-REQ-01 to AW-REQ-04, technical design AD-2, AD-3,
#: AD-8): one append-only file per account, in its own folder, one JSON line per changed market carrying the whole list
#: after it — « on the list at a time » reads one line, never a replay. Written by `change` only, under the profile's
#: lock, after the profile; never rewritten, reordered or deleted by the product.
LOG = ("watchlist", "log.jsonl")
#: `pass`: the agent's daily pass ended (AW-REQ-14), its list and each criterion it skipped, with why
CHANGES = ("kept", "add", "remove", "off", "on", "pass")


def log_path(root) -> Path:
    """`<account>/watchlist/log.jsonl`, the account named now (`files.mine`): never another account's."""
    from openinterests.account.files import mine
    return mine(root).joinpath(*LOG)


def _parsed(raw: bytes):
    """One log line read, or None: a line that does not parse (a torn last line, a crash during an append) is skipped,
    never read as a list."""
    try:
        e = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(e, dict) or e.get("change") not in CHANGES or not isinstance(e.get("t_ms"), int) \
            or not isinstance(e.get("coins"), list) or not all(isinstance(c, str) for c in e["coins"]) \
            or not (e.get("v") is None or isinstance(e.get("v"), int)) \
            or not (e.get("since_ms") is None or isinstance(e.get("since_ms"), int)):
        return None
    return e


def _entries(root):
    """The log's lines that read, in order; None when the account has no log. A log that is there and not read raises
    (`OSError`): never taken for none."""
    try:
        data = log_path(root).read_bytes()
    except FileNotFoundError:
        return None
    return [e for e in (_parsed(x) for x in data.split(b"\n") if x.strip()) if e is not None]


def entries(root) -> list:
    """THE ACCOUNT'S LOG, READ: every line that parses, in order; `[]` without a log."""
    return _entries(root) or []


def _append(path: Path, lines: list) -> None:
    """The lines appended, flushed to disk (`fsync`) before the caller releases the profile's lock; a log that does not
    end with a line break (a torn last line) gets one first, every earlier byte kept."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        size = os.fstat(fd).st_size
        lead = b"\n" if size and os.pread(fd, 1, size - 1) != b"\n" else b""
        os.write(fd, lead + b"".join(json.dumps(x, separators=(",", ":")).encode() + b"\n" for x in lines))
        os.fsync(fd)
    finally:
        os.close(fd)


def _kept_line(coins, kept, *, by, at_ms) -> dict:
    """THE LIST AS KEPT, A LINE (AW-REQ-02): in force since its version time (`since_ms`), none when no list was ever
    kept (then from its own time)."""
    return {"id": str(kept if kept is not None else 0), "t_ms": int(at_ms), "v": kept, "change": "kept", "by": by,
            "coins": list(coins), "since_ms": kept}


def _still(edits, read: dict, now: dict, logged) -> list:
    """THE PASS'S EDITS THAT STILL HOLD (AW-REQ-13): none on a market whose place on the list is not the one read, nor on
    one the user changed since (starred then unstarred: the same place, his change all the same)."""
    def place(doc, coin):
        return "agent" if coin in (doc.get(AGENT) or {}) else "starred" if coin in doc["coins"] else None
    his = {x.get("coin") for x in logged or () if x.get("by") == "user" and x.get("change") in ("add", "remove")
           and (x.get("v") or 0) > (read["v"] or 0)}
    return [e for e in edits if e["coin"] not in his and place(read, e["coin"]) == place(now, e["coin"])]


def change(root, edits, *, by: str, base, at_ms: int, undoes: "str | None" = None, read: "dict | None" = None,
           skipped=None) -> dict:
    """THE ONE WRITE FUNCTION OF THE LIST'S MARKETS (AD-8): `edits` (`[{coin, change: add|remove, place?}]`, `place`: a
    user's add put at that rank of the starred ones, last without it) applied in order to the list as kept, under the
    profile's lock. Refused (`Stale`) when built on a version (`base`) that is not the one kept; an edit already as asked changes nothing, and nothing at all is written when none changes; past `MAX`, refused
    (`ValueError`); a profile that is not read, refused (`profile.Unread`): nothing written in each case.

    A STAR ON THE AGENT'S MARKET KEEPS IT (AW-REQ-34): moved to the end of the starred ones, its reason dropped. `undoes`:
    the line this change undoes, named on its own.

    THE AGENT'S PASS (`by: agent`, story 8.2) has no `base` but the list it decided on (`read`, `load_strict`): its edits
    (each with `criterion` and `reason`) go to the list as kept now, less any that no longer holds (`_still`), on a
    market it may not remove (`may_remove`) or past `MAX`. Its last line, written even when nothing changed, is the
    pass's, with each criterion it `skipped`. A list that does not read is refused, never set aside by it.

    The profile is written first, then the log (AD-2): before the change's lines, a `kept` line when the account has no
    log yet (`by: user`, the list as kept since its version) or when the log's last version is not the kept one (`by:
    found`: a change left unlogged by a crash or an earlier release, its time the kept version). A log that cannot be
    appended leaves the list as written — the next write finds the gap — never a saved change answered « Not saved »."""
    import logging
    from openinterests.account import profile
    agent = by == AGENT
    if agent and read is None:
        raise ValueError("the pass gives the list it read")
    for e in edits:
        if e.get("change") not in ("add", "remove") or not isinstance(e.get("coin"), str) or not e["coin"] \
                or len(e["coin"]) > 40:
            raise ValueError("a market's name")
    with profile.locked(root):
        whole = profile.to_write(root)
        try:
            starred, picks, kept = _read(whole)
        except (ValueError, TypeError, AttributeError):
            if agent:
                raise ValueError("the list kept does not read") from None
            starred, picks, kept = [], [], None
            whole = {**whole, f"{KEY}_unreadable": whole.get(KEY)}
        if kept is not None and base != kept and not agent:
            raise Stale("changed elsewhere")
        coins, changed = _whole(starred, picks), []
        if agent:
            edits = _still(edits, read, _given(starred, picks, kept), _entries(root))
        for e in edits:
            coin, on, listed = e["coin"], e["change"] == "add", _whole(starred, picks)
            #: ALREADY AS ASKED — a user's add of the agent's market is none: it keeps it
            if coin in (listed if agent else starred) if on else coin not in listed:
                continue
            if agent and (len(listed) >= MAX if on else not may_remove(coin, listed, starred)):
                continue
            starred, picks = [c for c in starred if c != coin], [p for p in picks if p["coin"] != coin]
            if on and agent:
                picks.append({"coin": coin, "criterion": e["criterion"], "at_ms": int(at_ms), "reason": e["reason"]})
            elif on:
                starred.insert(e.get("place", len(starred)), coin)
            changed.append((e, _whole(starred, picks)))
        if not changed and not agent:
            return _given(starred, picks, kept)
        if len(_whole(starred, picks)) > MAX and not agent:
            raise ValueError(f"{MAX} assets at most")
        #: THE LOG READ BEFORE ANYTHING IS WRITTEN: one that is there and not read refuses, as a profile not read
        logged = _entries(root)
        v = kept
        if changed:
            #: A VERSION ALWAYS NEWER than the one kept, two saves in the same millisecond included
            v = max(int(at_ms), int(kept or 0) + 1)
            #: ITS PERIOD KEPT (the Home's menu, `set_tf`), AND WHATEVER ELSE IS KEPT BESIDE THE LIST (the digest's
            #: opening, a later release's key): a change never resets it
            tf, was = _tf(whole), whole.get(KEY) if isinstance(whole.get(KEY), dict) else {}
            beside = {k: x for k, x in was.items() if k not in ("coins", "set_at_ms", "tf", AGENT)}
            profile._atomic(profile.profile_path(root), {**whole, KEY: {
                "coins": starred, "set_at_ms": v, **({"tf": tf} if tf != DEFAULT_TF else {}),
                **({AGENT: picks} if picks else {}), **beside}})
        lines = []
        if logged is None:
            lines.append(_kept_line(coins, kept, by="user", at_ms=at_ms))
        elif (logged[-1]["v"] if logged else None) != kept:
            lines.append(_kept_line(coins, kept, by="found", at_ms=at_ms))
        lines += [{"id": f"{v}-{e['coin']}", "t_ms": int(at_ms), "v": v, "change": e["change"], "by": by,
                   "coin": e["coin"], "coins": now, **({"undoes": undoes} if undoes else {}),
                   **({"criterion": e["criterion"], "reason": e["reason"]} if agent else {})} for e, now in changed]
        if agent:
            lines.append({"id": f"pass-{int(at_ms)}", "t_ms": int(at_ms), "v": v, "change": "pass", "by": by,
                          "coins": _whole(starred, picks), "skipped": list(skipped or ())})
        try:
            _append(log_path(root), lines)
        except OSError:
            logging.getLogger(__name__).exception("watchlist log not appended; reconciled at the next write")
    return _given(starred, picks, v)


#: THE DIGEST'S DAYS (AW-REQ-42, AW-REQ-48): the log keeps the older lines, nothing shows them
DIGEST_MS = 7 * 86_400_000


def undoable(entries, kept: dict) -> set:
    """THE LINES THAT CAN BE UNDONE, their ids, PURE (AW-REQ-46): an add or a removal that is the last change of its
    market (undone, starred since or changed again: no), is no undo itself, and whose undo would change something: an
    add's market still the agent's, a removal's still off the list."""
    last = {e["coin"]: e for e in entries if e.get("change") in ("add", "remove") and e.get("coin")}
    return {e["id"] for c, e in last.items() if e.get("id") and not e.get("undoes")
            and (c in (kept.get(AGENT) or {}) if e["change"] == "add" else c not in kept["coins"])}


def _former_place(lines: list, line: dict, kept: dict) -> "int | None":
    """WHERE A MARKET THE USER REMOVED STOOD, PURE (AW-REQ-45): its rank among the starred ones, right after the nearest
    market before it then that is still his, first when none is. None (last) for the agent's removal, or a list before
    it that is not known."""
    at_ = lines.index(line)
    before = lines[at_ - 1]["coins"] if at_ else []
    if line.get("by") != "user" or line["coin"] not in before:
        return None
    starred = [c for c in kept["coins"] if c not in (kept.get(AGENT) or {})]
    ahead = [c for c in before[:before.index(line["coin"])] if c in starred]
    return starred.index(ahead[-1]) + 1 if ahead else 0


def undo(root, line_id: str, *, base, at_ms: int, listed=lambda coin: True) -> dict:
    """ONE CHANGE UNDONE (AW-REQ-44, AW-REQ-45): an add's market taken out, a removal's put back starred (the user's
    own removal where it stood, `_former_place`; the agent's, last), the new line naming the one it undoes. Built on an
    older version, refused (`Stale`) as the star; a line that cannot be undone changes nothing; one the log does not hold, or a removal of a market no longer `listed`, `ValueError`."""
    lines, kept = entries(root), load(root)
    if kept["v"] is not None and base != kept["v"]:
        raise Stale("changed elsewhere")
    e = next((x for x in lines if x.get("id") == line_id and x.get("change") in ("add", "remove")), None)
    if e is None:
        raise ValueError("Unknown change")
    if line_id not in undoable(lines, kept):
        return kept
    if e["change"] == "remove" and not listed(e["coin"]):
        raise ValueError("Unknown market")
    edit = {"coin": e["coin"], "change": "remove" if e["change"] == "add" else "add"}
    place = _former_place(lines, e, kept) if e["change"] == "remove" else None
    return change(root, [{**edit, **({} if place is None else {"place": place})}], by="user", base=base, at_ms=at_ms,
                  undoes=line_id)


def _results_now(root) -> dict:
    """`{coin: reason}`, each market's closed trades as the account's history record holds them now, in the pass's own
    terms (`watchlist_pass.reason`); `{}` when the record is not read."""
    from openinterests.account import insights
    from openinterests.app import watchlist_pass, your_trades
    from openinterests.execution import network
    rows = your_trades.trades(insights.record(root, network.current()))
    return {c: watchlist_pass.reason(g) for c, g in watchlist_pass.results(rows).items()} if isinstance(rows, list) else {}


def digest(root, now_ms: int) -> dict:
    """WHAT THE AGENT DID, FOR THE HOME'S PART (AD-10): `{agent: {coin: {criterion, reason}}, digest: [line, newest
    first], unseen}`; `{}` for an account whose list the agent never kept, its answers left as they were.

    A line for each add and removal of the last 7 days, the user's own too; a keep and an undo have none (the line they
    concern loses its « Undo »); `undone: true` on a line another one undoes, said by the log, never inferred. `unseen`:
    the agent's among them made since the digest was last opened (`seen_ms`).

    A MARKET'S `reason` IS ITS RESULT NOW, off the history record (negative too), none when the record is not read; a
    line's stays the figures of its day."""
    from openinterests.account import profile
    lines, kept = entries(root), load(root)
    if not kept.get(AGENT) and not any(e.get("by") == AGENT for e in lines):
        return {}
    can, out, before = undoable(lines, kept), [], []
    undone = {e["undoes"] for e in lines if e.get("undoes")}
    for e in lines:
        keep, before = e["change"] == "add" and e.get("coin") in before, e["coins"]
        if e["change"] in ("add", "remove") and not keep and not e.get("undoes") and now_ms - e["t_ms"] < DIGEST_MS:
            out.append({**{k: e[k] for k in ("id", "t_ms", "coin", "change", "by", "criterion", "reason") if k in e},
                        "undo": e.get("id") in can, **({"undone": True} if e.get("id") in undone else {})})
    was = (profile._doc(root).get(KEY) or {}).get("seen_ms")
    since = was if isinstance(was, int) else 0
    now = _results_now(root) if kept.get(AGENT) else {}
    return {AGENT: {c: {"criterion": p["criterion"], "reason": now.get(c)} for c, p in (kept.get(AGENT) or {}).items()},
            "digest": sorted(out, key=lambda x: -x["t_ms"]),
            "unseen": sum(1 for x in out if x.get("by") == AGENT and x["t_ms"] > since)}


def at(entries, kept, t_ms: int):
    """« ON THE LIST AT `t_ms` », PURE (AD-3): the `coins` of the last line in force then — a `kept` line from its version
    time (`since_ms`; from its own time without one), any other from its own time (`t_ms`). The kept list (`{coins, v}`,
    `load`) stands from its version when it is newer than the log's last line. None before the first line in force:
    unknown, never « off the list »."""
    lines = list(entries)
    last = lines[-1].get("v") if lines else None
    if kept and kept.get("v") is not None and (last is None or kept["v"] > last):
        lines.append({"change": "kept", "coins": list(kept.get("coins") or []), "since_ms": kept["v"],
                      "t_ms": kept["v"]})
    now = None
    for e in lines:
        start = e.get("since_ms") if e.get("change") == "kept" and e.get("since_ms") is not None else e.get("t_ms")
        if start is not None and start <= t_ms:
            now = e["coins"]
    return None if now is None else list(now)


def on_list(root, coin: str, t_ms: int):
    """WAS `coin` ON THE ACCOUNT'S LIST AT `t_ms`: True, False, or None when unknown (AW-REQ-04) — read only, from the log
    and the list as kept; nothing written."""
    got = at(entries(root), load(root), t_ms)
    return None if got is None else coin in got
