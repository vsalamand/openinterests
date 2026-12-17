#!/usr/bin/env python3
"""ONE RUN OF THE COINBASE TRADES COLLECTOR — swing product mandate, lot 5, minimal scope decided by
Vincent on 2026-10-14: Coinbase spot trades only, no candle collection and no backfill.

    OI_SPOT_DIR=/var/lib/openinterests/spot python scripts/machine/spot_trades.py

Polls the products of `coinbase_trades.json` that are due (each at its own interval; a market behind
or failing at every run), forward from its cursor, and rewrites `coinbase/trades/status.json`. Public
reads only: it refuses to run next to anything that names a key. One market failing never stops the
others and is said in the status file. Exit 0 when the run went through, even with some markets
failing; 1 only on a global failure (every market polled failed, or the store cannot be written);
2 when refused. It imports the trades collector alone: Binance klines and Coinbase candles stay off
(`scripts/machine/spot_collect.py` runs them, and no unit runs it).
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.market.spot import coinbase_trades  # noqa: E402


def main(environ=None, *, clock=time.time, collect=coinbase_trades.collect) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_SPOT_DIR"):
            raise PilotRefusal("missing ['OI_SPOT_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    try:
        #: SPOTTING'S MARKETS DUE AT THE FIRST RUN AFTER EACH 1H CLOSE (epic-spotting-notifications, AD-4)
        got = collect(environ["OI_SPOT_DIR"], now_ms=int(clock() * 1000),
                      hourly=coinbase_trades.watched(environ["OI_SPOT_DIR"]))
    except OSError as exc:
        print(f"coinbase trades: the store cannot be written ({type(exc).__name__})", file=sys.stderr)
        return 1
    print(f"coinbase trades: {got['polled']} polled, {got['written']} records, {got['requests']} requests, "
          f"{len(got['failed'])} failed", flush=True)
    if got["failed"]:
        print(f"coinbase trades failed: {'; '.join(got['failed'])}", file=sys.stderr)
    return 1 if got["polled"] and len(got["failed"]) == got["polled"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
