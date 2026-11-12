"""THE REVIEW OF THE JOURNEYS (2026-11-12, Vincent: « prends de la hauteur et mets-toi à la place d'un utilisateur ») —
the ordinary defects found and closed, each its counter-case."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import asset_page, portfolio_page, trades, ui


def test_on_testnet_the_asset_header_waits_for_the_order_network_s_mark_never_mainnet_s_first():
    """Counter-case observed on the served product: BTC's page drew Mainnet's $71,522 then Testnet's $73,219 — the P&L
    of a Testnet position read at the wrong price for its first seconds."""
    f = {"mark": D("71522"), "price_change": {"24h": D("-4.3")}, "volume": D("3.4e9"), "oi": D("2.8e9"),
         "funding": D("0.000012")}
    testnet = asset_page.head("BTC", f, live_mark=True)
    assert "71,522" not in testnet and 'data-px' in testnet and "oi-sk" in testnet
    assert '<span data-px>$71,522</span>' in asset_page.head("BTC", f)


def test_portfolio_s_tabs_stand_before_every_page_s_column_and_say_risk_to_set():
    """Counter-case observed: the tabs started at 28, 320, 336 or 66 px depending on the page — inside each column."""
    with ui.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", 1):
        page = portfolio_page.frame("Risk", "<p>x</p>")
        assert page.startswith(portfolio_page.nav("Risk")) and 'Risk<i class="odot"' in page


def test_a_position_says_stop_then_target_on_a_phone_as_on_a_desktop():
    assert trades._tpsl_line(D("126217"), D("58250")) == '<div class="sub">Stop · Target $58,250 · $126,217</div>'
