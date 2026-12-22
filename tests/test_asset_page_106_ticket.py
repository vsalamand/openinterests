"""THE TICKET OF FRAMING 106, LOT 6 (`openinterests-reviews/106-asset-page`, mock-ups validated by Vincent on 2026-12-21:
« j'adore, bravo. Je valide ! »; BUILD-NOTES « Lots, round 3 corrections »: the ticket's new parts). Every figure here is
the mock-up's own (`ticket-review-1280`, `position-open-1280`, `position-stop-1280`), computed as served:

- the kinds « Market » and « Limit », a Limit's row « Price »;
- the figures group: RR, Funding, Liq. price, Margin ($225.72 = 0.050 × $45,143 ÷ 10) and Fees (« 0.045% / 0.015% »),
  `N/A` while not valued; a builder's dex's fees `N/A`;
- the size gauge's five stops and its figure over 100 % (« 113% », the knob at the end);
- the position's block: its head (the pair, the side, the leverage held), Fees and Funding on two rows, no Leverage row;
  a stop proposed says the Stop's P&L from the entry, struck then new (−$25.35 then −$40.35 at $44,100), the RR struck
  (3.7 then 2.3), and no « To the stop »;
- the order's block: its head « Long · Limit » with no « On the book », its Risk a loss;
- the account's foot: Available and Margin used, Hyperliquid's figures to the cent."""
from __future__ import annotations

import re

from openinterests.app import account_bar, asset_page
from tests.test_orders_desk import rows


def _ticket(**fig) -> str:
    d = fig.pop("draft", {"direction": "long", "kind": "market", "stop": "44400", "target": "46800"})
    return asset_page.prepare_panel({"coin": fig.pop("coin", "BTC"), "panel": "prepare", "draft": d, "figures": fig,
                                     "now": "45143"})


def test_the_order_s_kinds_are_market_and_limit_on_both_sides():
    for side in ("long", "short"):
        html = _ticket(draft={"direction": side, "kind": "market"})
        kinds = re.findall(r'data-set="kind" data-v="(\w+)" aria-pressed="\w+">([^<]+)</button>', html)
        assert kinds == [("market", "Market"), ("limit", "Limit")], kinds
        assert "Market buy" not in html and "Limit sell" not in html


def test_a_limit_s_price_row_is_named_price():
    html = _ticket(draft={"direction": "long", "kind": "limit", "entry": "44800"})
    assert re.search(r'<div class="hr ef" data-row="entry"><span>Price</span>', html), html


def test_the_figures_group_says_n_a_until_valued_and_hyperliquid_s_fees():
    got = rows(_ticket(draft={"direction": "long", "kind": "market"}))
    assert [got[k] for k in ("RR", "Funding", "Liq. price", "Margin", "Fees")] == [
        "N/A", "N/A", "N/A", "N/A", "0.045% / 0.015%"], got
    html = _ticket(draft={"direction": "long", "kind": "market"})
    for k in ("RR", "Funding", "Liq. price", "Margin", "Fees"):
        assert re.search(rf'<div class="hr g"[^>]*><span>{re.escape(k)}</span>', html), k


def test_the_margin_is_the_size_at_the_ticket_s_price_over_the_leverage_to_the_cent():
    """The mock-up's ticket: 0.050 BTC at $45,143, 10× isolated: $2,257.15 held at 10×, $225.72 (half up)."""
    html = _ticket(qty="0.05", at="45143", lev=10, value="$2,257", rr="2.2", liq="$41,143", szd=5, stop="44400")
    assert rows(html)["Margin"] == "$225.72"
    assert re.search(r'data-row="margin" data-lev="10" data-at="45143"><span>Margin</span><b class=""><span data-mg>'
                     r'\$225\.72</span>', html), html


def test_a_builder_dex_s_fees_are_not_said_as_hyperliquid_s_own():
    assert rows(_ticket(coin="xyz:META", draft={"direction": "long", "kind": "market"}))["Fees"] == "N/A"


def test_the_gauge_has_five_stops_and_says_its_figure_over_100():
    """0.250 BTC for a largest size of 0.22124: 113 %, in `down` (`.over`), the knob at the end (`--p:100%`)."""
    html = _ticket(qty="0.25", at="45143", lev=10, value="$11,286", szd=5, stop="44400", size_max="0.22124",
                   size_pct=100, size_max_by="margin")
    g = re.search(r'<div class="sgz[^"]*".*?</span></div>', html, re.S).group(0)
    assert re.findall(r'class="sgk[^"]*" style="left:(\d+)%"', g) == ["0", "25", "50", "75", "100"]
    assert 'class="sgz over"' in g and '--p:100%' in g and '<span class="sgp"><b>113</b>%</span>' in g
    under = _ticket(qty="0.05", at="45143", lev=10, value="$2,257", szd=5, stop="44400", size_max="0.22124",
                    size_pct=23, size_max_by="margin")
    g = re.search(r'<div class="sgz[^"]*".*?</span></div>', under, re.S).group(0)
    assert 'class="sgz"' in g and '<span class="sgp"><b>23</b>%</span>' in g
    assert asset_page.over_pct({"qty": "0.22124", "size_max": "0.22124"}) is None


def test_a_visitor_s_ticket_draws_the_gauge_at_0_and_an_empty_size():
    """Vincent, 2026-12-22, on the served page signed out: « il y a un bug au niveau du champs Size non ? en plus je ne
    vois pas le slider »; `signedout-1280` (framing 106): the gauge at 0 %, disabled, under an empty Size — no figure in
    it, its field inert —; the Leverage no account's, « — » (none read: never a value of the product)."""
    html = asset_page.prepare_panel({"coin": "BTC", "panel": "prepare", "visitor": True, "figures": None, "now": None,
                                     "draft": {"coin": "BTC", "direction": "long", "kind": "market"}})
    g = re.search(r'<div class="sgz[^"]*".*?</span></div>', html, re.S)
    assert g, "the size gauge under Size"
    g = g.group(0)
    assert 'class="sgz off"' in g and "--p:0%" in g and " disabled" in g and '<span class="sgp"><b>0</b>%</span>' in g
    assert re.findall(r'class="sgk[^"]*" style="left:(\d+)%"', g) == ["0", "25", "50", "75", "100"]
    assert html.index('data-row="size"') < html.index('class="sgz') < html.index('data-row="stop"')
    field = re.search(r'<input id="oiszi"[^>]*>', html).group(0)
    assert 'value=""' in field and "placeholder" not in field and " disabled" in field, field
    assert rows(html)["Leverage"] == "—"
    assert "Connect to trade" in html


def _position(pending=None) -> str:
    """The mock-up's position: long 0.050 BTC from $44,907, its stop $44,400, its Target $46,800, 10× isolated."""
    state = {"coin": "BTC", "panel": "filled", "trade": {"direction": "long"}, "signed": True,
             "held": {"held": {"entry": "44907", "size": "0.05", "risk": "25.35", "liq": "40928"},
                      "rows": [["P&L", "+$11.80 <span data-r>+0.5R</span>", "", "pos", ""],
                               ["Fees · Funding", "−$0.34 · −$0.11", "", "", ""]],
                      "block": {"stop": "44400", "target": "46800", "mark": "45143", "stop_sizes": ["0.05"],
                                "sale": True, "leverage": 10}},
             "pending": pending or {}}
    return asset_page.side_summary(state)


def test_the_position_s_block_its_head_and_its_rows_as_the_mock_up():
    html = _position()
    head = re.search(r'<div class="phd">.*?</div>', html, re.S).group(0)
    assert re.sub(r"<[^>]+>", "", head).replace("\u00a0", " ").endswith("BTC-USDLong10× isolated"), head
    assert '<span class="sumh"><em class="pos">Long</em></span>' in head
    got = rows(html)
    assert list(got) == ["P&L", "Fees", "Funding", "Entry", "Stop", "Target", "RR", "Size", "Liq. price"], list(got)
    assert (got["Fees"], got["Funding"], got["Stop"], got["Target"], got["RR"], got["Size"]) == (
        "−$0.34", "−$0.11", "−$25.35 $44,400", "+$94.65 $46,800", "3.7", "0.05 BTC $2,245"), got
    assert '<div class="hr big"><span>P&amp;L</span>' in html


def test_a_stop_proposed_says_the_stop_s_p_and_l_from_the_entry_struck_then_new_and_no_to_the_stop():
    html = _position({"kind": "stop", "value": "44100"})
    assert "To the stop" not in html
    stop = re.search(r'data-row="stop">.*?</b></div>', html, re.S).group(0)
    assert '<s><em class="hat neg">−$25.35</em></s><em class="hat neg">−$40.35</em>' in stop, stop
    assert 'data-v="44100"' in stop and ">$44,100<" in stop
    assert rows(html)["RR"] == "3.7 2.3"
    assert ">Move stop<" in html and ">Keep $44,400<" in html


def test_a_reduce_reviewed_on_a_position_with_no_stop_resting_keeps_set_stop():
    """Review of c66b352d, finding 5: a signed position whose planned stop rests nowhere (`stop_sizes` empty) is not
    protected — a Reduce reviewed keeps « Set stop » in the stop's place, never the plan's stop with its P&L struck as
    if it rested (its « Move stop » would be refused « No stop resting »)."""
    state = {"coin": "BTC", "panel": "filled", "trade": {"direction": "long"}, "signed": True,
             "held": {"held": {"entry": "44907", "size": "0.05", "risk": "25.35", "liq": "40928"},
                      "rows": [["P&L", "+$11.80", "", "pos", ""]],
                      "block": {"stop": "44400", "target": "46800", "mark": "45143", "stop_sizes": [],
                                "sale": True, "leverage": 10}},
             "pending": {"kind": "reduce", "value": "0.5"}}
    out = asset_page.side_summary(state)
    stop = re.search(r'<div class="hr[^"]*"[^>]*><span>Stop</span>.*?</div>', out, re.S).group(0)
    assert 'data-menu="stop">Set stop<i>' in stop and "<s>" not in stop, stop


def test_the_order_s_block_head_says_long_limit_and_never_on_the_book():
    state = {"coin": "BTC", "panel": "prepared", "trade": {"direction": "long", "limit": "44800", "stop": "44400",
                                                           "target": "46800", "rr": "5.0"},
             "risk": "$20.00", "size": "0.050 BTC · $2,240", "lev": 10, "cancel": True}
    html = asset_page.side_summary(state)
    assert '<span class="sumh"><em class="pos">Long</em><i> · </i><span>Limit</span></span>' in html
    assert "on the book" not in html.lower()
    got = rows(html)
    assert (got["Risk"], got["Size"]) == ("−$20.00", "0.050 BTC $2,240"), got
    assert '<b class="neg">−$20.00</b>' in html


def test_the_account_s_foot_is_hyperliquid_s_available_and_margin_used():
    """`position-open-1280`'s foot: $775.01 available, $224.54 of margin used — Hyperliquid's own figures summed over
    the dexes read; a dex not stating its margin used: none said."""
    st = {"": {"marginSummary": {"accountValue": "1000", "totalMarginUsed": "224.54"}, "withdrawable": "775.01",
               "assetPositions": []},
          "xyz": {"marginSummary": {"accountValue": "0", "totalMarginUsed": "0"}, "withdrawable": "0", "assetPositions": []}}
    assert account_bar.margin_used(st) == account_bar.D("224.54")
    foot = account_bar.payload({"positions": [], "orders": [], "available": account_bar.D("775.01"),
                                "used": account_bar.margin_used(st)})["foot"]
    assert foot == {"available": "$775.01", "used": "$224.54"}
    assert account_bar.margin_used({"": {"marginSummary": {"accountValue": "1"}}}) is None
    assert account_bar.payload({"positions": [], "orders": [], "available": None, "used": None})["foot"] == {
        "available": None, "used": None}
