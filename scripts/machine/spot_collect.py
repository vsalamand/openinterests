#!/usr/bin/env python3
"""ONE RUN OF THE SPOT COLLECTOR — swing product mandate, lot 5. Collected and stored only.

    OI_SPOT_DIR=/var/lib/openinterests/spot python scripts/machine/spot_collect.py

In this order: the Coinbase trades due (the only series that cannot be read later), then Binance spot
klines, then Coinbase candles — each candle source within a request budget per run (backfill spreads
over runs, resumed by its cursors). Public reads only: it refuses to run next to anything that names
a key. Exit 0 when every source answered, 1 when one failed (named on stderr; its gap stays a gap),
2 when refused.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.research.spot import binance, coinbase, coinbase_trades  # noqa: E402

#: requests per run for each candle source: a backfill run stays near two minutes on the VPS
BUDGET = {"binance": 150, "coinbase": 150}


def main(environ=None, *, clock=time.time, sources=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_SPOT_DIR"):
            raise PilotRefusal("missing ['OI_SPOT_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_SPOT_DIR"]
    sources = sources or {
        "coinbase trades": lambda now: coinbase_trades.collect(root, now_ms=now),
        "binance spot": lambda now: binance.collect(root, now_ms=now, max_requests=BUDGET["binance"]),
        "coinbase candles": lambda now: coinbase.collect(root, now_ms=now, max_requests=BUDGET["coinbase"]),
    }
    status = 0
    for name, run in sources.items():
        try:
            got = run(int(clock() * 1000))
        except (OSError, ValueError, KeyError, StopIteration) as exc:
            got = {"failed": [f"{name} unavailable ({type(exc).__name__})"]}
        print(f"{name}: {got.get('written', 0)} records, {got.get('requests', 0)} requests, "
              f"{len(got['failed'])} failed", flush=True)
        if got["failed"]:
            print(f"{name} failed: {'; '.join(got['failed'])}", file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
