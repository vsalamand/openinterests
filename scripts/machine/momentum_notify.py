#!/usr/bin/env python3
"""ONE RUN OF THE MOMENTUM BREAKOUT NOTIFIER — plans in the existing Telegram
approval flow (mandate §7, §11).

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
    OI_APPROVAL_DIR=… OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
        python scripts/machine/momentum_notify.py

Run every minute by a timer, apart from the pilot's second. Proposes the
plans the reference follow has taken, reads back the decisions, closes the
intentions, notifies a taken trade's +2R and outcome. It places no order and
refuses to run next to anything that names a key. Exit 0 on a run (even one
that found the registry busy: the next run retries), 2 when refused.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.l4.telegram_transport import TransportTelegram  # noqa: E402
from openinterests.research.momentum_breakout.notify import Notifier  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402

NAMES = ("OI_MOMENTUM_DIR", "OI_APPROVAL_DIR", "OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT")


def dashboard_url(environ) -> "str | None":
    """The Journal's address for the messages' link: OI_DASHBOARD_URL, else
    the pilot's own (paper.env), else none."""
    return environ.get("OI_DASHBOARD_URL") or environ.get("OI_PAPER_DASHBOARD_URL") or None


def _pages_now(environ, now_ms):
    """Writes Markets and the new trade pages into the dashboard's site, with Testnet's marks — or None when the
    site is unknown (the minute's render then writes them)."""
    site = environ.get("OI_PAPER_SITE") or (environ.get("OI_PAPER_DIR") and str(Path(environ["OI_PAPER_DIR"]) / "site"))
    if not site:
        return None

    def render():
        from openinterests.research import recommendations_telegram as rt
        from openinterests.research.momentum_breakout import pages as mp
        from openinterests.research.strategies import trade_top, words
        meta, ctxs = rt._testnet_reader()({"type": "metaAndAssetCtxs"})
        marks = {a["name"]: c["markPx"] for a, c in zip(meta["universe"], ctxs) if c.get("markPx")}
        mp.write_now(environ["OI_MOMENTUM_DIR"], site, now_ms=now_ms, approval_dir=environ["OI_APPROVAL_DIR"],
                     marks=marks, label=lambda e: (words.LABELS.get(e) or (e,))[0], top=trade_top.tops)
    return render


def main(environ=None, *, transport=None, clock=None, pictures=None) -> int:
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        missing = [n for n in NAMES if not environ.get(n)]
        if missing:
            raise PilotRefusal(f"missing {missing}")
        try:
            chat = int(environ["OI_TG_CHAT_AGENT"])
        except ValueError:
            raise PilotRefusal("OI_TG_CHAT_AGENT is not a chat id") from None
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    kwargs = {} if clock is None else {"clock": clock}
    notifier = Notifier(root=environ["OI_MOMENTUM_DIR"], approval_dir=environ["OI_APPROVAL_DIR"],
                        transport=transport or TransportTelegram(),
                        jeton=environ["OI_TG_TOKEN_AGENT"], chat=chat,
                        dashboard_url=dashboard_url(environ), **kwargs)
    out = notifier.run()
    #: EVERY STRATEGY'S RECOMMENDATIONS ON THE SAME PATH (Vincent, 2026-10-10): a list per pass,
    #: each card opened on demand by the approval service
    from openinterests.research import recommendations_telegram as rt
    from openinterests.research.momentum_breakout import chart
    try:
        now_ms = int(notifier.clock() * 1000)
        r = rt.Notifier(root=environ["OI_MOMENTUM_DIR"], approval_dir=environ["OI_APPROVAL_DIR"],
                        transport=notifier.transport, jeton=environ["OI_TG_TOKEN_AGENT"], chat=chat,
                        now_ms=now_ms, url=dashboard_url(environ),
                        render=_pages_now(environ, now_ms), pictures_wait_s=rt.PICTURES_WAIT_S,
                        pictures=pictures or chart.PicturesUnit()).run()
        print("recommendations: " + ", ".join(f"{k} {len(v)}" for k, v in r.items()), flush=True)
    except Exception as exc:                                # noqa: BLE001 — Momentum's run is not held back
        print(f"recommendations: not sent this run ({type(exc).__name__}: {str(exc)[:200]})", file=sys.stderr)
    print("momentum notify: " + ", ".join(
        f"{k} {len(v)}" for k, v in out.items() if isinstance(v, list))
        + (f"; registry busy, retried next run" if out["busy"] else ""), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
