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
costs 33, a stop moved 39, a « Place order » 255, a ticket changed on an open page 0 (its browser's reads). RESERVE = 400
leaves the exits at least ten stops moved or twelve closes in any minute whatever else read; under the entries' line,
the pages and the hourly pass each keep to their own share (PAGES, PASS), the entries keep the rest — one « Place
order » a minute at least, three with nothing else reading."""
from __future__ import annotations

import contextlib
import contextvars
import math
import threading
import time
from pathlib import Path

from openinterests.market.candles import PAGES_SHARE, PASS_SHARE

#: HYPERLIQUID'S MINUTE FOR ONE ADDRESS, and its documented weights (« Rate limits and user limits », read 2026-11-20):
#: these 2, `userRole` 60, every other info request 20; these add one per 20 items returned, candles one per 60; an
#: action 1 + one per 40 orders
MINUTE, RESERVE, EXIT_WAIT_S = 1200, 400, 10.0
#: THE SHARES UNDER THE ENTRIES' LINE (MINUTE - RESERVE = 800), each its reader's own whatever the others leave: the pages
#: (warm reads, views, tickets drawn) PAGES; the hourly pass PASS (`scripts/machine/markets_facts.py`, under its own
#: ceiling of 600 for the whole machine too). What is left — 350 at least, less the capture's and the follow's few — is the
#: entries' and the tickets' share, guaranteed: they are admitted while the minute stays under the line
PAGES, PASS = PAGES_SHARE, PASS_SHARE
#: THE VIEWS' ROOM IN THE PAGES' SHARE (Testnet, 2026-11-20 21:23 UTC: one signed page kept its prices warm every 3 s —
#: `metaAndAssetCtxs`, 20 a read — and spent the pages' whole share; its own account's view, its one read refused, said
#: « State unreadable » five times and stayed blurred): the reads kept warm (`warming`) stop at PAGES - VIEW_ROOM, what a
#: page waits for — its view, its ticket, its column — keeps this much at least. The share itself is unchanged
VIEW_ROOM = 60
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
#: A PRESS NOT ADMITTED WAITS THIS LONG AT MOST FOR ROOM BEFORE « Busy » IS SAID — before anything is placed; never after
#: it: what follows draws from its reservation. What it claims, and what it still waits for (`candles._pending`), holds
#: the pass (its ceiling of 600 for the whole machine), the pages and the other entries (the line) back — never an exit —,
#: so what leaves the minute is its own: the pass's and the pages' reads spread over their minute free 450 / 60 = 7.5 a
#: second, 90 within 12 s. A LONE USER'S WORST MINUTE (Codex adversarial reviews of 19d36b7e, 07901860, 674b3bd4), the
#: pass and the pages at their whole shares (300 + 150), `perpDexs` (20): Mainnet (11 builder dexes) its states (24) and
#: its 314 fit; with its first leverage set in the same minute (81), 89 over — 12 s; Testnet its discovery (40) and its
#: 354, 44 over — 6 s; with its leverage, 145 over — 19 s, past this: « Busy » at its press, only while the hourly pass
#: reads (:20–:50). Past this, a burst of presses
PRESS_WAIT_S = 12.0


#: THE GUARANTEE AFTER THE PRESS (Codex adversarial review of 674b3bd4): a lone user whose account does not change elsewhere
#: during the gesture is never refused after the press — its reservation holds every read and send of its steps, and a
#: stated margins (`relay.ASKED_AGAIN`, `relay.ROWS_MORE`); if the account changes beyond them (dexes found or held
#: since), a step's read past the
#: reservation waits for room under the entries' line — the pass and the pages held back, never the exits' reserve — at
#: most this long, and at worst is refused: its entry not sent, what it placed removed, nothing left unprotected
DRAW_WAIT_S = 10.0
#: A STEP'S CHECKS AFTER SUCH A WAIT (Codex adversarial review of f071a103: the wait resumed mid-check, on facts read before
#: it — a stop cancelled, the GO ended meanwhile, never seen): within `rechecking`, a read that had to wait is not made —
#: `Recheck` raised — and the step's checks all start again from scratch; the room waited for, kept in the reservation, is
#: what the checks drew until then and that read (`[drawn]`), and a few rows more (RECHECK_ROWS): all of them again
_RECHECK: "contextvars.ContextVar[list | None]" = contextvars.ContextVar("openinterests_read_recheck", default=None)
RECHECK_ROWS = 10


class Recheck(Exception):
    """A STEP'S CHECK READ HAD TO WAIT FOR ROOM (`rechecking`): nothing of it read; every check of the step read again
    (`relay.Trading._checks`). Not an `OSError`: never taken for a read refused."""


@contextlib.contextmanager
def rechecking():
    """The reads within are a step's checks: one that waits for room raises `Recheck` once the room is claimed."""
    token = _RECHECK.set([0])
    try:
        yield
    finally:
        _RECHECK.reset(token)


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
    (`keep_shown`) — never a read of the exits' reserve."""

    keep_shown = True


class RateLimited(Busy):
    """HYPERLIQUID'S OWN 429 (its minute for this address full): nothing done — never an outcome unknown."""


def weight(body: dict) -> int:
    kind = body.get("type")
    return 2 if kind in LIGHT else 60 if kind == "userRole" else 20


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
    """The reads within keep a page's prices warm (`Desk.warm`): a page's, and stopped VIEW_ROOM short of its share."""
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
            #: DRAWN FROM AN ENTRY'S RESERVATION, NEVER REFUSED NOR WAITED FOR — its read-backs' too: nothing held for an
            #: answer's most — what it adds is drawn as it is counted (`answered`)
            at = self.spend(sum(weight(b) for b in bodies), urgent=urgent)     # a read-back an exit's, never refused
            return [(0, at, self.who, rid) for _b in bodies]
        #: A PAGE'S TOO, IN THE PAGES' SHARE (Codex adversarial review of b4b69db3: a page's fills, their rows counted
        #: outside it, passed it and the entries' line)
        page = not urgent and _LOW.get() is None and _BACK.get()
        held = [MOST.get(b.get("type"), 100 if b.get("type") in PER_20 else 0)
                if not urgent and (_LOW.get() is not None or page) else 0 for b in bodies]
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
            #: DRAWN FROM ITS ENTRY'S RESERVATION — PAST IT, OR ONCE IT LEFT THE MINUTE, AN ENTRY'S READ ADMITTED UNDER THE
            #: ENTRIES' LINE ONLY (security review of e464bf44: unbounded, a client looping its step read for free past
            #: the line): no room, it WAITS for it as its press did, at most DRAW_WAIT_S (Codex adversarial review of
            #: 674b3bd4: the account changed elsewhere during the gesture), then `Busy` — its step not sent, what it placed
            #: removed. An exit's (a read-back) counted, never refused
            at = self.clock()
            if urgent or _BACKS.get():
                self.draw(rid, w)
                return at
            try:
                wait = self.pacer.draw(rid, w, self.minute - self.reserve)
                if wait is not None:
                    #: WHAT IT LACKS CLAIMED AS IT LEAVES THE MINUTE; waited, a step's checks start again (`rechecking`)
                    drawn = _RECHECK.get()
                    if self._claim(w + (drawn[0] + RECHECK_ROWS if drawn else 0), rid, 0.0, step=True) and drawn:
                        raise Recheck()
                    wait = self.pacer.draw(rid, w, self.minute - self.reserve)
            except Busy:
                raise
            except OSError:
                return at                                   # unwritable: as `count`, the read made
            if wait is not None:
                raise Busy(wait)
            drawn = _RECHECK.get()
            if drawn:
                drawn[0] += w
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
                self.sleep(wait)
                waited += wait
        except OSError:
            pass                                        # an exit's or a page's read never fails on its count
        self.count(w)

    def reservation(self, w: int, rid: "str | None" = None, *, waited: float = 0.0) -> str:
        """AN ENTRY'S WHOLE COST WRITTEN IN THE MINUTE AT ITS PRESS, under the entries' line (MINUTE - RESERVE) — its id
        (`rid`, or a new one), what its reads and sends draw from (`low`'s `draw`). Not all of it fits: what fits claimed,
        the rest waited for as the minute's spends leave (the pass and the pages held back, `candles._pending`), at most
        PRESS_WAIT_S — never all of it within that time (a burst of presses), `Busy`, nothing kept, nothing placed.
        Hyperliquid's 429 held back the same way (`hot`). `waited`: the seconds its press already waited (its discovery)."""
        import secrets
        rid = rid or secrets.token_hex(8)
        self._claim(w, rid, waited)
        return rid

    def _claim(self, w: int, rid: str, waited: float, *, step: bool = False) -> float:
        """Reservation `rid` brought to `w`, waited for at most PRESS_WAIT_S — `step`, A STEP'S READ PAST ITS RESERVATION
        (`spend`), at most DRAW_WAIT_S, what it held kept whatever happens —, else `Busy`. The seconds it waited."""
        bound, start = DRAW_WAIT_S if step else PRESS_WAIT_S, waited
        while True:
            hot = getattr(self, "_hot", 0.0) - self.clock()
            wait = hot if hot > 0 else self.pacer.reserve(rid, w, self.minute - self.reserve, bound - waited, keep=step)
            if wait is None:
                return waited - start
            if wait < 0 or waited + wait > bound:
                #: NEVER IN TIME: a press's claim given back whole; a step's, only what it still waited for
                self.pacer.settle(rid) if step else self.release(rid)
                raise Busy(self._room_in(w))
            wait = min(wait, bound - waited)
            self.sleep(wait)
            waited += wait

    def _room_in(self, w: int) -> float:
        """The seconds until the minute has room for `w` under the entries' line, as it stands (what « Busy » says)."""
        import json
        now = self.clock()
        try:
            spends = sorted(s for s in json.loads(self.pacer.window.read_text()) if s[0] > now - 60)
        except (OSError, ValueError):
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
        except OSError:
            import logging
            logging.getLogger(__name__).warning("a read not counted", exc_info=True)

    def release(self, rid: "str | None") -> int:
        """What is left of reservation `rid` given back to the minute (its sequence ended, undone, or never begun) — how
        much; 0 when none is left or it already left the minute."""
        try:
            return self.pacer.unreserve(rid) if rid else 0
        except OSError:
            import logging
            logging.getLogger(__name__).warning("a reservation not given back", exc_info=True)
            return 0

    def count(self, w: int) -> None:
        """Counted, never waited for, never refused — a count that cannot be written is logged, the read made; a hold
        given back negative."""
        try:
            if w:
                self.pacer.take(w, 1 << 62)
        except OSError:
            import logging
            logging.getLogger(__name__).warning("a read not counted", exc_info=True)

    def answered(self, body: dict, answer, hold=None) -> None:
        """What an answer adds, counted now — a page's in the pages' share —; what its request held for it (`charge`) given
        back."""
        if hold and len(hold) > 3:
            self.draw(hold[3], extra(body, answer))     # an entry's, drawn from its reservation
            return
        if hold and hold[2:] == ("pages",):
            try:
                self.pages.take(extra(body, answer), 1 << 62, shared=False)
            except OSError:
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
            except OSError:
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
