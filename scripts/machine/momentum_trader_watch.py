#!/usr/bin/env python3
"""ONE LOOK OF THE TESTNET TRADER'S WATCH — every minute, without any key.

    OI_MOMENTUM_DIR=… [OI_ALERT_STATE=…] \\
        python scripts/machine/momentum_trader_watch.py [--dry-run]

When the trader stopped answering (a reboot of the VPS takes its key away),
it reads the Testnet account publicly and records once, in the incident
register, what is held and whether a stop protects it; once more when the
trader runs again (`momentum_breakout/watch.py`). Since 2026-11-03, on Testnet,
nothing is sent to Telegram (manual trade mandate §0septies.6); on Mainnet, as before. It refuses to run next to
anything that names a key. `--dry-run` prints instead. Exit 2 when refused.
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.l4.service import testnet_reader  # noqa: E402
from openinterests.research.machine.l4.telegram_transport import TransportTelegram  # noqa: E402
from openinterests.research.momentum_breakout import watch  # noqa: E402
from openinterests.research.paper.pilot import PilotRefusal, refuse_keys  # noqa: E402

NAMES = ("OI_MOMENTUM_DIR",)
#: THE INCIDENT REGISTER (manual trade mandate §0septies.6): the alerts' directory, as `momentum_unit_alert.py`
REGISTER_DIR = "/var/lib/openinterests/alerts"
UNIT = "openinterests-momentum-watch.service"


def main(argv=None, environ=None, *, transport=None, read=None, clock=time.time) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    try:
        refuse_keys(dict(environ))
        missing = [n for n in NAMES if not environ.get(n)]
        if missing:
            raise PilotRefusal(f"missing {missing}")
    except (PilotRefusal, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    if "--dry-run" in argv:
        send = print
    elif (environ.get("OI_NETWORK") or "").strip().lower() != "testnet":
        #: MAINNET'S PERIMETER KEPT (review of 726a5543): the watch says it on Telegram, as before
        telegram = transport or TransportTelegram()

        def send(text):
            telegram.send_message(environ["OI_TG_TOKEN_AGENT"], int(environ["OI_TG_CHAT_AGENT"]), text, html=True)
    else:
        #: A TRADER THAT STOPPED ANSWERING IS A TECHNICAL INCIDENT (Vincent, 2026-11-03, manual trade mandate
        #: §0septies.6): written to the register where it is analysed and followed to its resolution — never sent
        def send(text):
            plain = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("⚠️", "", 1).strip()
            reg = Path(environ.get("OI_ALERT_STATE") or REGISTER_DIR)
            reg.mkdir(parents=True, exist_ok=True)
            with (reg / "incidents.jsonl").open("a") as f:
                f.write(json.dumps({"at_ms": int(clock() * 1000), "unit": UNIT, "name": "Testnet trader watch",
                                    "result": "said", "error": None, "text": plain, "journal": []},
                                   ensure_ascii=False) + "\n")
    said = watch.run(environ["OI_MOMENTUM_DIR"], read=read or testnet_reader(), send=send,
                     now_ms=int(clock() * 1000))
    print("watch: " + ("incident recorded" if said else "nothing to say"), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
