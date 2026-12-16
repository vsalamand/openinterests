"""THE MACHINE'S ONE READ BUDGET — beta Mainnet mandate §4.3: « les sorties et les protections passent avant les
entrées ; à saturation une entrée est refusée et dite, jamais une fermeture ». The simulated load of 2026-11-20 (L1): at
Hyperliquid's 1 200 a minute for the VPS's address, the relay's reads were counted nowhere — the hourly pass never saw
the gestures, nor the gestures the pass — and once the minute was full every gesture failed, closes included.

Every Hyperliquid request the service sends for signed trading — a gesture's reads and actions, a ticket's, a view's —
is written at Hyperliquid's documented weight in the machine's shared minute, the one the hourly pass, the captures and
the editor already spend from (`candles.SharedPacer`, `<root>/reads/`). Three kinds:

- AN EXIT OR A PROTECTION (`urgent`: a close, a stop set or moved, a Target moved, a cancel, a reduce, what a sequence
  placed removed, the read-back of any action sent): may use the whole minute — full, it waits for room at most
  EXIT_WAIT_S, then is read anyway: never refused by us, only Hyperliquid may refuse it.
- AN ENTRY OR A TICKET (`low`): refused once the minute would pass MINUTE - RESERVE — nothing read, nothing sent —,
  `Busy`, said « Busy — try again in N s ». AN ENTRY'S PRESS RESERVES ITS WHOLE COST AT ONCE (`Budget.reservation`,
  Testnet 2026-11-22): its steps then draw from it, never refused by us; what it does not use is given back at its end.
- A PAGE'S READ (`background`: a view, a ticket drawn, a display read kept warm — the server's reads outside any
  gesture; Vincent's objection to #1445, O1, and the architecture review of 2026-11-20, G1: yielding only at the
  entries' line, they could keep every entry « Busy »): its own fixed share, PAGES a minute, and never past the entries'
  line — past either, not made (`Yielded`): the page keeps what it last showed.
- ANYTHING ELSE: counted, never waited for, never refused.

THE RESERVE AND THE SHARES (measured by `scripts/load/charge.py`'s `weights` scene, 2026-11-20, after this lot): a close
costs 33, a stop moved 39. RESERVE = 400 leaves the exits at least ten stops moved or twelve closes in any minute whatever
else read. UNDER THE ENTRIES' LINE, THREE BOUNDED COMPARTMENTS (framing 67, « Recommandation »: the line was promised
several times — 1 121 at worst on Testnet, 942 on Mainnet — and the first entry « Busy » at 14:06 and 17:05 UTC on
2026-11-23): the pages PAGES (a ticket, its corrections and its proposed prices among them), the background one common
ceiling (`candles.BACKGROUND_SHARE`: the hourly pass, the capture, the editor, the follow, the engine), and an entry's
whole reservation at its press (`relay.R0_*`, 578 on a builder's market of Testnet) — their sum at most the line by
construction (`tests/test_entry_budget_compartments.py`): ONE « Place order » A MINUTE FOR THE WHOLE MACHINE, THE
BACKGROUND READING — on Testnet once a signed asset page has been open long enough for the background's earlier reads to
leave the minute. AN ENTRY SHORT OF ITS ROOM WAITS FOR IT, SAID (framing 67, « Reprise de conception », 2026-11-24 —
Vincent's journey of 06:39, the first entry « Busy 35 s »): its press keeps what it claimed, its page told to wait, the
background and the pages held back — « Busy » only when the line can never hold its reservation (`reservation`'s
`patient`)."""
from __future__ import annotations

import contextlib
import contextvars
import math
import threading
import time
from pathlib import Path

from openinterests.market.candles import BACKGROUND_SHARE, ENTRIES_LINE, PAGES_SHARE, PASS_SHARE  # noqa: F401 — said here
from openinterests.market.candles import INTERVAL_MS

#: HYPERLIQUID'S MINUTE FOR ONE ADDRESS, and its documented weights (« Rate limits and user limits », read 2026-11-20):
#: these 2, `userRole` 60, every other info request 20; these add one per 20 items returned, candles one per 60; an
#: action 1 + one per 40 orders
MINUTE, RESERVE, EXIT_WAIT_S = 1200, 400, 10.0
#: THE SHARES UNDER THE ENTRIES' LINE (MINUTE - RESERVE = 800, `candles.ENTRIES_LINE`), each its readers' own whatever
#: the others leave: the pages (views, tickets drawn and changed, their proposed prices, warm reads) PAGES; the background
#: (`candles.BACKGROUND`: the hourly pass — its own share PASS its most —, the capture, the editor, the follow, the engine)
#: BACKGROUND_SHARE by network, at rest and while a signed asset page is open. What is left — 424 on Mainnet (an early
#: reconfirmation's press, 94 at most, and its R0 330), 578 on Testnet with a signed asset page open — is an entry's whole
#: reservation at its press (`relay.R0_*`), guaranteed
PAGES, PASS = PAGES_SHARE, PASS_SHARE
#: THE SIGNED SESSIONS' ROOM IN THE PAGES' SHARE (Testnet, 2026-11-20 21:23 UTC: one signed page kept its prices warm every
#: 3 s — `metaAndAssetCtxs`, 20 a read — and spent the pages' whole share; its own account's view, its one read refused,
#: said « State unreadable » five times and stayed blurred): the reads kept warm AND A VISITOR'S PAGE (`warming`, the web
#: service's requests without a session) stop together at PAGES - VIEW_ROOM = 40; a signed page's view, its ticket and its
#: proposed prices keep this much at least. AT LEAST A COLD TICKET ON HYPERLIQUID'S OWN MARKET (framing 67: 86 read on
#: Testnet, 106 on a builder's market of Mainnet — 60 before, so that a cold ticket was never drawn in one answer beside
#: warm prices), proved on the real preparation (`tests/test_entry_budget_compartments.py`). The share itself is unchanged
VIEW_ROOM = 110
LIGHT = frozenset(("l2Book", "allMids", "clearinghouseState", "orderStatus", "spotClearinghouseState", "exchangeStatus"))
PER_20 = frozenset(("recentTrades", "historicalOrders", "userFills", "userFillsByTime", "fundingHistory", "userFunding",
                    "nonUserFundingUpdates", "twapHistory", "userTwapSliceFills", "userTwapSliceFillsByTime"))
#: THE MOST AN ANSWER ADDS (Codex adversarial review of d23f1241: an entry's fills admitted at its base weight, 2 000 of
#: them returned, passed the line by 100): Hyperliquid's caps — 2 000 fills or orders, 500 funding rows (`relay.FILLS_CAP`,
#: `FUNDING_CAP`) —, any other of these kinds as many as fills; candles 5 000
MOST = {"userFunding": 25, "candleSnapshot": 84}
#: WHAT IS READ FOR AN ENTRY OR A TICKET, set by its route or its gesture: refused at the reserve — and this much more
#: room kept (an entry's first read admitted only with room for the rest of it); None, not an entry's
#: — `[room, begun]`: ITS FIRST READ ADMITTED WITH `room` MORE KEPT, EACH NEXT ONE TAKEN FROM THAT ROOM (Codex review of
#: 2026-11-20: each read asked the whole room again, an entry on Testnet's fallback path refused « Busy » with 639 of the
#: entries' 800 in the minute)
_ROOM = threading.Lock()
_LOW: "contextvars.ContextVar[list | None]" = contextvars.ContextVar("openinterests_read_low", default=None)
#: AN ENTRY'S RESERVATION (`Budget.reservation`), what its reads and sends draw from (`low`'s `draw`): the Testnet entry of
#: 2026-11-22, admitted at its press, refused « Busy » at its last relay — the room « kept » at the press was a check, not
#: a reservation, and the hourly pass and the pages spent into it
_DRAW: "contextvars.ContextVar[str | None]" = contextvars.ContextVar("openinterests_read_draw", default=None)
_SAME = object()
#: A DRAW'S READS ARE A READ-BACK'S (`low`'s `back`): what follows an action sent, or decides an answer unread — past the
#: reservation counted as an exit's, never refused (security review of 3b480f92)
_BACKS: "contextvars.ContextVar[bool]" = contextvars.ContextVar("openinterests_read_draw_back", default=False)
#: A PRESS NOT ADMITTED WAITS THIS LONG AT MOST FOR ROOM BEFORE « Busy » IS SAID — BEFORE IT READS ANYTHING, the gesture's
#: one wait (Fable's design, rule 1): what follows draws from its reservation, never waits. The queue's head (`candles.
#: SharedPacer._head_holds`) holds the pass (its ceiling of 600 for the whole machine), the pages and the other
#: entries (the line) back — never an exit —, so what leaves the minute is its own: the pass's and the pages' reads spread
#: over their minute free 450 / 60 = 7.5 a second, 90 within 12 s. A LONE USER'S WORST MINUTE (T9), the pass and the pages
#: at their whole shares (300 + 150): Mainnet its R0 330 fits; with its first leverage set in the same minute (81) and
#: `perpDexs` (20), 81 over — 11 s. Testnet's discovery path, its R0 509 holding the 125 its fills' and funding's answers may
#: add: 159 over — 21 s, past this: « Busy » at its press, nothing read, while the pass and the pages hold their whole
#: shares (the pass: :20–:50). Past this, a burst of presses
PRESS_WAIT_S = 12.0


#: AFTER THE PRESS A STEP DRAWS, IT DOES NOT ASK (Fable's design of 2026-11-22, rules 3 and 4; Codex adversarial reviews of
#: 674b3bd4 and f071a103: a wait for room after a check read let a stop be cancelled, the GO end, unseen): every read and
#: send of the gesture taken off its reservation — never refused, never waited for. Past it (the account changed elsewhere
#: since the press, a client asking its steps again), the machine's COMPLETION pool a minute, then `Busy` AT ONCE: the
#: entry not sent, what it placed removed (`sequences.undo`). 0: strict — no entry's spend ever passes the entries' line;
#: each refusal the pool would have absorbed logged with its weight (« past its reservation »), what will size it
COMPLETION = 0


#: WHAT AN ENTRY'S PRESS DREW, COUNTED (`counting`): its desk's own reads beside the check bodies (`relay._entry_need`)
_COUNT: "contextvars.ContextVar[list | None]" = contextvars.ContextVar("openinterests_read_count", default=None)


@contextlib.contextmanager
def counting():
    """What the draws within took, in its one cell."""
    got = [0]
    token = _COUNT.set(got)
    try:
        yield got
    finally:
        _COUNT.reset(token)


def _counted(w: int) -> None:
    got = _COUNT.get()
    if got is not None:
        got[0] += w


#: A PAGE'S READ, made by the server outside any gesture (`background`): yields at the entries' line
_BACK: "contextvars.ContextVar[bool]" = contextvars.ContextVar("openinterests_read_back", default=False)
_WARM: "contextvars.ContextVar[bool]" = contextvars.ContextVar("openinterests_read_warm", default=False)


BUSY = "Busy"


class Busy(OSError):
    """THE MINUTE FULL FOR AN ENTRY OR A TICKET: nothing read, nothing sent — an `OSError`, so that any path that does not
    say it treats it as a read refused (unread is never a check passed)."""

    def __init__(self, seconds: float):
        self.seconds = max(1, math.ceil(seconds))
        super().__init__(f"{BUSY} — try again in {self.seconds} s")


class Yielded(Busy):
    """A PAGE'S READ NOT MADE, THE MINUTE AT THE ENTRIES' LINE (`background`): what the page last showed is kept
    (`keep_shown`) — never a read of the exits' reserve. Said to the request's `yields` cell, wherever it is caught."""

    keep_shown = True

    def __init__(self, seconds: float):
        super().__init__(seconds)
        got = _YIELDS.get()
        if got is not None:
            got[0] = max(got[0], self.seconds)


#: A REQUEST'S READS NOT MADE FOR WANT OF THE PAGES' SHARE (`yields`), even those a reader caught and drew around
_YIELDS: "contextvars.ContextVar[list | None]" = contextvars.ContextVar("openinterests_read_yields", default=None)


@contextlib.contextmanager
def yields():
    """THE LONGEST WAIT A PAGE'S READ WAS REFUSED WITHIN (`Yielded`), in its one cell — 0, none (framing 67, « États »: a
    cold ticket's market read refused and drawn around, « could not be read », its button unusable until the next
    change, nothing asked again)."""
    got = [0]
    token = _YIELDS.set(got)
    try:
        yield got
    finally:
        _YIELDS.reset(token)


#: A WAITING PAGE ASKS AGAIN THIS OFTEN AT LEAST — half its ticket's life (`candles.TICKET_LIFE_S`)
WAIT_ASK_S = 10.0


class Waiting(Exception):
    """AN ENTRY'S PRESS IN THE QUEUE (`Budget.reservation`'s `patient`): nothing read, nothing written but its ticket —
    its page asks again after `ms`, said as a wait, never a refusal. NEVER MORE THAN WAIT_ASK_S: its ticket lives
    TICKET_LIFE_S after its last ask (`candles.SharedPacer._queue`), so a page gone stops holding anyone back within it."""

    def __init__(self, seconds: float):
        self.ms = max(1000, math.ceil(min(seconds, WAIT_ASK_S) * 1000))
        super().__init__(f"waiting {self.ms} ms")


class RateLimited(Busy):
    """HYPERLIQUID'S OWN 429 (its minute for this address full): nothing done — never an outcome unknown."""


def weight(body: dict) -> int:
    kind = body.get("type")
    return 2 if kind in LIGHT else 60 if kind == "userRole" else 20


def most(body: dict) -> int:
    """The most an answer to `body` may add (MOST, PER_20): what an entry's or a page's read holds until it is answered
    (`charge`). BOUNDED BY THE REQUEST'S OWN SPAN (history insights S2: a 1 000-bar chunk held at 84, a 24 h funding window
    at 100, never admitted under the warm share): Hyperliquid answers one candle per bar and one funding row per hour
    inside [startTime, endTime] — a `candleSnapshot` at most ⌈(bars + 1) / 60⌉, a `fundingHistory` ⌈(hours + 1) / 20⌉;
    a body without a usable span keeps the cap, and the bound only ever lowers it."""
    kind = body.get("type")
    cap = MOST.get(kind, 100 if kind in PER_20 else 0)
    if kind == "candleSnapshot":
        req = body.get("req") if isinstance(body.get("req"), dict) else {}
        step, per = INTERVAL_MS.get(str(req.get("interval"))), 60
    elif kind == "fundingHistory":
        req, step, per = body, 3_600_000, 20
    else:
        return cap
    start, end = req.get("startTime"), req.get("endTime")
    if not step or type(start) is not int or type(end) is not int or end < start:
        return cap
    #: THE BAR HOLDING `startTime` SERVED TOO (`market/daily_cache.py`): from an unaligned start, one bar more
    return min(cap, math.ceil((end // step - start // step + 1) / per))


def extra(body: dict, answer) -> int:
    """What an answer adds to its request's weight: one per 20 items of these kinds, candles one per 60."""
    if not isinstance(answer, list):
        return 0
    kind = body.get("type")
    return math.ceil(len(answer) / 20) if kind in PER_20 else math.ceil(len(answer) / 60) \
        if kind == "candleSnapshot" else 0


@contextlib.contextmanager
def background(on: bool = True):
    """The reads within are a page's, outside any gesture (`on`): made only under the entries' line."""
    token = _BACK.set(on)
    try:
        yield
    finally:
        _BACK.reset(token)


@contextlib.contextmanager
def warming(on: bool = True):
    """The reads within keep a page's prices warm (`Desk.warm`) or are a visitor's page's (no session): a page's, and
    stopped VIEW_ROOM short of its share."""
    token = _WARM.set(on)
    try:
        yield
    finally:
        _WARM.reset(token)


def entering() -> bool:
    """Within an entry's or a ticket's reads (`low`)."""
    return _LOW.get() is not None


def drawing() -> "str | None":
    """The reservation the reads within draw from (`low`'s `draw`), else None."""
    return _DRAW.get()


@contextlib.contextmanager
def low(on: bool = True, room: int = 0, draw=_SAME, back: bool = False):
    """The reads within are an entry's or a ticket's (`on`): refused at the reserve, `room` more kept — or, drawn from the
    reservation `draw` (an entry's, `Budget.reservation`; by default the one already drawn from), never refused by us
    within it — past it, or once it left the minute, admitted at the line as any entry's read; a read-back's (`back`,
    or `urgent`) counted, never refused."""
    #: ITS PARALLEL READS (a prime's pool copies the context) SHARE THE ROOM, ONE AT A TIME (`_ROOM`)
    token = _LOW.set([room, False] if on else None)
    drawn = _DRAW.set((_DRAW.get() if draw is _SAME else draw) if on else None)
    backs = _BACKS.set(back)
    try:
        yield
    finally:
        _BACKS.reset(backs)
        _DRAW.reset(drawn)
        _LOW.reset(token)


class Budget:
    """The shared minute of `root` (`<root>/reads/`), as the gestures spend it."""

    def __init__(self, root, *, clock=time.time, sleep=time.sleep, who: str = "orders"):
        self.folder, self.who, self.clock = Path(root) / "reads", who, clock
        self.sleep, self.minute, self.reserve, self._pacer = sleep, MINUTE, RESERVE, None

    @property
    def pages(self):
        """The pages' own share of the same minute (PAGES)."""
        if getattr(self, "_pages", None) is None:
            from openinterests.market.candles import SharedPacer
            self._pages = SharedPacer(self.folder, "pages", clock=self.clock, sleep=self.sleep, share=PAGES)
        return self._pages

    @property
    def pages_warm(self):
        """The same share as the pages' (`who` "pages", the same spends), VIEW_ROOM short: the reads kept warm stop there."""
        if getattr(self, "_pages_warm", None) is None:
            from openinterests.market.candles import SharedPacer
            self._pages_warm = SharedPacer(self.folder, "pages", clock=self.clock, sleep=self.sleep,
                                           share=PAGES - VIEW_ROOM)
        return self._pages_warm

    @property
    def pacer(self):
        if self._pacer is None:
            from openinterests.market.candles import SharedPacer
            self._pacer = SharedPacer(self.folder, self.who, clock=self.clock, sleep=self.sleep)
        return self._pacer

    def present(self) -> None:
        """A SIGNED SESSION'S REQUEST ON AN ASSET'S PAGE (`candles.touch_present`): on Testnet the background reads at its
        lower level while it is recent (`candles.BACKGROUND_SHARE`), so that an entry's whole reservation fits beside it."""
        from openinterests.market.candles import touch_present
        touch_present(self.folder, self.clock())

    def hot(self, seconds: float) -> None:
        """HYPERLIQUID ANSWERED 429 (the architecture review of 2026-11-20, G8: our minute and its own may differ): the
        entries, the tickets and the pages held back `seconds` — the exits never."""
        self._hot = max(getattr(self, "_hot", 0.0), self.clock() + seconds)

    def charge(self, bodies, *, urgent: bool = False) -> list:
        """THE REQUESTS ABOUT TO BE SENT, written at once — all, or none and `Busy` for an entry's or a ticket's, each of
        these written with the most its answer may add (Codex adversarial reviews of d23f1241 and c7993c26: admitted at
        its base weight, or that most only checked, an entry's fills — two at once — passed the line): what each holds,
        given back to `answered` once its answer is counted — never on a failure, its answer perhaps weighed."""
        rid = _DRAW.get()
        if rid is not None:
            #: DRAWN FROM AN ENTRY'S RESERVATION, NEVER WAITED FOR — AN ENTRY'S READ WITH THE MOST ITS ANSWER MAY ADD,
            #: within the reservation, else refused before it is sent (Codex adversarial review of 84288d76: its rows drawn
            #: unrestricted after the answer, a 2 000-row answer took the minute to 900); what it did not add given back to
            #: the reservation (`answered`). A read-back's (`urgent`, `back`) an exit's: nothing held, its rows counted
            back = urgent or _BACKS.get()
            held = [0 if back else most(b) for b in bodies]
            at = self.spend(sum(weight(b) for b in bodies) + sum(held), urgent=urgent)
            return [(h, at, self.who, rid) for h in held]
        #: A PAGE'S TOO, IN THE PAGES' SHARE (Codex adversarial review of b4b69db3: a page's fills, their rows counted
        #: outside it, passed it and the entries' line)
        page = not urgent and _LOW.get() is None and _BACK.get()
        held = [most(b) if not urgent and (_LOW.get() is not None or page) else 0 for b in bodies]
        at = self.spend(sum(weight(b) for b in bodies) + sum(held), urgent=urgent)
        return [(h, at, "pages" if page else self.who) if h else None for h in held]

    def action(self, a: dict, *, urgent: bool = False) -> None:
        """A SIGNED ACTION ABOUT TO BE SENT (1 + one per 40 orders): an entry's admitted at the reserve as its reads are
        (Codex adversarial review of f38f1cc0: counted after its checks, an entry's send passed the line)."""
        self.spend(1 + len(a.get("orders") or a.get("cancels") or a.get("modifies") or ()) // 40, urgent=urgent)

    def spend(self, w: int, *, urgent: bool = False) -> "float | None":
        """`w` written now; an entry's or a ticket's at the reserve — the instant it is written under returned."""
        if not w:
            return None
        rid = _DRAW.get()
        if rid is not None:
            #: DRAWN FROM ITS ENTRY'S RESERVATION, NEVER WAITED FOR (COMPLETION): past it, the machine's pool, else `Busy`
            #: at once — nothing read (security review of e464bf44: unbounded draws let a client loop past the line). An
            #: exit's (a read-back) counted, never refused
            at = self.clock()
            if urgent or _BACKS.get():
                self.draw(rid, w)
                return at
            try:
                wait = self.pacer.draw(rid, w, pool=COMPLETION, minute=self.minute)
            except Exception as exc:                        # noqa: BLE001 — unaccounted: refused
                #: UNWRITABLE: AN ENTRY'S READ OR SEND REFUSED (Codex adversarial review of 84288d76: admitted unaccounted,
                #: disk full, past its reservation and its expiry) — not sent, what it placed removed; an exit's never
                import logging
                logging.getLogger(__name__).warning("an entry's read not accounted, refused: %s", exc)
                raise Busy(1) from exc
            if wait is not None:
                import logging
                logging.getLogger(__name__).warning("an entry's read past its reservation, refused: %s", w)
                raise Busy(wait)
            _counted(w)
            return at
        held = _LOW.get()
        hot = getattr(self, "_hot", 0.0) - self.clock()
        if not urgent and hot > 0 and (held is not None or _BACK.get()):
            raise (Busy if held is not None else Yielded)(hot)
        if not urgent and held is not None:
            at = self.clock()
            with _ROOM:
                kept = held[0] if not held[1] else max(0, held[0] - w)
                wait = self.pacer.take(w, self.minute - self.reserve - kept, at=at)
                if wait is not None:
                    raise Busy(wait)
                held[:] = [kept, True]                  # the room its first read kept, spent by the next ones
            return at
        if not urgent and _BACK.get():
            at = self.clock()
            wait = (self.pages_warm if _WARM.get() else self.pages).take(w, self.minute - self.reserve, at=at)
            if wait is not None:
                raise Yielded(wait)
            return at
        try:
            waited = 0.0
            while urgent and waited < EXIT_WAIT_S:
                wait = self.pacer.take(w, self.minute, exits=True)
                if wait is None:
                    return
                wait = min(wait, EXIT_WAIT_S - waited, 1.0)
                self._wait(wait)
                waited += wait
        except Exception:                               # noqa: BLE001 — an exit's read never fails on its count
            import logging
            logging.getLogger(__name__).warning("an exit's read not waited for", exc_info=True)
        self.count(w)

    def reservation(self, w: int, rid: "str | None" = None, *, patient: bool = False,
                    account: "str | None" = None) -> str:
        """AN ENTRY'S PRESS: `w` (`relay.R0_*`) written WHOLE in the minute under the entries' line (MINUTE - RESERVE),
        BEFORE IT READS ANYTHING — under a new id (or `rid`), its own, what its reads and sends draw from (`low`'s `draw`).
        No room: waited for, at most PRESS_WAIT_S — the gesture's one wait —, behind the queue's living head
        (`candles.SharedPacer._head_holds`); then `Busy`, nothing written. Hyperliquid's 429 held back the same way
        (`hot`). `patient` (framing 67, the queue — Fable's review of #1514): the press takes its place in the queue under
        its account (`ticket`, its rank kept while it asks again), writes nothing while it waits — `Waiting` raised, its
        page asks again —, and is admitted whole once it is the head and the minute holds it; `Busy` only when the line
        can never hold it."""
        import secrets
        rid, waited, line = rid or secrets.token_hex(8), 0.0, self.minute - self.reserve
        if w > line:
            raise Busy(self._room_in(w))
        key = account or rid
        while True:
            hot = getattr(self, "_hot", 0.0) - self.clock()
            if hot > 0:
                wait = hot
            elif patient:
                wait = self.pacer.ticket(key, rid, w, line)
            else:
                wait = self.pacer.reserve(rid, w, line, PRESS_WAIT_S - waited)
            if wait is None:
                return rid
            if patient and wait >= 0:
                wait = max(wait, 0.5)                   # its ticket asked again twice a second at most
            if wait < 0 or waited + wait > PRESS_WAIT_S:
                if patient:
                    raise Waiting(wait if wait > 0 else 1.0)    # nothing written: its ticket asked again
                raise Busy(self._room_in(w))
            self._wait(wait)
            waited += wait

    def held(self, rid: "str | None") -> int:
        """What reservation `rid` still holds in the minute (0: none, gone, or unread)."""
        try:
            return next((s[1] for s in self.pacer._minute(self.clock()) if len(s) > 3 and s[3] == rid), 0) if rid else 0
        except Exception:                                   # noqa: BLE001 — unread: nothing held
            return 0

    def top_up(self, rid: str, w: int) -> None:
        """RESERVATION `rid` BROUGHT TO HOLD `w` — AT ONCE, NEVER WAITED FOR (Fable's design, rule 2: after its press has
        read): no room for it now, `Busy`, the reservation given back — nothing placed."""
        if self.pacer.reserve(rid, w, self.minute - self.reserve, 0.0) is not None:
            self.release(rid)
            raise Busy(self._room_in(w))

    def _wait(self, seconds: float) -> None:
        """A WAIT FOR ROOM — NEVER UNDER AN ENTRY'S DRAW (Fable's design, rule 1; Codex adversarial review of f071a103):
        once a gesture has read, a wait between two of its reads would let what it read go stale."""
        if _DRAW.get() is not None:
            raise RuntimeError("a wait for the read budget under an entry's draw")
        self.sleep(seconds)

    def _room_in(self, w: int) -> float:
        """The seconds until the minute has room for `w` under the entries' line, as it stands (what « Busy » says)."""
        import json
        now = self.clock()
        try:
            spends = sorted(s for s in self.pacer._minute(now))
        except Exception:                                   # noqa: BLE001 — what « Busy » says only
            return 1.0
        over = sum(s[1] for s in spends) + w - (self.minute - self.reserve)
        for s in spends if over > 0 else ():
            over -= s[1]
            if over <= 0:
                return max(s[0] + 60 - now, 1.0)
        return 60.0 if over > 0 else 1.0

    def draw(self, rid: str, w: int) -> None:
        """`w` spent by the holder of reservation `rid` that is never refused (a read-back, an answer's rows): taken off it
        while any is left in the minute, else counted; a draw that cannot be written is logged, the read made."""
        try:
            if w:
                self.pacer.draw(rid, w)
                _counted(w)
        except Exception:                                   # noqa: BLE001 — never blocks an exit nor a count
            import logging
            logging.getLogger(__name__).warning("a read not counted", exc_info=True)

    def renew(self, rid: "str | None", until: "float | None" = None) -> bool:
        """RESERVATION `rid` KEPT 60 s MORE FROM NOW, what is left of it (`SharedPacer.renew`): a gesture whose steps are
        still valid keeps the room its press reserved — bounded by its caller (`relay.LEASE_MS`). False when it already
        left the minute, or cannot be written (its next draw then refused, as past its reservation). Never past `until`
        (the press's deadline, seconds): it leaves the minute then, renewed or not."""
        try:
            return bool(rid) and bool(self.pacer.renew(rid, until))
        except Exception:                                   # noqa: BLE001 — never blocks a step: its draws decide
            import logging
            logging.getLogger(__name__).warning("a reservation not renewed", exc_info=True)
            return False

    def release(self, rid: "str | None") -> int:
        """What is left of reservation `rid` given back to the minute (its sequence ended, undone, or never begun) — how
        much; 0 when none is left or it already left the minute."""
        try:
            return self.pacer.unreserve(rid) if rid else 0
        except Exception:                                   # noqa: BLE001 — never blocks an exit nor a count
            import logging
            logging.getLogger(__name__).warning("a reservation not given back", exc_info=True)
            return 0

    def count(self, w: int) -> None:
        """Counted, never waited for, never refused — a count that cannot be written is logged, the read made; a hold
        given back negative."""
        try:
            if w:
                self.pacer.take(w, 1 << 62)
        except Exception:                                   # noqa: BLE001 — never blocks an exit nor a count
            import logging
            logging.getLogger(__name__).warning("a read not counted", exc_info=True)

    def answered(self, body: dict, answer, hold=None) -> None:
        """What an answer adds, counted now — a page's in the pages' share —; what its request held for it (`charge`) given
        back."""
        if hold and len(hold) > 3:
            #: AN ENTRY'S: what its answer added within what it held, the rest given back to its reservation; past it (a
            #: read-back holds nothing), drawn as an exit's
            added = extra(body, answer)
            if added > hold[0]:
                self.draw(hold[3], added - hold[0])
            elif hold[0] > added:
                try:
                    self.pacer.refund(hold[3], hold[0] - added, hold[1])
                except Exception:                           # noqa: BLE001 — never blocks a read made
                    import logging
                    logging.getLogger(__name__).warning("a hold not given back", exc_info=True)
            return
        if hold and hold[2:] == ("pages",):
            try:
                self.pages.take(extra(body, answer), 1 << 62, shared=False)
            except Exception:                               # noqa: BLE001 — never blocks an exit nor a count
                import logging
                logging.getLogger(__name__).warning("a read not counted", exc_info=True)
        else:
            self.count(extra(body, answer))
        self.give_back(hold)

    def give_back(self, hold) -> None:
        """A HOLD GIVEN BACK UNDER THE INSTANT IT WAS WRITTEN (Codex adversarial review of 95ac611b: given back later, its
        credit outlived the hold and let entries pass the line): both leave the minute together."""
        if hold:
            try:
                (self.pages if hold[2:] == ("pages",) else self.pacer).take(-hold[0], 1 << 62, at=hold[1], shared=False)
            except Exception:                               # noqa: BLE001 — never blocks an exit nor a count
                import logging
                logging.getLogger(__name__).warning("a hold not given back", exc_info=True)

    def reader(self, read):
        """`read` (`body → answer`), each request written before it is sent: a page's counted, a ticket's refused at the
        reserve (`low`)."""
        def charged(body):
            held = self.charge([body])[0]
            got = read(body)                            # failed, its hold kept: its answer may have been weighed
            self.answered(body, got, held)
            return got
        charged.budget, charged.__wrapped__ = self, read
        return charged
