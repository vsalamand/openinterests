#!/usr/bin/env python3
"""MARKETS' HOURLY FACTS PASS (manual trade process, lot 3): every market of the latest capture, its Context metrics
valued by the Builder's functions (`strategies.markets_facts`), written to `markets-facts.json` under the Momentum data
folder. Public reads only, no key, no message. Paced by the shared pacer under a lower ceiling than the engine's, so that
the engine always finds its room (A5).

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/markets_facts.py
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

#: ITS CEILING IN THE SHARED MINUTE (A5): it reads only while the whole VPS spent less than this in the last minute
CEILING = 600
#: IT STARTS NO MARKET AFTER THIS (review of 2026-11-02): it ends before its unit's limit (TimeoutStartSec=3540) and
#: before the next pass at :20; the next pass starts with what this one did not reach. Measured 2026-11-03: the hour
#: when the 1h, 4h, 12h and Daily candles close together needs about 27 400 weight at about 536 a minute; the pass
#: yields to the engine (:02) and runs until :14
DEADLINE_S = 54 * 60


def main() -> int:
    from openinterests.research.momentum_breakout import candles as cd, capture
    from openinterests.research.strategies import daily_cache, markets_facts as mf
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    root = Path(os.environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    now_ms = int(time.time() * 1000)
    latest = capture.latest(root, now_ms=now_ms)
    if not latest:
        logging.error("no capture: nothing to read")
        return 1
    pacer = cd.pacer_for(root, "markets-facts", budget_per_min=CEILING)
    t0, valued = time.monotonic(), []
    stop = lambda: time.monotonic() - t0 > DEADLINE_S                                         # noqa: E731
    #: THE ENGINE FIRST (review of 2026-11-02): no read while it has read in the last minute, its pass or a scan
    read = mf.yielding(lambda coin, iv, start, now, **_k: cd.read(coin, iv, start, now, pacer=pacer),
                       busy=lambda: mf.engine_reading(root, now_s=time.time()), sleep=time.sleep, stop=stop)
    from openinterests.research.momentum_breakout import columns
    #: THE OTHER SOURCES MARKETS' COLUMNS ASK (§0quinquies.12), read for those metrics only
    #: EACH MARKET AT ITS OWN INSTANT, on the candles closed then
    doc = mf.run(root, sorted(latest["ctx"]), now_ms=now_ms, read=read, daily_read=daily_cache.reader(root, read),
                 sources=mf.asked(columns.load(root)), stop=stop, progress=valued.append,
                 clock=lambda: int(time.time() * 1000),
                 #: THE NIGHT'S MEASURE (Portfolio mandate revision 3, §1.6): when every market held the day just closed
                 on_daily=lambda n: n and logging.info("daily close first: %d markets read", n))
    code, line = mf.verdict(doc, valued=len(valued), seconds=time.monotonic() - t0)
    (logging.error if code else logging.info)("%s; weight %s", line, pacer.total)
    return code


if __name__ == "__main__":
    sys.exit(main())
