"""THE PAGES AND THE MESSAGES NAME TESTNET, NEVER MAINNET (Mainnet readiness plan, M1, part 4; Vincent 2026-10-19).

On Testnet every text stays as validated (the references are unchanged): « Testnet » says the trade is not real. On
Mainnet no text names the network (a global rule, Vincent 2026-10-19); a sentence true on Testnet only is not said there (« Testnet funds — no real capital », « Mainnet is never decided
here »); and Testnet's own rules — the price match between the two networks at the send, the drift alert on an open
trade — do not apply: on Mainnet there is one price.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import testnet, ui, web
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_the_messages_and_the_pages_name_testnet(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "testnet")
    assert testnet._head(3, "BTC", "order sent").endswith(" · Testnet")
    #: THE NETWORK IN THE ACCOUNT MENU (framing 61, N3), opened by the chip of every page
    with ui.account("0x2e5000000000000000000000000000000000006ba7"):
        assert '<span>Network</span><b class="anet"><i></i>Testnet</b>' in ui.shell("Portfolio", "Portfolio", "")
    assert "Testnet orders are off" in rt.TRANSIENT


def test_on_mainnet_no_message_nor_label_names_the_network(monkeypatch):
    """Vincent, 2026-10-19: « il est hors de question d'afficher le nom du réseau […] ni nulle part ailleurs »: on
    Mainnet neither the top bar nor the account menu names a network."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert testnet._head(3, "BTC", "order sent") == "<b>#3 BTC · order sent</b>"
    with ui.account("0x2e5000000000000000000000000000000000006ba7"):
        shell = ui.shell("Portfolio", "Portfolio", "")
    assert "Mainnet" not in shell and "netl" not in shell and "acctm" not in shell and "Network" not in shell
    assert 'id="oiacct"' in shell
    assert "orders are off" in rt.TRANSIENT and "orders are not authorized" in rt.TRANSIENT


def test_a_sentence_true_on_testnet_only_is_not_said_on_mainnet(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert "Mainnet is never decided here" not in web.pair_page(0)
    monkeypatch.setenv("OI_NETWORK", "testnet")
    assert "Testnet orders only: Mainnet is never decided here." in web.pair_page(0)


@pytest.mark.parametrize("net, read", [("testnet", True), ("mainnet", False)])
def test_the_drift_alert_is_testnet_s_own_rule(net, read, monkeypatch):
    """An open trade's drift from Mainnet's price is watched on Testnet only: on Mainnet there is one price."""
    from types import SimpleNamespace
    from openinterests.research.momentum_breakout import trader as T
    monkeypatch.setenv("OI_NETWORK", net)
    asked = []
    me = SimpleNamespace(_mainnet_mid=lambda coin: asked.append(coin))
    T.Trader._divergence(me, {"coin": "BTC", "log": []}, None)
    assert asked == (["BTC"] if read else [])


@pytest.mark.parametrize("net, residual, where", [
    ("testnet", "Testnet funds — no real capital", "on Testnet"),
    ("mainnet", "real capital — a gap past the stop is not bounded", "on Hyperliquid")])
def test_a_recommendation_s_sealed_order_names_its_network_and_a_true_residual(net, residual, where, monkeypatch,
                                                                             tmp_path):
    from openinterests.research.momentum_breakout import profile
    monkeypatch.setenv("OI_NETWORK", net)
    profile.write_profile(tmp_path, "400", at_ms=1791000000000)
    profile.write_risk(tmp_path, "pct", "1", at_ms=1791000000000)
    profile.write_max_drawdown(tmp_path, "100", at_ms=1791000000000)
    r = {"id": "ttttt--ALGO-1", "instrument": "ALGO", "direction": "long", "status": "open", "network": "mainnet",
         "entry": {"how": "the close", "reference_price": "0.12773", "worst_entry": "0.12900"},
         "stop": "0.11780", "target": {"kind": "2 R", "price": "0.15140"},
         "risk": {"base": "allocated", "base_amount": "400", "per_plan": "0.01", "size": "446", "loss": "4.99520",
                  "estimate": True, "base_set_at": "2026-09-29T18:51:36.375Z"},
         "strategy": {"id": "ttttt", "name": "Ttttt", "sha256": "61ee660cc61325d3c4304bb5517a95f5e9289ac33e68c8e6f7ccb427"
                      "b437a04e", "version": 3},
         "valid_until": "2026-10-12T16:00:00.000Z", "valid_until_ms": 1791820800000,
         "issued_at": "2026-10-11T16:02:00.449Z", "verdicts": []}
    fiche, why = rt.testnet_proposal(r, 60, 1791790000, account="0xabc", sz_decimals=0, root=tmp_path)
    assert why == "" and fiche["network"] == net
    assert fiche["unbounded_residual"] == residual and fiche["exposure_after"].endswith(where)


def test_on_mainnet_the_whole_journey_runs_sent_protected_moved_closed(tmp_path, sdk_types, monkeypatch):
    """Mainnet capture, 2026-10-19: the price match between the two networks stayed armed with no second price —
    every Mainnet send was refused « no Mainnet price could be read ». On Mainnet, one price: the confirmed order
    leaves, fills, is protected at its stop, the stop moves, the position closes by you, its exit bounded by
    Mainnet's mid. The scene runs on the double; nothing reaches a network."""
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    from tests.test_recommendations_trader import RecTN
    from tests.test_swing_move_stop import ask, stops
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    s = RecTN(tmp_path)
    assert s.tn.trader.opened and s.tn.trader.tx.network == "mainnet"
    s.confirm()
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True), [l["why"] for l in s.tn.log("no_trade")]
    s.tn.cycle(dt=11)
    held = s.tn.held()
    assert held > 0 and stops(s.tn) == [D(s.r["stop"])]
    ask(s.tn, "3.30")
    s.tn.cycle(dt=11)
    assert stops(s.tn) == [D("3.30")]
    d = Desk(s.tn.sc.service, Sessions(s.tn.sc.root / "sessions.json", clock=lambda: s.tn.sc.t))
    assert d.press(s.r["id"], "close")["ok"] and d.press(s.r["id"], "close_confirm")["ok"]
    for _ in range(4):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0 and [l["outcome"] for l in s.tn.log("closed")] == ["closed by you"]
    [exit_ack] = [l for l in s.tn.trader.ex.journal.read() if "reference_mid" in l]
    assert exit_ack["reference_mid"] is not None and exit_ack["limit_px"] is not None


def test_on_mainnet_the_desk_offers_the_plan_with_no_price_match(tmp_path, sdk_types, monkeypatch):
    """The decision desk reads the trader's own rules: on Mainnet, no match against a second network's price."""
    from tests.test_parcours_common import Path_
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    s = Path_(tmp_path)
    s.tn.cycle()
    r = s.recs["other"]
    s.propose()
    st = s.desk().state(r["id"])
    assert st["panel"] == "to_decide" and not st.get("refusal"), st


def test_the_decision_script_says_no_network_of_its_own_off_testnet(monkeypatch):
    """Off Testnet the page's decision script never says « Testnet » in its own words: « not listed on Testnet »
    stayed on Mainnet (review of the Mainnet screens, 2026-10-19); on Testnet it is the validated script, byte for
    byte."""
    import re
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    panel = web.decision_panel({"plan_id": "p"})
    assert re.findall(r'"[^"\n]*(?:Testnet|Mainnet)[^"\n]*"', panel) == []
    monkeypatch.setenv("OI_NETWORK", "testnet")
    assert web.DECIDE_JS in web.decision_panel({"plan_id": "p"}) and "data-net" not in web.decision_panel({"plan_id": "p"})
