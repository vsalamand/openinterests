"""THE DOCUMENT ENGINE, ONE PASS (activation mandate §2.2): run after each 4h close.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
    python scripts/machine/strategies_engine.py

Judges every active version but Momentum's v6 on Hyperliquid Mainnet reads and writes its
recommendations to `$OI_MOMENTUM_DIR/recommendations/`. Refuses any key in the environment:
a recommendation is not an order."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import candles as cd  # noqa: E402
from openinterests.research.momentum_breakout import capture  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.research.strategies import engine  # noqa: E402


def main(argv=None, environ=None, **seams) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    clock = seams.get("clock", time.time)
    try:
        if argv:
            raise PilotRefusal("no argument: the engine judges the last 4h close")
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    pacer = seams.get("pacer") or cd.pacer_for(root, "strategies", clock=clock, sleep=seams.get("sleep", time.sleep))
    out = engine.pass_close(root, now_ms=int(clock() * 1000), read=seams.get("read", cd.read),
                            contexts=seams.get("contexts", capture.read), pacer=pacer, oi_at=seams.get("oi_at"))
    print(f"close {out.get('close', out['close_ms'])}: {out['status']}"
          + (f", {out['issued']} recommendation(s) for {len(out['strategies'])} active strateg(ies)" if out["status"] == "done" else ""),
          flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
