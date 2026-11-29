"""EVERY OPEN ORDER OF A SIGNED ACCOUNT (Vincent, 2026-11-19: « l'affichage de tous les ordres ouverts du compte, y
compris ceux passés sur Hyperliquid »): Portfolio's Open orders and the asset's Orders list each order Hyperliquid states
for the account (`frontendOpenOrders`, per dex — a builder's market's on its own dex), not only those the app placed; one
the app did not place is labelled « Not managed », the word of a position opened elsewhere (Vincent, 2026-11-10), and
gets no gesture. A protection — a reduce-only order — stays its position's Stop · Target. Unread is never empty."""
from __future__ import annotations

import re
from decimal import Decimal as D
from html import unescape

import pytest

from openinterests.orders import state
from tests.test_portfolio_by_session import B, NOW, Exchange, Trading, _page, root  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

#: PORTFOLIO'S, ITS OWN ACCOUNT'S FILES (`real_account`); THE ASSET'S, THE DESK'S TEST SCENE
portfolio = pytest.mark.real_account

#: A LIMIT BUY PLACED IN HYPERLIQUID'S OWN APP: no cloid of ours
FOREIGN = {"coin": "AVAX", "oid": 77, "cloid": None, "side": "B", "limitPx": "9", "sz": "1.5", "origSz": "1.5",
           "reduceOnly": False, "isTrigger": False, "isPositionTpsl": False, "orderType": "Limit", "triggerPx": "0.0",
           "timestamp": NOW - 60_000}
#: THE APP'S OWN LIMIT, by the cloid its entry recorded
OURS = {"coin": "AVAX", "oid": 5, "cloid": "0xc9", "side": "B", "limitPx": "10", "sz": "2", "origSz": "2",
        "reduceOnly": False, "isTrigger": False, "isPositionTpsl": False, "orderType": "Limit", "triggerPx": "0.0",
        "timestamp": NOW - 1000}


def _ord(text: str) -> str:
    """Portfolio's Open orders tab, its words."""
    tab = re.search(r'<div data-ptab="ord">(.*?)</div><div data-ptab="', text, re.S).group(1)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", tab)).split())


def _ours(root):
    st = state.State(root, B, "testnet")
    seq = {"kind": "entry", "coin": "AVAX", "cloids": {"entry": "0xc9"}}
    assert st.put(seq, was=None)
    assert st.put(None, was=seq, opened=("AVAX", {"stop": "8", "target": "15", "at": NOW - 1000, "long": True,
                                                    "gtc": True, "cloids": {"entry": "0xc9"}, "qty": "2",
                                                    "limit": "10", "leverage": 5, "risk": "4"}))


@portfolio
def test_an_order_placed_on_hyperliquid_is_listed_not_managed(root):
    status, text = _page(root, "portfolio", B, Trading(Exchange(orders=[FOREIGN])))
    tab = _ord(text)
    assert status == 200 and "No open order" not in tab
    assert "1 pending order" in tab and "Not managed" in tab and "Long" in tab
    assert "1.5 AVAX · Limit $9.000" in tab and "$13.50" in tab and "On the book" not in tab
    #: ITS TAB COUNTED, ITS ROW THE ASSET'S PAGE — no gesture of ours on it
    assert 'data-t="ord" aria-selected="false">Open orders<em>1</em>' in text
    assert 'href="/asset/avax/"' in text and "Cancel" not in tab


@portfolio
def test_the_app_s_order_and_another_both_listed_only_the_other_not_managed(root):
    _ours(root)
    status, text = _page(root, "portfolio", B, Trading(Exchange(orders=[OURS, FOREIGN])))
    tab = _ord(text)
    assert status == 200 and "2 pending orders" in tab and tab.count("Not managed") == 1
    assert tab.index("2 AVAX · Limit $10.000") < tab.index("Not managed") < tab.index("1.5 AVAX · Limit $9.000")


@portfolio
def test_a_part_filled_order_elsewhere_says_partly_filled(root):
    status, text = _page(root, "portfolio", B, Trading(Exchange(orders=[dict(FOREIGN, sz="0.5")])))
    assert "Partly filled" in _ord(text) and "0.5 AVAX · Limit $9.000" in _ord(text)


@portfolio
def test_a_protection_stays_its_position_s_never_an_open_order(root):
    stop = dict(FOREIGN, oid=78, side="A", reduceOnly=True, isTrigger=True, orderType="Stop Market", triggerPx="8",
                isPositionTpsl=True, sz="0.0")
    status, text = _page(root, "portfolio", B, Trading(Exchange(position=D(1), orders=[stop])))
    assert status == 200 and "No open order" in _ord(text) and "Not managed" in text     # its position, elsewhere


@portfolio
def test_orders_elsewhere_unread_load_never_none(root):
    status, text = _page(root, "portfolio", B, Trading(Exchange(down={"frontendOpenOrders"})))
    assert "No open order" not in _ord(text) and "pending order" not in _ord(text)


class Builders(Exchange):
    """Hyperliquid with a builder's dex, `scpe`: its orders on it alone."""

    def __init__(self, *, dex_orders=(), **k):
        super().__init__(**k)
        self.dex_orders = list(dex_orders)

    def info(self, body):
        if body["type"] in ("frontendOpenOrders", "clearinghouseState") and body.get("dex") == "scpe":
            self.asked.append(body)
            return list(self.dex_orders) if body["type"] == "frontendOpenOrders" else {
                "withdrawable": "5", "marginSummary": {"accountValue": "5"}, "assetPositions": []}
        return super().info(body)


@portfolio
def test_a_builder_s_dex_the_account_trades_is_read_its_orders_listed(root):
    """Lot H3: an account trading `scpe:SHAU` here — its orders on its dex listed, read there, never « none »."""
    state.State(root, B, "testnet").set_opened("scpe:SHAU", {"stop": "1", "target": "3", "at": NOW - 5000, "long": True})
    there = dict(FOREIGN, coin="scpe:SHAU", limitPx="2", sz="5", origSz="5")
    ex = Builders(dex_orders=[there])
    status, text = _page(root, "portfolio", B, Trading(ex))
    assert {"type": "frontendOpenOrders", "user": B, "dex": "scpe"} in ex.asked
    assert status == 200 and "Not managed" in _ord(text) and "5 SHAU · Limit $2.0000" in _ord(text)


# -- the asset's page, its Orders tab --------------------------------------------------------------------------------

def _view(tmp_path, monkeypatch, resting):
    from tests.test_asset_page import scene
    from tests.test_orders_desk import _as_b, _enabled, _signed_in
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    s.hl.resting = resting
    return s, _as_b(s, s.desk.asset_view, "AVAX")


def test_the_asset_s_orders_list_an_order_placed_on_hyperliquid_not_managed(tmp_path, monkeypatch, sdk_types):
    s, v = _view(tmp_path, monkeypatch, {77: {"c": None, "b": True, "px": "9", "sz": "1.5", "orig": "1.5"},
                                          #: ITS POSITION'S STOP: a protection, never an order of the list
                                          78: {"c": None, "tpsl": "sl", "px": "8", "b": False}})
    words = " ".join(unescape(re.sub(r"<[^>]+>", " ", v["panes"]["Orders"])).split())
    assert v["counts"]["Orders"] == 1 and "Limit buy" in words and "$9.000" in words and "1.5 AVAX" in words
    assert "Not managed" in words and "On the book" not in words and "$8" not in words
    #: NO GESTURE ON IT: the panel's « Cancel order » is the app's order's alone
    assert "cancel-order" not in v["panel"]


def test_the_asset_s_own_order_is_listed_open_with_its_stop_and_target(tmp_path, monkeypatch, sdk_types):
    from tests.test_asset_page import scene
    from tests.test_orders_desk import _as_b, _enabled, _signed_in
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    state.State(s.root, B, "testnet").set_opened("AVAX", {
        "stop": "9.5", "target": "12", "at": 1, "long": True, "gtc": True, "qty": "2", "limit": "10", "leverage": 5,
        "cloids": {"entry": "0x" + "c9" * 16, "target": "0x" + "ca" * 16}, "risk": "1"})
    s.hl.resting = {5: {"c": "0x" + "c9" * 16, "b": True, "px": "10", "sz": "2", "orig": "2"},
                    77: {"c": None, "b": False, "px": "13", "sz": "1", "orig": "1"}}
    v = _as_b(s, s.desk.asset_view, "AVAX")
    #: THE DESKTOP'S TABLE (a phone's list says the same after it)
    words = " ".join(unescape(re.sub(r"<[^>]+>", " ", v["panes"]["Orders"].split('class="ptabm"')[0])).split())
    assert v["counts"]["Orders"] == 2 and words.count("Not managed") == 1
    assert "Limit sell" in words and "$13.000" in words
    assert re.search(r"Limit buy \$10\.000 \$9\.5000 \$12\.000 2 AVAX(?! Not managed)", words), words


def test_the_asset_s_orders_unread_are_never_none(tmp_path, monkeypatch, sdk_types):
    """Its browser's reads (lot L5): the orders' read not given — named to the page, the view not drawn empty."""
    from tests.test_asset_page import scene
    from tests.test_orders_desk import _enabled, _signed_in
    from openinterests.account import files as af
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    with af.serving(B):
        out = s.desk.shown_view("AVAX", reads=[])
    assert out.get("reads") and any(r["type"] == "frontendOpenOrders" for r in out["reads"]) and "panes" not in out


@pytest.mark.parametrize("idea", [True, False])
def test_an_idea_s_order_on_the_book_draws_its_asset_s_view(tmp_path, monkeypatch, sdk_types, idea):
    """AN ORDER TAKEN FROM AN IDEA, RESTING (Vincent, Mainnet, 2026-11-29 20:47 UTC: a PUMP idea followed, every view of
    the page failed — `signal_line` handed the relay's `True` for a strategy's trade —, the page blurred for good). Its
    view drawn: no signal line (the header's line is a strategy's proposal's), its stop never offered for removal on a
    strategy's order (R8 §2.1) — a manual order's is, under R8."""
    from openinterests.orders import revision
    from tests.test_asset_page import scene
    from tests.test_orders_desk import _as_b, _enabled, _signed_in
    monkeypatch.setattr(revision, "CONTRACT", "R8")
    s = _signed_in(scene(tmp_path), monkeypatch)
    _enabled(s)
    state.State(s.root, B, "testnet").set_opened("AVAX", {
        "stop": "9.5", "target": "12", "at": 1, "long": True, "gtc": True, "qty": "2", "limit": "10", "leverage": 5,
        "cloids": {"entry": "0x" + "c9" * 16, "target": "0x" + "ca" * 16}, "risk": "1",
        **({"idea": {"idea": "spot-bid-AVAX-1", "strategy": "spot-bid", "name": "Spot bid · Breakout", "version": 1}}
           if idea else {})})
    s.hl.resting = {5: {"c": "0x" + "c9" * 16, "b": True, "px": "10", "sz": "2", "orig": "2"}}
    v = _as_b(s, s.desk.asset_view, "AVAX")
    assert v["signal"] == "" and v["counts"]["Orders"] == 1
    #: R8: a manual order's stop removable, a strategy's never
    assert ('data-rm="target"' if idea else 'data-rm="stop target"') in v["panel"]
