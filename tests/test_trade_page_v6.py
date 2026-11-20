"""A RECOMMENDATION'S TRADE PAGE, v6 (validated by Vincent on 2026-10-13, reviews 17-designer-review « Révision 6 »):
the decision header and its status, the trade card and its only button, WHY (the event, the chart, the Conditions),
CONTEXT (four neutral measures, one provenance line) — to decide, in position, closed. Price, side and RR once."""
from __future__ import annotations

import html as _h
import json
import re
from decimal import Decimal as D

from openinterests.app import market_page as market, ui
from openinterests.research.momentum_breakout import trade_view
from openinterests.research.strategies import trade_top
from tests.test_trade_page_signal import H4, NOW, TTTTT, io, zro


def text(page):
    page = re.sub(r"<script.*?</script>", "", page, flags=re.S)
    return [_h.unescape(t.strip()) for t in re.sub(r"<[^>]+>", "|", page).split("|") if t.strip()]


def _decide(tmp_path, f, capture, *, top_extra=None, marks=None):
    marks = {"IO": D("0.165")} if marks is None else marks
    (tmp_path / "strategies" / "ttttt").mkdir(parents=True, exist_ok=True)
    (tmp_path / "strategies" / "ttttt" / "v4.json").write_text(json.dumps(TTTTT))
    f["strategy"] = {"id": "ttttt", "name": "Ttttt", "version": 4}
    #: a card number (Vincent, 2026-10-16: NO MARKET PAGE) — the content `plan_view` builds does not read it
    f["approval"] = {"intention_id": "t", "number": 1}
    tops = trade_top.tops(tmp_path, [f], now_ms=NOW, capture=capture)
    tops[f["plan_id"]].update(top_extra or {})
    return market.pages([f], root=tmp_path, capture=capture, marks=marks, scan=None,
                        now_ms=NOW, tops=tops)[ui.file_of(ui.trade_href(f["instrument"], 1))]


CAP = {"t_ms": NOW, "ctx": {"IO": ["6700000", "0.16493", "0.165", "0.000013", "2880000"]}, "prev_day": {"IO": "0.1749"}}


def test_to_decide_the_answer_first_then_why_then_context(tmp_path):
    page = _decide(tmp_path, io(), CAP)
    t = text(page)
    #: the header keeps the timing; whether it can be taken is said under Approve trade (Vincent, 2026-10-16)
    assert t[t.index("IO-USD"):t.index("Why")] == ["IO-USD", "Short", "Ttttt", "signal 21 h ago", "·", "2 h left"]
    #: every block's title outside it, aligned: Why, Trade, Positioning (Vincent, 2026-10-16)
    assert page.index('class="sec">Why') < page.index('class="sec">Trade</div><div class="tb"')
    #: THE SIGNAL BEFORE THE ORDER (Vincent, 2026-10-13): Why's event and chart, then the order, the conditions, the context
    #: Why and the chart, the trade card, Positioning under both, the conditions (Vincent, 2026-10-14)
    assert t.index("Why") < t.index("Entry") < t.index("Positioning")
    assert page.index('class="sec">Why') < page.index('class="tb"') < page.index('class="sec">Positioning')
    assert page.index('class="dside"') < page.index('class="sec">Positioning') and "Context" not in t
    #: the plan's limit (Vincent, 2026-10-15: before the fill the Entry is the LIMIT, never the price now), the stop and
    #: the Target, the RR once at the Testnet price the page reads (0.165)
    #: THE PANEL AND THE LEVERAGE WAIT FOR THE DESK AS SKELETONS, no word (2026-10-14, `tests/test_skeleton.py`)
    card = t[t.index("Entry"):t.index("Positioning")]
    #: white bold values only, the leverage on its own row (Vincent, 2026-10-14)
    assert card == ["Entry", "≥ $0.16308", "Stop", "$0.17951", "Target", "$0.13022",
                    "RR", "2.4", "Risk", "—", "At the stops after", "Size", "— · unavailable", "Leverage"]    # no profile read: no size
    assert "<em>" not in page.split('class="tb"')[1].split('class="bact"')[0] and 'data-lev' in page
    #: Positioning in the side column under the trade card, the conditions under both
    side = page.split('class="dside"')[1]
    assert side.index('class="tb"') < side.index('class="sec">Positioning')
    why = t[t.index("Why"):t.index("Entry")]
    assert why == ["Why", "Bearish divergence", "RSI 67.7 → 64.1", "· Daily · 12 Oct 18:00", "Trade"]
    #: Ttttt's rules are its divergence alone — an event — and the universe's volume floor is no condition (Vincent,
    #: 2026-10-14): no Conditions block
    assert "Conditions" not in t and 'class="cond"' not in page and "Vol 24h" not in t
    ctx = t[t.index("Positioning"):]
    #: THE CVD'S REAL COVERAGE (Vincent, 2026-10-14): Binance spot alone, named; the book's venues apart
    #: NOT IN THE CACHE: two skeletons the page fills from the venues (2026-10-14, `tests/test_skeleton.py`)
    assert ctx[:3] == ["Positioning", "CVD 24h", "OB depth ±5%"]
    assert 'data-sk="cvd" data-pair="IOUSDT"' in page and 'data-sk="book" data-books="binance-spot:IOUSDT coinbase:IO-USD"' in page
    assert "OI · 24h" in ctx and "Funding · longs pay" in ctx
    assert ctx[-1] == "CVD · Binance spot · OB depth · Binance, Coinbase · Perps · Hyperliquid · 15:40"
    #: price, side and RR once; no Signal line, no alert line, no folding, no Why this plan
    assert page.count("data-fig") == 1 and t.count("Short") == 1 and "<details" not in page.split('class="v6"')[1]
    assert "Why this plan" not in page and 'class="sig"' not in page and 'class="flags"' not in page
    rows = {"at_ms": NOW, "rows": [{"label": "OI vs 72h", "rule": "rising", "detection": "+8.8%", "now": "−3.5%",
                                     "state": "fail"}]}
    assert 'class="v now fail"' in trade_view.conditions(rows)                 # a failing condition in red


def test_the_page_s_own_blocking_reasons_not_listed_then_stale(tmp_path):
    #: A MAIN-DEX LISTING IS THE DESK'S TO SAY (production copy, 2026-10-15: PYTH, STX, RSR « not listed on Testnet »
    #: over a desk that refused nothing): Testnet's marks unread, the line waits for the desk; a builder's market
    #: keeps its own « not listed » (tests/test_rec_page_testnet_marks.py)
    page = _decide(tmp_path, io(), CAP, marks={})
    assert re.search(r'<b id="oistatus" class="no oi-sk" aria-busy="true" data-block=""></b>', page)
    page = _decide(tmp_path, io(), CAP, top_extra={"stale_ms": NOW // H4 * H4 - 3 * H4})
    assert "Not takeable · stale data · 13 Oct 02:00" in page


def test_a_position_s_page(tmp_path):
    f = io()
    f["execution"] = dict(f["execution"], state="declared",
                          declared={"entry_price": "0.16", "size": "300", "at": "2026-10-13T06:40:00.000Z"})
    f["approval"] = {"intention_id": "x", "number": 77}
    f["status"] = "active"
    from openinterests.app import web
    pos = web.position(f, D("0.15"))
    hl = {"size": D("-300"), "entry": D("0.16"), "pnl": D("3"), "value": D("45"), "liq": D("0.2"),
          "leverage": 4, "cross": False, "funding": D("0"), "margin": D("11")}
    orders = [{"intent": "protect", "open": True, "trigger": D("0.17951"), "qty": D("300")},
              {"intent": "take_profit", "open": True}]
    top = {"sig": trade_top.of(f, TTTTT), "check": {"rows": [], "at_ms": NOW}, "spot": None, "venues": "—"}
    page = trade_view.position_page(f, pos, hl, orders, top=top, p=None, capture=CAP, now_ms=NOW, perps=None)
    t = text(page)
    assert t[t.index("IO-USD"):t.index("P&L")] == ["IO-USD", "Short", "Divergence fade", "Open · #77", "·", "open 7 h",
                                                 "Trade"]
    assert t.index("P&L") < t.index("Why") and page.index('class="decide"') < page.index('class="sec">Why')
    assert t.index("Why") < t.index("Positioning")
    card = t[t.index("P&L"):t.index("Why")]
    #: THE ROE (Vincent, 2026-11-10: the one percent is Hyperliquid's): the move, +6.25 %, times the leverage, 4×
    assert card == ["P&L", "+$3.00", "+0.5R", "·", "+25.0%", "Entry", "$0.16000", "13 Oct 08:40",
                    "Stop", "$0.17951", "resting ✓", "Target", "$0.13022", "resting ✓",
                    #: TO THE STOP (swing trader experience mandate §1): −1 × 300 × (0.17951 − 0.15), 1.5 initial risks
                    "To the stop", "−$8.85 · −1.5R",
                    #: NO EXIT RULE ROW WITHOUT A RULE BEYOND THE STOP AND THE TARGET (Vincent, 2026-10-21): it repeated them
                    "Size", "300 IO · $45", "liq $0.20000", "Leverage", "4× isolated"]


def test_a_closed_trade_s_page_detection_alone(tmp_path):
    f = io()
    f["approval"] = {"intention_id": "x", "number": 76}
    check = {"rows": [{"label": "Vol 24h", "rule": "> $5M", "detection": "$7.6M", "now": "—", "state": "unknown"}],
             "at_ms": NOW}
    page = trade_view.closed_page(f, top={"sig": trade_top.of(f, TTTTT), "check": check}, p=None, size=D("746"),
                                  entry=D("0.082808"), exit_=D("0.085165"), stop=D("0.089392"), fees=D("0.06"),
                                  outcome="cross margin", pnl=D("-1.81"), r=D("-0.37"),
                                  opened_ms=NOW - 12 * 3_600_000, closed_ms=NOW)
    t = text(page)
    assert t[t.index("IO-USD"):t.index("Net")] == ["IO-USD", "Short", "Divergence fade", "Closed · #76 · cross margin", "·",
                                                 "13 Oct 15:40", "·", "held 12 h", "Trade"]
    assert t[t.index("Net"):t.index("Why")] == [
        "Net", "−$1.81 −0.4R", "Entry", "$0.082808", "13 Oct 03:40", "Exit", "$0.085165", "13 Oct 15:40",
        "Stop · Target", "$0.089392 · $0.13022", "not reached", "Size", "746 IO · $62", "fees $0.06"]
    #: the result and the exit's reason before the chart, then WHY, then CONTEXT (Vincent, 2026-10-13)
    assert t.index("Net") < t.index("Why") < t.index("Positioning") < t.index("Conditions")
    assert t[t.index("Conditions"):] == ["Conditions", "Detection", "Vol 24h · > $5M", "$7.6M"]
    assert "At close" not in page


def test_a_rule_s_bound_reads_without_a_trailing_zero_and_the_card_s_figures_keep_their_colour():
    assert trade_top._rule({"element": "4h.change_24h", "comparison": "at_most", "values": ["0.30"]}) == "≤ +30%"
    assert ".v6 .tb .hr>span{" in trade_view.CSS and ".v6 .tb .hr span{" not in trade_view.CSS


def test_the_rr_is_at_the_price_shown_and_a_dash_once_the_stop_is_crossed():
    from openinterests.research.momentum_breakout import telegram as tg
    f = io()
    n = tg.numbers(f, price=(D("0.165"), NOW))
    assert ">2.4</b>" in trade_view.decide_card(f, n, base=D(500), price=D("0.165"))
    assert ">—</b>" in trade_view.decide_card(f, n, base=D(500), price=D("0.18"))


def test_the_footer_names_per_measure_only_the_sources_really_used():
    page = trade_view.context(None, None, venues="Coinbase", cvd_source=None, at_ms=NOW, now_ms=NOW)
    assert "CVD · — · OB depth · Coinbase · Perps · Hyperliquid · 15:40" in page
    assert "CVD 24h<" in page and "Spot · " not in page


def test_a_context_label_is_never_cut():
    #: the label only: a figure's coloured part stays inline in its value (the OI's change)
    assert ".v6 .ctx .row4>div>span{display:block;font-size:var(--oi-fs-xs);color:var(--oi-sub)}" in trade_view.CSS


def test_the_colour_describes_the_datum_and_the_funding_reads_by_its_sign():
    spot = {"covered": True, "cvd": {"usd": "-2000000", "volume": "20000000", "close_ms": NOW // H4 * H4},
            "book": {"imbalance": "0.23", "at_ms": NOW, "bids": "1", "asks": "1"}}
    perps = {"oi_usd": D("79700000"), "oi_24h_pct": D("-6.1"), "funding_h_pct": D("0.0012"), "funding_yr_pct": D("10.512")}
    page = trade_view.context(spot, perps, venues="Binance", at_ms=NOW, now_ms=NOW, short=False)
    assert '<b class="neg">−$2.0M <em>−10% of volume</em></b>' in page and '<b class="pos">+23%</b>' in page
    assert '<b class="">$79.7M · <span class="neg">−6.1%</span></b>' in page              # the amount neutral
    #: the annualized rate first, the hourly one small beside it (Vincent, 2026-10-14)
    #: THE FUNDING COLOURED BY ITS SIGN (Vincent, 2026-10-14: « négatif = rouge, positif = vert »), whatever the side
    assert '<b class="pos">11%/yr <em>0.0012%/h</em></b>' in page
    short = trade_view.context(spot, perps, venues="Binance", at_ms=NOW, now_ms=NOW, short=True)
    assert '<b class="pos">11%/yr <em>0.0012%/h</em></b>' in short
    neg = dict(perps, funding_h_pct=D("-0.0016"), funding_yr_pct=D("-14.016"))
    assert '<b class="neg">−14%/yr <em>−0.0016%/h</em></b>' in trade_view.context(spot, neg, venues="B", at_ms=NOW, now_ms=NOW, short=True)
    assert '<b class="neg">−14%/yr <em>−0.0016%/h</em></b>' in trade_view.context(spot, neg, venues="B", at_ms=NOW, now_ms=NOW, short=False)
    zero = dict(perps, funding_h_pct=D("0"), funding_yr_pct=D("0"))
    assert '<b class="">0%/yr <em>0.0000%/h</em></b>' in trade_view.context(spot, zero, venues="B", at_ms=NOW, now_ms=NOW)
    assert not hasattr(trade_view, "funding_tone")


def test_the_strength_s_two_rows_render_each_gap_coloured():
    rows = {"at_ms": NOW, "rows": [
        {"label": "Strength 7d", "rule": "vs BTC", "state": "fail", "detection": [("+12.3 pts", "pos")],
         "now": [("−1.0 pts", "neg")]},
        {"label": "Strength 7d", "rule": "vs ETH", "state": "fail", "detection": [("+8.1 pts", "pos")],
         "now": [("0.0 pts", "")]}]}
    page = trade_view.conditions(rows)
    assert ('<span class="lb">Strength 7d · vs BTC</span><span class="v"><span class="gp pos">+12.3 pts</span></span>'
            '<span class="v now fail"><span class="gp neg">−1.0 pts</span></span>') in page
    assert '<span class="lb">Strength 7d · vs ETH</span>' in page and '<span class="gp ">0.0 pts</span>' in page
    assert ".v6 .cond .v .pos{color:var(--oi-up)}" in trade_view.CSS and ".v6 .cond .v .neg{color:var(--oi-down)}" in trade_view.CSS
