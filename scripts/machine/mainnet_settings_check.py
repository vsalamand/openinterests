#!/usr/bin/env python3
"""THE MAINNET SETTINGS, JUDGED BY THE CODE THAT READS THEM (deploy/mainnet-env.sh) — run by the frozen release's Python. It reads the
settings' functions of `orders.signer` and `orders.relay`, builds nothing, holds no key — and lives here, never under
deploy/ (tests/test_orders_actions.py):

    RELEASE/.venv/bin/python RELEASE/scripts/machine/mainnet_settings_check.py RELEASE /etc/…/mainnet.env mainnet

Holds when: « session » mode without a trader; the public origin as the sign-in reads it; the signer's origin apart from
it — https, another host (security review M3); the network `mainnet`; and NO TRADING — no OI_TRADING in the file, and
the relay reads none (`orders.relay.network` is None). Exit 0 holds, 1 refused (said in its words)."""
from __future__ import annotations

import sys
from pathlib import Path


def check(release: Path, settings: Path, network: str) -> str:
    sys.path[:0] = [str(release / "src"), str(release / "scripts" / "machine")]
    import switch_preflight as P
    from openinterests.account import request, routes
    from openinterests.orders import relay, signer
    got = P.read_settings(settings)
    if network != "mainnet":
        raise P.Refused(f"the units declare {network!r}, not mainnet")
    if {"OI_TRADING", "OI_NETWORK"} & set(got):
        raise P.Refused("the settings name OI_TRADING or OI_NETWORK: trading is Vincent's GO, the network the units'")
    env = {**got, "OI_NETWORK": network}
    try:
        with P._environ(env):
            if request.mode() != request.SESSION or not request.no_trader():
                raise P.Refused("the settings do not say « session » mode without a trader")
            app, own = routes.public_origin(env), signer.origin(env)
            if relay.network(env) is not None:
                raise P.Refused("the relay reads a trading network")
    except ValueError as exc:
        raise P.Refused(str(exc)) from None
    return f"session, no trader; app {app}, signer {own}; network {network}, no trading"


def main(argv=None) -> int:
    release, settings, network = (argv or sys.argv[1:])[:3]
    try:
        print("ok       settings:", check(Path(release), Path(settings), network))
    except Exception as exc:                                         # noqa: BLE001 — unread is never « holds »
        print(f"REFUSED  settings: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
