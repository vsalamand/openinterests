"""THE ASSET PAGE'S FRAME, FRAMING 106, LOT 1 (Vincent, 2026-12-21, on the mock-ups of openinterests-reviews
`106-asset-page`: « j'adore, bravo. Je valide ! »): Hyperliquid's page plan.

- On a computer: the header strip over the chart and Market data; Market data in the middle column, between the chart
  and the ticket; Positions, Orders and History under the chart; the ticket's column the whole height on the right.
- The header: star, coin, its pair with a chevron to search, Mark and its 24h change, 24h volume, Open interest,
  Funding, Next funding, the 24h range.
- Market data: six rows, a figure, a curve and one status word each, no « · » joining figures; the Positioning ladder is
  lot 7's, absent here.
- The ticker tape stays on the page (Vincent, 2026-12-21, on the mock-ups: « je ne vois pas le bandeau déroulant »).
- On a phone: Chart, Market data and Positions as three tabs under the header, the chart first; the ticket after them,
  reached as before.

Unit tests on the page as served: its layout's pixels are seen on the captures, never asserted in a browser
(`scripts/test_impact_guard.py`)."""
from __future__ import annotations

import re

from openinterests.app import asset_page, market_data
from tests.test_asset_page import scene, text
from tests.test_market_data_tiles import _facts
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

ROWS = ["Volume spot", "Volume perps", "CVD spot", "CVD perps", "Open interest", "Funding"]


def _page(tmp_path) -> str:
    return scene(tmp_path).desk.asset_page("avax")


def _grid(html: str) -> str:
    return html[html.index('<div class="dgrid'):html.index('<div class="adock"')]


def test_market_data_sits_between_the_chart_and_the_ticket_the_tabs_under_the_chart(tmp_path, sdk_types):
    g = _grid(_page(tmp_path))
    at = {k: g.index(m) for k, m in (("head", 'class="dtop'), ("tabs", 'class="dtabs3'), ("chart", 'class="dchart'),
                                       ("md", 'id="oimd"'), ("pos", 'class="dpos'), ("side", 'class="dright'))}
    assert sorted(at, key=at.get) == ["head", "tabs", "chart", "md", "pos", "side"], at
    #: EACH PART IN ITS PLACE OF HYPERLIQUID'S PLAN: the header over the chart and Market data, the ticket's column the
    #: whole height on the right, the tabs under the chart
    areas = re.search(r'grid-template-areas:"head head side" "chart md side" "pos pos side"', asset_page.CSS)
    assert areas, "the computer's plan"
    assert re.search(r"grid-template-columns:minmax\(0,1fr\) 256px 304px", asset_page.CSS)


def test_the_ticker_tape_stays_on_the_asset_page(tmp_path, sdk_types):
    assert 'id="oitape"' in _page(tmp_path)


def test_the_header_says_the_market_s_fields_and_its_pair_opens_the_search(tmp_path, sdk_types):
    html = _page(tmp_path)
    head = html[html.index('<div class="dh pf'):html.index('class="dtabs3')]
    said = text(head)
    assert '<span class="tk">AVAX</span><span class="usd">-USD</span>' in head
    for k in ("24h volume", "Open interest", "Funding", "Next funding", "24h range"):
        assert k in said, (k, said)
    assert "data-palette" in head and "data-range" in head
    assert "APR" not in said, "the funding's APR is Market data's second figure"


def test_on_a_phone_three_tabs_the_chart_first(tmp_path, sdk_types):
    g = _grid(_page(tmp_path))
    bar = g[g.index('class="dtabs3'):g.index('class="dchart')]
    assert re.findall(r'data-pt="(\w+)"[^>]*>([^<]+)<', bar) == [("chart", "Chart"), ("md", "Market data"),
                                                                  ("pos", "Positions")]
    assert 'data-pt="chart"' in g[:g.index('class="dtabs3')], "the page opens on the chart"


def test_market_data_six_rows_then_positioning():
    html = market_data.column("AVAX", _facts(), period="24h", pair="AVAXUSDT", books="binance:AVAXUSDT",
                              series="/s?coin=avax")
    names = [re.sub(r"<[^>]+>", "", n).strip() for n in re.findall(r'<span class="mdn">(.*?)</span>(?=<span class="mdp)', html)]
    assert names == ROWS, names
    #: POSITIONING LAST (lot 7), « Not available » on a market not collected (`not-collected-1280`); no order book
    assert html.rindex("Positioning") > html.rindex('class="mdn"') and "OB ±5%" not in html
    assert text(html[html.index('class="ldb"'):]).endswith("Not available")
    #: TWO FIGURES SIDE BY SIDE, NEVER JOINED BY A MIDDLE DOT; NO PERIOD IN A ROW'S NAME
    assert " · " not in text(html) and "· 24h" not in html
