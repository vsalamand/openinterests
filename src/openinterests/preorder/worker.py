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
- THE FIRST MAP OF A COIN NOTHING SERVES (Vincent, 2026-12-23: « La revue doit être quasi instantanée. Sinon peu
  d'intérêt »; BTC's first review waited two minutes that day for the 5m read's room in the background's minute): a
  second thread builds it at once from the files alone (`Worker.first`), never a read, never a wait, at the last close
  or the one before as the hours kept allow; said `partial`, held in memory only, what it lacks « not read ». The whole
  one replaces it. The one wait of a review: this map, FIRST_WAIT_S at most, so that its first answer holds its rows.
- A BUILD THAT FAILS leaves the previous map serving and its error in `status`; the coin is retried at the next want, at
  most once a minute."""
from __future__ import annotations

import json
import os
import threading
import time
from collections import OrderedDict, deque
from pathlib import Path

from openinterests.preorder import given as gv, map as pmap

H, DAY = pmap.H, pmap.DAY
#: THE BACKGROUND READER'S NAME (`candles.BACKGROUND`)
WHO = "preorder"
#: THE FIRST MAPS' ROLE, a writer of the kept files only: it never spends (`Worker.files`)
FIRST = "preorder-first"
#: THE MOST A REVIEW WAITS FOR ITS COIN'S FIRST MAP (about 0.1 s to build): told « pending », the page asks again 3 s on
FIRST_WAIT_S = 1.0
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
#: THE FUNDING HOURS READ: the rate in force, and the 24 rates paid of its mean (design 2.1.0, AD-74)
FUNDING_SPAN_MS = 25 * H
#: THE CAPTURES' WINDOWS BEFORE THE CLOSE the open interest's change is read against (`columns.WINDOW_MS`)
OI_BEFORE_MS = {"1h": H, "4h": 4 * H, "24h": DAY}
#: THE PREDICTED FUNDING'S READS LOOKED AT (design 2.5.0, AD-94): those of the last 10 minutes, the facts' own bound
#: (`facts.PREDICTED_STALE_MS`): an older rate is not read
PREDICTED_WITHIN_MS = 10 * 60_000
#: THE WEEK'S FINE CANDLES WITHOUT ROOM: asked again after so many seconds at most
WEEK_ASK_S = 2


def reads_profiles() -> bool:
    """WHETHER THE PACKAGED CATALOGUE VERSION READS THE PROFILES (design 2.8.0, AD-111: `reads.profiles`, as
    `reads.predicted_funding`): the fine candles are read only then; a person's version is built on the packaged one
    and reads what it reads."""
    return reads_source("profiles")


def reads_source(source: str) -> bool:
    """Whether the packaged catalogue version reads `source` (`reads` of its document: S6's profiles, S7's Hyperliquid
    flow, accounts ratio and DVOL, design 2.8.0)."""
    from openinterests.preorder import catalogue
    return catalogue.load().reads(source)


def nearest_capture(root, target_ms: int, *, not_after: bool = False) -> "dict | None":
    """THE ONE CAPTURE NEAREST `target_ms` within ±10 minutes (`capture.ADMITTED_MS`; the earlier at equal distance),
    the times compared before any line is decoded — one decode. `not_after` (design 2.4.0, AD-87: a spotted event's
    typical order reads no price after its close): only a capture at or before `target_ms`."""
    from openinterests.market import capture as cap
    best = None
    for day in sorted({cap._day(target_ms - cap.ADMITTED_MS), cap._day(target_ms + cap.ADMITTED_MS)}):
        path = Path(root) / f"{cap.PREFIX}{day}{cap.SUFFIX}"
        if not path.exists():
            continue
        for t, decode in cap._indexed(path):
            if not_after and t > target_ms:
                continue
            key = (abs(t - target_ms), t)
            if key[0] <= cap.ADMITTED_MS and (best is None or key < best[0]):
                best = (key, decode)
    return None if best is None else best[1]()


def _premium_of(values) -> "str | None":
    """Mark ÷ oracle − 1 of one captured context; None when either is not a positive number."""
    from decimal import Decimal, InvalidOperation
    from openinterests.market import capture as cap
    try:
        mark, oracle = Decimal(values[cap.MARK]), Decimal(values[cap.ORACLE])
    except (TypeError, IndexError, InvalidOperation):
        return None
    return None if mark <= 0 or oracle <= 0 else str(mark / oracle - 1)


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
    background's ceiling. `post`: Hyperliquid's info endpoint (tests pass a double). `who` and `not_after` (design
    2.4.0, AD-87): spotting's run reads as « spotting », the kept files' writer role its own, and no capture after the
    close.

    `within` and `until` (spotting's run, incident of 2026-12-21: three runs held 10 minutes by a review whose 5m read,
    weight 88, never found room under the background's ceiling while Markets' pass read 130 to 190 a minute): a
    Hyperliquid read waits `within` seconds at most for its room (`cd.Deferred` past it), and no read outside the files
    starts once the clock reaches `until`; either way that series is « not read », never a wait without end — a read
    refused by `until` never recorded as Binance's or Deribit's failure (`outside.Refused`). `timeout`: one outside
    page's socket timeout (`outside.TIMEOUT_S` when None). All None, the decisions service's worker: as before.

    `awaited`: what a trader waits for, spent in the review's own room (`candles.review_pacer`);
    `whole`: in that room, else in the background's (`candles.AwaitedPacer`)."""

    def __init__(self, root, *, clock=time.time, sleep=time.sleep, post=None, who: str = WHO,
                 not_after: bool = False, get=None, within: "float | None" = None, until: "float | None" = None,
                 timeout: "float | None" = None, awaited: bool = False,
                 whole: bool = False):
        from openinterests.market import candle_tails, candles as cd, daily_cache
        from openinterests.market.kept_candles import composing
        #: S7'S READS OUTSIDE HYPERLIQUID (Binance's ratio, Deribit's DVOL): `outside`'s GET, a double in tests
        self._get = get
        self.timeout = timeout
        self.root = Path(root)
        self.who, self.not_after = who, not_after
        self._clock, self.until = clock, until
        self._categories: tuple = (None, {})
        #: S2'S READS, KEPT FOR EVERY COIN (design 2.1.0): the facts pass's document while its files do not change; the
        #: captures of a close and those a window before it; each hour's premiums over the 7 days
        self._facts: tuple = (None, {})
        #: S5'S D11 (AD-95): the facts pass's hours file's stamp and its hours by coin
        self._hours: tuple = (None, {})
        self._captures: tuple = (None, {})
        #: THE LAST CAPTURE BEFORE A CLOSE, its contexts by coin (`funding`)
        self._before: tuple = (None, {})
        self._premiums: dict = {}
        #: S5'S PREDICTED FUNDING (AD-94): the kept file's stamp and its rates by read time
        self._predicted: tuple = (None, {})
        #: S7'S HYPERLIQUID FLOW (AD-117): the collector's file's stamp and its document
        self._hl_flow: tuple = (False, None)
        self.pacer = cd.review_pacer(root, clock=clock, sleep=sleep) if awaited else \
            cd.AwaitedPacer(self.root / "reads", who, clock=clock, sleep=sleep) if whole else \
            cd.pacer_for(root, who, clock=clock, sleep=sleep, within=within)
        kw = {} if post is None else {"post": post}

        def rest(coin, interval, start, end, **_k):
            if self._past():
                raise cd.Unavailable("the review's time is over")
            return cd.read(coin, interval, start, end, pacer=self.pacer, **kw)
        self.read = composing(root, candle_tails.shadowed(root, rest), writer=who)
        self.daily_read = daily_cache.reader(root, self.read)

    def _past(self) -> bool:
        return self.until is not None and self._clock() >= self.until

    def _why(self, exc) -> str:
        from openinterests.market import candles as cd
        if isinstance(exc, cd.Deferred):
            return f"no room in the background's minute within {self.pacer.within:g} s"
        return str(exc)

    def _outside_get(self):
        """`outside`'s GET (a double in tests) at this reader's timeout, refused once `until` is reached: the kept file
        then stands as it is, nothing recorded (`outside.Refused`)."""
        from openinterests.preorder import outside
        if self._get is not None:
            get = self._get
        elif self.timeout is not None:
            def get(url):
                return outside._get(url, timeout=self.timeout)
        else:
            get = outside._get

        def bounded(url):
            if self._past():
                raise outside.Refused("the review's time is over")
            return get(url)
        return bounded

    def candles(self, coin: str, interval: str, now_ms: int, since_ms: "int | None" = None):
        """The kept closed candles of `interval`, brought to the last close (from `since_ms` at least); why not, when they
        cannot be read."""
        from openinterests.market import candles as cd
        from openinterests.market.kept_candles import kept
        self.later = None
        try:
            return kept(self.root, coin, interval, now_ms=now_ms, read=self.read, renew=False, writer=self.who,
                        since_ms=since_ms)
        except (cd.Unavailable, cd.Deferred) as exc:
            #: NO ROOM WITHIN ITS BOUND: the seconds still to wait, for a caller that asks again (`Worker._week`)
            self.later = exc.seconds if isinstance(exc, cd.Deferred) else None
            return f"{interval} candles not read: {self._why(exc)}"

    def hl_flow(self, coin: str, close_ms: int):
        """S7, AD-117: the coin's Hyperliquid flow from the collector's file, read again only when it changed; a string
        when « HL flow » is not read, None when the coin is not collected."""
        from openinterests.market import hl_flow
        path = self.root / hl_flow.FILE
        try:
            stamp = path.stat().st_mtime_ns
        except OSError:
            stamp = None
        if self._hl_flow[0] != stamp:
            self._hl_flow = (stamp, hl_flow.load(self.root))
        return hl_flow.window(self._hl_flow[1], coin, close_ms)

    def ratio(self, coin: str, close_ms: int):
        """S7, AD-118: Binance's hourly accounts ratio of the coin, kept and renewed at most once an hour; None when
        Binance lists no contract for it."""
        from openinterests.preorder import outside
        return outside.ratio(self.root, coin, close_ms, get=self._outside_get())

    def dvol(self, coin: str, close_ms: int):
        """S7, AD-119: Deribit's hourly DVOL of BTC or ETH, kept and renewed at most once an hour; None otherwise."""
        from openinterests.preorder import outside
        return outside.dvol(self.root, coin, close_ms, get=self._outside_get())

    def daily(self, coin: str, now_ms: int):
        from openinterests.market import candles as cd
        try:
            return self.daily_read(coin, "1d", now_ms - DAILY_DAYS * DAY, now_ms, renew=False)
        except (cd.Unavailable, cd.Deferred) as exc:
            return f"Daily candles not read: {self._why(exc)}"

    def funding(self, coin: str, close_ms: int) -> dict:
        """The funding kept per hour around the close. Read only: the coin is wanted by those who show it (its asset
        page's series, spotting's watched markets), never by the worker, which would add `fill`'s reads and a writer of
        `series/wanted.json` (adversarial review of 38cf7abe)."""
        from openinterests.market import capture as cap, kept_series
        got = kept_series.funding_hours(self.root, coin, close_ms - FUNDING_SPAN_MS, close_ms)
        if close_ms not in got["in_force"]:
            #: A COIN NOBODY SHOWED BEFORE (Vincent, xyz:GOOGL, 2026-12-23, 20:00 UTC: « Checking… Funding »): the rate in
            #: force as `kept_series.keep_in_force` takes it, from the last capture before the hour, which holds every coin
            if self._before[0] != close_ms:
                c = nearest_capture(self.root, close_ms - 1, not_after=True)
                near = c is not None and close_ms - int(c["t_ms"]) <= kept_series.IN_FORCE_BEFORE_MS
                self._before = (close_ms, (c.get("ctx") or {}) if near else {})
            v = self._before[1].get(coin)
            if v and v[cap.FUNDING] not in (None, ""):
                got["in_force"][close_ms] = v[cap.FUNDING]
        return got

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

    # -- S2: flows, open interest, premium, the market's listing (design 2.1.0, AD-72 to AD-75) ----------------------

    def flow(self, coin: str) -> "dict | str":
        """THE FACTS PASS'S ROW OF THE COIN AS THE ASSET PAGE READS IT (AD-72): `markets-facts.json` with spotting's newer
        closed-hour rows (`markets_facts.with_closed_hours`), `{row, t_ms}`; read again only when one of the two files
        changed. Files only."""
        from openinterests.market import markets_facts
        key = []
        for p in (self.root / markets_facts.FILE, self.root.joinpath(*markets_facts.CLOSED_HOURS)):
            try:
                st = p.stat()
                key.append((st.st_mtime_ns, st.st_size))
            except OSError:
                key.append(None)
        if self._facts[0] != tuple(key):
            self._facts = (tuple(key), markets_facts.with_closed_hours(markets_facts.load(self.root), self.root))
        doc = self._facts[1]
        row = (doc.get("markets") or {}).get(coin)
        at = (doc.get("at") or {}).get(coin) if "at" in doc else doc.get("t_ms")
        if not row or at is None:
            return "no row of the facts pass for the coin"
        return {"row": row, "t_ms": int(at)}

    def flow_hours(self, coin: str) -> "dict | str":
        """D11'S KEPT HOURS OF THE COIN (design 2.5.0, AD-95): the facts pass's `markets-facts-hours.json`, `{t_ms,
        delta}`, parsed again only when the file changed (`_hours`, replaced whole). Files only."""
        from openinterests.market import markets_facts
        try:
            st = (self.root / markets_facts.HOURS_FILE).stat()
        except OSError:
            return "the facts pass's hours not kept"
        stamp, kept = self._hours
        if stamp != (st.st_mtime_ns, st.st_size):
            kept = markets_facts.load_hours(self.root)
            self._hours = ((st.st_mtime_ns, st.st_size), kept)
        return kept.get(coin) or "no hours of the facts pass for the coin"

    def _captures_of(self, close_ms: int) -> dict:
        """The capture nearest the close and those a window before it, decoded once per close for every coin."""
        if self._captures[0] != close_ms:
            now = nearest_capture(self.root, close_ms, not_after=self.not_after)
            got = {"now": now}
            if now is not None:
                #: THE WINDOWS BEFORE, AS THE DECISIONS SERVICE READS THEM (adversarial review of 082a30a3): 50 minutes
                #: before the close at the latest, never after it; bounded by `now`'s own time, they would slide with
                #: the captures' jitter
                got.update({w: nearest_capture(self.root, int(now["t_ms"]) - ms) for w, ms in OI_BEFORE_MS.items()})
            self._captures = (close_ms, got)
        return self._captures[1]

    def oi(self, coin: str, close_ms: int) -> "dict | str":
        """THE OPEN INTEREST (AD-73): the capture nearest the close and those 1h, 4h and 24h before it, in contracts,
        with the mark now — the OI tile's own reads. The capture holds every dex's markets (`perpDexs`), the stock
        perps included (design 2.1.0 §9, checked): no other venue read, none paced here; a coin it lacks, not read."""
        from openinterests.market import capture as cap
        caps = self._captures_of(close_ms)
        now = caps.get("now")
        values = None if now is None else (now.get("ctx") or {}).get(coin)
        if values is None or values[cap.OI] is None:
            return "no capture of the coin by the close"
        before = {}
        for w in OI_BEFORE_MS:
            v = ((caps.get(w) or {}).get("ctx") or {}).get(coin)
            if v is not None and v[cap.OI] is not None:
                before[w] = v[cap.OI]
        return {"source": "Hyperliquid", "t_ms": int(now["t_ms"]), "now": values[cap.OI], "mark": values[cap.MARK],
                "before": before}

    def premium(self, coin: str, close_ms: int) -> "dict | str":
        """THE PREMIUM'S 7 DAYS (AD-74): mark ÷ oracle − 1 at the capture nearest each close of the 168 hours before
        `close_ms`, and at the close; each hour decoded once for every coin, the hours older than the 7 days dropped."""
        hours = [close_ms - i * H for i in range(1, pmap.PREMIUM_HOURS + 1)]
        for h in [close_ms, *hours]:
            if h not in self._premiums:
                c = nearest_capture(self.root, h, not_after=self.not_after)
                self._premiums[h] = None if c is None else {
                    "t_ms": int(c["t_ms"]), "ctx": {k: _premium_of(v) for k, v in (c.get("ctx") or {}).items()}}
        floor = close_ms - pmap.PREMIUM_HOURS * H
        for h in [h for h in self._premiums if h < floor]:
            del self._premiums[h]
        now = self._premiums.get(close_ms)
        if now is None or (now["ctx"].get(coin)) is None:
            return "no capture of the coin at the close"
        got = [x for x in ((self._premiums.get(h) or {}).get("ctx", {}).get(coin) for h in hours) if x is not None]
        return {"now": now["ctx"][coin], "t_ms": now["t_ms"], "hours": got}

    def predicted(self, coin: str, at_ms: int) -> "dict | None":
        """THE PREDICTED FUNDING AT `at_ms` (design 2.5.0, AD-94): Hyperliquid's hourly rate for the hour under way,
        as the newest read at or before `at_ms` kept it (`capture.keep_predicted`, after each capture), within
        `PREDICTED_WITHIN_MS`: `{rate, t_ms, age_ms}`, its age judged at `at_ms` (the review's instant, a typical
        order's event close); None when no read of the window holds the coin. No read of its own: the kept file only,
        parsed once per change (`_predicted`, replaced whole, never changed in place: the web's threads share it)."""
        from openinterests.market import capture as cap
        path = Path(self.root) / cap.PREDICTED_FILE
        try:
            st = path.stat()
        except OSError:
            return None
        stamp, kept = self._predicted
        if stamp != (st.st_mtime_ns, st.st_size):
            kept = cap.predicted_kept(self.root)
            self._predicted = ((st.st_mtime_ns, st.st_size), kept)
        times = [t for t in kept if at_ms - PREDICTED_WITHIN_MS < t <= at_ms]
        if not times:
            return None
        t = max(times)
        rate = kept[t].get(coin)
        return None if rate is None else {"rate": str(rate), "t_ms": int(t), "age_ms": int(at_ms) - int(t)}

    def listing(self, coin: str, now_ms: int) -> dict:
        """`{perps_market, spot_market, type}`: Binance lists a perps contract for it (Markets' list,
        `binance.facts_symbol`); a spot venue reads it (Binance spot's pair, or Coinbase's collected trades); its type
        from the newest capture (`capture.category_of`), as the Market data column judges whether pressure applies."""
        from openinterests.market import binance, capture
        from openinterests.market.spot import live
        self.sessions(coin, now_ms)
        return {"perps_market": binance.facts_symbol(coin) is not None,
                "spot_market": binance.facts_spot_symbol(coin) is not None or coin in live.COLLECTED,
                "type": capture.category_of(coin, self._categories[1])}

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


def own_events(root, coin: str, close_ms: int, hours, daily, *, keep: bool = True) -> "list | str":
    """THE WORKER'S OWN RUN OF `detect` (AD-65): its state in `<root>/preorder/spent/<coin>.json`, warmed once over the
    kept hours since the month's start (or since the oldest hour kept), then advanced one close at a time; the events it
    found, the last 40 days kept. No funding is given: only the level events are judged. `keep=False`: the state on disk
    read, never advanced (candles an account's page gave, `Worker._page_series`)."""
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
    if keep and done > last:
        _replace(path, {"coin": coin, "last_close_ms": done, "state": state, "events": events})
    return events


class Worker:
    """THE DECISIONS SERVICE'S MAPS (AD-49), one thread for the whole ones, one for the first ones. `map` is all a review calls: memory and files, never a read."""

    def __init__(self, root, *, reads: "Reads | None" = None, files: "Reads | None" = None,
                 weeks: "Reads | None" = None, clock=time.time, sleep=time.sleep):
        self.root = Path(root)
        self.clock = clock
        self.sleep = sleep
        self.reads = reads if reads is not None else Reads(root, clock=clock, sleep=sleep, whole=True)
        #: THE DAY'S FINE CANDLES, IN A ROOM OF THEIR OWN (Winston's review of 2026-12-23: behind the background's readers,
        #: which have no queue, a read of 28 waited 95 s at the median): the trader waits for them (`_day`)
        self.days = self.reads if reads is not None else Reads(root, clock=clock, sleep=sleep, awaited=True)
        #: THE WEEK'S FINE CANDLES, READ STEPPING ASIDE: no wait inside the pacer, a day asked meanwhile goes first (`_week`)
        self.weeks = weeks if weeks is not None else reads if reads is not None else \
            Reads(root, clock=clock, sleep=sleep, within=0)
        #: THE FIRST MAPS' READS, THE FILES ALONE: `until` always past, so nothing is asked outside nor recorded as
        #: refused. Its own instance and its own writer's role: the two threads, woken together, share no cache under way
        #: nor the temporary file of a tail both compose (review of 7f050f67)
        self.files = files if files is not None else Reads(root, clock=clock, sleep=sleep, until=0, who=FIRST) \
            if reads is None else None
        self._firsts: deque = deque()
        self._wake_first = threading.Event()
        self._memo: OrderedDict = OrderedDict()
        self._queue: deque = deque()
        self._lock = threading.Lock()
        #: A MAP SERVED OR A FIRST ONE ENDED, said to the reviews waiting for it (`map`)
        self._served = threading.Condition(self._lock)
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: "threading.Thread | None" = None
        self._failed: dict = {}
        #: THE LAST PAGE OPENED, `(coin, close)`, its day to read; each coin's close whose day was asked (`_days`)
        self._opened: "tuple | None" = None
        self._dayed: dict = {}
        self._btc: dict = {}
        #: WHAT EACH ACCOUNT'S PAGE READ ITSELF (`given`), by `(account, coin)`, the last opened last; the maps to build
        #: from it, on the first maps' thread
        self._given: OrderedDict = OrderedDict()
        self._pages: deque = deque()
        self._btc_kept: tuple = (None, None)
        self._status = {"built": 0, "last_error": None, "last_build_s": None}

    # -- what a review asks -------------------------------------------------------------------------------------------

    def map(self, coin: str, now_ms: "int | None" = None, who: "str | None" = None) -> "dict | None":
        """THE MAP OF THE LAST CLOSE, else the one of the close before while it is built, else None (pending); the
        coin queued whenever the last close's whole map is not held, its first one too when nothing serves, and
        waited for FIRST_WAIT_S at most (the threads started). No read, no build. `who`: the account's own map first,
        built from the candles its page gave; while its page is asked for them, nothing is queued, and what serves
        meanwhile is `partial`: the page asks again."""
        now_ms = int(self.clock() * 1000) if now_ms is None else now_ms
        close = now_ms // H * H
        m, due = self._page_map(who, coin, close)
        if m is not None and m["close_ms"] == close:
            return m
        kept, m = m, self._held(coin)
        if m is not None and m["close_ms"] == close and not m.get("partial") and not self._flows_since(m):
            return m
        if not due:
            self.want(coin, close)
        if due and kept is not None:
            return dict(kept, partial=True)
        if m is not None and m["close_ms"] in (close, close - H):
            return dict(m, partial=True) if due else m
        if self.files is not None:
            with self._lock:
                if (coin, close) not in self._firsts:
                    self._firsts.append((coin, close))
            self._wake_first.set()
            if self._thread is not None:
                def served():
                    m = self._memo.get(coin)
                    return m if m is not None and m["close_ms"] in (close, close - H) else None
                with self._served:
                    self._served.wait_for(lambda: served() or (coin, close) not in self._firsts, FIRST_WAIT_S)
                    return served()
        return None

    def live(self, coin: str, now_ms: int) -> dict:
        """WHAT THE REVIEW READS AS OF ITS OWN INSTANT, never the map's close (design 2.5.0, AD-94): the predicted
        funding, and the liquidations by price for a version that reads them (AD-124). A failed read is None (the fact
        says « not read » or falls back), never a failed review."""
        try:
            predicted = self.reads.predicted(coin, now_ms)
        except Exception:                               # noqa: BLE001 — not read, said by the fact
            import logging
            logging.getLogger(__name__).warning("the predicted funding of %s not read", coin, exc_info=True)
            predicted = None
        out = {"predicted": predicted}
        if reads_source("liquidations"):
            #: THE LIQUIDATIONS BY PRICE (S9, AD-124): the document the pull keeps, None when the market has none. One
            #: dated after the instant is never read: an event's typical order, reviewed minutes after its close, would
            #: read a later price (AD-87); no earlier one is kept, so the fact is then not applicable there
            from openinterests.market import oi_levels
            doc = oi_levels.load(self.root, coin)
            out["liquidations"] = doc if doc is not None and doc["as_of_ms"] <= now_ms else None
        return out

    # -- what an account's page gives ------------------------------------------------------------------------------------

    def needs(self, who: str, coin: str) -> list:
        """THE CANDLES THE ACCOUNT'S PAGE IS ASKED TO READ for the review of `coin` (`given.lacks`), none when a whole map
        of the last close is held. Not answered within `given.ANSWER_S`, the server reads the day itself (`opened`)."""
        if self.files is None or not reads_profiles():
            return []
        now = self.clock()
        close = int(now * 1000) // H * H
        held = self._held(coin)
        if held is not None and held["close_ms"] == close and not held.get("partial"):
            return []
        with self._lock:
            page = self._given.get((who.lower(), coin))
            if page is not None and page.map is not None and page.map["close_ms"] == close:
                return []
        btc = self._btc_last(coin)
        with self._lock:
            page = self._given.setdefault((who.lower(), coin), gv.Page())
            self._given.move_to_end((who.lower(), coin))
            while len(self._given) > gv.MOST:
                self._given.popitem(last=False)
            if page.failed == close:
                return []
            bodies = gv.lacks(page, coin, close, btc)
            page.asked = (close, page.asked[1] if page.asked[0] == close else now, bodies)
            late = bool(bodies) and now - page.asked[1] > gv.ANSWER_S
        if late:
            self.opened(coin)
        return bodies

    def take(self, who: str, coin: str, answers) -> bool:
        """THE CANDLES THE PAGE READ, `[[the body named, its rows], …]`: only those the desk named to this account; its map
        queued once nothing lacks. False: nothing taken."""
        from openinterests.market import candles as cd
        key, close = (who.lower(), coin), int(self.clock() * 1000) // H * H
        with self._lock:
            page = self._given.get(key)
            asked = list(page.asked[2]) if page is not None and page.asked[0] == close else []
        got = []
        for a in answers if isinstance(answers, list) else ():
            if not isinstance(a, list) or len(a) != 2 or a[0] not in asked:
                continue
            asked.remove(a[0])                          # each body answered once
            try:
                got.append((a[0], gv.parsed(*a)))
            except cd.Unavailable as exc:
                self._said(f"{coin} {close}, page: {exc}")
        if not got:
            return False
        btc = self._btc_last(coin)
        with self._lock:
            #: UNDER THE LOCK, STILL ASKED: two windows giving the same tail together, the second one left out
            named = list(page.asked[2])
            for body, rows in got:
                if body in named:
                    named.remove(body)
                    gv.take(page, body, rows)
            page.asked = (page.asked[0], page.asked[1], named)
            #: BTC'S HOUR TOO: without it, its state would be a 4h candle late and nothing would say so
            whole = page.gave_ms != close and not gv.lacks(page, coin, close, btc)
            if whole:
                page.gave_ms = close
                self._pages.append((key, close))
        if whole:
            self._outside_page(key, close)
            self._wake_first.set()
        return True

    def _btc_last(self, coin: str) -> "int | None":
        """The last hour kept of BTC for another coin's review, its file read again only when it changed."""
        from openinterests.market.kept_candles import _path, stored
        if coin == "BTC":
            return None
        try:
            stamp = _path(self.root, "BTC", "1h").stat().st_mtime_ns
        except OSError:
            return None
        if self._btc_kept[0] != stamp:
            rows = stored(self.root, "BTC", "1h")
            self._btc_kept = (stamp, rows[-1]["t"] if rows else None)
        return self._btc_kept[1]

    def _said(self, why: str) -> None:
        with self._lock:
            self._status["last_error"] = why[:300]

    def _page_map(self, who, coin: str, close: int) -> "tuple[dict | None, bool]":
        """`(the account's own map or None, whether its page's candles or the map built of them are due)`."""
        with self._lock:
            page = self._given.get((who.lower(), coin)) if who else None
            if page is None or page.failed == close:
                return None, False
            m = page.map
        if m is not None and m["close_ms"] == close:
            if not m.get("partial") and self._flows_since(m):
                self._again((who.lower(), coin), close)
            return m, False
        m = m if m is not None and m["close_ms"] == close - H else None
        now = self.clock()
        asked = page.asked[0] == close and page.asked[2] and now - page.asked[1] <= gv.ANSWER_S
        turn = page.gave_ms == close - H and now * 1000 - close <= gv.TURN_S * 1000
        return m, bool(page.gave_ms == close or asked or turn)

    def _again(self, key: tuple, close: int) -> None:
        with self._lock:
            if (key, close) not in self._pages:
                self._pages.append((key, close))
        self._wake_first.set()

    def _outside_page(self, key: tuple, close: int) -> None:
        """BINANCE'S RATIO AND DERIBIT'S DVOL, which spend nothing of Hyperliquid's minute, read beside the account's map;
        built again once they ended, read or not."""
        def read():
            for name in ("ratio", "dvol"):
                if reads_source(name):
                    try:
                        getattr(self.reads, name)(key[1], close)
                    except Exception:                   # noqa: BLE001 — « not read », said by the map from the file
                        pass
            with self._lock:
                page = self._given.get(key)
                if page is not None:
                    page.outside = close
            self._again(key, close)
        threading.Thread(target=read, name="preorder-outside", daemon=True).start()

    def _page_series(self, page, coin: str, close: int) -> "dict | None":
        """`map.build`'s series from the page's candles and the kept files, nothing read nor written; None when the two do
        not meet (`given.hours_of`)."""
        from openinterests.market import daily_cache
        from openinterests.market.kept_candles import stored
        f, now_ms = self.files, min(int(self.clock() * 1000), close + H - 1)
        fine = {name: [k for k in page.rows[iv] if k["t"] >= since]
                for name, (iv, since) in pmap.fine_needs(close).items()}

        def of(c, later):
            """One coin's hours, 4h and Daily, the kept ones carried by `later`, its hours since."""
            days = ((daily_cache._load(self.root, c) or {}).get("rows") or [])[-DAILY_DAYS:]
            return {"4h": gv.carried(stored(self.root, c, "4h"), later, pmap.H4, close),
                    "1d": gv.carried(days, later, DAY, close)}
        #: EACH FINE SERIES HELD TO THE HOURS KEPT, the one that reaches furthest back carrying them
        kept_hours, hours = stored(self.root, coin, "1h"), None
        since = {name: at for name, (_iv, at) in pmap.fine_needs(close).items()}
        for name in sorted(fine, key=since.get, reverse=True):
            hours = gv.hours_of(kept_hours, fine[name], close, since[name])
            if hours is None:
                return None
        own = of(coin, hours)
        if not own["4h"] or not own["1d"]:
            return None                                 # a series no file holds: the server's own reads fetch it
        s = {"1h": hours, **own, "events": f.spotting_events(coin, close), "fine": fine,
             "premium": "not read yet", "funding": f.funding(coin, close), "sessions": f.sessions(coin, now_ms),
             "flow": f.flow(coin), "flow_hours": f.flow_hours(coin), "oi": f.oi(coin, close), "btc": None,
             **f.listing(coin, now_ms)}
        if coin != "BTC":
            kept = stored(self.root, "BTC", "1h")
            s["btc"] = of("BTC", kept + [k for k in page.rows.get("BTC", ()) if not kept or k["t"] > kept[-1]["t"]])
        if s["events"] is None:
            s["events"] = "not read yet"
        for source in ("hl_flow", "ratio", "dvol"):
            if reads_source(source):
                s[source] = getattr(f, source)(coin, close)
        return s

    def page(self, key: tuple, close: int) -> None:
        """THE ACCOUNT'S OWN MAP, held in its page alone: served as soon as built, then again with what takes longer;
        `partial` while Binance's or Deribit's read is under way."""
        with self._lock:
            page = self._given.get(key)
            if page is None or page.gave_ms != close:
                return
        coin = key[1]
        s = self._page_series(page, coin, close)
        if s is None:
            raise ValueError("the page's candles do not meet the kept ones")

        def serve(partial):
            m = dict(pmap.build(coin, close, s), built_ms=int(self.clock() * 1000), partial=partial)
            with self._lock:
                page.map = m
                self._served.notify_all()
        if page.map is None or page.map["close_ms"] != close:
            serve(True)
        s["premium"] = self.files.premium(coin, close)
        if s["events"] == "not read yet":
            s["events"] = own_events(self.root, coin, close, s["1h"], s["1d"], keep=False)
        serve(page.outside != close)

    def run_pages(self) -> None:
        """Every account's map due, in order; one that fails: that close's review is the server's own reads again."""
        while True:
            with self._lock:
                if not self._pages:
                    return
                key, close = self._pages.popleft()
            try:
                self.page(key, close)
            except Exception as exc:                    # noqa: BLE001 — a build that fails never stops the thread
                self._said(f"{key[1]} {close}, page: {type(exc).__name__}: {exc}")
                with self._lock:
                    page = self._given.get(key)
                    if page is not None:
                        #: NOTHING OF IT KEPT: the next close asks for the whole again
                        page.failed, page.map, page.rows, page.begun = close, None, {}, {}

    def opened(self, coin: str) -> None:
        """A SIGNED ACCOUNT HAS THE COIN'S PAGE OPEN and its browser did not give the candles (`needs`): the day's read by
        the server while the chart is, once a close, the last page's only. NEVER ITS MAP: built at the hour's turn by a page left open, it
        would hold the flows of the close before for the whole hour (review of 00b826f0)."""
        close = int(self.clock() * 1000) // H * H
        with self._lock:
            if self._dayed.get(coin, -1) >= close:
                return
            self._opened = (coin, close)
        self._wake.set()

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

    def _flows_since(self, m: dict) -> bool:
        """HAS THE FACTS PASS VALUED THE COIN ON THE MAP'S CLOSE SINCE IT WAS BUILT (Vincent's review of 2026-12-23,
        12:49 UTC: its flows « not read » for the rest of the hour)? Its map is then built again, once a close, from the
        same candles; served meanwhile. Files only, parsed once per change."""
        for key in ("flow", "flow_hours"):              # spotting's row may come before the pass's hours
            if ((m.get(key) or {}).get("t_ms") or 0) < m["close_ms"]:
                got = getattr(self.reads, key)(m["coin"])
                if isinstance(got, dict) and (got.get("t_ms") or 0) >= m["close_ms"]:
                    return True
        return False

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
            if held is not None and (held["close_ms"] > m["close_ms"] or m.get("partial") and not held.get("partial")
                                     and held["close_ms"] >= m["close_ms"]):
                return                                  # a newer one, or the whole one before its partial one
            self._memo[m["coin"]] = m
            self._memo.move_to_end(m["coin"])
            while len(self._memo) > MEMO:
                self._memo.popitem(last=False)
            self._served.notify_all()

    # -- the builds ---------------------------------------------------------------------------------------------------

    def _btc_series(self, close_ms: int, now_ms: int) -> dict:
        """BTC's 4h and Daily candles, read once per close for every map of that close."""
        if self._btc.get("close_ms") != close_ms:
            self._btc = {"close_ms": close_ms, "4h": self.reads.candles("BTC", "4h", now_ms),
                         "1d": self.reads.daily("BTC", now_ms)}
        return {u: self._btc[u] for u in ("4h", "1d")}

    def _first_series(self, coin: str, close_ms: int) -> "tuple[int, dict] | None":
        """WHAT THE FILES HOLD FOR A FIRST MAP: `(its close, map.build's series)`, the last close when the hours kept
        reach it, else the one before (the map one close old already serves); None when they reach neither. The premium
        and the levels' spent state of a coin spotting does not judge take longer (168 captures, the month's hours):
        « not read yet » here, `first` adds them."""
        f = self.files
        for close in (close_ms, close_ms - H):
            #: AS OF THAT CLOSE'S OWN HOUR: its candles are then all kept, nothing newer looked for
            now_ms = min(int(self.clock() * 1000), close + H - 1)
            hours = f.candles(coin, "1h", now_ms)
            if not isinstance(hours, str):
                break
        else:
            return None
        s = {"1h": hours, "4h": f.candles(coin, "4h", now_ms), "1d": f.daily(coin, now_ms),
             "events": f.spotting_events(coin, close), "fine": None, "premium": "not read yet",
             "funding": f.funding(coin, close), "sessions": f.sessions(coin, now_ms),
             "btc": None if coin == "BTC" else {"4h": f.candles("BTC", "4h", now_ms), "1d": f.daily("BTC", now_ms)},
             "flow": f.flow(coin), "flow_hours": f.flow_hours(coin), "oi": f.oi(coin, close),
             **f.listing(coin, now_ms)}
        if s["events"] is None:
            s["events"] = "not read yet"
        if reads_profiles():
            #: AS OF THE CLOSE, not of now: a day read before the last 5m close still serves (the architect's round 4)
            s["fine"] = {name: f.candles(coin, interval, close, since)
                         for name, (interval, since) in pmap.fine_needs(close).items()}
        for source in ("hl_flow", "ratio", "dvol"):
            if reads_source(source):
                s[source] = getattr(f, source)(coin, close)
        return close, s

    def first(self, coin: str, close_ms: int) -> None:
        """THE FIRST MAP OF A COIN NOTHING SERVES, served as soon as built, then again with what took longer; `partial`
        until the whole one, never written to the cache."""
        got = self._first_series(coin, close_ms)
        if got is None:
            return
        close, s = got

        def serve():
            self._remember(dict(pmap.build(coin, close, s), built_ms=int(self.clock() * 1000), partial=True))
        serve()
        s["premium"] = self.files.premium(coin, close)
        if s["events"] == "not read yet":
            s["events"] = own_events(self.root, coin, close, s["1h"], s["1d"])
        serve()

    def run_firsts(self) -> None:
        """Every first map asked, in order; one that fails is left to the whole one, its error in `status`."""
        while True:
            self.run_pages()                            # an account's own go first: whole, nothing left to read
            with self._lock:
                if not self._firsts:
                    return
                coin, close_ms = self._firsts[0]
            try:
                self.first(coin, close_ms)
            except Exception as exc:                    # noqa: BLE001 — a build that fails never stops the thread
                with self._lock:
                    self._status["last_error"] = f"{coin} {close_ms}, first: {type(exc).__name__}: {exc}"[:300]
            finally:
                with self._lock:
                    self._firsts.popleft()
                    self._served.notify_all()

    def series(self, coin: str, close_ms: int) -> dict:
        """Everything `map.build` reads for the coin at `close_ms`."""
        now_ms = int(self.clock() * 1000)
        ahead = self._outside_ahead(coin, close_ms)
        hours = self.reads.candles(coin, "1h", now_ms)
        four = self.reads.candles(coin, "4h", now_ms)
        daily = self.reads.daily(coin, now_ms)
        events = self.reads.spotting_events(coin, close_ms)
        if events is None:
            events = own_events(self.root, coin, close_ms, hours, daily)
        #: S6'S FINE CANDLES (design 2.8.0, AD-111), only for a packaged version that reads the profiles
        #: THE DAY'S FIRST, a third of the week's weight and what an intraday order shows; served at once to a review
        #: that waits on a partial map (`first`, on the files), before the week's is read
        fine, needs = None, pmap.fine_needs(close_ms) if reads_profiles() else {}
        if needs:
            fine = {"day": self._day(coin, close_ms)}
        #: S7'S SERIES (design 2.8.0, AD-117 to AD-119), each only for a packaged version that reads it: absent, its
        #: facts are not applicable and the map says no input for it
        outside = {}
        if ahead is not None:
            ahead.join()                                # the kept files then answer, nothing read twice
        if reads_source("hl_flow"):
            outside["hl_flow"] = self.reads.hl_flow(coin, close_ms)
        if reads_source("ratio"):
            outside["ratio"] = self.reads.ratio(coin, close_ms)
        if reads_source("dvol"):
            outside["dvol"] = self.reads.dvol(coin, close_ms)
        rest = {"funding": self.reads.funding(coin, close_ms),
                "btc": None if coin == "BTC" else self._btc_series(close_ms, now_ms),
                "sessions": self.reads.sessions(coin, now_ms),
                "flow": self.reads.flow(coin), "flow_hours": self.reads.flow_hours(coin),
                "oi": self.reads.oi(coin, close_ms),
                "premium": self.reads.premium(coin, close_ms), **self.reads.listing(coin, now_ms)}
        if needs:
            fine["week"] = self._week(coin, close_ms)
        return {"1h": hours, "4h": four, "1d": daily, "events": events, "fine": fine, **outside, **rest}

    def _outside_ahead(self, coin: str, close_ms: int) -> "threading.Thread | None":
        """WHAT WAITS FOR NO ROOM, READ WHILE THE CANDLES WAIT FOR THEIRS (Vincent, xyz:GOOGL, 2026-12-23, 20:00 UTC:
        « Checking… Accounts ratio » 50 s behind them): Binance's ratio and Deribit's DVOL, kept in their files, the
        waiting review's first map built again with them. None with the caller's own reads."""
        names = [x for x in ("ratio", "dvol") if reads_source(x)]
        if self.files is None or not names:
            return None

        def read():
            fresh = False
            for name in names:
                try:
                    got = getattr(self.reads, name)(coin, close_ms) or {}
                    fresh = fresh or bool(got.get("hours")) and int(got["hours"][-1][0]) >= close_ms - H
                except Exception:                       # noqa: BLE001 — `series` reads it again, its error said there
                    pass
            if fresh:
                self._first_again(coin, close_ms)
        t = threading.Thread(target=read, name="preorder-outside", daemon=True)
        t.start()
        return t

    def _day(self, coin: str, close_ms: int):
        """The day's fine candles up to the close, waited for; the other days due read meanwhile."""
        while True:
            got, later = self._day_now(coin, close_ms)
            if later is None or self._stop.is_set():
                return got
            self._days(but=coin)
            self.sleep(min(later, WEEK_ASK_S))

    def _day_now(self, coin: str, close_ms: int) -> tuple:
        """`(candles or why not, seconds still to wait or None)`: the day asked once, in the review's own room, else in the
        background's room; read, or failed, it is not asked ahead again before the next close; the waiting review's
        first map built again with it."""
        interval, since = pmap.fine_needs(close_ms)["day"]
        later = None
        try:
            got = self.days.candles(coin, interval, close_ms, since)
            #: READS GIVEN BY THE CALLER (spotting's run, bounded): asked once, their own bound kept
            if isinstance(got, str) and self.days is not self.reads and self.days.later is not None:
                ahead = self.days.later
                got = self.weeks.candles(coin, interval, close_ms, since)
                later = min(ahead, self.weeks.later) if isinstance(got, str) and self.weeks.later is not None else None
        finally:
            if later is None:
                with self._lock:
                    self._dayed[coin] = close_ms
        if not isinstance(got, str):
            self._first_again(coin, close_ms)
        return got, later

    def _days(self, but: "str | None" = None) -> "float | None":
        """The day of every coin a review waits for, then of the last page opened, each once a close, none waited for:
        None when none was due, else the seconds before one still due may be read (0: none left)."""
        with self._lock:
            opened = self._opened
            due = [j for j in [*self._queue, *([opened] if opened else [])]
                   if self._dayed.get(j[0], -1) < j[1] and j[0] != but]
        waits = []
        for coin, close_ms in dict(due).items():
            try:
                later = self._day_now(coin, close_ms)[1]
            except Exception as exc:                    # noqa: BLE001 — one coin's day never stops the thread
                later = None
                with self._lock:
                    self._status["last_error"] = f"{coin} {close_ms}, day: {type(exc).__name__}: {exc}"[:300]
            if later is not None:
                waits.append(later)
        return (min(waits) if waits else 0.0) if due else None

    def _week(self, coin: str, close_ms: int):
        """THE WEEK'S FINE CANDLES, which show nothing by themselves on an intraday order: the days due go first, those
        asked while it waits for its room too (the architect's round 5: a second coin opened a few seconds later)."""
        interval, since = pmap.fine_needs(close_ms)["week"]
        while True:
            self._days()
            got = self.weeks.candles(coin, interval, close_ms, since)
            #: READS GIVEN BY THE CALLER (spotting's run, bounded): asked once, their own bound kept
            later = None if self.weeks is self.reads else self.weeks.later
            if not isinstance(got, str) or later is None or self._stop.is_set():
                return got
            self.sleep(min(later, WEEK_ASK_S))

    def _first_again(self, coin: str, close_ms: int) -> None:
        """One more first map: a partial one serves, or one is under way (it may have read the files before)."""
        with self._lock:
            held, due = self._memo.get(coin), self._firsts.count((coin, close_ms))
            if self.files is None or due > 1 or not due and not (held or {}).get("partial"):
                return
            self._firsts.append((coin, close_ms))
        self._wake_first.set()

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
                coin, close_ms = self._queue[0] if self._queue else (None, 0)
            if coin is None:
                #: A PAGE'S DAY STILL WITHOUT ROOM: asked again shortly, a review queued meanwhile goes first
                wait = self._days() if reads_profiles() else None
                if wait is None or self._stop.is_set():
                    return n
                if wait:
                    self.sleep(min(wait, WEEK_ASK_S))
                continue
            held = self._memo.get(coin)
            try:
                if held is None or held["close_ms"] < close_ms or held.get("partial") or self._flows_since(held):
                    self.build(coin, close_ms)
                    n += 1
                with self._lock:
                    self._failed.pop(coin, None)
            except Exception as exc:                    # noqa: BLE001 — a build that fails never stops the thread
                with self._lock:
                    self._failed[coin] = self.clock()
                    #: ITS FIRST MAP STILL SERVES: what it lacks is said « Not read », no longer « Checking… »
                    held = self._memo.get(coin)
                    if held is not None and held.get("partial"):
                        self._memo[coin] = dict(held, failed=True)
                    self._status["last_error"] = f"{coin} {close_ms}: {type(exc).__name__}: {exc}"[:300]
            finally:
                with self._lock:
                    if self._queue and self._queue[0] == (coin, close_ms):
                        self._queue.popleft()

    # -- the thread ---------------------------------------------------------------------------------------------------

    def start(self) -> "Worker":
        """The threads, started once, daemons: the service's stop ends them."""
        with self._lock:
            if self._thread is None:
                threading.Thread(target=self._loop_first, name="preorder-first", daemon=True).start()
                self._thread = threading.Thread(target=self._loop, name="preorder-map", daemon=True)
                self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        self._wake_first.set()

    def _loop_first(self) -> None:
        while not self._stop.is_set():
            self._wake_first.wait(timeout=60)
            self._wake_first.clear()
            self.run_firsts()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(timeout=60)
            self._wake.clear()
            self.run_once()
