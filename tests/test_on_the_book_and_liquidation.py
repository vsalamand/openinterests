"""THE OWNER'S DECISION 6 (Vincent, 2026-11-21: « Oui »):

(a) THE POSITION CARD OF THE ASSET PAGE SAYS ITS LIQUIDATION, at every width — « Liq. price », read only, Hyperliquid's
    `liquidationPx` as the position is read; « — » when Hyperliquid states none; loading while Hyperliquid is not read
    (no leverage read with it), as the desktop Position tab already says it.
(b) ONE WORD FOR AN ORDER RESTING ON THE BOOK, EVERYWHERE: « On the book » — the asset header's pill (it said
    « Pending »), the position card's title (« Long · on the book », it said « Long · order on the book »), the Orders
    tab's status (it said « Open »), Portfolio's order rows (they said « Resting »), Markets' and Ideas' tags."""
from __future__ import annotations

import re

import pytest
from decimal import Decimal as D

from openinterests.app import asset_page, trades, ui, web_decide
from openinterests.orders import prepared
from openinterests.research.momentum_breakout import columns
from openinterests.research.strategies import ideas_page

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


def test_the_liquidation_follows_the_leverage_line_read_only():
    html = _card(10, "8.5")
    assert html.index(">Leverage<") < html.index(">Liq. price<")
    line = html[html.index(">Liq. price<"):]
    line = line[:line.index("</div>")]
    assert "data-menu" not in line and "<button" not in line                       # nothing to press


# -- (b) one word for an order resting on the book ------------------------------------------------------------------

def test_the_word_is_on_the_book():
    assert ui.ON_BOOK == WORD


def test_the_asset_header_says_on_the_book():
    state = {"panel": "prepared", "trade": {"direction": "long"}}
    side = asset_page.side_of(None, state)
    assert side == WORD and f">{WORD}</span>" in asset_page.pill(side) and "opill" in asset_page.pill(side)


def test_the_position_card_s_title_is_long_on_the_book():
    state = {"coin": "AVAX", "panel": "prepared", "trade": {"direction": "long", "limit": "10.2", "stop": "10",
                                                            "target": "12"}}
    assert '<div class="sumh">Long · on the book</div>' in asset_page.side_summary(state)


def test_the_orders_tab_says_on_the_book_a_part_filled_with_it():
    st = web_decide.order_status(qty=D(2), filled=D(0), events=set(), closed={}, limit=True, rejected=False)
    assert st == WORD
    st = web_decide.order_status(qty=D(2), filled=D(1), events=set(), closed={}, limit=True, rejected=False)
    assert st == f"{WORD} · 1 filled"


def _order(state):
    f = {"instrument": "AVAX", "direction": "long", "initial_stop": "10", "target": {"price": "12"},
         "limit_order": True, "origin": "manual", "href": "/assets/avax/", "status": "active"}
    return {"fiche": f, "qty": D(2), "filled": D(0), "px": D("10.2"), "state": state}


def test_portfolio_s_order_row_and_pill_say_on_the_book():
    html = trades.orders_section([_order(prepared.RESTING)])
    assert f'<div class="fig osz">{WORD}</div>' in html
    assert f'<span class="pill tag opill">{WORD}</span>' in html
    assert "Resting" not in html and "Pending<" not in html


def test_an_order_placed_elsewhere_says_on_the_book_too():
    o = {"coin": "AVAX", "side": "B", "limitPx": "10.2", "sz": "2", "origSz": "2", "orderType": "Limit"}
    html = trades.orders_section([{"elsewhere": o, "state": prepared.RESTING}])
    assert f'<div class="fig osz">{WORD}</div>' in html and "Resting" not in html


def test_markets_and_ideas_tags_draw_the_word_as_the_order_s_tag():
    assert columns.tag(WORD) == f'<span class="pill tag opill">{WORD}</span>'
    assert '"Pending"' not in columns.SCRIPT and f'st==="{WORD}"?"pill tag opill"' in columns.SCRIPT
    assert "Pending:" not in ideas_page.JS and f'"{WORD}":"pill tag opill"' in ideas_page.JS


@pytest.mark.parametrize("state, word", [(prepared.PREPARED, "Being placed"), (prepared.SENDING, "Sending"),
                                         (prepared.RESTING, "On the book"), (prepared.PARTLY, "On the book")])
def test_portfolio_s_pill_says_on_the_book_only_for_an_order_resting(state, word):
    """Codex review of 4b78bbff: an entry waiting for its trigger, being placed or sent rests on no book — its pill says
    its state, never « On the book »; a part filled still has its rest on the book."""
    html = trades.orders_section([_order(state)])
    pill = re.search(r'<span class="pill tag opill">([^<]*)</span>', html).group(1)
    assert pill == word, pill
