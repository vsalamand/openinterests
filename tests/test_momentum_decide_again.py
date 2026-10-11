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




def test_a_former_plan_is_never_proposed_again_nor_upgraded_nor_reentered(tmp_path, sdk_types):
    """Execution mandate, decision 1 (Vincent's STOP of 2026-10-11, BRENTOIL listed three times): Momentum
    recommends through the common path; a former plan sends no new order — rejected and asked again, its
    proposal reopened, or its trade closed by hand, nothing new is proposed. Its structure, still valid, is a
    recommendation (tests/test_recommendations_trader.py covers deciding again and the upgrade there)."""
    tn = rejected(tmp_path)
    before = proposals(tn)
    _forged(tn)
    n = notify.Notifier(root=tn.sc.root, approval_dir=tn.sc.approval, transport=tn.sc.double, jeton="j", chat=1,
                        clock=lambda: tn.sc.t, testnet_info=tn.book.http)
    n.now_s, n.now_ms = int(tn.sc.t), int(tn.sc.t) * 1000
    out = {"proposed": [], "not_sent": [], "decided": [], "closed": [], "notified": [], "busy": None}
    for step in (n._upgrade, n._again, n._reenter):
        step(out)
    tn.notify()
    assert proposals(tn) == before and "upgraded" not in out
