"""HYPERLIQUID'S OWN TAKER FLOW, COLLECTED (epic-pre-order-review, technical design 2.8.0, AD-117): the collector of
`market.hl_flow`. Public reads only, no key, no order; none of the REST minute.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/hl_flow.py collect

`collect` holds one WebSocket connection, the `trades` of the 150 markets of the largest volume in the newest capture,
and writes `<root>/markets-ws/hl-flow-hours.json` each closed hour; it returns once the 23:00 UTC hour is written (its
unit starts it again: the day's markets chosen anew) or on SIGTERM, writing the hour open for its next start to resume
(`markets-ws/hl-flow-open.json`). Exit 0; 2 when refused (a key beside it).
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

#: A VARIABLE NAMING A KEY STOPS THE COLLECTOR (`simulation.pilot.refuse_keys`' rule, as the night's, without its
#: import: the pilot module loads Machine's approval chain, which the collector never reaches; adversarial review of
#: 3f0fea0a)
KEY_MOTIFS = ("PRIVATE", "SECRET", "_KEY", "MNEMONIC", "SEED")


def refuse_keys(environ) -> "list":
    return sorted(n for n in environ if any(m in n.upper() for m in KEY_MOTIFS))


def main(argv=None, environ=None, *, collector=None) -> int:
    environ = os.environ if environ is None else environ
    p = argparse.ArgumentParser(description="Hyperliquid's own taker flow, per hour")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("collect", help="run the collector until 23:00 UTC is written, or SIGTERM")
    p.parse_args(argv)
    root = Path(environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    suspects = refuse_keys(environ)
    if suspects:
        print(f"refused: environment carries {suspects}: the collector never runs next to a key", file=sys.stderr)
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stopping = []
    try:
        signal.signal(signal.SIGTERM, lambda *_a: stopping.append(1))
    except ValueError:                                  # not the main thread (tests)
        pass
    from openinterests.market import hl_flow
    c = collector(root) if collector is not None else hl_flow.Collector(root)
    logging.info("hl flow: %s markets' trades under %s", len(c.coins), root)
    c.run(stop=lambda: bool(stopping))
    return 0


if __name__ == "__main__":
    sys.exit(main())
