#!/usr/bin/env python3
"""THE SIGNER'S PAGE ON THE VPS (Testnet switch, `57-beta-mainnet-cadrage/BASCULE-TESTNET.md` §3 point 2) — its two
committed files (`openinterests.orders.signer`), on 127.0.0.1 only:

    OI_PUBLIC_ORIGIN=… OI_SIGNER_ORIGIN=… OI_TRADING=testnet OI_NETWORK=testnet \\
        python3 scripts/machine/signer_server.py --port 8791

The agent key is born, kept and used in this page, an origin apart from the app's (beta Mainnet mandate §5); the app's
pages frame it. On the Testnet copy, read through the SSH tunnel, the two origins are `http://localhost:8787` and
`http://localhost:<port>` (`deploy/dashboard-tunnel.sh` carries both); outside this machine `signer.origin` asks https on
another host (security review 2026-11-18, M3). No start unless the settings are the desk's: the signer's origin apart
from the app's, its port the one served here, the trading network the one the units declare (I4). It holds no key,
reads no file but its two, writes nothing, answers anything else 404."""
from __future__ import annotations

import argparse
import logging
import os
import signal
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.account import routes  # noqa: E402
from openinterests.orders import signer  # noqa: E402

log = logging.getLogger("signer")


def settings(port: int, environ=None) -> "tuple[str, str]":
    """(the app's origin, the signer's), as the desk reads them — or ValueError: the signer's origin not apart from the
    app's (`signer.origin`), no trading network or another than the units' (`signer.files`), or, on this machine, an
    origin whose port is not the one served (the tunnel carries the same port on both ends: a page framing another port
    would find nothing, or someone else's)."""
    env = os.environ if environ is None else environ
    app, own = routes.public_origin(env), signer.origin(env)
    signer.files(app, env)
    host, _, at = own.split("://", 1)[1].partition(":")
    if host in signer.LOCAL and at != str(port):
        raise ValueError(f"{signer.ENV}={own!r} is not served here: this process serves 127.0.0.1:{port}")
    return app, own


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--port", type=int, default=8791)
    args = a.parse_args(argv)
    app, own = settings(args.port)
    server = signer.serve(args.port, app)
    log.info("signer %s on 127.0.0.1:%s, framed by %s", own, args.port, app)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    try:
        while not stop.wait(60):
            pass
    except KeyboardInterrupt:
        pass
    server.shutdown()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
