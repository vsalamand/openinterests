"""THE FOLLOW SERVICE — Momentum Breakout Swing, mandate §3bis.

One long-running loop that follows every ACTIVE fiche on Hyperliquid's
`activeAssetCtx` WebSocket feed, through the pure `follow.Leg`:

- it subscribes to each followed instrument once, on one connection, and
  pings every 5 seconds; a connection silent for 15 seconds, or broken, is
  a drop — every followed leg records it, then it reconnects;
- every message is appended to the plan's raw stream (`Store.append_stream`,
  rolling) and to a per-minute summary (lowest and highest mark, count,
  longest silence); a restart REPLAYS the stream, so the state after it is
  the state before it — the restart's own silence is an interruption;
- closed 4-hour candles are read (paced, REST) when a boundary passes or a
  leg waits for one; funding rates (`fundingHistory`) when a leg exits, then
  hourly while a result stays provisional for want of a rate;
- fiches are written through `Store.update`, which re-reads the fiche under
  its lock and changes only the follow's fields, so the admin and the
  decision flow can write the same fiche at the same time;
- a taken trade is followed from its confirmed declaration, replayed from
  the stream since the declared instant.

It sends nothing and places nothing. `follow.new_events(before, after)`
gives the +2 R and end events a notifier will read in step 4.
"""
from __future__ import annotations

import gzip
import json
import time
from pathlib import Path

from openinterests.market.hl_info import Unavailable, post_json

from openinterests.market import candles as cd
from openinterests.ideas import follow
from openinterests.orders import record
from openinterests.market import ws

PING_S, SILENT_S = 5, 15
#: The heartbeat the scan reads before issuing any plan (`record.follow_running`):
#: written every 2 s; "connected" means messages (prices or pongs) within 10 s.
HEARTBEAT_S, FLOWING_S = 2, 10
#: A new plan is picked up within 2 s: its entry is its first observation, so the
#: time between the entry and the follow's first message counts as a silence.
FLUSH_MS, RELOAD_MS, CANDLE_POLL_MS = 10_000, 2_000, 30_000
HOUR_MS, FOUR_HOURS_MS, DAY_MS = follow.HOUR_MS, follow.FOUR_HOURS_MS, record.DAY_MS
CANDLE_HISTORY = 60
PROVISIONAL_WATCH_MS = record.STREAM_KEPT_MS


def _day(t_ms: int) -> str:
    return record.iso(t_ms)[:10]


def _labelled(t, leg, events) -> list:
    """A taken trade's events say so; the plan's reference events stay as they are."""
    if leg is t.ref:
        return list(events)
    return [dict(e, detail=f"taken trade: {e['detail']}") for e in events]


class Tracked:
    """One fiche and its legs, in memory."""

    def __init__(self, fiche: dict):
        self.plan_id, self.coin = fiche["plan_id"], fiche["instrument"]
        self.fiche = fiche
        #: RULES v3: the conditional entry; the reference leg starts at its
        #: trigger. Rules v2: the reference leg starts at the plan's entry.
        self.entry = follow.conditional_entry(fiche)
        self.ref = None if self.entry is not None else follow.reference_leg(fiche)
        self.start_ms = record.ms(fiche["entry"]["at"])
        self.trade = follow.trade_leg(fiche)
        self.declared_at = None if self.trade is None else fiche["execution"]["declared"]["at"]
        self.sales = len(fiche["execution"].get("sales", []))
        self.events = []                        # not yet written to the fiche
        self.rows = []                          # raw stream rows not yet appended
        self.minute = None                      # the minute being summarised
        self.minutes = []                       # finished minute summaries not yet written
        self.last_t = None
        self.changed = True
        self.written_ms = 0
        #: NOT YET WRITTEN AS FOLLOWED: its first observation is written at
        #: once, so that the notifier can send the plan on its next run.
        self.announced = fiche["follow"]["observations"] >= 1
        #: THE CONNECTION DROPPED since the last observation (rule 1's gap)
        self.dropped = False

    def legs(self):
        return [leg for leg in (self.ref, self.trade) if leg is not None]

    def feed(self, t_ms, mark, oracle, candles) -> list:
        """One observation, in order: the conditional entry first (its trigger
        creates the reference leg, whose entry is this mark), then the legs."""
        events = []
        triggered_now = False
        if self.entry is not None:
            events += self.entry.observe(t_ms, mark)
            if self.ref is None and self.entry.triggered is not None:
                at, price = self.entry.triggered
                self.ref = follow.reference_leg_at(self.fiche, at, price)
                triggered_now = True
        for leg in self.legs():
            if leg is self.ref and triggered_now:
                continue                                 # the trigger is its entry
            events += _labelled(self, leg, leg.observe(t_ms, mark, oracle, candles))
        return events

    def done(self) -> bool:
        if self.ref is None:
            return (self.entry is not None and self.entry.state in follow.ConditionalEntry.CLOSED
                    and (self.trade is None or self.trade.exit is not None))
        return self._done()

    def _done(self) -> bool:
        return all(leg.exit is not None for leg in self.legs())


MINUTE_MS = 60_000


def replay_rows(leg, rows: list, candles: dict) -> list:
    """A stream's rows fed to a leg in order: the drops, the evidence of a gap (rule 1),
    the observations — the same judgment as when they were received."""
    events = []
    for r in rows:
        if r.get("drop"):
            leg.drop(r["t"])
        elif r.get("gap"):
            leg.evidence(r["gap"][0], r["gap"][1], low=r["low"], high=r["high"])
        else:
            events += leg.observe(r["t"], r["m"], r["o"], candles)
    return events


class FollowService:
    def __init__(self, root, *, connect=ws.connect, post=post_json, clock=time.time,
                 pacer=None, sleep=time.sleep):
        self.store = record.Store(root)
        self.connect, self.post, self.clock = connect, post, clock
        self._gaps = {}                          # (coin, from, to) → the evidence read once
        #: THE VPS'S ONE READ BUDGET, shared with the scans, the detection and
        #: the captures (`candles.SharedPacer`).
        self.pacer = pacer or cd.pacer_for(root, "follow", clock=clock, sleep=sleep)
        self.tracked = {}                       # plan_id → Tracked
        self.candles = {}                       # coin → {opening: candle}
        self.rates = {}                         # coin → {hour: rate}
        self.watch = {}                         # provisional plan_id → Tracked
        self.marks = {}                         # coin → (latest mark, at_ms)
        self.last_flush = self.last_reload = self.last_candles = self.last_prune = 0
        self.last_funding = {}
        self.conn = None
        self.subscribed = set()
        self.seen = {}                          # fiche path → modification time

    def now_ms(self) -> int:
        return int(self.clock() * 1000)

    # -- reads (REST, paced) -------------------------------------------------------------

    def read_candles(self, coin: str, now_ms: int) -> None:
        start = now_ms - CANDLE_HISTORY * FOUR_HOURS_MS
        try:
            rows = cd.read(coin, "4h", start, now_ms, post=self.post, pacer=self.pacer)
        except Unavailable:
            return
        known = self.candles.setdefault(coin, {})
        for k in rows:
            known[k["t"]] = {f: k[f] for f in "ohlc"}

    def read_rates(self, coin: str, since_ms: int) -> None:
        # fundingHistory weighs 20 plus 1 per 20 rows, one row an hour.
        hours = max(0, (self.now_ms() - since_ms) // HOUR_MS + 1)
        self.pacer.spend(cd.BASE_WEIGHT + -(-hours // 20))
        try:
            rows = self.post({"type": "fundingHistory", "coin": coin, "startTime": since_ms})
        except Exception:                                # noqa: BLE001
            return
        if not isinstance(rows, list):
            return
        known = self.rates.setdefault(coin, {})
        for r in rows:
            try:
                if r.get("coin") != coin:
                    continue
                hour = int(r["time"]) // HOUR_MS * HOUR_MS
                known[hour] = follow.D(str(r["fundingRate"]))
            except (KeyError, TypeError, ValueError, ArithmeticError):
                continue

    # -- fiches ----------------------------------------------------------------------------

    def _stream(self, plan_id: str, since_ms: int) -> list:
        folder = self.store.follow_dir(plan_id)
        rows = []
        for path in sorted(folder.glob("stream-*.jsonl.gz")):
            with gzip.open(path, "rt") as f:
                rows += [json.loads(line) for line in f if line.strip()]
        return [r for r in rows if r["t"] >= since_ms]

    def _replay(self, leg: follow.Leg, coin: str, rows: list) -> list:
        return replay_rows(leg, rows, self.candles.get(coin, {}))

    def _changed_fiches(self) -> list:
        """The fiches written since the last look (by any writer), read once each."""
        folder = self.store.root / "plans"
        out = []
        for path in sorted(folder.glob("*.json")) if folder.exists() else []:
            stamp = path.stat().st_mtime_ns
            if self.seen.get(path.name) != stamp:
                self.seen[path.name] = stamp
                try:
                    out.append(json.loads(path.read_text()))
                except ValueError:
                    self.seen.pop(path.name, None)       # being written: next look
        return out

    def _track(self, fiche: dict, now_ms: int, *, fresh_trade: bool = False) -> Tracked:
        t = Tracked(fiche)
        if t.coin not in self.candles:
            self.read_candles(t.coin, now_ms)
        rows = self._stream(t.plan_id, t.start_ms)
        # Replayed events were written before the restart: they are not added twice.
        if t.entry is not None:
            #: THE ENTRY AND THE REFERENCE REBUILT FROM THE STREAM; the trade
            #: is replayed apart, below.
            trade, t.trade = t.trade, None
            for r in rows:
                if r.get("drop"):
                    for leg in t.legs():
                        leg.drop(r["t"])
                elif r.get("gap"):
                    for leg in t.legs():
                        leg.evidence(r["gap"][0], r["gap"][1], low=r["low"], high=r["high"])
                else:
                    t.feed(r["t"], follow.D(r["m"]), follow.D(r["o"]),
                           self.candles.get(t.coin, {}))
            t.trade = trade
        else:
            self._replay(t.ref, t.coin, rows)
        if t.trade is not None:
            events = self._replay(t.trade, t.coin,
                                  [r for r in rows if r["t"] >= t.trade.entry_ms])
            if fresh_trade:                              # a declaration just confirmed
                t.events += _labelled(t, t.trade, events)
        t.last_t = rows[-1]["t"] if rows else None
        return t

    def reload(self, now_ms: int) -> None:
        """Pick up new active fiches, newly confirmed declarations, and closed
        results still provisional for want of a funding rate."""
        for fiche in self._changed_fiches():
            pid, res = fiche["plan_id"], fiche["result"]
            if fiche["status"] == "active":
                tracked = self.tracked.get(pid)
                ex = fiche["execution"]
                declared_at = ex["declared"]["at"] if ex["state"] == "declared" \
                    and ex["declared"] else None
                if tracked is None:
                    self.tracked[pid] = self._track(fiche, now_ms)
                elif declared_at and (tracked.declared_at != declared_at
                                      or tracked.sales != len(ex.get("sales", []))):
                    self.flush(now_ms, force=True)
                    self.tracked[pid] = self._track(self.store.load(pid), now_ms,
                                                    fresh_trade=True)
                elif not declared_at and tracked.trade is not None:
                    #: A TRADE MOVED TO THE PLAN'S HISTORY for a new attempt
                    #: (2026-10-05): its leg leaves the follow; the plan's stays.
                    tracked.trade, tracked.declared_at, tracked.sales = None, None, 0
            elif (pid not in self.watch and pid not in self.tracked
                    and res["state"] == "provisional" and res["exit"]
                    and now_ms - record.ms(res["exit"]["at"]) < PROVISIONAL_WATCH_MS
                    and all(m.startswith("funding rate") for m in res["missing"])):
                self.watch[pid] = self._track(fiche, now_ms)
        self.last_reload = now_ms

    # -- the feed ----------------------------------------------------------------------------

    def handle(self, message: dict, t_ms: int) -> None:
        if not isinstance(message, dict) or message.get("channel") != "activeAssetCtx":
            return
        data = message.get("data") or {}
        coin, ctx = data.get("coin"), data.get("ctx") or {}
        try:
            mark, oracle = follow.D(str(ctx["markPx"])), follow.D(str(ctx["oraclePx"]))
        except (KeyError, ArithmeticError, ValueError):
            return
        #: THE LATEST MARK PER COIN, for the heartbeat: a plan's card shows it.
        self.marks[coin] = (mark, t_ms)
        for t in self.tracked.values():
            if t.coin != coin:
                continue
            if t.last_t is not None and (t.dropped or t_ms - t.last_t > follow.SILENCE_MS):
                #: A GAP (rule 1): its 1-minute candles, read once, written as evidence
                proof = self._gap_evidence(coin, t.last_t, t_ms)
                if proof is not None:
                    t.rows.append({"t": t_ms, "gap": [t.last_t, t_ms], "low": str(proof[0]),
                                   "high": str(proof[1])})
                    for leg in t.legs():
                        leg.evidence(t.last_t, t_ms, low=proof[0], high=proof[1])
            t.dropped = False
            row = {"t": t_ms, "m": str(mark), "o": str(oracle)}
            t.rows.append(row)
            self._summarise(t, t_ms, mark)
            events = t.feed(t_ms, mark, oracle, self.candles.get(coin, {}))
            if events:
                t.events += events
                t.changed = True
            t.last_t = t_ms
            if not t.announced:
                self._write(t)
                t.written_ms = t_ms
                t.announced = True

    def _gap_evidence(self, coin: str, from_ms: int, to_ms: int) -> "tuple | None":
        """`(lowest low, highest high)` of Hyperliquid's 1-minute candles over the whole
        gap — the minute still open included, its extremes reaching past `to_ms` —, or
        None when any minute is missing or the read fails: the gap then stays unproved."""
        key = (coin, from_ms, to_ms)
        if key in self._gaps:
            return self._gaps[key]
        first = from_ms // MINUTE_MS * MINUTE_MS
        out = None
        try:
            #: NEVER WAITED FOR: a wait here would hold the stream's thread and open the
            #: very gaps it judges. WITHIN THE BACKGROUND'S CEILING (framing 67; Codex
            #: adversarial review of 5f181104: counted, four markets' gaps passed it):
            #: not admitted now, not read — the gap stays unproved, as a read failed
            #: AT ITS WEIGHT, THE GAP'S MINUTES (Codex adversarial review of 80b7ba3e: 21 charged for a two-hour gap's 121)
            admit = getattr(self.pacer, "admit", None)
            if admit is not None:
                if not admit(cd.weight((to_ms - first) // MINUTE_MS + 1)):
                    raise OSError("the background's minute full: the gap's candles not read")
            else:
                getattr(self.pacer, "count", self.pacer.spend)(cd.BASE_WEIGHT + 1)
            rows = self.post({"type": "candleSnapshot", "req": {
                "coin": coin, "interval": "1m", "startTime": first, "endTime": to_ms}})
            seen, low, high = set(), None, None
            for k in rows if isinstance(rows, list) else ():
                if k.get("s") != coin or k.get("i") != "1m" or int(k["t"]) % MINUTE_MS:
                    raise ValueError("not a 1-minute candle of this market")
                seen.add(int(k["t"]))
                lo, hi = follow.D(str(k["l"])), follow.D(str(k["h"]))
                low = lo if low is None else min(low, lo)
                high = hi if high is None else max(high, hi)
            if seen >= set(range(first, to_ms // MINUTE_MS * MINUTE_MS + 1, MINUTE_MS)):
                out = (low, high)
        except Exception:                                # noqa: BLE001
            out = None
        self._gaps = {k: v for k, v in self._gaps.items() if k[2] >= to_ms - 3_600_000}
        self._gaps[key] = out
        return out

    def dropped(self, t_ms: int) -> None:
        for t in self.tracked.values():
            t.dropped = True
            t.rows.append({"t": t_ms, "drop": 1})
            for leg in t.legs():
                leg.drop(t_ms)

    def _summarise(self, t: Tracked, t_ms: int, mark) -> None:
        minute = t_ms // 60_000 * 60_000
        silence = None if t.last_t is None else (t_ms - t.last_t) / 1000
        if t.minute is not None and t.minute["m"] != minute:
            t.minutes.append(t.minute)
            t.minute = None
        if t.minute is None:
            t.minute = {"m": minute, "low": mark, "high": mark, "count": 0, "silence": 0}
        m = t.minute
        m["low"], m["high"] = min(m["low"], mark), max(m["high"], mark)
        m["count"] += 1
        if silence is not None:
            m["silence"] = max(m["silence"], silence)

    # -- periodic work ---------------------------------------------------------------------

    def tick(self, now_ms: int) -> None:
        waiting = {t.coin for t in self.tracked.values() for leg in t.legs()
                   if leg.waiting_for is not None}
        boundary = now_ms // FOUR_HOURS_MS * FOUR_HOURS_MS
        if (waiting or self.last_candles < boundary) and \
                now_ms - self.last_candles >= CANDLE_POLL_MS:
            for coin in {t.coin for t in self.tracked.values()}:
                self.read_candles(coin, now_ms)
            self.last_candles = now_ms
            for t in self.tracked.values():
                for leg in t.legs():
                    if leg.waiting_for is not None:
                        events = leg.resume(self.candles.get(t.coin, {}))
                        t.events += _labelled(t, leg, events)
                        t.changed = True
        for t in self.tracked.values():
            #: WHILE A POSITION RUNS, its funding so far: the rates read hourly.
            first = t.ref or t.trade
            if first is not None and not t.done() \
                    and now_ms - self.last_funding.get(t.plan_id, 0) >= HOUR_MS:
                self.read_rates(t.coin, first.entry_ms - HOUR_MS)
                self.last_funding[t.plan_id] = now_ms
                t.changed = True
        for t in list(self.tracked.values()) + list(self.watch.values()):
            if t.done() and (t.ref or t.trade) is not None:
                last = self.last_funding.get(t.plan_id, 0)
                if now_ms - last >= HOUR_MS or last == 0:
                    self.read_rates(t.coin, (t.ref or t.trade).entry_ms - HOUR_MS)
                    self.last_funding[t.plan_id] = now_ms
                    t.changed = True
        if now_ms - self.last_reload >= RELOAD_MS:
            self.reload(now_ms)
        if now_ms - self.last_flush >= FLUSH_MS:
            self.flush(now_ms)

    def _write(self, t: Tracked) -> dict:
        rates = self.rates.get(t.coin, {})
        events = t.events

        def change(fiche):
            #: A TRADE MOVED TO THE PLAN'S HISTORY since the last reload is never
            #: written back over the new attempt.
            ex = fiche["execution"]
            now = ex["declared"]["at"] if ex["state"] == "declared" and ex["declared"] else None
            trade = t.trade if t.trade is None or now == t.declared_at else None
            return follow.apply(fiche, t.ref, trade, rates, events, t.entry)
        fiche = self.store.update(t.plan_id, change)
        t.events = []
        t.changed = False
        return fiche

    def flush(self, now_ms: int, *, force: bool = False) -> None:
        for pid, t in list(self.tracked.items()):
            by_day = {}
            for row in t.rows:
                by_day.setdefault(_day(row["t"]), []).append(row)
            for day, rows in by_day.items():
                self.store.append_stream(pid, rows, day=day)
            t.rows = []
            if t.minutes:
                folder = self.store.follow_dir(pid)
                folder.mkdir(parents=True, exist_ok=True)
                with open(folder / "minutes.jsonl", "a") as f:
                    for m in t.minutes:
                        f.write(json.dumps({"minute": record.iso(m["m"]), "low": str(m["low"]),
                                            "high": str(m["high"]), "count": m["count"],
                                            "longest_silence_s": m["silence"]}) + "\n")
                t.minutes = []
            if t.changed or force or now_ms - t.written_ms >= 60_000:
                fiche = self._write(t)
                t.written_ms = now_ms
                if fiche["status"] == "closed":
                    del self.tracked[pid]
                    if fiche["result"]["state"] == "provisional":
                        self.watch[pid] = t
        for pid, t in list(self.watch.items()):
            if t.changed:
                fiche = self._write(t)
                if fiche["result"]["state"] != "provisional":
                    del self.watch[pid]
        if now_ms - self.last_prune >= HOUR_MS:
            self.store.prune_follow(now_ms=now_ms)
            self.last_prune = now_ms
        self.last_flush = now_ms

    # -- the loop ------------------------------------------------------------------------------

    def _sync_subscriptions(self) -> None:
        wanted = {t.coin for t in self.tracked.values()}
        for coin in sorted(wanted - self.subscribed):
            self.conn.subscribe(coin)
        for coin in sorted(self.subscribed - wanted):
            self.conn.unsubscribe(coin)
        self.subscribed = wanted

    def heartbeat(self, *, connected: bool) -> None:
        followed = {t.coin for t in self.tracked.values() if t.coin in self.subscribed}
        record.write_heartbeat(self.store.root, at_ms=self.now_ms(), connected=connected,
                               followed=sum(1 for t in self.tracked.values()
                                           if t.coin in self.subscribed),
                               marks={c: m for c, m in self.marks.items() if c in followed})
        self.last_heartbeat = self.clock()

    def run(self, *, stop=lambda: False) -> None:
        self.reload(self.now_ms())
        last_message = last_ping = self.clock()
        self.last_heartbeat = 0.0
        while not stop():
            if self.conn is None:
                try:
                    self.conn = self.connect()
                except ws.Dropped:
                    self.conn = None
                    self.tick(self.now_ms())
                    self.heartbeat(connected=False)
                    if self.clock is time.time:
                        time.sleep(1)
                    continue
                self.subscribed = set()
                last_message = last_ping = self.clock()
            try:
                self._sync_subscriptions()
                if self.clock() - last_ping >= PING_S:
                    self.conn.ping()
                    last_ping = self.clock()
                message = self.conn.recv(1.0)
                if message is not None:
                    last_message = self.clock()
                    self.handle(message, self.now_ms())
                elif self.clock() - last_message > SILENT_S:
                    # Pongs answer the 5-second pings even when nothing is followed.
                    raise ws.Dropped("silent")
            except ws.Dropped:
                self.dropped(self.now_ms())
                if self.conn is not None:
                    self.conn.close()
                self.conn = None
                self.heartbeat(connected=False)
            self.tick(self.now_ms())
            if self.clock() - self.last_heartbeat >= HEARTBEAT_S:
                self.heartbeat(connected=self.conn is not None
                               and self.clock() - last_message <= FLOWING_S)
        self.flush(self.now_ms(), force=True)
        self.heartbeat(connected=False)
