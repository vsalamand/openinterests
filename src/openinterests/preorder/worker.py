"""THE MAP'S WORKER (epic-pre-order-review, technical design 2.0.0: AD-31, AD-49, AD-65; contract `market_map`): one
thread of the decisions service, the only place the map's series are read. A review never reads, never waits for a read
and never builds: it asks `map`, which answers from memory or the cache and queues what is missing.

- THE MAP OF A COIN AT A CLOSE is built once, when first wanted after that close, kept in memory (`MEMO` coins, the least
  recently asked out) and in `<root>/preorder/map-cache/<coin>.json`, which a restart reads; every ticket on that coin,
  every account, shares it. Until it is built, the map one close old serves; with none, nothing (the review is pending).
- THE READS, each by the background reader « preorder » (`candles.BACKGROUND`), waited for in this thread under the
  background's one ceiling, deferred and never refused: the 1h series kept by Markets' pass brought to the close
  (`kept_candles.kept`, a tail when it stops before it), the 4h and Daily tails composed from those hours
  (`kept_candles.composing`, `daily_cache`), as spotting's run reads them; the funding kept per hour
  (`kept_series.funding_hours`, read only); the market's type from the newest capture. Nothing else: no account, no
  key, no order. Like every background reader, a read takes the shared minute's file lock (`SharedPacer`) for the time
  of one read and write of its window, never during a wait.
- THE LEVELS' SPENT STATE (AD-65): spotting's events when spotting judged that close for the coin; otherwise the
  worker's own run of `detect` in `<root>/preorder/spent/<coin>.json`, warmed once over the kept hours since the month's
  start, then advanced one close at a time.
- A BUILD THAT FAILS leaves the previous map serving and its error in `status`; the coin is retried at the next want, at
  most once a minute."""
from __future__ import annotations

import json
import os
import threading
import time
from collections import OrderedDict, deque
from pathlib import Path

from openinterests.preorder import map as pmap

H, DAY = pmap.H, pmap.DAY
#: THE BACKGROUND READER'S NAME (`candles.BACKGROUND`)
WHO = "preorder"
DIR = Path("preorder")
CACHE = DIR / "map-cache"
SPENT = DIR / "spent"
#: THE MAPS HELD IN MEMORY (AD-31)
MEMO = 32
#: A FAILED BUILD IS TRIED AGAIN AT MOST ONCE A MINUTE (AD-49)
RETRY_S = 60
#: THE DAILY HISTORY READ: the facts pass's and the history's (`interpretation.DAYS`)
DAILY_DAYS = 800
#: THE DAILY CANDLES `detect` JUDGES THE KEY LEVELS ON: spotting's run's (`scripts/machine/spotting.py`)
DETECT_DAILY_DAYS = 70
#: THE FUNDING HOURS READ FOR THE RATE IN FORCE
FUNDING_SPAN_MS = 3 * H


def _safe(coin: str) -> str:
    from openinterests.market.candles import _safe as safe
    return safe(coin)


def _replace(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(doc, sort_keys=True, default=str), encoding="utf-8")
    os.replace(tmp, path)


def _load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


class Reads:
    """THE WORKER'S READS (AD-49): files first, Hyperliquid only for what they lack, as « preorder » within the
    background's ceiling. `post`: Hyperliquid's info endpoint (tests pass a double)."""

    def __init__(self, root, *, clock=time.time, sleep=time.sleep, post=None):
        from openinterests.market import candle_tails, candles as cd, daily_cache
        from openinterests.market.kept_candles import composing
        self.root = Path(root)
        self._categories: tuple = (None, {})
        self.pacer = cd.pacer_for(root, WHO, clock=clock, sleep=sleep)
        kw = {} if post is None else {"post": post}

        def rest(coin, interval, start, end, **_k):
            return cd.read(coin, interval, start, end, pacer=self.pacer, **kw)
        self.read = composing(root, candle_tails.shadowed(root, rest), writer=WHO)
        self.daily_read = daily_cache.reader(root, self.read)

    def candles(self, coin: str, interval: str, now_ms: int):
        """The kept closed candles of `interval`, brought to the last close; why not, when they cannot be read."""
        from openinterests.market import candles as cd
        from openinterests.market.kept_candles import kept
        try:
            return kept(self.root, coin, interval, now_ms=now_ms, read=self.read, renew=False, writer=WHO)
        except cd.Unavailable as exc:
            return f"{interval} candles not read: {exc}"

    def daily(self, coin: str, now_ms: int):
        from openinterests.market import candles as cd
        try:
            return self.daily_read(coin, "1d", now_ms - DAILY_DAYS * DAY, now_ms, renew=False)
        except cd.Unavailable as exc:
            return f"Daily candles not read: {exc}"

    def funding(self, coin: str, close_ms: int) -> dict:
        """The funding kept per hour around the close. Read only: the coin is wanted by those who show it (its asset
        page's series, spotting's watched markets), never by the worker, which would add `fill`'s reads and a writer of
        `series/wanted.json` (adversarial review of 38cf7abe)."""
        from openinterests.market import kept_series
        return kept_series.funding_hours(self.root, coin, close_ms - FUNDING_SPAN_MS, close_ms)

    def sessions(self, coin: str, now_ms: int) -> "bool | None":
        """Whether the market's class counts sessions, the Outlook's rule (`interpretation.CLASS_OF`, `SESSIONS`) on
        Hyperliquid's type (`capture.category_of`) from the newest capture, as the history reads it
        (`account.context.sessions_of`, held equal by a test; not imported: the account's modules stay out of this
        process's reach); a type not read, None."""
        from openinterests.market import capture, interpretation
        hour = now_ms // H
        if self._categories[0] != hour:
            #: ONE CAPTURE DECODED PER HOUR for every map of that hour
            self._categories = (hour, (capture.latest(self.root, now_ms=now_ms) or {}).get("categories") or {})
        cls = interpretation.CLASS_OF.get(capture.category_of(coin, self._categories[1]))
        return None if cls is None else cls in interpretation.SESSIONS

    def spotting_events(self, coin: str, close_ms: int) -> "list | None":
        """Spotting's events of the coin since the month before's start, when spotting judged `close_ms` for it; else
        None."""
        from openinterests.ideas.strategies import levels as key_levels
        from openinterests.spotting import store
        state = store.markets(self.root).get(coin) or {}
        if int(state.get("last_close_ms") or 0) != close_ms:
            return None
        first = key_levels.period_start("Monthly", key_levels.period_start("Monthly", close_ms - H) - 1)
        return store.events_of(self.root, coin, first, close_ms)


def own_events(root, coin: str, close_ms: int, hours, daily) -> "list | str":
    """THE WORKER'S OWN RUN OF `detect` (AD-65): its state in `<root>/preorder/spent/<coin>.json`, warmed once over the
    kept hours since the month's start (or since the oldest hour kept), then advanced one close at a time; the events it
    found, the last 40 days kept. No funding is given: only the level events are judged."""
    from openinterests.ideas.strategies import levels as key_levels
    from openinterests.spotting import detect
    if isinstance(hours, str) or isinstance(daily, str):
        return "Levels not judged: their candles not read"
    if not hours:
        return "Levels not judged: no 1h candle kept"
    path = Path(root) / SPENT / f"{_safe(coin)}.json"
    doc = _load(path) or {}
    last = doc.get("last_close_ms")
    index = {int(k["t"]): i for i, k in enumerate(hours)}
    oldest = int(hours[0]["t"])
    if not isinstance(last, int) or last < oldest:
        #: WARMED ONCE: from the month's start, or from the oldest hour kept when the month began before it
        doc, last = {"state": {}, "events": []}, max(key_levels.period_start("Monthly", close_ms - H), oldest + H)
    if last >= close_ms:
        return [e for e in doc.get("events") or () if int(e["close_ms"]) <= close_ms]
    state, events = doc.get("state") or {}, list(doc.get("events") or ())
    days = daily[-DETECT_DAILY_DAYS:]
    #: A CLOSE WHOSE CANDLE IS NOT SERVED YET IS JUDGED LATER, never marked done unjudged (spotting's run's rule; review
    #: of 38cf7abe): the state goes as far as the newest hour kept; an hour missing inside the series is the venue's hole
    done = min(close_ms, int(hours[-1]["t"]) + H)
    for c in range(last + H, done + 1, H):
        i = index.get(c - H)
        if i is None:
            continue
        got, state = detect.detect(state, coin, hours[max(0, i - 1):i + 1], days, {}, c)
        events += got
    floor = close_ms - detect.SPENT_KEPT_MS
    events = [e for e in events if int(e["close_ms"]) >= floor]
    if done > last:
        _replace(path, {"coin": coin, "last_close_ms": done, "state": state, "events": events})
    return events


class Worker:
    """ONE THREAD OF THE DECISIONS SERVICE (AD-49). `map` is all a review calls: memory and files, never a read."""

    def __init__(self, root, *, reads: "Reads | None" = None, clock=time.time, sleep=time.sleep):
        self.root = Path(root)
        self.clock = clock
        self.reads = reads if reads is not None else Reads(root, clock=clock, sleep=sleep)
        self._memo: OrderedDict = OrderedDict()
        self._queue: deque = deque()
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: "threading.Thread | None" = None
        self._failed: dict = {}
        self._btc: tuple = (None, None)
        self._status = {"built": 0, "last_error": None, "last_build_s": None}

    # -- what a review asks -------------------------------------------------------------------------------------------

    def map(self, coin: str, now_ms: "int | None" = None) -> "dict | None":
        """THE MAP OF THE LAST CLOSE, else the one of the close before while it is built, else None (pending); the
        coin queued whenever the last close's map is not held. No read, no build, no wait."""
        now_ms = int(self.clock() * 1000) if now_ms is None else now_ms
        close = now_ms // H * H
        m = self._held(coin)
        if m is not None and m["close_ms"] == close:
            return m
        self.want(coin, close)
        return m if m is not None and m["close_ms"] == close - H else None

    def want(self, coin: str, close_ms: int) -> bool:
        """Queue the coin's map for `close_ms`, once; a coin whose build failed less than a minute ago waits."""
        with self._lock:
            if any(c == coin and t >= close_ms for c, t in self._queue):
                return False
            failed = self._failed.get(coin)
            if failed is not None and self.clock() - failed < RETRY_S:
                return False
            #: AN OLDER CLOSE STILL QUEUED FOR THE COIN is never built: the newer one replaces it
            self._queue = deque(j for j in self._queue if j[0] != coin)
            self._queue.append((coin, close_ms))
        self._wake.set()
        return True

    def status(self) -> dict:
        """For the day's digest: the queue's length, its oldest job's close, the maps built, the last error."""
        with self._lock:
            return dict(self._status, queue=len(self._queue),
                        oldest_close_ms=self._queue[0][1] if self._queue else None)

    # -- the memory and the cache -------------------------------------------------------------------------------------

    def _held(self, coin: str) -> "dict | None":
        with self._lock:
            m = self._memo.get(coin)
            if m is not None:
                self._memo.move_to_end(coin)
                return m
        m = _load(self.root / CACHE / f"{_safe(coin)}.json")
        if not isinstance(m, dict) or m.get("v") != pmap.VERSION or m.get("coin") != coin:
            return None
        self._remember(m)
        return m

    def _remember(self, m: dict) -> None:
        with self._lock:
            held = self._memo.get(m["coin"])
            if held is not None and held["close_ms"] > m["close_ms"]:
                return
            self._memo[m["coin"]] = m
            self._memo.move_to_end(m["coin"])
            while len(self._memo) > MEMO:
                self._memo.popitem(last=False)

    # -- the builds ---------------------------------------------------------------------------------------------------

    def _btc_series(self, close_ms: int, now_ms: int) -> dict:
        """BTC's 4h and Daily candles, read once per close for every map of that close."""
        if self._btc[0] != close_ms:
            self._btc = (close_ms, {"4h": self.reads.candles("BTC", "4h", now_ms), "1d": self.reads.daily("BTC", now_ms)})
        return self._btc[1]

    def series(self, coin: str, close_ms: int) -> dict:
        """Everything `map.build` reads for the coin at `close_ms`."""
        now_ms = int(self.clock() * 1000)
        hours = self.reads.candles(coin, "1h", now_ms)
        four = self.reads.candles(coin, "4h", now_ms)
        daily = self.reads.daily(coin, now_ms)
        events = self.reads.spotting_events(coin, close_ms)
        if events is None:
            events = own_events(self.root, coin, close_ms, hours, daily)
        return {"1h": hours, "4h": four, "1d": daily, "events": events,
                "funding": self.reads.funding(coin, close_ms),
                "btc": None if coin == "BTC" else self._btc_series(close_ms, now_ms),
                "sessions": self.reads.sessions(coin, now_ms)}

    def build(self, coin: str, close_ms: int) -> dict:
        """The coin's map at `close_ms`, built, held and written to the cache."""
        t0 = time.process_time()
        m = pmap.build(coin, close_ms, self.series(coin, close_ms))
        m["built_ms"] = int(self.clock() * 1000)
        self._remember(m)
        _replace(self.root / CACHE / f"{_safe(coin)}.json", m)
        with self._lock:
            self._status.update(built=self._status["built"] + 1, last_build_s=round(time.process_time() - t0, 3))
        return m

    def run_once(self) -> int:
        """Every job queued, oldest first; the maps built."""
        n = 0
        while True:
            with self._lock:
                if not self._queue:
                    return n
                coin, close_ms = self._queue[0]
            held = self._memo.get(coin)
            try:
                if held is None or held["close_ms"] < close_ms:
                    self.build(coin, close_ms)
                    n += 1
                with self._lock:
                    self._failed.pop(coin, None)
            except Exception as exc:                    # noqa: BLE001 — a build that fails never stops the thread
                with self._lock:
                    self._failed[coin] = self.clock()
                    self._status["last_error"] = f"{coin} {close_ms}: {type(exc).__name__}: {exc}"[:300]
            finally:
                with self._lock:
                    if self._queue and self._queue[0] == (coin, close_ms):
                        self._queue.popleft()

    # -- the thread ---------------------------------------------------------------------------------------------------

    def start(self) -> "Worker":
        """The thread, started once, a daemon: the service's stop ends it."""
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, name="preorder-map", daemon=True)
                self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(timeout=60)
            self._wake.clear()
            self.run_once()
