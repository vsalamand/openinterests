#!/usr/bin/env python3
"""THE MOMENTUM BREAKOUT TESTNET TRADER — the long-running process.

    OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout \\
    OI_APPROVAL_DIR=… OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
    HL_ACCOUNT_ADDRESS=… HL_AGENT_KEY=… \\
        python scripts/machine/momentum_trader.py

THE NETWORK IS THE UNIT'S (Mainnet readiness plan, M1; ratified by Vincent 2026-10-19): `OI_NETWORK`, testnet or
mainnet, without a default (`network.current`). The Mainnet unit, ratified by Vincent, is the consent the transport
requires (`i_know_this_is_real`); only a GO naming Mainnet opens orders there. The trader does not start while the
other network still holds an open trade (`trader.open_elsewhere`). The agent key is read by the frozen transport only, never here,
never logged. The process opens the campaign only on Vincent's GO for this
code and the operator's disarming (`campaign.py`); without them it still
manages an open trade's protection, reduce-only, and sends no new order.

It is the approval registry's consumer, apart from the approval service
(which holds no key) and from the notifier (which never consumes a Testnet
order). Exit 2 when refused at start; SIGTERM stops it between two cycles.
"""
from __future__ import annotations

import logging
import os
import signal
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.execution import (ExecutionRefusal,  # noqa: E402
                                                      Executor, Journal)
from openinterests.research.machine.l4.telegram_transport import TransportTelegram  # noqa: E402
from openinterests.research.machine.wiring import Wiring  # noqa: E402
from openinterests.research.momentum_breakout import candles as cd  # noqa: E402
from openinterests.research.momentum_breakout import network  # noqa: E402
from openinterests.research.momentum_breakout import telegram as tg  # noqa: E402
from openinterests.research.momentum_breakout import trader as T  # noqa: E402

NAMES = ("OI_MOMENTUM_DIR", "OI_APPROVAL_DIR", "OI_TG_TOKEN_AGENT", "OI_TG_CHAT_AGENT",
         "HL_ACCOUNT_ADDRESS")
#: THE WITHDRAWAL THE GATE TRIES with the agent key when the campaign opens:
#: it must be REFUSED (the agent key is never the master key); 1 USDC, as
#: the canary's gate.
GATE_WITHDRAWAL_USDC = 1.0


def messages(telegram, jeton, chat):
    """The trader's two verbs on Telegram. `send` RETURNS THE MESSAGE'S ID, so
    that each stage of a trade edits its one message (Vincent, 2026-10-06:
    without it, SUI #17's four stages were four messages); `edit` rewrites it."""
    def send(text):
        return telegram.send_message(jeton, chat, text, html=True)["message_id"]

    def edit(message_id, text):
        telegram.edit_message_text(jeton, chat, message_id, text, html=True)
    return send, edit


def build(environ, *, telegram=None, signer=None, http=None, clock=time.time):
    """The trader, wired on the unit's network; `signer`/`http` are the tests' seams."""
    root = environ["OI_MOMENTUM_DIR"]
    net = network.current(environ)
    left = T.open_elsewhere(root, net)
    if left:
        raise ExecutionRefusal(f"{len(left)} trade(s) still open on {network.other(net)} ({', '.join(left)}): "
                               f"a position is managed on its own network — nothing is started on {net}")
    wiring = Wiring(network=net, account_address=environ["HL_ACCOUNT_ADDRESS"],
                    signer=signer, http=http, withdrawal_amount=GATE_WITHDRAWAL_USDC,
                    i_know_this_is_real=net == network.MAINNET,
                    journal_path=T.paths(root, net)["dir"] / "withdrawal-gate.jsonl")
    T.paths(root, net)["dir"].mkdir(parents=True, exist_ok=True)
    executor = Executor(Journal(T.paths(root, net)["journal"]), wiring.transport,
                        candidate=tg.STRATEGY_ID)
    telegram = telegram or TransportTelegram()
    jeton, chat = environ["OI_TG_TOKEN_AGENT"], int(environ["OI_TG_CHAT_AGENT"])

    send, edit = messages(telegram, jeton, chat)
    return T.Trader(root=root, approval_dir=environ["OI_APPROVAL_DIR"], executor=executor,
                    send=send, edit=edit, clock=clock, gate=wiring.gate,
                    pacer=cd.pacer_for(root, "trader"), agent_address=wiring.agent_address, network=net)


def main(environ=None) -> int:
    environ = os.environ if environ is None else environ
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [n for n in NAMES if not environ.get(n)]
    if missing:
        print(f"refused: missing {missing}", file=sys.stderr)
        return 2
    try:
        trader = build(environ)
    except (ExecutionRefusal, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    stop = []
    signal.signal(signal.SIGTERM, lambda *_a: stop.append(True))
    opening = trader.open_campaign()
    print(f"momentum trader on {network.current(environ)}: campaign "
          + ("open" if opening["open"] else f"closed ({opening['why']})"), flush=True)
    try:
        while not stop:
            try:
                trader.cycle()
            except Exception:                           # noqa: BLE001
                #: A CYCLE THAT FAILED (a read, a network error) is retried: the
                #: protections rest on Testnet, not in this process.
                logging.exception("trader cycle failed — retried")
            time.sleep(T.POLL_S)
    finally:
        trader.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
