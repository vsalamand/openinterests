#!/usr/bin/env python3
"""ONE SCAN OF MOMENTUM BREAKOUT SWING, at one of the three openings.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
    python scripts/machine/momentum_scan.py london

Mandate §1–§4, §3bis, rules v2. Reads Hyperliquid only, judges every
perpetual of every Hyperliquid market, ranks the candidates and records the
dated scan under `$OI_MOMENTUM_DIR/scans/`; with OI_MOMENTUM_ISSUE_PLANS=1
and a running follow, the six best become plans. It sends no message and
runs next to no key. With `OI_PAPER_SITE`, it then renders the
Screener, the previous scans and the rules page into the dashboard's site;
`--render` does only that, with no read and no key. Exit 0 on a recorded
scan, 2 when refused.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import candles as cd  # noqa: E402
from openinterests.research.momentum_breakout import pages, run, sessions  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(argv=None, environ=None, **seams) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    clock = seams.get("clock", time.time)
    if argv == ["--render"]:
        if not environ.get("OI_MOMENTUM_DIR") or not environ.get("OI_PAPER_SITE"):
            print("refused: --render needs OI_MOMENTUM_DIR and OI_PAPER_SITE", file=sys.stderr)
            return 2
        names = pages.write(environ["OI_MOMENTUM_DIR"], environ["OI_PAPER_SITE"],
                            rendered_ms=int(clock() * 1000))
        print(f"rendered {len(names)} page(s)", flush=True)
        return 0
    try:
        if len(argv) != 1 or argv[0] not in sessions.SESSIONS:
            raise PilotRefusal(f"session must be one of {sorted(sessions.SESSIONS)}")
        refuse_keys(dict(environ))
        missing = [n for n in ("OI_MOMENTUM_DIR",) if not environ.get(n)]
        if missing:
            raise PilotRefusal(f"missing {missing}")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    #: PLANS ARE ISSUED ONLY WHEN SWITCHED ON (mandate §11): off until the
    #: reference follow runs; the deployed unit does not set it.
    issue = environ.get("OI_MOMENTUM_ISSUE_PLANS") == "1"
    #: THE VPS'S ONE READ BUDGET, shared with the detection, captures and follow.
    seams.setdefault("pacer", cd.pacer_for(environ["OI_MOMENTUM_DIR"], "scan", clock=clock,
                                           sleep=seams.get("sleep", time.sleep)))
    record = run.run_scan(argv[0], root=environ["OI_MOMENTUM_DIR"],
                          issue_plans=issue, **seams)
    top = ", ".join(f"{r} {n}" for r, n in list(record["counts"].items())[:3])
    print(f"{record['label']}: {len(record['candidates'])} candidate(s) of "
          f"{record['universe']}; excluded: {top}; weight {record['reads']['weight_spent']}",
          flush=True)
    if environ.get("OI_PAPER_SITE"):
        pages.write(environ["OI_MOMENTUM_DIR"], environ["OI_PAPER_SITE"],
                    rendered_ms=int(clock() * 1000))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
