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

    def rest(coin, interval, start, now, **_k):
        return cd.read(coin, interval, start, now, post=post)
    read = Paced(seams.get("read", rest), pacer)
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


class Paced:
    """THE PASS'S CANDLE READS, EACH SPENT FROM THE SHARED BUDGET FIRST (`candles.read`'s own weight), AND COUNTED
    (Testnet, 2026-12-01: the 4h pass killed at 15 minutes with 3 s of CPU — its time in the budget's waits): how many
    reads, their weight, the seconds waited for the budget and the seconds reading, by interval."""

    def __init__(self, read, pacer, clock=time.monotonic):
        self.read, self.pacer, self.clock = read, pacer, clock
        self.n, self.weight, self.waited, self.reading, self.by = 0, 0, 0.0, 0.0, {}

    def __call__(self, coin, interval, start, now, **_k):
        step = cd.INTERVAL_MS[interval]
        w = cd.weight(max(0, (now - start) // step + 1))
        t0 = self.clock()
        self.pacer.spend(w)
        t1 = self.clock()
        try:
            return self.read(coin, interval, start, now)
        finally:
            self.n, self.weight = self.n + 1, self.weight + w
            self.waited += t1 - t0
            self.reading += self.clock() - t1
            self.by[interval] = self.by.get(interval, 0) + 1

    def said(self) -> str:
        return (f"read {self.n} series ({', '.join(f'{k} {v}' for k, v in sorted(self.by.items())) or 'none'}), "
                f"weight {self.weight}, waited {self.waited:.0f} s for the budget, {self.reading:.0f} s reading")


def _close(root, hour, now_ms, *, read, post, clock, pacer, seams) -> int:
    #: THE PASS'S OWN CAPTURE, with the markets' size decimals and fees: the price grid and the costs of the plans
    #: (a retry of the same close reuses what its first attempt froze, `hypotheses_pass.frozen_close`)
    t0 = time.monotonic()
    stored = capture.latest(root, now_ms=now_ms)
    #: THE STORED CAPTURE AND THE LAST CLOSE'S SIZE DECIMALS AND FEES, read whole only when they cannot serve
    #: (`hypotheses_pass.capture_for_close`: once a day, a new listing, no recent capture)
    now_capture = hp.capture_for_close(hour, stored=stored, last_frozen=hp.last_frozen(root),
                                       living=hp.living_coins(hp.registry.read(root, hp.SYSTEM)))
    if now_capture is not None:
        logging.info("close %d: the stored capture and the last close's size decimals and fees, nothing read", hour)
    else:
        try:
            now_capture = seams.get("capture_read", capture.read)(
                post=post, clock=clock, sizes=True, pacer=pacer, known=stored)
        except capture.Unavailable as exc:
            logging.warning("close %d: no capture (%s) — only what a first attempt froze can serve", hour, exc)
            now_capture = {}
        logging.info("close %d: capture read in %.0f s", hour, time.monotonic() - t0)

    def progress(done, total, coin):
        if done % 10 == 0 or done == total:
            logging.info("close %d: %d/%d markets, %s", hour, done, total, read.said())
    try:
        doc = hp.four_hour_pass(root, close_ms=hour, now_ms=now_ms, read=read, capture_now=now_capture,
                                funding_of=lambda coin, start, now: hp.funding_rows(coin, start, now, post=post,
                                                                                    pacer=pacer),
                                log=logging.warning, progress=progress)
    except hp.NotRead as exc:
        logging.error("close %d not judged: %s", hour, exc)
        return 1
    t = doc["timing"]
    logging.info("close %d: %d market(s) judged, %d view(s), %d not read, %d error(s); %s; reading %.0f s, judged in "
                 "%.0f s, written in %.1f s; %.0f s in all", hour, doc["judged"], len(doc["views"]),
                 len(doc["not_read"]), len(doc["errors"]), read.said(), t["reading_s"], t["judging_s"],
                 t["writing_s"], time.monotonic() - t0)
    if not doc["complete"]:
        logging.error("close %d incomplete: judgment failed for %s; market lists not read: %s", hour,
                      ", ".join(sorted(doc["errors"])) or "none",
                      ", ".join(k for k in doc["not_read"] if k.startswith("market list")) or "none")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
