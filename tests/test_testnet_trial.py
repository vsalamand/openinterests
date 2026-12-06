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

SPEC = importlib.util.spec_from_file_location("testnet_trial", Path(__file__).parents[1] / "scripts" / "machine" / "testnet_trial.py")
trial = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trial)


class Fake:
    """Testnet as the trial reads and writes it: a book of the account's orders, by client id; the account's fills."""

    def __init__(self, *, mark="2000", position="0", other=False, fail_at=None):
        self.mark, self.position, self.fail_at, self.calls, self.book, self.oid = mark, position, fail_at, [], {}, 100
        self.fills = []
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
        if t == "userFills":
            return list(self.fills)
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
        #: AS HYPERLIQUID ANSWERS: one status per order, its exchange id
        return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
            {"resting": {"oid": self.oid - len(orders) + 1 + i}} for i in range(len(orders))]}}}

    def modify_order(self, oid, coin, is_buy, sz, px, order_type, reduce_only=False, cloid=None):
        self.calls.append(("modify", oid.to_raw(), sz, px))
        self._maybe_fail("modify")
        o = self.book.get(oid.to_raw())
        if o is None:                                   # as Hyperliquid answers a modify of a filled or gone order
            return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
                {"error": "Cannot modify canceled or filled order"}]}}}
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
    assert fake.book == {} and report["after"]["trial_orders_left"] == [] and report["outcome"] == "clean"
    assert trial.exit_code(report) == 0
    assert [s["step"].split(" ")[0] for s in report["steps"]] == ["place", "modify", "modify"]


def test_a_failure_still_cancels_everything_of_the_trial_and_nothing_else(sdk_types):
    fake = Fake(fail_at="modify")
    fake.book["mine"] = {"coin": "BTC", "oid": 7, "cloid": "0xother", "limitPx": "1", "sz": "1"}
    report = _run(fake)
    assert report["error"] == "RuntimeError" and report["outcome"] == "clean"
    assert list(fake.book) == ["mine"]                                  # the trial's gone, the rest untouched


def test_the_report_never_holds_a_key(sdk_types, monkeypatch):
    monkeypatch.setenv("HL_AGENT_KEY", "0x" + "ab" * 32)
    report = json.dumps(_run(Fake()), default=str)
    assert "ab" * 32 not in report


class Refusing(Fake):
    """An exchange refusing every cancel: the order stays, the answer says so."""

    def cancel(self, coin, oid):
        self.calls.append(("cancel", oid))
        return {"status": "ok", "response": {"type": "cancel", "data": {"statuses": [{"error": "Order was never placed"}]}}}


class Filling(Fake):
    """An exchange filling the trial's limit at once: a position the trial must close and say."""

    def __init__(self, close_ok=True, stop_fires=False, **kw):
        super().__init__(**kw)
        self.close_ok, self.stop_fires = close_ok, stop_fires

    def bulk_orders(self, orders, builder, grouping):
        out = super().bulk_orders(orders, builder, grouping)
        o = self.book.pop(orders[0]["cloid"].to_raw())
        self.position = str(orders[0]["sz"])
        self.fills.append({"coin": "ETH", "oid": o["oid"], "sz": o["sz"], "px": o["limitPx"]})
        if self.stop_fires:                             # the child stop then triggers: flat again, nothing resting
            c = self.book.pop(orders[1]["cloid"].to_raw())
            self.fills.append({"coin": "ETH", "oid": c["oid"], "sz": c["sz"], "px": c["limitPx"]})
            self.position = "0"
        return out

    def market_close(self, coin, *a, **k):
        self.calls.append(("close", coin))
        if self.close_ok:
            self.position = "0"
        return {"status": "ok"}


def test_a_cancel_refused_is_an_exposure_never_a_success(sdk_types):
    """GPT review of #1226 (IMPORTANT): a refused cancel left two orders, no error, no failure. What is read after
    decides: the orders left listed, the outcome « exposure »."""
    fake = Refusing()
    report = _run(fake)
    assert report["outcome"] == "exposure" and len(report["after"]["trial_orders_left"]) == 2, report
    assert len([c for c in fake.calls if c[0] == "cancel"]) >= 4                   # tried again before saying it


def test_a_fill_is_closed_and_said_and_a_close_refused_is_an_exposure(sdk_types):
    """GPT review of #1226: « never filled » is no guarantee. A fill is closed reduce-only and said; a close that leaves
    a position is an exposure."""
    report = _run(Filling())
    assert report["outcome"] == "clean" and report["filled"] and report["after"]["position"] == ["0"], report
    report = _run(Filling(close_ok=False))
    assert report["outcome"] == "exposure" and report["after"]["position"] != ["0"], report


def test_a_failure_midway_is_reported_never_a_success(sdk_types):
    report = _run(Fake(fail_at="modify"))
    assert report["outcome"] == "clean" and report["error"] == "RuntimeError", report      # cleaned, the error said
    assert trial.exit_code(report) != 0


def test_a_book_not_read_at_the_end_is_unknown_never_clean(sdk_types):
    fake = Fake()
    real, reads = fake.info, {"n": 0}

    def info(body):
        if body["type"] == "frontendOpenOrders":
            reads["n"] += 1
            if reads["n"] > 4:                                  # the steps' reads pass, the cleanup's fail
                raise OSError("timeout")
        return real(body)
    fake.info = info
    report = _run(fake)
    assert report["outcome"] == "unknown" and trial.exit_code(report) == 5, report


def test_a_fill_is_never_a_complete_success_even_closed_or_stopped(sdk_types):
    """Consolidated review of #1228 (IMPORTANT): a fill closed exited 0; a fill then the child stop left the account
    flat and the fill unseen. The trial's own fills, read from the account, say it; the exit is never 0."""
    report = _run(Filling())
    assert report["filled"] and report["outcome"] == "clean" and trial.exit_code(report) != 0, report
    report = _run(Filling(stop_fires=True))
    assert report["filled"] and trial.exit_code(report) != 0, report


def test_an_answer_with_an_error_is_counted(sdk_types):
    """Consolidated review of #1228: a modify refused in its answer (a status « error ») passed silently."""
    report = _run(Filling())
    assert report["answer_errors"] and trial.exit_code(report) != 0, report


def test_any_order_left_on_the_market_is_an_exposure(sdk_types):
    """Consolidated review of #1228: the market was empty at the start — an order left there without the trial's client
    id (a child listed without one) is still an exposure, listed, never cancelled blindly."""
    fake = Fake()
    real = fake.bulk_orders

    def bulk(orders, builder, grouping):
        out = real(orders, builder, grouping)
        child = fake.book.pop(orders[1]["cloid"].to_raw())
        fake.book["anon"] = dict(child, cloid=None)
        return out
    fake.bulk_orders = bulk
    report = _run(fake)
    assert report["outcome"] == "exposure" and trial.exit_code(report) == 4, report


def test_the_script_runs_as_the_vps_runs_it_without_an_import_path(tmp_path):
    """The authorised trial of 2026-11-08 stopped at once, exit 1, nothing sent: « No module named 'openinterests' » —
    systemd-run gives no import path. Run as there, from a foreign directory, isolated from any PYTHONPATH: it reaches
    its own refusal (no account), never an import error."""
    import os
    import subprocess
    import sys
    script = Path(__file__).parents[1] / "scripts" / "machine" / "testnet_trial.py"
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "HL_ACCOUNT_ADDRESS", "HL_AGENT_KEY")}
    env["OI_NETWORK"] = "testnet"
    got = subprocess.run([sys.executable, "-I", str(script), "modify-attached"], cwd=tmp_path, env=env,
                         capture_output=True, text=True, timeout=60)
    assert "No module named" not in got.stderr, got.stderr[-500:]
    assert got.returncode == 2 and "absent" in got.stdout, (got.returncode, got.stdout, got.stderr[-300:])


def test_every_call_binds_to_the_real_sdk():
    """A permissive double hides the real SDK's contract (memory of 2026-09): each call the trial makes is bound to the
    installed hyperliquid SDK's own signature, with the very arguments the trial passes."""
    import inspect
    exchange = pytest.importorskip("hyperliquid.exchange").Exchange
    seen = {}

    class Recorder(Fake):
        def bulk_orders(self, *a, **k):
            seen["bulk_orders"] = (a, k)
            return super().bulk_orders(*a, **k)

        def modify_order(self, *a, **k):
            seen.setdefault("modify_order", (a, k))
            return super().modify_order(*a, **k)

        def cancel(self, *a, **k):
            seen.setdefault("cancel", (a, k))
            return super().cancel(*a, **k)

        def market_close(self, *a, **k):
            seen["market_close"] = (a, k)
            self.position = "0"
            return {"status": "ok"}

    class Filled(Recorder, Filling):
        pass
    _run(Recorder())
    _run(Filled())
    for name, (a, k) in seen.items():
        inspect.signature(getattr(exchange, name)).bind(None, *a, **k)      # None stands for self
    assert set(seen) == {"bulk_orders", "modify_order", "cancel", "market_close"}
