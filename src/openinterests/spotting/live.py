"""THE LIVE EVENTS AND THE CHECKED ACCOUNTS (epic-spotting-notifications, story 7.6; technical design AD-1, AD-7, AD-21;
contract `live_events`, `checked_accounts`):

- `<root>/spotting/live.json`, `{close_ms, coins: {coin: {id, kind, close_ms}}, judged: [coin]}`: written by each hourly
  run by atomic replace, the close it judged and, for each checked coin whose candles it read, the latest event alive at
  that close (`detect.alive`) among the events of the last 24 hours. Ids and the three fields a mark draws only, never a
  copy of the record (AD-7); market-level, no address. `judged`: the coins whose events were all judged at that close, so
  that no entry means no event; a coin absent from both is unknown.
- `live(root, now_ms)`: its one reader, the file kept in memory while its modification time and size hold; nothing when
  its close is older than the last close but one (a run missed), an entry dropped at its close plus 24 hours.
- `checked(root, address)`: whose watchlist the run reads, and so whose Home carries a mark (SP-REQ-75): until S4, the
  account spotting follows alone (`limits.followed`, as the run and the counters job write it).
- `marks(...)`: the Home's marks, `{coin: (emoji, close time, name for screen readers)}`, only for a checked account
  whose spotting state is active (SP-REQ-74), from `live` and `state`; nothing asked of Hyperliquid."""
from __future__ import annotations

import json
import threading
from pathlib import Path

from openinterests.spotting import detect as dt
from openinterests.spotting import store

FILE = "live.json"
H = dt.H
#: A FUNDING FLIP'S LIFE IS JUDGED ON 48 HOURS OF KEPT FUNDING (AD-21): its later 24-hour means, each on the 24 hours
#: before it, for a flip up to 24 hours old
FUNDING_MS = 2 * dt.DAY

_lock = threading.Lock()
_kept: dict = {}


# -- the run's side ----------------------------------------------------------------------------------------------------

def _closes(candles: list) -> list:
    """`[(close_ms, close)]` of closed 1h candles."""
    return [(int(k["t"]) + H, k["c"]) for k in candles]


def _means(funding: dict, after_ms: int, close_ms: int) -> list:
    """`[(close_ms, mean)]`: the 24-hour mean at each close after `after_ms` up to `close_ms`, where it can be judged."""
    out = []
    for c in range(after_ms + H, close_ms + 1, H):
        mean, _ = dt.funding_mean(funding, c)
        if mean is not None:
            out.append((c, mean))
    return out


def latest(events: list, candles: list, funding: dict, close_ms: int) -> "dict | None":
    """THE LATEST EVENT ALIVE AT `close_ms` among one market's `events`, as `{id, kind, close_ms}`; None when none is.
    Two at one close: the funding flip last, then by id, so that one close always reads the same."""
    closes = _closes(candles)
    alive = [e for e in events
             if int(e["close_ms"]) <= close_ms
             and dt.alive(e, closes, _means(funding, int(e["close_ms"]), close_ms) if e["kind"] == dt.FUNDING_FLIP
                          else [], close_ms)]
    if not alive:
        return None
    e = max(alive, key=lambda x: (int(x["close_ms"]), dt.KINDS.index(x["kind"]), x["id"]))
    return {"id": e["id"], "kind": e["kind"], "close_ms": int(e["close_ms"])}


def entries(root, close_ms: int, read: dict) -> dict:
    """`{coin: {id, kind, close_ms}}` for each coin whose candles the run read (`read`: `{coin: (candles, funding)}`),
    from the events written in the 24 hours before `close_ms`."""
    out = {}
    for coin, (candles, funding) in sorted(read.items()):
        got = latest(store.events_of(root, coin, close_ms - dt.LIFE_MS + 1, close_ms), candles, funding, close_ms)
        if got is not None:
            out[coin] = got
    return out


def write(root, close_ms: int, coins: dict, judged=None) -> None:
    """`live.json` replaced atomically (`store.replace`): the close judged, its live entries and the coins judged (left
    out when not said: every coin without an entry is then unknown)."""
    store.replace(root, FILE, {"close_ms": int(close_ms), "coins": coins,
                               **({} if judged is None else {"judged": sorted(judged)})})


def kept_entries(root, close_ms: int) -> dict:
    """The entries `live.json` already holds for this same close (a rerun, whose markets read no candle again)."""
    doc = _read(Path(root) / store.DIR / FILE)
    return dict(doc.get("coins") or {}) if doc and doc.get("close_ms") == close_ms else {}


def kept_judged(root, close_ms: int) -> set:
    """The coins `live.json` already says judged at this same close (a rerun); none after a run stopped before it."""
    doc = _read(Path(root) / store.DIR / FILE)
    return set(doc.get("judged") or ()) if doc and doc.get("close_ms") == close_ms else set()


# -- the pages' side ---------------------------------------------------------------------------------------------------

def _read(path: Path) -> "dict | None":
    """The parsed file, kept while its `(mtime, size)` holds; None when absent or unreadable."""
    try:
        st = path.stat()
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    with _lock:
        got = _kept.get(str(path))
        if got is not None and got[0] == key:
            return got[1]
    try:
        doc = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict):
        return None
    with _lock:
        _kept[str(path)] = (key, doc)
    return doc


def _fresh(root, now_ms: int) -> "dict | None":
    """`live.json` when it reads and its close is not older than the last close but one; None otherwise."""
    doc = _read(Path(root) / store.DIR / FILE)
    try:
        return doc if doc and int(doc.get("close_ms")) >= int(now_ms) // H * H - H else None
    except (TypeError, ValueError):
        return None


def known(root, now_ms: int) -> "tuple[set, set] | None":
    """`(coins with an event alive, coins judged)` from one read of the file; None when it is not fresh (agent watchlist,
    story 8.2, AD-5). `live` answers no entry for a coin with no event, for one not judged and after a missed run alike:
    only a coin judged and not alive has no event."""
    doc = _fresh(root, now_ms)
    return None if doc is None else (set(_alive(doc, now_ms)), set(doc.get("judged") or ()))


def live(root, now_ms: int) -> dict:
    """CONTRACT `live_events`: `{coin: {id, kind, close_ms}}` from `live.json` alone; `{}` when its close is older than
    the last close but one (a run missed: never a mark kept past its run); an entry dropped once `now_ms` reaches its
    close plus 24 hours (`detect.LIFE_MS`)."""
    doc = _fresh(root, now_ms)
    return {} if doc is None else _alive(doc, now_ms)


def _alive(doc: dict, now_ms: int) -> dict:
    """The file's entries still within their 24 hours at `now_ms`."""
    out = {}
    for coin, e in (doc.get("coins") or {}).items():
        try:
            if int(now_ms) < int(e["close_ms"]) + dt.LIFE_MS:
                out[coin] = {"id": str(e["id"]), "kind": str(e["kind"]), "close_ms": int(e["close_ms"])}
        except (KeyError, TypeError, ValueError):
            continue
    return out


def checked(root, address) -> bool:
    """CONTRACT `checked_accounts` (AD-1): is `address`'s watchlist read by the run? S4 (story 7.4): every account, linked
    chat or not, alerts on or off, ONLY while the run's 1h serving switch is on (AD-4, `limits.every`, the run's own
    choice); else the account spotting follows alone, as the run writes it."""
    from openinterests.spotting import limits as lm
    if not address:
        return False
    if lm.every(root):
        return True
    followed = lm.followed(root)
    return bool(followed) and str(address).lower() == followed


def every_account(root, environ) -> bool:
    """AD-4: THE RUN READS EVERY WATCHLIST ONLY WHILE ITS 1H TAILS ARE SERVED: `OI_MARKETS_WS_1H_SERVE` on in its own
    environment, and the 1h serving not switched off for good by a difference (`candle_tails.OFF`)."""
    from openinterests.market import candle_tails
    if "1h" not in candle_tails.serving(environ):
        return False
    return not (Path(root) / candle_tails.FOLDER / candle_tails.OFF.format("1h")).exists()


#: THE NAMES OF EVENTS ALREADY READ, BY ID: a record is written once and never changes (AD-7)
_names: dict = {}


def name(root, entry: dict) -> str:
    """THE EVENT NAMED FOR SCREEN READERS (`asset.mark.*`: « Swept PDL », « Broke and held PDH », « Funding flipped
    positive »), from its record read by id (AD-7), kept by id; the record unread, its type's name alone."""
    from openinterests.spotting import texts
    key = (str(root), entry["id"])
    with _lock:
        got = _names.get(key)
    if got is not None:
        return got
    record = store.event(root, entry["id"], int(entry["close_ms"]))
    if record is None:
        return texts.MARK_KIND[entry["kind"]]
    got = texts.mark(record)
    with _lock:
        if len(_names) > 2_000:
            _names.clear()
        _names[key] = got
    return got


def marks(root, address, account_dir, coins, now_ms: int) -> dict:
    """THE HOME'S MARKS (SP-REQ-70 to SP-REQ-75, AD-21): `{coin: (emoji, close time UTC, name)}` for the watched coins
    with an event alive, the latest only; none unless `address` is checked and its spotting state is active (quiet or
    held: none, SP-REQ-74); whatever its chat and its alert switch (SP-REQ-75). Files only."""
    from openinterests.spotting import counters as ct
    from openinterests.spotting import texts
    if not coins or not checked(root, address):
        return {}
    alive = live(root, now_ms)
    mine = [c for c in coins if c in alive]
    if not mine or account_dir is None or ct.state(account_dir, now_ms) != ct.ACTIVE:
        return {}
    return {c: (texts.EMOJI[alive[c]["kind"]], texts.close_time(alive[c]["close_ms"]), name(root, alive[c]))
            for c in mine if alive[c]["kind"] in texts.EMOJI}

