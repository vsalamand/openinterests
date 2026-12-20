#!/usr/bin/env python3
"""THE NIGHT, ONE RUN — epic-pre-order-review, technical design 2.3.0, AD-81 and AD-83 (`openinterests.coach.night`).

    OI_NETWORK=mainnet OI_MOMENTUM_DIR=/var/lib/openinterests-mainnet/momentum-breakout python scripts/machine/night.py

Run at 00:20 UTC by `openinterests-night.timer`. Per account of the network's data root, a complete history insights
pass and the review sessions' outcomes; per person (`deploy/person.json`), the replays of the originals still running
and the outcomes register, the effects, the candidates, the next catalogue version, the week's and the month's files.
Hyperliquid read as the background reader « night » within the background readers' one ceiling. Places no order, signs
nothing, holds no key, never deletes. Exit 0 on a run, 1 when a person failed, 2 when refused."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402


def main(environ=None, *, clock=time.time, sleep=time.sleep, read=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
        from openinterests.execution import network
        net = network.current(environ)
    except Exception as exc:                            # noqa: BLE001 — refused: a key, a root or a network missing
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    from openinterests.coach import night
    root = environ["OI_MOMENTUM_DIR"]
    measures = None
    if read is None:
        read, measures = night.paced(root, net, clock=clock, sleep=sleep)
    start = clock()
    got = night.run(root, net, now_ms=int(clock() * 1000), read=read)
    print(f"night: {round(clock() - start, 1)} s" + (f", weight {measures()['weight']}" if measures else ""),
          flush=True)
    failed = [p for p, said in got["persons"].items() if "failed" in said]
    if failed:
        print(f"night: failed for {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
