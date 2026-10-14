"""LOT 6B, THE CIRCUIT'S PART (swing product mandate, revision 4, §0bis.8), end to end on the strict Testnet double:
the rule the recommendation carries is sealed in the order's proposal, so approving the trade approves it; the
trader alone closes, reduce-only, by the close path the web's Close position uses; a time exit at the N-th close of
the entry's timeframe after the fill and not before; a structural exit once the engine wrote « thesis invalid » for
this trade after its fill; a hold never; the exit said and counted with its reason; a trade approved without the
rule — every position opened before it — is held exactly as today."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.research import exit_rules as xr
from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import testnet as tn
from tests import test_recommendations_trader as rtt
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

H = 14_400_000
TIME = {"kind": "time_exit", "n": 2, "timeframe": "4h"}
THESIS = {"kind": "structural_exit", "timeframe": "4h", "level": "c", "name": "C", "price": "3.30", "side": "below"}


BASE = rtt.a_rec


def scene(tmp_path, monkeypatch, rule):
    monkeypatch.setattr(rtt, "a_rec", lambda t, **o: BASE(t, **({"exit_rule": rule} if rule else {}), **o))
    s = rtt.RecTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    assert s.tn.held() == 180
    return s


def fill_ms(s) -> int:
    return int(next(e for e in recs.events_of(s.tn.sc.root, s.r["id"]) if e["kind"] == "filled")["at_ms"])


def until(s, ms):
    """The trader's clock moved to `ms`, managed there."""
    s.tn.cycle(dt=max(1, (ms - s.tn.sc.t * 1000) // 1000))


def closes(s):
    """The reduce-only IOC sales sent: the closes, never the stop or the Target sale."""
    return [c for c in s.tn.orders(buy=False, reduce_only=True) if c["type"] == {"limit": {"tif": "Ioc"}}]


def test_the_rule_is_sealed_in_the_proposal_a_hold_adds_nothing(tmp_path, monkeypatch, sdk_types):
    timed = scene(tmp_path / "a", monkeypatch, TIME).proposal()["expected_return"]
    held = scene(tmp_path / "b", monkeypatch, None).proposal()["expected_return"]
    assert timed == held + xr.sealed(TIME) and xr.sealed(TIME).startswith("; or closed at the 4h close 2 candles")
    assert xr.sealed({"kind": "hold"}) == "" and held.endswith("or it exits at the stop")


def test_a_time_exit_closes_at_the_n_th_close_after_the_fill_and_not_before(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path, monkeypatch, TIME)
    due = xr.time_due_ms(TIME, fill_ms(s))
    assert due == (fill_ms(s) // H + 2) * H
    until(s, due - 2000)
    assert s.tn.held() == 180 and not s.tn.log("close_requested") and closes(s) == []
    s.tn.cycle(dt=11)                                           # the first management at or after the close
    assert len(closes(s)) == 1
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    [asked] = s.tn.log("close_requested")
    assert asked["rule"] == "time exit" and due <= asked["at_ms"] < due + 11_000
    sent = s.tn.log("close_sent")
    assert sent and all(l["rule"] == "time exit" for l in sent)
    [closed] = s.tn.log("closed")
    assert closed["outcome"] == "time exit" and closed["pnl_usd"] is not None
    assert "Closed · Time exit" in "\n".join(s.tn.sent)
    assert tn.by_intention(s.tn.log())[asked["intention_id"]]["closed"]["outcome"] == "time exit"
    assert [e["kind"] for e in recs.events_of(s.tn.sc.root, s.r["id"])].count("exit") == 1


def write_invalid(s, *, close_ms, intention=None):
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    r = json.loads(path.read_text())
    r["events"].append({"kind": "thesis_invalid", "close_ms": close_ms, "close": "3.29", "level": "3.30",
                        "intention_id": intention or s.tn.log("sent")[0]["intention_id"], "timeframe": "4h"})
    path.write_text(json.dumps(r))


def test_a_structural_exit_closes_once_the_thesis_is_invalid_after_the_fill(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path, monkeypatch, THESIS)
    for _ in range(20):                                         # the price wanders: no event, no close
        s.tn.cycle(dt=600)
    assert s.tn.held() == 180
    write_invalid(s, close_ms=fill_ms(s) - 1)                   # a close before the fill: not this trade's
    write_invalid(s, close_ms=fill_ms(s) + H, intention="another-attempt")
    s.tn.cycle(dt=11)
    assert s.tn.held() == 180 and not s.tn.log("close_requested") and closes(s) == []
    write_invalid(s, close_ms=fill_ms(s) + H)
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    [closed] = s.tn.log("closed")
    assert closed["outcome"] == "thesis exit"
    assert "Closed · Thesis exit" in "\n".join(s.tn.sent)
    #: reduce-only, by the close path: never an order that adds
    assert closes(s) and all(c["reduce_only"] for c in s.tn.orders(buy=False))


def test_a_hold_never_closes(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path, monkeypatch, {"kind": "hold"})
    for _ in range(30):
        s.tn.cycle(dt=3600)
    assert s.tn.held() == 180 and not s.tn.log("close_requested") and not s.tn.log("closed") and closes(s) == []


@pytest.mark.parametrize("rule", [TIME, THESIS])
def test_a_trade_approved_without_the_rule_is_held_as_today(tmp_path, monkeypatch, sdk_types, rule):
    """A POSITION OPENED BEFORE THE RULE (memory: the isolated margin's rule closed PYTH #76 at a restart): its
    proposal was sealed without the rule — the record carrying one afterwards changes nothing."""
    s = scene(tmp_path, monkeypatch, None)
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "exit_rule": rule}))
    write_invalid(s, close_ms=fill_ms(s) + H)
    s.tn.restart()
    for _ in range(30):
        s.tn.cycle(dt=3600)
    assert s.tn.held() == 180 and not s.tn.log("close_requested") and not s.tn.log("closed")


def test_a_user_close_stays_closed_by_you(tmp_path, monkeypatch, sdk_types):
    """The web's Close position, under a rule not yet due, keeps its own reason."""
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    s = scene(tmp_path, monkeypatch, TIME)
    d = Desk(s.tn.sc.service, Sessions(s.tn.sc.root / "sessions.json", clock=lambda: s.tn.sc.t))
    assert d.press(s.r["id"], "close")["ok"] and d.press(s.r["id"], "close_confirm")["ok"]
    for _ in range(4):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    [closed] = s.tn.log("closed")
    assert closed["outcome"] == "closed by you" and all("rule" not in l for l in s.tn.log("close_sent"))


def test_a_short_under_a_time_exit_is_bought_back_reduce_only(tmp_path, monkeypatch, sdk_types):
    monkeypatch.setattr(rtt, "a_rec", lambda t, **o: BASE(t, exit_rule=TIME, **o))
    s = rtt.ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    assert s.tn.held() == -389
    until(s, xr.time_due_ms(TIME, fill_ms(s)))
    for _ in range(4):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    [closed] = s.tn.log("closed")
    assert closed["outcome"] == "time exit"
    buys = s.tn.orders(buy=True)
    assert buys and all(c["reduce_only"] for c in buys)                         # buy-backs only, never an addition


def test_an_incomplete_rule_close_says_what_remains_open_its_stop_and_asks_for_a_check(tmp_path, monkeypatch, sdk_types):
    """REVISION 3 (Vincent, 2026-10-14): the quantity still OPEN, whether ITS STOP still protects it (the resting stop
    read: price and quantity covered), and a HUMAN CHECK — no promise of a retry: after its five attempts the rule's
    close sends nothing more (its request is the trader's own, noted once)."""
    s = scene(tmp_path, monkeypatch, TIME)
    s.tn.book.ioc_fraction = D("0.5")
    until(s, xr.time_due_ms(TIME, fill_ms(s)))
    s.tn.cycle(dt=11)
    s.tn.book.ioc_fraction = D(0)
    for _ in range(8):
        s.tn.cycle(dt=11)
    said = [m for m in s.tn.sent if "not complete" in m]
    left = s.tn.held()
    [stop] = s.tn.stops().values()
    assert 0 < left < 180 and stop["sz"] == left and len(said) == 1
    assert said[0] == (f"⚠️ <b>#1 COINA · time exit not complete · {left} COINA still open · stop 3.18 resting for "
                       f"{left} ✓ · check it yourself</b> · Testnet"), said
    assert "retry" not in said[0] and "press Close position" not in said[0]
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert len(s.tn.log("close_sent")) == 5


def test_an_incomplete_rule_close_without_a_resting_stop_says_so(tmp_path, monkeypatch, sdk_types):
    """Testnet refuses every stop: the alert says « NO stop resting », never a protection it does not hold."""
    s = scene(tmp_path, monkeypatch, TIME)
    original = s.tn.book.order

    def refuse_triggers(name, is_buy, sz, px, order_type, reduce_only, cloid):
        if "trigger" in order_type:
            s.tn.book.calls.append({"verb": "order", "type": order_type})
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Invalid trigger price."}]}}}
        return original(name, is_buy, sz, px, order_type, reduce_only, cloid)
    for o in list(s.tn.stops()):
        s.tn.book.resting.pop(o)                                   # the stop gone from Testnet
    s.tn.book.order = refuse_triggers
    s.tn.book.ioc_fraction = D(0)
    until(s, xr.time_due_ms(TIME, fill_ms(s)))
    for _ in range(8):
        s.tn.cycle(dt=11)
    said = [m for m in s.tn.sent if "not complete" in m]
    assert said == ["⚠️ <b>#1 COINA · time exit not complete · 180 COINA still open · NO stop resting · check it "
                    "yourself</b> · Testnet"], said
