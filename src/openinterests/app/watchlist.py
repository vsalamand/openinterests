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


def _read(doc: dict) -> tuple:
    """`(coins, version)` of the list kept in a profile; `([], None)` when there is none."""
    w = doc.get(KEY)
    if not isinstance(w, dict):
        return [], None
    return _clean(w.get("coins") or []), w.get("set_at_ms")


def load(root) -> dict:
    """THE ACCOUNT'S LIST: `{"coins": [...], "v": <version or None>}`; one that no longer reads, empty."""
    from openinterests.account import profile
    try:
        coins, v = _read(profile._doc(root) or {})
    except (ValueError, TypeError, AttributeError):
        coins, v = [], None
    return {"coins": coins, "v": v}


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
    from openinterests.account import profile
    if tf not in TIMEFRAMES:
        raise ValueError("a period: " + ", ".join(TIMEFRAMES))
    with profile.locked(root):
        whole = profile.to_write(root)
        kept = whole.get(KEY) if isinstance(whole.get(KEY), dict) else {"coins": []}
        if kept.get("tf") != tf:
            profile._atomic(profile.profile_path(root), {**whole, KEY: {**kept, "tf": tf}})
    return {**load(root), "tf": period(root)}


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
CHANGES = ("kept", "add", "remove", "off", "on")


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


def change(root, edits, *, by: str, base, at_ms: int) -> dict:
    """THE ONE WRITE FUNCTION OF THE LIST'S MARKETS (AD-8): `edits` (`[{coin, change: add|remove}]`) applied in order to
    the list as kept, under the profile's lock. Refused (`Stale`) when built on a version (`base`) that is not the one
    kept; an edit already as asked changes nothing, and nothing at all is written when none changes; past `MAX`, refused
    (`ValueError`); a profile that is not read, refused (`profile.Unread`): nothing written in each case.

    The profile is written first, then the log (AD-2): before the change's lines, a `kept` line when the account has no
    log yet (`by: user`, the list as kept since its version) or when the log's last version is not the kept one (`by:
    found`: a change left unlogged by a crash or an earlier release, its time the kept version). A log that cannot be
    appended leaves the list as written — the next write finds the gap — never a saved change answered « Not saved »."""
    import logging
    from openinterests.account import profile
    for e in edits:
        if e.get("change") not in ("add", "remove") or not isinstance(e.get("coin"), str) or not e["coin"] \
                or len(e["coin"]) > 40:
            raise ValueError("a market's name")
    with profile.locked(root):
        whole = profile.to_write(root)
        try:
            coins, kept = _read(whole)
        except (ValueError, TypeError, AttributeError):
            coins, kept = [], None
            whole = {**whole, f"{KEY}_unreadable": whole.get(KEY)}
        if kept is not None and base != kept:
            raise Stale("changed elsewhere")
        after, changed = list(coins), []
        for e in edits:
            coin, on = e["coin"], e["change"] == "add"
            if (coin in after) == on:
                continue
            after = [c for c in after if c != coin] + ([coin] if on else [])
            changed.append((coin, e["change"], list(after)))
        if not changed:
            return {"coins": coins, "v": kept}
        if len(after) > MAX:
            raise ValueError(f"{MAX} assets at most")
        #: THE LOG READ BEFORE ANYTHING IS WRITTEN: one that is there and not read refuses, as a profile not read
        logged = _entries(root)
        #: A VERSION ALWAYS NEWER than the one kept, two saves in the same millisecond included
        v = max(int(at_ms), int(kept or 0) + 1)
        #: ITS PERIOD KEPT (the Home's menu, `set_tf`): a star never resets it
        tf = _tf(whole)
        profile._atomic(profile.profile_path(root), {**whole, KEY: {"coins": after, "set_at_ms": v,
                                                                     **({"tf": tf} if tf != DEFAULT_TF else {})}})
        lines = []
        if logged is None:
            lines.append(_kept_line(coins, kept, by="user", at_ms=at_ms))
        elif (logged[-1]["v"] if logged else None) != kept:
            lines.append(_kept_line(coins, kept, by="found", at_ms=at_ms))
        lines += [{"id": f"{v}-{coin}", "t_ms": int(at_ms), "v": v, "change": ch, "by": by, "coin": coin, "coins": now}
                  for coin, ch, now in changed]
        try:
            _append(log_path(root), lines)
        except OSError:
            logging.getLogger(__name__).exception("watchlist log not appended; reconciled at the next write")
    return {"coins": after, "v": v}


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
