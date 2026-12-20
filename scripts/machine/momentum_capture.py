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

from openinterests.market import candles as cd  # noqa: E402
from openinterests.market import capture as cap  # noqa: E402
from openinterests.market import home_oi  # noqa: E402
from openinterests.market import kept_series as series  # noqa: E402
from openinterests.market.hl_info import Unavailable, post_json  # noqa: E402
from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(environ=None, *, post=post_json, clock=time.time, sleep=time.sleep) -> int:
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
        now_ms = int(clock() * 1000)
        try:
            last = cap.latest(root, now_ms=now_ms)
        except Exception:                               # noqa: BLE001 — a day file cut short: its markets read again
            last = None
        known = last if last and 0 <= now_ms - int(last.get("known_ms", last.get("t_ms", 0))) \
            < cap.KNOWN_MS - cap.CAPTURE_RUN_MS else None
        pacer = cd.pacer_for(root, "capture", clock=clock, sleep=sleep)
        try:
            capture = cap.read(post=post, clock=clock, known=known, pacer=pacer)
        finally:
            #: ITS READS OVER, ITS MARKER GONE AT ONCE — done or failed by what it sees; killed, its life ends it
            pacer.end_capture()
    except Unavailable as exc:
        print(f"capture unavailable: {exc}", file=sys.stderr)
        return 1
    path = cap.append(root, capture)
    #: THE OPEN INTEREST FOLDED BEFORE THE WINDOW ROLLS (framing 88, lot 5), then the funding read within the
    #: background's budget until the next capture's start: neither ever fails the capture written
    try:
        series.fold(root, now_ms=capture["t_ms"])
    except Exception as exc:                            # noqa: BLE001
        print(f"open interest not folded: {type(exc).__name__}: {exc}", file=sys.stderr)
    #: THE RATE IN FORCE BEFORE THE HOUR, FOR SPOTTING'S FUNDING FLIP (epic-spotting-notifications, AD-6): never fails
    #: the capture written either
    try:
        series.keep_in_force(root, capture)
    except Exception as exc:                            # noqa: BLE001
        print(f"funding in force not kept: {type(exc).__name__}: {exc}", file=sys.stderr)
    #: THE HOME'S OPEN INTEREST, SUMMED FROM THE FOLD (framing 90, lot 3): never fails the capture written either
    try:
        home_oi.run(root, capture=capture)
    except Exception as exc:                            # noqa: BLE001
        print(f"home open interest not summed: {type(exc).__name__}: {exc}", file=sys.stderr)
    removed = cap.prune(root, now_ms=capture["t_ms"])
    print(f"capture {capture['t_ms']}: {len(capture['ctx'])} perpetuals, "
          f"{len(capture['invalid'])} unreadable, -> {path.name}; "
          f"{len(removed)} day file(s) rolled out", flush=True)
    try:
        spend = series.spender(cd.pacer_for(root, "series", clock=clock, sleep=sleep), clock,
                               started=now_ms / 1000)
    except Exception as exc:                            # noqa: BLE001
        print(f"funding not kept: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 0
    #: THE PREDICTED FUNDING (epic-pre-order-review, design 2.5.0, AD-94): the first read of the funding's room, the
    #: capture written and its marker gone (never a capture's read, never its line lost). 20 MORE ON THE BACKGROUND
    #: every 5 minutes (4 a minute), under its hard ceiling and the next capture's start; before the filler's reads,
    #: which then may wait a pass. Testnet with the signed page open: the capture ends past this room's deadline, the
    #: rate not read then (the rate now decides). Never fails the unit either
    try:
        if spend(cap.INFO_WEIGHT):
            rates = cap.predicted_rates(post)
            cap.keep_predicted(root, int(clock() * 1000), rates)
            print(f"predicted funding: {len(rates)} market(s)", flush=True)
    except Exception as exc:                            # noqa: BLE001
        print(f"predicted funding not kept: {type(exc).__name__}: {exc}", file=sys.stderr)
    try:
        ctx = capture["ctx"]
        coins = sorted(ctx, key=lambda c: -float(ctx[c][cap.DAY_NOTIONAL] or 0))
        made = series.fill(root, post=post, spend=spend, now_ms=capture["t_ms"], coins=coins)
        print(f"funding: {made} read(s)", flush=True)
    except Exception as exc:                            # noqa: BLE001
        print(f"funding not kept: {type(exc).__name__}: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
