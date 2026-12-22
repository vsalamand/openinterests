"""EVERY PRICE ON THE ASSET'S PAGE IN ONE FORMAT (manual trade mandate §0septies.1, 2026-11-03: « Même présentation
partout : $, séparateur de milliers et précision adaptée au marché »): the chart's axis and legend, the proposed
prices, the moves' levels; the left pane at the capture's network's price, as Markets; the position's lines named;
Move Target with the same proposed prices as Set Target."""
from __future__ import annotations

import pytest
import re
from decimal import Decimal as D

from tests.test_asset_page import Served, _moves, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _page(s, tmp_path, browser, assisted=None, width=1280):
    srv = Served(s, tmp_path, assisted=assisted)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    return srv, p


@pytest.mark.render
@pytest.mark.journey
def test_the_chart_s_axis_and_legend_write_prices_as_everywhere_else(tmp_path, sdk_types, browser):
    from tests.test_asset_chart_in_place import _candles
    s = scene(tmp_path)
    _candles(s)
    srv, p = _page(s, tmp_path, browser)
    fmt = "x => window.oiCharts[window.oiCharts.length - 1].options().localization.priceFormatter(x)"
    assert p.evaluate(f"({fmt})(10.5)") == "$10.500"                       # Hyperliquid's five significant figures
    assert p.evaluate(f"({fmt})(12345.6)") == "$12,346"                     # the thousands' separator, each price its own
    p.wait_for_selector("#oichart .ohlc .olgc")
    p.click("#oichart .ohlc .olgc")                                         # the legend opens folded (framing 88, lot 2)
    assert re.search(r"O \$\d+\.\d{3} H \$", p.inner_text("#oichart .ohlc"))
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_the_proposed_prices_are_written_as_the_panel_writes_them(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    opt = lambda name, price: {"name": name, "price": price, "words": name, "unit": "4h", "close_ms": 0}
    srv, p = _page(s, tmp_path, browser, assisted=lambda b: {"entry": [], "stop": [opt("Swing low", "10.1")],
                                                             "target": [], "unknown": {}, "unit": "4h"})
    p.click('[data-menu="stop"]')
    p.click(".pm.full .plv")                                            # the proposed levels, asked (2026-12-06)
    p.wait_for_selector('.pm.full [data-pr="10.1"]')
    assert p.inner_text('.pm.full [data-pr="10.1"] b') == "$10.100"
    srv.server.shutdown()


def test_a_position_s_lines_are_named_entry_stop_loss_target(tmp_path, sdk_types):
    from openinterests.app import asset_page
    state = {"held": {"lines": [{"price": 10.2, "title": "Entry", "color": "#58a6ff", "name": "Filled"},
                                {"price": 10.0, "title": "Stop", "color": "#F0616D"},
                                {"price": 12.0, "title": "Target", "color": "#3DD68C"}]}}
    p = asset_page.chart_payload("AVAX", state, [], now_ms=1_793_000_000_000, net="test")
    assert [(l["title"], l.get("name")) for l in p["held"]] == [("Entry", "Entry"), ("Stop", "Stop loss"),
                                                                ("Target", "Target")]


@pytest.mark.render
@pytest.mark.journey
def test_a_price_keeps_its_figures_across_an_order_of_magnitude_on_every_surface(tmp_path, sdk_types, browser):
    """Review of 4156e29e: 0.099999 read « $0.099999 » in the menu and « $0.10000 » on a chart fixed at five decimals.
    Every surface writes each price at its own precision — Hyperliquid's five significant figures —, so an executable
    price keeps its figures on the panel, the menu and the chart, either side of a power of ten."""
    from openinterests.app import ui
    from tests.test_asset_chart_in_place import _candles
    s = scene(tmp_path)
    _candles(s)
    srv, p = _page(s, tmp_path, browser)
    chart = "x => window.oiCharts[window.oiCharts.length - 1].options().localization.priceFormatter(x)"
    for price, shown in ((0.099999, "$0.099999"), (0.1, "$0.10000"), (9.9999, "$9.9999"), (10.5, "$10.500"),
                         (99999, "$99,999"), (100500, "$100,500")):
        assert ui.price_text(D(str(price))) == shown                                   # the panel's
        assert p.evaluate(f"oiPrice({price})") == shown                                # the menu's
        assert p.evaluate(f"({chart})({price})") == shown                              # the chart's axis and labels
    srv.server.shutdown()
