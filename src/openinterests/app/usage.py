"""USAGE COUNTED PER ACCOUNT (framing 93-markets-levels, lot 5; Vincent, 2026-12-14: « je suis d'accord avec les
recommandations que tu proposes. Tu peux les suivre pour compter l'usage réel dans le produit » ; « il faudra avoir une
sorte de page d'analytics qui permettrait ensuite, au-delà de mon impression, de voir vraiment ce que j'ai utilisé ou
pas »). Decided: the themes opened and the Levels rows opened to their asset, per account.

Kept in the account's own folder (`files.mine`), `usage.json`: `{"days": {"2026-12-14": {"theme|levels|markets": 3,
"level|day|home": 1}}}` — counts per UTC day, no market, no address, no time of day; `KEEP_DAYS` days at most.

- An account's own: the route answers a signed-in account only (`request.OWN`), on its own folder; a visitor counts
  nothing.
- One writer at a time (`flock` beside the file); a file that no longer reads is set aside (`usage.json.unread-<ms>`),
  never overwritten silently.
- Only the events named here; anything else refused (ValueError), never written.

A CARD OF THE HOME'S TRENDING OPENED (framing 109-spotting) is kept with its market and its time, to know which spotted
market he looked at: `trending-opens.jsonl` in the same folder, one line `{"at_ms", "coin"}` added per opening (`opened`), by
the same route, a signed-in account's own; at `OPENS_MAX` bytes nothing more is written.

THE GREEN DOT ON « PORTFOLIO » (epic history report, S5: HR-REQ-100 to HR-REQ-104, HR-REQ-112; Vincent, 2026-12-16:
« ok je valide les cinq recommandations », the third), decided here by the server at each page's read (`dot`): its
state, `history-dot.json` beside `usage.json` — `{"first_ms", "portfolio": "first" | "month" | null, "recap":
"m-YYYY-MM" | null, "recap_new"}` —, and its counts in `usage.json` under `dot|first|raised`, `dot|month|raised`,
`dot|first|cleared`, `dot|month|cleared` (a clear carries the cause of the dot it cleared), written under the same
lock. Only the server raises and clears them: `key` and `/api/usage` refuse them."""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path

FILE = "usage.json"
OPENS = "trending-opens.jsonl"
#: YEARS OF OPENINGS, some forty bytes each
OPENS_MAX = 2_000_000
COIN = re.compile(r"(?:[a-z0-9]{1,8}:)?[A-Za-z0-9_-]{1,24}")
LOCK = "usage.json.lock"
#: A YEAR AND A MONTH OF DAYS: enough to compare a theme's use before and after a change
KEEP_DAYS = 400
#: WHERE A THEME OR A LEVELS ROW WAS OPENED: Markets' own tabs and columns, the Home's cards
WHERE = ("markets", "home")


def events() -> dict:
    """{what: its values}: a theme of Markets (`columns.VIEWS`) opened, a Levels column's row (`columns.LEVEL_GROUPS`)
    opened to its asset."""
    from openinterests.app import columns
    return {"theme": tuple(v for v, _ in columns.VIEWS), "level": tuple(columns.LEVEL_GROUPS)}


def key(what, v, where) -> str:
    """The event's key, « theme|levels|markets »; ValueError for anything not named in `events` and `WHERE`."""
    if not isinstance(what, str) or what not in events() or v not in events()[what] or where not in WHERE:
        raise ValueError("unknown event")
    return f"{what}|{v}|{where}"


def _path(root) -> Path:
    from openinterests.account.files import mine
    return mine(root) / FILE


@contextmanager
def _locked(root):
    from openinterests.account.files import mine
    lock = mine(root) / LOCK
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _read(path: Path) -> dict:
    """`{day: {key: n}}` as kept; ValueError when the file no longer reads as one."""
    doc = json.loads(path.read_text())
    days = doc.get("days") if isinstance(doc, dict) else None
    if not isinstance(days, dict) or not all(isinstance(d, dict) and all(isinstance(n, int) for n in d.values())
                                             for d in days.values()):
        raise ValueError("not a usage file")
    return days


def load(root) -> dict:
    """THE ACCOUNT'S COUNTS: `{day: {key: n}}`, empty without a file or when it no longer reads."""
    try:
        return _read(_path(root))
    except (OSError, ValueError):
        return {}


def _bump(root, keys, *, at_ms: int) -> dict:
    """THE KEYS COUNTED ONCE EACH on `at_ms`'s UTC day, the lock held by the caller; the day's counts returned."""
    day = dt.datetime.fromtimestamp(int(at_ms) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    path = _path(root)
    try:
        days = _read(path)
    except FileNotFoundError:
        days = {}
    except ValueError:
        #: A FILE THAT NO LONGER READS IS SET ASIDE, never overwritten; a read that fails for another cause (too many
        #: files open, a permission) raises, the file kept as it is (adverse review of 5efcd6ef)
        os.replace(path, path.with_name(f"{FILE}.unread-{int(at_ms)}"))
        days = {}
    today = days.setdefault(day, {})
    for k in keys:
        today[k] = today.get(k, 0) + 1
    days = {d: days[d] for d in sorted(days)[-KEEP_DAYS:]}
    tmp = path.with_name(FILE + ".tmp")
    tmp.write_text(json.dumps({"days": days}, separators=(",", ":")) + "\n")
    os.replace(tmp, path)
    return dict(days[day])


def count(root, what, v, where, *, at_ms: int) -> dict:
    """ONE EVENT COUNTED on its UTC day in the account's file; the day's counts returned. ValueError for an event not
    named; OSError when it cannot be written. A card of Trending opened is a line of its own (`opened`)."""
    if what == "trending" and where == "home":
        return opened(root, v, at_ms=at_ms)
    k = key(what, v, where)
    with _locked(root):
        return _bump(root, (k,), at_ms=at_ms)


def opened(root, coin, *, at_ms: int) -> dict:
    """ONE CARD OF TRENDING OPENED, its market and its time added at the end of the account's file; the line returned."""
    if not isinstance(coin, str) or not COIN.fullmatch(coin):
        raise ValueError("unknown event")
    line, path = {"at_ms": int(at_ms), "coin": coin}, _path(root).with_name(OPENS)
    with _locked(root):
        with path.open("a") as f:
            if f.tell() < OPENS_MAX:
                f.write(json.dumps(line, separators=(",", ":")) + "\n")
    return line


# -- the green dot on « Portfolio » (history report, S5) -------------------------------------------------------------
DOT_FILE = "history-dot.json"
#: WHAT A PAGE SAYS IT SAW: the Portfolio tab opened (HR-REQ-102), « Last month » opened (HR-REQ-112)
SEEN = ("portfolio", "month")


def _dot_state(root, at_ms: int) -> dict:
    """THE ACCOUNT'S DOT STATE as kept, the lock held; none yet, `{}`. A file that no longer reads is set aside
    (`history-dot.json.unread-<ms>`), never overwritten; a read failing for another cause raises (OSError)."""
    path = _path(root).with_name(DOT_FILE)
    try:
        got = json.loads(path.read_text())
        if not isinstance(got, dict) or not isinstance(got.get("first_ms"), int) \
                or got.get("portfolio") not in (None, "first", "month") \
                or not isinstance(got.get("recap"), (str, type(None))) or not isinstance(got.get("recap_new"), bool):
            raise ValueError("not a dot state")
        return got
    except FileNotFoundError:
        return {}
    except ValueError:
        os.replace(path, path.with_name(f"{DOT_FILE}.unread-{int(at_ms)}"))
        return {}


def dot(root, rec, *, now_ms: int, seen=None) -> dict:
    """THE DOTS SHOWN NOW for the account named, from its history record (`insights.record`): `{"portfolio": bool,
    "month": bool}`. First the dots the record raises (`your_trades.raises`: the first complete read holding a trade,
    each new monthly recap), each counted with its cause; then what the page says it saw — `portfolio` clears the dot
    on « Portfolio » and counts the clear with the cause of the dot it cleared, `month` the dot beside « Last month »
    —, only a dot shown being cleared. Shown only while the record holds trades (HR-REQ-78, HR-REQ-80); `month` only
    while its recap is the last full month's. The state written only when it changes. ValueError for a `seen` not
    named; OSError when it cannot be written."""
    from openinterests.app import your_trades as Y
    if seen is not None and seen not in SEEN:
        raise ValueError("unknown event")
    ts = Y.trades(rec)
    on = isinstance(ts, list) and bool(ts)
    month = Y.month_id(Y.month_of(now_ms))
    with _locked(root):
        state = _dot_state(root, now_ms)
        before = dict(state)
        #: ONLY A DOT UP BEFORE THIS READ IS CLEARED (independent review of d4bc7153): one raised by this very read was
        #: never drawn — its clear would count a visit the dot did not bring
        was = {"portfolio": on and bool(state.get("portfolio")),
               "month": on and bool(state.get("recap_new")) and state.get("recap") == month}
        counted = [f"dot|{c}|raised" for c in Y.raises(rec, state, now_ms)]
        shown = {"portfolio": on and bool(state.get("portfolio")),
                 "month": on and bool(state.get("recap_new")) and state.get("recap") == month}
        if seen == "portfolio" and shown["portfolio"] and was["portfolio"]:
            counted.append(f"dot|{before['portfolio']}|cleared")       # the cause of the dot drawn
            state["portfolio"], shown["portfolio"] = None, False
        if seen == "month" and shown["month"] and was["month"]:
            state["recap_new"] = shown["month"] = False
        if state != before:
            #: THE STATE AND ITS COUNTS TOGETHER: the state written aside first, put in place only once its counts are
            #: — a count that fails leaves the state as it was, the dot raised and counted at the next read
            path = _path(root).with_name(DOT_FILE)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(DOT_FILE + ".tmp")
            tmp.write_text(json.dumps(state, separators=(",", ":")) + "\n")
            if counted:
                _bump(root, counted, at_ms=now_ms)
            os.replace(tmp, path)
    return shown
