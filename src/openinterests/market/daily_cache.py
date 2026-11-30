"""THE CLOSED DAILY CANDLES, KEPT FOR THE DAY (Vincent, 2026-10-15): the engine's pass read every market's Daily
candles at each of the six 4h closes of a UTC day — 45 % of its Hyperliquid read weight (measured 2026-10-15
12:00), for candles that change once a day. One series per market is kept under the root; a read is served from it
exactly as Hyperliquid would serve it, or read.

What Hyperliquid serves (probed 2026-10-15): `candleSnapshot` returns every candle whose period meets
[startTime, endTime] — the first one OPENS on the day of `startTime` — and `candles.read` keeps the closed ones. The
closed Daily candles of a read are therefore those opening on the days `start // DAY` to `end // DAY - 1`: the
same for every read of the same days, whatever the hour.

- A HIT: the kept series covers those days — served from it, nothing read.
- THE NEXT DAY (00:00): only the last days are read (`TAIL_DAYS`) and appended; the days they share with the kept
  series must be the same candles, or the whole window is read again (a corrected candle is never kept).
- A FULL READ: no series, one that does not reach back far enough (unless it starts after its read's first day:
  the market's whole history), one not read whole for `REFRESH_DAYS`, an overlap that differs, or an unreadable
  file. Its answer is kept, and returned as read.
- A series whose last candle is not the day just closed (not served yet, or a market without that day) is never
  served for that day: the next read reads again.
Any other interval passes through. Nothing here judges, sizes or sends: candles in, the same candles out."""
from __future__ import annotations

import gzip
import json
import os
from decimal import Decimal
from pathlib import Path

from openinterests.market.candles import DAILY_DIR, _safe

DAY = 86_400_000
#: the card's picture of a Daily signal reads this series too (`chart.load_daily`): one folder, named there
DIR = DAILY_DIR
#: the days read at the next day's first pass: the day just closed, and two the series already holds (the overlap)
TAIL_DAYS = 3
#: a series is read whole again once a week, whatever its overlaps said
REFRESH_DAYS = 7
#: the oldest day a series keeps when it is read whole again (the engine's longest window is 3 000 days)
KEEP_DAYS = 3_100
FIELDS = ("o", "h", "l", "c", "v")


def _path(root, coin: str) -> Path:
    return Path(root) / DIR / f"{_safe(coin)}.json.gz"


def _load(root, coin: str) -> "dict | None":
    try:
        doc = json.loads(gzip.decompress(_path(root, coin).read_bytes()))
        rows = [{"t": int(r[0]), **{f: Decimal(x) for f, x in zip(FIELDS, r[1:])}} for r in doc["rows"]]
        if doc["coin"] != coin or len(rows) != len(doc["rows"]):
            return None
        return {"from_day": int(doc["from_day"]), "to_day": int(doc["to_day"]), "full_day": int(doc["full_day"]),
                "rows": rows}
    except (OSError, ValueError, KeyError, TypeError, IndexError, ArithmeticError):
        return None


def _save(root, coin: str, *, from_day: int, to_day: int, full_day: int, rows: list) -> None:
    path = _path(root, coin)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(gzip.compress(json.dumps({
        "coin": coin, "from_day": from_day, "to_day": to_day, "full_day": full_day,
        "rows": [[k["t"], *(str(k[f]) for f in FIELDS)] for k in rows]}).encode()))
    os.replace(tmp, path)


def _covered(rows: list, end_day: int) -> int:
    """The day the series is served through (exclusive): `end_day` when its last candle opens the day before it,
    else the day after its last candle — a day not served is read again."""
    if rows and rows[-1]["t"] == (end_day - 1) * DAY:
        return end_day
    return rows[-1]["t"] // DAY + 1 if rows else 0


def _copy(rows: list, first_day: int) -> list:
    return [dict(k) for k in rows if k["t"] >= first_day * DAY]


def _same(a: list, b: list) -> bool:
    """The same candles, figure for figure as written (« 1.0 » is not « 1.00 »: a page shows the text)."""
    return [(k["t"], *(str(k[f]) for f in FIELDS)) for k in a] == [(k["t"], *(str(k[f]) for f in FIELDS)) for k in b]


def lacks_day(root, coin: str, *, now_ms: int) -> bool:
    """Does the market's kept series lack the Daily candle just closed (the one opening the day before `now_ms`)?
    No series, or an unreadable one: False — the pass reads it whole in its turn."""
    kept = _load(root, coin)
    return kept is not None and kept["to_day"] < now_ms // DAY


def from_day(root, coin: str) -> "int | None":
    """The first day the kept series of `coin` was read from, or None (no series, or unreadable)."""
    try:
        return int(json.loads(gzip.decompress(_path(root, coin).read_bytes()))["from_day"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def covers(root, coin: str, start_ms: int) -> bool:
    """WILL A READ FROM `start_ms` BE SERVED WITHOUT A FULL READ (`reader`, `renew=False`)? The kept series reaches back
    to its day, or holds the market's whole history; its tail may still be read. No series, or an unreadable one: no
    (lot C5: the trading system plans its histories under its read budget)."""
    kept = _load(root, coin)
    if kept is None or not kept["rows"]:
        return False
    return kept["from_day"] <= start_ms // DAY or kept["rows"][0]["t"] > kept["from_day"] * DAY


def reader(root, read):
    """`read`'s signature, its Daily candles kept under `root` (`DIR`); every other interval read by `read`."""

    def cached(coin: str, interval: str, start_ms: int, now_ms: int, *, pacer=None, renew: bool = True,
               **kw) -> list:
        if interval != "1d" or kw:
            return read(coin, interval, start_ms, now_ms, pacer=pacer, **kw)
        first, end = start_ms // DAY, now_ms // DAY
        kept = _load(root, coin)
        #: A SERIES THAT STARTS AFTER ITS READ'S FIRST DAY holds the market's whole history (the venue serves every
        #: candle from that day): a longer window reads nothing more
        whole = kept is not None and kept["rows"] and kept["rows"][0]["t"] > kept["from_day"] * DAY
        #: `renew=False` (Markets' facts pass, its weekly renewals spread over passes): a week-old series still serves
        #: its tail; the engine keeps the default
        fresh = (kept is not None and (kept["from_day"] <= first or whole)
                 and (end - kept["full_day"] < REFRESH_DAYS or not renew))
        if fresh and kept["to_day"] >= end:
            return _copy([k for k in kept["rows"] if k["t"] < end * DAY], first)          # a hit: nothing read
        if fresh and end - TAIL_DAYS < kept["to_day"] and kept["rows"]:
            #: THE NEXT DAY: the last days only, from two days the series holds — they must be the same candles
            tail_from = max(kept["to_day"] - (TAIL_DAYS - 1), kept["from_day"])
            tail = read(coin, "1d", tail_from * DAY, now_ms, pacer=pacer)
            mine = [k for k in kept["rows"] if k["t"] >= tail_from * DAY]
            theirs = [k for k in tail if k["t"] < kept["to_day"] * DAY]
            new = [k for k in tail if k["t"] >= kept["to_day"] * DAY]
            #: the tail covers every day from `tail_from`, the series every day it was read for: a day missing from
            #: both is missing from the venue, and the merge is the venue's own answer
            if mine and _same(mine, theirs):
                rows = kept["rows"] + new
                _save(root, coin, from_day=kept["from_day"], to_day=_covered(rows, end), full_day=kept["full_day"],
                      rows=rows)
                return _copy(rows, first)
            #: a corrected candle in the overlap: the whole window is read again
        #: A FULL READ, from the kept series' first day when it reached further back (one series per market: the
        #: full history and the 800 days share it) — the answer is the request's days only
        since = min(first, max(kept["from_day"], end - KEEP_DAYS)) if kept is not None else first
        rows = read(coin, "1d", min(start_ms, since * DAY), now_ms, pacer=pacer)
        _save(root, coin, from_day=since, to_day=_covered(rows, end), full_day=end, rows=rows)
        return _copy(rows, first)

    return cached
