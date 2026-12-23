#!/usr/bin/env python3
"""RAISE THE STOP (framing `openinterests-reviews/111-raise-stop`): the long service of `spotting.stop_watch`.

    OI_NETWORK=mainnet OI_MOMENTUM_DIR=/var/lib/openinterests/momentum-breakout OI_TG_TOKEN_AGENT=… OI_TG_CHAT_AGENT=… \\
        python scripts/machine/stop_watch.py

Follows the open trades of the accounts spotting checks and sends one message, « Move stop to entry », when an intraday
one touches +1R with its stop still on the loss side; on Testnet it computes and notes, with no Telegram call. Public
reads only, no key, no order. Runs until SIGTERM (exit 0); 1 when Mainnet cannot send, 2 when refused (a key beside it,
no network, no folder)."""
from __future__ import annotations

import logging
import os
import signal
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

#: A VARIABLE NAMING A KEY STOPS IT (`hl_flow`'s rule: Machine's approval chain never loaded beside a long service)
KEY_MOTIFS = ("PRIVATE", "SECRET", "_KEY", "MNEMONIC", "SEED")
#: THE SERVED PRODUCT'S ADDRESS OF EACH NETWORK (`spotting.py`'s ORIGINS); `OI_PUBLIC_ORIGIN` first
ORIGINS = {"mainnet": "https://app.openinterests.trade", "testnet": "https://testnet.openinterests.trade"}


def main(environ=None, *, watch=None) -> int:
    environ = os.environ if environ is None else environ
    suspects = sorted(n for n in environ if any(m in n.upper() for m in KEY_MOTIFS))
    if suspects or not environ.get("OI_MOMENTUM_DIR"):
        print(f"refused: {f'environment carries {suspects}' if suspects else 'missing OI_MOMENTUM_DIR'}", file=sys.stderr)
        return 2
    from openinterests.execution import network
    try:
        net = network.current(environ)
    except network.NetworkUnset as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    from openinterests.market import ws
    from openinterests.spotting import send as sd, stop_watch as sw
    token = environ.get(sd.TOKEN_ENV)
    if net == "mainnet" and not token:
        print(f"Mainnet cannot send: {sd.TOKEN_ENV} missing", file=sys.stderr)
        return 1
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stopping = []
    try:
        signal.signal(signal.SIGTERM, lambda *_a: stopping.append(1))
    except ValueError:                                  # not the main thread (tests)
        pass
    root, host = environ["OI_MOMENTUM_DIR"], urlsplit(network.WEBSOCKETS[net]).hostname
    ask = sw.reader(root, net, clock=time.time, sleep=time.sleep)
    (watch or sw.Watch)(root, net, environ, ask=ask, prices=sw.Prices(ask, connect=lambda: ws.connect(host=host)),
                        base=environ.get("OI_PUBLIC_ORIGIN") or ORIGINS[net], token=token).run(lambda: bool(stopping))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
