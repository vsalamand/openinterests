#!/usr/bin/env python3
"""THE STRATEGY EDITOR'S PROCESS (mandate §3, lot 5) — the single admin's writes on the
strategy store and the previews, as a JSON API on 127.0.0.1 only:

    OI_MOMENTUM_DIR=… python3 scripts/machine/strategy_editor.py --port 8790

The dashboard's server forwards `/api/strategies/…` to it (`--strategies 8790`). At
start, Momentum's versions are exported into the store once. It writes drafts and
versions under `<OI_MOMENTUM_DIR>/strategies/` and nothing else; it runs no strategy,
issues no plan, sizes no order and sends no message; its previews read Hyperliquid's
public data under the VPS's shared pacer, one preview at a time. Its unit and the
dashboard's forwarding flag are a deployment decision of Vincent's (deploy/, draft).
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.momentum_breakout import candles as cd  # noqa: E402
from openinterests.research.momentum_breakout import record as rec  # noqa: E402
from openinterests.research.strategies import editor as ed  # noqa: E402
from openinterests.research.strategies import preview as pv  # noqa: E402
from openinterests.research.strategies import store  # noqa: E402

log = logging.getLogger("strategy-editor")


def previewer(root, *, clock=time.time, pacer=None, read=cd.read, contexts=None, oi_at=None):
    """The preview callable the API serves: {"id", "coins", "draft": bool, "version": n}."""
    lock = threading.Lock()
    from openinterests.research.momentum_breakout import capture

    def run(body: dict) -> dict:
        ident = str(body.get("id") or "")
        coins = [str(c) for c in (body.get("coins") or [])][:pv.MAX_INSTRUMENTS + 1]
        versions = store.versions(root, ident)
        draft = store.draft(root, ident)
        if body.get("draft"):
            if draft is None:
                raise ed.Refused(f"{ident} has no draft")
            doc, base = draft, next((v for v in versions if v["version"] == draft["from_version"]), None)
        else:
            n = int(body.get("version") or (versions[-1]["version"] if versions else 0))
            doc = next((v for v in versions if v["version"] == n), None)
            if doc is None:
                raise ed.Refused(f"{ident} has no version {n}")
            base = None
        cap = rec.read_capital(root)
        capital = None if cap is None else {"base": "reference", "amount": cap["reference_usd"], "at": cap["set_at"]}
        if not lock.acquire(blocking=False):
            raise ed.Refused("a preview is already running — try again in a moment")
        try:
            return pv.run({k: v for k, v in doc.items() if k != "sha256"}, coins, root=root,
                          now_ms=int(clock() * 1000), base=base, capital=capital, read=read,
                          contexts=contexts or capture.read, pacer=pacer, oi_at=oi_at)
        except ValueError as exc:
            raise ed.Refused(str(exc)) from None
        finally:
            lock.release()
    return run


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=8790)
    args = a.parse_args(argv)
    root = Path(os.environ["OI_MOMENTUM_DIR"])
    written = store.seed(root)
    log.info("strategy store at %s; Momentum versions exported: %s", root / store.ROOT_NAME, written or "none new")
    api = ed.handler(ed.Editor(root), preview=previewer(root, pacer=cd.pacer_for(root, "strategy-editor")))
    log.info("strategy editor on 127.0.0.1:%s", args.port)
    ThreadingHTTPServer(("127.0.0.1", args.port), api).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
