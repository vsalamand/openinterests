#!/usr/bin/env python3
"""THE PREPARED ENTRY'S MEASUREMENT WITHOUT A FILL (Mainnet readiness plan, M3, lot P1) — under Vincent's GO only.

    OI_NETWORK=testnet HL_ACCOUNT_ADDRESS=… HL_AGENT_KEY=… \\
        python scripts/machine/prepared_entry_measure.py --coin ETH --price 1500 --size 0.01 --stop 1400 \\
            --out /var/lib/openinterests/momentum-breakout/testnet/measure-p1.jsonl

It establishes what the documentation does not say, on Testnet, before any prepared order is used: the margin a
resting order reserves (`withdrawable` before and after the placing), the attached child's `oid` and status before a
fill (`orderStatus(cloid)`, raw), and the child's fate when WE cancel the parent. One limit Gtc FAR from the price,
sent exactly as the port sends a prepared limit (`approved_order._grouped`, `normalTpsl`), read, then cancelled, read
again. Every reading is written RAW to an append-only journal: the measurement is the readings.

THE TRADER DOES NOT OWN THIS ORDER, and nothing here relies on it (independent review, 2026-10-20): an order it did not
journal is, for its executor, an unattributable `oid` — the market is held UNDETERMINED (no new entry there), never
protected. So THIS SCRIPT owns its order to the end. A fill, partial or complete, even one that crosses the cancel, is
seen at each re-read (any position on that market is ours: the market must be empty of positions and orders before the
placing). THE POSITION STAYS PROTECTED UNTIL IT IS READ FLAT (independent review, 2026-10-20): while a position is
read, a stop of ours covers its quantity — the child once the parent filled completely, else a stop placed for the
quantity filled BEFORE the remainder is cancelled (cancelling a partial parent removes its child); the reduce-only
close leaves at once, sized on the fresh read, never waiting for the cancel nor for the stop's success; only the
remainder is cancelled. The stops are cancelled only once the position is read flat; on an uncertain read no stop is
ever removed — only the parent, by cloid. A lost answer never abandons the order: the end state is read again until it
is verified or the tries run out. The same rule as the trader's (lot P2), with the same transport verbs.

THE VERDICT IS THE RE-READ END STATE, never the calls' answers: 0 — verified flat, nothing of ours resting, no fill,
the placing answered; 3 — verified flat and nothing resting, but something to look at (a fill closed, an unknown or
refused placing); 4 — NOT verified: a position or an order of ours may remain, act by hand on Hyperliquid now.
2 — refused before any order: any network but Testnet; a price that is not far (at least `FAR` from the mid, on the
side that does not fill); a stop on the wrong side; a market that already holds a position or an order.

It is not a trading path: no sheet, no approval, no Telegram. Its cloids are derived from its own name.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.research.machine.execution import (STOP, ExecutionRefusal, TransportUnavailable,  # noqa: E402
                                                      client_id)
from openinterests.research.machine.l4.approved_order import (GROUPING, GTC, _grouped,  # noqa: E402
                                                              _grouped_answer)
from openinterests.research.machine.wiring import Wiring  # noqa: E402
from openinterests.research.momentum_breakout import network  # noqa: E402

NAME = "prepared-entry-measure"
#: FAR FROM THE PRICE: at least 20 % from the mid read before the placing — a margin against a fill, not a guarantee
FAR = 0.20
WAIT_S = 60
POLL_S = 10
SETTLE_TRIES = 6
SETTLE_S = 5
#: AN ORDER OF OURS STILL ALIVE by its status: resting, or a child waiting for its parent's fill or its trigger
LIVE = ("open", "waitingForFill", "waitingForTrigger")
#: A STOP THAT PROTECTS NOW: resting at the exchange — and the child only once its parent filled completely
PROTECTING = ("open",)
EPS = 1e-12
FLAT, LOOK, LEFT, REFUSED = 0, 3, 4, 2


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


def _position(state, coin) -> "float | None":
    try:
        rows = [p["position"] for p in state["assetPositions"]]
        return sum(float(p["szi"]) for p in rows if p["coin"] == coin)
    except (KeyError, TypeError, ValueError):
        return None


def _ours_open(rows, coin, cloids) -> "list | None":
    if not isinstance(rows, list):
        return None
    try:
        return sorted({r["cloid"] for r in rows if r["coin"] == coin and r.get("cloid") in cloids})
    except (KeyError, TypeError):
        return None


def _status(raw) -> "str | None":
    if not isinstance(raw, dict):
        return None
    if raw.get("status") == "unknownOid":
        return "unknownOid"
    got = (raw.get("order") or {}).get("status") if raw.get("status") == "order" else None
    return got if isinstance(got, str) else None


def measure(transport, *, coin, side_buy, price, size, stop, out: Path, clock=time.time, sleep=time.sleep,
            wait_s=WAIT_S) -> int:
    """Pre-check, place, follow, cancel, close what filled, verify — every reading appended raw to `out`."""
    account = transport.account_address
    out.parent.mkdir(parents=True, exist_ok=True)

    def note(step, **data):
        with out.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"step": step, "at_ms": int(clock() * 1000), **data}, default=str) + "\n")

    def info(body):
        try:
            return transport._info(body), None
        except Exception as exc:                                        # noqa: BLE001
            return None, f"{type(exc).__name__}: {exc}"[:200]

    def read(step, cloids):
        """One re-read of everything that decides, raw in the journal; `None` where a read failed."""
        state, e1 = info({"type": "clearinghouseState", "user": account})
        rows, e2 = info({"type": "frontendOpenOrders", "user": account})
        statuses = {c: info({"type": "orderStatus", "user": account, "oid": c}) for c in cloids}
        note(step, clearinghouse=state, open_orders=rows, statuses={c: s for c, (s, _) in statuses.items()},
             errors=[e for e in (e1, e2, *(e for _, e in statuses.values())) if e])
        return {"position": None if e1 else _position(state, coin),
                "open": None if e2 else _ours_open(rows, coin, cloids),
                "status": {c: None if e else _status(s) for c, (s, e) in statuses.items()}}

    mids, _ = info({"type": "allMids"})
    mid = float(mids.get(coin, 0)) if isinstance(mids, dict) else 0.0
    _check(side_buy, price, stop, mid)
    state, e1 = info({"type": "clearinghouseState", "user": account})
    rows, _ = info({"type": "frontendOpenOrders", "user": account})
    held = None if e1 else _position(state, coin)
    if held is None or held != 0 or not isinstance(rows, list) or any(r.get("coin") == coin for r in rows):
        raise Refused(f"{coin} must hold no position and no order before the measurement (position {held!r}, "
                      f"orders read: {isinstance(rows, list)})")
    boundary = int(clock())
    parent = client_id(NAME, coin, boundary, "open")
    child = client_id(NAME, coin, boundary, "attached_stop")
    ours = (parent, child)
    ordre = {"cloid": parent, "coin": coin, "side": 1 if side_buy else -1, "qty": size, "limit_px": price,
             "tif": GTC}
    note("intent", network=transport.network, coin=coin, mid=mid, price=price, size=size, stop=stop,
         parent=parent, child=child, far=FAR, before={"clearinghouse": state, "open_orders": rows})
    signer = transport._signing()
    signer.set_expires_after(None)
    try:
        raw = signer.bulk_orders(_grouped(ordre, {"cloid": child, "trigger_px": stop}), None, GROUPING)
        answer = _grouped_answer(raw, child)
    except Exception as exc:                                            # noqa: BLE001
        raw, answer = None, {"outcome": "unknown", "why": f"{type(exc).__name__}"}
    note("placed", raw=raw, answer=answer)
    placed_clean = answer.get("outcome") == "accepted" and not (answer.get("attached_stop") or {}).get("refused")

    filled = False
    waited = 0
    while waited < wait_s:
        sleep(POLL_S)
        waited += POLL_S
        seen = read("resting", ours)
        if seen["position"] or seen["status"].get(parent) == "filled":
            filled = True
            break

    stops = {child: size}                            # our stops and their sizes: the child is the whole order's
    verified = False
    for attempt in range(SETTLE_TRIES):
        seen = read(f"settle-{attempt}", (parent, *stops))
        pos, status = seen["position"], seen["status"]
        if pos or status.get(parent) == "filled":
            filled = True
        known = pos is not None and seen["open"] is not None and None not in status.values()

        def live(c):
            return c in (seen["open"] or ()) or status.get(c) in LIVE

        def cancel(c):
            note("cancel", cloid=c, answer=transport.cancel(c, coin))
        if pos:
            #: PROTECTED FIRST, for the quantity held, BEFORE the remainder's cancel removes a partial parent's child
            #: THE CHILD PROTECTS ONLY ONCE THE PARENT IS READ COMPLETELY FILLED: measured on Testnet (2026-10-20), it is
            #: listed and `open` from the placing, yet a cancel of a partial parent removes it
            covered = sum(q for c, q in stops.items()
                          if (c in (seen["open"] or ()) or status.get(c) in PROTECTING)
                          and (c != child or status.get(parent) == "filled"))
            missing = abs(pos) - covered
            if missing > EPS:
                guard = client_id(NAME, coin, boundary, f"protect-{attempt}")
                stops[guard] = missing
                protect = {"cloid": guard, "coin": coin, "side": -1 if pos > 0 else 1, "qty": missing,
                           "reduce_only": True, "kind": STOP, "trigger_px": stop}
                note("protect", order=protect, answer=transport.place(protect))
            close = {"cloid": client_id(NAME, coin, boundary, f"close-{attempt}"), "coin": coin,
                     "side": -1 if pos > 0 else 1, "qty": abs(pos), "reduce_only": True}
            note("close", order=close, answer=transport.place(close))      # never waits for the stop nor the cancel
            if live(parent) or not known:
                cancel(parent)
        elif known:
            mine = [c for c in (parent, *stops) if live(c)]
            for c in mine:                                                # flat, read: nothing of ours stays
                cancel(c)
            if not mine:
                verified = True
                break
        else:
            cancel(parent)                                                # uncertain: the remainder only, never a stop
        sleep(SETTLE_S)
    note("verdict", verified=verified, filled=filled, placed_clean=placed_clean)
    if not verified:
        return LEFT
    return FLAT if placed_clean and not filled else LOOK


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
        return REFUSED
    said = {FLAT: "measured, verified flat", LOOK: "measured, verified flat — something to look at in the journal",
            LEFT: "NOT VERIFIED — a position or an order may remain: act by hand on Hyperliquid now"}[code]
    print(f"{said}: {a.out}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
