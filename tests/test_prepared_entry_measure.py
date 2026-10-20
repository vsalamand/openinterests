"""THE P1 MEASUREMENT TOOL OWNS ITS ORDER TO THE END (Mainnet readiness plan, M3; independent review 2026-10-20).

Proved offline, through the REAL signed transport (`Wiring`, its `cancel`, its reduce-only `place`), on a simulated
Hyperliquid that keeps a position, resting orders, statuses and fills: a fill — partial, complete, or crossing the
cancel — is seen, what rests is cancelled, the position is closed reduce-only, and the verdict is the RE-READ end state.
A lost answer or a failed read never abandons the order. And the correction of the earlier claim: the trader's
executor does not own an order it did not journal — it holds the market undetermined, it never protects it.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from openinterests.research.machine import execution as X
from openinterests.research.machine.execution import client_id
from openinterests.research.machine.wiring import Wiring

_spec = importlib.util.spec_from_file_location(
    "measure", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "prepared_entry_measure.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

ACCOUNT, COIN, T0 = "0x" + "c2" * 20, "ETH", 1792400000
PARENT = client_id(M.NAME, COIN, T0, "open")
CHILD = client_id(M.NAME, COIN, T0, "attached_stop")


def ok(*statuses, kind="order"):
    return {"status": "ok", "response": {"type": kind, "data": {"statuses": list(statuses)}}}


class SimHL:
    """A Hyperliquid that keeps state. Its signer half receives the signed calls; its `http` half answers the info
    reads. `events[n]` runs at the n-th sleep, `events["at_cancel"]` inside the first cancel that finds a live
    order; `fail` names the info types that raise; `cancel_works` off leaves an order resting whatever is said."""

    DEFAULT_SLIPPAGE = 0.05

    def __init__(self, mid=2000.0):
        self.mid, self.position, self.orders = mid, 0.0, {}
        self.events, self.sleeps, self.fail, self.cancel_works = {}, 0, set(), True
        self.placing_raises = self.close_raises = self.stop_raises = False
        self.cancels, self.closes, self.expires, self.log, self.next_oid = [], [], "unset", [], 10

    def sleep(self, _s):
        self.sleeps += 1
        for event in self.events.pop(self.sleeps, ()):
            event(self)

    def fill(self, qty):
        p = self.orders[PARENT]
        p["filled"] += qty
        self.position += qty if p["buy"] else -qty
        if p["filled"] >= p["sz"] - 1e-12:
            p["status"] = "filled"
            self.orders[CHILD]["status"] = "open"           # the child stays, now protecting the whole order

    # -- the signer half
    def set_expires_after(self, v):
        self.expires = v

    def bulk_orders(self, requests, builder, grouping):
        assert grouping == "normalTpsl" and [r["cloid"] for r in requests] == [PARENT, CHILD]
        self.orders[PARENT] = {"oid": 1, "status": "open", "sz": requests[0]["sz"], "filled": 0.0,
                               "buy": requests[0]["is_buy"]}
        #: AS MEASURED ON TESTNET (2026-10-20, P1): the child is listed in frontendOpenOrders and `open` in
        #: orderStatus from the placing — before any fill — though the placing's answer says « waitingForFill »
        self.orders[CHILD] = {"oid": 2, "status": "open", "sz": requests[1]["sz"], "filled": 0.0,
                              "buy": requests[1]["is_buy"]}
        if self.placing_raises:
            raise TimeoutError("answer lost")
        return ok({"resting": {"oid": 1}}, "waitingForFill")

    def order(self, name, is_buy, sz, limit_px, order_type, reduce_only=False, cloid=None, builder=None):
        """A stop of ours (the transport's verb for a protection): a reduce-only trigger that rests."""
        assert reduce_only and "trigger" in order_type
        self.log.append(("protect", cloid))
        if self.stop_raises:
            raise ConnectionError("cut")
        self.next_oid += 1
        self.orders[cloid] = {"oid": self.next_oid, "status": "open", "sz": sz, "filled": 0.0, "buy": is_buy}
        return ok({"resting": {"oid": self.next_oid}})

    def cancel_by_cloid(self, coin, cloid):
        self.cancels.append(cloid)
        self.log.append(("cancel", cloid))
        o = self.orders.get(cloid)
        if o is None or o["status"] not in M.LIVE:
            return ok({"error": "Order was never placed, already canceled, or filled."}, kind="cancel")
        for hook in self.events.pop("at_cancel", ()):
            hook(self)
        if self.cancel_works and o["status"] in M.LIVE:
            o["status"] = "canceled"
            if cloid == PARENT and self.orders[PARENT]["filled"] < self.orders[PARENT]["sz"]:
                self.orders[CHILD]["status"] = "canceled"     # measured: cancelling the parent cancels its child
        return ok("success", kind="cancel")

    def market_open(self, coin, is_buy, sz, px=None, slippage=None, cloid=None, builder=None, reduce_only=False):
        assert reduce_only
        self.closes.append((is_buy, sz))
        self.log.append(("close", None))
        if self.close_raises:
            raise ConnectionError("cut")
        self.position += sz if is_buy else -sz
        return ok({"filled": {"oid": 9, "totalSz": str(sz), "avgPx": "2000"}})

    # -- the http half
    def http(self, body):
        if body["type"] in self.fail:
            raise ConnectionError(f"{body['type']} unreadable")
        if body["type"] == "allMids":
            return {COIN: str(self.mid)}
        if body["type"] == "clearinghouseState":
            rows = [{"position": {"coin": COIN, "szi": str(self.position)}}] if self.position else []
            return {"assetPositions": rows, "withdrawable": "54.04"}
        if body["type"] == "frontendOpenOrders":
            return [{"coin": COIN, "oid": o["oid"], "cloid": c} for c, o in self.orders.items()
                    if o["status"] == "open"]
        if body["type"] == "orderStatus":
            o = self.orders.get(body["oid"])
            return {"status": "unknownOid"} if o is None else {"status": "order", "order": {"status": o["status"]}}
        raise AssertionError(body)


def _run(tmp_path, sim, **kw):
    transport = Wiring(network="testnet", account_address=ACCOUNT, signer=sim, http=sim.http).transport
    args = dict(coin=COIN, side_buy=True, price=1500.0, size=0.01, stop=1400.0, wait_s=30)
    args.update(kw)
    out = tmp_path / "measure.jsonl"
    code = M.measure(transport, out=out, clock=lambda: float(T0), sleep=sim.sleep, **args)
    return code, [json.loads(l) for l in out.read_text().splitlines()]


def _left(sim):
    return sim.position, sorted(c for c, o in sim.orders.items() if o["status"] in M.LIVE)


def _protecting(sim):
    """The quantity our resting stops cover now — what protects the position, read at the exchange."""
    return sum(o["sz"] for c, o in sim.orders.items() if c != PARENT and o["status"] == "open")


def test_a_clean_measurement_is_verified_flat_from_the_re_reads(tmp_path):
    sim = SimHL()
    code, lines = _run(tmp_path, sim)
    assert code == M.FLAT and _left(sim) == (0.0, []) and sim.expires is None
    assert lines[-1] == {"step": "verdict", "at_ms": T0 * 1000, "verified": True, "filled": False,
                         "placed_clean": True}
    placed = next(l for l in lines if l["step"] == "placed")
    assert placed["answer"]["attached_stop"]["status"] == "waitingForFill"            # the placing's answer, raw


def test_a_partial_fill_while_resting_is_seen_the_rest_cancelled_and_the_position_closed(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fill(0.004)]
    code, lines = _run(tmp_path, sim)
    assert code == M.LOOK and _left(sim) == (0.0, [])
    assert sim.closes == [(False, 0.004)]                                       # sized on the fresh read
    assert lines[-1]["verified"] is True and lines[-1]["filled"] is True
    assert [l["step"] for l in lines].count("resting") == 1                     # the wait stops at the fill


def test_a_complete_fill_cancels_the_placed_child_and_closes(tmp_path):
    sim = SimHL()
    sim.events[2] = [lambda s: s.fill(0.01)]
    code, _ = _run(tmp_path, sim)
    assert code == M.LOOK and _left(sim) == (0.0, []) and CHILD in sim.cancels and sim.closes == [(False, 0.01)]


def test_a_fill_crossing_the_cancel_is_closed(tmp_path):
    sim = SimHL()
    sim.events["at_cancel"] = [lambda s: s.fill(0.003)]
    code, _ = _run(tmp_path, sim)
    assert code == M.LOOK and _left(sim) == (0.0, []) and sim.closes == [(False, 0.003)]


def test_a_lost_placing_answer_never_abandons_the_order(tmp_path):
    sim = SimHL()
    sim.placing_raises = True
    code, lines = _run(tmp_path, sim)
    assert code == M.LOOK and _left(sim) == (0.0, []) and PARENT in sim.cancels
    assert next(l for l in lines if l["step"] == "placed")["answer"]["outcome"] == "unknown"


def test_failed_reads_after_the_placing_cancel_the_remainder_and_conclude_only_when_read(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fail.update({"clearinghouseState", "frontendOpenOrders"})]
    sim.events[4] = [lambda s: s.fail.clear()]                                  # the reads come back at settle
    code, _ = _run(tmp_path, sim)
    assert code == M.FLAT and _left(sim) == (0.0, []) and PARENT in sim.cancels


def test_reads_that_never_come_back_are_never_a_success(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fail.add("clearinghouseState")]
    code, lines = _run(tmp_path, sim)
    assert code == M.LEFT and PARENT in sim.cancels and lines[-1]["verified"] is False


def test_a_cancel_that_does_not_take_is_never_a_success(tmp_path):
    sim = SimHL()
    sim.cancel_works = False
    code, lines = _run(tmp_path, sim)
    assert code == M.LEFT and lines[-1]["verified"] is False and _left(sim)[1] == sorted([PARENT, CHILD])


def test_a_close_that_fails_leaves_the_verdict_not_verified(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fill(0.004)]
    sim.close_raises = True
    code, _ = _run(tmp_path, sim)
    assert code == M.LEFT and sim.position == 0.004


@pytest.mark.parametrize("before", ["position", "order"])
def test_a_market_already_held_is_refused_before_any_order(tmp_path, before):
    sim = SimHL()
    if before == "position":
        sim.position = 0.5
    else:
        sim.orders["0x" + "9" * 32] = {"oid": 77, "status": "open", "sz": 1, "filled": 0, "buy": True}
    with pytest.raises(M.Refused, match="no position and no order"):
        _run(tmp_path, sim)
    assert PARENT not in sim.orders and sim.cancels == []


@pytest.mark.parametrize("kw, why", [
    (dict(price=1900.0), "not far"),
    (dict(side_buy=False, price=2100.0, stop=2300.0), "not far"),
    (dict(stop=1600.0), "wrong side"),
])
def test_a_price_not_far_or_a_stop_on_the_wrong_side_is_refused_before_any_order(tmp_path, kw, why):
    sim = SimHL()
    with pytest.raises(M.Refused, match=why):
        _run(tmp_path, sim, **kw)
    assert sim.orders == {}


@pytest.mark.parametrize("net", ["mainnet", ""])
def test_any_network_but_testnet_is_refused_before_anything(net, tmp_path):
    assert M.main(["--coin", "ETH", "--price", "1500", "--size", "0.01", "--stop", "1400", "--out",
                   str(tmp_path / "m.jsonl")], environ={"OI_NETWORK": net}) == M.REFUSED
    assert not (tmp_path / "m.jsonl").exists()


def test_the_traders_executor_does_not_own_an_order_it_did_not_journal(tmp_path):
    """The earlier claim, corrected: an order the trader did not place is an unattributable `oid` for its executor —
    the market is held undetermined (no new entry), and nothing protects it."""
    from tests.test_execution_core import FakeExchange, _in_service
    x = FakeExchange()
    e = _in_service(X.Journal(tmp_path / "orders.jsonl"), x)
    x.open_rows = [{"oid": 1, "coin": COIN, "qty": 0.006}]
    x.positions, x.fills = [{"coin": COIN, "net": 0.004}], [{"oid": 1, "coin": COIN, "qty": 0.004}]
    e.reconcile()
    assert COIN in X._derive(e.journal.read())["undetermined_coins"] and COIN not in e.protected()
    assert x.placed == []


def test_after_a_complete_fill_a_failed_close_leaves_the_child_stop_protecting(tmp_path):
    """The review's case: the child, placed at the complete fill, is never cancelled while a position is read."""
    sim = SimHL()
    sim.events[2] = [lambda s: s.fill(0.01)]
    sim.close_raises = True
    code, _ = _run(tmp_path, sim)
    assert code == M.LEFT and sim.position == 0.01
    assert sim.orders[CHILD]["status"] == "open" and _protecting(sim) >= 0.01 and CHILD not in sim.cancels


def test_after_a_partial_fill_a_stop_rests_for_the_filled_quantity_before_the_remainder_is_cancelled(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fill(0.004)]
    sim.close_raises = True
    code, _ = _run(tmp_path, sim)
    assert code == M.LEFT and sim.position == 0.004
    assert _protecting(sim) == pytest.approx(0.004)                             # the filled quantity, protected
    first_protect = next(i for i, e in enumerate(sim.log) if e[0] == "protect")
    assert first_protect < sim.log.index(("cancel", PARENT))                    # before the parent's cancel
    assert sim.orders[PARENT]["status"] == "canceled" and sim.orders[CHILD]["status"] == "canceled"


def test_an_uncertain_read_never_removes_a_stop(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fill(0.004)]
    sim.close_raises = True
    sim.events[4] = [lambda s: s.fail.add("clearinghouseState")]               # the position unread from then on
    code, _ = _run(tmp_path, sim)
    assert code == M.LEFT and _protecting(sim) == pytest.approx(0.004)
    assert not any(e == ("cancel", c) for e in sim.log for c in sim.orders if c not in (PARENT, CHILD))


def test_the_close_leaves_even_when_the_stop_could_not_be_placed(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fill(0.004)]
    sim.stop_raises = True
    code, _ = _run(tmp_path, sim)
    assert ("close", None) in sim.log and sim.position == 0.0 and code == M.LOOK


def test_once_read_flat_no_stop_of_ours_is_left_behind(tmp_path):
    sim = SimHL()
    sim.events[1] = [lambda s: s.fill(0.004)]
    code, _ = _run(tmp_path, sim)
    assert code == M.LOOK and _left(sim) == (0.0, []) and _protecting(sim) == 0


def test_flat_is_never_concluded_on_an_incomplete_read(tmp_path):
    """The position reads flat, but our orders cannot be read and the parent still rests: never verified."""
    sim = SimHL()
    sim.cancel_works = False
    sim.events[1] = [lambda s: s.fail.update({"frontendOpenOrders", "orderStatus"})]
    code, lines = _run(tmp_path, sim)
    assert code == M.LEFT and lines[-1]["verified"] is False and sim.orders[PARENT]["status"] == "open"
