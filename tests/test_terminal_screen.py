"""THE TRADING SCREEN, A TERMINAL (framing 74, lots 1 and 2; Vincent, 2026-11-27 « ok » on the decision page v3) — the
observable criteria of its §6, in a browser:

1. an asset's page never scrolls on a desktop — the document the window's height, a list scrolling in itself;
2. the top bar stays on a phone;
3. the Positions tab, first, under the chart in the first screen;
8. a toast covers neither « Place order » nor the tabs' lines;
10. the EMAs drawn are the product's own (`simulation.strategy_ema.ema`) on the candles drawn, the choice kept;
and a window under 680 px high scrolls as before (§4.1), the chart never under 280 px."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.market import chart
from openinterests.market.chart import H4_MS
from openinterests.simulation.strategy_ema import ema
from tests.test_asset_page import Served, _confirmed, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = pytest.mark.render


def _closes(n: int) -> list:
    """A market that moves: its closes a slow wave and a drift, four decimals (the market's own precision)."""
    import math
    return [D(str(round(10 + i / 50 + math.sin(i / 7) * 0.8, 4))) for i in range(n)]


def _candles(s, n: int = 260):
    t = s.now_ms() // H4_MS * H4_MS
    rows = [{"t": t - (n - i) * H4_MS, "o": c, "h": c + D("0.2"), "l": c - D("0.2"), "c": c, "v": D(1000 + i)}
            for i, c in enumerate(_closes(n))]
    chart.save_candles(s.root, {"AVAX": rows}, close_ms=t)


def _open(s, tmp_path, browser, width, height, *, path=None, storage=None):  # noqa: F811
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": height}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    if storage is not None:
        p.add_init_script(f"try{{localStorage.setItem('oi.ind',{storage!r})}}catch(e){{}}")
    p.goto(srv.url() if path is None else srv.url().split("/asset/")[0] + path)
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.wait_for_function("() => !document.documentElement.hasAttribute('data-oi-view')", timeout=15000)
    return srv, p


@pytest.mark.parametrize("width,height", ((1280, 800), (400, 800)))
def test_the_positions_tab_is_first_and_chosen_while_a_position_is_held(tmp_path, sdk_types, browser, width, height):
    """Criterion 3 and the inventory (§4.6): Positions · Orders · History, Market data first where the column has no
    room (framing 88, lot 2); open on a position, in the first screen at 1 280 × 800 without scrolling; on a phone the
    page opens on its chart (framing 106, validated 2026-12-21), Positions one tap away and shown there."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    srv, p = _open(s, tmp_path, browser, width, height)
    assert p.evaluate("[...document.querySelectorAll('.btabs [data-tab]')].map(b => b.dataset.tab)") == [
        "Market data", "Positions", "Orders", "History"]
    if width < 900:
        #: ON A PHONE THE CHART FIRST, POSITIONS ONE TAP AWAY (framing 106, its three tabs)
        assert p.get_attribute(".dgrid", "data-pt") == "chart"
        p.click('.dtabs3 [data-pt="pos"]')
    assert p.get_attribute('.btabs [data-tab="Positions"]', "class") == "on"
    if width >= 900:
        #: THE FIXED FRAME (Vincent, 2026-12-22: « oui je valdie »): its line at the window's foot, its table one press away
        assert p.locator(".dpos .btabs").bounding_box()["y"] < height and not p.is_visible('.bpanel[data-panel="Positions"]')
        p.click('.btabs [data-tab="Positions"]')
    #: ON A COMPUTER THE TWO-LINE ROWS, UNDER THE CHART SINCE FRAMING 106; ON A PHONE ITS LIST
    assert p.is_visible(f'.bpanel[data-panel="Positions"] {".pcmp" if width >= 900 else ".ptabm"}')
    if width >= 900:
        bottom = p.evaluate("document.querySelector('.bpanel[data-panel=\"Positions\"]').getBoundingClientRect().top")
        assert bottom < height
    srv.server.shutdown()


def test_the_emas_are_the_product_s_own_on_the_candles_drawn_and_the_choice_is_kept(tmp_path, sdk_types, browser):
    """Criterion 10: each value drawn = `strategy_ema.ema` of the same closes (TradingView's `ta.ema`, seeded by the
    simple mean); EMA 20 and 50 drawn until a choice; « Indicators » checks EMA 200, kept on reload; none drawn on
    fewer candles than its period."""
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, 1280, 800)
    drawn = """(() => { const c = document.getElementById('oichart').oiChart;
      const out = {}; Object.keys(c.oiIndN || {}).forEach(k => { out[k] = c.oiIndN[k].s.l.data().map(x => [x.time, x.value]); });
      out.closes = c.oiSeries.data().map(x => [x.time, x.close]); return out; })()"""
    got = p.evaluate(drawn)
    assert sorted(got) == ["closes", "ema20", "ema50"]
    closes = [D(str(c)) for _t, c in got["closes"]]
    times = [t for t, _c in got["closes"]]
    for n in (20, 50):
        want = ema(closes, n)
        assert [t for t, _v in got[f"ema{n}"]] == times[n - 1:]
        assert all(abs(D(str(v)) - w) <= abs(w) * D("1e-9") for (_t, v), w in zip(got[f"ema{n}"], want))
    legend = " ".join(p.inner_text("#oiindl").split())
    assert "EMA 20 $" in legend and "EMA 50 $" in legend and "EMA 200" not in legend
    #: « ema 200 » TYPED IN THE INDICATORS DIALOG, ONE PRESS (framing 106, lot 3): drawn, kept on reload
    p.click(".indb")
    p.fill(".ilw .iq input", "ema 200")
    p.click('.ilw [data-ib="ema"][data-n="200"]')
    assert p.get_attribute('.ilw [data-ib="ema"][data-n="200"]', "aria-pressed") == "true"
    p.keyboard.press("Escape")
    assert p.locator(".ilw").count() == 0
    got = p.evaluate(drawn)
    want = ema(closes, 200)
    assert len(got["ema200"]) == len(want) and abs(D(str(got["ema200"][-1][1])) - want[-1]) <= abs(want[-1]) * D("1e-9")
    p.reload()
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.wait_for_function("() => document.getElementById('oichart').oiChart && "
                        "Object.keys(document.getElementById('oichart').oiChart.oiIndN || {}).length === 3")
    #: EMA 20 REMOVED FROM ITS ROW OF THE LEGEND: gone
    p.hover('.ilg[data-lk="ema20"]')
    p.click('.ilg[data-lk="ema20"] [data-i3="x"]')
    assert sorted(p.evaluate(drawn)) == ["closes", "ema200", "ema50"]
    #: ITS SETTINGS: A CHANGE DRAWN AT ONCE, CANCEL PUTS IT BACK, OK KEEPS IT
    first = f"{drawn}.ema50.length"
    before = p.evaluate(first)
    for end, kept in (("cancel", before), ("ok", before + 20)):
        p.hover('.ilg[data-lk="ema50"]')
        p.click('.ilg[data-lk="ema50"] [data-i3="set"]')
        p.fill('.sd [data-s="i:n"]', "30")
        p.wait_for_function(f"n => {first} === n", arg=before + 20)
        p.click(f'.sd [data-sx="{end}"]:not(.dx)')
        assert p.evaluate(first) == kept and p.locator(".sd").count() == 0
    srv.server.shutdown()


def test_the_indicators_settings_keep_a_default_and_close_on_the_phone_s_back(tmp_path, sdk_types, browser):
    """The review of 06fe11754 (framing 106, lot 3): a default saved is never changed by a later edit cancelled, and a
    Reset cancelled gives it back; on a phone the system's back closes the sheet, not the page."""
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, 1280, 900)

    def settings(k):
        p.hover(f'.ilg[data-lk="{k}"]')
        p.click(f'.ilg[data-lk="{k}"] [data-i3="set"]')

    def default(word):
        p.click('.sd [data-pp="d"]')
        p.click(f'.sd [data-d="{word}"]')
    dev = '.sd [data-s="i:dev"]'
    p.click(".indb")
    p.click('.ilw [data-ib="bb"]')
    p.keyboard.press("Escape")
    settings("bb")
    p.fill(dev, "2.5")
    default("save")
    p.click('.sd [data-sx="ok"]')
    settings("bb")
    p.fill(dev, "3")
    default("reset")
    assert p.input_value(dev) == "2"
    p.keyboard.press("Escape")
    p.hover('.ilg[data-lk="bb"]')
    p.click('.ilg[data-lk="bb"] [data-i3="x"]')
    p.evaluate("oiAdd('bb')")
    assert p.evaluate("oiInst('bb').i.dev") == 2.5
    srv.server.shutdown()
    s2 = scene(tmp_path / "phone")
    srv, p = _open(s2, tmp_path / "phone", browser, 400, 860)
    url = p.url
    p.click(".indb")
    p.go_back()
    p.wait_for_function("!document.querySelector('.ilw')")
    p.click('.ilg[data-lk="ema20"] .lgn')
    p.click('.ilg[data-lk="ema20"] [data-i3="set"]')
    p.click('.sd [data-sx="ok"]')
    p.wait_for_function("!(history.state || {}).oii3")
    assert p.url == url and p.locator(".sd").count() == 0
    srv.server.shutdown()
