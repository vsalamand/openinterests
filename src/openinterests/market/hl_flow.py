"""HYPERLIQUID'S OWN TAKER FLOW, PER HOUR (epic-pre-order-review, technical design 2.8.0, AD-117; PRD 4.5 « Sources »,
18). A collector unit, `openinterests-hl-flow` (`scripts/machine/hl_flow.py collect`), holds one WebSocket connection
and the `trades` subscription of the `MARKETS` perps markets of the largest 24-hour notional volume in the newest
capture; per coin and closed UTC hour it sums the dollars the buyers took (`side` « B ») and the sellers took (« A »),
`px × sz` (measured 2026-12-20 against the book read beside: « A » printed at or under the best bid 256 times of 285).

GAPS, NEVER ZEROS: an hour is whole for a coin only when its subscription was answered, on the connection alive at the
hour's close, at or before the hour opened; every other hour (before the first start, the hour of a start or a
restart, an hour cut too long, a coin subscribed mid-hour) is in the coin's `gaps`. A whole hour without a
trade is a true zero. The collector ends itself each day at 00:00 UTC once the 23:00 hour is written; systemd starts
it again on the code installed (`Restart=always`), the day's markets chosen then.

AN HOUR CUT AND RESUMED (AD-117 on Mainnet, 2026-12-21: a delivery there stops the collector and starts it on the
release served; 2026-12-24: 14 of the last 26 hours were gaps, « HL flow » never read over a day): a coin whole so far
stays whole through the connection's drops and the collector's stops while the time it went without its trades, ALL ITS
CUTS OF THE HOUR ADDED, is at most `RESUME_MS`: from the last message heard (or the stop) to its subscription answered.
So at most `RESUME_MS` of an hour's trades are missing (3 %), as with one resume (adversarial review of b4bb2335), and
the hour written says that span (`resumed`). A trade at or before the cut never counts twice: a subscription's first
trades are the last ones again. At each end, a stop or the daily one, the collector writes its open hour (`OPEN`: its
sums, the coins whole so far, each one's cut and what it already lost). Beyond, or a coin not whole at the cut, the
hour is a gap. A process killed writes nothing: its restart's hour a gap. The open hour is resumed only in that same
hour: a cut in an hour's last seconds, answered again after its close, leaves both hours gaps.

`<root>/markets-ws/hl-flow-hours.json`, replaced whole within seconds of each hour's close: `{t_ms, start_ms, hours:
{coin: {t_ms, buy: [KEEP], sell: [KEEP], gaps: [hour starts], resumed: [[hour, ms missing]]}}}`, the last `KEEP` closed hours, the arrays' last item
the hour starting at `t_ms`. `window` reads it for the map. Public reads only: no key, no order."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import deque
from pathlib import Path

from openinterests.market import ws

log = logging.getLogger(__name__)
H = 3_600_000
DAY = 24 * H
FILE = Path("markets-ws") / "hl-flow-hours.json"
STATUS = Path("markets-ws") / "hl-flow-status.json"
#: THE HOUR OPEN AT THE LAST END, resumed by the next start (`{hour, stopped_ms, whole: [coins], cuts: {coin: [cut, ms
#: already lost]}, sums: {coin: [b, s]}}`)
OPEN = Path("markets-ws") / "hl-flow-open.json"
#: AN HOUR STAYS WHOLE WHILE ITS CUTS ADD UP TO AT MOST THIS (a switch about 30 s, a drop of the connection about 20 s)
RESUME_MS = 120_000
#: THE MARKETS SUBSCRIBED: the per-IP plan's `candle_feed.TRADES_RESERVED`
MARKETS = 150
#: THE CLOSED HOURS KEPT PER COIN: fifteen days, a flow's usual being its 14 days before (spotting's z-score, 200 whole
#: hours at least); 150 markets, 1.5 MB in all
KEEP = 360
#: AN HOUR CLOSED THIS LONG AFTER ITS END (its last trades received), the file written then
GRACE_MS = 2_000
#: THE WINDOWS THE MAP READS, in hours, and the gap hours each tolerates: 1h needs its hour whole, 4h one, 24h the daily
#: restart's and one more (a drop, a deploy; review of 3f0fea0a: with one, any drop left the next 24 hours not read)
WINDOWS = {"1h": 1, "4h": 4, "24h": 24}
TOLERATED = {"1h": 0, "4h": 1, "24h": 2}
#: THE CONNECTION: a ping every `PING_S`, dropped after `SILENT_S` without a message, reconnected after `BACKOFF_S`
PING_S, SILENT_S = 5, 15
BACKOFF_S = (5, 10, 20, 40, 80, 160, 300)
HEALTHY_S = 600
#: ITS SUBSCRIPTIONS SENT at most this many a second (150 and its pings: at most 162 messages a minute of the 2 000)
SENDS_PER_S = 10
STATUS_S = 5


def subscription(coin: str) -> dict:
    return {"type": "trades", "coin": coin}


def choose(capture_doc, n: int = MARKETS) -> list:
    """THE MARKETS TO HOLD (AD-117): the perps markets of the newest capture (first dex and builders), the `n` of the
    largest 24-hour notional volume (`dayNtlVlm`, `capture.DAY_NOTIONAL` of each market's five values, as the capture
    writes them); a name that cannot be a market's never subscribed."""
    from openinterests.market.candle_feed import NAME
    from openinterests.market.capture import DAY_NOTIONAL
    vol = []
    for coin, c in ((capture_doc or {}).get("ctx") or {}).items():
        if not isinstance(coin, str) or not NAME.fullmatch(coin) or not isinstance(c, (list, tuple)):
            continue
        try:
            v = float(c[DAY_NOTIONAL] or 0)
        except (IndexError, TypeError, ValueError):
            continue
        vol.append((-v, coin))
    return [coin for _v, coin in sorted(vol)[:n]]


class Hours:
    """THE HOURS OF THE COLLECTOR: the whole hours of each coin (`whole`, kept `KEEP` hours across restarts by the file),
    the sums of the hours open, the subscriptions answered on the connection of the moment."""

    def __init__(self, coins, doc=None, *, now_ms: int, open_doc=None):
        self.coins = list(coins)
        self.start_ms = int((doc or {}).get("start_ms") or now_ms)
        self.whole = {}                         # coin → {hour: (buy, sell)}
        self.missing = {}                       # coin → {hour whole after a resume: the span missing, in ms}
        for coin, h in ((doc or {}).get("hours") or {}).items():
            gaps, t = set(h.get("gaps") or ()), int(h["t_ms"])
            for i, (b, s) in enumerate(zip(h.get("buy") or (), h.get("sell") or ())):
                hour = t - (len(h["buy"]) - 1 - i) * H
                if hour not in gaps:
                    self.whole.setdefault(coin, {})[hour] = (float(b), float(s))
            for hour, ms in h.get("resumed") or ():
                if int(hour) in self.whole.get(coin, {}):
                    self.missing.setdefault(coin, {})[int(hour)] = int(ms)
        self.t_ms = (doc or {}).get("t_ms")
        #: THE NEXT HOUR TO CLOSE: the hour of this start (a gap, the start inside it)
        self.next_hour = now_ms // H * H
        self.sums = {}                          # hour → {coin: [buy, sell]}
        self.answered = {}                      # coin → when its subscription was answered, this connection
        self.cuts = {}                          # coin → (its last cut, ms the hour had already lost then)
        self.newest = 0                         # the time of the newest trade counted
        self._resume(open_doc, now_ms)

    def _resume(self, o, now_ms: int) -> None:
        """THE HOUR OPEN AT THE LAST END, when this start is in it within `RESUME_MS` of that end: each coin whole then
        and held now carried, its sums, its cut and what it had lost with it."""
        try:
            hour, stopped = int(o["hour"]), int(o["stopped_ms"])
            whole, sums = list(o["whole"]), dict(o["sums"])
            cuts = {c: (int(at), int(lost)) for c, (at, lost) in (o.get("cuts") or {}).items()}
        except (KeyError, TypeError, ValueError, AttributeError):
            return
        if hour != self.next_hour or not 0 <= now_ms - stopped <= RESUME_MS:
            return
        for coin in whole:
            if coin in self.coins:
                self.cuts[coin] = cuts.get(coin, (stopped, 0))
                b, s = (sums.get(coin) or (0.0, 0.0))[:2]
                self.sums.setdefault(hour, {})[coin] = [float(b), float(s)]

    def _cut(self, at_ms: int) -> dict:
        """THE COINS WHOLE SO FAR IN THE OPEN HOUR, cut at `at_ms`: `{coin: (its cut, ms already lost)}`. One not answered
        yet since its last cut keeps that cut: the time without its trades runs on."""
        h, out = self.next_hour, {}
        for coin in self.coins:
            if self._whole(coin, h):
                out[coin] = (at_ms, self._lost(coin, h))
            elif coin in self.cuts and coin not in self.answered and self.cuts[coin][0] // H * H == h:
                out[coin] = self.cuts[coin]
        return out

    def open_doc(self, now_ms: int) -> dict:
        """The hour open now, as the next start resumes it: the coins whole so far, their cuts, their sums."""
        h, cuts = self.next_hour, self._cut(now_ms)
        got = self.sums.get(h, {})
        return {"hour": h, "stopped_ms": now_ms, "whole": list(cuts), "cuts": {c: list(v) for c, v in cuts.items()},
                "sums": {c: [round(x, 2) for x in got.get(c, (0.0, 0.0))] for c in cuts}}

    def _lost(self, coin: str, h: int) -> int:
        """The time the coin went without its trades in the hour `h`, in ms, its cuts added."""
        at = self.answered[coin]
        if at <= h:
            return 0
        cut, lost = self.cuts[coin]
        return lost + at - cut

    def _whole(self, coin: str, h: int) -> bool:
        at = self.answered.get(coin)
        if at is None:
            return False
        if at <= h:
            return True
        return coin in self.cuts and self.cuts[coin][0] // H * H == h and self._lost(coin, h) <= RESUME_MS

    def opened(self) -> None:
        self.answered = {}

    def dropped(self, heard_ms: int) -> None:
        """THE CONNECTION LOST, its last message heard at `heard_ms`: the coins whole so far cut there, never before a
        trade already counted (the subscription's first trades are those again: adversarial review of b4bb2335)."""
        self.cuts, self.answered = self._cut(max(heard_ms, self.newest)), {}

    def add(self, trade, now_ms: int) -> None:
        """One trade of a `trades` message: its dollars to its hour, buyer or seller."""
        try:
            coin, side, at = trade["coin"], trade["side"], int(trade["time"])
            usd = float(trade["px"]) * float(trade["sz"])
        except (KeyError, TypeError, ValueError):
            return
        if side not in ("A", "B") or coin not in self.coins or at < self.next_hour:
            return
        #: A TRADE IS ITS SUBSCRIPTION ANSWERED
        self.answered.setdefault(coin, now_ms)
        #: A TRADE AT OR BEFORE THE CUT, already in the sums carried (a subscription's first trades)
        if coin in self.cuts and at <= self.cuts[coin][0]:
            return
        self.newest = max(self.newest, at)
        got = self.sums.setdefault(at // H * H, {}).setdefault(coin, [0.0, 0.0])
        got[0 if side == "B" else 1] += usd

    def message(self, msg, now_ms: int) -> None:
        if not isinstance(msg, dict):
            return
        channel, data = msg.get("channel"), msg.get("data")
        if channel == "subscriptionResponse" and isinstance(data, dict):
            sub = data.get("subscription") or {}
            if sub.get("type") == "trades" and isinstance(sub.get("coin"), str) and data.get("method") == "subscribe":
                self.answered.setdefault(sub["coin"], now_ms)
        elif channel == "trades" and isinstance(data, list):
            for t in data:
                self.add(t, now_ms)

    def closed(self, now_ms: int) -> list:
        """The hours closed by `GRACE_MS`, oldest first: each coin's sums kept as whole when its subscription was
        answered at or before the hour opened on the connection of the moment (a quiet hour then a true zero)."""
        out = []
        while self.next_hour + H + GRACE_MS <= now_ms:
            h = self.next_hour
            sums = self.sums.pop(h, {})
            for coin in self.coins:
                if self._whole(coin, h):
                    self.whole.setdefault(coin, {})[h] = tuple(round(x, 2) for x in sums.get(coin, (0.0, 0.0)))
                    if self._lost(coin, h):             # whole though cut: the span without its trades
                        self.missing.setdefault(coin, {})[h] = self._lost(coin, h)
            self.t_ms = h
            out.append(h)
            self.next_hour = h + H
        for kept in (self.whole, self.missing):
            for coin, hours in kept.items():
                for h in [h for h in hours if self.t_ms is not None and h <= self.t_ms - KEEP * H]:
                    del hours[h]
        return out

    def doc(self) -> dict:
        """The file: each coin held, its `KEEP` hours to the last closed, a gap wherever no whole hour was kept, and each
        hour kept whole by a resume with the span missing (`resumed`: [[hour, ms]])."""
        out = {"t_ms": self.t_ms, "start_ms": self.start_ms, "hours": {}}
        if self.t_ms is None:
            return out
        for coin in self.coins:
            got = self.whole.get(coin) or {}
            hours = [self.t_ms - (KEEP - 1 - i) * H for i in range(KEEP)]
            out["hours"][coin] = {"t_ms": self.t_ms, "buy": [got.get(h, (0, 0))[0] for h in hours],
                                  "sell": [got.get(h, (0, 0))[1] for h in hours],
                                  "gaps": [h for h in hours if h not in got],
                                  "resumed": [[h, (self.missing.get(coin) or {})[h]] for h in hours
                                              if h in got and h in (self.missing.get(coin) or {})]}
        return out


def _replace(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, path)


def load(root, name=FILE) -> "dict | None":
    try:
        doc = json.loads((Path(root) / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None


def window(doc: "dict | None", coin: str, close_ms: int) -> "dict | str | None":
    """THE COIN'S HYPERLIQUID FLOW FOR A MAP AT `close_ms` (AD-117): `{t_ms, 1h, 4h, 24h}`, each window `{buy, sell,
    gaps}` summed over its whole hours, None when it holds more gap hours than it tolerates; the windows end at the
    file's last hour, read when it is the close's last hour or the one before. A string: why « HL flow » is not read
    for a coin the file holds (the file two hours behind); None: the coin not collected, or no file at all (a machine
    without the collector): D10 not applicable, D1 as served (AD-117's « a coin not subscribed »; review of
    3f0fea0a: an absent file made every coin « not read »)."""
    if not doc or doc.get("t_ms") is None:
        return None
    last = int(doc["t_ms"])
    h = (doc.get("hours") or {}).get(coin)
    if not h or int(h.get("t_ms") or 0) != last:
        return None
    behind = (close_ms - H - last) // H
    if behind >= 2 or behind < 0:
        return f"the Hyperliquid flow's last hour {behind} h behind the close"
    n, gaps = len(h["buy"]), set(h.get("gaps") or ())
    out = {"t_ms": last}
    for name, k in WINDOWS.items():
        idx = range(n - k, n)
        missing = sum(1 for i in idx if last - (n - 1 - i) * H in gaps)
        if missing > TOLERATED[name]:
            out[name] = None
            continue
        out[name] = {"buy": sum(h["buy"][i] for i in idx if last - (n - 1 - i) * H not in gaps),
                     "sell": sum(h["sell"][i] for i in idx if last - (n - 1 - i) * H not in gaps), "gaps": missing}
    return out


class Collector:
    """ONE CONNECTION, THE MARKETS CHOSEN AT ITS START, THE FILE WRITTEN EACH HOUR; `run` returns once the 23:00 UTC hour
    is written (the daily restart)."""

    def __init__(self, root, *, connect=ws.connect, clock=time.time, sleep=time.sleep, coins=None):
        from openinterests.market import capture
        self.root, self.connect, self.clock, self.sleep = Path(root), connect, clock, sleep
        now = self.now_ms()
        self.coins = list(coins) if coins is not None else choose(capture.latest(root, now_ms=now))
        self.hours = Hours(self.coins, load(root), now_ms=now, open_doc=load(root, OPEN))
        self.conn, self.sent = None, deque()
        self.subscribed = set()
        self.attempt, self.retry_at, self.connected_at = 0, 0.0, None
        self.last_message = self.last_ping = 0.0
        self.last_status = -1e18
        self.drops = self.connects = 0
        self.done = False

    def now_ms(self) -> int:
        return int(self.clock() * 1000)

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
        self.subscribed = set()
        self.hours.opened()

    def _wait(self, why: str) -> None:
        #: THE BACKOFF STARTS AGAIN ONLY AFTER A CONNECTION THAT HELD `HEALTHY_S`, judged once at its drop (relecteur-
        #: adverse of 3f0fea0a: a stale `connected_at` reset it on every failed connection, 12 a minute without end)
        if self.connected_at is not None and self.clock() - self.connected_at >= HEALTHY_S:
            self.attempt = 0
        self.connected_at = None
        delay = BACKOFF_S[min(self.attempt, len(BACKOFF_S) - 1)]
        self.attempt += 1
        self.retry_at = self.clock() + delay
        log.warning("hl flow: %s; next connection in %s s", why, delay)

    def _drop(self, why: str) -> None:
        self.hours.dropped(int(self.last_message * 1000))
        self.drops += 1
        if self.conn is not None:
            self.conn.close()
        self.conn, self.subscribed = None, set()
        self._wait(why)

    def _subscribe(self) -> None:
        now = self.clock()
        while self.sent and self.sent[0] <= now - 1:
            self.sent.popleft()
        for coin in self.coins:
            if coin in self.subscribed:
                continue
            if len(self.sent) >= SENDS_PER_S:
                return
            self.conn.subscribe_to(subscription(coin))
            self.subscribed.add(coin)
            self.sent.append(now)

    def step(self) -> None:
        if self.conn is None:
            self._open()
        else:
            try:
                if self.clock() - self.last_message > SILENT_S:
                    raise ws.Dropped("silent")
                self._subscribe()
                if self.clock() - self.last_ping >= PING_S:
                    self.conn.ping()
                    self.last_ping = self.clock()
                message = self.conn.recv(1.0)
                if self.clock() - self.last_message > SILENT_S:
                    raise ws.Dropped("silent")
                if message is not None:
                    self.last_message = self.clock()
                    self.hours.message(message, self.now_ms())
            except ws.Dropped as exc:
                self._drop(str(exc))
        closed = self.hours.closed(self.now_ms())
        if closed:
            _replace(self.root / FILE, self.hours.doc())
            #: THE DAILY RESTART: once 23:00 UTC is written, the day's markets chosen again at the next start
            if any(h % DAY == 23 * H for h in closed):
                self.done = True
        if self.clock() - self.last_status >= STATUS_S:
            self.last_status = self.clock()
            _replace(self.root / STATUS, self.status())

    def status(self) -> dict:
        return {"at": self.now_ms(), "pid": os.getpid(), "connected": self.conn is not None,
                "subscribed": len(self.subscribed), "answered": len(self.hours.answered), "markets": len(self.coins),
                "t_ms": self.hours.t_ms, "connects": self.connects, "drops": self.drops}

    def run(self, *, stop=lambda: False) -> None:
        while not stop() and not self.done:
            self.step()
        #: THE HOUR OPEN, FOR THE NEXT START (a stop, the daily end): written before the connection closes
        _replace(self.root / OPEN, self.hours.open_doc(self.now_ms()))
        if self.conn is not None:
            self.conn.close()
            self.conn = None
        _replace(self.root / STATUS, self.status())
