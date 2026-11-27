#!/usr/bin/env python3
"""MARKETS' 1H CANDLE TAILS BY WEBSOCKET, IN SHADOW (framing 68, step A, first slice — `candle_tails`): the collector,
and its report. Public reads only, no key, no order; the collector spends none of the REST minute.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/markets_ws_shadow.py collect
    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/markets_ws_shadow.py report \
        [--days 7]

`collect` runs until SIGTERM: one WebSocket connection, the 1h candles and the trades of every market of the latest
capture, written under `<root>/markets-ws/` (the trades as hourly buy/sell flow, `perp_flow`); Markets' hourly pass then compares its 1h reads with them, REST answering as before.
`report` reads what both wrote — nothing on the network — and says the comparison and the weight the tails would have
saved. Exit 0; 2 when refused.
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))


def main(argv=None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    p = argparse.ArgumentParser(description="Markets' 1h candle tails by WebSocket, in shadow")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("collect", help="run the collector until SIGTERM")
    rp = sub.add_parser("report", help="the comparison and the would-be REST saving (read-only)")
    rp.add_argument("--days", type=int, default=7)
    args = p.parse_args(argv)
    root = Path(environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    from openinterests.market import candle_tails
    if args.cmd == "report":
        print("\n".join(candle_tails.lines(candle_tails.report(root, days=args.days, now_ms=int(time.time() * 1000)))))
        return 0
    from openinterests.simulation.pilot import PilotRefusal, refuse_keys
    try:
        refuse_keys(dict(environ))
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stopping = []
    try:
        signal.signal(signal.SIGTERM, lambda *_a: stopping.append(1))
    except ValueError:                                  # not the main thread (tests)
        pass
    from openinterests.market import candle_feed
    logging.info("markets ws: collecting the 1h candles and the trades under %s, ceiling %s subscriptions (%s markets)",
                 root, candle_feed.ceiling(candle_feed.follow_subscriptions(root)),
                 candle_feed.markets(candle_feed.follow_subscriptions(root)))
    candle_feed.Collector(root).run(stop=lambda: bool(stopping))
    return 0


if __name__ == "__main__":
    sys.exit(main())
