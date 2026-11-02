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
    read = lambda coin, iv, start, now, **_k: cd.read(coin, iv, start, now, pacer=pacer)     # noqa: E731
    from openinterests.research.momentum_breakout import columns
    #: THE OTHER SOURCES MARKETS' COLUMNS ASK (§0quinquies.12), read for those metrics only
    doc = mf.run(root, sorted(latest["ctx"]), now_ms=now_ms, read=read, daily_read=daily_cache.reader(root, read),
                 sources=mf.asked(columns.load(root)))
    logging.info("facts of %d markets, %d with a value not read, weight %s", len(doc["markets"]), len(doc["unknown"]),
                 getattr(pacer, "total", "?"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
