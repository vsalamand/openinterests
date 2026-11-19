#!/usr/bin/env python3
"""THE RECOMMENDATIONS' NOTIFIER, ONE RUN — every strategy's, Momentum's included (timeframe mandate §5, lot 6).

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
    OI_APPROVAL_DIR=… OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
        python scripts/machine/recommendations_notify.py

Run every minute by its timer, and after each pass of the engine and each run of the cards' pictures — one unit,
which systemd never runs twice at once. A list per pass of an active strategy, each recommendation proposed on it
(`recommendations_telegram.Notifier`), the lists kept up to date, the trade pages written before the buttons. It
places no order and refuses to run next to anything that names a key. Exit 0 on a run, 2 when refused.

THE ONE NOTIFIER (lot 6): Momentum's own notifier — its detection's plans, every one closed — is retired with the
detection; its run carried this one, which now runs alone."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.l4.telegram_transport import TransportTelegram  # noqa: E402
from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402

NAMES = ("OI_MOMENTUM_DIR", "OI_APPROVAL_DIR", "OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT")


def dashboard_url(environ) -> "str | None":
    """The dashboard's address for the messages' links: OI_DASHBOARD_URL, else the pilot's own (paper.env), else
    none."""
    return environ.get("OI_DASHBOARD_URL") or environ.get("OI_PAPER_DASHBOARD_URL") or None


def _pages_now(environ, now_ms):
    """Writes Markets and the new trade pages into the dashboard's site, with Testnet's marks — or None when the
    site is unknown (the minute's render then writes them)."""
    site = environ.get("OI_PAPER_SITE") or (environ.get("OI_PAPER_DIR") and str(Path(environ["OI_PAPER_DIR"]) / "site"))
    if not site:
        return None

    def render():
        from openinterests.research import recommendations_telegram as rt
        from openinterests.app import pages as mp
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
        from openinterests.account import files as account_files
        try:
            operator = account_files.operator(environ["OI_MOMENTUM_DIR"])
        except ValueError as exc:
            raise PilotRefusal(str(exc)) from None
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    #: NO OPERATOR, NOTHING TO NOTIFY (load bench L1, 2026-11-17): a fresh environment has no trader, so no account
    #: configured — its normal first state, said once a run, never a failure every minute nor a message to anyone
    if not operator:
        print("recommendations: no operator account configured — nothing notified", flush=True)
        return 0
    #: THE NOTIFIER NAMES THE OPERATOR'S ACCOUNT, ITS FOLLOWS AND ITS PROFILE WITH IT (plan A2, lot L2; plan A4 §5)
    with account_files.acting(environ["OI_MOMENTUM_DIR"], operator):
        from openinterests.research import recommendations_telegram as rt
        from openinterests.research.momentum_breakout import chart
        now_ms = int((clock or time.time)() * 1000)
        transport = transport or TransportTelegram()
        #: THE TRADE IDEAS' RECAPS FIRST (Trade Ideas mandate §5.6): their own « notified » trace, never twice; a failure is
        #: said and never stops the recommendations' run
        from openinterests.research import ideas
        try:
            from openinterests.research.momentum_breakout import network
            from openinterests.app import pages
            #: ONLY WHAT THE ORDER'S NETWORK TRADES (independent review, UX-I2): on Testnet its listing; unread, every idea
            traded = pages._testnet_listing(environ["OI_MOMENTUM_DIR"], now_ms) if network.shown() else None
            sent = ideas.notify(environ["OI_MOMENTUM_DIR"], now_ms=now_ms, url=dashboard_url(environ),
                                approval_dir=environ["OI_APPROVAL_DIR"], traded=traded,
                                send=lambda text: transport.send_message(environ["OI_TG_TOKEN_AGENT"], chat, text, html=True))
            if sent:
                print(f"trade ideas: {len(sent)} in a recap", flush=True)
        except Exception as exc:                            # noqa: BLE001
            print(f"trade ideas: not sent this run: {exc}", file=sys.stderr, flush=True)
        out = rt.Notifier(root=environ["OI_MOMENTUM_DIR"], approval_dir=environ["OI_APPROVAL_DIR"],
                          transport=transport, jeton=environ["OI_TG_TOKEN_AGENT"], chat=chat,
                          now_ms=now_ms, url=dashboard_url(environ), render=_pages_now(environ, now_ms),
                          pictures_wait_s=rt.PICTURES_WAIT_S, pictures=pictures or chart.PicturesUnit()).run()
        print("recommendations: " + ", ".join(f"{k} {len(v)}" for k, v in out.items()), flush=True)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
