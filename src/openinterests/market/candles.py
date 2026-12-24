"""HYPERLIQUID CANDLES FOR MOMENTUM BREAKOUT SWING — read, checked, paced.

Mandate §3bis. `read` returns the CLOSED candles of one instrument and
interval as `{t, o, h, l, c, v}` Decimals, oldest first; a candle is closed
when its close stamp `T` is before the read instant. An answer that is not
understood is `Unavailable`, never a partial list.

`require_last_daily` and `require_contiguous` turn the freshness rules
into named failures (`NotServed`, `Gap`) that the scan maps to its
exclusions.

THE QUOTA. `candleSnapshot` weighs 20 plus 1 per 60 items returned, out of
1 200 per minute per IP address. `Pacer` holds a rolling minute under its
budget (900 by default, leaving room for anything else on the VPS); the
follow uses the WebSocket feed and spends none of it.
"""
from __future__ import annotations

import fcntl
import json
import math
import os
import threading
import time
from collections import deque
from pathlib import Path
from decimal import Decimal, InvalidOperation

from openinterests.market.hl_info import Unavailable, post_json

INTERVAL_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "12h": 43_200_000,
               "1d": 86_400_000}
BASE_WEIGHT = 20
DEFAULT_BUDGET = 900


#: THE DAILY CANDLES' FOLDER under a data root, and a market's file name — the Daily cache's and the cards' pictures'
#: (`daily_cache`, `chart`), written here so that a reader of the kept candles imports no picture module
DAILY_DIR = "candles-1d"


def _safe(coin: str) -> str:
    return coin.replace(":", "_").replace("/", "_")


class NotServed(Exception):
    """The candle a rule needs is not served closed yet."""


class Gap(Exception):
    """A candle is missing inside the history."""


def weight(items: int) -> int:
    return BASE_WEIGHT + math.ceil(items / 60)


class Pacer:
    """Waits so that the weight spent over any rolling minute stays under budget."""

    def __init__(self, budget_per_min: int = DEFAULT_BUDGET, *, clock=time.time,
                 sleep=time.sleep):
        self.budget, self.clock, self.sleep = budget_per_min, clock, sleep
        self.spends = deque()
        self.total = 0

    def spent_in_last_minute(self) -> int:
        now = self.clock()
        while self.spends and self.spends[0][0] <= now - 60:
            self.spends.popleft()
        return sum(w for _, w in self.spends)

    def spend(self, w: int) -> None:
        while self.spends and self.spent_in_last_minute() + w > self.budget:
            self.sleep(max(self.spends[0][0] + 60 - self.clock(), 0.05))
        self.spends.append((self.clock(), w))
        self.total += w


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


#: THE MOST A SPEND OR A CLAIM'S TARGET WEIGHS, EITHER WAY, AND HOW FAR FROM NOW ITS INSTANT MAY BE (Codex adversarial
#: review of acd6b511: finite rows of ±1e308 summed to NaN, a reservation admitted and the window rewritten)
SPEND_CAP, SPEND_SPAN_S = 100_000, 2 * 86_400


def _spend_ok(s, now: float) -> bool:
    """A SPEND AS THE WINDOW WRITES ONE (Codex adversarial reviews of ca138579 and acd6b511: NaN, a row without its
    weight, ±1e308 read as spends): `[instant, weight, reader]`, a reservation's or a pool's tag fourth (its id, `OVER`),
    a claim's target fifth — instant finite and at most SPEND_SPAN_S ahead of now, weight and target finite and within
    ±SPEND_CAP, reader and tag strings. AN INSTANT IN THE PAST IS NEVER CORRUPT (automated security review of fd76a6f6:
    the window is pruned only when written, so a service stopped longer than the span left rows every capped writer
    refused forever and nothing could rewrite): it has merely left the minute."""
    return (isinstance(s, list) and 3 <= len(s) <= 5 and _number(s[0]) and s[0] <= now + SPEND_SPAN_S
            and _number(s[1]) and abs(s[1]) <= SPEND_CAP and isinstance(s[2], str)
            and (len(s) < 4 or isinstance(s[3], str)) and (len(s) < 5 or _number(s[4]) and abs(s[4]) <= SPEND_CAP))


class FrozenClock(RuntimeError):
    """A READER'S WAIT THAT CAN NEVER END: its clock did not move across three sleeps (`SharedPacer.spend`) — a test's
    frozen clock with a real or empty sleep, never production's time. Said, never slept on for ever."""


class Deferred(Exception):
    """A SPEND NOT MADE WITHIN ITS PACER'S BOUND (`SharedPacer.within`): nothing written — the seconds still to wait."""

    def __init__(self, seconds: float):
        self.seconds = max(1, math.ceil(seconds))
        super().__init__(f"deferred {self.seconds} s")


class Unreadable(OSError):
    """THE SHARED MINUTE'S FILE THERE BUT NOT READ — unreadable, or not a list of spends (Codex adversarial review of
    c63cc94f: read as an empty minute, a reservation admitted and the window overwritten — 330 shown for 1 100 spent).
    A reader under a ceiling refuses; a count is written to the ledger only; the window never rewritten from it."""


#: AN ENTRY'S SPEND PAST ITS RESERVATION, WRITTEN AGAINST THE MACHINE'S POOL (`SharedPacer.draw`'s `pool`): its tag
OVER = "over"


def _until_room(spends, now: float, room_for: int, ceiling: int) -> float:
    """The seconds until the minute's spends leave room for `room_for` under `ceiling` (0.05 at least)."""
    over = sum(s[1] for s in spends) + room_for - ceiling
    for s in sorted(spends) if over > 0 else ():
        over -= s[1]
        if over <= 0:
            return max(s[0] + 60 - now, 0.05)
    return 0.05 if over <= 0 else 60.0


class SharedPacer(Pacer):
    """THE VPS'S ONE READ BUDGET (rules v3, 2026-10-01): every Momentum reader —
    the scans, the 4h detection, the captures, the follow — spends from the
    same rolling minute, kept in a file under an exclusive lock, so that their
    sum stays under `budget` whatever runs at the same time. Each spend is
    also appended to the day's ledger (`reads-YYYY-MM-DD.jsonl`: instant,
    weight, reader), from which the per-minute load is measured; seven days
    of ledger are kept."""

    LEDGER_DAYS = 7
    #: THE ALERT'S PRIORITY (measured 2026-10-02 00:00 UTC: next to the Asia
    #: scan, the detection finished 127.5 s after the close). While a priority
    #: reader holds it, the others wait (at most YIELD_S), and it may spend up
    #: to PRIORITY_BUDGET a minute — under Hyperliquid's 1 200, with room for
    #: the paper pilot's reads (about 80 a minute), which are outside.
    PRIORITY_BUDGET = 1050
    HOLD_S = 120
    YIELD_S = 300

    def __init__(self, folder, who: str, budget_per_min: int = DEFAULT_BUDGET, *,
                 clock=time.time, sleep=time.sleep, priority: bool = False, share: "int | None" = None,
                 within: "float | None" = None):
        super().__init__(budget_per_min, clock=clock, sleep=sleep)
        #: THE MOST A SPEND WAITS (`Deferred` past it), None: as long as it takes
        self.within = within
        #: ITS OWN SHARE OF THE MINUTE (the read budget, `orders.budget`: the hourly pass, the pages), whatever the others
        #: leave — the spends written with their reader's name
        self.folder, self.who, self.share = Path(folder), who, share
        self.folder.mkdir(parents=True, exist_ok=True)
        self.window = self.folder / "window.json"
        self.marked = None                      # the capture's marker as this pacer last wrote it
        self.priority = priority
        self.flag = self.folder / "priority.json"
        self.holding = False
        self.yielded = 0.0

    def hold(self) -> None:
        """Take the priority until `release` (or HOLD_S after the last spend)."""
        self.holding = True
        self._mark()

    def release(self) -> None:
        self.holding = False
        try:
            self.flag.unlink()
        except FileNotFoundError:
            pass

    def _mark(self) -> None:
        #: ONE TEMPORARY FILE PER WRITER: two holders of the same folder wrote
        #: through one name and the second replace failed (VPS, 2026-10-02
        #: 16:00:05 UTC). The flag itself is still replaced atomically.
        tmp = self.flag.with_name(f"priority.json.{os.getpid()}.{id(self)}.tmp")
        tmp.write_text(json.dumps({"who": self.who, "until": self.clock() + self.HOLD_S}))
        os.replace(tmp, self.flag)

    def _minute(self, now: float) -> list:
        """The spends of the last minute: none when the window was never written; `Unreadable` when it is there and
        cannot be read as spends — never an empty minute for a minute unread."""
        try:
            raw = self.window.read_bytes()
        except FileNotFoundError:
            return []
        except OSError as exc:
            raise Unreadable(f"{self.window}: {exc}") from exc
        try:
            got = json.loads(raw.decode("utf-8"))
            if not isinstance(got, list) or not all(_spend_ok(s, now) for s in got):
                raise TypeError("not a list of spends")
            if not math.isfinite(sum(s[1] for s in got)):
                raise ValueError("its total not a number")
        except (ValueError, TypeError) as exc:              # UnicodeDecodeError among them
            raise Unreadable(f"{self.window}: {exc}") from exc
        return [s for s in got if s[0] > now - 60]

    # -- THE ENTRIES' QUEUE (framing 67, Fable's review of #1514, the retained model) ------------------------------------
    #: A PRESS WITHOUT ROOM WRITES NO WEIGHT: it holds a TICKET — `{account: [target, first ask, last ask]}` in
    #: `queue.json`, read and written under the window's lock only. One an account (a new gesture replaces its target and
    #: keeps its rank). THE HEAD: the oldest ticket asked again within TICKET_LIFE_S; a ticket not asked again just
    #: disappears — nothing to give back. While a head lives, every reader but an exit is admitted only if the minute,
    #: its weight and the head's target stay within the entries' line (`_head_holds`); the head is admitted at once, its
    #: whole reservation written, when the minute and its target fit (`ticket`).

    def _queue(self, now: float) -> dict:
        """The live tickets (asked again within TICKET_LIFE_S); none when the file is absent or unreadable — the line still
        holds every reader, a press only loses its rank."""
        try:
            got = json.loads((self.folder / "queue.json").read_text())
        except (OSError, ValueError):
            return {}
        #: EACH TICKET AS `ticket` WRITES ONE, ELSE NONE (Codex adversarial review of 0fa93b22: a ticket past the line or
        #: asked « in the future » a permanent head, a target too large for a number an exception on every path): a
        #: whole target within the line, its asks finite numbers, the first not after the last, the last not ahead of now
        def ok(k, v):
            return (isinstance(k, str) and isinstance(v, list) and len(v) == 3
                    and type(v[0]) is int and 0 < v[0] <= ENTRIES_LINE
                    and all(type(x) in (int, float) and math.isfinite(x) for x in v[1:])
                    and v[1] <= v[2] <= now + 1 and now - v[2] < TICKET_LIFE_S)
        return {k: [v[0], float(v[1]), float(v[2])] for k, v in got.items() if ok(k, v)} \
            if isinstance(got, dict) else {}

    def _save_queue(self, queue: dict) -> None:
        tmp = self.folder / f"queue.json.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(queue))
        os.replace(tmp, self.folder / "queue.json")

    @staticmethod
    def _head(queue: dict) -> "str | None":
        return min(queue, key=lambda k: (queue[k][1], k)) if queue else None

    def _head_holds(self, spends, w: int, now: float, but: "str | None" = None) -> "float | None":
        """A LIVING HEAD (not `but`) HOLDS `w` BACK when the minute, `w` and its target pass the entries' line: the
        seconds until they fit; else None."""
        queue = self._queue(now)
        head = self._head(queue)
        if head is None or head == but:
            return None
        if sum(s[1] for s in spends) + w + queue[head][0] <= ENTRIES_LINE:
            return None
        return _until_room(spends, now, w + queue[head][0], ENTRIES_LINE)

    def ticket(self, account: str, rid: str, w: int, ceiling: int) -> "float | None":
        """AN ENTRY'S PRESS IN THE QUEUE: its ticket written or asked again (its rank kept, its target `w`); THE HEAD AND
        THE MINUTE WITH `w` WITHIN `ceiling`: its whole reservation written under `rid` — None —, its ticket removed. Else
        nothing written but the ticket, the seconds until it may fit returned."""
        def change(spends, now):
            queue = self._queue(now)
            mine = queue.get(account)
            #: ITS RANK ITS ARRIVAL — never tied with an earlier one at the same instant (then the head would turn on names)
            queue[account] = [int(w), mine[1] if mine else max([now] + [v[1] + 1e-6 for v in queue.values()]), now]
            head = self._head(queue)
            if head == account and sum(s[1] for s in spends) + w <= ceiling:
                del queue[account]
                self._save_queue(queue)
                spends.append([now, w, self.who, rid])
                return None, [{"t": round(now, 3), "w": w, "who": self.who, "rsv": rid}]
            self._save_queue(queue)
            return _until_room(spends, now, queue[head][0], ceiling), ()
        return self._locked(change)

    def _ledger_only(self, now: float, w: int) -> None:
        """A COUNT WHOSE WINDOW IS UNREADABLE: the day's ledger alone says it, the window left as it is (never rewritten
        from a minute unread)."""
        import logging
        logging.getLogger(__name__).warning("the shared minute unreadable: %s counted in the ledger only", w)
        with open(self.folder / f"reads-{time.strftime('%Y-%m-%d', time.gmtime(now))}.jsonl", "a") as ledger:
            ledger.write(json.dumps({"t": round(now, 3), "w": w, "who": self.who}) + "\n")

    def _held_by_another(self) -> bool:
        if self.holding:
            return False
        try:
            return json.loads(self.flag.read_text())["until"] > self.clock()
        except (OSError, ValueError, KeyError, TypeError):
            return False

    def _try(self, w: int) -> "float | None":
        """Spend `w` now if the shared minute allows it; else the seconds to wait."""
        with open(self.folder / "window.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                now = self.clock()
                try:
                    spends = self._minute(now)
                except Unreadable:
                    return 1.0                          # unread: never read past it, never written over
                if self.who == "capture":
                    touch_capturing(self.folder, now)   # it runs: the other background readers stand aside
                    self.marked = repr(float(now))
                if self.who == NIGHT:
                    #: A READ THAT CAN NEVER FIT THE CEILING NOW (Testnet's 61 while a signed asset page is open, a read of
                    #: 120; review of #1825): refused at once, the others never held for it (`spend` raises `Deferred`)
                    if w > background_share(self.folder, now):
                        return NIGHT_TOO_HEAVY
                    touch_night(self.folder, now)       # it runs: the other background readers stand aside
                if self.who == PROPOSED:
                    #: PAST WHAT IS LENT, NO HOLD: the room the others would leave could not be lent (a page asking coin
                    #: after coin never keeps the pass aside)
                    self.capped = self._over_lend(spends, w, now)
                    if self.capped is not None:
                        return self.capped
                    self.hold_others(now + PROPOSING_S)     # it waits: the other background readers stand aside
                if self._held_by_another() and self.yielded < self.YIELD_S:
                    return 1.0
                budget = self.PRIORITY_BUDGET if self.holding else self.budget
                if spends and sum(s[1] for s in spends) + w > budget:
                    return max(spends[0][0] + 60 - now, 0.05)
                held = self._head_holds(spends, w, now)
                if held is not None:
                    return held
                #: THE CAPTURE'S OWN SLICE OF THE BACKGROUND (Fable's decision of 2026-11-24, option D: 172 captures killed
                #: at 60 s since #1506, the Markets pass reading the whole ceiling): while one runs (`CAPTURING`), the
                #: other background readers leave it the ceiling; the capture itself says it runs at each ask
                if self.who in BACKGROUND and self.who != "capture" and capturing(self.folder, now):
                    return CAPTURE_ASK_S
                #: A TICKET'S PROPOSED PRICES LENT THE BACKGROUND'S ROOM (`ProposedPacer`; Mainnet, 2026-11-25 14:33Z: the
                #: pages' share alone never held a cold opening, the sheet empty an hour): while they wait for it
                #: (`PROPOSING`), the other background readers but the capture leave it to them
                if self.who in BACKGROUND and self.who not in ("capture", PROPOSED) and proposing(self.folder, now):
                    return PROPOSING_ASK_S
                #: THE NIGHT'S OWN SLICE OF THE BACKGROUND (Mainnet, 2026-12-17 to 2026-12-22: its reads of 120 fit only
                #: when the others spent 72 at most in the minute, the background at 186 a minute all night — one read
                #: admitted in 29 minutes, the rest never, every account's history review unwritten five days): while it
                #: runs (`NIGHT_RUNNING`), the other background readers but NIGHT_BESIDE leave it the ceiling
                if self.who in BACKGROUND and self.who not in NIGHT_BESIDE and night_running(self.folder, now):
                    return NIGHT_ASK_S
                if self.who in ASIDE_FOR_REVIEWS and reviewing(self.folder, now):
                    return 1.0
                wait = self._over_share(spends, w, now)
                if wait is None and self.who in BACKGROUND:
                    wait = self._over_background(spends, w, now)
                if wait is not None:
                    return wait
                spends.append([now, w, self.who])
                tmp = self.window.with_name("window.json.tmp")
                tmp.write_text(json.dumps(spends))
                os.replace(tmp, self.window)
                day = time.strftime("%Y-%m-%d", time.gmtime(now))
                with open(self.folder / f"reads-{day}.jsonl", "a") as ledger:
                    ledger.write(json.dumps({"t": round(now, 3), "w": w, "who": self.who})
                                 + "\n")
                return None
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def count(self, w: int, *, wait: bool = True) -> None:
        """COUNTED, NEVER WAITED FOR: the reads of an order's path (the Testnet
        trader, a few weight units a minute) are written in the shared minute
        and the ledger, so every other reader sees them, but never wait on a
        priority or the budget — an order confirmed during the detection
        leaves at once (Momentum Testnet, 2026-10-02). `wait=False` (a page's
        read, plan A3 lot 4a): not even for the window's lock — held, the
        day's ledger alone says it."""
        with open(self.folder / "window.lock", "a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                now = self.clock()
                with open(self.folder / f"reads-{time.strftime('%Y-%m-%d', time.gmtime(now))}.jsonl", "a") as ledger:
                    ledger.write(json.dumps({"t": round(now, 3), "w": w, "who": self.who}) + "\n")
                self.total += w
                return
            try:
                now = self.clock()
                try:
                    spends = self._minute(now)
                except Unreadable:
                    self._ledger_only(now, w)           # counted, never refused, the window never written over
                    self.total += w
                    return
                spends.append([now, w, self.who])
                tmp = self.window.with_name("window.json.tmp")
                tmp.write_text(json.dumps(spends))
                os.replace(tmp, self.window)
                day = time.strftime("%Y-%m-%d", time.gmtime(now))
                with open(self.folder / f"reads-{day}.jsonl", "a") as ledger:
                    ledger.write(json.dumps({"t": round(now, 3), "w": w, "who": self.who})
                                 + "\n")
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
        self.total += w

    def take(self, w: int, ceiling: int, at: "float | None" = None, *, shared: bool = True,
             exits: bool = False) -> "float | None":
        """WRITTEN ONLY WITHIN `ceiling` (the gestures' read budget, `orders.budget`): `w` written in the shared minute
        and the ledger when the minute's sum stays within `ceiling` — None —, else nothing written and the seconds until
        enough of the minute has passed for it. Never yields to a priority: a gesture's turn is its budget's. `at`: the
        instant it is written under (a hold given back under its own, so that both leave the minute together).
        `shared` False: written whatever its own share (`share`) — what an answer added, already spent."""
        with open(self.folder / "window.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                now = self.clock()
                try:
                    spends = self._minute(now)
                except Unreadable:
                    #: AN EXIT'S OR A COUNT'S: counted in the ledger, admitted; UNDER A CEILING: refused — never written
                    if exits or ceiling >= 1 << 62:
                        self._ledger_only(now, w)
                        self.total += w
                        return None
                    return 1.0
                over = sum(s[1] for s in spends) + w - ceiling
                for at, x, *_who in spends if over > 0 else ():
                    over -= x
                    if over <= 0:
                        return max(at + 60 - now, 0.05)
                if over > 0:
                    return 60.0
                #: AN EXIT AND A COUNT ARE NEVER HELD BY THE QUEUE'S HEAD
                held = None if exits or ceiling >= 1 << 62 else self._head_holds(spends, w, now)
                if held is not None:
                    return held
                wait = self._over_share(spends, w, now) if shared else None
                if wait is not None:
                    return wait
                spends.append([now if at is None else at, w, self.who])
                tmp = self.window.with_name(f"window.json.{os.getpid()}.tmp")
                tmp.write_text(json.dumps(spends))
                os.replace(tmp, self.window)
                with open(self.folder / f"reads-{time.strftime('%Y-%m-%d', time.gmtime(now))}.jsonl", "a") as ledger:
                    ledger.write(json.dumps({"t": round(now, 3), "w": w, "who": self.who}) + "\n")
                self.total += w
                return None
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def _locked(self, change):
        """`change(spends, now)` under the window's lock, on the minute's spends: the window replaced and the ledger lines
        it returns written when there are any — its own result returned."""
        with open(self.folder / "window.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                now = self.clock()
                spends = self._minute(now)              # unreadable: `Unreadable`, nothing written
                got, lines = change(spends, now)
                if lines:
                    tmp = self.window.with_name(f"window.json.{os.getpid()}.tmp")
                    tmp.write_text(json.dumps(spends))
                    os.replace(tmp, self.window)
                    with open(self.folder / f"reads-{time.strftime('%Y-%m-%d', time.gmtime(now))}.jsonl",
                              "a") as ledger:
                        ledger.write("".join(json.dumps(x) + "\n" for x in lines))
                return got
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    def reserve(self, rid: str, w: int, ceiling: int, within: float = 0.0) -> "float | None":
        """A RESERVATION (`orders.budget`): `w` held in the minute under its id `rid` — WHOLE OR NOTHING — within `ceiling`
        and behind a living head of the queue (`_head_holds`): None once it holds all of it; else nothing written, the
        seconds until it may fit, or -1.0 when not within `within` seconds. Drawn from by `draw`, given back by
        `unreserve`; left alone, it leaves the minute 60 s after it was written."""
        def change(spends, now):
            mine = next((s for s in spends if len(s) > 3 and s[3] == rid), None)
            have = mine[1] if mine else 0
            if mine is not None and have >= w:
                return None, ()
            wait = 0.05 if sum(s[1] for s in spends) + w - have <= ceiling else \
                _until_room(spends, now, w - have, ceiling)
            held = self._head_holds(spends, w - have, now)
            if sum(s[1] for s in spends) + w - have <= ceiling and held is None:
                lines = [{"t": round(mine[0], 3), "w": -have, "who": self.who, "rsv": rid}] if mine else []
                if mine:
                    spends.remove(mine)
                spends.append([now, w, self.who, rid])
                lines.append({"t": round(now, 3), "w": w, "who": self.who, "rsv": rid})
                return None, lines
            wait = max(wait, held or 0.0)
            return (wait if wait <= within else -1.0), ()
        return self._locked(change)

    def draw(self, rid: str, w: int, *, pool: "int | None" = None, minute: int = 1200) -> "float | None":
        """`w` SPENT NOW BY THE HOLDER OF RESERVATION `rid`: taken off it while it holds that much in the minute — None,
        never refused, never waited for. `pool` None: past it, counted whatever the minute (an exit's, an answer's rows).
        A `pool` (an entry's read, `orders.budget.COMPLETION`): past it, written tagged (`OVER`) only while the minute's
        tagged spends stay within `pool` AND the whole minute within `minute` — else nothing written, the seconds its
        oldest spend has left to stay returned (security review of e464bf44: draws unbounded, a client looping its step
        read for free past the line)."""
        def change(spends, now):
            mine = next((s for s in spends if len(s) > 3 and s[3] == rid), None)
            d = min(w, mine[1]) if mine is not None and w > 0 else 0
            rest = w - d
            if pool is not None and rest > 0 and (
                    sum(s[1] for s in spends if len(s) > 3 and s[3] == OVER) + rest > pool
                    or sum(s[1] for s in spends) + rest > minute):
                return max(min((s[0] for s in spends), default=now) + 60 - now, 0.05), ()
            lines = [{"t": round(now, 3), "w": w, "who": self.who}]
            if d:
                mine[1] -= d
                lines.append({"t": round(mine[0], 3), "w": -d, "who": self.who, "rsv": rid})
            spends.append([now, d, self.who]) if d else None
            if rest:
                spends.append([now, rest, self.who] + ([OVER] if pool is not None else []))
            return None, lines
        got = self._locked(change)
        if got is None:
            self.total += w
        return got

    def refund(self, rid: str, w: int, at: float) -> None:
        """`w` drawn at `at` under reservation `rid` and not used (an answer's most, held, `orders.budget.answered`) put
        back in it — or, the reservation gone from the minute, given back to the minute under that instant."""
        def change(spends, now):
            mine = next((s for s in spends if len(s) > 3 and s[3] == rid), None)
            if mine is not None:
                mine[1] += w
            spends.append([at, -w, self.who])
            return None, [{"t": round(at, 3), "w": -w, "who": self.who}] + (
                [{"t": round(mine[0], 3), "w": w, "who": self.who, "rsv": rid}] if mine is not None else [])
        self._locked(change)

    def renew(self, rid: str, until: "float | None" = None) -> bool:
        """RESERVATION `rid` WRITTEN AGAIN AT NOW, WHAT IS LEFT OF IT (`orders.budget.Budget.renew`; Codex adversarial
        review of 8c38d1d7: drawn from, never renewed, it left the minute 60 s after its claim while its gesture's steps
        were still valid): it holds the same room 60 s more — never more room, never a spend given back. NEVER PAST
        `until` (Codex adversarial review of 556c77f6: renewed at its deadline's edge it outlived it by a minute): written
        at `until` - 60 s at most, so that it leaves the minute at `until` whatever reads it, no request needed. False
        when it already left the minute, or would not be renewed."""
        def change(spends, now):
            mine = next((s for s in spends if len(s) > 3 and s[3] == rid), None)
            at = now if until is None else min(now, until - 60)
            if mine is None or at <= mine[0]:
                return False, ()
            lines = [{"t": round(mine[0], 3), "w": -mine[1], "who": self.who, "rsv": rid},
                     {"t": round(at, 3), "w": mine[1], "who": self.who, "rsv": rid}]
            mine[0] = at
            return True, lines
        return self._locked(change)

    def unreserve(self, rid: str) -> int:
        """Reservation `rid` removed from the minute, what is left of it given back — that much returned (0: none left,
        or gone already)."""
        def change(spends, now):
            mine = next((s for s in spends if len(s) > 3 and s[3] == rid), None)
            if mine is None:
                return 0, ()
            spends.remove(mine)
            return mine[1], [{"t": round(mine[0], 3), "w": -mine[1], "who": self.who, "rsv": rid}]
        return self._locked(change)

    def _over_share(self, spends, w: int, now: float) -> "float | None":
        """Past its own share (`share`): the seconds until enough of its own spends leave the minute; else None."""
        if self.share is None:
            return None
        mine = [s for s in spends if len(s) > 2 and s[2] == self.who]
        over = sum(s[1] for s in mine) + w - self.share
        for s in mine if over > 0 else ():
            over -= s[1]
            if over <= 0:
                return max(s[0] + 60 - now, 0.05)
        return 60.0 if over > 0 else None

    def _over_background(self, spends, w: int, now: float) -> "float | None":
        """PAST THE BACKGROUND'S ONE CEILING (`background_share`, framing 67): the seconds until enough of the background's
        spends — every reader of `BACKGROUND`, its own and the others' — leave the minute; else None. NEVER PAST IT, NOT
        EVEN ALONE (Codex adversarial review of 80b7ba3e: a lone read of 104 passed Testnet's 72): a read heavier than the
        ceiling now waits for the higher one — the signed asset page closed —, every read of these readers far under
        the lowest level at rest (a candle series 104 at most, 200 at rest)."""
        #: THE REVIEW'S DAY COUNTED WITH THEM (`review_pacer`): the margin it took is given back by the next ones, a
        #: ticket's proposed prices and the capture apart, never delayed by it
        beside = BACKGROUND if self.who in (PROPOSED, "capture") else BACKGROUND | {REVIEW}
        ours = [s for s in spends if len(s) > 2 and s[2] in beside]
        share = background_share(self.folder, now)
        over = sum(s[1] for s in ours) + w - share
        for s in ours if over > 0 else ():
            over -= s[1]
            if over <= 0:
                return max(s[0] + 60 - now, 0.05)
        if over > 0:
            return 1.0
        if beside is BACKGROUND:
            #: APART, YET NEVER WITH IT PAST WHAT THE LINE LEAVES BOTH (`beside_room`)
            both, room = [s for s in spends if len(s) > 2 and (s[2] in BACKGROUND or s[2] == REVIEW)], beside_room()
            if room and len(both) > len(ours) and sum(s[1] for s in both) + w > room:
                return _until_room(both, now, w, room)
        if self.who == PROPOSED:
            return None                                 # a trader's few reads, lent at once: the others smoothed after
        #: AND SMOOTHED — AT MOST share/60 A SECOND, ONE READ OF SLACK (framing 67, « Décision consolidée », 2026-11-24:
        #: at 06:39 the Markets pass read 199 in 9 s, the oldest of them leaving the minute only 35 s after the press):
        #: the background's reads as a cell rate (GCRA), its debt the time its minute's reads take at that rate
        rate, due = share / 60.0, None
        for s in sorted(ours):
            due = max(due if due is not None else s[0], s[0]) + s[1] / rate
        late = (due - now - SMOOTH_SLACK / rate) if due is not None and rate > 0 else 0.0
        return max(late, 0.05) if late > 0 else None

    def _over_lend(self, spends, w: int, now: float) -> "float | None":
        """PAST WHAT THE BACKGROUND CAN LEND THE PROPOSED PRICES IN A MINUTE — PROPOSED_LEND, and never more than its
        ceiling now (Codex adversarial review of dcfd650a: on Testnet's 61, 34 lent, a second 34 could never fit, yet
        each of its asks held the pass): the seconds until enough of their lent spends leave it; else None."""
        mine = sorted(s for s in spends if len(s) > 2 and s[2] == PROPOSED)
        most = min(PROPOSED_LEND, background_share(self.folder, now))
        over = sum(s[1] for s in mine) + w - most
        for s in mine if over > 0 else ():
            over -= s[1]
            if over <= 0:
                return max(s[0] + 60 - now, 0.05)
        return 60.0 if over > 0 else None

    def hold_others(self, until: float) -> None:
        """THE OTHER BACKGROUND READERS HELD UNTIL `until` (`PROPOSING`), the window's lock held by the caller — WITHIN
        ONE HOLD OF PROPOSING_HOLD_S + PROPOSING_S AT MOST, whatever the asks that extend it, THEN THE OTHERS' TURN
        PROPOSING_REST_S before any new one (Codex adversarial review of dcfd650a: renewed by each ask, retries could
        hold the pass for ever)."""
        now = self.clock()
        held = _proposing_hold(self.folder)
        if held is not None and held[0] <= now < held[1]:              # a hold running: extended within its bound
            end = min(max(held[1], until), held[0] + PROPOSING_HOLD_S + PROPOSING_S)
            if end > held[1]:
                touch_proposing(self.folder, held[0], end)
            return
        if held is not None and held[0] <= now < held[1] + PROPOSING_REST_S:
            return                                                     # just over: the others' turn
        touch_proposing(self.folder, now, min(until, now + PROPOSING_HOLD_S + PROPOSING_S))

    def held_for(self, seconds: float) -> None:
        """A REQUEST DEFERRED: the others held until its page asks again, `seconds`, PROPOSING_HOLD_S at most."""
        try:
            with open(self.folder / "window.lock", "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                try:
                    self.hold_others(self.clock() + min(max(seconds, 0.0), PROPOSING_HOLD_S) + PROPOSING_S)
                finally:
                    fcntl.flock(lock, fcntl.LOCK_UN)
        except OSError:
            import logging
            logging.getLogger(__name__).warning("the proposed prices' hold not written", exc_info=True)

    def end_capture(self) -> None:
        """A CAPTURE THAT ENDS REMOVES ITS MARKER AT ONCE (the coordinator, 2026-11-24: the other background readers
        stood aside CAPTURE_S more after each capture, about 4 minutes an hour) — ITS OWN ONLY (Codex's adversarial
        review of 1994b139): under the window's lock, only while it is still the instant this pacer wrote; CAPTURE_S's
        life is for a capture killed. Never raises."""
        if self.marked is None:
            return
        try:
            with open(self.folder / "window.lock", "a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                try:
                    path = self.folder / CAPTURING
                    if path.read_text() == self.marked:
                        path.unlink()
                finally:
                    fcntl.flock(lock, fcntl.LOCK_UN)
        except FileNotFoundError:
            pass
        except OSError:
            import logging
            logging.getLogger(__name__).warning("the capture's marker not removed: its life ends it", exc_info=True)

    def admit(self, w: int) -> bool:
        """`w` WRITTEN NOW IF EVERY CHECK OF `spend` ALLOWS IT — the budget, a press waiting, its share, the background's
        ceiling, a priority held —, else nothing written and False: never waited for (a reader that must not wait,
        `FollowService._gap_evidence`; Codex adversarial review of 5f181104: counted, it passed the background's ceiling)."""
        if self._try(w) is None:
            self.total += w
            return True
        return False

    def spend(self, w: int) -> None:
        waited, still = 0.0, 0
        while True:
            wait = self._try(w)
            if wait is None:
                self.total += w
                self.yielded = 0.0
                if self.holding:
                    self._mark()
                return
            if self.within is not None and waited + wait > self.within:
                raise Deferred(wait)                    # its bound reached: nothing written, the wait said
            if self.who == "capture":
                wait = min(wait, CAPTURE_ASK_S)         # asked again within its marker's life
            if self.who == NIGHT:
                if wait == NIGHT_TOO_HEAVY:
                    raise Deferred(wait)                # it can never fit this ceiling: nothing written, said
                wait = min(wait, NIGHT_ASK_S)           # asked again within its marker's life
            self.yielded += wait
            before = self.clock()
            self.sleep(wait)
            waited += wait
            #: A CLOCK THAT DOES NOT MOVE WHILE IT SLEEPS NEVER LETS A WAIT END (CI hang of #1514, 2026-11-24: a reader
            #: under a frozen test clock and the real sleep, told to wait for the background's rate, slept 35 min):
            #: three sleeps without it moving, said at once — never in production, where the clock is the time slept
            still = still + 1 if self.clock() <= before else 0
            if still >= 3:
                raise FrozenClock(f"{self.who}: {wait:.2f} s slept three times, its clock still at {before}")

    def prune(self) -> list:
        oldest = time.strftime("%Y-%m-%d", time.gmtime(self.clock() - self.LEDGER_DAYS * 86400))
        removed = []
        for path in sorted(self.folder.glob("reads-*.jsonl")):
            if path.stem[len("reads-"):] < oldest:
                path.unlink()
                removed.append(path.name)
        return removed


#: THE SHARES OF THE MACHINE'S MINUTE UNDER THE ENTRIES' LINE (`orders.budget`): the hourly pass's own, the pages' own
PASS_SHARE, PAGES_SHARE = 300, 150
#: THE ENTRIES' LINE (`orders.budget`: MINUTE - RESERVE), written here because nothing of the background's readers imports
#: the signed trading (`tests/test_orders_actions.py`, WIRED) — equal by test (`tests/test_entry_budget_compartments.py`)
ENTRIES_LINE = 800

#: THE BACKGROUND (framing 67, « Recommandation »: the line was promised several times — the pass 300, the pages 150, the
#: capture, the editor, the follow and the engine in no share at all, and an entry's whole reservation, 509 on Testnet —,
#: 1 121 at worst on Testnet, 942 on Mainnet): every reader no signed user waits on — the hourly pass of Markets, the
#: capture, the strategy editor (its preview, its levels, the Builder's Check; never a ticket's proposed prices, which
#: are a page's, `pages_pacer`), the follow, the engine — reads within ONE ceiling a minute together (`background_share`),
#: beside the pages' share and an entry's reservation, so that the three add up under the line. Past it, a reader waits in
#: its own loop and goes on by itself: deferred, never an error, nothing lost. The pass's own share (PASS_SHARE) stays its
#: most
#: THE BREAK / BOUNCE ENGINE'S PASS (`scripts/machine/hypotheses_pass.py`) is one of them: within the same ceiling
#: THE FUNDING KEPT PER HOUR (`kept_series.fill`, framing 88 lot 5): a few reads after each capture, admitted or not made
BACKGROUND = frozenset(("markets-facts", "capture", "strategy-editor", "follow", "strategies", "hypotheses", "series"))
#: SPOTTING'S HOURLY RUN (epic-spotting-notifications, AD-4): one 1h tail per watched market, within the same ceiling
BACKGROUND = BACKGROUND | {"spotting"}
#: SPOTTING'S DAY COUNTERS (epic-spotting-notifications, S3, AD-12): the followed account's positions every 5 minutes,
#: its fills when they moved, its funding hourly — about 2 weight a minute at rest, within the same ceiling
BACKGROUND = BACKGROUND | {"spotting-counters"}
#: THE HOME'S « TRENDING » (framing 109-spotting, `scripts/machine/spotting_scan.py`): each hour, the candles just closed of
#: the markets with $1M in the hour, within the same ceiling
BACKGROUND = BACKGROUND | {"spotting-scan"}
#: THE PRE-ORDER REVIEW'S MAP WORKER (epic-pre-order-review, AD-49): a 1h tail per market a ticket asks a map for at a
#: close, when the kept series has not reached it — the 4h and Daily tails composed from those hours —, within the same
#: ceiling, waited for in its own thread
BACKGROUND = BACKGROUND | {"preorder"}
#: THE PRE-ORDER REVIEW'S NIGHT (epic-pre-order-review, AD-81): once a day at 00:20 UTC, each account's insights pass
#: and the 15-minute candles and funding of the originals replayed, within the same ceiling — the others standing aside
#: while it runs (`NIGHT_RUNNING`)
NIGHT = "night"
BACKGROUND = BACKGROUND | {NIGHT}
#: THE STOP WATCH (`spotting.stop_watch`): each watched account's positions every minute, weight 4, its fills and orders
#: when a position changes, admitted within the same ceiling, a long answer's weight (100 at most) counted once known;
#: its check at +1R, 44 as a rule and one a minute at most, counted, never waited for, nor a read refused its room the
#: minute before (Mainnet, 2026-12-24: positions up to 7 minutes unread) — each may pass the ceiling for a
#: minute (adversarial review of aac23565, finding 1: the limit accepted, a message late is worth nothing)
BACKGROUND = BACKGROUND | {"stop-watch"}
#: A TICKET'S PROPOSED PRICES, WHAT THE BACKGROUND LENDS THEM (`ProposedPacer`; Mainnet, 2026-11-25 14:33–14:35Z: a cold
#: opening reads 102, the pages' share leaves them 86 at most and 44 after a signed page's first view — every request
#: deferred, the sheet empty): their reads past the pages' share, written under this name within the background's ONE
#: ceiling — never past it, never smoothed (a trader's few reads at once, the pass smoothed after them) —, PROPOSED_LEND
#: a minute at most, so that a page asking for coin after coin never takes the pass's whole ceiling. The sum under the
#: line unchanged: what is lent is the background's
PROPOSED = "proposed"
BACKGROUND = BACKGROUND | {PROPOSED}
#: THE PRE-ORDER REVIEW'S DAY CANDLES (`review_pacer`): a room of their own, not a background reader
REVIEW = "review"
#: A COLD OPENING'S WHOLE READS (`ENTRY_JOURNEY`'s « proposed »: its market and its three series), the most lent a minute
PROPOSED_LEND = 102
#: THE FIRST ENTRY'S WHOLE JOURNEY, SIZED ONCE (framing 67; the owner, 2026-11-23: « the review loop keeps finding one
#: more missing term » — sized here, the background's ceilings derived from it, `tests/test_entry_budget_compartments.py`
#: measuring each term on the real paths and asserting this table): per network and market,
#: - `ticket`, `completion`, `correction`, `proposed`: its page's reads — a cold ticket, the change completing it (stop,
#:   then Target), a later correction (its free margin kept: 0), its proposed prices (at most PAGES_SHARE - TICKET_ROOM
#:   there, the rest lent by the background within its own ceiling, `ProposedPacer`) — within the pages' share, `pages`
#:   (their sum may pass it: then deferred, the prices and the button first);
#: - `early`: a first press answered « New price - confirm again » before placing anything, what it leaves in the minute
#:   once its unused reservation is given back (Codex adversarial review of 0781bfbb);
#: - `entry`: the reconfirmation's whole reservation at its press (`relay.R0_*`, a builder's top-up on Testnet).
#: The line's remainder, line - pages - early - entry, less LINE_MARGIN of it, is what the background may read
#: (`sized`). A network without a builder's market in its envelope is sized on both all the same
#: THE TICKET AND ITS COMPLETION 22 LESS SINCE FRAMING 74, LOT 1 (2026-11-27): the account's mode and spot state (20 + 2)
#: read by the page's own view for its top bar's Available, given — the server's ticket no longer reads them itself.
#: THE TICKET, ITS COMPLETION AND THE EARLY PRESS 2 LESS SINCE 2026-12-08 (Vincent: « At the stops after », « il faut le
#: supprimer, ça »): the other positions' book no longer read to say it
ENTRY_JOURNEY = {
    ("mainnet", "own"): {"ticket": 62, "completion": 20, "correction": 0, "proposed": 102, "pages": 150, "early": 90,
                         "entry": 330},
    ("mainnet", "builder"): {"ticket": 82, "completion": 40, "correction": 0, "proposed": 102, "pages": 150,
                             "early": 94, "entry": 330},
    ("testnet", "own"): {"ticket": 62, "completion": 20, "correction": 0, "proposed": 102, "pages": 150, "early": 150,
                         "entry": 509},
    ("testnet", "builder"): {"ticket": 122, "completion": 40, "correction": 0, "proposed": 102, "pages": 150,
                             "early": 213, "entry": 578},
}
#: THE MARGIN KEPT, A SHARE OF THE LINE'S REMAINDER (the owner's method: 15 % at least), lent for seconds to the
#: pre-order review's day candles on Mainnet (`review_pacer`)
LINE_MARGIN = 0.15


def sized(net: str, market: str, *, early: bool = True) -> dict:
    """ONE JOURNEY'S ADDITION (`ENTRY_JOURNEY`): its line's remainder after the pages, the early reconfirmation's press
    (unless `early` is False: a first entry alone) and the reconfirmation's reservation; the margin kept of it; what
    is left to the background — NEGATIVE when the journey does not fit under the line whatever the background."""
    j = ENTRY_JOURNEY[net, market]
    rest = ENTRIES_LINE - j["pages"] - (j["early"] if early else 0) - j["entry"]
    margin = math.ceil(LINE_MARGIN * max(rest, 0))
    return {"rest": rest, "margin": margin, "background": rest - margin}


def _ceiling(net: str, *, early: bool = True) -> int:
    return min(sized(net, m, early=early)["background"] for _n, m in ENTRY_JOURNEY if _n == net)


#: THE BACKGROUND'S CEILING A MINUTE BY NETWORK — (at rest, while a signed asset page is open), DERIVED FROM THE
#: JOURNEY'S SIZING: Mainnet's 192 (its early reconfirmation within the line: 150 + 94 + 330, 226 left, 34 kept); Testnet's
#: 200 at rest, while a signed asset page is open its first entry ALONE (150 + 578, 72 left, 11 kept: 61) — its early
#: reconfirmation does not fit whatever the background (150 + 150 + 509 = 809, `sized` negative): outside the
#: addition, said by its test. A network unread: the lowest
TESTNET_AT_REST = 200
#: THE BACKGROUND'S SMOOTHING (`_over_background`): one read's worth ahead of its rate at most — a candle series' 26
SMOOTH_SLACK = 26
#: A TICKET'S LIFE AFTER ITS LAST ASK (`SharedPacer._queue`): its page asks again every WAIT_ASK_S at most
#: (`orders.budget.Waiting`); left, it no longer holds anyone back past this — far within the minute
TICKET_LIFE_S = 20.0
BACKGROUND_SHARE = {"mainnet": (_ceiling("mainnet"), _ceiling("mainnet")),
                    "testnet": (TESTNET_AT_REST, _ceiling("testnet", early=False))}
#: A SIGNED ASSET PAGE OPEN (Testnet's second level): the web service writes the instant of a signed session's request on
#: an asset's page, view or preparation in `<reads>/PRESENT`, at most every PRESENT_EVERY_S; open while it is younger
#: than PRESENT_S. A visitor never writes it
PRESENT, PRESENT_S, PRESENT_EVERY_S = "present", 90.0, 10.0
_TOUCHED: dict = {}
#: A CAPTURE RUNNING (`SharedPacer._try`): the instant of its last ask in `<reads>/CAPTURING`; the other background
#: readers stand aside while it is younger than CAPTURE_S — a capture killed holds them no longer. Its asks come every
#: few seconds (its waits bounded by CAPTURE_ASK_S)
CAPTURING, CAPTURE_S, CAPTURE_ASK_S = "capturing", 20.0, 5.0


#: THE PROPOSED PRICES WAITING FOR THE BACKGROUND'S ROOM (`SharedPacer._try`): in `<reads>/PROPOSING`, a hold — its
#: start and its end — during which the other background readers but the capture stand aside: PROPOSING_S past each of
#: their asks (every PROPOSING_ASK_S at most while they wait); A REQUEST DEFERRED holds them until its page asks again,
#: its told wait (the drained room otherwise taken back by the pass before the page returns). ONE HOLD LASTS
#: PROPOSING_HOLD_S + PROPOSING_S AT MOST FROM ITS START, whatever extends it, then the others read PROPOSING_REST_S
#: before any new one: under proposed prices asked without end, the pass still reads at least half the time
PROPOSING, PROPOSING_S, PROPOSING_ASK_S, PROPOSING_HOLD_S, PROPOSING_REST_S = "proposing", 3.0, 1.0, 27.0, 30.0


def _proposing_hold(folder) -> "tuple | None":
    """The hold written (`(start, end)`), None when absent, unreadable or not a hold within its bound."""
    try:
        start, end = (float(x) for x in (Path(folder) / PROPOSING).read_text().split())
    except (OSError, ValueError):
        return None
    if not (math.isfinite(start) and math.isfinite(end) and start <= end <= start + PROPOSING_HOLD_S + PROPOSING_S):
        return None
    return start, end


def proposing(folder, now: float) -> bool:
    """Whether proposed prices wait for the background's room: a hold (`PROPOSING`) started and not ended. Absent,
    unreadable, not a hold within its bound, ahead of now or over: no — a bad file never holds the pass."""
    held = _proposing_hold(folder)
    return held is not None and held[0] <= now < held[1]


def touch_proposing(folder, start: float, end: float) -> None:
    """The proposed prices' hold from `start` to `end`; never raises."""
    try:
        path = Path(folder) / PROPOSING
        tmp = path.with_name(f"{PROPOSING}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(f"{float(start)!r} {float(end)!r}")
        os.replace(tmp, path)
    except OSError:
        import logging
        logging.getLogger(__name__).warning("the proposed prices' marker not written", exc_info=True)


def capturing(folder, now: float) -> bool:
    """WHETHER A CAPTURE RUNS: `CAPTURING` written within CAPTURE_S. Absent, unreadable, not an instant or ahead of
    now: none — a bad file never holds the pass."""
    try:
        at = float((Path(folder) / CAPTURING).read_text())
    except (OSError, ValueError):
        return False
    return math.isfinite(at) and 0 <= now - at < CAPTURE_S


def touch_capturing(folder, now: float) -> None:
    """The capture's ask, written under the window's lock (`SharedPacer._try`); never raises."""
    try:
        path = Path(folder) / CAPTURING
        tmp = path.with_name(f"{CAPTURING}.{os.getpid()}.tmp")
        tmp.write_text(repr(float(now)))
        os.replace(tmp, path)
    except OSError:
        import logging
        logging.getLogger(__name__).warning("the capture's marker not written", exc_info=True)


#: THE NIGHT RUNNING (`SharedPacer._try`), as the capture: the instant of its last ask in `<reads>/NIGHT_RUNNING`; the
#: other background readers but NIGHT_BESIDE stand aside while it is younger than NIGHT_S — a night killed, or computing
#: without reading, holds them no longer. Its asks come every few seconds (NIGHT_ASK_S). A read of its heavier than the
#: ceiling now is refused at once (NIGHT_TOO_HEAVY, `SharedPacer.spend`), its marker never written for it
NIGHT_RUNNING, NIGHT_S, NIGHT_ASK_S, NIGHT_TOO_HEAVY = "night-running", 20.0, 5.0, 3600.0
#: WHAT READS BESIDE THE NIGHT (review of #1825): the capture and its own funding reads (« series »: the predicted
#: funding, AD-94, and the funding kept per hour, stale past the night otherwise), and the reads a person waits on — a
#: ticket's proposed prices, the pre-order review's map worker, the strategy editor; and spotting's hourly run, whose
#: 01:00 close is never dropped late for the night (adversarial review of #1825), nor the Home's « Trending » left at
#: midnight's; and the stop watch's positions, a message at +1R worth nothing an hour later
NIGHT_BESIDE = frozenset(("capture", "series", PROPOSED, "preorder", "strategy-editor", "spotting", "spotting-scan",
                          "stop-watch", NIGHT))


def night_running(folder, now: float) -> bool:
    """WHETHER THE NIGHT READS: `NIGHT_RUNNING` written within NIGHT_S. Absent, unreadable, not an instant or ahead of
    now: no — a bad file never holds the pass."""
    try:
        at = float((Path(folder) / NIGHT_RUNNING).read_text())
    except (OSError, ValueError):
        return False
    return math.isfinite(at) and 0 <= now - at < NIGHT_S


def touch_night(folder, now: float) -> None:
    """The night's ask, written under the window's lock (`SharedPacer._try`); never raises."""
    try:
        path = Path(folder) / NIGHT_RUNNING
        tmp = path.with_name(f"{NIGHT_RUNNING}.{os.getpid()}.tmp")
        tmp.write_text(repr(float(now)))
        os.replace(tmp, path)
    except OSError:
        import logging
        logging.getLogger(__name__).warning("the night's marker not written", exc_info=True)


def present(folder, now: float) -> bool:
    """WHETHER A SIGNED ASSET PAGE IS OPEN (`PRESENT`): written within PRESENT_S — or in the future. NEVER WRITTEN, CLOSED;
    THERE AND UNREADABLE, OR NOT AN INSTANT: OPEN — the careful sense, the background at its lower level."""
    try:
        raw = (Path(folder) / PRESENT).read_text()
    except FileNotFoundError:
        return False
    except (OSError, ValueError):                       # UnicodeDecodeError among them
        return True
    try:
        at = float(raw)
    except ValueError:
        return True
    return not math.isfinite(at) or now - at < PRESENT_S


def touch_present(folder, now: float) -> None:
    """A SIGNED SESSION'S REQUEST ON AN ASSET'S PAGE (the web service): `now` written in `PRESENT`, at most every
    PRESENT_EVERY_S by this process; never raises — a presence not written is logged, the request served."""
    key = str(folder)
    last = _TOUCHED.get(key)
    if last is not None and 0 <= now - last < PRESENT_EVERY_S:
        return
    try:
        path = Path(folder) / PRESENT
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{PRESENT}.{os.getpid()}.tmp")
        tmp.write_text(repr(float(now)))
        os.replace(tmp, path)
        _TOUCHED[key] = now
    except OSError:
        import logging
        logging.getLogger(__name__).warning("a signed asset page's presence not written", exc_info=True)


#: THE UNITS' NETWORK (`execution.network`: its `ENV`, its two names), READ HERE: the readers of this module — the trading
#: system's pass among them — import no execution module to learn it
NETWORK_ENV, NETWORKS = "OI_NETWORK", ("testnet", "mainnet")


def network_declared() -> str:
    """`OI_NETWORK` as `execution.network.current` reads it: one of the two networks, else ValueError — never a default."""
    got = os.environ.get(NETWORK_ENV, "")
    if got not in NETWORKS:
        raise ValueError(f"{NETWORK_ENV} is {got!r}: neither testnet nor mainnet")
    return got


def background_share(folder, now: float, net: "str | None" = None) -> int:
    """THE BACKGROUND'S CEILING NOW (`BACKGROUND_SHARE`): its network's (`net`, else the units' `OI_NETWORK`); on
    Testnet its lower level while a signed asset page is open (`present`). Mainnet's two levels equal: no file read."""
    if net is None:
        try:
            net = network_declared()
        except ValueError:                                  # unread: the lowest
            net = None
    levels = BACKGROUND_SHARE.get(net)
    if levels is None:
        return min(min(x) for x in BACKGROUND_SHARE.values())
    rest, open_ = levels
    return rest if rest == open_ else open_ if present(folder, now) else rest


def pacer_for(root, who: str, **kwargs) -> Pacer:
    """The shared pacer of a Momentum data folder (`<root>/reads/`)."""
    return SharedPacer(Path(root) / "reads", who, **kwargs)


#: WHAT A TICKET STILL READS TO COMPLETE ONCE ITS PAGE HAS DRAWN IT (its Target's quote: its markets, the builders' dexes,
#: its free margin — 44 on Hyperliquid's own market, 64 on a builder's), measured on the real preparation
#: (`tests/test_entry_budget_compartments.py`): left in the pages' share by its proposed prices (`pages_pacer`)
TICKET_ROOM = 64
#: THE MOST A PROPOSED PRICES' SPEND WAITS INSIDE ITS REQUEST (Codex adversarial review of fbefbab2: their ceiling held
#: by blocking, a cold request waited 120 s and the dashboard's proxy, `_forward`, answered 502 at 120): past it, deferred
#: (`Deferred`) — its request answers the wait, its page asks again; a request's market read, then its series together,
#: hold it 2 × PAGES_WITHIN_S at most, far under the proxy's deadline
PAGES_WITHIN_S = 10.0


def pages_pacer(root, **kwargs) -> Pacer:
    """A PAGE'S READS SPENT FROM ANOTHER PROCESS (framing 67: a ticket's proposed prices, `manual_assist`, read by the
    strategy editor's — counted outside any share as « strategy-editor », 82 at 17:05:11 on 2026-11-23): within the pages'
    own share (the same spends as the web's) and under the entries' line, waited for — never the background's. AND
    TICKET_ROOM SHORT OF IT (Codex adversarial review of 72df03e2: preloaded at the page's first view, they took the room
    its Target's quote needed, its button unusable a minute): the prices and the button first, the options after."""
    return ProposedPacer(Path(root) / "reads", "pages", budget_per_min=ENTRIES_LINE, share=PAGES_SHARE - TICKET_ROOM,
                         within=PAGES_WITHIN_S, **kwargs)


#: THE MOST THE REVIEW'S READS TAKE OF A MINUTE: four coins' day, or nearly a coin never read just after a 4h close (its
#: 1h, 4h and day, BTC's 4h). What it leaves beside itself holds a turn of captures (140 in a minute, Mainnet, 2026-12-23)
REVIEW_MOST = 84
#: A TURN OF CAPTURES' WEIGHT, killed at 60 s: what the reviews take leaves it room to end as soon as in a minute the
#: background fills (`ReviewPacer`)
CAPTURE_TURN = 140


def beside_room(net: "str | None" = None) -> int:
    """WHAT THE LINE LEAVES THE BACKGROUND AND THE REVIEW'S READS TOGETHER, the pages, an early press and an entry whole
    (`sized`, the dearest journey: 226 on Mainnet); 0 on a network whose journey leaves no margin (Testnet) or unread."""
    if net is None:
        try:
            net = network_declared()
        except ValueError:
            return 0
    got = [sized(n, m) for n, m in ENTRY_JOURNEY if n == net]
    return min(x["rest"] for x in got) if got and min(x["margin"] for x in got) > 0 else 0


class ReviewPacer(SharedPacer):
    """THE PRE-ORDER REVIEW'S READS, WHICH A TRADER WAITS FOR, IN THE ROOM THE MINUTE REALLY HAS (Vincent's own try on
    Mainnet, 2026-12-23, 19:57 to 20:01 UTC: with a fixed room of 34, the second coin's profile came 28 s later, the
    third's 42 s, a fourth's whole map more than 100 s, some 300 of 800 spent): `beside_room` less what the background and
    these reads have spent, REVIEW_MOST at most. The pages and an entry lose nothing; the background, which counts these
    reads, slows down after them (`_over_background`)."""

    def _try(self, w: int) -> "float | None":
        wait = super()._try(w)
        if wait is not None and beside_room():
            try:
                tmp = self.folder / f"{REVIEWING}.{os.getpid()}.{threading.get_ident()}.tmp"
                tmp.write_text(repr(float(self.clock())))
                os.replace(tmp, self.folder / REVIEWING)
            except OSError:
                pass                                    # a marker never costs a review its read
        return wait

    def _over_share(self, spends, w: int, now: float) -> "float | None":
        room = beside_room()
        if w > min(room, REVIEW_MOST):
            return 60.0
        mine = [s for s in spends if len(s) > 2 and s[2] == REVIEW]
        both = [s for s in spends if len(s) > 2 and (s[2] == REVIEW or s[2] in BACKGROUND)]
        #: A CAPTURE RUNNING, OR A TICKET'S PRICES WAITING, GO FIRST (adversarial review of 2bb4f0b2, C1: a capture's
        #: seven reads ended 15 s later, near the 60 s it is killed at): the margin alone meanwhile, never delaying them
        #: AND BEFORE IT STARTS (C1 bis): it ends once the background's older reads have left it room, those spread over the
        #: minute; a quarter of them may stay, so that it ends within 45 s, as without reviews when the background is full
        back = sum(s[1] for s in both) - sum(s[1] for s in mine)
        most = min(REVIEW_MOST, room - CAPTURE_TURN - back // 4)
        if capturing(self.folder, now) or proposing(self.folder, now):
            most = min(most, room - background_share(self.folder, now))
        if sum(s[1] for s in mine) + w > most:
            return min(_until_room(mine, now, w, most), CAPTURE_ASK_S)     # the background may leave it more before
        return _until_room(both, now, w, room) if sum(s[1] for s in both) + w > room else None


#: THE READERS THAT STAND ASIDE WHILE A REVIEW'S READ WAITS (`REVIEWING`, dated at each of its asks, REVIEWING_S long):
#: the hourly pass over every market and spotting's scan, which no trader waits for (xyz:GOOGL, 2026-12-23, 20:00 UTC: 126
#: of the 184 the background held). A coin's four reads a close at most. Not the kept series: refused, their reads are
#: not made
REVIEWING, REVIEWING_S, ASIDE_FOR_REVIEWS = "reviewing", 3.0, ("markets-facts", "spotting-scan")


def reviewing(folder, now: float) -> bool:
    """Whether a review's read waited less than REVIEWING_S ago; a marker unread, or ahead of now, holds nobody."""
    try:
        return 0 <= now - float((Path(folder) / REVIEWING).read_text()) < REVIEWING_S
    except (OSError, ValueError):
        return False


def review_pacer(root, **kwargs) -> ReviewPacer:
    """`ReviewPacer`, never waited for inside (`Deferred`): past it, the caller asks the background's room."""
    return ReviewPacer(Path(root) / "reads", REVIEW, budget_per_min=ENTRIES_LINE, within=0, **kwargs)


class AwaitedPacer(ReviewPacer):
    """A REVIEW'S OTHER CANDLES (its coin's 1h, 4h and days, BTC's): in the review's room, else in the background's under
    `then`'s name, whichever comes first, asked again every AWAITED_ASK_S at most."""
    AWAITED_ASK_S = 1.0

    def __init__(self, folder, then: str, **kwargs):
        super().__init__(folder, REVIEW, budget_per_min=ENTRIES_LINE, **kwargs)
        self.then = SharedPacer(folder, then, budget_per_min=ENTRIES_LINE, **kwargs)

    def spend(self, w: int) -> None:
        still = 0
        while True:
            wait = self._try(w)
            if wait is not None:
                other = self.then._try(w)
                wait = None if other is None else min(wait, other, self.AWAITED_ASK_S)
            if wait is None:
                self.total += w
                self.then.yielded = 0.0
                return
            self.then.yielded += wait
            before = self.clock()
            self.sleep(wait)
            still = still + 1 if self.clock() <= before else 0
            if still >= 3:
                raise FrozenClock(f"{self.who}: {wait:.2f} s slept three times, its clock still at {before}")


class ProposedPacer(SharedPacer):
    """THE PROPOSED PRICES' PACER: each read from the pages' share as before (`pages_pacer`, TICKET_ROOM short of it) —
    AND, THAT SHARE SHORT, LENT BY THE BACKGROUND (PROPOSED; Mainnet, 2026-11-25: a cold opening's 102 past the 86 the
    pages leave them, 44 after a signed page's first view — deferred, asked again, deferred, the sheet empty an hour):
    written under PROPOSED within the background's one ceiling, PROPOSED_LEND a minute at most, the other background
    readers standing aside while it waits (`PROPOSING`). Neither share ever passed, nor the entries' line, nor the
    exits' reserve: what is lent is the background's. Past `within`, deferred as before."""

    def __init__(self, folder, who: str, budget_per_min: int = DEFAULT_BUDGET, **kwargs):
        super().__init__(folder, who, budget_per_min, **kwargs)
        self.lender = SharedPacer(folder, PROPOSED, budget_per_min, clock=self.clock, sleep=self.sleep)

    def spend(self, w: int) -> None:
        waited, still = 0.0, 0
        while True:
            wait = self._try(w)
            if wait is None:
                self.total += w
                return
            lent = self.lender._try(w)
            if lent is None:
                self.total += w
                return
            wait = min(wait, lent)
            if self.within is not None and waited + wait > self.within:
                later = Deferred(wait)
                #: THE OTHERS HELD UNTIL ITS PAGE ASKS AGAIN: the room drained meanwhile is still there for it — unless
                #: what is lent is what refused it
                if getattr(self.lender, "capped", None) is None:
                    self.lender.held_for(later.seconds)
                raise later
            #: ASKED AGAIN WITHIN THE HOLD'S LIFE, so that the others keep standing aside while it waits
            wait = min(wait, PROPOSING_ASK_S)
            before = self.clock()
            self.sleep(wait)
            waited += wait
            still = still + 1 if self.clock() <= before else 0
            if still >= 3:
                raise FrozenClock(f"{self.who}: {wait:.2f} s slept three times, its clock still at {before}")


#: THE PAGES' READS, COUNTED PER NETWORK (plan A3, lot 4a): every Hyperliquid read made for a page — the desk's display
#: reads, those `/api/warm` keeps warm, the book's — counted (`count`, never waited for) in its network's own window,
#: `<root>/reads/<network>/`, never in the one the capture, the engine and the facts spend from: a page never waits and
#: never makes them wait. No ceiling yet (lot 4b, on this measure). Hyperliquid's documented weights: 2 these, 20 others
LIGHT_INFO = ("l2Book", "allMids", "clearinghouseState", "orderStatus", "spotClearinghouseState", "exchangeStatus")


def page_read(root, body: dict, source: str) -> None:
    """One page read counted under `source` in its network's window; never raises — a count never fails a read."""
    w = 2 if body.get("type") in LIGHT_INFO else 20
    try:
        SharedPacer(Path(root) / "reads" / network_declared(), source).count(w, wait=False)
    except Exception:                                   # noqa: BLE001
        import logging
        logging.getLogger(__name__).warning("a page read not counted", exc_info=True)


def page_reads(root, net: str, day: str) -> dict:
    """THE PAGES' UNITS PER MINUTE over a day's ledger, by source and all together — `{source: {median, peak,
    minutes}}`, over the minutes it read in."""
    import statistics
    from collections import Counter, defaultdict
    per: dict = defaultdict(Counter)
    ledger = Path(root) / "reads" / net / f"reads-{day}.jsonl"
    if not ledger.exists():
        return {}                                   # no page read that day on that network: nothing to report
    for line in ledger.read_text().splitlines():
        x = json.loads(line)
        for who in (x["who"], "all"):
            per[who][int(x["t"] // 60)] += x["w"]
    return {who: {"median": statistics.median(m.values()), "peak": max(m.values()), "minutes": len(m)}
            for who, m in per.items()}


def _num(text, what):
    try:
        value = Decimal(text)
    except (InvalidOperation, TypeError):
        raise Unavailable(f"candleSnapshot: {what} unreadable {text!r}") from None
    if not value.is_finite():
        raise Unavailable(f"candleSnapshot: {what} non-finite")
    return value


def read(coin: str, interval: str, start_ms: int, now_ms: int, *, post=post_json,
         pacer: "Pacer | None" = None) -> list:
    step = INTERVAL_MS[interval]
    if pacer is not None:
        pacer.spend(weight(max(0, (now_ms - start_ms) // step + 1)))
    try:
        answer = post({"type": "candleSnapshot", "req": {
            "coin": coin, "interval": interval, "startTime": start_ms, "endTime": now_ms}})
    except Unavailable:
        raise
    except Exception as exc:                            # noqa: BLE001
        raise Unavailable(f"candleSnapshot: {type(exc).__name__}") from None
    if not isinstance(answer, list):
        raise Unavailable("candleSnapshot: answer is not a list")
    closed = []
    for k in answer:
        if not isinstance(k, dict) or k.get("s") != coin or k.get("i") != interval:
            raise Unavailable(f"candleSnapshot: unexpected candle for {coin} {interval}")
        t, end = k.get("t"), k.get("T")
        if not isinstance(t, int) or isinstance(t, bool) or t % step:
            raise Unavailable(f"candleSnapshot: opening {t!r} off the {interval} grid")
        if end != t + step - 1:
            raise Unavailable(f"candleSnapshot: close stamp {end!r} for opening {t}")
        o, h, l, c, v = (_num(k.get(f), f) for f in "ohlcv")
        if not (l <= min(o, c) and max(o, c) <= h) or v < 0:
            raise Unavailable(f"candleSnapshot: candle {t} is not a candle")
        if end < now_ms:
            closed.append({"t": t, "o": o, "h": h, "l": l, "c": c, "v": v})
    closed.sort(key=lambda k: k["t"])
    return closed


def require_last_daily(candles: list, *, now_ms: int) -> None:
    """The Daily candle closing at the latest 00:00 UTC before `now_ms` is served."""
    day = INTERVAL_MS["1d"]
    expected = now_ms // day * day - day
    if not candles or candles[-1]["t"] != expected:
        raise NotServed(f"Daily candle opening {expected} not served closed")


def require_contiguous(candles: list, interval: str) -> None:
    step = INTERVAL_MS[interval]
    for a, b in zip(candles, candles[1:]):
        if b["t"] - a["t"] != step:
            raise Gap(f"{interval} gap between {a['t']} and {b['t']}")


# -- a longer candle composed from Hyperliquid's own hours (framing 68) ------------------------------------------------

#: THE VOLUME OF A COMPOSED CANDLE IS THE EXACT DECIMAL SUM OF HYPERLIQUID'S OWN 1H VOLUMES; Hyperliquid's own longer
#: candle sums in floating point: the history replay of 2026-11-24 (`scripts/markets_ws_replay.py`: 354 markets, 7
#: days, 22 302 composed 4h, 12h and Daily candles) found o, h, l, c and the times its to the digit (its hours without
#: a trade left out), the volume at most 1.9e-16 apart (relative) and often written otherwise (« 9003.10 » for
#: « 9003.1 »). Its gap is reported apart, never folded into « equal »; it is allowed up to this bound and no more —
#: o, h, l, c to the digit. The 1h is Hyperliquid's own candle: its gap 0
VOLUME_GAP = Decimal("2e-16")


def gap(mine, theirs) -> Decimal:
    """The volume's relative gap: 0 when written alike."""
    if str(mine) == str(theirs):
        return Decimal(0)
    return abs(Decimal(mine) - Decimal(theirs)) / max(abs(Decimal(theirs)), Decimal("1e-30"))


def compose(hours: list, t: int) -> "dict | None":
    """THE CANDLE OPENING AT `t` COMPOSED FROM ITS HOURS (Hyperliquid's own 1h candles, in order, every one of the
    interval): opened by the first traded hour's open, closed by the last one's close, its high the highest, its low
    the lowest, its volume their exact decimal sum. An hour without a trade — Hyperliquid's flat 1h candle, volume 0 —
    counts for nothing, as in Hyperliquid's own longer candles (probed 2026-11-24 on GRIFFAIN and HMSTR); None when no
    hour traded (Hyperliquid then writes the longer candle flat: REST's to say)."""
    rows = [r for r in hours if r["v"]]
    if not rows:
        return None
    return {"t": t, "o": rows[0]["o"], "h": max(r["h"] for r in rows), "l": min(r["l"] for r in rows),
            "c": rows[-1]["c"], "v": sum((r["v"] for r in rows), Decimal(0))}
