#!/usr/bin/env python3
"""THE HYPERLIQUID FLOW DAEMON — WebSocket, WAL, and a loud death.

Architecture arbitrated by the comex on 2026-08-13, with a CTO seat
added for the round because the first one had no engineer on it.

WHY A DAEMON AND NOT THE CRON I BUILT FIRST
-------------------------------------------
The REST poller was a workaround for a missing library, and it was
fragile in a way that matters: a 280s loop inside a 300s window leaves
~20-25 seconds blind EVERY five minutes, always at the same clock
phase. That is not noise you average out, it is systematic loss
correlated with time. `recentTrades` is also hard-capped at ten trades —
about one second of BTC tape, which prints 1444 per candle — so the
poller could never have been a census.

The documented path is the WebSocket `trades` subscription, and it gives
every trade.

THE DEATH IS LOUD, AND THAT IS THE POINT
----------------------------------------
The first round recommended `Restart=always`. The reference
(tradingstrategy-ai/trade-executor) is built against exactly that: its
`die()` shuts the scheduler down and re-raises as
`LiveSchedulingTaskFailed`, so a dead task is NOISY. Restarting silently
and for ever is the failure this project pays for most.

Both voices converged on the systemd translation: restart on a transient
failure, stop and shout on a persistent one — `Restart=on-failure` with
`StartLimitBurst`, so a crash-loop leaves the service DEAD AND VISIBLE
instead of spinning under a green health check.

WHAT THE CTO SEAT FOUND THAT NOBODY ELSE DID
---------------------------------------------
Two ways this dies in silence on a 961 MB box, both guarded here:

  - the OOM killer, on a volume spike. Buffers are BOUNDED per
    instrument, and an overflow drops the OLDEST raw trades while
    recording the loss as a gap, because a dropped trade we know about
    is a measurement and a dead process is not.
  - the disk, filled by an unbounded WAL. BTC alone prints ~415k trades
    a day, so the WAL rotates on a TTL and the buckets are pruned.

A THIRD, from the Risk seat: nothing tested retrograde ids or clock
skew. `hlflow.validate` and `assert_monotonic` do now, and the store
refuses the write rather than accepting a bucket nobody can trust.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday import hlflow                  # noqa: E402
from openinterests.intraday import instruments             # noqa: E402

WS_URL = "wss://api.hyperliquid.xyz/ws"

#: Raw trades kept per instrument before the oldest are dropped. At
#: BTC's ~5 trades/second this is about twenty minutes of tape — four
#: buckets of headroom — and it is BOUNDED because the alternative is
#: the OOM killer, which takes the whole daemon and says nothing.
MAX_BUFFERED_TRADES = 6000

#: Raw-trade WAL retention. The buckets are the product; the WAL exists
#: so a bucket can be RECOMPUTED, which stops mattering once it has
#: been. Two days is enough to survive a weekend of not looking.
WAL_TTL_S = 48 * 3600

#: Bucket retention. `detect22` reads 45 days of candles but only ever
#: needs the split for the day it scans; keeping a fortnight is
#: generous and bounded.
BUCKET_TTL_S = 14 * 86400

#: Reconnect backoff, seconds. Capped: an outage that lasts an hour must
#: not become an outage that lasts a day because the delay ran away.
BACKOFF_S = (1, 2, 5, 10, 30, 60)

#: How often the buffer is journalled while the socket is HEALTHY.
#:
#: THE FIRST VERSION FLUSHED ONLY ON A DISCONNECT, and that was the
#: defect (found in production, 2026-08-13, twelve minutes after the
#: daemon started): a connection that never drops is the GOOD case, and
#: in the good case nothing was ever written. Trades accumulated in
#: memory until `MAX_BUFFERED_TRADES` and then the oldest were dropped —
#: about twenty minutes of BTC tape before silent, permanent loss, with
#: `systemctl status` saying `active (running)` throughout.
#:
#: The lesson is the project's own: an error path that is the ONLY path
#: to durability makes correct operation the losing case. Half a minute
#: bounds what a `kill -9` can take.
FLUSH_EVERY_S = 30


def wal_path(coin: str) -> Path:
    return REPO / "data" / f"hlwal_{coin.replace(':', '-')}.jsonl"


def bucket_path(coin: str) -> Path:
    return REPO / "data" / f"hlflow_5m_{coin.replace(':', '-')}.jsonl"


def flushed_path(coin: str) -> Path:
    """Le MARQUEUR DE DURABILITÉ d'un book : l'instant jusqu'auquel tout
    ce que le daemon a reçu est sur le disque."""
    return REPO / "data" / f"hlflushed_{coin.replace(':', '-')}.json"


def read_flushed(coin: str) -> int:
    """L'instant garanti durable, ou 0 — et 0 ferme la porte plutôt que
    de l'ouvrir : sans marqueur, aucun bucket n'est déclaré complet."""
    p = flushed_path(coin)
    if not p.exists():
        return 0
    try:
        return int(json.loads(p.read_text(encoding="utf-8")).get("through") or 0)
    except (ValueError, OSError, TypeError):
        return 0


def write_flushed(coin: str, through: int) -> None:
    """LE CONTRAT QUE LE SIÈGE A EXIGÉ, à la place d'une marge de 30 s.

    Le daemon ÉCRIT, l'agrégateur LIT, et rien ne les synchronisait :
    `aggregate` déclarait un bucket clos à l'instant où sa fenêtre se
    terminait, alors que le WAL n'est vidé que toutes les 30 secondes et
    que l'agrégateur est un processus séparé qui ne voit que le FICHIER.
    Chaque bucket était donc figé sur ce que le fichier contenait au
    passage — couverture médiane mesurée 0,601 sur 708 buckets, avec des
    valeurs jusqu'à 0,003.

    « Remplacer la marge temporelle par un marqueur explicite écrit par
    le daemon après chaque flush » (siège comex, 2026-08-15) : une marge
    fixe est un pansement sur une absence de contrat, et elle ment dès
    qu'un fsync traîne ou qu'une reconnexion décale le vidage.

    Écrit APRÈS le fsync du WAL, jamais avant — l'ordre est le contrat.
    """
    import tempfile
    p = flushed_path(coin)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(mode="wt", delete=False,
                                      dir=str(p.parent), encoding="utf-8")
    with tmp as out:
        json.dump({"through": int(through)}, out, sort_keys=True)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp.name, p)


def health_path() -> Path:
    return REPO / "data" / "hlflow_health.json"


#: The live collectors, so the SIGTERM handler can flush what the loop
#: is holding. A module-level handle rather than a closure because the
#: signal arrives from outside the loop entirely.
_LIVE: dict = {}


class Collector:
    """One instrument's live state: buffer, watermark, gaps."""

    def __init__(self, coin: str):
        self.coin = coin
        self.trades: list = []
        self.seen_tids: set = set()
        self.dropped = 0
        self.last_tid = None

    def add(self, trade: dict) -> bool:
        tid = trade.get("tid")
        if tid is None or tid in self.seen_tids:
            return False
        self.seen_tids.add(tid)
        self.trades.append(trade)
        self.last_tid = tid
        # BOUNDED. Dropping the oldest is a measured loss; being killed
        # by the OOM reaper is an unmeasured one.
        if len(self.trades) > MAX_BUFFERED_TRADES:
            overflow = len(self.trades) - MAX_BUFFERED_TRADES
            for t in self.trades[:overflow]:
                self.seen_tids.discard(t.get("tid"))
            self.trades = self.trades[overflow:]
            self.dropped += overflow
        return True


def subscribe_frames(coins: list) -> list:
    return [json.dumps({"method": "subscribe",
                        "subscription": {"type": "trades", "coin": c}})
            for c in coins]


def parse_frame(raw: str) -> list:
    """Trades out of one WebSocket frame, or an empty list.

    A frame that is not a trade update — a subscription ack, a pong —
    is not an error and must not be logged as one, or the journal fills
    with noise nobody reads and a real error hides in it.
    """
    try:
        msg = json.loads(raw)
    except ValueError:
        return []
    if msg.get("channel") != "trades":
        return []
    data = msg.get("data")
    return data if isinstance(data, list) else []


def flush_wal(col: Collector) -> int:
    """Append the buffered trades to the WAL and clear the buffer.

    The WAL is a JOURNAL — appended, never rewritten — while the buckets
    are STATE, replaced atomically. Fable's condition for a 5/5 was
    exactly this: no received trade is lost, and every bucket stays
    recomputable from the raw record rather than being an assertion.
    """
    if not col.trades:
        return 0
    path = wal_path(col.coin)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for t in col.trades:
            fh.write(json.dumps(t, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    n = len(col.trades)
    col.trades = []
    return n


def aggregate(coin: str, now_ts: int, venue_counts: dict) -> int:
    """Fold the WAL into CLOSED buckets and store them. Rows written.

    Reads the WAL rather than in-memory state on purpose: a bucket is
    then reproducible by anyone with the same file, which is what makes
    the aggregation auditable instead of merely asserted.
    """
    rows = []
    path = wal_path(coin)
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    folded = hlflow.fold(rows)
    store = hlflow.FlowStore(bucket_path(coin))
    # UN BUCKET EST CLOS QUAND SA FIN EST DURABLE, PAS QUAND ELLE EST
    # PASSÉE. `now_ts` ne dit rien de ce qui est sur le disque : il
    # déclarait complet un bucket dont les dernières secondes vivaient
    # encore dans la mémoire du daemon. Le marqueur, lui, est écrit
    # APRÈS le fsync du WAL — c'est le seul instant dont on puisse dire
    # « tout ce qui précède est là ».
    durable = min(now_ts, read_flushed(coin))
    ready = [hlflow.row_for(w, r, venue_counts.get(w))
             for w, r in sorted(folded.items())
             if w + hlflow.SPAN <= durable]
    return store.append(ready) if ready else 0


def write_health(state: dict) -> None:
    """The daemon's own vital signs, atomically.

    Read by `health_check` and by the scan's staleness refusal. It
    carries `disconnects` and `dropped` because a collector that hides
    what it lost is reporting a confidence it has not earned.
    """
    import tempfile
    path = health_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(mode="wt", delete=False,
                                      dir=str(path.parent), encoding="utf-8")
    with tmp as out:
        json.dump(state, out, sort_keys=True)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp.name, path)


async def run(coins: list, connect, now_fn=None, stop_after: "int | None" = None,
              out=print) -> dict:
    """The loop. `connect` is injected so the whole thing is testable
    without a network — the seam every fetcher in this repo carries."""
    now_fn = now_fn or (lambda: int(time.time()))
    cols = {c: Collector(c) for c in coins}
    _LIVE.clear()
    _LIVE.update(cols)                 # so SIGTERM can flush what we hold
    started, attempt = now_fn(), 0
    disconnects, frames = 0, 0
    last_flush = started

    def _vitals(now):
        return {"frames": frames, "disconnects": disconnects,
                "dropped": {c: col.dropped for c, col in cols.items()},
                "buffered": {c: len(col.trades) for c, col in cols.items()},
                "uptime_s": now - started, "at": now}

    while True:
        try:
            async with connect(WS_URL) as ws:
                for frame in subscribe_frames(coins):
                    await ws.send(frame)
                attempt = 0
                # SIGN THE START, before any frame arrives. Without this
                # the health file only appears once the tape moves, so a
                # legitimately silent market (a weekend, a closed RWA
                # session) is indistinguishable from a daemon that never
                # connected — and a deploy check cannot tell them apart.
                write_health({**_vitals(now_fn()), "subscribed": len(coins)})
                async for raw in ws:
                    frames += 1
                    for trade in parse_frame(raw):
                        col = cols.get(trade.get("coin"))
                        if col:
                            col.add(trade)
                    # DURABILITY ON THE HAPPY PATH. Also the only place
                    # the health file is written while the daemon LIVES:
                    # vitals that appear only at death are vitals nobody
                    # can act on.
                    now = now_fn()
                    if now - last_flush >= FLUSH_EVERY_S:
                        for col in cols.values():
                            flush_wal(col)
                            # APRÈS le fsync, jamais avant : l'ordre EST
                            # le contrat. Écrire le marqueur d'abord
                            # promettrait une durabilité que le disque
                            # n'a pas encore.
                            write_flushed(col.coin, now)
                        write_health(_vitals(now))
                        last_flush = now
                    if stop_after and frames >= stop_after:
                        raise StopAsyncIteration
        except StopAsyncIteration:
            break
        except Exception as e:            # noqa: BLE001 — reconnect, loudly
            disconnects += 1
            out(f"hlflow: disconnected ({type(e).__name__}: {e})")
            _dc = now_fn()
            for col in cols.values():
                flush_wal(col)
                write_flushed(col.coin, _dc)
            delay = BACKOFF_S[min(attempt, len(BACKOFF_S) - 1)]
            attempt += 1
            await asyncio.sleep(delay)
            continue
    written = {}
    _end = now_fn()
    for c, col in cols.items():
        written[c] = flush_wal(col)
        write_flushed(c, _end)
    return {"frames": frames, "disconnects": disconnects,
            "wal_written": written,
            "dropped": {c: col.dropped for c, col in cols.items()},
            "uptime_s": now_fn() - started}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--once", action="store_true",
                    help="aggregate the WAL into buckets and exit")
    args = ap.parse_args(argv)
    coins = [n for n, v in instruments.VENUE_OF.items() if v == "hyperliquid"]
    if args.once:
        from openinterests.data.adapters.hyperliquid import HL
        from openinterests.data.http import post_json
        now = int(time.time())
        total = 0
        for coin in coins:
            counts = {}
            try:
                for c in post_json(HL, {
                        "type": "candleSnapshot",
                        "req": {"coin": coin, "interval": "5m",
                                "startTime": (now - 7200) * 1000,
                                "endTime": now * 1000}}) or []:
                    counts[int(c["t"]) // 1000] = int(c.get("n") or 0)
            except Exception as e:        # noqa: BLE001
                print(f"{coin}: venue counts unavailable ({type(e).__name__})")
            total += aggregate(coin, now, counts)
            hlflow.FlowStore(bucket_path(coin)).prune(now - BUCKET_TTL_S)
        print(f"hlflow aggregate: {total} bucket(s)")
        return 0

    try:
        import websockets
    except ImportError:
        # LOUD, and non-zero: a daemon that exits 0 without collecting
        # anything is the silent death this design exists to prevent.
        print("hlflow: the `websockets` package is missing — the daemon "
              "cannot run. Install it in the venv.", file=sys.stderr)
        return 1

    # SIGTERM ARRIVES ONCE A DAY, BY DESIGN: run-daily restarts this unit
    # after it hard-resets the tree, because nothing else would ever give
    # the daemon a fix. The first version set a flag that nothing read —
    # dead code wearing the shape of a guarantee — so a restart dropped
    # whatever sat in the buffer. Flush, then leave.
    def _stop(*_a):
        _now = int(time.time())
        for col in _LIVE.values():
            flush_wal(col)
            # LE REDÉMARRAGE QUOTIDIEN EST LE CAS LE PLUS DANGEREUX POUR
            # LE MARQUEUR : sans cette ligne, le bucket en cours au
            # moment du SIGTERM resterait à jamais sous l'ancien
            # marqueur, donc jamais agrégé — un trou permanent créé par
            # le déploiement lui-même.
            write_flushed(col.coin, _now)
        write_health({"at": _now, "stopped": "SIGTERM",
                      "dropped": {c: col.dropped for c, col in _LIVE.items()}})
        # os._exit, NOT sys.exit. sys.exit raises SystemExit, and inside
        # a running asyncio loop that exception has to unwind through
        # the event loop and an open WebSocket before the process dies —
        # which it did not: the first deploy watched `systemctl --user
        # restart` time out after 20 seconds with the unit stuck in
        # `deactivating`, and systemd would have SIGKILLed it 70 seconds
        # later, taking the buffer with it.
        #
        # The buffer is already flushed and fsynced two lines up, so
        # there is nothing left to unwind for. Die now, deterministically.
        # 143 = terminated by SIGTERM, the exit systemd expects for a stop
        # it asked for; `Restart=on-failure` does not count it.
        sys.stdout.flush()
        os._exit(143)
    signal.signal(signal.SIGTERM, _stop)

    result = asyncio.run(run(coins, websockets.connect))
    write_health({**result, "at": int(time.time())})
    print("hlflow " + json.dumps(result, sort_keys=True))
    # A daemon that returns is a daemon that stopped. Non-zero so
    # systemd counts it against StartLimitBurst and the service goes
    # DEAD AND VISIBLE rather than spinning.
    return 1


if __name__ == "__main__":
    sys.exit(main())
