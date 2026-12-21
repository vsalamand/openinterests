"""TWO NETWORKS ON ONE PAGE (Vincent, 2026-11-14): on Testnet an asset's page shows an idea judged on Mainnet's candles
beside a chart and an order ticket that are Testnet's — no figure changes. Mainnet is never shown (Vincent, 2026-11-22:
« On n'affiche jamais "Mainnet" dans le produit », which retires the « Mainnet » labels of 2026-11-14):

- the idea's card: « Price », its first row, live on Mainnet's stream; its trigger « Trigger »;
- the ticket: « Testnet price », live on Testnet's stream, from the preparation's first row;
- on Mainnet nothing is named (Vincent, 2026-10-19: Mainnet never is), and the figures are the same;
- the header's Mark, Testnet's: « Testnet mark »; a market Testnet does not trade keeps « Mark »;
- the lists of ideas — Strategies › Ideas, the asset's left list —: no network named;
- a price inside a block of the other network follows its own network's stream only (`ui.LIVE_JS`)."""
from __future__ import annotations

import json
import re

import pytest

from openinterests.app import asset_page, ui
from openinterests.app import idea_card
from tests.test_ideas_use_plan import _idea


def _card(mark="3955"):
    return idea_card.block("xyz:GOLD", [_idea()], {}, mark=mark, price=mark, chosen=None, use=True)


def test_on_testnet_the_idea_card_says_its_price_first_and_live_on_mainnet_s_stream_never_naming_mainnet():
    html = _card()
    first = re.search(r'<div class="ib">(.*?)<div class="cr"><span>(?:Max buy|Min sell)', html).group(1)
    assert first == ('<div data-net="main" data-coin="xyz:GOLD"><div class="cr"><span>Price</span>'
                     '<b><span data-px>$3,955.0</span></b></div></div>')
    assert '<div class="ig">Trigger</div>' in html and "Mainnet" not in html


def test_without_a_price_read_the_idea_s_price_waits_as_a_skeleton_never_a_word():
    assert ('<span>Price</span><b><span class="oi-sk" aria-busy="true" data-px></span></b>'
            in _card(mark=None))


def test_on_mainnet_the_card_names_no_network_and_its_figures_are_the_same(monkeypatch):
    testnet = _card()
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    mainnet = _card()
    assert "Mainnet" not in mainnet and "Testnet" not in mainnet
    rows = lambda x: re.findall(r'<div class="cr"><span>([^<]+)</span><b[^>]*>(.*?)</b></div>', x)  # noqa: E731
    assert [r for r in rows(testnet) if r[0] != "Price"] == rows(mainnet)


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
                     r'aria-busy="true" data-px></span></b></div><div class="hr( ef)?" data-row="lev">', html)
    #: THE LEVERAGE UNDER IT (framing 88, §6: « à la place de price, tu peux mettre le leverage plutôt »)


def test_on_mainnet_and_on_a_market_testnet_does_not_trade_the_ticket_names_no_price(monkeypatch):
    assert "Testnet price" not in _ticket(not_traded=True)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    #: « LIQ. PRICE » (framing 74, lot 4) is no network's price
    assert "price</span>" not in _ticket().replace("Liq. price</span>", "") and "Mainnet" not in _ticket()


ONE = dict(_idea(), coin="SOL")


def test_no_list_of_ideas_names_a_network_on_either(tmp_path, monkeypatch):
    from openinterests.app import idea_list
    from openinterests.ideas.strategies import ideas_page
    from tests import test_strategies_ideas_page as tp
    tp.real_day(tmp_path)

    def lists():
        return (re.search(r'<span class="icap">(.*?)</span></div>', ideas_page.page(tmp_path, now_ms=tp.NOW)).group(1),
                re.search(r'<div class="chd">(.*?)</div>', idea_list.section(
                    [ONE], {}, strategies=[], states={}, now_ms=tp.NOW)).group(1))
    cap, left = lists()
    #: A LIST WITHOUT A PRICE NAMES NONE
    assert "Mainnet" not in idea_list.section([], {}, strategies=[], states={}, now_ms=tp.NOW)
    assert cap == "" and left == '<span class="ctitle"><span class="ctn">Ideas</span></span>'
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert not any("Mainnet" in x for x in lists())


def test_the_header_names_its_mark_testnet_s_and_a_market_testnet_does_not_trade_keeps_mark():
    """Mainnet's Mark bare in the header strip, as Hyperliquid's (framing 106, the mock-ups validated on 2026-12-21);
    Testnet's still named."""
    f = {"mark": "10.5", "volume": "1", "oi": "1", "funding": None, "price_change": {}}
    assert "<em>Testnet mark</em>" in asset_page.head("SOL", f, live_mark=True)
    said = asset_page.head("SOL", f, live_mark=False)
    assert "Testnet" not in said and '<div class="kmk"><b class="big"><span data-px>$10.500</span>' in said


@pytest.mark.render
@pytest.mark.journey
def test_a_price_follows_its_own_network_s_stream_inside_a_block_of_the_other(browser):
    """The idea's « Price », Mainnet's, sits inside the page's Testnet block: Testnet's ticks never write it."""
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
