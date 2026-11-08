"""THE BOUNDED TESTNET TRIAL (scripts/machine/testnet_trial.py): its bounds hold in the code — Testnet only, a market
free of the account's orders and positions, every order at most $20 and 20 % under the price, everything of the trial
cancelled at the end even after a failure — and its report holds what the exchange answered and held, never a key."""
from __future__ import annotations

import importlib.util
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

SPEC = importlib.util.spec_from_file_location("testnet_trial", Path(__file__).parents[1] / "scripts/machine/testnet_trial.py")
trial = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trial)


class Fake:
    """Testnet as the trial reads and writes it: a book of the account's orders, by client id."""

    def __init__(self, *, mark="2000", position="0", other=False, fail_at=None):
        self.mark, self.position, self.fail_at, self.calls, self.book, self.oid = mark, position, fail_at, [], {}, 100
        if other:
            self.book["x"] = {"coin": "ETH", "oid": 1, "cloid": "0xabc", "limitPx": "1500", "sz": "0.01"}

    def info(self, body):
        t = body["type"]
        if t == "meta":
            return {"universe": [{"name": "ETH", "szDecimals": 4}]}
        if t == "allMids":
            return {"ETH": self.mark}
        if t == "clearinghouseState":
            return {"assetPositions": [{"position": {"coin": "ETH", "szi": self.position}}]}
        if t == "frontendOpenOrders":
            return list(self.book.values())
        raise AssertionError(t)

    def _maybe_fail(self, name):
        if self.fail_at == name:
            raise RuntimeError("no answer")

    def bulk_orders(self, orders, builder, grouping):
        self.calls.append(("bulk", orders, grouping))
        self._maybe_fail("bulk")
        for o in orders:
            self.oid += 1
            px = o["order_type"].get("trigger", {}).get("triggerPx", o["limit_px"])
            self.book[o["cloid"].to_raw()] = {"coin": o["coin"], "oid": self.oid, "cloid": o["cloid"].to_raw(),
                                              "limitPx": str(o["limit_px"]), "triggerPx": str(px), "sz": str(o["sz"]),
                                              "isTrigger": "trigger" in o["order_type"]}
        return {"status": "ok"}

    def modify_order(self, oid, coin, is_buy, sz, px, order_type, reduce_only=False, cloid=None):
        self.calls.append(("modify", oid.to_raw(), sz, px))
        self._maybe_fail("modify")
        o = self.book[oid.to_raw()]
        o["sz"], o["limitPx"] = str(sz), str(px)
        return {"status": "ok"}

    def cancel(self, coin, oid):
        self.calls.append(("cancel", oid))
        for k, o in list(self.book.items()):
            if o["oid"] == oid:
                del self.book[k]
        return {"status": "ok"}


def _run(fake, **kw):
    return trial.modify_attached(fake, fake.info, account="0xacc", coin="ETH", network=kw.pop("network", "testnet"),
                                 pause=lambda: None, **kw)


def test_a_trial_runs_on_testnet_only(sdk_types):
    fake = Fake()
    with pytest.raises(trial.Refused):
        _run(fake, network="mainnet")
    assert fake.calls == []


def test_a_market_holding_an_order_or_a_position_is_refused(sdk_types):
    for fake in (Fake(other=True), Fake(position="0.5")):
        with pytest.raises(trial.Refused):
            _run(fake)
        assert fake.calls == []


def test_every_order_is_bounded_far_under_the_price_and_cancelled_at_the_end(sdk_types):
    fake = Fake()
    report = _run(fake)
    bulk = next(c for c in fake.calls if c[0] == "bulk")
    parent, child = bulk[1]
    assert bulk[2] == "normalTpsl" and child["reduce_only"] and child["order_type"]["trigger"]["tpsl"] == "sl"
    for o in (parent, child):
        assert D(str(o["limit_px"])) * D(str(o["sz"])) <= 20 and D(str(o["limit_px"])) <= D("1600")
    modifies = [c for c in fake.calls if c[0] == "modify"]
    assert len(modifies) == 2 and all(D(str(sz)) * D(str(px)) <= 20 for _, _, sz, px in modifies)
    assert fake.book == {} and report["after"]["trial_orders_left"] == []
    assert [s["step"].split(" ")[0] for s in report["steps"]] == ["place", "modify", "modify"]


def test_a_failure_still_cancels_everything_of_the_trial_and_nothing_else(sdk_types):
    fake = Fake(fail_at="modify")
    fake.book["mine"] = {"coin": "BTC", "oid": 7, "cloid": "0xother", "limitPx": "1", "sz": "1"}
    with pytest.raises(RuntimeError):
        _run(fake)
    assert list(fake.book) == ["mine"]                                  # the trial's gone, the rest untouched


def test_the_report_never_holds_a_key(sdk_types, monkeypatch):
    monkeypatch.setenv("HL_AGENT_KEY", "0x" + "ab" * 32)
    report = json.dumps(_run(Fake()), default=str)
    assert "ab" * 32 not in report
