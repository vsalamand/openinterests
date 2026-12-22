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
    assert len([x for x in out if x.get("step")]) == 32 and all(x["ok"] for x in out if x.get("step"))
    assert trial.double.position == 0 and trial.double.resting == {}
    for p in trial.sent:                                    # $20 an order at most, its triggers reduce-only
        for w in p["action"].get("orders") or ():
            assert D(w["s"]) * D(w["p"]) <= 20 and (w["r"] or "limit" in w["t"])
    kept = next(x for x in out if " 5b " in x.get("step", ""))
    assert kept["sent"][0]["action"]["modifies"][0]["order"]["s"] == "1.53" and abs(D(kept["position"])) < D("1.53")
    assert "signature" not in json.dumps(out)
    limits = [x for x in out if "Take Profit Limit" in x.get("step", "")]
    assert len(limits) == 2 and [x["sent"] for x in out if " 6e " in x.get("step", "")] == [[], []]
    #: EACH POSITION CLOSED BEFORE ITS ORDERS ARE CANCELLED
    ends = [p["action"] for p in trial.sent][-2:]
    assert [a["type"] for a in ends] == ["order", "cancel"] and ends[0]["orders"][0]["r"]


def _closing(trial, answer):
    """Each reduce-only order at market answered by `answer(how many before)`, None: as the double does."""
    real, seen = trial.double._apply, []

    def apply(a):
        if a["type"] == "order" and a["orders"][0]["r"] and "limit" in a["orders"][0]["t"]:
            seen.append((D(a["orders"][0]["p"]), dict(trial.double.resting)))
            got = answer(len(seen) - 1)
            if got:
                return got
        assert a["type"] != "cancel" or not seen or trial.double.position == 0, "orders cancelled over a position"
        return real(a)
    trial.double._apply = apply
    return seen


REFUSED = {"status": "ok", "response": {"type": "order", "data": {"statuses": [{"error": "could not immediately match"}]}}}


@pytest.mark.parametrize("long", (True, False))
def test_a_close_not_done_is_sent_again_wider_its_stops_kept_until_flat(trial, capsys, long):
    _surprised(trial)
    seen = _closing(trial, lambda n: REFUSED if n < 2 else None)
    assert moves.run(trial, [("AVAX", long)]) == 1
    assert lines(capsys)[-1]["outcome"] == "clean" and trial.double.position == 0 and trial.double.resting == {}
    at = [px for px, _r in seen]
    assert (at[0] > at[-1] if long else at[0] < at[-1]) and all(r for _px, r in seen)
    #: ITS $25 IN TWO, each between Hyperliquid's $10 and $20
    done = [w for p in trial.sent if p["action"]["type"] == "order" for w in p["action"]["orders"] if w["r"] and "limit" in w["t"]][2:]
    assert len(done) == 2 and all(10 <= D(w["s"]) * D(w["p"]) <= 20 for w in done)


@pytest.mark.parametrize("long", (True, False))
def test_a_position_never_closed_keeps_its_stops_and_it_is_said(trial, capsys, long):
    _surprised(trial)
    _closing(trial, lambda n: REFUSED)
    assert moves.run(trial, [("AVAX", long)]) == 4
    out = lines(capsys)
    assert out[-1]["outcome"] == "exposure" and [v["tpsl"] for v in trial.double.resting.values()].count("sl") == 2
    assert any(x.get("not_closed") == "AVAX" and x["resting"] == 3 for x in out)


def test_a_position_not_read_is_never_taken_for_closed(trial, capsys):
    _surprised(trial)
    real, held = trial.held, []

    def unread(coin):
        held.append(coin)
        if len(held) > 2:                                   # its opening and its first step read, then never again
            raise OSError
        return real(coin)
    trial.held = unread
    assert moves.run(trial, [("AVAX", True)]) == 5
    assert "cancel" not in [p["action"]["type"] for p in trial.sent] and lines(capsys)[-1]["outcome"] == "unknown"


@pytest.mark.parametrize("what", ("two sent", "its side", "its type"))
def test_an_accepted_move_that_is_not_one_order_the_same_but_its_price_is_a_surprise(trial, capsys, what):
    real = trial.double._modify

    def modify(oid, w):
        got = real(oid, w)
        o = trial.double.resting[trial.double.oid]
        if what == "its side":
            o["b"] = not o["b"]
        elif what == "its type":
            o["lim"] = o["px"]
        return got
    trial.double._modify = modify
    if what == "two sent":
        press = trial.press

        def twice(coin, gesture, **body):
            got = press(coin, gesture, **body)
            trial.tr.hl.exchange({"action": {"type": "noop"}, "nonce": 1})
            return got
        trial.press = twice
    assert moves.run(trial, [("AVAX", True)]) == 1
    assert [x["ok"] for x in lines(capsys) if x.get("step")] == [True, False]


def test_a_lost_pipe_changes_nothing_and_every_line_is_in_the_file(trial, monkeypatch, tmp_path):
    class Lost:
        def write(self, _text):
            raise BrokenPipeError

        flush = write
    monkeypatch.setattr(moves, "LOG", tmp_path / "moves.jsonl")
    monkeypatch.setattr(moves.sys, "stdout", Lost())
    assert moves.run(trial, [("AVAX", True)]) == 0
    out = [json.loads(x) for x in (tmp_path / "moves.jsonl").read_text().splitlines()]
    assert out[-1]["outcome"] == "clean" and len([x for x in out if x.get("step")]) == 16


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
