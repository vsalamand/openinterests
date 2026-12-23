"""EACH POSITION'S ENTRY CONTEXT (epic entry context, lot 1; openinterests-reviews/112-entry-context): the market's map at
the last closed hour before a position's first fill, and who held each side in that hour, kept once beside the account's
other records in `<account folder>/entry-context/<coin>@<first fill, ms>.json`. Shown nowhere.

- EVERY POSITION SEEN OPENING in the account's kept fills (`history_figures._walk`), closed or still open, whether
  ordered in the app or on Hyperliquid. One whose opening the fills do not hold is left out: its hour is unknown.
- THE MAP IS THE REVIEW'S OWN: `Worker.series` then `map.build`, on `Past`'s reads. No second computation.
- NO LOOK-AHEAD: `Past` cuts every kept series at the close. The positioning is the closed hour's own line, left out
  when it may hold a read later than the first fill.
- WHAT IS NOT THERE is « not read » with its reason: in the map's `inputs`, in `positioning`.
- THE RECORD is written once (atomically). One with a read that failed is `complete: false`, tried again the next nights,
  `TRIES` in all; a position that raises counts its tries too, said in the night's line. A night missed is caught up by the next: what is due is what has no record, the newest first.
- THE PAST: a position older than the captures' `RECOMPUTED_MS` is computed the same way from the candles still kept or
  served, marked `recomputed`; nothing else is asked outside for it.
- BOUNDED: at most `MOST` positions and `SPEND` of Hyperliquid's weight begun a night, every account together. The kept
  candles and the outside series the review shares are read, never written."""
from __future__ import annotations

import gzip
import json
import os
import tempfile
import time
import zlib
from pathlib import Path

from openinterests.preorder import map as pmap, worker

H, DAY = pmap.H, pmap.DAY
DIR, V = "entry-context", 1
MOST, SPEND, TRIES = 20, 600, 3
#: THE CAPTURES' DAYS (`capture.RETENTION_DAYS`): past them the open interest and the premium are gone
RECOMPUTED_MS = 7 * DAY
#: THE CANDLES A KEPT SERIES MUST HOLD BEFORE THE CLOSE TO SERVE, AND THOSE ASKED OF HYPERLIQUID WHEN IT DOES NOT: a month
#: of hours (the levels' swept state, the 1h ATR's median), the indicators' window, the Daily history of the review
NEED = {"1h": (745, 745), "4h": (300, 340), "1d": (700, worker.DAILY_DAYS)}
#: THE CANDLES HYPERLIQUID SERVES OF AN INTERVAL, the latest (`account.context.SERVED`)
SERVED = 5000
OUTSIDE_TIMEOUT_S = 10
#: A RANK « OVER 30 DAYS » (the accounts ratio's, DVOL's) needs a week of hours before the close, the replay's bound
#: (`scripts/preorder_fire_rate.py`, RATIO_MIN_HOURS)
RANK_MIN_HOURS = 7 * 24
#: AN HOUR'S LINE IS KEPT THIS LONG AFTER IT AT MOST (`scripts/machine/oi_levels_pull.py`): nothing in it is later
HOUR_LATE_MS = 15 * 60_000


class Past(worker.Reads):
    """THE REVIEW'S READS AS OF A PAST CLOSE (`at`), `post` the night's paced reader. What only the present holds, or
    what the files no longer hold at that hour, is its reason; `failed`: a read that another night may make."""

    def __init__(self, root, *, now_ms: int, post):
        super().__init__(root, who="night", not_after=True, get=self._get_outside)
        self.now_ms, self.post, self.failed, self.close_ms, self._held = now_ms, post, False, None, {}

    def at(self, close_ms: int) -> "Past":
        self.close_ms, self.failed = close_ms, False
        #: AN OLD CLOSE ASKS NOTHING OUTSIDE: the kept files answer as they are (`outside.Refused`)
        self.until = 0 if self.now_ms - close_ms > RECOMPUTED_MS else None
        return self

    def _get_outside(self, url):
        from openinterests.preorder import outside
        try:
            return outside._get(url, timeout=OUTSIDE_TIMEOUT_S)
        except Exception:
            self.failed = True
            raise

    def _ranked(self, read, name: str, coin: str, close_ms: int) -> dict:
        """An outside series (`outside.ratio`, `outside.dvol`) FROM A COPY of the shared file, its hours alone: a failure
        another reader noted for that close never stops this ask, and the shared file is never written."""
        from openinterests.preorder import outside
        with tempfile.TemporaryDirectory(prefix="entry-context-") as own:
            hours = outside._load(self.root / outside.DIR / f"{name}.json").get("hours") or []
            outside._save(Path(own) / outside.DIR / f"{name}.json", {"hours": hours})
            hours = read(own, coin, close_ms, get=self._outside_get()).get("hours") or []
        hours = [x for x in hours if int(x[0]) + H <= close_ms]
        return {"hours": hours if len(hours) >= RANK_MIN_HOURS else []}

    def ratio(self, coin: str, close_ms: int):
        from openinterests.market import binance
        from openinterests.preorder import outside
        sym = binance.facts_symbol(coin)
        return None if sym is None else self._ranked(outside.ratio, f"ratio-{sym}", coin, close_ms)

    def dvol(self, coin: str, close_ms: int):
        from openinterests.preorder import outside
        cur = outside.DVOL_OF.get(coin)
        return None if cur is None else self._ranked(outside.dvol, f"dvol-{cur}", coin, close_ms)

    def candles(self, coin: str, interval: str, now_ms: int, since_ms: "int | None" = None):
        from openinterests.market import candles as cd, daily_cache, kept_candles
        self.later, step = None, cd.INTERVAL_MS[interval]
        end = now_ms // step * step
        need, ask = (end - n * step for n in NEED[interval]) if since_ms is None else (since_ms, since_ms)
        kept = (daily_cache._load(self.root, coin) or {}).get("rows") or [] if interval == "1d" \
            else kept_candles.stored(self.root, coin, interval)
        for rows in (self._held.get((coin, interval)) or [], kept):
            rows = [k for k in rows if k["t"] + step <= end]
            if rows and rows[0]["t"] <= need and rows[-1]["t"] == end - step:
                return rows
        oldest = self.now_ms - SERVED * step
        #: A SESSION'S PROFILE IS NEVER DRAWN ON CANDLES CUT SHORT (`kept_candles.WHOLE`)
        if end <= oldest or since_ms is not None and since_ms < oldest:
            return f"{interval} candles no longer served at that hour"
        try:
            rows = cd.read(coin, interval, max(ask, oldest), end, post=self.post)
        except cd.Unavailable as exc:
            self.failed = True
            return f"{interval} candles not read: {exc}"
        self._held[(coin, interval)] = rows
        return rows

    def daily(self, coin: str, now_ms: int):
        got = self.candles(coin, "1d", now_ms)          # the review's history, never a longer one: an average starts there
        return got if isinstance(got, str) else [k for k in got if k["t"] >= (now_ms // DAY - worker.DAILY_DAYS) * DAY]

    def sessions(self, coin: str, now_ms: int) -> "bool | None":
        return super().sessions(coin, self.now_ms)      # the market's type, the same at any hour: the newest capture's

    def flow(self, coin: str):
        got = super().flow(coin)
        if isinstance(got, dict) and got["t_ms"] // H * H > self.close_ms:
            return "the facts pass keeps its last hour only"
        return got

    def flow_hours(self, coin: str):
        got = super().flow_hours(coin)
        after = (int(got["t_ms"]) - self.close_ms) // H if isinstance(got, dict) else 0
        if after <= 0:
            return got
        delta = got["delta"][:-after]
        return {"t_ms": self.close_ms, "delta": delta} if delta else "the facts pass's hours no longer kept"

    def hl_flow(self, coin: str, close_ms: int):
        from openinterests.market import hl_flow
        got = super().hl_flow(coin, close_ms)           # its file read once, `_hl_flow`
        doc, last = self._hl_flow[1] or {}, close_ms - H
        h = (doc.get("hours") or {}).get(coin)
        after = (int(doc.get("t_ms") or 0) - last) // H
        if not h or after <= 0:
            return got
        if len(h["buy"]) - after < max(hl_flow.WINDOWS.values()):
            return "the Hyperliquid flow's hours no longer kept"
        cut = dict(h, t_ms=last, buy=h["buy"][:-after], sell=h["sell"][:-after])
        return hl_flow.window({"t_ms": last, "hours": {coin: cut}}, coin, close_ms)


def map_at(reads: Past, coin: str, close_ms: int) -> dict:
    """The review's map of `coin` at `close_ms`; the levels' spent state in a folder of its own, thrown away."""
    with tempfile.TemporaryDirectory(prefix="entry-context-") as scratch:
        w = worker.Worker(scratch, reads=reads.at(close_ms), clock=lambda: close_ms / 1000)
        return pmap.build(coin, close_ms, w.series(coin, close_ms))


def positioning(root, coin: str, close_ms: int, opened_ms: int) -> dict:
    """WHO HELD EACH SIDE IN THE HOUR CLOSED AT `close_ms` (`oi_levels.held`), from the hour's line the pull kept;
    `held` None and why when it is not recorded, covers too little, or may hold a read later than the first fill: its
    publication's instant (`mark_ms`) bounds all it holds, never `as_of_ms`, dated back when the collector is late."""
    from openinterests.market import oi_levels
    t, line, why = close_ms - H, None, "not recorded for that hour"
    path = Path(root) / "oi-levels" / "hours" / (time.strftime("%Y-%m-%d", time.gmtime(t / 1000)) + ".jsonl.gz")
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for raw in f:
                if raw.startswith(f'{{"t_ms":{t},'):
                    line = json.loads(raw)["markets"].get(coin)
                    break
    except FileNotFoundError:
        pass
    except (OSError, ValueError, KeyError, EOFError, zlib.error) as exc:
        why = f"the day's file not read ({type(exc).__name__})"
    held = None
    if line is not None:
        state, why = oi_levels.state(line, close_ms)
        if (line.get("mark_ms") or close_ms + HOUR_LATE_MS) > opened_ms:
            why = "may hold a read later than the first fill"
        elif state != oi_levels.NOT_READ:
            held = oi_levels.held(line)
            why = None if held else "no group recorded"
    return {"state": pmap.READ if held else pmap.NOT_READ, "why": why, "t_ms": t,
            "as_of_ms": (line or {}).get("as_of_ms"), "held": held}


def _path(folder: Path, p: dict) -> Path:
    from openinterests.market.oi_levels import safe
    return folder / DIR / f"{safe(p['coin'])}@{p['opened_ms']}.json"


def _write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":"), default=str), encoding="utf-8")
    os.replace(tmp, path)


def due(root, net: str, address: str) -> list:
    """The account's positions without a complete record, `(position, its file, its record so far)`."""
    from openinterests.account import files as account_files, history as AH
    from openinterests.app import history_figures as hf
    with account_files.account(address):
        fills, folder = AH.kept_fills(root, net), AH.folder(root, net)
    if fills is None:
        return []
    closed, still_open, _cut = hf._walk(fills)
    out = []
    for p in [*closed, *still_open.values()]:
        path = _path(folder, p)
        old = AH._load(path, {})
        if not old.get("complete") and old.get("tries", 0) < TRIES:
            out.append((p, path, old))
    return out


def run(root, net: str, addresses, *, now_ms: int, read) -> dict:
    """THE NIGHT'S LAST STEP, every account together: `{kept, left, weight, failed}`. A position that fails is said, the
    others go on; a read the night refuses (`Incomplete`) ends the step alone, what is left due the next night."""
    from openinterests.coach.night import Incomplete, cost
    said = {"kept": 0, "left": 0, "weight": 0, "failed": []}
    todo = []
    for address in addresses:
        try:
            todo += [(address, *x) for x in due(root, net, address)]
        except Exception as exc:                        # noqa: BLE001 — one account never stops the others
            said["failed"].append(f"{address[:10]}: {type(exc).__name__}: {exc}"[:200])
    todo.sort(key=lambda x: -x[1]["opened_ms"])
    said["left"] = len(todo)

    def post(body):
        said["weight"] += cost(body)
        return read(body)
    reads, maps, unread = Past(root, now_ms=now_ms, post=post), {}, getattr(read, "unread", [])
    before = len(unread)
    for address, p, path, old in todo[:MOST]:
        if said["weight"] >= SPEND:
            break
        coin, opened, tries = p["coin"], p["opened_ms"], old.get("tries", 0) + 1
        close = opened // H * H
        doc = {"v": V, "coin": coin, "side": p["side"], "opened_ms": opened, "close_ms": close, "at_ms": int(now_ms),
               "recomputed": now_ms - close > RECOMPUTED_MS, "complete": False, "tries": tries}
        try:
            try:
                if (coin, close) not in maps:
                    maps[(coin, close)] = map_at(reads, coin, close), not reads.failed
                m, complete = maps[(coin, close)]
                doc.update(complete=complete, positioning=positioning(root, coin, close, opened), map=m)
            except Exception as exc:                    # noqa: BLE001 — said, its try counted, what it had kept
                said["failed"].append(f"{address[:10]} {coin}@{opened}: {type(exc).__name__}: {exc}"[:200])
                doc = {**doc, **old, "tries": tries}
            _write(path, doc)
            said["kept"] += "map" in doc
            said["left"] -= doc["complete"] or tries >= TRIES
        except Incomplete:
            del unread[before:]
            break
        except OSError as exc:                          # the record not written: due the next night
            said["failed"].append(f"{address[:10]} {coin}@{opened}: {type(exc).__name__}: {exc}"[:200])
    return said
