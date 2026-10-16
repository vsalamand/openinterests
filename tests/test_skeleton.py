"""THE SKELETON, ONE COMPONENT OF THE DESIGN SYSTEM (Vincent, 2026-10-14: « c'est une bonne pratique de rendre une page
en fuzzy de manière générale »; « ou de load en fuzzy et afficher dès que le chiffre est fetch »): a value the page
loads after it is served shows a shimmering block of its width — no word —, then the value as soon as it arrives,
« — » only on a real failure. Never a skeleton for a value the server already has.

Where (server side, these tests; the browser's fill: `tests/test_skeleton_browser.py`):
- POSITIONING: CVD 24h and OB depth ±5 % missing from the spot cache, on a market spot venues cover — the page's
  script reads them from the public venues (Binance spot, Coinbase; CORS open, checked 2026-10-14);
- the DECISION PANEL before the desk's first answer: the status line, the leverage row and the panel itself;
- the CVD PANE before its Binance klines arrive: a block of the pane's height, never an empty pane;
- the LIVE PRICE before the first WebSocket tick when the server has none."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import market, trade_view as tv, ui

NOW = 1791898800000
BOOKS = [["binance-spot", "ZROUSDT"], ["coinbase", "ZRO-USD"]]
PERPS = {"oi_usd": "74900000", "oi_24h_pct": D("-4.6"), "funding_h_pct": D("-0.0009"), "funding_yr_pct": D("-8")}


def _ctx(spot, **kw):
    return tv.context(spot, PERPS, venues="Binance, Coinbase", at_ms=NOW, now_ms=NOW, **kw)


def _cell(html, label):
    return re.search(r"<span>" + re.escape(label) + r"</span>(<b[^>]*>.*?</b>)</div>", html).group(1)


def test_the_design_system_has_one_skeleton():
    css = ui.assets()[ui.STYLE_FILE]
    assert ".oi-sk{" in css and "@keyframes oisk" in css and "prefers-reduced-motion" in css
    assert "window.oiSk" in ui.LIVE_JS
    assert ui.skeleton() == '<b class="oi-sk" aria-busy="true"></b>'
    assert ui.skeleton("span", cls="px", attrs=" data-px") == '<span class="px oi-sk" aria-busy="true" data-px></span>'


def test_positioning_missing_from_the_cache_is_a_skeleton_the_page_fills():
    html = _ctx({"covered": True, "cvd": None, "book": None}, cvd_pair="ZROUSDT", books=BOOKS)
    assert _cell(html, "CVD 24h") == '<b class="oi-sk" aria-busy="true" data-sk="cvd" data-pair="ZROUSDT"></b>'
    assert _cell(html, "OB depth ±5 %") == ('<b class="oi-sk" aria-busy="true" data-sk="book" '
                                            'data-books="binance-spot:ZROUSDT coinbase:ZRO-USD"></b>')
    assert "not read" not in html


def test_positioning_the_server_has_is_never_a_skeleton():
    spot = {"covered": True, "cvd": {"usd": "-6000000", "volume": "6000000", "close_ms": NOW // 14_400_000 * 14_400_000},
            "book": {"imbalance": "-0.0100", "at_ms": NOW, "bids": "1", "asks": "1"}}
    with_data = _ctx(spot, cvd_pair="ZROUSDT", books=BOOKS)
    assert with_data == _ctx(spot) and 'oi-sk' not in with_data
    assert _cell(with_data, "CVD 24h") == '<b class="neg">−$6.0M <em>−100 % of volume</em></b>'


def test_a_market_no_spot_venue_covers_says_so_as_before():
    html = _ctx({"covered": False, "cvd": None, "book": None}, cvd_pair=None, books=[])
    assert _cell(html, "CVD 24h") == '<b class="abs">— no spot venue</b>' and 'oi-sk' not in html


def test_without_the_venues_named_the_page_says_not_read_as_before():
    html = _ctx({"covered": True, "cvd": None, "book": None})
    assert _cell(html, "CVD 24h") == '<b class="abs">— not read</b>'


def test_the_tops_name_each_book_s_venue_and_pair(tmp_path):
    from openinterests.research.strategies import trade_top
    f = {"plan_id": "p", "instrument": "ZRO", "rec_signal": {"verdicts": []}, "strategy": {"id": "s", "version": 1}}
    top = trade_top.tops(tmp_path, [f], now_ms=NOW, capture=None)["p"]
    assert top["books"] == BOOKS and top["cvd_pair"] == "ZROUSDT"


def test_the_decision_panel_waits_as_a_skeleton_never_a_sentence():
    from openinterests.research.momentum_breakout import web
    panel = web.decision_panel({"plan_id": "p"})
    assert "Reading the decision" not in panel
    assert panel.startswith('<div class="decide" id="oidecide" data-plan="p"><div class="oi-sk blk btn" aria-busy="true">'
                            '</div></div>')


def test_the_status_line_waits_as_a_skeleton_unless_the_page_has_its_own_reason():
    f = {"rec_signal": {"close_ms": NOW - 7_200_000}, "signal_expires_at": "2026-10-15T14:20:00Z"}
    assert '<b id="oistatus" class="no oi-sk" aria-busy="true" data-block="">' in tv.decide_reason(None)
    own = tv.decide_reason("stale data · 12:00")
    assert '<b id="oistatus" class="no" data-block="stale data · 12:00">Not takeable · stale data · 12:00</b>' in own
    #: AT THE BUTTON, NEVER IN THE HEADER (Vincent, 2026-10-16): the header keeps the signal's timing alone
    assert "oistatus" not in tv.decide_status(f, own="stale data · 12:00", now_ms=NOW)
    assert "signal 2 h ago" in tv.decide_status(f, own=None, now_ms=NOW)
    card = _decide_card()
    #: before the panel in the page — its script finds it when it runs —, shown under the button (`order:2`)
    assert card.index('<div class="bact"><div class="ost"><b id="oistatus"') < card.index('id="oidecide"')
    assert ".bact .ost{order:2" in tv.CSS


def test_the_leverage_waits_as_a_skeleton():
    assert '<div class="hr"><span>Leverage</span><b class="oi-sk" aria-busy="true" data-lev></b></div>' in _decide_card()


def _decide_card():
    f = {"instrument": "ZRO", "plan_id": "p", "direction": "long", "initial_stop": "1.8", "target": {"price": "2.4"},
         "signal_expires_at": "2026-10-15T14:20:00Z"}
    return tv.decide_card(f, {"basis": D("2"), "limit": D("2"), "stop": D("1.8"), "qty": None}, base=D("1000"))


def test_the_cvd_pane_waits_as_a_block_of_its_height_never_empty():
    html = market.chart_html({"coin": "ZRO", "bars": [], "cvd": {"symbol": "ZROUSDT"}})
    assert '<div class="cvdbox oi-sk blk" id="oicvd" aria-busy="true"></div>' in html and "hidden" not in html.split("oicvd")[1][:30]
    assert "oicvd" not in market.chart_html({"coin": "ZRO", "bars": []})


def test_a_price_the_server_lacks_waits_as_a_skeleton_one_it_has_is_shown():
    assert '<div class="px oi-sk" aria-busy="true" data-px></div>' in market.head("ZRO", None, back="index.html")
    assert '<div class="px" data-px>$2.0462</div>' in market.head("ZRO", D("2.0462"), back="index.html")


def test_a_closed_trade_s_head_still_has_no_price():
    from openinterests.research.momentum_breakout import trades
    assert "data-px" not in trades._head("ZRO", "journal.html")
