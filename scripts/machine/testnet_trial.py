"""TESTNET TRIALS, BOUNDED — what Hyperliquid does that no document says, measured once on Testnet before a feature is
built on it (manual trade mandate §0decies: « la modification native si un essai Testnet montre que le stop attaché suit
l'ordre »).

    systemd-run --wait --pipe --collect -p EnvironmentFile=/run/openinterests-momentum/testnet.env \\
        -p WorkingDirectory=/root/openinterests /root/openinterests/.venv-trader/bin/python \\
        scripts/machine/testnet_trial.py modify-attached --coin ETH

The key reaches the process from the trader's own EnvironmentFile through systemd — never read, printed or written
here. Its bounds are in the code, not in a flag: Testnet only; a market holding no order and no position of the
account; every order at most $20 and at least 20 % from the price. At the end, whatever happened, what the book and
the account HOLD decides — never a cancel sent: the trial's orders cancelled and read again (three tries), a fill
closed reduce-only and read again. The outcome says it: « clean » (nothing of the trial left, no position),
« exposure » (orders or a position left, listed), « unknown » (not read) — and an error midway is said beside it. A
report of what the exchange answered and held, never a secret; a non-zero exit for anything but a clean, complete
trial."""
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

#: THE REPOSITORY'S PACKAGE, as every script here finds it (systemd-run gives no import path: the trial of 2026-11-08
#: stopped at « No module named 'openinterests' », nothing sent)
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

NETWORK = "testnet"
MAX_NOTIONAL = D("20")
TARGET_NOTIONAL = D("12")
AWAY = D("0.80")                    # a buy limit at 80 % of the price at most: 20 % away — a fill still handled
STOP_UNDER = D("0.95")              # the attached stop 5 % under the limit
TRIAL_PREFIX = "0x7e57"             # every trial order's client id starts so: ours, and only ours, cancelled
REPORTS = Path("/var/lib/openinterests/momentum-breakout/testnet/trials")


class Refused(Exception):
    """A bound not met: nothing sent."""


def _cloid() -> str:
    return TRIAL_PREFIX + secrets.token_hex(14)


def _px(x: D, sz_decimals: int, *, up: bool) -> D:
    """A price Hyperliquid accepts: five significant figures, at most 6 − szDecimals decimals (perps)."""
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    return D(str(representable_price(float(x), side=SELL if up else BUY, sz_decimals=sz_decimals, ecart=D(0))))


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
    report = {"network": network, "coin": coin, "mark": str(mark), "steps": [], "filled": False, "answer_errors": []}
    oids = set()

    def step(name, answer):
        pause()
        book = info({"type": "frontendOpenOrders", "user": account})
        #: THE TRIAL'S ORDERS BY THEIR EXCHANGE ID: what fills under them is the trial's
        oids.update(int(o["oid"]) for o in _ours(book, coin) if o.get("oid") is not None)
        oids.update(_answered_oids(answer))
        #: AN ANSWER IS READ, never assumed: a status « error » is the exchange's refusal, said
        if not _ok(answer):
            report["answer_errors"].append({"step": name, "answer": str(answer)[:300]})
        report["steps"].append({"step": name, "answer": answer, "book": _seen(book, coin)})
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
    except Exception as exc:                                # noqa: BLE001 — said, then cleaned, never a success
        report["error"] = type(exc).__name__
    report.update(_clean(ex, info, account=account, coin=coin, pause=pause, report=report, oids=oids))
    return report


def _position(info, account, coin) -> D:
    state = info({"type": "clearinghouseState", "user": account})
    return sum((D(str(p["position"]["szi"])) for p in state.get("assetPositions", []) if p["position"]["coin"] == coin),
               D(0))


def _answered_oids(answer) -> set:
    """The exchange ids an order answer names — « resting » or « filled » — gone from the book before it is read."""
    data = (answer.get("response") or {}).get("data") if isinstance(answer, dict) and isinstance(answer.get("response"), dict) else None
    out = set()
    for x in (data or {}).get("statuses") or []:
        for k in ("resting", "filled"):
            if isinstance(x, dict) and isinstance(x.get(k), dict) and x[k].get("oid") is not None:
                out.add(int(x[k]["oid"]))
    return out


def _ok(answer) -> bool:
    """An exchange answer that refused nothing: « ok », and no status naming an error."""
    if not isinstance(answer, dict) or answer.get("status") != "ok":
        return False
    data = (answer.get("response") or {}).get("data") if isinstance(answer.get("response"), dict) else None
    return not any(isinstance(x, dict) and "error" in x for x in ((data or {}).get("statuses") or []))


def _clean(ex, info, *, account, coin, pause, report, oids=()) -> dict:
    """WHAT IS LEFT DECIDES (GPT review of #1226: a refused cancel left two orders and nothing said it): the trial's
    orders cancelled and READ again, up to three times; a position — the trial's own, the market held none — closed
    reduce-only and read again. « clean », « exposure » or « unknown », never assumed."""
    left, held = None, None
    try:
        for _ in range(3):
            left = _ours(info({"type": "frontendOpenOrders", "user": account}), coin)
            if not left:
                break
            for o in left:
                try:
                    report.setdefault("cancels", []).append(str(ex.cancel(coin, int(o["oid"])))[:200])
                except Exception as exc:                    # noqa: BLE001 — the read after decides
                    report.setdefault("cancels", []).append(f"{o.get('oid')}: {type(exc).__name__}")
            pause()
        #: ANY ORDER LEFT ON THE MARKET (it was empty at the start), the trial's id or not: listed, never cancelled
        #: blindly (consolidated review of #1228)
        left = [o for o in info({"type": "frontendOpenOrders", "user": account}) if o.get("coin") == coin]
        held = _position(info, account, coin)
        #: THE TRIAL'S FILLS, READ (a fill then its stop leaves the account flat): never « never filled »
        fills = [f for f in info({"type": "userFills", "user": account}) if f.get("coin") == coin
                 and int(f.get("oid") or -1) in set(oids)]
        if fills:
            report["filled"] = True
            report["fills"] = [{k: f.get(k) for k in ("oid", "sz", "px", "side", "dir", "time")} for f in fills]
        if held != 0:
            #: A FILL (20 % away is no guarantee): the trial's position closed reduce-only, then read again
            report["filled"] = True
            try:
                report["close"] = str(ex.market_close(coin))[:200]
            except Exception as exc:                        # noqa: BLE001
                report["close"] = type(exc).__name__
            pause()
            held = _position(info, account, coin)
    except Exception as exc:                                # noqa: BLE001 — not read: never « clean »
        return {"outcome": "unknown", "after": {"read_error": type(exc).__name__,
                                                "trial_orders_left": _seen(left or [], coin) if left is not None else None,
                                                "position": None if held is None else [f"{held.normalize():f}"]}}
    outcome = "clean" if not left and held == 0 else "exposure"
    return {"outcome": outcome, "after": {"trial_orders_left": _seen(left, coin), "position": [f"{held.normalize():f}"]}}


def exit_code(report: dict) -> int:
    """0 only for a clean, complete trial; 4 an exposure left; 5 not read; 6 clean but not complete — an error midway,
    an answer refused, or a fill (closed or stopped)."""
    if report.get("outcome") in ("exposure", "unknown"):
        return {"exposure": 4, "unknown": 5}[report["outcome"]]
    return 6 if report.get("error") or report.get("answer_errors") or report.get("filled") else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="trial", required=True)
    m = sub.add_parser("modify-attached")
    m.add_argument("--coin", default="ETH")
    args = parser.parse_args(argv)
    if os.environ.get("OI_NETWORK", NETWORK) != NETWORK:
        print(json.dumps({"refused": "OI_NETWORK is not testnet"}))
        return 2
    #: THROUGH THE WIRING, THE ONE FRONTIER TO THE EXCHANGE (tests/test_wiring_frontier.py): its signer passes the
    #: trial's Cloid objects as they are; the account from its own environment
    from openinterests.research.machine.wiring import Wiring
    wiring = Wiring(network=NETWORK)
    account = wiring.account or ""
    if not account:
        print(json.dumps({"refused": "the account address is absent"}))
        return 2
    try:
        report = modify_attached(wiring.signer, wiring.transport._info, account=account, coin=args.coin,
                                 network=wiring.network)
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
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
