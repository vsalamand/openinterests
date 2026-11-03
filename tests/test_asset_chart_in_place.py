"""THE CHART STAYS, ITS LINES MOVE (Vincent's test, 2026-11-03: « à chaque fois le chart se recharge, alors qu'il n'y a
pas besoin, puisque c'est le même chart » — and « afficher un petit code qui dit stop loss ou target »): a preparation's
change moves the chart's lines and boxes on the same chart, never a new one; the lines say what they are; a market
entry shows the price now, live; on a computer the price is chosen in a centred window."""
from __future__ import annotations

import re

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _candles(s):
    from decimal import Decimal as D
    from openinterests.research.momentum_breakout import chart
    from openinterests.research.momentum_breakout.chart import H4_MS
    t = s.now_ms() // H4_MS * H4_MS
    rows = [{"t": t - (40 - i) * H4_MS, "o": D("10") + D(i) / 100, "h": D("10.6") + D(i) / 100,
             "l": D("9.8") + D(i) / 100, "c": D("10.1") + D(i) / 100, "v": D(1000 + i)} for i in range(40)]
    chart.save_candles(s.root, {"AVAX": rows}, close_ms=t)


def _open(s, tmp_path, browser, width=400):
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 860}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.evaluate("window.oiChartAtOpen = window.oiCharts[window.oiCharts.length - 1]")
    return srv, p


def test_a_change_moves_the_lines_on_the_same_chart(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser)
    for sel in ('[data-set="direction"][data-v="short"]', '[data-set="direction"][data-v="long"]',
                '[data-set="kind"][data-v="limit"]', '[data-set="kind"][data-v="market"]'):
        p.tap(sel)
        p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "9.9")
    p.tap(".pm.full .pgo")
    p.wait_for_selector('[data-menu="stop"][data-v="9.9"]')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    assert p.evaluate("window.oiCharts[window.oiCharts.length - 1] === window.oiChartAtOpen")   # never redrawn
    assert p.evaluate("Object.keys(window.oiChartAtOpen.oiHeld)").count("Stop") == 1
    assert abs(p.evaluate("window.oiChartAtOpen.oiHeld.Stop.options().price") - 9.9) < 1e-9
    srv.server.shutdown()


def test_the_lines_say_stop_loss_and_target(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser, width=1280)
    p.wait_for_function("() => [...document.querySelectorAll('#oichart .oiheld')].length >= 3", timeout=5000)
    names = p.evaluate("[...document.querySelectorAll('#oichart .oiheld')].map(n => n.textContent)")
    assert {"Entry", "Stop loss", "Target"} <= set(names)
    srv.server.shutdown()


def test_a_market_entry_is_the_price_now_live(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 860}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    #: THE NETWORK'S LIVE PRICES, OURS: one tick, 9.8765, apart from the price the server reads
    socks = []
    def live(ws):
        socks.append(ws)
        ws.on_message(lambda m: None)
    p.route_web_socket(re.compile(r".*"), live)
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.wait_for_function("() => document.readyState === 'complete'")
    for ws in socks:
        ws.send('{"channel":"allMids","data":{"mids":{"AVAX":"9.8765"}}}')
    p.wait_for_function("() => document.querySelector('.kst [data-px]').textContent === '$9.8765'")
    entry = p.inner_text('#oiprep [data-row="entry"] b')
    assert "≤" not in entry and "≥" not in entry and entry.startswith("$")
    assert p.locator('#oiprep [data-row="entry"] [data-px]').count() == 1         # the page's live price
    #: THE PANEL DRAWN AGAIN READS THE LAST LIVE PRICE AT ONCE: the header and the Entry never two prices
    assert p.inner_text('#oiprep [data-row="entry"] [data-px]') == "$9.8765"
    p.tap('[data-set="direction"][data-v="short"]')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    assert p.inner_text('#oiprep [data-row="entry"] [data-px]') == "$9.8765"     # drawn again, the live price kept
    srv.server.shutdown()


def test_on_a_computer_the_price_is_chosen_in_a_centred_window(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, width=1280)
    p.click('[data-menu="stop"]')
    p.wait_for_selector(".pm.full")
    box = p.locator(".pm.full").bounding_box()
    assert abs((box["x"] + box["width"] / 2) - 640) < 4 and box["width"] < 700 and p.is_visible(".pm.full .x")
    p.keyboard.press("Escape")
    p.wait_for_selector(".pm.full", state="detached")
    srv.server.shutdown()


def test_the_left_pane_s_menus_work_as_markets_and_the_asset_stays_marked(tmp_path, sdk_types, browser):
    """Vincent's test, 2026-11-03: « on ne peut pas renommer cette colonne … les filtres ne marchent pas »."""
    from openinterests.research.momentum_breakout import columns
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, width=1280)
    first = p.evaluate("[...document.querySelectorAll('.lp .row')].map(r => r.dataset.coin)")
    assert p.locator(".lp .row.here").count() == 1 and p.locator(".lp .ctitle").bounding_box()["width"] > 100
    p.click('.lp [data-act="order"]')
    p.wait_for_function(f"() => document.querySelector('.lp .row').dataset.coin !== {first[0]!r}")
    assert columns.load(s.root)["columns"][0]["order"] == "lowest"
    assert p.locator(".lp .row.here").count() == 1 and p.locator('.lp [data-col]').count() == 1
    p.click('.lp [data-act="menu"]')
    p.wait_for_selector(".cpop .pmenu")
    assert p.locator(".cpop .pdel").count() == 0                      # one column here: never removed from it
    srv.server.shutdown()
