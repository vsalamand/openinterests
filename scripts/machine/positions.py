"""THE STORE OF EXACT HYPERLIQUID POSITIONS, COLLECTED (study 102-oi-levels, slice 1): the collector of
`market.positions`, on the Testnet machine only. Public reads only, no key, no order.

    OI_POSITIONS_DIR=/var/lib/openinterests/positions OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
        python3 scripts/machine/positions.py collect
    python3 scripts/machine/positions.py status

`collect` holds one WebSocket connection (the `trades` of the 150 markets of the largest volume, as `hl_flow`), reads
the accounts within its budget through the machine's shared minute (`<OI_MOMENTUM_DIR>/reads`, reader `positions`),
writes the store under `OI_POSITIONS_DIR`; it returns once the 23:00 UTC hour is written (its unit starts it again)
or on SIGTERM, its state saved. A seed is a file dropped at `<OI_POSITIONS_DIR>/seed.json` (`scripts/oi_levels_seed.py`),
taken at the next save. `status` prints the collector's counts. Exit 0; 2 when refused (a key beside it)."""
from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

#: A VARIABLE NAMING A KEY STOPS THE COLLECTOR (`hl_flow`'s rule)
KEY_MOTIFS = ("PRIVATE", "SECRET", "_KEY", "MNEMONIC", "SEED")
ROOT = "/var/lib/openinterests/positions"
MOMENTUM = "/var/lib/openinterests/momentum-breakout"


def refuse_keys(environ) -> list:
    return sorted(n for n in environ if any(m in n.upper() for m in KEY_MOTIFS))


def post(body: dict):
    from openinterests.market.hl_info import INFO_URL
    from openinterests.market.positions import READ_TIMEOUT_S
    req = urllib.request.Request(INFO_URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=READ_TIMEOUT_S) as r:
        return json.load(r)


def main(argv=None, environ=None, *, collector=None) -> int:
    environ = os.environ if environ is None else environ
    p = argparse.ArgumentParser(description="exact Hyperliquid positions, the OI levels' store")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("collect", help="run the collector until 23:00 UTC is written, or SIGTERM")
    sub.add_parser("status", help="the collector's counts")
    args = p.parse_args(argv)
    root = Path(environ.get("OI_POSITIONS_DIR", ROOT))
    if args.cmd == "status":
        try:
            print(json.dumps(json.loads((root / "status.json").read_text()), indent=1))
        except (OSError, ValueError) as exc:
            print(f"no status under {root}: {exc}", file=sys.stderr)
            return 1
        return 0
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
    if collector is None:
        import time
        from openinterests.market import candles, positions
        momentum = Path(environ.get("OI_MOMENTUM_DIR", MOMENTUM))
        reads = momentum / "reads"
        pacer = candles.pacer_for(momentum, "positions", share=positions.SHARE)
        c = positions.Collector(root, pacer=pacer, post=post,
                                present=lambda: candles.present(reads, time.time()), stopping=lambda: bool(stopping))
    else:
        c = collector(root)
    logging.info("positions: %s markets' trades, the store under %s", len(c.coins), root)
    c.run(stop=lambda: bool(stopping))
    return 0


if __name__ == "__main__":
    sys.exit(main())
