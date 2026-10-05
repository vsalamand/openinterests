"""DECIDING AGAIN (Vincent, 2026-10-05, frozen UX D4a, PROPOSAL §8.5).

A plan rejected, or approved but never executed (nothing filled), while it is
still valid, can be proposed again from its page: ONE press writes a request;
the notifier proposes the plan anew under a NEW number, on the same list —
a decision is never rewritten, an identifier never reused. The new card is
decided like any other (Approve, then Confirm). An approval the trader has
not consumed sends nothing once it is stale: the consumption wins, and the
plan is proposed again only once its former intention is dead.
"""
from __future__ import annotations

import json

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import notify
from openinterests.research.momentum_breakout import web_decide as W
from openinterests.research.paper.model import signal_number
from tests.momentum_v3_example import PID
from tests.test_momentum_testnet_trader import TN, Crash
from tests.test_momentum_web_decide import desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

import pytest


def requests(tn):
    got = registry.read(tn.sc.approval / notify.AGAIN)
    return [] if got["verdict"] == registry.ABSENT else got["lines"]


def proposals(tn):
    return [l for l in tn.lines("intentions.jsonl") if l.get("event") == "proposée"]


def rejected(tmp_path):
    tn = TN(tmp_path)
    tn.notify()
    assert tn.sc.press("r", PID)["verdict"] == "refusée"
    tn.notify()
    return tn


def test_a_rejected_plan_is_proposed_again_under_a_new_number_then_decided(tmp_path,
                                                                           sdk_types):
    tn = rejected(tmp_path)
    d = desk(tn)
    st = d.state(PID)
    assert st["panel"] == "rejected" and st["again"] is True
    out = d.press(PID, "again")
    assert out["ok"] and out["state"]["panel"] == "reopening" and len(requests(tn)) == 1
    tn.notify()
    first, second = proposals(tn)
    assert signal_number(second["intention_id"]) == signal_number(first["intention_id"]) + 1
    assert second["message_id"] == first["message_id"]            # the same list
    f = tn.sc.store.load(PID)
    assert (f["approval"]["intention_id"], f["decision"]["choice"]) == (
        second["intention_id"], "pending")
    assert [e["kind"] for e in f["events"]][-1] == "sent"
    #: the former decision stays as it was written
    decisions = [l for l in tn.lines("decisions.jsonl") if l.get("event") in ("approuvée", "refusée")]
    assert [(l["intention_id"], l["event"]) for l in decisions] == [(first["intention_id"], "refusée")]
    assert d.state(PID)["panel"] == "to_decide"
    assert d.press(PID, "approve")["ok"] and d.press(PID, "confirm")["ok"]
    tn.cycle(dt=2)
    assert len(tn.orders(buy=True)) == 1 and tn.held() == 370


def test_an_approval_never_executed_is_proposed_again(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    tn.tick("3.54")                                    # the ask above the buy limit: no trade
    tn.cycle(dt=2)
    assert tn.orders(buy=True) == []
    tn.notify()
    d = desk(tn)
    st = d.state(PID)
    assert st["panel"] == "not_executed" and st["again"] is True
    assert "above the buy limit" in st["say"]
    tn.tick("3.45")
    assert d.press(PID, "again")["ok"]
    tn.notify()
    assert len(proposals(tn)) == 2
    tn.confirm()
    tn.cycle(dt=2)
    assert len(tn.orders(buy=True)) == 1


def test_an_approval_confirmed_while_the_trader_was_stopped_sends_nothing_then_again(
        tmp_path, sdk_types):
    """THE CONSUMPTION WINS: an approval not consumed in time is never sent —
    zero order — and only then can the plan be proposed again."""
    tn = TN(tmp_path)
    tn.notify()
    tn.trader.close()
    tn.confirm()
    d = desk(tn)
    assert d.state(PID)["panel"] == "approved"
    assert not d.press(PID, "again")["ok"] and requests(tn) == []   # still consumable
    tn.trader = tn.new_trader()
    tn.trader.open_campaign()
    tn.trader.cycle()
    assert tn.book.calls == []
    assert d.state(PID)["panel"] == "not_executed"
    assert d.press(PID, "again")["ok"]


def test_a_filled_trade_is_not_decided_again(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    d = desk(tn)
    assert "again" not in d.state(PID)
    assert not d.press(PID, "again")["ok"] and requests(tn) == []


@pytest.mark.parametrize("change, why", [
    (lambda tn, f: f.update(status="closed"), "the plan has ended"),
    (lambda tn, f: setattr(tn.sc, "t", tn.sc.t + 3 * 86400), "the plan expired"),
])
def test_a_plan_no_longer_valid_is_not_proposed_again(tmp_path, sdk_types, change, why):
    tn = rejected(tmp_path)
    f = tn.sc.store.load(PID)
    change(tn, f)
    tn.sc.store.save(f)
    st = desk(tn).state(PID)
    assert st["again"] is False and why in st["again_why"]
    assert not desk(tn).press(PID, "again")["ok"] and requests(tn) == []


def test_pressed_twice_one_new_proposal(tmp_path, sdk_types):
    tn = rejected(tmp_path)
    d = desk(tn)
    assert d.press(PID, "again")["ok"]
    twice = d.press(PID, "again")
    assert not twice["ok"] and "already asked" in twice["say"]
    tn.notify()
    tn.notify()
    assert len(proposals(tn)) == 2 and len(requests(tn)) == 1


def test_a_run_cut_after_the_proposal_adopts_it_never_proposes_twice(tmp_path, sdk_types,
                                                                     monkeypatch):
    tn = rejected(tmp_path)
    desk(tn).press(PID, "again")
    original = notify.Notifier._again_sent

    def cut(self, f, line, *, adopted=False):
        raise Crash()
    monkeypatch.setattr(notify.Notifier, "_again_sent", cut)
    with pytest.raises(Crash):
        tn.notify()
    monkeypatch.setattr(notify.Notifier, "_again_sent", original)
    tn.notify()
    first, second = proposals(tn)
    assert tn.sc.store.load(PID)["approval"]["intention_id"] == second["intention_id"]


def test_the_rejected_card_keeps_its_decision_and_the_list_opens_the_new_card(tmp_path,
                                                                             sdk_types):
    tn = rejected(tmp_path)
    [card] = [m for m in tn.sc.double.envoyes.values() if m["text"].startswith("<b>#1 COINA")]
    desk(tn).press(PID, "again")
    tn.notify()
    assert card["text"] == "<b>#1 COINA · rejected</b> · no order"
    new = tn.sc.proposal(PID)
    [listed] = [m for m in tn.sc.double.envoyes.values() if m["reply_markup"]
                and "Open COINA" in json.dumps(m["reply_markup"])]
    assert listed["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == f"o:{new['nonce']}"
    tn.sc.open(PID)
    assert tn.sc.card(PID) is not None and tn.sc.press("a", PID)["verdict"] == "confirmation_demandee"


def test_again_needs_the_header_like_every_press(tmp_path, sdk_types):
    from tests.test_momentum_web_decide import _call
    tn = rejected(tmp_path)
    server = W.serve(desk(tn), 0)
    port = server.server_address[1]
    try:
        assert _call(port, "/api/again", body={"plan": PID}, header=False)[0] == 403
        status, got, _ = _call(port, "/api/again", body={"plan": PID})
        assert status == 200 and got["ok"] and len(requests(tn)) == 1
    finally:
        server.shutdown()


def _forged(tn):
    """A request written past the page's own checks: the notifier judges it itself."""
    w = registry.Writer(tn.sc.approval / notify.AGAIN)
    w.append({"event": "again_requested", "plan_id": PID,
              "intention_id": tn.sc.store.load(PID)["approval"]["intention_id"],
              "request_id": "forged", "at_ms": tn.sc.t * 1000})
    w.close()


def _consumable(tn):
    tn.trader.close()
    tn.confirm()


def _filled(tn):
    tn.confirm()
    tn.cycle(dt=2)


def _declared_by_hand(tn):
    """Rejected on Telegram, then taken by hand and declared on its page."""
    from openinterests.specialists import momentum_admin as admin
    tn.sc.press("r", PID)
    tn.notify()
    admin.declare(tn.sc.store, PID, {"at_ms": tn.sc.t * 1000, "entry_price": "3.45",
                                     "size": "100", "venue": "Hyperliquid Mainnet", "off_plan": [],
                                     "risk_taken_usd": "27.00", "risk_taken_pct": "0.36"},
                  now_ms=tn.sc.t * 1000)


@pytest.mark.parametrize("scene, why", [
    (_consumable, "its approval is still being carried out"),
    (_filled, "a trade was taken on it"),
    (_declared_by_hand, "a trade was taken on it"),
])
def test_the_notifier_judges_each_request_itself(tmp_path, sdk_types, scene, why):
    tn = TN(tmp_path)
    tn.notify()
    scene(tn)
    _forged(tn)
    tn.notify()
    assert len(proposals(tn)) == 1
    state = json.loads((tn.sc.root / notify.STATE).read_text())
    assert state["again"]["forged"] == f"not proposed again: {why}"
