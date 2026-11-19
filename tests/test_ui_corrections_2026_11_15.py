"""THE INTERFACE CORRECTIONS QUEUED ON 2026-11-14/15 (Vincent: « une seule mention discrète « Market data · Mainnet »
regroupant volume, open interest et Funding, distincte de « Testnet mark » […] sans nouvelle refonte »; « go pour les
correctifs », 2026-11-15):
- the asset's header says once that its volume, open interest and funding are Mainnet's, on Testnet only;
- the idea card's funding, Mainnet's, says so on Testnet, as the ticket's « Mainnet funding »;
- the position's table at 1 280 px breaks each figure where it reads (entry, then « → mark »; P&L, then its R and ROE;
  stop, then Target), never in the middle of one; wide, one line;
- the chart's legend on a phone keeps the close and its change, never three lines over the price lines;
- no price line runs through the legend (Vincent, 2026-11-15: « la capture après montre encore Target traverser son
  texte »): the frame starts under it, at every width.

Each runs in the CI's journeys lane (Vincent, 2026-11-15: « Intègre aussi les nouveaux tests de navigateur à la voie
CI des parcours »)."""
from __future__ import annotations

import re

import pytest

from openinterests.app import asset_page
from openinterests.research.momentum_breakout import idea_card
from tests.test_asset_page import Served, scene
from tests.test_ideas_asset import ROW, _idea
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.test_asset_page import browser  # noqa: F401 — the fixture

from decimal import Decimal as D

F = {"mark": D("10.5"), "volume": D("1000000"), "oi": D("1000000"), "funding": D("0.0001"), "price_change": {}}


def test_the_header_says_once_its_market_data_are_mainnet_s_on_testnet(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "testnet")
    head = asset_page.head("SOL", F, live_mark=True)
    assert head.count("Market data · Mainnet") == 1 and "<em>Testnet mark</em>" in head
    assert "Market data" not in asset_page.head("SOL", F, live_mark=False)        # a market Testnet does not trade
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert "Market data" not in asset_page.head("SOL", F, live_mark=True)          # on Mainnet, nothing is named


def test_the_card_s_funding_says_it_is_mainnet_s_on_testnet(monkeypatch):
    long = _idea(direction="long")
    rate = "0.01"                                                                 # a long pays: shown
    monkeypatch.setenv("OI_NETWORK", "testnet")
    assert "<span>Mainnet funding</span>" in idea_card._funding(long, rate)
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    assert "<span>Funding</span>" in idea_card._funding(long, rate)


def _position(tmp_path):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    s.tn.cycle()
    s.fill_at("10.2")
    return s


ON_ITS_OWN_LINE = """() => [...document.querySelectorAll('.ptab .td .l2')].map(e => {
    var c = e.closest('.td').getBoundingClientRect(), r = e.getBoundingClientRect();
    return r.top >= c.top + 4; })"""


@pytest.mark.render
@pytest.mark.journey
def test_the_position_s_figures_break_where_they_read_never_inside_one(tmp_path, sdk_types, browser):
    s = _position(tmp_path)
    srv = Served(s, tmp_path)
    try:
        for width, apart in ((1280, True), (1600, False)):
            p = browser.new_page(viewport={"width": width, "height": 900})
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            p.goto(srv.url())
            p.wait_for_selector(".ptab .td .l2")
            got = p.evaluate(ON_ITS_OWN_LINE)
            assert len(got) == 3 and all(x == apart for x in got), (width, got)
            p.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_phone_s_chart_legend_keeps_the_close_and_its_change(tmp_path, sdk_types, browser):
    from decimal import Decimal as D
    from openinterests.research.momentum_breakout import chart
    from tests.test_asset_page import H4_MS
    s = scene(tmp_path)
    t = s.now_ms() // H4_MS * H4_MS
    rows = [{"t": t - (40 - i) * H4_MS, "o": D("10") + D(i) / 100, "h": D("10.6") + D(i) / 100, "l": D("9.8") + D(i) / 100,
             "c": D("10.1") + D(i) / 100, "v": D(1000 + i)} for i in range(40)]
    chart.save_candles(s.root, {"AVAX": rows}, close_ms=t)
    srv = Served(s, tmp_path)
    try:
        for width, full in ((400, False), (1280, True)):
            p = browser.new_page(viewport={"width": width, "height": 860}, is_mobile=width < 900, has_touch=width < 900)
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            p.goto(srv.url())
            p.wait_for_selector(".ohlc:not([hidden])")
            first = p.inner_text(".ohlc").split("\n")[0]
            assert first.startswith("O $") == full and " C $" in " " + first, (width, first)
            assert p.evaluate("document.querySelector('.ohlc > div').getClientRects().length") == 1
            p.close()
    finally:
        srv.server.shutdown()


UNDER_THE_LEGEND = """() => { var c = window.oiCharts[0], el = document.getElementById('oichart'), lg = el.querySelector('.ohlc'),
    floor = lg.offsetTop + lg.offsetHeight, s = c.oiSeries, d = s.data();
    var prices = c.oiLines.map(function (l) { return l.price; }).concat(d.map(function (b) { return b.high; }));
    return {floor: floor, top: Math.min.apply(null, prices.map(function (x) { var y = s.priceToCoordinate(x);
      return y === null ? 1e9 : y; }))}; }"""


@pytest.mark.render
@pytest.mark.journey
def test_no_price_line_runs_through_the_chart_s_legend(tmp_path, sdk_types, browser):
    from openinterests.research.momentum_breakout import chart
    from tests.test_asset_page import H4_MS
    s = scene(tmp_path)
    t = s.now_ms() // H4_MS * H4_MS
    rows = [{"t": t - (40 - i) * H4_MS, "o": D("10") + D(i) / 100, "h": D("10.6") + D(i) / 100, "l": D("9.8") + D(i) / 100,
             "c": D("10.1") + D(i) / 100, "v": D(1000 + i)} for i in range(40)]
    chart.save_candles(s.root, {"AVAX": rows}, close_ms=t)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})   # the Target, highest
    srv = Served(s, tmp_path)
    try:
        for width in (400, 1280):
            p = browser.new_page(viewport={"width": width, "height": 860}, is_mobile=width < 900, has_touch=width < 900)
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            p.goto(srv.url())
            p.wait_for_selector(".ohlc:not([hidden])")
            p.wait_for_timeout(500)
            got = p.evaluate(UNDER_THE_LEGEND)
            assert got["top"] >= got["floor"], (width, got)
            p.close()
    finally:
        srv.server.shutdown()
