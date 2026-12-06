"""EVERY PRICE ON THE ASSET'S PAGE IN ONE FORMAT (manual trade mandate §0septies.1, 2026-11-03: « Même présentation
partout : $, séparateur de milliers et précision adaptée au marché »): the chart's axis and legend, the proposed
prices, the moves' levels; the left pane at the capture's network's price, as Markets; the position's lines named;
Move Target with the same proposed prices as Set Target."""
from __future__ import annotations

import pytest
import re
from decimal import Decimal as D

from tests.test_asset_page import Served, _confirmed, _moves, _venue, browser, scene  # noqa: F401 — the fixture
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
    p.wait_for_selector("#oichart .ohlc")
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


@pytest.mark.render
@pytest.mark.journey
def test_the_left_pane_reads_the_price_of_the_capture_s_network_as_markets(tmp_path, sdk_types, browser):
    """Audit of 2026-11-21 (in place of review 44's D1, its rows at the order network's price): the pane drew Testnet's
    prices beside Mainnet's metrics, unlabelled, where Markets shows the same rows at Mainnet's. Every row at the
    capture's network's price, Mainnet's — the order network's price is the header's and the ticket's."""
    from tests.test_parcours_common import _kept_columns
    s = scene(tmp_path)
    #: the pane's rows are « My columns »' (the former default set, an empty bar): a profile that kept nothing opens on
    #: Explore with the initial filter (metrics mandate §1.5, 2da1addd), which the scene's markets do not pass
    _kept_columns(s.root)
    s.desk.asset_pane("avax")                                        # the column ready, with the page
    page = s.desk.asset_page("avax")
    pane = page.split('<aside class="lp">')[1].split("</aside>")[0]
    assert 'data-net="main" data-coin="AVAX"' in pane and 'data-net="main" data-coin="BTC"' in pane
    srv, p = _page(s, tmp_path, browser)
    p.wait_for_selector(".lp .row")
    assert p.locator(".lp .row").count() > 0
    assert p.evaluate("[...document.querySelectorAll('.lp .row')].every(r => r.dataset.net === 'main')")
    srv.server.shutdown()


def test_a_position_s_lines_are_named_entry_stop_loss_target(tmp_path, sdk_types):
    from openinterests.app import asset_page
    state = {"held": {"lines": [{"price": 10.2, "title": "Entry", "color": "#58a6ff", "name": "Filled"},
                                {"price": 10.0, "title": "Stop", "color": "#FB7185"},
                                {"price": 12.0, "title": "Target", "color": "#4ADE80"}]}}
    p = asset_page.chart_payload("AVAX", state, [], now_ms=1_793_000_000_000, net="test")
    assert [(l["title"], l.get("name")) for l in p["held"]] == [("Entry", "Entry"), ("Stop", "Stop loss"),
                                                                ("Target", "Target")]


@pytest.mark.render
@pytest.mark.journey
def test_move_target_offers_the_proposed_prices_with_their_gain(tmp_path, sdk_types, browser):
    """Vincent, 2026-11-03: « quand je clique sur Move Target […] je m'attends au moins à avoir les mêmes infos que quand
    je set la target »."""
    from openinterests.ideas.strategies import manual_assist
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    levels = manual_assist.assisted(s.root, post=_venue(s, low=10.1), clock=lambda: s.now_ms() / 1000)
    got = levels({"coin": "AVAX", "unit": "4h", "direction": "long", "reference": "price"})
    usable = [o for o in got["target"] if not o.get("why")]
    assert usable
    srv, p = _page(s, tmp_path, browser, assisted=levels)
    #: THE TARGET'S PRICE IS THE GESTURE (§0octies): the same menu as at the preparation, each level with its gain
    p.click('#oiprep [data-menu="target"]')
    p.click(".pm.full .plv")                                            # the proposed levels, asked (2026-12-06)
    p.wait_for_selector(".pm .o[data-pr]")
    first = usable[0]
    row = p.locator(f'.pm .o[data-pr="{first["price"]}"]').first
    gain = (D(first["price"]) - D("10.2")) * 250
    assert f"At the Target +${gain:,.2f}" in row.inner_text()
    #: A LEVEL TOUCHED GOES IN THE FIELD; Confirm sends it (§0decies, M7)
    row.click()
    p.click(".pm .pgo")
    p.wait_for_selector(".pm .pgo .oisp")
    from tests.test_asset_page import _moves_written
    assert D(_moves_written(s)[-1]["target"]) == D(first["price"])
    srv.server.shutdown()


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
