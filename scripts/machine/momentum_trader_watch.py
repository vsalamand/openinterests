#!/usr/bin/env python3
"""ONE LOOK OF THE TESTNET TRADER'S WATCH — every minute, without any key.

    OI_MOMENTUM_DIR=… OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
        python scripts/machine/momentum_trader_watch.py [--dry-run]

When the trader stopped answering (a reboot of the VPS takes its key away),
it reads the Testnet account publicly and says once what is held and
whether a stop protects it; once more when the trader runs again
(`momentum_breakout/watch.py`). It refuses to run next to anything that
names a key. `--dry-run` prints instead of sending. Exit 2 when refused.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.l4.service import testnet_reader  # noqa: E402
from openinterests.research.machine.l4.telegram_transport import TransportTelegram  # noqa: E402
from openinterests.research.momentum_breakout import watch  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402

NAMES = ("OI_MOMENTUM_DIR", "OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT")


def main(argv=None, environ=None, *, transport=None, read=None, clock=time.time) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        missing = [n for n in NAMES if not environ.get(n)]
        if missing:
            raise PilotRefusal(f"missing {missing}")
        chat = int(environ["OI_TG_CHAT_AGENT"])
    except (PilotRefusal, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    if "--dry-run" in argv:
        send = print
    else:
        telegram = transport or TransportTelegram()

        def send(text):
            telegram.send_message(environ["OI_TG_TOKEN_AGENT"], chat, text, html=True)
    said = watch.run(environ["OI_MOMENTUM_DIR"], read=read or testnet_reader(), send=send,
                     now_ms=int(clock() * 1000))
    print("watch: " + ("message sent" if said else "nothing to say"), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
