"""THE HOURS, 4H AND DAILY CANDLES KEPT BY MARKETS' FACTS PASS, AND VOLUME × — moved here from `markets_facts` (framing
`openinterests-reviews/81-trading-intelligence/CADRAGE.md §8`: a trading system reads the collection that exists) so
that a reader of the kept candles imports no Builder judge, order or account module: `markets_facts` re-exports every
name, its pass unchanged. Each writer saves under its role (`writer`): Markets' pass is « markets ».

The series are kept under `<root>/markets-facts/candles/<interval>/<coin>.json.gz` (`kept`); the 4h, 12h and daily
tails are composed from the hours kept (`composing`); Volume × is the product's measure (metrics mandate rev. 3, §1.3:
`volume_x`, on `hour_usd`). Hyperliquid's candles only, through the `read` given (paced by its caller)."""
from __future__ import annotations

import gzip
import json
import os
import zlib
from decimal import Decimal as D
from pathlib import Path

from openinterests.market import candles as cd

H = 3_600_000
DAY = 24 * H
#: THE CANDLES KEPT PER MARKET AND INTERVAL, enough for the Builder's indicators (`indicators.WINDOW`, 300) and for
#: a change over two weeks of 1h candles (Volume % 7d, lot L2: 2 × 168 + 1)
KEEP = 340
#: MORE KEPT ON THE HOURS: 45 days, the same hour of 44 days before (« Trending », framing 109-spotting: a closed day of
#: TradFi against closed days); 720 of them for VWAP 30D (Trade Ideas mandate §5.5)
KEEP_OF = {"1h": 1_081,
           #: THE REVIEW'S PROFILES (pre-order review, design 2.8.0, AD-111): two weeks of 5m and of 15m candles, the
           #: previous session's open to the close
           "5m": 4_040, "15m": 1_350}
#: READ WHOLE AT THEIR LENGTH (AD-111): a profile of a session cut short would be a wrong POC, never a partial one
WHOLE = frozenset({"5m", "15m"})
CACHE = Path("markets-facts") / "candles"


def keep(interval: str) -> int:
    return KEEP_OF.get(interval, KEEP)


#: A SERIES READ WHOLE AGAIN AFTER A WEEK, whatever its tail said — at most `RENEW_PER_PASS` markets a pass, its Daily
#: included, so the renewal of a universe filled in one evening spreads over many passes instead of weighing on one.
#: THE FEWEST THAT RENEW EVERY MARKET WITHIN ITS WEEK (the coordinator, 2026-11-24): 356 markets over 168 passes a week
#: need 2.1 a pass; one pass in four renewing nothing (incomplete before reaching them), 2.8 — so 3. Seven was the
#: heavy hour's ceiling (2026-11-03: 30 left 0.8 minute of margin, 10 left 3, 7 since the Daily renewal reads 1 500
#: days), each renewal 124 of weight the pass now needs; a universe filled in one evening renewed over about 5 days,
#: its tails serving meanwhile
REFRESH_MS = 7 * 86_400_000


# -- the candles kept ----------------------------------------------------------------------------------------------

def _path(root, coin: str, interval: str) -> Path:
    return Path(root) / CACHE / interval / f"{cd._safe(coin)}.json.gz"


def _load(root, coin, interval) -> "dict | None":
    try:
        with gzip.open(_path(root, coin, interval), "rt") as f:
            doc = json.load(f)
        doc["rows"] = [{k: (D(v) if k in "ohlcv" else v) for k, v in r.items()} for r in doc["rows"]]
        return doc
    except (OSError, ValueError, KeyError, TypeError, EOFError, zlib.error):
        #: A FILE CUT SHORT OR CORRUPT (`EOFError`, `zlib.error`; security review of 8e09c3bc): unreadable, as one
        #: missing — never a crash of its reader
        return None


def stored(root, coin: str, interval: str) -> list:
    """THE SERIES KEPT, AS IT IS ON DISK — read only, nothing renewed nor written (the Admin's hypothesis chart):
    `[]` when there is none or it cannot be read."""
    doc = _load(root, coin, interval)
    return list(doc["rows"]) if doc else []


def _save(root, coin, interval, rows: list, full_ms: int, *, writer: str = "markets", from_ms: "int | None" = None) -> None:
    p = _path(root, coin, interval)
    p.parent.mkdir(parents=True, exist_ok=True)
    #: ONE TEMPORARY FILE PER WRITER'S ROLE (a trading system's pass and Markets' pass may keep the same series, at
    #: times at once): two roles never interleave their bytes before the replace, and the file a killed writer left is
    #: its role's, overwritten at its next save — never one more file a crash
    tmp = p.with_name(f".{p.name}.{writer}.tmp")
    #: ONE WRITE (2026-11-15): `json.dump` into the gzip file wrote each token apart — half of the heavy hour's time
    text = json.dumps({"full_ms": full_ms, **({} if from_ms is None else {"from_ms": from_ms}), "rows": [{k: (str(v) if k in "ohlcv" else v) for k, v in r.items()}
                                                    for r in rows[-keep(interval):]]}, separators=(",", ":"))
    with gzip.open(tmp, "wt") as f:
        f.write(text)
    os.replace(tmp, p)


def kept(root, coin: str, interval: str, *, now_ms: int, read, renew: bool = True, writer: str = "markets",
         since_ms: "int | None" = None) -> list:
    """THE CLOSED CANDLES OF `coin` ON `interval`, the last `KEEP`: from the series kept when its last candle is the one
    closed last; its tail read and appended once a newer one has closed (the overlap must be the same candles, else the
    whole series is read again); read whole when missing or a week old (`renew`; otherwise its tail still serves). A
    read that fails raises `cd.Unavailable`.
    `since_ms`: the series is needed from there only (the review's profiles, from a session's open): a whole read starts
    there instead of `keep` candles back, and the file says from when it was asked (`from_ms`: a market listed later has
    no older candle, never read again for it); a file asked from later than `since_ms`, or
    that ends before it, is read whole again."""
    step = cd.INTERVAL_MS[interval]
    last_closed = now_ms // step * step - step
    doc = _load(root, coin, interval)
    if since_ms is not None and doc and doc["rows"] and (
            min(doc.get("from_ms", doc["rows"][0]["t"]), doc["rows"][0]["t"]) > since_ms
            or doc["rows"][-1]["t"] < since_ms):
        doc = None
    begun = doc.get("from_ms") if doc else None
    if doc and doc["rows"] and (not renew or now_ms - doc["full_ms"] < REFRESH_MS):
        rows = doc["rows"]
        if rows[-1]["t"] >= last_closed:
            return rows
        tail = read(coin, interval, rows[-1]["t"], now_ms)
        same = {r["t"]: r for r in tail}
        if rows[-1]["t"] in same and same[rows[-1]["t"]] == rows[-1]:
            rows = rows + [r for r in tail if r["t"] > rows[-1]["t"]]
            _save(root, coin, interval, rows, doc["full_ms"], writer=writer, from_ms=begun)
            return rows[-keep(interval):]
    rows = read(coin, interval, now_ms - ((keep(interval) if interval in WHOLE else KEEP) + 2) * step
                if since_ms is None else since_ms, now_ms)
    #: A SERIES KEPT LONGER (`KEEP_OF`) GROWS BY ITS TAILS, never by a longer read: its renewal reads the `KEEP` last
    #: candles, as before, and keeps the older ones it held — the pass's weight unchanged (the heavy hour's simulation)
    if interval in KEEP_OF and doc and doc["rows"] and rows and doc["rows"][-1]["t"] >= rows[0]["t"] - step:
        rows = [r for r in doc["rows"] if r["t"] < rows[0]["t"]] + rows          # only when they meet: no hole
    _save(root, coin, interval, rows, now_ms, writer=writer, from_ms=since_ms)
    return rows[-keep(interval):]


# -- the longer tails composed from the hours kept (framing 68, step α) ----------------------------------------------

#: THE INTERVALS COMPOSED FROM THE 1H SERIES KEPT, their candles so many hours; a tail at most so many candles (the
#: pass's tails; the Daily cache's three days) — more is a history, REST's
COMPOSED = {"4h": 4, "12h": 12, "1d": 24}
TAIL_CANDLES = 4


def composing(root, read, *, writer: str = "markets"):
    """THE PASS'S `read`, ITS 4H, 12H AND DAILY TAILS COMPOSED FROM ITS OWN 1H SERIES, READ BY REST (the coordinator's
    decision of 2026-11-24: the market data leaves the trading minute): the 1h kept brought up to its last closed hour
    (`kept`, the read the pass makes anyway, only earlier for the Daily's first reads), then each closed candle of the
    span answered as the cache keeps it when it does (its overlap meets itself: never a re-read for a volume written
    otherwise; a REST correction of it seen at the weekly renewal), else composed from its hours (`candles.compose`).
    REST reads, exactly as before, a history (more than `TAIL_CANDLES`), a span with nothing closed, an hour missing
    from the series (a market listed inside the interval: never a candle composed short), an interval without a trade,
    a 1h series that cannot be read. No WebSocket in the path, no switch."""
    from . import daily_cache

    def kept_rows(coin, interval):
        if interval == "1d":
            doc = daily_cache._load(root, coin)
        else:
            doc = _load(root, coin, interval)
        return {r["t"]: r for r in (doc or {}).get("rows") or ()}

    def wrapped(coin, interval, start, now, **k):
        if interval not in COMPOSED:
            return read(coin, interval, start, now, **k)
        step = cd.INTERVAL_MS[interval]
        first, last = start // step * step, (now - step) // step * step
        if not 1 <= (last - first) // step + 1 <= TAIL_CANDLES:
            return read(coin, interval, start, now, **k)
        try:
            #: under the caller's role (`writer`): a trading system's pass never writes Markets' temporary file
            hours = {r["t"]: r for r in kept(root, coin, "1h", now_ms=now, read=read, renew=False, writer=writer)}
        except cd.Unavailable:
            return read(coin, interval, start, now, **k)
        mine, out = kept_rows(coin, interval), []
        for t in range(first, last + 1, step):
            if t in mine:
                out.append(mine[t])
                continue
            them = [hours.get(h) for h in range(t, t + step, H)]
            candle = None if None in them else cd.compose(them, t)
            if candle is None:
                return read(coin, interval, start, now, **k)
            out.append(candle)
        return out
    return wrapped


#: VOLUME ×, ONE DEFINITION (`closed_hours`, pure, so that the pre-order review's map reads it without this module's
#: files): imported here for the kept series' readers
from openinterests.market.closed_hours import (USUAL_DAYS, USUAL_MIN, _hours, _median, _weekend,  # noqa: E402,F401
                                               hour_usd, volume_x, volume_x_kept)
