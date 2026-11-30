#!/usr/bin/env python3
"""THE BREAK / BOUNCE ENGINE'S PASS, ONE RUN (`ideas/hypotheses_pass.py`; framing `openinterests-reviews/
81-trading-intelligence/DECISIONS-2026-11-30.md`, « Construction »), started by its hourly timer three minutes after
each close (`deploy/openinterests-hypotheses.timer`):

- the hour just closed is a 4h close: every judged market at that close — its lines to the system registry, the views
  of the close to `<root>/hypotheses/break-bounce-views.json` (the Home's file);
- otherwise: the living Ready ideas' ends on the hour just closed, and the views brought up to it.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/hypotheses_pass.py

Hyperliquid's public reads only, through the VPS's one read budget (`candles.pacer_for`, reader « hypotheses », in
the background's ceiling); the candles from the series the product keeps (`kept_candles`, `daily_cache`). Refuses any
key in its environment: a hypothesis is not an order. Exit 1 when a market's judgment failed (said by the unit's
alert); a market whose data is missing is « not read », written in the views, never a failure of the pass."""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.ideas import hypotheses_pass as hp  # noqa: E402
from openinterests.market import candles as cd  # noqa: E402
from openinterests.market import capture  # noqa: E402
from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402

H, H4 = hp.H, hp.H4


def main(argv=None, environ=None, **seams) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    clock, sleep = seams.get("clock", time.time), seams.get("sleep", time.sleep)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if argv:
            raise PilotRefusal("no argument: the pass judges the hour just closed")
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = Path(environ["OI_MOMENTUM_DIR"])
    now_ms = int(clock() * 1000)
    hour = now_ms // H * H
    pacer = seams.get("pacer") or cd.pacer_for(root, "hypotheses", clock=clock, sleep=sleep)
    post = seams.get("post", cd.post_json)

    def read(coin, interval, start, now, pacer_=None, **_k):
        return cd.read(coin, interval, start, now, post=post, pacer=pacer)
    read = seams.get("read", read)
    code = 0
    last4 = hour // H4 * H4
    #: THE 4h CLOSE OF THIS BLOCK, judged at its hour — or by the next run of its block while it is not complete (review
    #: of acaaaf41, finding 3b; second pass, finding 2): judged again while its block lasts, never an earlier one
    doc = hp.views_doc(root) or {}
    if hour == last4 or doc.get("close_ms") != last4 or not doc.get("complete"):
        code = _close(root, last4, now_ms, read=read, post=post, clock=clock, pacer=pacer, seams=seams)
    if hour != last4:
        got = hp.hour_pass(root, now_ms=hour, read=read, log=logging.warning)
        logging.info("hour %d: %d Ready ended, %d market(s) not read", hour, len(got["ended"]), len(got["not_read"]))
    return code


def _close(root, hour, now_ms, *, read, post, clock, pacer, seams) -> int:
    #: THE PASS'S OWN CAPTURE, with the markets' size decimals and fees: the price grid and the costs of the plans
    #: (a retry of the same close reuses what its first attempt froze, `hypotheses_pass.frozen_close`)
    try:
        now_capture = seams.get("capture_read", capture.read)(
            post=post, clock=clock, sizes=True, pacer=pacer, known=capture.latest(root, now_ms=now_ms))
    except capture.Unavailable as exc:
        logging.warning("close %d: no capture (%s) — only what a first attempt froze can serve", hour, exc)
        now_capture = {}
    try:
        doc = hp.four_hour_pass(root, close_ms=hour, now_ms=now_ms, read=read, capture_now=now_capture,
                                funding_of=lambda coin, start, now: hp.funding_rows(coin, start, now, post=post,
                                                                                    pacer=pacer),
                                log=logging.warning)
    except hp.NotRead as exc:
        logging.error("close %d not judged: %s", hour, exc)
        return 1
    logging.info("close %d: %d market(s) judged, %d view(s), %d not read, %d error(s)", hour, doc["judged"],
                 len(doc["views"]), len(doc["not_read"]), len(doc["errors"]))
    if not doc["complete"]:
        logging.error("close %d incomplete: judgment failed for %s; market lists not read: %s", hour,
                      ", ".join(sorted(doc["errors"])) or "none",
                      ", ".join(k for k in doc["not_read"] if k.startswith("market list")) or "none")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
