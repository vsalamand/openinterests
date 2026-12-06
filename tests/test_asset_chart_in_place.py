"""THE CHART STAYS, ITS LINES MOVE (Vincent's test, 2026-11-03: « à chaque fois le chart se recharge, alors qu'il n'y a
pas besoin, puisque c'est le même chart » — and « afficher un petit code qui dit stop loss ou target »): a preparation's
change moves the chart's lines and boxes on the same chart, never a new one; the lines say what they are; a market
entry shows the price now, live; on a computer the price is chosen in a centred window."""
from __future__ import annotations

import pytest
import re
from decimal import Decimal as D

from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _candles(s):
    from decimal import Decimal as D
    from openinterests.market import chart
    from openinterests.market.chart import H4_MS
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


@pytest.mark.render
@pytest.mark.journey
def test_the_lines_say_stop_loss_and_target(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser, width=1280)
    p.wait_for_function("() => [...document.querySelectorAll('#oichart .oiheld')].length >= 3", timeout=5000)
    names = p.evaluate("[...document.querySelectorAll('#oichart .oiheld')].map(n => n.textContent)")
    assert {"Entry", "Stop loss", "Target"} <= set(names)
    srv.server.shutdown()


def test_a_market_quote_is_requoted_while_seen(tmp_path, sdk_types, browser):
    """Manual trade mandate §0octies (ratified 2026-11-05): a Market's figures are its quote's, of one instant; requoted
    every 10 s while seen, so that they stay with the price now (Vincent, 2026-11-03: never two prices). No Entry line
    (Vincent on the C2 page, 2026-11-05)."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 860}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.clock.install()
    views = []
    p.on("request", lambda r: views.append(r.url) if "/api/asset/view" in r.url else None)
    p.goto(srv.url())
    assert p.locator('#oiprep [data-row="entry"]').count() == 0
    assert p.inner_text('#oiprep .hr:has-text("RR") b') == "3.0"
    n = len(views)
    p.clock.run_for(10_500)
    p.wait_for_timeout(300)
    assert len(views) > n                                                    # requoted
    srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_on_a_computer_the_price_is_chosen_in_the_ticket_under_its_row(tmp_path, sdk_types, browser):
    """D2 (Vincent, 2026-11-07) as C6 of the asset page (mock-up 1796555864-7b22, GO of 2026-12-06): on a computer the
    price is typed in the trade column, in the ticket's flow under its row — the chart, its axis and the Fib drawn
    left in view, the rows under it pushed down, never covered; no title nor ×: Cancel."""
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser, width=1280)
    p.click('[data-menu="stop"]')
    p.click('.pm.full .plv')                                 # the levels, asked (2026-12-06)
    p.wait_for_selector(".pm.full")
    got = p.evaluate("""() => { const m = document.querySelector('.pm.full'), r = m.previousElementSibling;
      return {inl: m.classList.contains('inl'), inTicket: !!m.closest('#oiprep'), row: r && r.dataset.row,
              x: !!m.querySelector('.pmh .x') && getComputedStyle(m.querySelector('.pmh')).display !== 'none'}; }""")
    assert got == {"inl": True, "inTicket": True, "row": "stop", "x": False}, got
    box, col = p.locator(".pm.full").bounding_box(), p.locator(".dside").bounding_box()
    assert box["x"] >= col["x"] and box["x"] + box["width"] <= col["x"] + col["width"] + 1 and p.is_visible(".pm.full .pno")
    assert p.locator("#oichart").bounding_box()["x"] + p.locator("#oichart").bounding_box()["width"] <= box["x"] + 1
    #: THE ROWS UNDER IT PUSHED DOWN, NEVER COVERED
    under = p.evaluate("""() => { const m = document.querySelector('.pm.full'), n = m.nextElementSibling;
      return n ? n.getBoundingClientRect().top - m.getBoundingClientRect().bottom : null; }""")
    assert under is not None and under >= -1, under
    p.keyboard.press("Escape")
    p.wait_for_selector(".pm.full", state="detached")
    srv.server.shutdown()


def test_the_left_pane_s_menus_work_as_markets_and_the_asset_stays_marked(tmp_path, sdk_types, browser):
    """Vincent's test, 2026-11-03: « on ne peut pas renommer cette colonne … les filtres ne marchent pas »."""
    from openinterests.app import columns
    from tests.test_parcours_common import _kept_columns
    s = scene(tmp_path)
    #: THE CUSTOM OVERVIEW, with its first column also used in the asset pane.
    _kept_columns(s.root)
    srv, p = _open(s, tmp_path, browser, width=1280)
    first = p.evaluate("[...document.querySelectorAll('.lp .row')].map(r => r.dataset.coin)")
    assert p.locator(".lp .row.here").count() == 1 and p.locator(".lp .ctitle").bounding_box()["width"] > 100
    with p.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/api/markets/columns")) as saved:
        p.click('.lp [data-act="order"]')
    assert saved.value.ok and saved.value.json()["ok"]
    p.wait_for_function(f"() => document.querySelector('.lp .row').dataset.coin !== {first[0]!r}")
    assert columns.view_columns(columns.load(s.root))[0]["order"] == "lowest"
    assert p.locator(".lp .row.here").count() == 1 and p.locator('.lp [data-col]').count() == 1
    p.click('.lp [data-act="menu"]')
    p.wait_for_selector(".cpop .pmenu")
    assert p.locator(".cpop .pdel").count() == 0                      # one column here: never removed from it
    srv.server.shutdown()


def test_new_figures_of_a_market_are_its_new_quote_s(tmp_path, sdk_types, browser):
    """A Market's new figures after a press are its new quote's — and, as prepared, no Entry line: a Market buys at the
    price now, its fill the book's (Vincent on the C2 page, 2026-11-05: « on dit juste qu'on achète au prix actuel »)."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    srv, p = _open(s, tmp_path, browser)
    s.tn.book.marks["AVAX"] = D("10.6")
    s.tn.main.mids["AVAX"] = "10.6"
    p.tap('[data-go="place"]')
    p.wait_for_selector("#oiprep.conf")
    assert p.locator('#oiprep .hr:has-text("Entry")').count() == 0
    assert p.locator('#oiprep .hr.chg:has-text("Size")').count() == 1          # its new size, marked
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


@pytest.mark.render
@pytest.mark.journey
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


@pytest.mark.render
@pytest.mark.journey
def test_a_late_answer_never_fills_another_menu(tmp_path, sdk_types, browser):
    """Review of aae5a2a4: Stop opened, then Target before Stop's proposed prices came — Stop's levels filled Target's
    menu and their choice was sent as the Target. Since 2026-11-06 the windows share the page's opening read (Vincent:
    « les charger pendant l'ouverture de la page »): Stop opened then closed, Target opened before that read came —
    Target shows the Target's levels when it comes, never the Stop's, and no window asks again."""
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
    held.wait(p, 1)                                                     # the page's own read at its opening, held
    p.click('[data-menu="stop"]')
    p.click('.pm.full .plv')                                 # the levels, asked (2026-12-06)
    p.click(".pm.full .pno")
    p.click('[data-menu="target"]')
    p.click(".pm.full .plv")                                            # the proposed levels, asked (2026-12-06)
    p.wait_for_timeout(400)
    assert held.seen == 1 and p.locator(".pm.full [data-pr]").count() == 0
    held.answer(0, body("9.40", "13.20"))
    p.wait_for_selector('.pm.full [data-pr="13.20"]')
    assert p.locator('.pm.full [data-pr="9.40"]').count() == 0
    p.click('.pm.full [data-pr="13.20"]')
    p.click(".pm.full .pgo")                                            # taken in the field, then Confirm (R5, R10)
    p.wait_for_selector('[data-menu="target"][data-v="13.2"]')
    from openinterests.orders import manual
    assert manual.draft(s.root, "AVAX")["target"] in ("13.2", "13.20") and manual.draft(s.root, "AVAX")["stop"] == "10"
    srv.server.shutdown()
