"""THE TRADE PAGE, LOT 4 OF THE SWING PRODUCT MANDATE (revision 4), in the v6 skeleton — awaiting UX-1 (mock-up in
openinterests-reviews 19-lot4-book-netR, revision 2): the funding a day in the order card before Confirm; an open
position's P&L net so far with its fees and funding; a closed trade's net with its parts. No book on the card and no
conflict mark (Vincent, 2026-10-14): two recommendations on one market compete, the rule « one trade per market »
refuses the second order. Values, never a sentence; unknown is never zero."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.orders import funding as order_funding
from openinterests.notify import momentum_texts as tg
from openinterests.app import trade_view
from openinterests.app import ui
from tests.test_trade_page_signal import NOW, TTTTT, io
from tests.test_trade_page_v6 import text

RATES = {"IO": [{"time": 1, "fundingRate": "0.0000125"}]}


def _card(f, rates=RATES):
    n = tg.numbers(f, price=(D("0.165"), NOW))
    n["qty"] = D("300")
    return text(trade_view.decide_card(f, n, base=D(500), price=D("0.165"), funding=order_funding.view(rates, f, n)))


def test_the_order_card_states_the_funding_a_day_and_no_book():
    t = _card(io())
    #: a short of 300 IO at 0.165 ($49.50) receives 0.00125 %/h: +$0.01 a day
    #: ITS VALUE ALONE, white and bold (Vincent, 2026-10-14: « supprime tout ce qui est grisé »)
    assert t[t.index("Funding"):t.index("Funding") + 2] == ["Funding", "≈ $0.01 per day"]
    assert "24h avg" not in " ".join(t) and "<em>" not in trade_view._row("Funding", "≈ $0.01 per day")
    for gone in ("Book", "At the stops", "Long · Short", "Margin"):
        assert gone not in t


def test_without_a_rate_read_no_funding_row():
    assert "Funding" not in _card(io(), {}) and "Funding" not in _card(io(), None)


def test_no_size_no_funding_row():
    f = io()
    n = tg.numbers(f, price=(D("0.165"), NOW))
    n["qty"] = None
    assert order_funding.view(RATES, f, n) is None


def test_no_conflict_mark_on_the_page_nor_on_markets():
    f = dict(io(), conflicts=[{"strategy": "Momentum Breakout Swing", "side": "Long", "number": 72}])
    assert "Conflict" not in trade_view.header(f, "")
    row = ui._row(f, "plan", price="$0.165", volume="", figure="RR 2.4", fig_class="", grey=False, href="x", net="main")
    assert "Conflict" not in row and "pill cf" not in ui.CSS


def _open(f):
    from openinterests.app import web
    f["execution"] = dict(f["execution"], state="declared",
                          declared={"entry_price": "0.16", "size": "300", "at": "2026-10-13T06:40:00.000Z"})
    f["approval"] = {"intention_id": "x", "number": 77}
    pos = web.position(f, D("0.15"))
    hl = {"size": D("-300"), "entry": D("0.16"), "pnl": D("3"), "value": D("45"), "liq": D("0.2"),
          "leverage": 4, "cross": False, "funding": D("0.02"), "since_open": "-0.02", "margin": D("11")}
    return pos, hl


def test_an_open_position_s_p_and_l_is_hyperliquid_s_unrealized_its_fees_and_funding_apart():
    """ONE P&L FOR AN OPEN POSITION (Vincent, 2026-11-13, D1 of the review of the journeys): Hyperliquid's unrealized
    P&L and ROE on every surface — Portfolio, the asset page, the trade page; the fees and the funding said apart."""
    from openinterests.app import market_page as market
    f = io()
    pos, hl = _open(f)
    known = {9: [{"fee": "0.05", "px": "0.16", "sz": "300", "side": "A", "time": 1}]}
    net = market.provisional_net(pos, hl, [{"intent": "open", "oid": 9}], known)
    html = trade_view.position_card(f, pos, hl, [], net)
    t = text(html)
    #: +3 unrealized on a risk of 300 × 0.01951 = 5.853 → +0.5R; the ROE: the move, +6.25 %, times 4×
    assert t[t.index("P&L"):t.index("Entry")] == ["P&L", "+$3.00", "+0.5R", "·", "+25.0%"]
    assert t[t.index("Fees · Funding"):t.index("Size")] == ["Fees · Funding", "−$0.05 · +$0.02"]
    assert "data-carry" not in html                     # the live P&L is the unrealized one too


def test_an_open_position_without_its_fees_read_says_unknown():
    from openinterests.app import market_page as market
    f = io()
    pos, hl = _open(f)
    net = market.provisional_net(pos, hl, [{"intent": "open", "oid": 9}], {})
    t = text(trade_view.position_card(f, pos, hl, [], net))
    assert t[t.index("Fees · Funding") + 1] == "unknown" and "data-carry" not in trade_view.position_card(
        f, pos, hl, [], net)


def _closed(net):
    from openinterests.ideas.strategies import trade_top
    f = io()
    f["approval"] = {"intention_id": "x", "number": 76}
    return text(trade_view.closed_page(
        f, top={"sig": trade_top.of(f, TTTTT), "check": None}, p=None, size=D("746"), entry=D("0.082808"),
        exit_=D("0.085165"), stop=D("0.089392"), fees=D("0.06"), outcome="cross margin", pnl=D("-1.81"),
        r=D("-0.37"), opened_ms=NOW - 12 * 3_600_000, closed_ms=NOW, net=net))


def test_a_closed_trade_shows_its_net_and_its_parts():
    t = _closed({"pnl_usd": D("-1.81"), "fees_usd": D("0.0564"), "funding_usd": D("0.04"), "net_usd": D("-1.77"),
                 "r_net": D("-0.36")})
    assert t[t.index("Net"):t.index("Entry")] == ["Net", "−$1.77 −0.4R", "Fills · Fees · Funding",
                                                  "−$1.75 · −$0.06 · +$0.04"]
    assert "fees $0.06" not in t                          # the fees once, in the parts


def test_a_closed_trade_without_its_funding_has_no_net():
    t = _closed({"pnl_usd": D("-1.81"), "fees_usd": D("0.0564"), "funding_usd": None, "net_usd": None, "r_net": None})
    assert t[t.index("Net"):t.index("Entry")] == ["Net", "—", "Fills · Fees · Funding", "−$1.75 · −$0.06 · unknown"]
