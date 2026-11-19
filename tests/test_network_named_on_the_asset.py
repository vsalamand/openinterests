"""TWO NETWORKS ON ONE PAGE, EACH NAMED (Vincent, 2026-11-14): on Testnet an asset's page shows an idea judged on
Mainnet's candles beside a chart and an order ticket that are Testnet's. « Identifier explicitement le prix et les
observations Mainnet de l'idée, et le contexte d'exécution Testnet du graphique et du ticket » — no figure changes:

- the idea's card: « Mainnet price », its first row, live on Mainnet's stream; its trigger « Trigger · Mainnet »;
- the ticket: « Testnet price », live on Testnet's stream, from the preparation's first row;
- on Mainnet nothing is named (Vincent, 2026-10-19: Mainnet never is), and the figures are the same;
- the header's Mark, Testnet's: « Testnet mark »; a market Testnet does not trade keeps « Mark »;
- the lists of ideas — Strategies › Ideas, the asset's left list —: « Mainnet prices »;
- a price inside a block of the other network follows its own network's stream only (`ui.LIVE_JS`)."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import asset_page, ui
from openinterests.research.momentum_breakout import idea_card
from tests.test_ideas_use_plan import _idea


def _card(mark="3955"):
    return idea_card.block("xyz:GOLD", [_idea()], {}, mark=mark, price=mark, chosen=None, use=True)


def test_on_testnet_the_idea_card_names_its_price_mainnet_s_first_and_live_on_mainnet_s_stream():
    html = _card()
    first = re.search(r'<div class="ib">(.*?)<div class="cr"><span>Entry', html).group(1)
    assert first == ('<div data-net="main" data-coin="xyz:GOLD"><div class="cr"><span>Mainnet price</span>'
                     '<b><span data-px>$3,955.0</span></b></div></div>')
    assert '<div class="ig">Trigger · Mainnet</div>' in html


def test_without_a_price_read_the_idea_s_price_waits_as_a_skeleton_never_a_word():
    assert ('<span>Mainnet price</span><b><span class="oi-sk" aria-busy="true" data-px></span></b>'
            in _card(mark=None))


def test_on_mainnet_the_card_names_no_network_and_its_figures_are_the_same(monkeypatch):
    testnet = _card()
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    mainnet = _card()
    assert "Mainnet" not in mainnet and "Testnet" not in mainnet
    rows = lambda x: re.findall(r'<div class="cr"><span>([^<]+)</span><b[^>]*>(.*?)</b></div>', x)  # noqa: E731
    assert [r for r in rows(testnet) if r[0] != "Mainnet price"] == rows(mainnet)


def test_an_unset_network_names_none():
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.delenv("OI_NETWORK", raising=False)
    try:
        assert "Mainnet" not in _card()
    finally:
        monkeypatch.undo()


def _ticket(**k):
    return asset_page.prepare_panel(dict({"coin": "SOL", "draft": {"direction": "short", "kind": "limit"}}, **k))


def test_on_testnet_the_ticket_names_its_price_testnet_s_first_and_live():
    html = _ticket()
    assert re.search(r'</div><div class="hr"><span>Testnet price</span><b class=""><span class="oi-sk" '
                     r'aria-busy="true" data-px></span></b></div><div class="hr ef" data-row="entry">', html)


def test_on_mainnet_and_on_a_market_testnet_does_not_trade_the_ticket_names_no_price(monkeypatch):
    assert "Testnet price" not in _ticket(not_traded=True)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert "price</span>" not in _ticket() and "Mainnet" not in _ticket()


ONE = dict(_idea(), coin="SOL")


def test_each_list_of_ideas_names_its_prices_mainnet_s_on_testnet_and_none_on_mainnet(tmp_path, monkeypatch):
    from openinterests.research.momentum_breakout import idea_list
    from openinterests.research.strategies import ideas_page
    from tests import test_strategies_ideas_page as tp
    tp.real_day(tmp_path)

    def lists():
        return (re.search(r'<span class="icap">(.*?)<span class="iupd">', ideas_page.page(tmp_path, now_ms=tp.NOW)).group(1),
                re.search(r'<div class="chd">(.*?)</div>', idea_list.section(
                    [ONE], {}, strategies=[], states={}, now_ms=tp.NOW)).group(1))
    cap, left = lists()
    #: A LIST WITHOUT A PRICE NAMES NONE
    assert "Mainnet" not in idea_list.section([], {}, strategies=[], states={}, now_ms=tp.NOW)
    assert cap == "<span class=inet>Mainnet prices<i> · </i></span>"
    assert left.endswith('<span class="grow"></span><span class="cnet">Mainnet prices</span>')
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert not any("Mainnet" in x for x in lists())


def test_the_header_names_its_mark_testnet_s_and_a_market_testnet_does_not_trade_keeps_mark():
    f = {"mark": "10.5", "volume": "1", "oi": "1", "funding": None, "price_change": {}}
    assert "<em>Testnet mark</em>" in asset_page.head("SOL", f, live_mark=True)
    assert "<em>Mark</em>" in asset_page.head("SOL", f, live_mark=False)


@pytest.mark.render
@pytest.mark.journey
def test_a_price_follows_its_own_network_s_stream_inside_a_block_of_the_other(browser):
    """The idea's « Mainnet price » sits inside the page's Testnet block: Testnet's ticks never write it."""
    page = browser.new_page()
    stub = ("<script>window.__ws={};window.WebSocket=function(u){window.__ws[u]=this;};"
            "window.WebSocket.prototype.send=function(){};</script>")
    page.set_content(stub + '<div data-net="test" data-coin="SOL"><span id="t" data-px>—</span>'
                     '<div data-net="main" data-coin="SOL"><span id="m" data-px>—</span></div></div>'
                     f"<script>{ui.LIVE_JS}</script>")

    def tick(url, mid):
        page.evaluate("([u,m])=>window.__ws[u].onmessage({data:JSON.stringify({channel:'allMids',data:{mids:{SOL:m}}})})",
                      [url, mid])
    tick("wss://api.hyperliquid.xyz/ws", "72.926")
    tick("wss://api.hyperliquid-testnet.xyz/ws", "65.325")
    assert page.inner_text("#m") == "$72.926" and page.inner_text("#t") == "$65.325"
    tick("wss://api.hyperliquid-testnet.xyz/ws", "65.1")
    assert page.inner_text("#m") == "$72.926" and page.inner_text("#t") == "$65.100"
    page.close()


from tests.test_asset_page import browser  # noqa: E402,F401
