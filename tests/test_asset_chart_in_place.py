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


def test_a_market_order_is_confirmed_at_the_price_now_live(tmp_path, sdk_types, browser):
    """Independent review of df7f6d4b: the « ≥ » bound came back at Review order."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser)
    p.tap('[data-go="approve"]')
    p.wait_for_selector("#oiprep.conf")
    entry = p.locator('#oiprep .hr:has-text("Entry")')
    assert entry.locator("[data-px]").count() == 1 and "≥" not in entry.inner_text() and "≤" not in entry.inner_text()
    srv.server.shutdown()


def test_the_candles_go_on_on_the_same_chart(tmp_path, sdk_types, browser):
    """Independent review of df7f6d4b: the chart no longer drawn again each minute, its candles must still go on — a
    tick of a new period opens its candle; the minute's read brings the candles since the last one, on the same chart."""
    import json
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    now = s.now_ms()
    later = []
    def info(route):
        body = json.loads(route.request.post_data or "{}")
        if body.get("type") == "candleSnapshot" and later:
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(later))
        return route.abort()
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(re.compile(r"^https://api\.hyperliquid(-testnet)?\.xyz/info$"), info)
    p.clock.install(time=now / 1000)
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.evaluate("window.oiChartAtOpen = document.getElementById('oichart').oiChart")
    t_last = p.evaluate("(() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 1].time; })()")
    p.clock.set_system_time((t_last + 4 * 3600 + 60))
    #: THE CHART'S OWN NETWORK'S TICK (Testnet's candles unread here, the chart is Mainnet's)
    for net in ("main", "test"):
        p.evaluate(f"document.dispatchEvent(new CustomEvent('oi-mid', {{detail: {{net: {net!r}, mids: {{AVAX: '10.9'}}}}}}))")
    got = p.evaluate("(() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 1]; })()")
    assert got["time"] == t_last + 4 * 3600 and got["open"] == got["close"] == 10.9
    t2 = (t_last + 4 * 3600) * 1000
    later.append({"t": t2, "T": t2 + 14_399_999, "o": "10.9", "h": "11.4", "l": "10.8", "c": "11.2", "v": "5",
                  "i": "4h", "s": "AVAX", "n": 3})
    p.evaluate("document.getElementById('oichart').oiFresh()")
    p.wait_for_function("() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 1].close === 11.2; }")
    assert p.evaluate("document.getElementById('oichart').oiChart === window.oiChartAtOpen")
    srv.server.shutdown()


def test_a_line_s_name_is_never_over_the_legend(tmp_path, sdk_types, browser):
    """Independent review of df7f6d4b: on a phone, « Target » sat over the OHLC legend."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12.45"})
    srv, p = _open(s, tmp_path, browser)
    p.wait_for_function("() => [...document.querySelectorAll('#oichart .oiheld')].some(n => !n.hidden)", timeout=5000)
    p.wait_for_timeout(500)
    legend = p.locator("#oichart .ohlc").bounding_box()
    for n in p.locator("#oichart .oiheld:not([hidden])").all():
        assert n.bounding_box()["y"] >= legend["y"] + legend["height"]
    srv.server.shutdown()


def test_the_candle_just_closed_takes_its_final_values(tmp_path, sdk_types, browser):
    """Review of 7e47e538: once a live tick opened the new candle, the minute's read began at it — the candle just
    closed kept its provisional values. It is read again: its final values, volume with them, on the same chart, the
    unit and the zoom kept."""
    import json
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    later = []
    def info(route):
        body = json.loads(route.request.post_data or "{}")
        if body.get("type") == "candleSnapshot" and later:
            start = body["req"]["startTime"]
            return route.fulfill(status=200, content_type="application/json",
                                 body=json.dumps([k for k in later if k["t"] >= start]))
        return route.abort()
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(re.compile(r"^https://api\.hyperliquid(-testnet)?\.xyz/info$"), info)
    p.clock.install(time=s.now_ms() / 1000)
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.evaluate("window.oiChartAtOpen = document.getElementById('oichart').oiChart")
    t_last = p.evaluate("(() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 1].time; })()")
    p.evaluate("window.oiChartAtOpen.timeScale().setVisibleLogicalRange({from: 10, to: 38})")
    p.wait_for_function("() => Math.round(window.oiChartAtOpen.timeScale().getVisibleLogicalRange().to) === 38")
    zoom = p.evaluate("window.oiChartAtOpen.timeScale().getVisibleLogicalRange()")
    p.clock.set_system_time(t_last + 4 * 3600 + 60)
    for net in ("main", "test"):
        p.evaluate(f"document.dispatchEvent(new CustomEvent('oi-mid', {{detail: {{net: {net!r}, mids: {{AVAX: '10.9'}}}}}}))")
    t1, t2 = t_last * 1000, (t_last + 4 * 3600) * 1000
    later.extend([{"t": t1, "T": t2 - 1, "o": "10.39", "h": "11.6", "l": "10.1", "c": "10.75", "v": "9", "i": "4h", "s": "AVAX", "n": 9},
                  {"t": t2, "T": t2 + 14_399_999, "o": "10.75", "h": "10.95", "l": "10.7", "c": "10.9", "v": "1", "i": "4h", "s": "AVAX", "n": 1}])
    p.evaluate("document.getElementById('oichart').oiFresh()")
    p.wait_for_function("() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 2].close === 10.75; }")
    closed = p.evaluate("(() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 2]; })()")
    assert closed["time"] == t_last and (closed["high"], closed["low"]) == (11.6, 10.1)
    vols = p.evaluate("Object.fromEntries(window.oiChartAtOpen.oiVol.data().map(x => [x.time, x.value]))")
    #: BOTH VOLUMES (review of aae5a2a4): the candle just closed's final one, and the new candle's, inserted
    assert vols[str(t_last)] == 9 and vols[str(t_last + 4 * 3600)] == 1
    #: THE NEXT PERIOD AGAIN: a tick opens it, the read gives both candles' final prices and volumes
    t3 = (t_last + 8 * 3600) * 1000
    p.clock.set_system_time(t_last + 8 * 3600 + 60)
    for net in ("main", "test"):
        p.evaluate(f"document.dispatchEvent(new CustomEvent('oi-mid', {{detail: {{net: {net!r}, mids: {{AVAX: '11.0'}}}}}}))")
    later[1] = dict(later[1], h="11.1", c="11.05", v="7")
    later.append({"t": t3, "T": t3 + 14_399_999, "o": "11.05", "h": "11.1", "l": "11.0", "c": "11.0", "v": "2",
                  "i": "4h", "s": "AVAX", "n": 1})
    p.evaluate("document.getElementById('oichart').oiFresh()")
    p.wait_for_function("() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 2].close === 11.05; }")
    vols = p.evaluate("Object.fromEntries(window.oiChartAtOpen.oiVol.data().map(x => [x.time, x.value]))")
    assert vols[str(t_last + 4 * 3600)] == 7 and vols[str(t_last + 8 * 3600)] == 2
    last = p.evaluate("(() => { const d = window.oiChartAtOpen.oiSeries.data(); return d[d.length - 1]; })()")
    assert last["time"] == t_last + 8 * 3600 and last["close"] == 11.0
    assert p.evaluate("document.getElementById('oichart').oiChart === window.oiChartAtOpen")
    assert p.evaluate("window.oiChartAtOpen.timeScale().getVisibleLogicalRange()") == zoom
    assert p.inner_text("#oitf button.on") == "4h"
    srv.server.shutdown()


def test_a_late_answer_never_fills_another_menu(tmp_path, sdk_types, browser):
    """Review of aae5a2a4: Stop opened, then Target before Stop's proposed prices came — Stop's levels filled Target's
    menu and their choice was sent as the Target. An answer fills the menu that asked it, never another, even the same
    price's menu opened again."""
    import json
    from tests.inplace_harness import Held
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    def opt(name, price):
        return {"name": name, "price": price, "words": f"{name} {price}", "unit": "4h", "close_ms": 0}
    def body(stop, target):
        return json.dumps({"entry": [], "stop": [opt("Swing low", stop)], "target": [opt("Prior high", target)],
                           "unknown": {}, "unit": "4h", "chosen": {}})
    srv = Served(s, tmp_path, assisted=lambda b: json.loads(body("9.50", "13.00")))
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    held = Held(p, re.compile(r".*/api/strategies/assisted$"), count=None)
    p.goto(srv.url())
    held.wait(p, 1)
    held.release(0)                                                     # the page's own read at its opening
    p.click('[data-menu="stop"]')
    held.wait(p, 2)
    p.click(".pm.full .x")
    p.click('[data-menu="target"]')
    held.wait(p, 3)
    held.answer(1, body("9.50", "13.00"))                               # Stop's answer, late
    p.wait_for_timeout(400)
    assert p.locator(".pm.full [data-pr]").count() == 0                 # Target's menu still waits for its own
    held.answer(2, body("9.40", "13.20"))
    p.wait_for_selector('.pm.full [data-pr="13.20"]')
    assert p.locator('.pm.full [data-pr="9.40"]').count() == 0 and p.locator('.pm.full [data-pr="9.50"]').count() == 0
    p.click('.pm.full [data-pr="13.20"]')
    p.wait_for_selector('[data-menu="target"][data-v="13.2"]')
    from openinterests.research import manual
    assert manual.draft(s.root, "AVAX")["target"] in ("13.2", "13.20") and manual.draft(s.root, "AVAX")["stop"] == "10"
    #: CLOSED AND OPENED AGAIN: the first opening's answer never fills the second
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    p.click('[data-menu="stop"]')
    held.wait(p, 4)
    p.click(".pm.full .x")
    p.click('[data-menu="stop"]')
    held.wait(p, 5)
    held.answer(3, body("9.11", "13.00"))
    p.wait_for_timeout(400)
    assert p.locator('.pm.full [data-pr]').count() == 0
    held.answer(4, body("9.22", "13.00"))
    p.wait_for_selector('.pm.full [data-pr="9.22"]')
    assert p.locator('.pm.full [data-pr="9.11"]').count() == 0
    srv.server.shutdown()
