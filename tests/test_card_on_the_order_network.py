"""THE CARD JUDGES AT THE ORDER NETWORK'S PRICE (Ideas mandate §5.4, ratified; Vincent's objection, 2026-11-14, on
2e975c87: « le RR de la carte et « Use this plan » utilisent Mainnet contrairement au §5.4 » — the card offered a Long
the ticket refused at once). The order network's price decides the card's RR and whether « Use this plan » shows, as the
ticket's quote and bound do; the card's « Price » row stays the idea's own. No price read on the order network:
« — » and no button — never Mainnet's in its place. And the ticket's Funding is « Funding » on both networks (Vincent,
2026-11-22: « Le champ Mainnet Funding doit s'appeler seulement Funding aussi sur mainnet »)."""
from __future__ import annotations

import re

import pytest

import tests.test_asset_page as tap
from openinterests.app import asset_page, ui
from openinterests.market import capture
from tests.test_asset_idea_list import _desk_scene
from tests.test_ideas_use_plan import _idea
from tests.test_wiring_frontier import sdk_types  # noqa: F401

LONG = _idea("long", coin="AVAX", id="avax-long", plan={"entry": "10.6", "stop": "10", "target": "12", "r": "2"})
SHORT = _idea("short", coin="AVAX", id="avax-short", plan={"entry": "10.4", "stop": "11", "target": "9.2", "r": "2"})


def _card(idea, *, mainnet, order):
    html, _ = asset_page.ideas_html("AVAX", ([idea], [], frozenset()), {"mark": mainnet}, idea=idea["id"], asked=None,
                                    prepare=True, mark=order)
    #: AT THE PRICE NOW, SAID BEHIND ITS ⓘ (review 85: never « ≈ » before the figure)
    m = re.search(r"<span>RR · gross(<button[^>]*data-tip=\"At the price now\"[^>]*>.*?</button>)?</span><b>([^<]*)</b>", html)
    rr = ("≈ " if m.group(1) else "") + m.group(2)
    price = re.search(r"<span>Price</span><b><span data-px>([^<]*)</span>", html).group(1)
    return rr, "data-use=" in html, price


@pytest.mark.parametrize("idea,mainnet,order,said", [
    #: TESTNET UNDER MAINNET, as SOL on 2026-11-14: the Long's price is past its stop on the order's network — no plan
    (LONG, "10.5", "9.625", ("—", False)),
    #: the Short's bound above the order's price: its RR at the bound, the plan offered
    (SHORT, "10.5", "9.625", ("2.0", True)),
    #: TESTNET ABOVE MAINNET: each inside its bound, at the order's price, estimated
    (LONG, "9.625", "10.5", ("≈ 3.0", True)),
    (SHORT, "9.625", "10.5", ("≈ 2.6", True)),
])
def test_the_card_s_rr_and_its_plan_follow_the_order_network_s_price(idea, mainnet, order, said):
    rr, use, price = _card(idea, mainnet=mainnet, order=order)
    assert (rr, use) == said and price == ui.price_text(mainnet)


@pytest.mark.parametrize("idea", [LONG, SHORT])
def test_no_price_on_the_order_network_no_rr_no_plan_never_mainnet_s_in_its_place(idea):
    assert _card(idea, mainnet="10.5", order=None) == ("—", False, "$10.500")


def _apart(tmp_path, mark="10.5"):
    """The double's Testnet at 9.625 — its book, its marks —; the capture, Mainnet's, at 10.500."""
    s = ORIG(tmp_path, mark="9.625")
    ctx = {"AVAX": ["2000000", "10.5", "10.5", "0.0000125", "50000000"], "BTC": ["30000", "100000", "100000", "0.00001", "3e9"]}
    capture.append(s.root, {"t_ms": s.now_ms() - 30_000, "ctx": ctx, "prev_day": {"AVAX": "10", "BTC": "98000"}})
    return s


ORIG = tap.scene


def test_the_page_and_its_redraw_offer_the_long_only_where_its_ticket_can_take_it(tmp_path, sdk_types, monkeypatch):
    """The desk end to end: the page and its in-place redraw read the order network's price — Testnet's 9.625 — for
    the card, Mainnet's 10.500 for its « Price »; the Long's plan is not offered, the Short's is."""
    monkeypatch.setattr(tap, "scene", _apart)
    s, _short = _desk_scene(tmp_path)
    for html in (s.desk.asset_page("avax", origin="ideas", idea="avax-long"),
                 s.desk.asset_view("AVAX", idea="avax-long", ideas=True)["ideas"]["html"]):
        card = re.search(r'<div class="idea"><button[^>]*data-idea="avax-long".*?</details></div></div>', html, re.S).group(0)
        assert "<span>Price</span><b><span data-px>$10.500</span>" in card
        assert "<span>RR · gross</span><b>—</b>" in card and "data-use=" not in card
    short = s.desk.asset_page("avax", origin="ideas", idea="avax-short")
    assert 'data-use="avax-short"' in short


@pytest.mark.parametrize("net", ["testnet", "mainnet"])
def test_the_ticket_s_funding_is_said_funding_on_both_networks(monkeypatch, net):
    fig = {"qty": "84.6", "value": "$307"}
    monkeypatch.setenv("OI_NETWORK", net)
    row = asset_page.funding_row("0.000683", fig, "long")
    assert "<span>Funding</span>" in row and "Mainnet" not in row


def test_a_price_read_again_after_a_miss_draws_the_plan_again_in_place():
    """Codex on fb81d6ea: a page left open redraws its card only when its signature changes (`asset_page.SCRIPT`) — a
    price missed once, then read, must change it, or the plan stays withheld until a reload."""
    def sig(mark):
        html, _ = asset_page.ideas_html("AVAX", ([SHORT], [], frozenset()), {"mark": "10.5"}, idea="avax-short",
                                        asked=None, prepare=True, mark=mark)
        return re.search(r'data-sig="([^"]*)"', html).group(1)
    assert sig(None) != sig("9.625")
    assert sig("9.625") == sig("9.7")                   # a price that moves but keeps the plan: the card stays as it is
