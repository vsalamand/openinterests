"""THE CHART STAYS, ITS LINES MOVE (Vincent's test, 2026-11-03: « à chaque fois le chart se recharge, alors qu'il n'y a
pas besoin, puisque c'est le même chart » — and « afficher un petit code qui dit stop loss ou target »): a preparation's
change moves the chart's lines and boxes on the same chart, never a new one; the lines say what they are; a market
entry shows the price now, live; on a computer the price is chosen in a centred window."""
from __future__ import annotations

import pytest
import re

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
