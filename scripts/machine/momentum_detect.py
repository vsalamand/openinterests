#!/usr/bin/env python3
"""ONE 4H DETECTION OF MOMENTUM BREAKOUT SWING, rules v3, after a 4h close.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
    python scripts/machine/momentum_detect.py

Run a few seconds after each 4h close (00, 04, 08, 12, 16, 20 UTC). Reads
Hyperliquid only, judges every liquid perpetual on the 4h pivot breakout in
its Daily context (`pivot4h.py`) and records the detection under
`$OI_MOMENTUM_DIR/scans/`. It issues NO plan (execution mandate lot 1, 2026-10-10):
Momentum's recommendations are the document engine's; with OI_MOMENTUM_ISSUE_V3=1 the
record says so for each structure. It sends no message and runs next to no key; every read spends
from the VPS's shared budget. With `OI_PAPER_SITE`, it then renders the
dashboard's pages. Exit 0 on a recorded detection, 2 when refused.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import candles as cd  # noqa: E402
from openinterests.research.momentum_breakout import detect, pages  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(argv=None, environ=None, **seams) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    clock = seams.get("clock", time.time)
    try:
        if argv:
            raise PilotRefusal("no argument: the detection judges the last 4h close")
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    #: PLANS ARE ISSUED ONLY WHEN SWITCHED ON: the deployed unit decides.
    #: NO PLAN FROM THE DETECTION (execution mandate lot 1): with the flag, the record says, for
    #: each structure, that Momentum recommends through the document engine — none is issued
    issue = environ.get("OI_MOMENTUM_ISSUE_V3") == "1"
    seams.setdefault("pacer", cd.pacer_for(root, "detect", clock=clock,
                                           sleep=seams.get("sleep", time.sleep), priority=True))
    record = detect.run_detection(root=root, issue_plans=issue, **seams)
    r = record["reads"]
    top = ", ".join(f"{n} {why}" for why, n in list(record["counts"].items())[:3])
    print(f"{record['label']}: {len(record['candidates'])} signal(s), "
          f"{record['plans_issued']} plan(s); excluded: {top}; weight {r['weight_spent']}, "
          f"context {r['context_weight']}, 4h reads {r['four_hour_reads']}; "
          f"close→plans {((r.get('plans_written_ms') or r['finished_ms']) - record['signal_close_ms']) / 1000:.1f} s",
          flush=True)
    if environ.get("OI_PAPER_SITE"):
        pages.write(root, environ["OI_PAPER_SITE"], rendered_ms=int(clock() * 1000))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
