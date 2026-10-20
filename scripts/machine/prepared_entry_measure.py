#!/usr/bin/env python3
"""THE PREPARED ENTRY'S MEASUREMENT WITHOUT A FILL (Mainnet readiness plan, M3, lot P1) — under Vincent's GO only.

    OI_NETWORK=testnet HL_ACCOUNT_ADDRESS=… HL_AGENT_KEY=… \\
        python scripts/machine/prepared_entry_measure.py --coin ETH --price 1500 --size 0.01 --stop 1400 \\
            --out /var/lib/openinterests/momentum-breakout/testnet/measure-p1.jsonl

It establishes what the documentation does not say, on Testnet, before any prepared order is used: the margin a
resting order reserves (`withdrawable` before and after the placing), the attached child's `oid` and status before a
fill (`orderStatus(cloid)`, raw), and the child's fate when WE cancel the parent. One limit Gtc FAR from the price,
sent exactly as the port sends a prepared limit (`approved_order._grouped`, `normalTpsl`), read, then cancelled, read
again. Every reading is written RAW to an append-only journal: the measurement is the readings, never a summary.

What it refuses: any network but Testnet; a price that is not far (at least `FAR` from the mid read now, on the side
that does not fill: under it for a buy, above it for a sell); a stop on the wrong side of the price. A far order CAN
still fill (a gap suffices): the GO says it, the trader runs, and a fill would be a position — this script does not
manage it, it says it and stops. While the order rests, the trader sees an order it did not place on that market and
holds it undetermined (no new entry there) until the cancel is read: choose a market no plan is on.

It is not a trading path: no sheet, no approval, no Telegram. Its cloids are derived from its own name, never a
strategy's. Exit 0 measured, 2 refused before any order, 3 an outcome to look at (unknown, filled, cancel unread).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.execution import ExecutionRefusal, TransportUnavailable, client_id  # noqa: E402
from openinterests.research.machine.l4.approved_order import (GROUPING, GTC, _grouped,  # noqa: E402
                                                              _grouped_answer)
from openinterests.research.machine.wiring import Wiring  # noqa: E402
from openinterests.research.momentum_breakout import network  # noqa: E402

NAME = "prepared-entry-measure"
#: FAR FROM THE PRICE: at least 20 % from the mid read before the placing — a margin against a fill, not a guarantee
FAR = 0.20
WAIT_S = 60


class Refused(Exception):
    """Refused before any order."""


def _check(side_buy: bool, price: float, stop: float, mid: float) -> None:
    if not (mid > 0 and price > 0 and stop > 0):
        raise Refused(f"unreadable: mid {mid!r}, price {price!r}, stop {stop!r}")
    far = price <= mid * (1 - FAR) if side_buy else price >= mid * (1 + FAR)
    if not far:
        raise Refused(f"price {price} is not far: a {'buy' if side_buy else 'sell'} rests at least {FAR:.0%} "
                      f"{'under' if side_buy else 'above'} the mid {mid}")
    if (stop >= price) if side_buy else (stop <= price):
        raise Refused(f"stop {stop} on the wrong side of the price {price}")


def measure(transport, *, coin, side_buy, price, size, stop, out: Path, clock=time.time, sleep=time.sleep,
            wait_s=WAIT_S) -> int:
    """Place, read, cancel, read — every reading appended raw to `out`."""
    account = transport.account_address
    out.parent.mkdir(parents=True, exist_ok=True)

    def note(step, **data):
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"step": step, "at_ms": int(clock() * 1000), **data}, default=str) + "\n")

    def reads(step, *cloids):
        note(step, clearinghouse=transport._info({"type": "clearinghouseState", "user": account}),
             open_orders=transport._info({"type": "frontendOpenOrders", "user": account}),
             statuses={c: transport._info({"type": "orderStatus", "user": account, "oid": c}) for c in cloids})

    mids = transport._info({"type": "allMids"})
    mid = float(mids.get(coin, 0)) if isinstance(mids, dict) else 0.0
    _check(side_buy, price, stop, mid)
    boundary = int(clock())
    parent = client_id(NAME, coin, boundary, "open")
    child = client_id(NAME, coin, boundary, "attached_stop")
    ordre = {"cloid": parent, "coin": coin, "side": 1 if side_buy else -1, "qty": size, "limit_px": price,
             "tif": GTC}
    note("intent", network=transport.network, coin=coin, mid=mid, price=price, size=size, stop=stop,
         parent=parent, child=child, far=FAR)
    reads("before", parent, child)
    signer = transport._signing()
    signer.set_expires_after(None)
    try:
        raw = signer.bulk_orders(_grouped(ordre, {"cloid": child, "trigger_px": stop}), None, GROUPING)
    except Exception as exc:                                            # noqa: BLE001
        note("placed", outcome="unknown", why=f"{type(exc).__name__}")
        reads("after_unknown", parent, child)
        return 3
    answer = _grouped_answer(raw, child)
    note("placed", raw=raw, answer=answer)
    reads("resting", parent, child)
    sleep(wait_s)
    reads("resting_later", parent, child)
    filled = any(isinstance(s, dict) and "filled" in s
                 for s in ((raw.get("response") or {}).get("data") or {}).get("statuses", [])) \
        if isinstance(raw, dict) else False
    cancel = transport.cancel(parent, coin)
    note("cancel", answer=cancel)
    sleep(5)
    reads("after_cancel", parent, child)
    return 3 if answer.get("outcome") != "accepted" or filled or cancel.get("outcome") != "accepted" else 0


def main(argv=None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--coin", required=True)
    p.add_argument("--side", choices=("buy", "sell"), default="buy")
    p.add_argument("--price", type=float, required=True)
    p.add_argument("--size", type=float, required=True)
    p.add_argument("--stop", type=float, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    try:
        if network.current(environ) != network.TESTNET:
            raise Refused("this measurement runs on Testnet only")
        transport = Wiring(network=network.TESTNET, account_address=environ.get("HL_ACCOUNT_ADDRESS")).transport
        code = measure(transport, coin=a.coin, side_buy=a.side == "buy", price=a.price, size=a.size, stop=a.stop,
                       out=a.out)
    except (Refused, ExecutionRefusal, TransportUnavailable, network.NetworkUnset) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(f"measured ({'look at the journal' if code else 'ok'}): {a.out}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
