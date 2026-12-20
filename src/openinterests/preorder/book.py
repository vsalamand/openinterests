"""THE BOOK AS THE TICKET READS IT (epic-pre-order-review, technical design 2.5.0, S5.4: AD-96 to AD-98; source 6,
PO-REQ-32 to PO-REQ-34, PO-REQ-57). No unit and no socket: the decisions service keeps, in memory, every `l2Book`
answer its ticket's quote already reads (`Books.note`), and a review whose version holds a book fact says how far the
book must reach (`Books.want`); while it is wanted, the thread « preorder-book » reads the coin's book again when its
newest read that reaches is 5 seconds old or more, at the finest aggregation that reaches (AD-97), each read spent first
on the background's pacer « preorder » (within the background's one ceiling, deferred never refused), through the order
network's raw reader the desk gives (never the pages' share, never the display cache). A read deferred past its turn,
or failed, is skipped: the book ages and its facts become « not read ».

`Books.of` gives the review the reads of the last minute, newest first, with no read and no wait (AD-33). The facts
(`preorder.facts`: I5, D5, T3) judge them at the review's instant, by the pure functions here: a level's aggregation
step, how deep a read reaches, the mid."""
from __future__ import annotations

import logging
import math
import threading
import time
from decimal import Decimal as D

log = logging.getLogger(__name__)

#: THE BACKGROUND READER THE REFRESH SPENDS AS (`market.candles.BACKGROUND`): the map worker's own
WHO = "preorder"
#: AN `l2Book`'S WEIGHT (`orders.budget.LIGHT`: 2; named here, the package loads nothing of the orders, a test holds it)
WEIGHT = 2
#: THE LEVELS HYPERLIQUID ANSWERS A SIDE: a side of fewer is the whole side
LEVELS = 20
#: THE BOOK'S BOUND (PO-REQ-32): read again at 5 s; « not read » at 10 s or more (AD-96)
BOUND_MS, STALE_MS = 5_000, 10_000
#: THE READS KEPT PER COIN (T3 asks one 25 to 35 s older than the newest)
KEEP_MS = 60_000
#: A READ DATED THIS FAR AFTER AN INSTANT STILL COUNTS AT IT: the desk's clock is in whole seconds, the refresh's in
#: milliseconds (relecteur, S5.4); further, the clock stepped back, and the read is neither kept nor fresh
CLOCK_SLACK_MS = 2_000
#: A WANT LAPSES 75 S AFTER THE LAST REVIEW THAT ASKED IT (relecteur, 2026-12-20: a Limit ticket asks every 60 s, a
#: Market one every 10 s)
WANT_MS = 75_000
#: T3'S OLDER READ: 25 to 35 s before the newest, at the same aggregation (AD-98)
OLDER_MS = (25_000, 35_000)
#: THE AGGREGATIONS, finest first (`nSigFigs`; None: full precision)
SIG_FIGS = (None, 5, 4, 3, 2)
#: THE MOST A READ'S SPEND WAITS FOR ITS TURN: past it, skipped (`candles.Deferred`)
TURN_S = 5.0


def _dec(x) -> "D | None":
    try:
        d = D(str(x))
    except Exception:                                   # noqa: BLE001 — a malformed figure is no level
        return None
    return d if d.is_finite() else None


def parse(answer, read_ms: int, nsig: "int | None") -> "dict | None":
    """One `l2Book` answer as kept: `{t_ms, nsig, bids, asks}`, each side `[(price, size)]` in Decimals, best first;
    `t_ms` Hyperliquid's `time` (the read's start when absent). None when it is not a book."""
    if not isinstance(answer, dict) or not isinstance(answer.get("levels"), (list, tuple)) or len(answer["levels"]) != 2:
        return None
    sides = []
    for raw in answer["levels"]:
        side = []
        for lv in raw or ():
            px, sz = (_dec(lv.get("px")), _dec(lv.get("sz"))) if isinstance(lv, dict) else (None, None)
            if px is None or sz is None or px <= 0 or sz < 0:
                return None
            side.append((px, sz))
        sides.append(tuple(side))
    t = answer.get("time")
    t_ms = int(t) if isinstance(t, (int, float)) and not isinstance(t, bool) and math.isfinite(t) else int(read_ms)
    #: NEVER DATED AHEAD OF ITS READ (a `time` ahead of the clock would stay « fresh » with nothing to age it)
    t_ms = min(t_ms, int(read_ms))
    return {"t_ms": t_ms, "nsig": nsig, "bids": sides[0], "asks": sides[1]}


def step(nsig: "int | None", price) -> D:
    """THE AGGREGATION'S STEP AT `price` (AD-97): `10^(floor(log10 price) − n + 1)`; 0 at full precision."""
    if nsig is None:
        return D(0)
    p = D(str(price))
    return D(10) ** (p.adjusted() - int(nsig) + 1)


def mid(read: dict) -> "D | None":
    """`(best bid + best ask) / 2`; None when a side is empty."""
    if not read["bids"] or not read["asks"]:
        return None
    return (read["bids"][0][0] + read["asks"][0][0]) / 2


def read_step(read: dict) -> D:
    """The step of `read`'s aggregation at its mid (or its best level)."""
    at = mid(read) or (read["bids"] or read["asks"] or ((D(1), D(0)),))[0][0]
    return step(read["nsig"], at)


def reaches(read: dict, price) -> bool:
    """Whether `read` holds the book as far as `price`: under the mid on the bids, above it on the asks; a side of
    fewer than 20 levels is whole, else as far as its deepest level and half a step beyond (AD-97)."""
    m = mid(read)
    if m is None:
        return False
    p, half = D(str(price)), read_step(read) / 2
    side = read["bids"] if p <= m else read["asks"]
    if len(side) < LEVELS:
        return True
    deepest = side[-1][0]
    return p >= deepest - half if p <= m else p <= deepest + half


def within(read: dict, side: str, low, high, *, whole_step: bool = False) -> list:
    """The levels of `side` (« bids », « asks ») whose price lies in `[low, high]`, widened by half the aggregation's
    step each side (AD-97); by a whole step with `whole_step`, every level whose bucket may hold a price of the zone
    whatever the aggregation's rounding (an upper bound of the depth there)."""
    half = read_step(read) / (1 if whole_step else 2)
    lo, hi = D(str(low)) - half, D(str(high)) + half
    return [(px, sz) for px, sz in read[side] if lo <= px <= hi]


def nsig_for(m, distance) -> "int | None":
    """THE COARSEST NEEDED (AD-97): the largest of 5, 4, 3, 2 whose 20 levels reach `distance` from the mid `m`, by the
    step's estimate; 2 when none does."""
    for n in SIG_FIGS[1:]:
        if LEVELS * step(n, m) >= D(str(distance)):
            return n
    return SIG_FIGS[-1]


_NONE = object()


def _finer_or_equal(n, than) -> bool:
    """Whether the aggregation `n` is as fine as `than` or finer (None, full precision, the finest)."""
    return SIG_FIGS.index(n) <= SIG_FIGS.index(than)


def _finest_reaching(reads: list, ends) -> object:
    """THE FINEST AGGREGATION WHOSE NEWEST READ REACHES `ends` (`_NONE`: none does): an aggregation that reached once
    and no longer does is not chosen again (the book thickened, or the price moved away)."""
    newest = {}
    for r in reads:                                     # oldest first: the last one kept is the newest
        newest[r["nsig"]] = r
    got = [n for n, r in newest.items() if all(reaches(r, p) for p in ends)]
    return min(got, key=SIG_FIGS.index) if got else _NONE


def _estimate(reads: list, ends, missed) -> "int | None":
    """No read reaches `ends`: the aggregation estimated from the newest known mid, one coarser when that estimate
    already read short (`missed`); full precision when no mid is known."""
    known = next((mid(r) for r in reversed(reads) if mid(r) is not None), None)
    if known is None:
        return None
    low, high = ends
    n = nsig_for(known, max(known - low, high - known, D(0)))
    if missed is not False and missed is not None and n >= missed:
        n = max(SIG_FIGS[-1], missed - 1)
    return n


class Books:
    """ONE DECISIONS SERVICE'S BOOKS, in memory (AD-96). `post`: the order network's raw info reader (`body → answer`),
    resolved at each read; `root`: the data folder whose pacer the refresh spends on."""

    def __init__(self, root, *, post, clock=time.time, sleep=time.sleep, pacer=None):
        self.root, self.post, self.clock, self.sleep = root, post, clock, sleep
        self._pacer = pacer
        self._lock = threading.Lock()
        self._reads: dict = {}          # coin: [read], oldest first
        self._wants: dict = {}          # coin: {spans: {name: (low, high)}, until_ms}
        self._tried: dict = {}          # (coin, span): the last read's start, ms
        self._last: dict = {}           # coin: the span the last read served
        self._missed: dict = {}         # (coin, span): the aggregation whose last read did not reach (absent: reached)
        self._thread = None
        self._stop = threading.Event()
        self.status = {"read": 0, "skipped": 0, "failed": 0, "last_error": None}

    def _now_ms(self) -> int:
        return int(self.clock() * 1000)

    # -- what the review and the quote say ---------------------------------------------------------------------------

    def note(self, coin: str, answer, read_ms: int, nsig: "int | None" = None) -> None:
        """An `l2Book` answer read for `coin` (the quote's, or the refresh's), kept a minute; the same read once."""
        got = parse(answer, read_ms, nsig)
        if got is None:
            return
        with self._lock:
            #: A READ DATED AHEAD OF THIS ONE (the clock stepped back) is dropped: never kept as the newest
            kept = [r for r in self._reads.get(coin, ()) if read_ms - KEEP_MS < r["t_ms"] <= read_ms + CLOCK_SLACK_MS
                    and (r["t_ms"], r["nsig"]) != (got["t_ms"], got["nsig"])]
            kept.append(got)
            kept.sort(key=lambda r: r["t_ms"])
            self._reads[coin] = kept

    def want(self, coin: str, needs: dict, now_ms: int) -> None:
        """A review's needs (`facts.book_needs`: `{low, high, stop?: {low, high}}`, the farthest prices its book facts
        read, and the stop's zone, read at its own finer aggregation): wanted until 75 s after this request; the
        thread started at the first want."""
        spans = {}
        for name, span in (("stop", needs.get("stop") or {}), ("all", needs)):
            low, high = _dec(span.get("low")), _dec(span.get("high"))
            if low is not None and high is not None:
                spans[name] = (min(low, high), max(low, high))
        if "all" not in spans:
            return
        with self._lock:
            self._wants[coin] = {"spans": spans, "until_ms": int(now_ms) + WANT_MS}
        self.start()

    def of(self, coin: str, now_ms: int) -> dict:
        """THE COIN'S BOOK FOR A REVIEW AT `now_ms` (AD-96): `{reads: [...]}`, the reads of the last minute newest first;
        no read, no wait."""
        with self._lock:
            reads = [r for r in self._reads.get(coin, ()) if now_ms - KEEP_MS < r["t_ms"] <= now_ms + CLOCK_SLACK_MS]
        return {"reads": list(reversed(reads))}

    def wanted(self, now_ms: int) -> dict:
        """The coins wanted at `now_ms`; the lapsed dropped."""
        with self._lock:
            for c in [c for c, w in self._wants.items() if w["until_ms"] <= now_ms]:
                del self._wants[c]
            return {c: dict(w) for c, w in self._wants.items()}

    # -- the refresh (AD-96, AD-97) ----------------------------------------------------------------------------------

    def due(self, coin: str, want: dict, now_ms: int) -> "tuple[bool, int | None, str | None]":
        """`(due, nsig, span)`: whether the coin's book is read again now, at which aggregation, for which of the
        want's spans (« stop », the stop's zone, read at its own finer aggregation; « all », the farthest needs). A
        span is served by a read under 5 s old that reaches it at its aggregation or finer; each span read at most once
        per 5 s (two spans, two reads per 5 s: each stays under `STALE_MS`), the stale ones in turn, one a call."""
        with self._lock:
            reads = list(self._reads.get(coin, ()))
            tried = {name: self._tried.get((coin, name)) for name in want["spans"]}
            last = self._last.get(coin)
            missed = {name: self._missed.get((coin, name), False) for name in want["spans"]}
        stale = []
        for name, ends in want["spans"].items():
            if tried[name] is not None and 0 <= now_ms - tried[name] < BOUND_MS:
                continue
            n = _finest_reaching(reads, ends)
            fresh = [r for r in reads if -CLOCK_SLACK_MS <= now_ms - r["t_ms"] < BOUND_MS
                     and all(reaches(r, p) for p in ends) and (n is _NONE or _finer_or_equal(r["nsig"], n))]
            if fresh:
                continue
            if n is _NONE:
                n = _estimate(reads, ends, missed[name])
            stale.append((name == last, name, n))
        if not stale:
            return False, None, None
        #: IN TURN: the span the last read served goes last
        _was_last, name, n = sorted(stale, key=lambda s: s[0])[0]
        return True, n, name

    def _spend(self) -> bool:
        from openinterests.market import candles as cd
        if self._pacer is None:
            self._pacer = cd.pacer_for(self.root, WHO, clock=self.clock, sleep=self.sleep, within=TURN_S)
        try:
            self._pacer.spend(WEIGHT)
        except cd.Deferred:
            return False
        return True

    def read(self, coin: str, nsig: "int | None", now_ms: int, span: str = "all") -> bool:
        """One read of `coin`'s book at `nsig` for the want's `span`, spent first on the pacer; skipped when deferred
        past its turn or failed (said in `status`)."""
        with self._lock:
            self._tried[(coin, span)], self._last[coin] = now_ms, span
        if not self._spend():
            self.status["skipped"] += 1
            return False
        body = {"type": "l2Book", "coin": coin}
        if nsig is not None:
            body["nSigFigs"] = nsig
        try:
            answer = self.post(body)
        except Exception as exc:                        # noqa: BLE001 — a read that fails ages the book, nothing more
            self.status["failed"] += 1
            self.status["last_error"] = f"{coin}: {type(exc).__name__}: {exc}"[:200]
            return False
        self.status["read"] += 1
        self.note(coin, answer, self._now_ms(), nsig)
        got = parse(answer, now_ms, nsig)
        with self._lock:
            ends = ((self._wants.get(coin) or {}).get("spans") or {}).get(span)
            if got is not None and ends is not None:
                if all(reaches(got, p) for p in ends):
                    self._missed.pop((coin, span), None)
                else:
                    self._missed[(coin, span)] = nsig
        return True

    def run_once(self, now_ms: "int | None" = None) -> int:
        """Every wanted coin read again when due; the count read."""
        now_ms = self._now_ms() if now_ms is None else now_ms
        n = 0
        for coin, want in self.wanted(now_ms).items():
            go, nsig, span = self.due(coin, want, now_ms)
            if go and self.read(coin, nsig, now_ms, span):
                n += 1
        return n

    def start(self) -> "Books":
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._loop, name="preorder-book", daemon=True)
                self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception:                           # noqa: BLE001 — the thread never dies of one turn
                log.exception("book refresh")
            self._stop.wait(1.0)
