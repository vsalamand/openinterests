#!/usr/bin/env python3
"""THE REFERENCE FOLLOW OF MOMENTUM BREAKOUT SWING — a long-running service.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
        python scripts/machine/momentum_follow.py

Mandate §3bis. Follows every active plan fiche on Hyperliquid's public
`activeAssetCtx` WebSocket feed and writes its follow and outcome into the
fiche. Public reads only: it refuses to run next to anything that names a
key, sends no message and places no order. SIGTERM stops it after a last
flush. Exit 0 on a clean stop, 2 when refused.
"""
from __future__ import annotations

import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout.follow_service import FollowService  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(environ=None, *, service=FollowService) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    stopping = []
    try:
        signal.signal(signal.SIGTERM, lambda *_a: stopping.append(1))
    except ValueError:                                  # not the main thread (tests)
        pass
    print("momentum follow: started", flush=True)
    service(environ["OI_MOMENTUM_DIR"]).run(stop=lambda: bool(stopping))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
