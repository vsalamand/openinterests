#!/usr/bin/env python3
"""THE CARDS' PICTURES OF MOMENTUM BREAKOUT — one run, after each detection.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
        python scripts/machine/momentum_charts.py

Draws the 4h chart of every plan still awaiting a decision, from the candles
the detection kept and closed by now — never a fill, never a candle still
forming (`chart.refresh_pictures`) — through a headless Chromium. It reads
nothing from Hyperliquid, sends nothing and refuses to run next to anything
that names a key. Exit 0 on a run, 1 when a picture failed (the card then
shows its text), 2 when refused.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import chart  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(environ=None, *, clock=time.time, render=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    from openinterests.research.momentum_breakout import account_files
    #: A CARD'S PICTURE READS ITS TRADE'S EVENTS, THE TRADER'S ACCOUNT'S (plan A2, lot L2)
    with account_files.acting(environ["OI_MOMENTUM_DIR"]):
        out = chart.refresh_pictures(environ["OI_MOMENTUM_DIR"], now_ms=int(clock() * 1000), clock=clock,
                                     **({} if render is None else {"render": render}))
    print("momentum charts: " + ", ".join(f"{k} {len(v)}" for k, v in out.items()), flush=True)
    for pid, why in out["failed"].items():
        print(f"picture failed: {pid} — {why}", file=sys.stderr, flush=True)
    return 1 if out["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
