"""MARKETS' 1H CANDLE AND TRADES COLLECTOR — framing 68, step A, first slice (`candle_tails`: the shadow it feeds);
the perps' buy/sell flow from Hyperliquid's own trades (`perp_flow`; Vincent, 2026-11-27).

One process of the server subscribes, on one connection (`ws.py`), to the 1h `candle` feed AND the `trades` feed of
every market Markets shows (`universe_of`, the latest capture's) — two subscriptions a market (`PER_MARKET`) —, and
writes each hour it holds closed under `<root>/markets-ws/` (`candle_tails.Store`; the flow's `perp_flow.write`), with
its status.

FRESHNESS, three states never confused (review point 6): the connection ALIVE (a message or a pong within `SILENT_S`);
the market's subscription INITIALISED (Hyperliquid's `subscriptionResponse`, on this connection); the hour's CLOSE
RECEIVED — a message for a later hour on the same connection (`next`), or, the market quiet, its close passed by
`GRACE_MS` on a connection alive (`clock`). A market silent the whole hour on a connection that had it initialised
before the hour opened is written `none`: no trade seen.

THE LIMITS, PER IP ADDRESS (Hyperliquid's « Rate limits and user limits », read 2026-11-23 and again 2026-11-27: « The
following rate limits apply per IP address »): 10 connections, 30 new ones a minute, 1 000 subscriptions, 2 000
messages sent a minute. The subscriptions are counted per address, not per connection: a second connection from the
same machine would add none. The collector holds one connection (the follow service another: 2 of 10), at most
`ceiling()` subscriptions — counted against the follow's and those kept for the tickets' books, with a margin never
planned —, that is `markets()` markets, sends at most `SENDS_PER_MIN` subscriptions a minute plus its pings, and
reconnects after `BACKOFF_S` (at most 12 new connections a minute). The pages' WebSockets are opened by each
trader's browser, on the trader's address: not counted here. ONE ENVIRONMENT PER ADDRESS (the relecteur's review of
f0accce0): Testnet and Mainnet each run this collector, on their own machines since 2026-11-25; two collectors behind
one address (Mainnet installed beside Testnet, as `deploy/mainnet-env.sh` still can) would hold 1 428 subscriptions of
the 1 000 — this ceiling does not see the other's.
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

from openinterests.market import perp_flow, ws
from openinterests.market.candle_tails import FIELDS, INTERVAL, STEP, Store, _last_closed

log = logging.getLogger(__name__)

#: HYPERLIQUID'S LIMITS PER IP ADDRESS (documented, read 2026-11-23)
PER_IP_SUBSCRIPTIONS, PER_IP_CONNECTIONS, PER_IP_NEW_CONNECTIONS_PER_MIN, PER_IP_SENDS_PER_MIN = 1000, 10, 30, 2000
#: NEVER PLANNED: a tenth of the subscriptions (a fifth until 2026-11-27: two subscriptions a market since, the 357
#: markets' 714 held)
MARGIN = 100
#: THE FOLLOW SERVICE'S (`follow_service`, one `activeAssetCtx` per followed market; strategies paused, none today):
#: this much kept for it, more when its heartbeat says more
FOLLOW_RESERVED = 100
#: THE TICKETS' BOOKS (step A, later: one `l2Book` per ticket open, none built yet): kept now, so that adding them
#: crosses no line
TICKETS_RESERVED = 50
#: THE COLLECTOR'S EXPLICIT CEILING: 1 000 − 100 − 100 − 50 = 750 subscriptions, 375 markets (Markets shows 357)
CEILING = PER_IP_SUBSCRIPTIONS - MARGIN - FOLLOW_RESERVED - TICKETS_RESERVED
#: A MARKET'S SUBSCRIPTIONS: its 1h candle and its trades, sent together, held together
PER_MARKET = 2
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
STATUS_S = 5


def ceiling(follow: int = 0) -> int:
    """The subscriptions the collector may hold, the follow service holding `follow`: never more than `CEILING`."""
    return max(0, min(CEILING, PER_IP_SUBSCRIPTIONS - MARGIN - TICKETS_RESERVED - max(int(follow), FOLLOW_RESERVED)))


def markets(follow: int = 0) -> int:
    """The markets the collector may hold, two subscriptions each."""
    return ceiling(follow) // PER_MARKET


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
        #: ITS SUBSCRIPTION'S GENERATION (Codex's review of e60817d7): when it was answered on this connection — a
        #: market unsubscribed and subscribed again starts another, its hours of before never served again
        line = {"k": kind, "coin": k["s"], "t": k["t"], "T": k["T"], **{f: str(k[f]) for f in FIELDS},
                "n": k.get("n"), "at": received, "s": self.session, "g": self.initialised.get(k["s"])}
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

    def take(self, n: int = 1) -> bool:
        """`n` sends at once, or none."""
        now = self.clock()
        while self.sent and self.sent[0] <= now - 60:
            self.sent.popleft()
        if len(self.sent) + n > self.per_min or sum(1 for s in self.sent if s > now - 1) + n > self.per_s:
            return False
        self.sent.extend([now] * n)
        return True


# -- the collector: one connection, paced, bounded ------------------------------------------------------------------

class Collector:
    def __init__(self, root, *, connect=ws.connect, clock=time.time, sleep=time.sleep, universe=None, follow=None):
        from openinterests.market import capture
        self.root, self.store, self.tails, self.flow = Path(root), Store(root), Tails(), perp_flow.Buckets()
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
        """The markets to hold: the universe's, those left out after `STRIKES` drops excepted, up to `markets()`."""
        try:
            coins = list(self.universe(self.now_ms()))
        except Exception:                                # noqa: BLE001 — the former universe kept
            log.exception("markets ws: the universe not read")
            return
        self.followed = self.follow()
        self.limit = markets(self.followed)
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
        gone = False
        for coin in [c for c in self.subscribed if c not in wanted]:
            if not self.sends.take(PER_MARKET):
                break
            #: ITS GENERATION ENDS AS IT IS UNSUBSCRIBED, PUBLISHED AT ONCE (Codex's review of bf4026f0): never servable
            #: in the moment before its answer or the next status
            self.tails.initialised.pop(coin, None)
            self.tails.open.pop(coin, None)
            self.flow.unsubscribed(coin)
            self.conn.unsubscribe_from(subscription(coin))
            self.conn.unsubscribe_from(perp_flow.subscription(coin))
            del self.subscribed[coin]
            gone = True
        if gone:
            self.store.status(self.status())
        if any(c not in wanted for c in self.subscribed):
            return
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
            if len(self.subscribed) >= self.limit or not self.sends.take(PER_MARKET):
                return
            #: ITS CANDLE FIRST — A COIN HYPERLIQUID DOES NOT KNOW CLOSES THE CONNECTION ON IT (the suspects' rule) —, ITS
            #: TRADES WITH IT
            self.conn.subscribe_to(subscription(coin))
            self.conn.subscribe_to(perp_flow.subscription(coin))
            self.subscribed[coin] = self.now_ms()
            if coin in self.suspects:
                return
            pending.append(coin)
        self.dirty = len(self.subscribed) < min(self.limit, len(self.wanted))

    def _pending(self) -> list:
        """The markets whose candle subscription, sent on this connection, is not answered yet (their trades', sent with
        it, judged on it: the same coin)."""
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
        self.flow.opened(self.tails.session, self.now_ms())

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
        line = self.tails.dropped(self.now_ms(), why)
        line["flow_lost"] = self.flow.dropped(self.now_ms())
        self.store.session(line)
        self.drops += 1
        if self.conn is not None:
            self.conn.close()
        self.conn = None
        self.subscribed = {}
        #: THE DROP PUBLISHED AT ONCE (Codex's review of bf4026f0): its session not alive in the status a moment more
        self.store.status(self.status())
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
                #: A GAP IN ITS OWN LIFE ENDS THE SESSION BEFORE ANYTHING IS RECEIVED (Codex's review of 3adc73be: a
                #: collector suspended, its socket holding an old pong and a correction, made its session alive again
                #: on the pong, the correction still queued): a new session, its hours of before REST's
                if self.clock() - self.last_message > SILENT_S:
                    raise ws.Dropped("silent")
                self.sync()
                if self.clock() - self.last_ping >= PING_S:
                    self.conn.ping()
                    self.last_ping = self.clock()
                message = self.conn.recv(1.0)
                #: AND AGAIN ONCE THE RECEIVE RETURNS (Codex's review of f68e3297: suspended inside it, a queued pong
                #: made the session alive again), before its message counts
                if self.clock() - self.last_message > SILENT_S:
                    raise ws.Dropped("silent")
                if message is not None:
                    self.last_message = self.clock()
                    if isinstance(message, dict) and message.get("channel") == "error":
                        log.warning("markets ws: %s", str(message.get("data"))[:200])
                    self.store.hours(self.tails.message(message, self.now_ms()))
                    perp_flow.write(self.root, self.flow.message(message, self.now_ms()))
                    if self.suspects:
                        self._answered()
                elif self.clock() - self.last_message > SILENT_S:
                    raise ws.Dropped("silent")
            except ws.Dropped as exc:
                self._drop(str(exc))
        if self.clock() - self.last_tick >= 1:
            self.last_tick = self.clock()
            self.store.hours(self.tails.tick(self.now_ms()))
            perp_flow.write(self.root, self.flow.tick(self.now_ms()))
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
                "alive": alive, "subscribed": PER_MARKET * len(self.subscribed), "markets": len(self.subscribed),
                "initialised": len(self.tails.initialised), "trades_initialised": len(self.flow.since),
                "closed_last_hour": self.tails.closed(_last_closed(now)), "universe": len(self.wanted)
                + len(self.left_out), "ceiling": PER_MARKET * self.limit, "follow": self.followed,
                "left_out": self.left_out,
                "suspects": sorted(self.suspects),
                "connects": self.connects, "drops": self.drops,
                #: ITS LAST MESSAGE OR PONG RECEIVED: a reader needs it recent as well (Codex's review of 331734a4)
                "message_at": int(self.last_message * 1000),
                #: EACH MARKET'S CURRENT SUBSCRIPTION GENERATION: the hours served must be of it
                "generations": dict(self.tails.initialised)}

    def run(self, *, stop=lambda: False) -> None:
        while not stop():
            self.step()
        if self.conn is not None:
            self.store.session(self.tails.dropped(self.now_ms(), "stopped"))
            self.flow.dropped(self.now_ms())
            self.conn.close()
            self.conn = None
        self.store.status(self.status())
