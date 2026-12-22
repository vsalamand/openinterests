"""THE OWNER'S DECISION 6 (Vincent, 2026-11-21: « Oui »):

(a) THE POSITION CARD OF THE ASSET PAGE SAYS ITS LIQUIDATION, at every width — « Liq. price », read only, Hyperliquid's
    `liquidationPx` as the position is read; « — » when Hyperliquid states none; loading while Hyperliquid is not read
    (no leverage read with it), as the desktop Position tab already says it.
(b) NO WORD FOR AN ORDER RESTING (Vincent, 2026-11-21, on the validation page, reversing « On the book »): no pill in
    the asset header, Markets, Ideas or Portfolio, no status word in the Orders tab; the order card titled « Long · Limit »."""
from __future__ import annotations

import re

import pytest
from decimal import Decimal as D

from openinterests.app import asset_page, trades, ui, web_decide
from openinterests.orders import prepared
from openinterests.app import columns
from openinterests.ideas.strategies import ideas_page
from tests.portfolio_figures import orders

WORD = "On the book"


# -- (a) the liquidation in the position card -----------------------------------------------------------------------

def _card(lev, liq) -> str:
    state = {"coin": "AVAX", "panel": "filled", "trade": {"direction": "long"},
             "held": {"rows": [["P&L", "+$1.00", "", "", ""]],
                      "held": {"entry": "10", "size": "1", "value": "11", "liq": liq, "risk": "1"},
                      "block": {"leverage": lev, "stop": "9", "target": "12", "mark": "11", "stop_sizes": ["1"],
                                "sale": True}}}
    return asset_page.side_summary(state)


def _liq_cell(html: str) -> str:
    m = re.search(r'<div class="hr"><span>Liq\. price</span><b class="">(.*?)</b></div>', html)
    assert m, "no Liq. price line in the position card"
    return m.group(1)


def test_the_position_card_says_hyperliquid_s_liquidation_price():
    assert _liq_cell(_card(10, "8.5")) == "$8.5000"


def test_the_position_card_says_a_dash_when_hyperliquid_states_no_liquidation():
    assert re.sub(r"<[^>]+>", "", _liq_cell(_card(10, None))) == "—"


def test_the_position_card_s_liquidation_loads_while_hyperliquid_is_not_read():
    assert "oi-sk" in _liq_cell(_card(None, None))


def test_the_liquidation_is_read_only_the_leverage_on_the_block_s_head():
    html = _card(10, "8.5")
    #: THE LEVERAGE HELD ON THE BLOCK'S HEAD (framing 106, lot 6), no longer a row
    assert '<span class="phr">10× isolated</span></div>' in html and ">Leverage<" not in html
    line = html[html.index(">Liq. price<"):]
    line = line[:line.index("</div>")]
    assert "data-menu" not in line and "<button" not in line                       # nothing to press


# -- (b) no word for an order resting ------------------------------------------------------------------------------

#: Vincent, 2026-11-21, on the validation page: « je veux pas avoir marqué on the book, on s'en fout de on the book, ça
#: apporte rien du tout » — an order resting is known by where it is (Orders, its limit price): no pill, no status word


def test_the_asset_header_draws_no_word_for_an_order_resting():
    state = {"panel": "prepared", "trade": {"direction": "long"}}
    assert asset_page.pill(asset_page.side_of(None, state)) == ""


def test_the_order_card_s_title_is_long_limit():
    state = {"coin": "AVAX", "panel": "prepared", "trade": {"direction": "long", "limit": "10.2", "stop": "10",
                                                            "target": "12"}}
    html = asset_page.side_summary(state)
    assert '<span class="sumh"><em class="pos">Long</em><i> · </i><span>Limit</span></span>' in html
    assert "on the book" not in html.lower()


def test_the_orders_tab_says_no_word_for_an_order_resting_a_part_filled_said():
    st = web_decide.order_status(qty=D(2), filled=D(0), events=set(), closed={}, limit=True, rejected=False)
    assert ui.status_text(st) == ""
    st = web_decide.order_status(qty=D(2), filled=D(1), events=set(), closed={}, limit=True, rejected=False)
    assert ui.status_text(st) == "1 filled"


def _order(state):
    f = {"instrument": "AVAX", "direction": "long", "initial_stop": "10", "target": {"price": "12"},
         "limit_order": True, "origin": "manual", "href": "/assets/avax/", "status": "active"}
    return {"fiche": f, "qty": D(2), "filled": D(0), "px": D("10.2"), "state": state}


def test_portfolio_s_order_row_and_pill_draw_no_word_for_an_order_resting():
    html = trades.orders_section([_order(prepared.RESTING)])
    [row] = orders(html)
    assert row["sa"] == "" and row["mk"] == "AVAX Long Limit" and (row["sz"], row["rk"]) == ("2", "$0.40")
    assert WORD not in html and "Resting" not in html and "Pending<" not in html


def test_an_order_placed_elsewhere_says_not_managed_alone():
    o = {"coin": "AVAX", "side": "B", "limitPx": "10.2", "sz": "2", "origSz": "2", "orderType": "Limit"}
    html = trades.orders_section([{"elsewhere": o, "state": prepared.RESTING}])
    [row] = orders(html)
    assert row["mk"].endswith("Not managed") and row["sa"] == "" and WORD not in html
    assert (row["sl"], row["tg"], row["rk"]) == ("", "", "")                    # no level of ours, nothing said


def test_markets_and_ideas_tags_draw_nothing_for_an_order_resting():
    assert columns.tag(WORD) == "" and columns.tag("Long") == '<span class="pill side">Long</span>'
    assert 'if(!w||w==="On the book")return "";' in ideas_page.JS


@pytest.mark.parametrize("state, word", [(prepared.PREPARED, "Being placed"), (prepared.SENDING, "Sending"),
                                         (prepared.RESTING, None), (prepared.PARTLY, "Partly filled")])
def test_portfolio_s_pill_says_a_state_never_on_the_book(state, word):
    """Codex review of 4b78bbff: an entry waiting for its trigger, being placed or sent says its state; resting, nothing;
    a part filled, « Partly filled »."""
    html = trades.orders_section([_order(state)])
    assert orders(html)[0]["sa"] == (word or ""), html


# -- the position card follows its own network's price ------------------------------------------------------------

@pytest.mark.parametrize("net,tag", [("testnet", "test"), ("mainnet", "main")])
def test_the_position_card_s_live_pnl_follows_the_circuit_s_network(monkeypatch, net, tag):
    """Vincent, 2026-12-09, on a Mainnet xyz:MSTR long at its entry: the card said +$541.75 · +26.7R · +1136.4% while
    the Positions tab said $0.00 — the card was tagged Testnet, so the browser priced it at Testnet's xyz:MSTR (150.175
    against Mainnet's 70.29). The card's live P&L reads the circuit's own network, as the trade page's card does."""
    monkeypatch.setenv("OI_NETWORK", net)
    head = re.search(r'<div class="tb prep sumr"[^>]*>', _card(10, "8.5")).group(0)
    assert f'data-net="{tag}"' in head and 'data-kind="held"' in head
    #: the desktop Position tab under the chart, the same figures live
    state = {"coin": "AVAX", "held": {"rows": [["P&L", "+$1.00", "", "", ""]],
                                      "held": {"entry": "10", "size": "1", "value": "11", "liq": "8.5", "risk": "1"},
                                      "block": {"leverage": 10, "stop": "9", "target": "12", "mark": "11"}}}
    held = re.findall(r'data-net="(\w+)"[^>]*data-kind="held"', asset_page.position_tab(state))
    assert held and set(held) == {tag}
