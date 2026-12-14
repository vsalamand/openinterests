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
- Only the events named here; anything else refused (ValueError), never written."""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
from contextlib import contextmanager
from pathlib import Path

FILE = "usage.json"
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


def count(root, what, v, where, *, at_ms: int) -> dict:
    """ONE EVENT COUNTED on its UTC day in the account's file; the day's counts returned. ValueError for an event not
    named; OSError when it cannot be written."""
    k = key(what, v, where)
    day = dt.datetime.fromtimestamp(int(at_ms) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
    path = _path(root)
    with _locked(root):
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
        today[k] = today.get(k, 0) + 1
        days = {d: days[d] for d in sorted(days)[-KEEP_DAYS:]}
        tmp = path.with_name(FILE + ".tmp")
        tmp.write_text(json.dumps({"days": days}, separators=(",", ":")) + "\n")
        os.replace(tmp, path)
    return dict(days[day])
