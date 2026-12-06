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


@pytest.mark.parametrize("width,height", ((1280, 800), (1440, 900)))
def test_an_asset_s_page_never_scrolls_on_a_desktop_each_panel_scrolls_in_itself(tmp_path, sdk_types, browser,
                                                                                 width, height):
    """Criterion 1: the document the window's height; the wheel on the list moves its own `scrollTop`, never the page."""
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, width, height)
    assert p.evaluate("document.documentElement.scrollHeight") == height
    #: THE LIST TALLER THAN ITS PANEL (the scene's capture holds two markets): rows added, as Markets' fifty
    p.evaluate("(() => { const b = document.querySelector('.lp'); for (let i = 0; i < 60; i++) {"
               " const d = document.createElement('div'); d.style.height = '48px'; d.textContent = 'row ' + i;"
               " b.appendChild(d); } })()")
    box = p.evaluate("(() => { const r = document.querySelector('.lp').getBoundingClientRect();"
                     " return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    p.mouse.move(*box)
    p.mouse.wheel(0, 600)
    p.wait_for_timeout(300)
    assert p.evaluate("document.querySelector('.lp').scrollTop") > 0 and p.evaluate("window.scrollY") == 0
    assert p.evaluate("document.documentElement.scrollHeight") == height
    #: EVERY PANEL IN THE WINDOW: the chart the height left (never under 280 px), the tabs and the ticket's panel
    got = p.evaluate("""(() => { const r = s => document.querySelector(s).getBoundingClientRect();
      return {chart: r('#oichart').height, pos: [r('.dpos').top, r('.dpos').bottom], side: r('.dside').bottom,
              top: r('.top').bottom}; })()""")
    assert got["chart"] >= 280 and got["pos"][1] <= height and got["side"] <= height
    #: THE POSITIONS PANEL 30 % OF THE WINDOW, 190 TO 250 PX (mock-up 1796555864-7b22, GO of 2026-12-06: the short desktop
    #: keeps its chart readable)
    assert got["pos"][1] - got["pos"][0] == max(190, min(250, int(height * 0.3)))
    srv.server.shutdown()


def test_a_window_under_680_px_high_scrolls_as_before(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, 1280, 640)
    assert p.evaluate("document.documentElement.scrollHeight") > 640
    srv.server.shutdown()


def test_the_top_bar_stays_on_a_phone(tmp_path, sdk_types, browser):
    """Criterion 2: at 400 × 800, after `scrollTo(0, 500)`, the top bar's top is 0 (before: −500)."""
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, 400, 800)
    assert p.evaluate("document.documentElement.scrollHeight") > 1300
    p.evaluate("window.scrollTo(0, 500)")
    p.wait_for_timeout(200)
    assert p.evaluate("window.scrollY") == 500
    assert p.evaluate("document.querySelector('.top').getBoundingClientRect().top") == 0
    srv.server.shutdown()


@pytest.mark.parametrize("width,height", ((1280, 800), (400, 800)))
def test_the_positions_tab_is_first_and_open_while_a_position_is_held(tmp_path, sdk_types, browser, width, height):
    """Criterion 3 and the inventory (§4.6): Positions · Orders · History · Data; open on a position, in the first
    screen at 1 280 × 800 without scrolling; shown on a phone (it was hidden there)."""
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    srv, p = _open(s, tmp_path, browser, width, height)
    assert p.evaluate("[...document.querySelectorAll('.btabs [data-tab]')].map(b => b.dataset.tab)") == [
        "Positions", "Orders", "History", "Data"]
    assert p.get_attribute('.btabs [data-tab="Positions"]', "class") == "on"
    assert p.is_visible(f'.bpanel[data-panel="Positions"] {".ptab" if width >= 900 else ".ptabm"}')
    if width >= 900:
        bottom = p.evaluate("document.querySelector('.bpanel[data-panel=\"Positions\"]').getBoundingClientRect().top")
        assert bottom < height
    srv.server.shutdown()


@pytest.mark.parametrize("width,height", ((900, 800), (1000, 800), (1280, 800), (1440, 900)))
def test_a_toast_covers_neither_place_order_nor_the_tabs(tmp_path, sdk_types, browser, width, height):
    """Criterion 8: on the terminal, the toast at the top of the chart — never over the ticket's button nor a line of
    the tabs (the gestures of lot 3)."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "market", "stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser, width, height)
    p.evaluate("window.oiUI.toast(true, 'Order placed', '')")
    covered = p.evaluate("""(() => { const t = document.querySelector('.oitoast').getBoundingClientRect();
      return [...document.querySelectorAll('#oiprep .go, .dpos, .dside button, .dside .idea')].filter(b => {
        const r = b.getBoundingClientRect(); return r.width && r.height && r.left < t.right && r.right > t.left
          && r.top < t.bottom && r.bottom > t.top; }).map(b => b.className || b.textContent); })()""")
    assert covered == []
    srv.server.shutdown()


def test_the_emas_are_the_product_s_own_on_the_candles_drawn_and_the_choice_is_kept(tmp_path, sdk_types, browser):
    """Criterion 10: each value drawn = `strategy_ema.ema` of the same closes (TradingView's `ta.ema`, seeded by the
    simple mean); EMA 20 and 50 drawn until a choice; « Indicators » checks EMA 200, kept on reload; none drawn on
    fewer candles than its period."""
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, 1280, 800)
    drawn = """(() => { const c = document.getElementById('oichart').oiChart;
      const out = {}; Object.keys(c.oiIndN || {}).forEach(k => { out[k] = c.oiIndN[k].data().map(x => [x.time, x.value]); });
      out.closes = c.oiSeries.data().map(x => [x.time, x.close]); return out; })()"""
    got = p.evaluate(drawn)
    assert sorted(got) == ["20", "50", "closes"]
    closes = [D(str(c)) for _t, c in got["closes"]]
    times = [t for t, _c in got["closes"]]
    for n in (20, 50):
        want = ema(closes, n)
        assert [t for t, _v in got[str(n)]] == times[n - 1:]
        assert all(abs(D(str(v)) - w) <= abs(w) * D("1e-9") for (_t, v), w in zip(got[str(n)], want))
    legend = p.inner_text("#oiindl")
    assert legend.startswith("EMA 20 $") and "EMA 50 $" in legend and "EMA 200" not in legend
    #: EMA 200 CHECKED UNDER « INDICATORS »: drawn, kept on reload
    p.click(".indb")
    p.click('.cpop [data-ema="200"]')
    assert p.get_attribute('.cpop [data-ema="200"]', "aria-pressed") == "true"
    got = p.evaluate(drawn)
    want = ema(closes, 200)
    assert len(got["200"]) == len(want) and abs(D(str(got["200"][-1][1])) - want[-1]) <= abs(want[-1]) * D("1e-9")
    p.reload()
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.wait_for_function("() => document.getElementById('oichart').oiChart && "
                        "Object.keys(document.getElementById('oichart').oiChart.oiIndN || {}).length === 3")
    #: EMA 20 UNCHECKED: gone
    p.click(".indb")
    p.click('.cpop [data-ema="20"]')
    assert sorted(p.evaluate(drawn)) == ["200", "50", "closes"]
    srv.server.shutdown()


def test_an_ema_longer_than_the_candles_is_not_drawn(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, 1280, 800, storage="[20, 50, 200]")
    p.evaluate("(() => { const c = document.getElementById('oichart').oiChart;"
               " c.oiSeries.setData(c.oiSeries.data().slice(-120)); window.oiIndData(c); })()")
    lens = p.evaluate("(() => { const c = document.getElementById('oichart').oiChart; const o = {};"
                      " Object.keys(c.oiIndN).forEach(k => { o[k] = c.oiIndN[k].data().length; }); return o; })()")
    assert lens == {"20": 101, "50": 71, "200": 0} and "EMA 200" not in p.inner_text("#oiindl")
    srv.server.shutdown()


@pytest.mark.retired
@pytest.mark.journey
def test_opened_from_ideas_the_list_on_the_left_the_card_above_the_ticket_its_lines_on_the_chart(tmp_path, sdk_types,
                                                                                                browser):
    """Criterion 14 (parity, §4.6): opened from Ideas, the terminal keeps the list of ideas on the left (its mode), the
    open card and « Copy trade » above the ticket in the right panel, the idea's levels on the chart — in one screen."""
    from tests.test_asset_idea_list import _desk_scene
    s, _short = _desk_scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, 1280, 800, path="/asset/avax/?from=ideas&idea=avax-long")
    assert p.is_visible(".lp a.irow.here[data-idea='avax-long']")
    assert p.evaluate("document.documentElement.scrollHeight") == 800
    #: THE CARD, THEN THE TICKET, IN THE RIGHT PANEL
    assert p.evaluate("""(() => { const c = document.querySelector('.dside .idea:not(.shut)'),
      t = document.querySelector('.dside #oiprep'); return !!c && !!t
        && (c.compareDocumentPosition(t) & Node.DOCUMENT_POSITION_FOLLOWING) > 0; })()""")
    assert p.is_visible(".dside [data-use]")
    names = p.evaluate("(window.oiPlanP && window.oiPlanP.held || document.getElementById('oichart').oiChart.oiP.held"
                       " || []).map(l => l.name || l.title)")
    assert {"Idea stop", "Idea target"} <= set(names), names
    srv.server.shutdown()
