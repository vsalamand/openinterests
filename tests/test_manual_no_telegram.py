"""NO TELEGRAM MESSAGE FOR A MANUAL TRADE (arbitrage A, ratified by Vincent 2026-11-02; manual trade process mandate,
revision 6, §0quinquies.10, lot 4): neither a card nor its follow — the order sent, filled, protected, the Target sale,
the exit —; its follow is read on its asset's page. The trader's CRITICAL ALERTS (« ⚠️ », a protection not resting,
an outcome uncertain) still leave: they guard a position really held. A strategy's trade keeps every message. On the
Testnet double."""
from __future__ import annotations

from tests.manual_scene import Manual
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_manual_trade_from_its_order_to_its_exit_says_nothing_on_telegram(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10.2", stop="10", target="12")
    s.confirm(m)
    s.tn.cycle(dt=2)
    s.fill_at("10.2")
    s.fill_at("12.1")
    assert s.log("closed")
    assert s.tn.sent == [] and s.tn.edits == []


def test_a_critical_alert_still_leaves_for_a_manual_trade(tmp_path, sdk_types):
    s = Manual(tmp_path, mark="10.5")
    m = s.create(kind="limit", price="10.2", stop="10", target="12")
    line, _q = s.confirm(m)
    tr = s.tn.trader
    assert tr._say(f"{line['intention_id']}:unprotected", "⚠️ <b>#1 AVAX · no stop resting</b>") is True
    assert s.tn.sent == ["⚠️ <b>#1 AVAX · no stop resting</b>"]
    assert tr._say(f"{line['intention_id']}:exit", "<b>#1 AVAX · Closed</b>") is False
