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
from openinterests.research.momentum_breakout import capture  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402
from openinterests.research.strategies import daily_cache, engine  # noqa: E402


#: AFTER MOMENTUM'S DETECTION (review, 2026-10-09): the timer starts two minutes after the close;
#: the engine waits for the detection's record of this close until OI_WAIT_DETECTION_S after the close
#: (set by its unit; none by default), then reads anyway —
#: the read budget is the VPS's one shared pacer either way (candles.SharedPacer).
#: A DEADLINE FROM THE CLOSE, NEVER A DURATION FROM THE START (objection on #1008, Vincent, 2026-10-18): a wait
#: as long as the unit's timeout left no time to judge, and each retry waited as long again; a retry now judges
#: at once, and an hour that is not a 4h close never waits
POLL_S = 10
H = 3_600_000
H4 = 4 * H


def wait_budget_s(now_s: float, wait_s: int) -> float:
    """The seconds left to wait for Momentum's detection: until `wait_s` after this hour's close when it is a 4h
    close, none at any other hour."""
    hour_ms = int(now_s * 1000) // H * H
    return max(0.0, hour_ms / 1000 + wait_s - now_s) if hour_ms % H4 == 0 else 0.0


def detection_done(root, close_ms: int) -> bool:
    from openinterests.research.momentum_breakout import detect
    return (Path(root) / "scans" / f"scan-{detect.scan_id(close_ms - H4)}.json").exists()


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
    sleep = seams.get("sleep", time.sleep)
    if argv == ["--requests"]:
        return _requests(root, clock=clock, sleep=sleep, seams=seams, approval=environ.get("OI_APPROVAL_DIR") or None)
    close_ms = int(clock() * 1000) // H4 * H4
    #: THE PASS IN PROGRESS FROM THE UNIT'S START, the wait for Momentum's detection included (2026-10-15)
    engine.begin_pass(root, now_ms=int(clock() * 1000))
    waited = 0
    budget = wait_budget_s(clock(), int(environ.get("OI_WAIT_DETECTION_S") or 0))
    while not detection_done(root, close_ms) and waited < budget:
        sleep(POLL_S)
        waited += POLL_S
    after = detection_done(root, close_ms)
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
          + ("" if after else f" — started without Momentum's detection record after {waited} s")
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
        from openinterests.research.spot import live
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
