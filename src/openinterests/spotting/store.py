"""SPOTTING'S FILES (technical design, « Data schema and migrations »), under the service root, no database:

- `<root>/spotting/events-<YYYY-MM>.jsonl`: each event written once, at detection, read by its id (AD-7); no address;
- `<root>/spotting/markets.json`: each watched market's state (spent levels, funding's last sign, cooldown, last close
  done), replaced atomically; a market no longer watched kept 40 days after its last close;
- `<root>/spotting/runs-<YYYY-MM-DD>.jsonl`: one line per run, its duration, weight, served share, markets unread, late
  sends and drops, which the day's digest reads (AD-19);
- `<root>/spotting/trending.json`, `trending-hours.json`, `scan-runs-<YYYY-MM-DD>.jsonl`: the Home's « Trending » (`scan`);
- `<root>/spotting/ring-hours.json`: the hours its Telegram bar is set on, 15 days (`ring`);
- `<root>/spotting/rings-<YYYY-MM>.jsonl`: each message it wrote for Telegram, once, read by its id; no address;
- `<account>/spotting/log-<YYYY-MM>.jsonl`: every fate of an event for that account, appended under a lock (AD-8);
- `<root>/spotting/opened-since.jsonl`: the first instant an alert's opening was logged, for any account (S5), no address;
- `<account>/spotting/report-<YYYY-MM>.json`: the account's monthly spotting report (S5, `spotting.report`)."""
from __future__ import annotations

import fcntl
import json
import os
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

DIR = "spotting"


def _month(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).strftime("%Y-%m")


def _day(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).strftime("%Y-%m-%d")


def _months(t_ms: int) -> list:
    """The month of `t_ms`, the one before and the one after: an event or a fate looked up near a month's turn (a
    month's last close caught up, its fate logged in the next)."""
    first = datetime.fromtimestamp(t_ms / 1000, timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    after = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return [_month(int(first.timestamp() * 1000) - 1), first.strftime("%Y-%m"), after.strftime("%Y-%m")]


#: A RUN TRIES ITS LOCK AGAIN FOR THIS LONG: the scan of the Home's « Trending » tries it for an instant before each of
#: its reads (`running`), and that instant never turns an alert run away
RETRY_S = 1.0


@contextmanager
def run_lock(root, name: str = "run.lock", *, retry_s: float = RETRY_S):
    """One run at a time: yields False when another holds it."""
    path = Path(root) / DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        until = time.monotonic() + retry_s
        while True:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= until:
                    yield False
                    return
                time.sleep(0.05)
        try:
            yield True
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def running(root) -> bool:
    """Does spotting's hourly run hold its lock now?"""
    with run_lock(root, retry_s=0) as free:
        return not free


def append(path: Path, line: dict) -> None:
    """One JSON line appended under an exclusive lock: two writers never interleave a line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.write(json.dumps(line, sort_keys=True, default=str) + "\n")
            f.flush()
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _lines(path: Path) -> list:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    out = []
    for raw in text.splitlines():
        try:
            out.append(json.loads(raw))
        except ValueError:
            continue
    return out


# -- events, market level ----------------------------------------------------------------------------------------------

def events_path(root, close_ms: int) -> Path:
    return Path(root) / DIR / f"events-{_month(close_ms)}.jsonl"


def write_events(root, events: list) -> list:
    """Each event written once (SP-REQ-60): one already in the store is left as it is. The events written."""
    out = []
    by_file: dict = {}
    for e in events:
        by_file.setdefault(events_path(root, e["close_ms"]), []).append(e)
    for path, got in by_file.items():
        known = {x.get("id") for x in _lines(path)}
        for e in got:
            if e["id"] not in known:
                append(path, e)
                known.add(e["id"])
                out.append(e)
    return out


def events_at(root, close_ms: int) -> list:
    """The events of one close, as written."""
    return [e for e in _lines(events_path(root, close_ms)) if e.get("close_ms") == close_ms]


def events_of(root, coin: str, first_ms: int, last_ms: int) -> list:
    """The events of one market whose close is in [first_ms, last_ms], as written, oldest first (read from each month the
    span meets)."""
    months, t = [], first_ms
    while True:
        if _month(t) not in months:
            months.append(_month(t))
        if t >= last_ms:
            break
        t = min(t + 28 * 86_400_000, last_ms)
    out = []
    for m in months:
        out += [e for e in _lines(Path(root) / DIR / f"events-{m}.jsonl")
                if e.get("coin") == coin and first_ms <= int(e.get("close_ms") or 0) <= last_ms]
    return sorted(out, key=lambda e: int(e["close_ms"]))


def _months_between(first_ms: int, last_ms: int) -> list:
    months, t = [], first_ms
    while True:
        if _month(t) not in months:
            months.append(_month(t))
        if t >= last_ms:
            return months
        t = min(t + 28 * 86_400_000, last_ms)


def events_in(root, first_ms: int, last_ms: int) -> list:
    """Every market's events whose close is in [first_ms, last_ms), as written, oldest first."""
    out = []
    for m in _months_between(first_ms, last_ms):
        out += [e for e in _lines(Path(root) / DIR / f"events-{m}.jsonl")
                if first_ms <= int(e.get("close_ms") or 0) < last_ms]
    return sorted(out, key=lambda e: (int(e["close_ms"]), e.get("id") or ""))


# -- the typical orders' reviews (pre-order review S4, design 2.4.0, AD-88; contract `typical_line`) -------------------

def typical_path(root, close_ms: int) -> Path:
    return Path(root) / DIR / f"typical-{_month(close_ms)}.jsonl"


def write_typical(root, lines: list) -> list:
    """Each typical order's line written once per `(event_id, side)`, in the month of its event's close: one already in
    the file is left as it is (a rerun of the close). The lines written."""
    out = []
    by_file: dict = {}
    for x in lines or ():
        by_file.setdefault(typical_path(root, x["close_ms"]), []).append(x)
    for path, got in by_file.items():
        known = {(x.get("event_id"), x.get("side")) for x in _lines(path)}
        for x in got:
            key = (x["event_id"], x["side"])
            if key not in known:
                append(path, x)
                known.add(key)
                out.append(x)
    return out


def typical_in(root, first_ms: int, last_ms: int) -> list:
    """The typical orders' lines of the events whose close is in [first_ms, last_ms)."""
    out = []
    for m in _months_between(first_ms, last_ms):
        out += [x for x in _lines(Path(root) / DIR / f"typical-{m}.jsonl")
                if first_ms <= int(x.get("close_ms") or 0) < last_ms]
    return out


def event(root, event_id: str, near_ms: int, name: str = "events") -> "dict | None":
    """The event `event_id`, read from the month of `near_ms` and the one before."""
    for m in reversed(_months(near_ms)):
        for e in _lines(Path(root) / DIR / f"{name}-{m}.jsonl"):
            if e.get("id") == event_id:
                return e
    return None


# -- the scan's messages (`ring`), apart from the events: they have no life, no card and no review ---------------------

def write_ring(root, message: dict) -> bool:
    """A message written once by its id: whether it was."""
    if ring(root, message["id"], message["close_ms"]) is not None:
        return False
    append(Path(root) / DIR / f"rings-{_month(message['close_ms'])}.jsonl", message)
    return True


def rings_in(root, first_ms: int, last_ms: int) -> list:
    """The messages whose close is in [first_ms, last_ms), oldest first."""
    out = []
    for m in _months_between(first_ms, last_ms):
        out += [x for x in _lines(Path(root) / DIR / f"rings-{m}.jsonl") if first_ms <= int(x["close_ms"]) < last_ms]
    return sorted(out, key=lambda x: x["close_ms"])


def ring(root, message_id: str, near_ms: int) -> "dict | None":
    return event(root, message_id, near_ms, "rings")


# -- markets' state ----------------------------------------------------------------------------------------------------

def _replace(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc, sort_keys=True, default=str), encoding="utf-8")
    tmp.replace(path)


#: THE ALERTS OF THE OPEN TRADES (framing 114-trade-alerts, `stop_watch`): `{coin: {key, size, entry, planned, fates}}`, the
#: trade open now alone; its planned loss read by the asset's page
TRADE_ALERTS = "trade-alerts.json"


def trade_alerts(account_dir) -> dict:
    """Raises when it is there and not read: never taken for « nothing sent yet »."""
    try:
        doc = json.loads((Path(account_dir) / DIR / TRADE_ALERTS).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(doc, dict):
        raise ValueError(f"{TRADE_ALERTS} unread")
    return doc


def planned_loss(account_dir, coin: str, size, entry) -> "str | None":
    """THE LOSS PLANNED OF THE POSITION OPEN on `coin`, in dollars; None when none was noted, or when the position is not
    the one the watcher last read (its size and entry): an earlier trade's plan never serves the next one."""
    try:
        got = trade_alerts(account_dir).get(coin)
    except (OSError, ValueError):
        return None
    same = isinstance(got, dict) and (got.get("size"), got.get("entry")) == (str(size), str(entry))
    return got.get("planned") if same else None


def markets(root) -> dict:
    try:
        doc = json.loads((Path(root) / DIR / "markets.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def save_markets(root, doc: dict) -> None:
    _replace(Path(root) / DIR / "markets.json", doc)


def replace(root, name: str, doc) -> None:
    _replace(Path(root) / DIR / name, doc)


# -- runs --------------------------------------------------------------------------------------------------------------

def runs_path(root, t_ms: int) -> Path:
    return Path(root) / DIR / f"runs-{_day(t_ms)}.jsonl"


def note_run(root, line: dict) -> None:
    append(runs_path(root, line["t_ms"]), line)


def runs(root, day: str) -> list:
    return _lines(Path(root) / DIR / f"runs-{day}.jsonl")


# -- an account's log --------------------------------------------------------------------------------------------------

def log_path(account_dir, t_ms: int) -> Path:
    return Path(account_dir) / DIR / f"log-{_month(t_ms)}.jsonl"


def log(account_dir, line: dict) -> None:
    """Contract `account_log_line`: `{t_ms, event_id, fate, reason, coin, kind, agrees, msg_id}`."""
    append(log_path(account_dir, line["t_ms"]), line)


def fates(account_dir, event_id: str, near_ms: int) -> list:
    """The fates already logged for `event_id` in this account, oldest first."""
    out = []
    for m in _months(near_ms):
        out += [x for x in _lines(Path(account_dir) / DIR / f"log-{m}.jsonl") if x.get("event_id") == event_id]
    return out


def log_lines(account_dir) -> list:
    """Every line of this account's log, all months, oldest first."""
    out = []
    for p in sorted((Path(account_dir) / DIR).glob("log-*.jsonl")):
        out += [x for x in _lines(p) if isinstance(x, dict) and isinstance(x.get("t_ms"), int)]
    return sorted(out, key=lambda x: x["t_ms"])


@contextmanager
def marking(account_dir):
    """ONE PASS MARKS AN ACCOUNT'S TRADES AT A TIME: the night's and a view's, each in its own process, never log the
    same trade twice (AD-8)."""
    path = Path(account_dir) / DIR / "traded.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def opened_since(root, seen_ms: "int | None" = None) -> "int | None":
    """THE FIRST INSTANT AN `opened` LINE WAS LOGGED, for any account: an alert sent before it could not be seen opened
    (SP-REQ-56). `seen_ms`, an account's own first one, is kept when it is earlier; None: none logged yet."""
    path = Path(root) / DIR / "opened-since.jsonl"
    first = min((x["t_ms"] for x in _lines(path) if isinstance(x, dict) and isinstance(x.get("t_ms"), int)),
                default=None)
    if seen_ms is not None and (first is None or seen_ms < first):
        append(path, {"t_ms": seen_ms})
        return seen_ms
    return first
