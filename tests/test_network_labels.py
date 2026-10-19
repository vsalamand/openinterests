"""THE PAGES AND THE MESSAGES NAME THE CIRCUIT'S NETWORK (Mainnet readiness plan, M1, part 4).

On Testnet every text stays as validated (the references are unchanged). On Mainnet the same texts name Mainnet; a
sentence true on Testnet only is not said there (« Testnet funds — no real capital », « Mainnet is never decided
here »); and Testnet's own rules — the price match between the two networks at the send, the drift alert on an open
trade — do not apply: on Mainnet there is one price.
"""
from __future__ import annotations

import pytest

from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import testnet, ui, web


@pytest.mark.parametrize("net, said", [("testnet", "Testnet"), ("mainnet", "Mainnet")])
def test_the_messages_and_the_pages_name_the_circuit_s_network(net, said, monkeypatch):
    monkeypatch.setenv("OI_NETWORK", net)
    assert testnet._head(3, "BTC", "order sent").endswith(f" · {said}")
    assert f'<summary>{said}' in ui.shell("Positions", "Positions", "")
    assert any(t == f"{said} orders are off" for t in rt.TRANSIENT)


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
    ("mainnet", "real capital — a gap past the stop is not bounded", "on Mainnet")])
def test_a_recommendation_s_sealed_order_names_its_network_and_a_true_residual(net, residual, where, monkeypatch,
                                                                             tmp_path):
    from openinterests.research.momentum_breakout import profile
    monkeypatch.setenv("OI_NETWORK", net)
    profile.write_profile(tmp_path, "400", at_ms=1791000000000)
    profile.write_risk(tmp_path, "pct", "1", at_ms=1791000000000)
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
