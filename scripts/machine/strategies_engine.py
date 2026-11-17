"""THE DOCUMENT ENGINE, ONE PASS (activation mandate §2.2): run after each close — hourly since the timeframe
mandate (§4), a version before judged at the 4h close only.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout [OI_APPROVAL_DIR=/var/lib/openinterests/approval] \\
    python scripts/machine/strategies_engine.py

The approval's folder, when given, is read only, for the recommendations declined (`recommendations.outstanding`).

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
from openinterests.market import capture  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.market import daily_cache  # noqa: E402
from openinterests.research.strategies import engine  # noqa: E402


#: NO WAIT FOR MOMENTUM'S DETECTION (timeframe mandate §5, lot 6): the engine judges every strategy in service,
#: Momentum's v6 included, on its own reads — the detection is retired; the read budget is the VPS's one shared
#: pacer (candles.SharedPacer)


def main(argv=None, environ=None, **seams) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    clock = seams.get("clock", time.time)
    try:
        if argv not in ([], ["--requests"]):
            raise PilotRefusal("one argument at most, --requests: the engine judges the last 4h close")
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    root = environ["OI_MOMENTUM_DIR"]
    from openinterests.research.momentum_breakout import account_files
    #: THE ENGINE SIZES ON THE TRADER'S ACCOUNT'S PROFILE, ITS EVENTS WITH IT (plan A2, lot L2)
    with account_files.acting(root):
        return _main(root, argv, environ, clock, seams)


def _main(root, argv, environ, clock, seams) -> int:
    sleep = seams.get("sleep", time.sleep)
    if argv == ["--requests"]:
        return _requests(root, clock=clock, sleep=sleep, seams=seams, approval=environ.get("OI_APPROVAL_DIR") or None)
    #: THE PASS IN PROGRESS FROM THE UNIT'S START (2026-10-15)
    engine.begin_pass(root, now_ms=int(clock() * 1000))
    pacer = seams.get("pacer") or cd.pacer_for(root, "strategies", clock=clock, sleep=sleep)
    known = _ids(root)
    #: THE CLOSED DAILY CANDLES KEPT FOR THE DAY (2026-10-15): read once a day, the next day's appended
    read = daily_cache.reader(root, seams.get("read", cd.read))
    out = engine.pass_close(root, now_ms=int(clock() * 1000), read=read,
                            contexts=seams.get("contexts", capture.read), pacer=pacer, oi_at=seams.get("oi_at"),
                            approval=environ.get("OI_APPROVAL_DIR") or None, sleep=sleep)
    #: THE OBSERVED VERSIONS' RECORDS (lot 3), apart from the circuit's folder: written here, never by the engine
    if out.get("observed"):
        from openinterests.research import observed
        observed.write(root, out["observed"])
    print(f"close {out.get('close', out['close_ms'])}: {out['status']}"
          + (f", {out['issued']} recommendation(s) for {len(out['strategies'])} active strateg(ies)" if out["status"] == "done" else ""),
          flush=True)
    warm_spot(root, known, now_ms=int(clock() * 1000), get=seams.get("spot_get"))
    return 0


def _ids(root) -> set:
    return {r["id"] for r in engine.recommendations(root)}


def warm_spot(root, known: set, *, now_ms: int, get=None) -> None:
    """THE SPOT VALUES OF A NEW RECOMMENDATION'S MARKET, READ AS IT IS WRITTEN (2026-10-14): its page's first render
    finds them in the cache (`spot.live`); bounded and short (3 s a read, 15 s in all), a failure leaves them
    absent — the page then reads them itself. Never a reason for the pass to fail."""
    try:
        from openinterests.market.spot import live
        coins = sorted({r["instrument"] for r in engine.recommendations(root) if r["id"] not in known})
        if coins:
            live.read(root, coins, now_ms=now_ms, deadline=(time.monotonic, time.monotonic() + live.REFRESH_BUDGET_S),
                      **({"get": get} if get else {}))
    except Exception as exc:                            # noqa: BLE001
        print(f"spot values not read for the new recommendations: {type(exc).__name__}", file=sys.stderr, flush=True)


def _requests(root, *, clock, sleep, seams, approval=None) -> int:
    """SCAN NOW (Vincent, 2026-10-10): each request of the Builder, its strategy alone, on its markets, on the last close."""
    pacer = seams.get("pacer") or cd.pacer_for(root, "strategies", clock=clock, sleep=sleep)
    for req in engine.claim_requests(root):
        known = _ids(root)
        coins = [str(c) for c in (req.get("coins") or [])][:engine.MAX_SCAN]
        if not coins:
            print(f"scan now {req.get('strategy')}: refused, no market", flush=True)
            continue
        out = engine.scan_now(root, req.get("strategy", ""), coins, now_ms=int(clock() * 1000),
                              read=daily_cache.reader(root, seams.get("read", cd.read)),
                              contexts=seams.get("contexts", capture.read), pacer=pacer, oi_at=seams.get("oi_at"),
                              requested_at=req.get("requested_at"), telegram=req.get("telegram") is not False,
                              approval=approval, sleep=sleep)
        print(f"scan now {out['strategy']} on the close {out['close']}: "
              + (f"refused, {out['refused']}" if out.get("refused") else f"{out['issued']} recommendation(s)"), flush=True)
        warm_spot(root, known, now_ms=int(clock() * 1000), get=seams.get("spot_get"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
