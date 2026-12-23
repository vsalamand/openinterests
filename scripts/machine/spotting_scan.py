#!/usr/bin/env python3
"""THE HOME'S « TRENDING », ONE HOURLY SCAN (framing 109-spotting, build/DESIGN-SCAN.md; the rule: `spotting.trending`).

    OI_NETWORK=mainnet OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python scripts/machine/spotting_scan.py

Run at :05 UTC by `openinterests-spotting-scan.timer`: the markets worth a read chosen from the captures and the flow
collector, their closed candles read from Hyperliquid as the background reader « spotting-scan » (the background's one
ceiling, behind a capture), Binance's hourly taker flows, then one record, `<root>/spotting/trending.json`. It stands aside
while spotting's hourly run holds its lock. It writes what Telegram is to say of the close (`spotting.ring`) and sends
nothing, `spotting_counters.py` does; it reads no key and no settings (refused beside a key; both
out of its sandbox's reach on Mainnet); it reads no account by its code alone, their folders being under the root it writes.
Out of time or stopped (SIGTERM), it keeps the hours it judged: the next run goes on from there (`spotting.scan`).
Exit 0 on a run, one that left the record in place included; 1 when the record in place is two closes old, or still
missing two closes after the first run, or when the close's message could not be written; 2 when refused; 143 when stopped."""
from __future__ import annotations

import json
import os
import signal
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402

H, DAY = 3_600_000, 86_400_000
#: ITS TIME, FROM ITS START: under systemd's stop (TimeoutStartSec, 25 minutes), by more than one read's own timeouts
UNTIL_S = 23 * 60
#: ITS READS AGAINST THE SAME HOUR go this far back (`trending.DAYS_BACK`, and the last day's hours); Binance's spot, asked
#: for crypto alone, 1,000 hours a request at most
PERPS_DAYS, SPOT_DAYS, DAILY_DAYS = 47, 41, 70
#: A CAPTURE STANDS FOR A CLOSE when it is one of the last ten minutes before it
CAPTURE_BEFORE_MS = 10 * 60_000
#: THE POSITIONS' LEVELS STAND FOR AN HOUR'S OPENING when their prices were read this long before it at most
LEVELS_BEFORE_MS = 90 * 60_000


def _number(x) -> "float | None":
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def capture_now(root, now_ms: int) -> "dict | None":
    """THE LAST CAPTURES OF 15 MINUTES AS ONE, each market's newest values: a dex one of them missed is in the one before."""
    from openinterests.market import kept_series as series
    from openinterests.spotting import scan
    got = None
    for t, line in series._lines(root, now_ms - scan.CAPTURE_MS, now_ms):
        try:
            doc = json.loads(line)
            ctx = {c: v for c, v in doc["ctx"].items() if v}
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        got = got or {"ctx": {}, "categories": {}}
        got["t_ms"] = t
        got["ctx"].update(ctx)
        got["categories"] = doc.get("categories") or got["categories"]
    return got


def captures_at_closes(root, first: int, last: int) -> dict:
    """`{close: {coin: (contracts, funding %/h, 24h dollars)}}`, each close's own capture: the last before it."""
    from openinterests.market import capture as cap, kept_series as series
    out, close, held = {}, None, None

    def close_of(t):
        return (t // H + 1) * H if t % H else t

    def fold():
        try:
            ctx = json.loads(held).get("ctx") or {}
        except (ValueError, AttributeError):
            return
        out[close] = {c: (_number(v[cap.OI]), None if (f := _number(v[cap.FUNDING])) is None else f * 100,
                          _number(v[cap.DAY_NOTIONAL]) or 0.0) for c, v in ctx.items() if v}
    for t, line in series._lines(root, first - CAPTURE_BEFORE_MS, last):
        if close_of(t) - t > CAPTURE_BEFORE_MS:
            continue
        if held is not None and close_of(t) != close:
            fold()
        close, held = close_of(t), line
    if held is not None:
        fold()
    return out


def levels_kept(root, first: int, last: int) -> dict:
    """`{hour's open: {coin: its walls and liquidation levels}}` as kept at that hour's close (`oi-levels/hours/`): those of
    the markets half read at least, their prices recent."""
    import gzip
    import zlib
    from openinterests.market import oi_levels
    out = {}
    for day in range(first // DAY * DAY, last + 1, DAY):
        name = datetime.fromtimestamp(day / 1000, timezone.utc).strftime("%Y-%m-%d")
        try:
            with gzip.open(Path(root) / "oi-levels" / "hours" / f"{name}.jsonl.gz", "rt", encoding="utf-8") as f:
                for line in f:
                    doc = json.loads(line)
                    t = int(doc["t_ms"])
                    if first <= t <= last:
                        out[t] = {c: m["levels"] for c, m in doc["markets"].items()
                                  if m.get("levels") and (m.get("share") or 0) >= oi_levels.MIN_SHARE
                                  and t + H - (m.get("as_of_ms") or 0) <= LEVELS_BEFORE_MS}
        except (OSError, EOFError, zlib.error, ValueError, KeyError, TypeError, AttributeError):
            continue                                    # no file, or one cut short: the hours read before it stand
    return out


def _inputs(root, *, clock, sleep):
    from openinterests.market import binance, candle_tails, candles as cd, daily_cache, hl_flow, kept_series as series
    from openinterests.market import markets_facts as mf
    from openinterests.market.kept_candles import composing, kept, stored
    from openinterests.spotting import scan, store

    now = lambda: int(clock() * 1000)                                       # noqa: E731
    until_s = clock() + UNTIL_S

    def bounded(s):
        """No wait carries past the run's time."""
        if clock() + s > until_s:
            raise scan.Late()
        sleep(s)
    pacer = cd.pacer_for(root, "spotting-scan", clock=clock, sleep=bounded)
    count = {"reads": 0, "flows": 0, "aside_s": 0}

    def stand_aside():
        """SPOTTING'S HOURLY RUN FIRST: no read while it holds its lock."""
        while store.running(root):
            bounded(1)
            count["aside_s"] += 1

    def rest(coin, iv, start, end, **_k):
        stand_aside()
        count["reads"] += 1
        return cd.read(coin, iv, start, end, pacer=pacer)
    read = composing(root, candle_tails.shadowed(root, rest), writer="spotting-scan")
    daily_read = daily_cache.reader(root, read)

    def candles(coin):
        try:
            return kept(root, coin, "1h", now_ms=now(), read=read, renew=False, writer="spotting-scan")
        except cd.Unavailable as exc:
            raise scan.Unread(str(exc)) from None

    def daily(coin):
        try:
            return daily_read(coin, "1d", now() - DAILY_DAYS * DAY, now(), renew=False)
        except cd.Unavailable as exc:
            raise scan.Unread(str(exc)) from None

    def flow(coin, side):
        if (binance.facts_symbol if side == "perps" else binance.facts_spot_symbol)(coin) is None:
            return None
        stand_aside()
        if clock() >= until_s:
            raise scan.Late()
        count["flows"] += 1
        end = now() // H * H
        try:
            if side == "perps":
                return {t: float(x[0]) for t, x in mf.usdm_rows(coin, "1h", end - PERPS_DAYS * DAY, end).items()}
            return {t: float(x[2]) for t, x in binance.facts_spot_rows(coin, "1h", end - SPOT_DAYS * DAY, end).items()}
        except binance.Unavailable as exc:
            raise scan.Unread(str(exc)) from None

    def flow_hours():
        out = {}
        for coin, x in ((hl_flow.load(root) or {}).get("hours") or {}).items():
            #: THE ARRAYS END AT `t_ms`, the last hour closed
            gaps, first = set(x.get("gaps") or ()), int(x["t_ms"]) - (len(x["buy"]) - 1) * H
            out[coin] = {first + i * H: b + s for i, (b, s) in enumerate(zip(x["buy"], x["sell"]))
                         if first + i * H not in gaps}
        return out

    def measures():
        return {"weight": pacer.total, **count}
    return scan.Inputs(
        capture=lambda: capture_now(root, now()), hourly=lambda first, last: captures_at_closes(root, first, last),
        flow_hours=flow_hours, stored=lambda coin: stored(root, coin, "1h"), candles=candles, daily=daily,
        oi_usd=lambda coin, first, last: {t: v[3] for t, v in series._rows(root, series.OI_DIR, coin, first, last,
                                                                          int).items() if len(v) > 3},
        paid=lambda coin, first, last: {t: float(v) * 100 for t, v
                                        in series.funding_hours(root, coin, first, last)["paid"].items()},
        flow=flow, position_levels=lambda first, last: levels_kept(root, first, last), until_ms=int(until_s * 1000),
        measures=measures, now=now)


def main(environ=None, *, clock=time.time, sleep=time.sleep) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
        from openinterests.execution import network
        network.current(environ)
    except Exception as exc:                            # noqa: BLE001 — refused: a key, a root or a network missing
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    from openinterests.spotting import scan
    #: STOPPED BY SYSTEMD, AN EXIT: the hours judged and the run's line are written on the way out, the record untouched
    main_thread = threading.current_thread() is threading.main_thread()
    before = signal.signal(signal.SIGTERM, lambda *_: sys.exit(143)) if main_thread else None
    try:
        line = scan.run(root, _inputs(root, clock=clock, sleep=sleep))
    finally:
        if main_thread:
            signal.signal(signal.SIGTERM, before)
    said = line.get("stays") or ", ".join(f"{n} {cls}" for cls, n in line["rows"].items())
    print(f"trending {line['close_ms']}: {said}; {len(line.get('tried') or [])} markets read, "
          f"{len(line.get('unread') or [])} unread, weight {line.get('weight')}, {line.get('duration_s')} s", flush=True)
    for note in line.get("notes") or []:
        print(note, file=sys.stderr)
    if line.get("ring_failed"):
        print(f"the message of this close not written: {line['ring_failed']}", file=sys.stderr)
        return 1
    return 1 if scan.missing_ms(root, line["close_ms"]) >= 2 * H else 0


if __name__ == "__main__":
    raise SystemExit(main())
