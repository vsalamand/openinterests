"""THE TESTNET TRIAL OF « MOVE » AND « REMOVE » (scripts/machine/testnet_moves.py), over Hyperliquid's double: every step
played as written, long and short; the first surprise stops it; whatever happened, the market left empty; refused, nothing
sent. Never a network here."""
from __future__ import annotations

import importlib.util
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.account import sessions
from openinterests.orders import relay as RL
from openinterests.orders.state import State
from tests.test_orders_relay import A, KEY_A, Hyperliquid

SPEC = importlib.util.spec_from_file_location("testnet_moves", Path(__file__).parents[1] / "scripts" / "machine" / "testnet_moves.py")
moves = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(moves)


class Double(Hyperliquid):
    """The double, a trigger's limit kept when it is not at market."""

    def _order(self, w, grouping="na"):
        got = super()._order(w, grouping)
        t = w["t"].get("trigger")
        if t and not t["isMarket"]:
            self.resting[self.oid]["lim"] = w["p"]
        return got


@pytest.fixture
def trial(tmp_path, monkeypatch):
    hl = Double()
    State(tmp_path, A, "testnet").set_agent({"address": KEY_A, "valid_until": 10 ** 14})
    tr = RL.Trading(tmp_path, net="testnet", signer=moves.SIGNER, hl=hl)
    tr.budget.minute, tr.later = 10 ** 9, lambda job: None
    monkeypatch.setattr(tr, "_recover_l1", lambda p, sig: KEY_A)
    t = moves.Trial(tr, sessions.SessionStore(tmp_path / "s.json"), A, lambda *_: {"r": "0x9", "s": "0x9", "v": 28},
                    pause=lambda s: None)
    t.double = hl
    return t


def lines(capsys):
    return [json.loads(x) for x in capsys.readouterr().out.splitlines()]


def test_it_plays_every_step_long_and_short_and_leaves_nothing(trial, capsys):
    assert moves.run(trial, [("AVAX", True), ("AVAX", False)]) == 0
    out = lines(capsys)
    assert out[-1] == {"outcome": "clean", "left": {}, "all_as_expected": True}
    assert len([x for x in out if x.get("step")]) == 26 and all(x["ok"] for x in out if x.get("step"))
    assert trial.double.position == 0 and trial.double.resting == {}
    for p in trial.sent:                                    # $20 an order at most, its triggers reduce-only
        for w in p["action"].get("orders") or ():
            assert D(w["s"]) * D(w["p"]) <= 20 and (w["r"] or "limit" in w["t"])
    kept = next(x for x in out if " 5b " in x.get("step", ""))
    assert kept["sent"][0]["action"]["modifies"][0]["order"]["s"] == "1.53" and abs(D(kept["position"])) < D("1.53")
    assert "signature" not in json.dumps(out)


def _surprised(trial):
    """Its orders listed as not reduce-only: not what the trial placed."""
    real = trial.tr.hl.info
    trial.tr.hl.info = lambda b: [dict(o, reduceOnly=False) for o in real(b)] if b["type"] == "frontendOpenOrders" else real(b)


def test_the_first_surprise_stops_it_and_the_market_is_left_empty(trial, capsys):
    _surprised(trial)
    assert moves.run(trial, [("AVAX", True), ("AVAX", False)]) == 1
    out = lines(capsys)
    assert [x["ok"] for x in out if x.get("step")] == [False] and out[-1]["outcome"] == "clean"
    assert trial.double.position == 0 and trial.double.resting == {}


@pytest.mark.parametrize("held", (True, False))
def test_a_market_not_free_is_refused_nothing_sent(trial, capsys, held):
    if held:
        trial.double.position = D(1)
    else:
        trial.double.resting[5] = {"c": None, "tpsl": "sl", "b": False, "px": "9", "pos": False, "sz": "1"}
    assert moves.run(trial, [("AVAX", True)]) == 3 and trial.sent == [] and "refused" in lines(capsys)[-1]


def test_what_it_cannot_clean_or_read_is_said(trial, capsys):
    _surprised(trial)
    real = trial.double._apply
    trial.double._apply = lambda a: {"status": "err"} if a["type"] == "cancel" else real(a)
    assert moves.run(trial, [("AVAX", True)]) == 4
    assert lines(capsys)[-1]["outcome"] == "exposure"


def test_without_send_or_off_testnet_nothing_is_read_nor_sent(monkeypatch, capsys):
    monkeypatch.setattr(RL, "Hyperliquid", None)
    assert moves.main([]) == 0
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert moves.main(["--send"]) == 2
