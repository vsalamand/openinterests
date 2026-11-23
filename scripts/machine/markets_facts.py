#!/usr/bin/env python3
"""MARKETS' HOURLY FACTS PASS (manual trade process, lot 3): every market of the latest capture, its Context metrics
valued by the Builder's functions (`strategies.markets_facts`), written to `markets-facts.json` under the Momentum data
folder. Public reads only, no key, no message. Paced by the shared pacer under a lower ceiling than the engine's, so that
the engine always finds its room (A5).

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout python3 scripts/machine/markets_facts.py
"""
from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

#: ITS CEILING IN THE SHARED MINUTE (A5): it reads only while the whole VPS spent less than this in the last minute
CEILING = 600
#: IT STARTS NO MARKET AFTER THIS (review of 2026-11-02): it ends before its unit's limit (TimeoutStartSec=3540) and
#: before the next pass at :20; the next pass starts with what this one did not reach. Measured 2026-11-03: the hour
#: when the 1h, 4h, 12h and Daily candles close together needs about 27 400 weight at about 536 a minute; the pass
#: yields to the engine (:02) and runs until :14
DEADLINE_S = 54 * 60


def main() -> int:
    from openinterests.market import candles as cd
    from openinterests.market import capture
    from openinterests.market import daily_cache, markets_facts as mf
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    root = Path(os.environ.get("OI_MOMENTUM_DIR", "/var/lib/openinterests/momentum-breakout"))
    from openinterests.account import files as account_files
    #: ITS SOURCES ARE THE CONFIGURED ACCOUNT'S COLUMNS (plan A2, lot L2), until one fixed set (A3)
    with account_files.acting(root):
        return _pass(root, cd, capture, mf, daily_cache)


def _pass(root, cd, capture, mf, daily_cache) -> int:
    now_ms = int(time.time() * 1000)
    latest = capture.latest(root, now_ms=now_ms)
    if not latest:
        logging.error("no capture: nothing to read")
        return 1
    #: AND ITS OWN SHARE OF THE MINUTE (`candles.PASS_SHARE`, the read budget's): the entries keep theirs while it reads
    pacer = cd.pacer_for(root, "markets-facts", budget_per_min=CEILING, share=cd.PASS_SHARE)
    t0, valued = time.monotonic(), []
    stop = lambda: time.monotonic() - t0 > DEADLINE_S                                         # noqa: E731
    #: THE ENGINE FIRST (review of 2026-11-02): no read while it has read in the last minute, its pass or a scan
    #: THE 1H TAILS IN SHADOW (framing 68, step A, first slice): each 1h read compared with the WebSocket collector's
    #: tails when it runs, REST answering as before (`candle_tails`; its switch off)
    from openinterests.market import candle_tails
    rest = lambda coin, iv, start, now, **_k: cd.read(coin, iv, start, now, pacer=pacer)               # noqa: E731
    read = mf.yielding(candle_tails.shadowed(root, rest),
                       busy=lambda: mf.engine_reading(root, now_s=time.time()), sleep=time.sleep, stop=stop)
    from openinterests.app import columns
    rows = _rows(root)
    judge = _ideas(root, now_ms=now_ms, pacer=pacer, rows=rows)
    #: THE BUILDER CHECK'S TABLE (2026-11-18), whether a strategy is active or not: the Check filters it
    table = _table(root, sorted(latest["ctx"]), rows=rows)

    def on_valued(coin, r, got, t):
        if table is not None:
            table(coin, r, got, t)
        if judge is not None:
            judge(coin, r, got, t)
    #: THE OTHER SOURCES MARKETS' COLUMNS ASK (§0quinquies.12), read for those metrics only
    #: EACH MARKET AT ITS OWN INSTANT, on the candles closed then
    try:
        doc = mf.run(root, sorted(latest["ctx"]), now_ms=now_ms, read=read, daily_read=daily_cache.reader(root, read),
                     sources=mf.asked(columns.load(root)), stop=stop, progress=valued.append,
                     clock=lambda: int(time.time() * 1000),
                     #: THE NIGHT'S MEASURE (Portfolio mandate revision 3, §1.6): when every market held the day just
                     #: closed
                     on_daily=lambda n: n and logging.info("daily close first: %d markets read", n),
                     on_valued=on_valued)
    finally:
        #: THE BOOK WRITTEN AT THE PASS'S END, whatever ended it: the closes judged since its last write (`ideas.PENDING`)
        if judge is not None:
            judge.flush()
        if table is not None:
            table.flush()
    if judge is not None:
        logging.info("trade ideas: %d born, %d ended", len(judge.born), len(judge.ended))
        if judge.late:
            #: A CLOSE NOT JUDGED IN ITS PASS IS LOST (plan A6, lot 7): said, by strategy, with the markets it missed
            logging.warning("trade ideas: closes not judged, past their pass: %s",
                            ", ".join(f"{s} {n}" for s, n in sorted(judge.late.items())))
    code, line = mf.verdict(doc, valued=len(valued), seconds=time.monotonic() - t0)
    (logging.error if code else logging.info)("%s; weight %s", line, pacer.total)
    return code


def _rows(root):
    """Each market's row of Markets' facts, built once for the Check's table and the trade ideas' judge."""
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.market import capture
    from openinterests.app import columns
    return ideas.Rows(latest=lambda t: capture.latest(root, now_ms=t),
                      bases_at=lambda t: {w: capture.ctx_at(root, t - ms) for w, ms in columns.WINDOW_MS.items()})


def _table(root, coins, *, rows):
    """THE BUILDER CHECK'S TABLE (`ideas.Table`), written as the markets are valued and at the pass's end, or None when
    it cannot start. A failure here is logged and never stops the facts pass nor the trade ideas."""
    from openinterests.ideas import trade_ideas as ideas
    try:
        t = ideas.Table(root, coins, rows=rows)
    except Exception:                                   # noqa: BLE001 — the facts pass goes on without the table
        logging.exception("check table: not kept this pass")
        return None

    def hook(coin, r, got, at):
        try:
            t(coin, r, got, at)
        except Exception:                               # noqa: BLE001 — one market's failure never stops the pass
            logging.exception("check table: %s not kept", coin)

    def flush():
        try:
            t.write()
        except Exception:                               # noqa: BLE001 — the former table stays, whole
            logging.exception("check table: not written at the pass's end")
    hook.flush = flush
    return hook


def _ideas(root, *, now_ms: int, pacer, rows=None):
    """THE TRADE IDEAS' JUDGE (Trade Ideas mandate §4.3), or None when no simple strategy is active: the starting
    strategies installed and switched on once; each market valued then judged by every active simple strategy. A
    failure here is logged and never stops the facts pass."""
    import datetime as dt
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.market import capture
    try:
        now_iso = dt.datetime.fromtimestamp(now_ms / 1000, dt.timezone.utc).isoformat(timespec="milliseconds")
        ideas.install(root, now_iso=now_iso.replace("+00:00", "Z"))
        from openinterests.ideas.strategies import store
        held = set(store.observed(root))                # before its strategies: a Delete meanwhile never escapes
        docs = ideas.active(root)
    except Exception:                                   # noqa: BLE001 — the facts pass goes on without ideas
        logging.exception("trade ideas: not judged this pass")
        return None
    try:
        ideas.begin_ledger(root)                        # once, on an installation without it (Delete's history)
    except Exception:                                   # noqa: BLE001 — not begun: Delete reads it unknown, judged anyway
        logging.exception("trade ideas: the ledger of strategies that produced ideas not begun")
    if not docs:
        try:
            ideas.recover(root)                         # what a pass stopped early had judged, written to the book
        except Exception:                               # noqa: BLE001
            logging.exception("trade ideas: the records pending not read")
        return None
    seen = {}

    def sizes():
        #: THE MARKETS' SIZE DECIMALS, read once a pass and only when a plan needs them (the price grid)
        if "sizes" not in seen:
            try:
                seen["sizes"] = capture.read(sizes=True, pacer=pacer).get("sizes") or {}
            except Exception:                           # noqa: BLE001 — unread: no plan, never a guessed grid
                logging.exception("trade ideas: size decimals not read")
                seen["sizes"] = {}
        return seen["sizes"]

    try:
        j = ideas.Judge(root, docs, sizes=sizes, now_ms=now_ms, rows=rows or _rows(root), held=held)
    except Exception:                                   # noqa: BLE001 — the records pending not read: kept, no judge
        logging.exception("trade ideas: not judged this pass")
        return None

    def hook(coin, r, got, t):
        try:
            j(coin, r, got, t)
        except Exception:                               # noqa: BLE001 — one market's failure never stops the pass
            logging.exception("trade ideas: %s not judged", coin)

    def flush():
        try:
            j.flush()
        except Exception:                               # noqa: BLE001 — kept pending, written by the next pass
            logging.exception("trade ideas: the book not written at the pass's end")
    hook.born, hook.ended, hook.late, hook.flush = j.born, j.ended, j.late, flush
    return hook


if __name__ == "__main__":
    sys.exit(main())
