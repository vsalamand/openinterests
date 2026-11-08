"""TESTNET TRIALS, BOUNDED — what Hyperliquid does that no document says, measured once on Testnet before a feature is
built on it (manual trade mandate §0decies: « la modification native si un essai Testnet montre que le stop attaché suit
l'ordre »).

    systemd-run --wait --pipe --collect -p EnvironmentFile=/run/openinterests-momentum/testnet.env \\
        -p WorkingDirectory=/root/openinterests /root/openinterests/.venv/bin/python \\
        scripts/machine/testnet_trial.py modify-attached --coin ETH

The key reaches the process from the trader's own EnvironmentFile through systemd — never read, printed or written
here. Its bounds are in the code, not in a flag: Testnet only; a market holding no order and no position of the
account; every order at most $20 and at least 20 % from the price (it never fills); every order of the trial cancelled
at the end, whatever happened; a report of what the exchange answered and held — prices, sizes, statuses — never a
secret. It refuses rather than guesses."""
from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
from datetime import datetime, timezone
from decimal import ROUND_DOWN, Decimal as D
from pathlib import Path

NETWORK = "testnet"
MAX_NOTIONAL = D("20")
TARGET_NOTIONAL = D("12")
AWAY = D("0.80")                    # a buy limit at 80 % of the price at most: 20 % away, never filled
STOP_UNDER = D("0.95")              # the attached stop 5 % under the limit
TRIAL_PREFIX = "0x7e57"             # every trial order's client id starts so: ours, and only ours, cancelled
REPORTS = Path("/var/lib/openinterests/momentum-breakout/testnet/trials")


class Refused(Exception):
    """A bound not met: nothing sent."""


def _cloid() -> str:
    return TRIAL_PREFIX + secrets.token_hex(14)


def _px(x: D, sz_decimals: int, *, up: bool) -> D:
    """A price Hyperliquid accepts: five significant figures, at most 6 − szDecimals decimals (perps)."""
    from openinterests.research.momentum_breakout import testnet as tn
    return D(str(tn.representable_price(float(x), side=tn.SELL if up else tn.BUY, sz_decimals=sz_decimals, ecart=D(0))))


def _sz(notional: D, px: D, sz_decimals: int) -> D:
    step = D(1).scaleb(-sz_decimals)
    return (notional / px).quantize(step, rounding=ROUND_DOWN)


def _ours(orders: list, coin: str) -> list:
    return [o for o in orders if o.get("coin") == coin and str(o.get("cloid") or "").startswith(TRIAL_PREFIX)]


def _seen(orders: list, coin: str) -> list:
    keep = ("oid", "cloid", "isTrigger", "triggerPx", "limitPx", "sz", "origSz", "reduceOnly", "orderType", "side",
            "isPositionTpsl", "children")
    return [{k: o.get(k) for k in keep if k in o} for o in orders if o.get("coin") == coin]


def modify_attached(ex, info, *, account: str, coin: str, network: str, pause=lambda: time.sleep(2)) -> dict:
    """A limit buy with its attached stop (normalTpsl, the product's own grouping), far under the price; then
    Hyperliquid's modify on the parent (price and size), then on the child; each answer and the book read after it;
    then everything of the trial cancelled. Returns what was answered and held."""
    if network != NETWORK:
        raise Refused(f"network {network!r}: a trial runs on Testnet only")
    meta = info({"type": "meta"})["universe"]
    szd = next((int(a["szDecimals"]) for a in meta if a["name"] == coin), None)
    if szd is None:
        raise Refused(f"{coin} is not a Testnet perp")
    state = info({"type": "clearinghouseState", "user": account})
    if any(p["position"]["coin"] == coin and D(str(p["position"]["szi"])) != 0 for p in state.get("assetPositions", [])):
        raise Refused(f"the account holds a position on {coin}: nothing sent")
    if [o for o in info({"type": "frontendOpenOrders", "user": account}) if o.get("coin") == coin]:
        raise Refused(f"the account has an order on {coin}: nothing sent")
    mark = D(str(info({"type": "allMids"})[coin]))
    l1 = _px(mark * AWAY, szd, up=False)
    s1 = _px(l1 * STOP_UNDER, szd, up=False)
    z1 = _sz(TARGET_NOTIONAL, l1, szd)
    l2 = _px(mark * (AWAY - D("0.02")), szd, up=False)
    z2 = _sz(TARGET_NOTIONAL + D("4"), l2, szd)
    s2 = _px(l2 * STOP_UNDER, szd, up=False)
    for px, sz in ((l1, z1), (l2, z2)):
        if not sz > 0 or px * sz > MAX_NOTIONAL or px > mark * AWAY:
            raise Refused(f"bounds not met at {px} × {sz} (price {mark}): nothing sent")
    from hyperliquid.utils.types import Cloid
    parent, child = _cloid(), _cloid()
    report = {"network": network, "coin": coin, "mark": str(mark), "steps": []}

    def step(name, answer):
        pause()
        report["steps"].append({"step": name, "answer": answer, "book": _seen(
            info({"type": "frontendOpenOrders", "user": account}), coin)})
    try:
        step("place limit + attached stop", ex.bulk_orders([
            {"coin": coin, "is_buy": True, "sz": float(z1), "limit_px": float(l1), "order_type": {"limit": {"tif": "Gtc"}},
             "reduce_only": False, "cloid": Cloid.from_str(parent)},
            {"coin": coin, "is_buy": False, "sz": float(z1), "limit_px": float(s1),
             "order_type": {"trigger": {"triggerPx": float(s1), "isMarket": True, "tpsl": "sl"}},
             "reduce_only": True, "cloid": Cloid.from_str(child)}], None, "normalTpsl"))
        step(f"modify parent → {l2} × {z2}", ex.modify_order(
            Cloid.from_str(parent), coin, True, float(z2), float(l2), {"limit": {"tif": "Gtc"}}, reduce_only=False,
            cloid=Cloid.from_str(parent)))
        step(f"modify child → trigger {s2} × {z2}", ex.modify_order(
            Cloid.from_str(child), coin, False, float(z2), float(s2),
            {"trigger": {"triggerPx": float(s2), "isMarket": True, "tpsl": "sl"}}, reduce_only=True,
            cloid=Cloid.from_str(child)))
    finally:
        #: EVERYTHING OF THE TRIAL CANCELLED, whatever happened — by the book read now, ours only
        for o in _ours(info({"type": "frontendOpenOrders", "user": account}), coin):
            try:
                ex.cancel(coin, int(o["oid"]))
            except Exception as exc:                        # noqa: BLE001 — said in the report, never hidden
                report.setdefault("cancel_errors", []).append(f"{o.get('oid')}: {type(exc).__name__}")
        pause()
        left = _ours(info({"type": "frontendOpenOrders", "user": account}), coin)
        state = info({"type": "clearinghouseState", "user": account})
        held = [p["position"]["szi"] for p in state.get("assetPositions", []) if p["position"]["coin"] == coin]
        report["after"] = {"trial_orders_left": _seen(left, coin), "position": held}
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="trial", required=True)
    m = sub.add_parser("modify-attached")
    m.add_argument("--coin", default="ETH")
    args = parser.parse_args(argv)
    if os.environ.get("OI_NETWORK", NETWORK) != NETWORK:
        print(json.dumps({"refused": "OI_NETWORK is not testnet"}))
        return 2
    from openinterests.research.machine.hl_transport import ACCOUNT_ENV, _SignedTransport
    transport = _SignedTransport(NETWORK)
    account = os.environ.get(ACCOUNT_ENV) or ""
    if not account:
        print(json.dumps({"refused": f"${ACCOUNT_ENV} absent"}))
        return 2
    try:
        report = modify_attached(transport._signing(), transport._info, account=account, coin=args.coin,
                                 network=transport.network)
    except Refused as exc:
        print(json.dumps({"refused": str(exc)}))
        return 3
    report["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    text = json.dumps(report, indent=1, default=str)
    try:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / f"{report['at'].replace(':', '')}-modify-attached.json").write_text(text + "\n")
    except OSError:
        pass
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
