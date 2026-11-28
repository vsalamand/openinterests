"""THE PERPS' BUY/SELL FLOW FROM HYPERLIQUID'S OWN TRADES (Vincent, 2026-11-27: « oui […] c'est la base du système de
data »): CVD Perps $ and % on every market Markets shows, HIP-3 included — no longer Binance USDⓈ-M's.

Hyperliquid's public API has no taker split in its candles, `recentTrades` returns its last ten trades and there is no
public trade history: the one honest source is the WebSocket `trades` channel, the aggressor's side on each trade
(`side` « B » a taker buy, « A » a taker sell; measured 2026-11-27 on 304 markets for 240 s: 50 trades a second,
26 KiB/s, 0.3 % of a core, the counts and volumes of each minute equal to its 1m candle's for 14 minutes of 14).

THE COLLECTOR (`candle_feed`, its connection) subscribes `trades` beside the 1h `candle` of each market and keeps, per
market and hour, the dollars bought and sold by takers (Σ px × sz), the trades' count and their volume in base units
(`Buckets`). An hour is written (`flow-<day>.jsonl`) only when its subscription was answered before the hour opened, on
a connection that lived through its close — a drop loses the hours open, as the candles' —; a trade arriving for an hour
already closed marks it (`late`). A quiet market's hour is written zero, by the clock, on a connection alive.

THE READER (`Flow`, the hourly facts pass) SERVES AN HOUR ONLY WHEN ITS COUNT AND VOLUME EQUAL ITS 1H CANDLE'S, the one
the collector holds (`1h-<day>.jsonl`) — a market with no trade on both sides is a zero hour —; anything else is a hole,
never a guess. The pass then checks the volume once more against the 1h candle it reads itself (`markets_facts.facts_of`)
and serves a window (1h, 4h, 24h, 7d) only when every one of its hours is verified: empty otherwise, never a part
presented as the whole.
"""
from __future__ import annotations

import json
import logging
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.market import candles as cd
from openinterests.market.candle_tails import DAY_MS, FOLDER, STEP, _day

log = logging.getLogger(__name__)

#: THE COLLECTOR'S FILE OF HOURS, by the hour's UTC day — pruned with the candles' (`candle_tails.Store.prune`)
FILE = "flow-{}.jsonl"
SIDES = {"B": 0, "A": 1}
#: AN HOUR CLOSED BY THE CLOCK, THE MARKET QUIET, this long after its close on a connection alive (`candle_feed`'s)
GRACE_MS = 60_000
SILENT_S = 15


def subscription(coin: str) -> dict:
    return {"type": "trades", "coin": coin}


def write(root, lines: list) -> None:
    """The collector's lines appended under `<root>/markets-ws/flow-<day>.jsonl`."""
    by = {}
    for x in lines:
        by.setdefault(_day(x["t"]), []).append(x)
    if not by:
        return
    folder = Path(root) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    for day, xs in sorted(by.items()):
        with open(folder / FILE.format(day), "a") as f:
            f.write("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in xs))


def _trade(d) -> "tuple | None":
    """`(coin, time, tid, side, px, sz)` of one trade, or None when it is not understood (its hour then mismatches its
    candle: a hole)."""
    try:
        coin, t, tid, side = d["coin"], d["time"], d["tid"], SIDES[d["side"]]
        px, sz = Decimal(d["px"]), Decimal(d["sz"])
    except (KeyError, TypeError, InvalidOperation):
        return None
    if not isinstance(coin, str) or not isinstance(t, int) or isinstance(t, bool) or not px.is_finite() \
            or not sz.is_finite():
        return None
    return coin, t, tid, side, px, sz


class Buckets:
    """THE HOURS OF FLOW HELD, from the messages of one connection at a time (`opened` … `dropped`): `message` and
    `tick` return the lines to write."""

    def __init__(self):
        self.session = None
        self.since = {}                         # coin → when its trades subscription was answered, this connection
        self.open = {}                          # coin → {hour: [buy $, sell $, n, v]}
        self.done = {}                          # (coin, hour) → "next" | "clock" | "zero" | "partial" | "late"
        self.last = {}                          # coin → (the last trade's time, the tids seen at that time)
        self.alive_ms = None
        self.next_zero = None

    def opened(self, session: str, now_ms: int) -> None:
        self.session, self.since, self.open, self.last = session, {}, {}, {}
        self.alive_ms, self.next_zero = now_ms, None

    def dropped(self, now_ms: int) -> int:
        """The hours still open are lost: unknown, never closed on what was seen before."""
        lost = sum(len(v) for v in self.open.values())
        self.session, self.since, self.open, self.last, self.alive_ms = None, {}, {}, {}, None
        return lost

    def unsubscribed(self, coin: str) -> None:
        """Its generation ends: its open hours lost, the next subscription answered starts again."""
        self.since.pop(coin, None)
        self.open.pop(coin, None)
        self.last.pop(coin, None)

    def message(self, msg, now_ms: int) -> list:
        if not isinstance(msg, dict) or self.session is None:
            return []
        self.alive_ms = now_ms
        channel, data = msg.get("channel"), msg.get("data")
        if channel == "subscriptionResponse" and isinstance(data, dict):
            sub = data.get("subscription") or {}
            if sub.get("type") == "trades" and isinstance(sub.get("coin"), str):
                if data.get("method") == "subscribe":
                    self.since.setdefault(sub["coin"], now_ms)
                elif data.get("method") == "unsubscribe":
                    self.unsubscribed(sub["coin"])
            return []
        if channel != "trades" or not isinstance(data, list):
            return []
        out = []
        for d in data:
            got = _trade(d)
            if got is not None:
                out += self._trade(*got, now_ms)
        return out

    def _trade(self, coin, t, tid, side, px, sz, now_ms) -> list:
        #: A TRADE IS ITS SUBSCRIPTION ANSWERED, whichever came first (its first message: the last trades, before it)
        self.since.setdefault(coin, now_ms)
        at, tids = self.last.get(coin, (None, None))
        #: THE SAME TRADE TWICE (the snapshot sent on subscribing overlapping the live feed), or one older than the last:
        #: not counted — a real trade dropped this way leaves its hour short of its candle, a hole
        if at is not None and (t < at or (t == at and tid in tids)):
            return []
        if t == at:
            tids.add(tid)
        else:
            self.last[coin] = (t, {tid})
        hour = t // STEP * STEP
        held = self.open.setdefault(coin, {})
        #: A TRADE OLDER THAN ITS SUBSCRIPTION'S ANSWER (the snapshot sent on subscribing, after a reconnection or a
        #: subscription again; the relecteur's review of f0accce0): never judged — neither filling an hour nor marking one
        #: the previous session wrote; an hour it belongs to is a part, never written
        if hour < self.since[coin] and ((coin, hour) in self.done or (held and hour < max(held))):
            return []
        if (coin, hour) in self.done or (held and hour < max(held)):
            if self.done.get((coin, hour)) == "late":
                return []
            self.done[(coin, hour)] = "late"
            return [{"k": "late", "coin": coin, "t": hour, "s": self.session}]
        out = []
        for h in sorted(x for x in held if x < hour):
            out += self._close(coin, h, "next")
        b = held.setdefault(hour, [Decimal(0), Decimal(0), 0, Decimal(0)])
        b[side] += px * sz
        b[2] += 1
        b[3] += sz
        return out

    def _close(self, coin: str, hour: int, by: str) -> list:
        buy, sell, n, v = self.open[coin].pop(hour)
        #: ANSWERED AFTER THE HOUR OPENED: a part of it, never written
        if self.since.get(coin, hour + 1) > hour:
            self.done[(coin, hour)] = "partial"
            return []
        self.done[(coin, hour)] = by
        return [{"k": "flow", "coin": coin, "t": hour, "buy": str(buy), "sell": str(sell), "n": n, "v": str(v),
                 "s": self.session, "by": by}]

    def tick(self, now_ms: int) -> list:
        """The hours whose close passed by `GRACE_MS` on a connection alive: closed (`clock`) when held, zero for a market
        answered before the hour opened that traded nothing in it."""
        if self.session is None or self.alive_ms is None or now_ms - self.alive_ms > SILENT_S * 1000:
            return []
        out = []
        for coin, held in self.open.items():
            for h in sorted(held):
                if h + STEP + GRACE_MS <= now_ms:
                    out += self._close(coin, h, "clock")
        last = (now_ms - GRACE_MS - STEP) // STEP * STEP
        hour = last if self.next_zero is None else self.next_zero
        while hour <= last:
            for coin, at in sorted(self.since.items()):
                if at <= hour and (coin, hour) not in self.done and hour not in self.open.get(coin, {}):
                    self.done[(coin, hour)] = "zero"
                    out.append({"k": "flow", "coin": coin, "t": hour, "buy": "0", "sell": "0", "n": 0, "v": "0",
                                "s": self.session, "by": "zero"})
            hour += STEP
        self.next_zero = last + STEP
        for key in [key for key in self.done if key[1] < now_ms - 3 * STEP]:
            del self.done[key]
        return out


# -- the reader: an hour verified against its candle ----------------------------------------------------------------

def _dec(x) -> "Decimal | None":
    try:
        d = Decimal(str(x))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return d if d.is_finite() else None


def _count(x) -> "int | None":
    try:
        return int(x) if x not in ("", "None") else None
    except (TypeError, ValueError):
        return None


class Flow:
    """What the collector wrote — its hours of flow and its 1h candles —, read once a pass, incrementally: `rows` the
    verified hours of a market. HELD AS TEXT, `KEEP_HOURS` ONLY (the relecteur's review of f0accce0: 9 days of every
    market's lines as Decimals, 80 MB measured for 400 markets, under the pass's MemoryMax of 300 MB): a line is parsed
    into numbers only when its hour is verified."""

    #: THE HOURS KEPT: the eight days the pass asks (`markets_facts.PERPS_DAYS`), and the hour being read
    KEEP_HOURS = 8 * 24 + 1

    def __init__(self, root):
        self.folder = Path(root) / FOLDER
        self.offsets = {}
        #: coin → {hour: "kind|n|v"} and coin → {hour: "n|v|buy|sell"}: the latest line of each hour
        self.candles, self.flows, self.late, self.coins = {}, {}, set(), set()
        self.horizon = None

    def _read(self, name: str):
        try:
            with open(self.folder / name, "rb") as f:
                f.seek(self.offsets.get(name, 0))
                data = f.read()
        except OSError:
            return
        whole = data[:data.rfind(b"\n") + 1]
        self.offsets[name] = self.offsets.get(name, 0) + len(whole)
        for raw in whole.splitlines():
            try:
                yield json.loads(raw)
            except ValueError:
                continue

    def load(self, start_ms: int, end_ms: int) -> None:
        horizon = (end_ms // STEP - self.KEEP_HOURS) * STEP
        if horizon != self.horizon:
            #: THE HOURS PAST THE HORIZON LET GO, once an hour
            self.horizon = horizon
            for held in (*self.candles.values(), *self.flows.values()):
                for t in [t for t in held if t < horizon]:
                    del held[t]
            self.late = {k for k in self.late if k[1] >= horizon}
            first = _day(horizon)
            for name in [n for n in self.offsets if n[-16:-6] < first]:
                del self.offsets[name]
        for day in sorted({_day(t) for t in range(max(start_ms, horizon) // DAY_MS * DAY_MS, end_ms + 1, DAY_MS)}):
            for x in self._read(f"1h-{day}.jsonl"):
                try:
                    coin, t, kind = sys.intern(x["coin"]), int(x["t"]), x["k"]
                except (KeyError, TypeError, ValueError):
                    continue
                if t >= horizon:
                    #: THE LATEST LINE WINS: a correction after the close (`late`) is the candle then
                    self.candles.setdefault(coin, {})[t] = "none|0|0" if kind == "none" else \
                        f"{kind}|{x.get('n')}|{x.get('v')}"
            for x in self._read(FILE.format(day)):
                try:
                    coin, t, kind = sys.intern(x["coin"]), int(x["t"]), x["k"]
                except (KeyError, TypeError, ValueError):
                    continue
                self.coins.add(coin)
                if t < horizon:
                    continue
                if kind == "late":
                    self.late.add((coin, t))
                elif kind == "flow":
                    self.flows.setdefault(coin, {})[t] = f"{x.get('n')}|{x.get('v')}|{x.get('buy')}|{x.get('sell')}"

    def verified(self, coin: str, t: int) -> "tuple | None":
        """`(delta $, volume $, volume in base units)` of the hour, or None: a hole."""
        f, k = self.flows.get(coin, {}).get(t), self.candles.get(coin, {}).get(t)
        if f is None or k is None or (coin, t) in self.late:
            return None
        n, v, buy, sell = f.split("|")
        n, v, buy, sell = _count(n), _dec(v), _dec(buy), _dec(sell)
        if n is None or None in (v, buy, sell):
            return None
        kind, kn, kv = k.split("|")
        if kind == "none":
            ok = n == 0
        else:
            ok = kind in ("c", "late") and _count(kn) == n and _dec(kv) == v
        return (buy - sell, buy + sell, v) if ok else None

    def rows(self, coin: str, interval: str, start_ms: int, end_ms: int) -> dict:
        """{hour's opening: (delta $, volume $, volume in base units)} of the verified hours closed by `end_ms` — the
        facts pass's `perps_rows`; `cd.Unavailable` when the collector never wrote this market's flow."""
        if interval != "1h":
            raise cd.Unavailable(f"Hyperliquid's flow is hourly, not {interval}")
        self.load(start_ms, end_ms)
        if coin not in self.coins:
            raise cd.Unavailable("Hyperliquid's trades not collected for this market")
        out = {}
        for t in range(max(start_ms, self.horizon) // STEP * STEP, end_ms - STEP + 1, STEP):
            got = self.verified(coin, t)
            if got is not None:
                out[t] = got
        return out


def reader(root):
    """ONE READER A PASS (its files read once, then only what was added): the facts pass's `perps_rows`."""
    return Flow(root).rows
