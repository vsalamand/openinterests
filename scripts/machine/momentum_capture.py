#!/usr/bin/env python3
"""ONE CAPTURE OF HYPERLIQUID'S ASSET CONTEXTS — Momentum Breakout Swing.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
        python scripts/machine/momentum_capture.py

Run every 5 minutes on the UTC grid by `openinterests-momentum-capture.timer`
(mandate §3bis). One public read, appended to the day's file, then the
window rolls. No key: it refuses to run next to anything that names one.
Exit 0 on a capture, 1 when Hyperliquid's answer is unavailable (the gap
stays a gap), 2 when refused.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import candles as cd  # noqa: E402
from openinterests.research.momentum_breakout import capture as cap  # noqa: E402
from openinterests.research.paper.market import Unavailable, post_json  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(environ=None, *, post=post_json, clock=time.time) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    try:
        capture = cap.read(post=post, clock=clock,
                           pacer=cd.pacer_for(root, "capture", clock=clock))
    except Unavailable as exc:
        print(f"capture unavailable: {exc}", file=sys.stderr)
        return 1
    path = cap.append(root, capture)
    removed = cap.prune(root, now_ms=capture["t_ms"])
    print(f"capture {capture['t_ms']}: {len(capture['ctx'])} perpetuals, "
          f"{len(capture['invalid'])} unreadable, -> {path.name}; "
          f"{len(removed)} day file(s) rolled out", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
