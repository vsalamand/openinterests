"""RDT SWING, ONE RUN AT THE LAST 4H CLOSE (lot C5, framing `openinterests-reviews/77-trade-like-a-machine/v2/
17-checkpoint-final.md` §5: « Le système tourne à chaque clôture de 4 heures et écrit au registre »).

    OI_NETWORK=testnet OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python scripts/machine/rdt_swing.py \\
        [--close <ms>]

Runs `ideas/rdt_swing_run.run_close` on the last 4h close (or the one named) and prints what it wrote and read, one JSON
line. Hyperliquid's public reads only, through the machine's shared read budget (reader `rdt-swing`, in the
background's one ceiling); no key in its environment — a variable naming one stops it —, no account read, no order
module imported: the system proposes, it never sends. Exit 0 when the close is written (or was already), or is older
than one written; 1 when it could not run (no capture at the close)."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.ideas import rdt_swing_run as run  # noqa: E402
from openinterests.market import candles as cd  # noqa: E402

#: A VARIABLE NAMING A KEY STOPS IT (the paper pilot's rule, `simulation.pilot.refuse_keys`, written here: that module
#: imports the execution package, which this process never loads)
SUSPECT = ("PRIVATE", "SECRET", "_KEY", "MNEMONIC", "SEED")


def main(argv=None, environ=None, **seams) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    clock = seams.get("clock", time.time)
    keys = sorted(n for n in environ if any(s in n.upper() for s in SUSPECT))
    if keys:
        print(f"refused: the environment carries {keys} — the trading system never runs next to a key",
              file=sys.stderr)
        return 2
    if not environ.get("OI_MOMENTUM_DIR"):
        print("refused: missing ['OI_MOMENTUM_DIR']", file=sys.stderr)
        return 2
    if argv not in ([],) and not (len(argv) == 2 and argv[0] == "--close" and argv[1].isdigit()):
        print("refused: one option at most, --close <ms>", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    close = int(argv[1]) if argv else run.close_of(int(clock() * 1000))
    pacer = seams.get("pacer") or cd.pacer_for(root, "rdt-swing", clock=clock, sleep=seams.get("sleep", time.sleep))
    out = run.run_close(root, close, post=seams.get("post", run.post_json), pacer=pacer, clock=clock)
    print(json.dumps(out, sort_keys=True), flush=True)
    return 1 if out["status"] == "no_capture" else 0


if __name__ == "__main__":
    raise SystemExit(main())
