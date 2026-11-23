"""MARKETS' 1H CANDLE TAILS BY HYPERLIQUID'S WEBSOCKET, IN SHADOW — framing 68 (the structure of the reads), step A,
first slice, as Codex's review of the framing retained it (`68-structure-lectures/codex-framing-1.md`).

A collector of the server (`Collector`) subscribes, on one connection (`ws.py`), to the 1h `candle` feed of every
market Markets shows (the latest capture's), and writes each hour it holds closed under `<root>/markets-ws/`. Markets'
hourly pass keeps reading REST exactly as before: its `read` is wrapped (`shadowed`) so that each 1h read it makes is
compared, hour by hour, with what the collector holds — equal, differing (and on which field), absent on one side,
unknown (not held: a gap) — and the weight of that read counted as saved when the collector held its whole tail.
Nothing the pass writes changes. `SERVE_ENV` is the switch that would answer such a tail from the collector: off,
and not turned on by this slice.

What stays on REST: the universes and metadata, the other intervals (4h, 12h, Daily), the histories, the weekly
renewals and the repairs — a read longer than `TAIL_HOURS` is a history, never served.

FRESHNESS, three states never confused (review point 6): the connection ALIVE (a message or a pong within `SILENT_S`);
the market's subscription INITIALISED (Hyperliquid's `subscriptionResponse`, on this connection); the hour's CLOSE
RECEIVED — a message for a later hour on the same connection (`next`), or, the market quiet, its close passed by
`GRACE_MS` on a connection alive (`clock`). A market silent the whole hour on a connection that had it initialised
before the hour opened is written `none`: no trade seen — compared, never served (a subscription silent while the pongs
flow looks the same). An hour not held is unknown, never empty.

THE LIMITS, PER IP ADDRESS (Hyperliquid's « Rate limits and user limits », read 2026-11-23): 10 connections, 30 new
ones a minute, 1 000 subscriptions, 2 000 messages sent a minute. The collector holds one connection (the follow
service another: 2 of 10), at most `ceiling()` subscriptions — counted against the follow's and those kept for the
tickets' books, with a margin never planned —, sends at most `SENDS_PER_MIN` subscriptions a minute plus its pings,
and reconnects after `BACKOFF_S` (at most 12 new connections a minute). The pages' WebSockets are opened by each
trader's browser, on the trader's address: not counted here.
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
from collections import Counter, deque
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.market import candles as cd
from openinterests.market import ws

log = logging.getLogger(__name__)

FOLDER = "markets-ws"
INTERVAL = "1h"
STEP = cd.INTERVAL_MS[INTERVAL]
DAY_MS = 86_400_000

#: HYPERLIQUID'S LIMITS PER IP ADDRESS (documented, read 2026-11-23)
PER_IP_SUBSCRIPTIONS, PER_IP_CONNECTIONS, PER_IP_NEW_CONNECTIONS_PER_MIN, PER_IP_SENDS_PER_MIN = 1000, 10, 30, 2000
#: NEVER PLANNED: a fifth of the subscriptions
MARGIN = 200
#: THE FOLLOW SERVICE'S (`follow_service`, one `activeAssetCtx` per followed market; strategies paused, none today):
#: this much kept for it, more when its heartbeat says more
FOLLOW_RESERVED = 100
#: THE TICKETS' BOOKS (step A, later: one `l2Book` per ticket open): kept now, so that adding them crosses no line
TICKETS_RESERVED = 100
#: THE COLLECTOR'S EXPLICIT CEILING: 1 000 − 200 − 100 − 100 = 600 (Markets shows about 350 markets)
CEILING = PER_IP_SUBSCRIPTIONS - MARGIN - FOLLOW_RESERVED - TICKETS_RESERVED
#: ITS SUBSCRIPTIONS SENT, at most this many a minute and a second (a reconnection resubscribes at that pace); its
#: pings, one every `PING_S`, beside them: at most 612 messages a minute of the 2 000
SENDS_PER_MIN, SENDS_PER_S = 600, 10
PING_S, SILENT_S = 5, 15
#: A RECONNECTION WAITS, doubling, then once the connection held `HEALTHY_S` from the first again
BACKOFF_S = (5, 10, 20, 40, 80, 160, 300)
HEALTHY_S = 600
#: A MARKET WHOSE SUBSCRIPTION CLOSED THE CONNECTION THIS MANY TIMES IS LEFT OUT, its tails REST's (measured 2026-11-23:
#: a coin Hyperliquid does not know closes the connection, the answers to the subscriptions sent with it lost). The
#: subscriptions pending at a drop are only suspects; a suspect is then sent alone, nothing before it answered, nothing
#: after it until answered; struck only when the connection closes on it alone (Codex's review of 03ede470: the whole
#: batch was struck, valid markets left out with the culprit). An answer forgets its strikes
STRIKES = 3
#: A SUSPECT NEITHER ANSWERED NOR CLOSING THE CONNECTION HOLDS THE OTHERS BACK THIS LONG AT MOST: the connection is then
#: dropped, the suspect struck (answers come within a second, measured 2026-11-23)
SUSPECT_S = 10
#: THE UNIVERSE READ AGAIN (the latest capture, a file: no weight) this often
UNIVERSE_S = 600
#: AN HOUR'S CLOSE TAKEN AS RECEIVED, the market quiet, this long after it on a connection alive
GRACE_MS = 60_000
#: A READ OF MORE THAN THIS MANY HOURS IS A HISTORY: compared on its last `COMPARE_HOURS`, never served
TAIL_HOURS, COMPARE_HOURS = 24, 48
KEEP_DAYS = 14
STATUS_S = 5
#: THE SWITCH (off): « on » would answer a tail from the collector instead of REST. Not turned on by this slice
SERVE_ENV = "OI_MARKETS_WS_1H_SERVE"
FIELDS = ("o", "h", "l", "c", "v")


def serving(environ=None) -> bool:
    return (os.environ if environ is None else environ).get(SERVE_ENV, "") == "on"


def ceiling(follow: int = 0) -> int:
    """The subscriptions the collector may hold, the follow service holding `follow`: never more than `CEILING`."""
    return max(0, min(CEILING, PER_IP_SUBSCRIPTIONS - MARGIN - TICKETS_RESERVED - max(int(follow), FOLLOW_RESERVED)))


def follow_subscriptions(root) -> int:
    """What the follow service's heartbeat says it follows (one subscription each); 0 without one."""
    try:
        return int(json.loads((Path(root) / "follow" / "heartbeat.json").read_text()).get("followed") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


#: A NAME THAT CAN BE A MARKET'S: the first dex's `BTC`, a builder dex's `xyz:TSLA`
NAME = re.compile(r"[^\s:]+(:[^\s:]+)?")


def universe_of(capture_doc) -> list:
    """THE MARKETS MARKETS SHOWS, those of the latest capture — Hyperliquid's listing, its delisted ones dropped
    (`capture._market`) —, a name that cannot be a market's never subscribed (it would close the connection)."""
    return sorted(c for c in ((capture_doc or {}).get("ctx") or {}) if isinstance(c, str) and NAME.fullmatch(c))


def subscription(coin: str) -> dict:
    return {"type": "candle", "coin": coin, "interval": INTERVAL}


def _day(t_ms: int) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t_ms // 1000))


def _last_closed(now_ms: int) -> int:
    """The opening of the last hour closed at `now_ms` (its close stamp `t + STEP − 1` before it, as `candles.read`)."""
    return (now_ms - STEP) // STEP * STEP


# -- what the collector writes --------------------------------------------------------------------------------------

class Store:
    """`<root>/markets-ws/`: `1h-<day>.jsonl` the hours held (by the hour's UTC day), `sessions-<day>.jsonl` the
    connections opened and dropped, `compare-<day>.jsonl` the pass's comparisons, `status.json` the collector's now."""

    def __init__(self, root):
        self.folder = Path(root) / FOLDER

    def _append(self, name: str, lines: list) -> None:
        if not lines:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        with open(self.folder / name, "a") as f:
            f.write("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in lines))

    def hours(self, lines: list) -> None:
        by = {}
        for x in lines:
            by.setdefault(_day(x["t"]), []).append(x)
        for day, xs in sorted(by.items()):
            self._append(f"1h-{day}.jsonl", xs)

    def session(self, line: dict) -> None:
        self._append(f"sessions-{_day(line['at'])}.jsonl", [line])

    def compared(self, line: dict) -> None:
        self._append(f"compare-{_day(line['at'])}.jsonl", [line])

    def status(self, doc: dict) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.folder / f".status.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(doc, separators=(",", ":")))
        os.replace(tmp, self.folder / "status.json")

    def prune(self, now_ms: int) -> None:
        oldest = _day(now_ms - KEEP_DAYS * DAY_MS)
        for p in self.folder.glob("*-????-??-??.jsonl") if self.folder.is_dir() else ():
            if p.stem[-10:] < oldest:
                p.unlink(missing_ok=True)


# -- the collector's judgment, without a network --------------------------------------------------------------------

def _candle(k) -> "dict | None":
    """One `candle` message's candle, or None when it is not a 1h candle — its numbers checked when its hour is written
    (`_numbers`), not on each of the hundreds of messages a second."""
    if not isinstance(k, dict) or k.get("i") != INTERVAL or not isinstance(k.get("s"), str):
        return None
    t = k.get("t")
    if not isinstance(t, int) or isinstance(t, bool) or t % STEP:
        return None
    return k


def _numbers(k: dict) -> bool:
    try:
        return isinstance(k.get("T"), int) and all(Decimal(str(k[f])).is_finite() for f in FIELDS)
    except (KeyError, InvalidOperation):
        return False


class Tails:
    """THE HOURS HELD, from the messages of one connection at a time (`opened` … `dropped`): `message` and `tick` return
    the lines to write — an hour closed (`k: "c"`, `by` next or clock), a quiet hour (`none`), a candle updated after
    its close (`late`, a correction). A drop loses the hours still open: unknown, never closed on what was seen
    before."""

    def __init__(self):
        self.session = None
        self.initialised = {}                   # coin → when its subscription was answered, this connection
        self.open = {}                          # coin → {opening: (candle, received)}
        self.done = {}                          # (coin, opening) → "next" | "clock" | "none", the last hours
        self.alive_ms = None
        self.next_none = None

    def opened(self, session: str, now_ms: int) -> dict:
        self.session, self.initialised, self.open = session, {}, {}
        self.alive_ms, self.next_none = now_ms, None
        return {"k": "open", "s": session, "at": now_ms}

    def dropped(self, now_ms: int, why: str) -> dict:
        lost = sum(len(v) for v in self.open.values())
        line = {"k": "drop", "s": self.session, "at": now_ms, "why": why, "lost": lost}
        self.session, self.initialised, self.open, self.alive_ms = None, {}, {}, None
        return line

    def message(self, msg, now_ms: int) -> list:
        if not isinstance(msg, dict) or self.session is None:
            return []
        self.alive_ms = now_ms
        channel, data = msg.get("channel"), msg.get("data")
        if channel == "subscriptionResponse" and isinstance(data, dict):
            sub = data.get("subscription") or {}
            if sub.get("type") == "candle" and sub.get("interval") == INTERVAL and isinstance(sub.get("coin"), str):
                if data.get("method") == "subscribe":
                    self.initialised.setdefault(sub["coin"], now_ms)
                elif data.get("method") == "unsubscribe":
                    self.initialised.pop(sub["coin"], None)
                    self.open.pop(sub["coin"], None)
            return []
        if channel != "candle":
            return []
        out = []
        for k in data if isinstance(data, list) else [data]:
            c = _candle(k)
            if c is not None:
                out += self._candle(c, now_ms)
        return out

    def _line(self, k: dict, received: int, kind: str, by: "str | None" = None) -> list:
        """The line of an hour written, or none when its numbers are not understood: that hour then unknown."""
        if not _numbers(k):
            return []
        line = {"k": kind, "coin": k["s"], "t": k["t"], "T": k["T"], **{f: str(k[f]) for f in FIELDS},
                "n": k.get("n"), "at": received, "s": self.session}
        if by:
            line["by"] = by
        return [line]

    def _candle(self, c: dict, now_ms: int) -> list:
        coin, t = c["s"], c["t"]
        #: A CANDLE IS ITS SUBSCRIPTION ANSWERED, whichever came first
        self.initialised.setdefault(coin, now_ms)
        held = self.open.setdefault(coin, {})
        if (coin, t) in self.done or (held and t < max(held)):
            #: AFTER ITS CLOSE: a correction, written as such — the hour stays closed
            self.done.setdefault((coin, t), "late")
            return self._line(c, now_ms, "late")
        out = []
        for t0 in sorted(x for x in held if x < t):
            k, at = held.pop(t0)
            self.done[(coin, t0)] = "next"
            out += self._line(k, at, "c", "next")
        held[t] = (c, now_ms)
        return out

    def tick(self, now_ms: int) -> list:
        """The hours whose close passed by `GRACE_MS` on a connection alive: closed (`clock`) when held, `none` for a
        market initialised before the hour opened that sent nothing for it."""
        if self.session is None or self.alive_ms is None or now_ms - self.alive_ms > SILENT_S * 1000:
            return []
        out = []
        for coin, held in self.open.items():
            for t in sorted(held):
                if t + STEP + GRACE_MS <= now_ms:
                    k, at = held.pop(t)
                    self.done[(coin, t)] = "clock"
                    out += self._line(k, at, "c", "clock")
        last = (now_ms - GRACE_MS - STEP) // STEP * STEP
        hour = last if self.next_none is None else self.next_none
        while hour <= last:
            for coin, at in sorted(self.initialised.items()):
                if at <= hour and (coin, hour) not in self.done and hour not in self.open.get(coin, {}):
                    self.done[(coin, hour)] = "none"
                    out.append({"k": "none", "coin": coin, "t": hour, "s": self.session})
            hour += STEP
        self.next_none = last + STEP
        for key in [key for key in self.done if key[1] < now_ms - 3 * STEP]:
            del self.done[key]
        return out

    def closed(self, hour: int) -> int:
        """How many markets have `hour` closed or quiet: the last expected close received."""
        return sum(1 for (_c, t), by in self.done.items() if t == hour and by != "late")


class Sends:
    """The subscriptions sent, at most `per_min` a minute and `per_s` a second."""

    def __init__(self, clock, *, per_min: int = SENDS_PER_MIN, per_s: int = SENDS_PER_S):
        self.clock, self.per_min, self.per_s = clock, per_min, per_s
        self.sent = deque()

    def take(self) -> bool:
        now = self.clock()
        while self.sent and self.sent[0] <= now - 60:
            self.sent.popleft()
        if len(self.sent) >= self.per_min or sum(1 for s in self.sent if s > now - 1) >= self.per_s:
            return False
        self.sent.append(now)
        return True


# -- the collector: one connection, paced, bounded ------------------------------------------------------------------

class Collector:
    def __init__(self, root, *, connect=ws.connect, clock=time.time, sleep=time.sleep, universe=None, follow=None):
        from openinterests.market import capture
        self.root, self.store, self.tails = Path(root), Store(root), Tails()
        self.connect, self.clock, self.sleep = connect, clock, sleep
        self.universe = universe or (lambda now_ms: universe_of(capture.latest(root, now_ms=now_ms)))
        self.follow = follow or (lambda: follow_subscriptions(root))
        self.sends = Sends(clock)
        self.conn, self.subscribed, self.strikes, self.suspects = None, {}, Counter(), set()
        self.wanted, self.left_out, self.limit, self.followed = [], [], 0, 0
        self.attempt, self.retry_at, self.connected_at = 0, 0.0, None
        self.last_plan = self.last_status = self.last_prune = self.last_tick = -1e18
        self.dirty = True                       # something to subscribe or unsubscribe
        self.last_message = self.last_ping = 0.0
        self.drops = self.connects = 0

    def now_ms(self) -> int:
        return int(self.clock() * 1000)

    def plan(self) -> None:
        """The markets to hold: the universe's, those left out after `STRIKES` drops excepted, up to `ceiling()`."""
        try:
            coins = list(self.universe(self.now_ms()))
        except Exception:                                # noqa: BLE001 — the former universe kept
            log.exception("markets ws: the universe not read")
            return
        self.followed = self.follow()
        self.limit = ceiling(self.followed)
        kept = [c for c in coins if self.strikes[c] < STRIKES]
        self.wanted = kept[:self.limit]
        self.left_out = [c for c in coins if c not in set(self.wanted)]
        self.suspects &= set(self.wanted)
        self.dirty = True

    def sync(self) -> None:
        """Subscribe what is wanted and not held, unsubscribe what is held and no longer wanted — at the sends' pace;
        nothing to look at once done, until the universe or the connection changes."""
        if not self.dirty:
            return
        wanted = set(self.wanted)
        for coin in [c for c in self.subscribed if c not in wanted]:
            if not self.sends.take():
                return
            self.conn.unsubscribe_from(subscription(coin))
            del self.subscribed[coin]
        pending = self._pending()
        #: A SUSPECT IN FLIGHT GOES ALONE: nothing else sent until it is answered, `SUSPECT_S` at most
        for coin in pending:
            if coin in self.suspects:
                if self.now_ms() - self.subscribed[coin] > SUSPECT_S * 1000:
                    raise ws.Dropped(f"{coin}: its subscription not answered")
                return
        for coin in sorted(self.suspects & wanted, key=self.wanted.index) + self.wanted:
            if coin in self.subscribed:
                continue
            if coin in self.suspects and pending:
                return                                  # alone: once what is in flight is answered
            if len(self.subscribed) >= self.limit or not self.sends.take():
                return
            self.conn.subscribe_to(subscription(coin))
            self.subscribed[coin] = self.now_ms()
            if coin in self.suspects:
                return
            pending.append(coin)
        self.dirty = len(self.subscribed) < min(self.limit, len(self.wanted))

    def _pending(self) -> list:
        """The subscriptions sent on this connection and not answered yet."""
        return [c for c in self.subscribed if c not in self.tails.initialised]

    def _answered(self) -> None:
        """A suspect answered is no longer one, its strikes forgotten."""
        for coin in [c for c in self.suspects if c in self.tails.initialised]:
            self.suspects.discard(coin)
            self.strikes.pop(coin, None)

    def _open(self) -> None:
        if self.clock() < self.retry_at:
            self.sleep(min(1.0, self.retry_at - self.clock()))
            return
        try:
            self.conn = self.connect()
        except ws.Dropped as exc:
            self._wait(f"connect: {exc}")
            return
        self.connects += 1
        self.connected_at = self.last_message = self.last_ping = self.clock()
        self.subscribed, self.dirty = {}, True
        self.store.session(self.tails.opened(f"{os.getpid()}-{self.now_ms()}", self.now_ms()))

    def _wait(self, why: str) -> None:
        if self.connected_at is not None and self.clock() - self.connected_at >= HEALTHY_S:
            self.attempt = 0
        delay = BACKOFF_S[min(self.attempt, len(BACKOFF_S) - 1)]
        self.attempt += 1
        self.retry_at = self.clock() + delay
        log.warning("markets ws: %s; next connection in %s s", why, delay)

    def _drop(self, why: str) -> None:
        #: STRUCK ONLY ALONE IN FLIGHT (`STRIKES`); pending with others, only suspect
        pending = self._pending()
        if len(pending) == 1 and pending[0] in self.suspects:
            self.strikes[pending[0]] += 1
        else:
            self.suspects.update(pending)
        self.store.session(self.tails.dropped(self.now_ms(), why))
        self.drops += 1
        if self.conn is not None:
            self.conn.close()
        self.conn = None
        self.subscribed = {}
        self._wait(why)
        self.plan()

    def step(self) -> None:
        """One turn of the loop: connect when not connected, else subscribe, ping, receive one message; then close the
        hours due and write the status."""
        if self.clock() - self.last_plan >= UNIVERSE_S:
            self.last_plan = self.clock()
            self.plan()
        if self.conn is None:
            self._open()
        else:
            try:
                self.sync()
                if self.clock() - self.last_ping >= PING_S:
                    self.conn.ping()
                    self.last_ping = self.clock()
                message = self.conn.recv(1.0)
                if message is not None:
                    self.last_message = self.clock()
                    if isinstance(message, dict) and message.get("channel") == "error":
                        log.warning("markets ws: %s", str(message.get("data"))[:200])
                    self.store.hours(self.tails.message(message, self.now_ms()))
                    if self.suspects:
                        self._answered()
                elif self.clock() - self.last_message > SILENT_S:
                    raise ws.Dropped("silent")
            except ws.Dropped as exc:
                self._drop(str(exc))
        if self.clock() - self.last_tick >= 1:
            self.last_tick = self.clock()
            self.store.hours(self.tails.tick(self.now_ms()))
        if self.clock() - self.last_status >= STATUS_S:
            self.last_status = self.clock()
            self.store.status(self.status())
        if self.clock() - self.last_prune >= 3600:
            self.last_prune = self.clock()
            self.store.prune(self.now_ms())

    def status(self) -> dict:
        now = self.now_ms()
        alive = self.conn is not None and self.clock() - self.last_message <= SILENT_S
        return {"at": now, "pid": os.getpid(), "session": self.tails.session, "connected": self.conn is not None,
                "alive": alive, "subscribed": len(self.subscribed), "initialised": len(self.tails.initialised),
                "closed_last_hour": self.tails.closed(_last_closed(now)), "universe": len(self.wanted)
                + len(self.left_out), "ceiling": self.limit, "follow": self.followed, "left_out": self.left_out,
                "suspects": sorted(self.suspects),
                "connects": self.connects, "drops": self.drops}

    def run(self, *, stop=lambda: False) -> None:
        while not stop():
            self.step()
        if self.conn is not None:
            self.store.session(self.tails.dropped(self.now_ms(), "stopped"))
            self.conn.close()
            self.conn = None
        self.store.status(self.status())


# -- what the pass compares, and what it would be served ------------------------------------------------------------

class Held:
    """What the collector wrote for the hours of a span: `(coin, opening) → (kind, T, o, h, l, c, v)`, the latest line
    winning (a `late` correction over its close), read incrementally — only the days asked, only the lines added since,
    the days older than `COMPARE_HOURS` let go (the pass's memory: about 25 000 small tuples at most)."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.offsets, self.lines, self.corrected = {}, {}, set()

    def load(self, start_ms: int, end_ms: int) -> None:
        first = _day(end_ms - COMPARE_HOURS * STEP)
        for day in sorted({_day(t) for t in range(start_ms // DAY_MS * DAY_MS, end_ms + 1, DAY_MS)}):
            if day < first:
                continue
            p = self.folder / f"1h-{day}.jsonl"
            try:
                with open(p, "rb") as f:
                    f.seek(self.offsets.get(day, 0))
                    data = f.read()
            except OSError:
                continue
            whole = data[:data.rfind(b"\n") + 1]
            self.offsets[day] = self.offsets.get(day, 0) + len(whole)
            for raw in whole.splitlines():
                try:
                    x = json.loads(raw)
                    key = (x["coin"], int(x["t"]))
                    kind = x["k"]
                    line = (kind,) if kind == "none" else (kind, x["T"], *(x[f] for f in FIELDS))
                except (ValueError, KeyError, TypeError):
                    continue
                if kind == "late":
                    self.corrected.add(key)
                self.lines[key] = line
        for day in [d for d in self.offsets if d < first]:
            del self.offsets[day]
        for key in [k for k in self.lines if _day(k[1]) < first]:
            del self.lines[key]
            self.corrected.discard(key)

    def get(self, coin: str, t: int) -> "tuple | None":
        return self.lines.get((coin, t))


def _row(t: int, line: tuple) -> dict:
    """One held candle as `candles.read` returns one."""
    return {"t": t, **{f: Decimal(x) for f, x in zip(FIELDS, line[2:])}}


def verdict(line: "tuple | None", rest: "dict | None", t: int) -> tuple:
    """`(verdict, fields)` of one closed hour: `equal`, `differs` (the fields, `T` its close stamp off), `ws_absent`
    (the collector saw no trade, REST has a candle), `rest_absent`, `both_absent`, `unknown` (not held)."""
    if line is None:
        return "unknown", []
    if line[0] == "none":
        return ("ws_absent", []) if rest is not None else ("both_absent", [])
    if rest is None:
        return "rest_absent", []
    try:
        mine = _row(t, line)
    except (InvalidOperation, TypeError, ValueError):
        return "unknown", []
    fields = [f for f in FIELDS if mine[f] != rest[f]]
    if line[1] != t + STEP - 1:
        fields.append("T")
    return ("differs", fields) if fields else ("equal", [])


def servable(held: Held, coin: str, start_ms: int, now_ms: int) -> "list | None":
    """The closed 1h candles of `[start, now)` as `candles.read` returns them, from the collector — or None when a
    single hour is not held closed with its candle (unknown, quiet, off its stamp), or the read is a history."""
    first, last = -(-start_ms // STEP) * STEP, _last_closed(now_ms)
    if last < first or (last - first) // STEP + 1 > TAIL_HOURS:
        return None
    out = []
    for t in range(first, last + 1, STEP):
        line = held.get(coin, t)
        if line is None or line[0] == "none" or line[1] != t + STEP - 1:
            return None
        try:
            out.append(_row(t, line))
        except (InvalidOperation, TypeError, ValueError):
            return None
    return out


class Shadow:
    """The pass's `read`, its 1h reads compared with the collector's tails (`compare-<day>.jsonl`); answered by REST,
    unchanged — unless `serve` (the switch, off) and the collector holds the whole tail."""

    def __init__(self, root, read, *, serve: bool = False):
        self.store, self.read, self.serve = Store(root), read, serve
        self.held = Held(self.store.folder)

    def __call__(self, coin, interval, start, now, **k):
        if interval != INTERVAL:
            return self.read(coin, interval, start, now, **k)
        served = None
        if self.serve:
            try:
                self.held.load(max(start, now - COMPARE_HOURS * STEP), now)
                served = servable(self.held, coin, start, now)
            except Exception:                            # noqa: BLE001 — REST answers
                log.exception("markets ws: %s not served", coin)
            if served is not None:
                self._keep({"at": int(now), "coin": coin, "start": int(start), "w": self._weight(start, now),
                            "served": True})
                return served
        rows = self.read(coin, interval, start, now, **k)
        try:
            self._compare(coin, int(start), int(now), rows)
        except Exception:                                # noqa: BLE001 — a comparison never fails the pass
            log.exception("markets ws: %s not compared", coin)
        return rows

    @staticmethod
    def _weight(start, now) -> int:
        return cd.weight(max(0, (now - start) // STEP + 1))

    def _keep(self, line: dict) -> None:
        try:
            self.store.compared(line)
        except OSError:
            log.exception("markets ws: a comparison not written")

    def _compare(self, coin: str, start: int, now: int, rows: list) -> None:
        since = max(start, now - COMPARE_HOURS * STEP)
        self.held.load(since, now)
        rest = {r["t"]: r for r in rows}
        hours = []
        for t in range(-(-since // STEP) * STEP, _last_closed(now) + 1, STEP):
            v, fields = verdict(self.held.get(coin, t), rest.get(t), t)
            hours.append([t, v, fields, int((coin, t) in self.held.corrected)])
        tail = servable(self.held, coin, start, now)
        self._keep({"at": now, "coin": coin, "start": start, "w": self._weight(start, now), "serve": tail is not None,
                    "same": tail is not None and tail == [r for r in rows if r["t"] >= start], "h": hours})


def shadowed(root, read, *, serve: "bool | None" = None):
    """The pass's `read`, shadowed when the collector has written (`<root>/markets-ws/`); `read` itself otherwise — the
    pass exactly as before."""
    if not (Path(root) / FOLDER).is_dir():
        return read
    return Shadow(root, read, serve=serving() if serve is None else serve)


# -- the report ----------------------------------------------------------------------------------------------------

def _jsonl(path: Path):
    try:
        with open(path) as f:
            for raw in f:
                try:
                    yield json.loads(raw)
                except ValueError:
                    continue
    except OSError:
        return


def report(root, *, days: int, now_ms: int) -> dict:
    """THE SHADOW'S SUMMARY over the last `days` days: each (market, closed hour) at its latest comparison; the 1h reads
    the collector would have served, their weight, and those it would have served wrong; the pass's whole weight from
    the shared ledger; the connections; the collector's status."""
    store = Store(root)
    wanted = [_day(now_ms - i * DAY_MS) for i in range(days)][::-1]
    last, corrected, fields = {}, set(), Counter()
    reads = Counter()
    for day in wanted:
        for x in _jsonl(store.folder / f"compare-{day}.jsonl"):
            reads["reads"] += 1
            reads["weight"] += int(x.get("w") or 0)
            if x.get("served"):
                reads["served"] += 1
                reads["served_weight"] += int(x.get("w") or 0)
                continue
            if x.get("serve"):
                reads["would_serve"] += 1
                reads["would_save"] += int(x.get("w") or 0)
                reads["wrong"] += 0 if x.get("same") else 1
            for t, v, fs, corr in x.get("h") or ():
                last[(x["coin"], t)] = (v, fs)
                if corr:
                    corrected.add((x["coin"], t))
    verdicts = Counter(v for v, _fs in last.values())
    for v, fs in last.values():
        fields.update(fs)
    ledger = Counter()
    for day in wanted:
        for x in _jsonl(Path(root) / "reads" / f"reads-{day}.jsonl"):
            if x.get("who") == "markets-facts":
                ledger["weight"] += int(x.get("w") or 0)
    sessions = Counter()
    for day in wanted:
        for x in _jsonl(store.folder / f"sessions-{day}.jsonl"):
            sessions[x.get("k")] += 1
            if x.get("k") == "drop":
                sessions["lost"] += int(x.get("lost") or 0)
    try:
        status = json.loads((store.folder / "status.json").read_text())
    except (OSError, ValueError):
        status = None
    return {"days": wanted, "markets": len({c for c, _t in last}), "hours": len(last), "verdicts": dict(verdicts),
            "fields": dict(fields), "corrected": len(corrected), "reads": dict(reads),
            "pass_weight": ledger["weight"], "sessions": dict(sessions), "status": status}


def lines(r: dict) -> list:
    """The report, said."""
    v, rd = r["verdicts"], r["reads"]
    out = [f"markets ws shadow, {r['days'][0]} → {r['days'][-1]} (UTC): {r['markets']} markets, {r['hours']} closed 1h "
           f"candles compared"]
    if r["hours"]:
        out.append("  " + ", ".join(f"{k} {v.get(k, 0)} ({100 * v.get(k, 0) / r['hours']:.2f} %)" for k in
                                    ("equal", "differs", "ws_absent", "rest_absent", "both_absent", "unknown")))
    if r["fields"]:
        out.append("  differing fields: " + ", ".join(f"{k} {n}" for k, n in sorted(r["fields"].items())))
    out.append(f"  corrections after the close: {r['corrected']}")
    out.append(f"  1h reads of the pass: {rd.get('reads', 0)}, weight {rd.get('weight', 0)}; the collector held the "
               f"whole tail of {rd.get('would_serve', 0)}: weight that would have been saved {rd.get('would_save', 0)}"
               + (f" of the pass's {r['pass_weight']} ({100 * rd.get('would_save', 0) / r['pass_weight']:.1f} %)"
                  if r["pass_weight"] else "")
               + f"; of them, served different from REST: {rd.get('wrong', 0)}")
    if rd.get("served"):
        out.append(f"  SERVED by the collector (the switch on): {rd['served']} reads, weight {rd['served_weight']}")
    s = r["sessions"]
    out.append(f"  connections: {s.get('open', 0)} opened, {s.get('drop', 0)} dropped, {s.get('lost', 0)} open hours "
               f"lost at a drop")
    st = r["status"]
    if st is None:
        out.append("  collector: no status (never run)")
    else:
        out.append(f"  collector at {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(st['at'] / 1000))} UTC: "
                   f"{'alive' if st.get('alive') else 'NOT alive'}, {st.get('subscribed')} subscribed of ceiling "
                   f"{st.get('ceiling')} (follow {st.get('follow')}), {st.get('initialised')} initialised, "
                   f"{st.get('closed_last_hour')} with the last hour closed, universe {st.get('universe')}, "
                   f"left out {len(st.get('left_out') or [])}, suspects {len(st.get('suspects') or [])}")
    return out
