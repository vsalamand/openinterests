"""A MANUAL TRADE IS TESTNET'S OWN (Vincent's test, 2026-11-03, SOL): « Testnet refuses this order now: the price 94.957
is 1.7 % away from Mainnet's 93.391: the plan's levels do not apply to it ». The networks' price match protects a
strategy's plan, whose levels come from Mainnet; a manual trade's prices are set on Testnet — no match to check, no
alert to send while it is held."""
from __future__ import annotations

from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_manual_trade_is_sent_whatever_mainnet_s_price(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.tn.main.mids["AVAX"] = "10.0"                             # Mainnet 5 % under Testnet's 10.5
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    got = s.desk.approve_asset("AVAX")
    assert got["ok"], got.get("say")
    st = got["state"]
    assert not st.get("refusal"), st.get("refusal")
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    assert s.entries(), "the manual order was not sent"
