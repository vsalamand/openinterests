#!/usr/bin/env python3
"""THE HYPERLIQUID TAKER-FLOW COLLECTOR.

Vincent, 2026-08-13: *« Oui lance l'agrégateur de flux HL »*. Six of the
lab's thirteen instruments live on Hyperliquid, whose candles carry no
buy/sell split, so five of the eight families cannot run on them. This
recovers the split from `recentTrades`, one poll at a time.

WHAT THE MEASUREMENT FORCED, AND WHAT IT KILLED
-----------------------------------------------
I quoted "about a day, a cron" on the assumption of a historical REST
endpoint. Measured on the box:

  - `recentTrades` is HARD-CAPPED at ten trades. `n=500`, `limit=500`
    and `startTime` all return the same ten, covering about ONE SECOND
    of tape. No parameter widens it.
  - no WebSocket library exists in the venv (websocket, websockets,
    aiohttp all absent).
  - and the trade counts are an order of magnitude above my estimate:
    BTC prints a MEDIAN of 1444 trades per 5m candle, not 145.

So a five-minute cron was never viable — it would have captured under
1% of the tape while looking like it worked. That is the finding, and
it killed the estimate I gave.

WHAT IT OPENED
--------------
Ten trades cover one second at BTC's rate — but Hyperliquid's rates
differ by two orders of magnitude across our six instruments:

    BTC 1444/5m   HYPE 970   SILVER 340   XYZ100 297
    BRENTOIL 286  SP500 225  GOLD 137

At GOLD's 0.46 trades/second, ten trades cover ~22 seconds, so a bucket
needs ~14 polls. Across the five RWA that is roughly 120 polls per
five-minute bucket — under half a request per second, entirely
reasonable. **The instruments added today are the quiet ones**, which is
exactly where REST polling can reach high coverage. BTC and HYPE are the
hard ones, and they may never clear the bar.

Which is why nothing here assumes: `hlflow.MIN_COVERAGE` decides per
BUCKET, from the venue's own trade count, and an instrument that cannot
be covered simply keeps no split rather than gaining a fabricated one.

A PERSISTENT PROCESS, RESTARTED BY CRON
---------------------------------------
Polling every few seconds is not a cron's job, but a supervised daemon
is more machinery than this needs. So: a BOUNDED loop, fired every five
minutes under flock. If it dies, the next fire restarts it; if it hangs,
flock keeps the next one from piling on. The same shape `run-scan.sh`
already uses, for the same reason.

No backfill exists — trades are not served historically. Collection
starts when this starts, which is the shadow-cohort argument applied to
flow: every day of delay is a day lost on six instruments, for good.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.intraday import hlflow                  # noqa: E402
from openinterests.intraday import instruments             # noqa: E402

#: Seconds between polls of one instrument. Chosen from the measured
#: rates: at SILVER's ~1.1 trades/second, ten trades cover ~9s, so 5s
#: leaves margin for a burst without hammering the venue.
POLL_S = 5.0

#: How long one fired run lives. Slightly under the cron period so the
#: next fire finds the lock free rather than skipping.
RUN_S = 280


def _coins() -> list:
    """The Hyperliquid instruments the lab scans. Read from the shared
    declaration, never re-listed here — a second list is the twin that
    drifts the day an instrument is added."""
    return [name for name, venue in instruments.VENUE_OF.items()
            if venue == "hyperliquid"]


def path_for(coin: str) -> Path:
    return REPO / "data" / f"hlflow_5m_{coin.replace(':', '-')}.jsonl"


def _venue_trades(coin: str, poster, now: int) -> dict:
    """`{bucket_ts: n}` from the venue's OWN candles — the denominator
    of coverage. Fetched from the same API that serves the trades, so a
    bucket is compared against the venue's count and not against ours."""
    from openinterests.data.adapters.hyperliquid import HL
    try:
        rows = poster(HL, {"type": "candleSnapshot",
                           "req": {"coin": coin, "interval": "5m",
                                   "startTime": (now - 3600) * 1000,
                                   "endTime": now * 1000}})
    except Exception:                       # noqa: BLE001 — never blocks
        return {}
    out = {}
    for c in rows or []:
        try:
            out[int(c["t"]) // 1000] = int(c.get("n") or 0)
        except (TypeError, ValueError, KeyError):
            continue
    return out


def flush(coin: str, acc: dict, poster, now: int) -> int:
    """Write every CLOSED bucket, with its measured coverage. Returns
    rows written.

    Closed only: a bucket still filling would be written with partial
    coverage and never revisited, which would bake a false low reading
    into the journal — the resume logic never re-reads a written row.
    """
    done = [w for w in acc if w + hlflow.SPAN <= now]
    if not done:
        return 0
    counts = _venue_trades(coin, poster, now)
    path = path_for(coin)
    path.parent.mkdir(parents=True, exist_ok=True)
    seen_ts = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    seen_ts.add(json.loads(line)["t"])
                except (ValueError, KeyError):
                    continue
    written = 0
    with path.open("a", encoding="utf-8") as fh:
        for when in sorted(done):
            row = acc.pop(when)
            if when in seen_ts:
                continue
            fh.write(json.dumps(hlflow.row_for(when, row, counts.get(when)),
                                sort_keys=True) + "\n")
            written += 1
    return written


def collect(seconds: int = RUN_S, poll_s: float = POLL_S, poster=None,
            now_fn=None, sleeper=None, out=print) -> dict:
    """Poll every Hyperliquid instrument for `seconds`, then flush.

    Seams injected so the loop is testable without a network or a clock —
    the same discipline every fetcher in this repo follows.
    """
    from openinterests.data.adapters.hyperliquid import HL
    from openinterests.data.http import post_json
    poster = poster or post_json
    now_fn = now_fn or (lambda: int(time.time()))
    sleeper = sleeper or time.sleep

    coins = _coins()
    acc = {c: {} for c in coins}
    started = now_fn()
    polls = {c: 0 for c in coins}
    while now_fn() - started < seconds:
        for coin in coins:
            try:
                trades = poster(HL, {"type": "recentTrades", "coin": coin})
            except Exception as e:          # noqa: BLE001 — one dead coin
                out(f"{coin}: poll failed ({type(e).__name__})")
                continue
            hlflow.fold(trades, into=acc[coin])
            polls[coin] += 1
        sleeper(poll_s)

    now = now_fn()
    summary = {}
    for coin in coins:
        summary[coin] = {"polls": polls[coin],
                         "written": flush(coin, acc[coin], poster, now)}
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seconds", type=int, default=RUN_S)
    ap.add_argument("--poll", type=float, default=POLL_S)
    ap.add_argument("--report", action="store_true",
                    help="print each instrument's coverage and exit")
    args = ap.parse_args(argv)
    if args.report:
        for coin in _coins():
            path = path_for(coin)
            rows = []
            if path.exists():
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        try:
                            rows.append(json.loads(line))
                        except ValueError:
                            continue
            print(f"-- {coin}\n   {hlflow.report(rows)}")
        return 0
    summary = collect(seconds=args.seconds, poll_s=args.poll)
    stamp = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
    print(f"hlflow {stamp} " + json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
