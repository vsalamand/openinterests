"""THE ASSET PAGE'S JOURNEYS CORRECTED IN FRAMING 88 (2026-12-08, validated by Vincent at 10:19 UTC, « ok je valide »;
mock-ups v8c, `openinterests-reviews/88-page-actif-decision/CORRECTIFS-2026-12-08.md`, « Critères observables »: one
test per journey behaviour, C1, C2, C5, C8, C10, C11, C12).

- C5: the legend folded or open changes only on the user's click, never as an indicator is added or removed."""
from __future__ import annotations

import re

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the browser fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _page(s, tmp_path, browser, width=1280):
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    return srv, p


def _indicator(p, k):
    p.click(".indb")
    p.click(f'.cpop [data-i3="menu"][data-k="{k}"]')
    p.keyboard.press("Escape")


def _legend_open(p) -> str:
    return p.get_attribute("#oichart .ohlc .olgc", "aria-expanded")


@pytest.mark.render
@pytest.mark.journey
def test_c5_adding_or_removing_an_indicator_never_unfolds_nor_folds_the_legend(tmp_path, sdk_types, browser):
    from tests.test_asset_chart_in_place import _candles
    s = scene(tmp_path)
    _candles(s)
    srv, p = _page(s, tmp_path, browser)
    p.wait_for_selector("#oichart .ohlc .olgc")
    assert _legend_open(p) == "false"
    _indicator(p, "vr")
    p.wait_for_function("() => document.querySelector('#oichart .ohlc .olgc b')")      # its count said, folded
    assert _legend_open(p) == "false"
    #: THE USER'S CLICK OPENS IT; ANOTHER INDICATOR, OR ONE REMOVED, LEAVES IT OPEN
    p.click("#oichart .ohlc .olgc")
    assert _legend_open(p) == "true"
    _indicator(p, "kl")
    _indicator(p, "vr")
    assert _legend_open(p) == "true"
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_c8_the_rsi_pane_has_its_scale_70_50_30_written_at_their_level(tmp_path, sdk_types, browser, width):
    """Vincent, 2026-12-08: « C'est du 70, c'est du 30 ? » — the pane's right scale says 70.00, 50.00 and 30.00 at their
    level, as TradingView's, never the chart's dollar format."""
    from tests.test_asset_chart_in_place import _candles
    s = scene(tmp_path)
    _candles(s)
    srv, p = _page(s, tmp_path, browser, width)
    _indicator(p, "rsi")
    c = "document.getElementById('oichart').oiChart"
    p.wait_for_function(f"() => {c}.oiRsi && {c}.oiRsi.data().length > 0", timeout=15000)
    #: THE SCALE'S LABELS AS THE CHART WRITES THEM (its one formatter, `localization.priceFormatter`), never « $70.000 »
    fmt = f"{c}.options().localization.priceFormatter"
    labels = p.evaluate(f"{c}.oiRsi.priceLines().filter(l => l.options().axisLabelVisible)"
                        f".map(l => ({fmt})(l.options().price))")
    assert sorted(labels) == ["30.00", "50.00", "70.00"]
    #: AND THE LEGEND SAYS ITS VALUE, NEVER THE CARRIED ONE
    assert 0 <= p.evaluate(f"{c}.oiRsiLast") <= 100
    srv.server.shutdown()
