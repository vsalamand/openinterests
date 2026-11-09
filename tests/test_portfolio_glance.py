"""POSITIONS AT A GLANCE (Portfolio mandate §7.1, lot A): from the phone's bottom bar, the account's value, its curve,
« 24h » and the first position on screen without scrolling at 400 px — the pill « New orders paused » shown, long
figures; on a desktop nothing overflows. Headless browser, the real stylesheet and script."""
from __future__ import annotations

import re

import pytest

from openinterests.research.momentum_breakout import portfolio_page as pf, trades, ui
from tests.test_portfolio_header import NOW, answer
from tests.test_swing_positions import ADDRESS, hyperliquid, long_position

pytestmark = pytest.mark.render
SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}


@pytest.mark.parametrize("width", [400, 1280])
def test_the_value_its_curve_its_24h_and_the_first_position_without_scrolling(tmp_path, width):
    from playwright.sync_api import sync_playwright
    from decimal import Decimal as D
    held = [long_position("BTC", "100000", "0.003"), long_position("ETH", "3400", "0.0529")]
    b = trades.book(tmp_path, ADDRESS, coins=["BTC", "ETH"], now_ms=NOW, post=hyperliquid(
        {"usable": "54.04", "positions": {"BTC": ("0.003", "100000"), "ETH": ("0.0529", "3400")},
         "stops": {"BTC": ("97000", "0.003")}}, {"usable": "908176.08", "positions": {}, "stops": {}}))
    head = pf.header(answer(["960.0", "961.5", "908230.12"], day_pnl="-12345.67"), None, now_ms=NOW)
    body = trades.positions_body(held, marks={"BTC": D("101240"), "ETH": D("3385")}, capture=None, book=b)
    files = {"portfolio/index.html": pf.page("Positions", body, head=head, gear=pf.GEAR_BUTTON), **ui.assets()}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        p = br.new_page(viewport={"width": width, "height": 800})

        def site(route):
            path = route.request.url[len(SITE):].split("?")[0]
            got = files.get(path + "index.html" if path.endswith("/") or not path else path)
            route.fulfill(status=200 if got is not None else 404, body=got or "",
                          content_type=KINDS.get(path[path.rfind("."):], "text/html"))
        p.route(SITE + "**", site)
        p.route(re.compile(r"https://.*"), lambda q: q.abort())
        p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
        p.goto(SITE + "portfolio/")
        seen = lambda sel: p.locator(sel).first.bounding_box()                       # noqa: E731
        bottom = 800 - (seen("nav.tabs")["height"] if width < 900 else 0)
        for sel in (".pbal", ".spark", ".p24", ".ppill", 'a.row[data-coin="BTC"]'):
            box = seen(sel)
            assert box and box["y"] >= 0 and box["y"] + box["height"] <= bottom, (sel, box)
        assert p.evaluate("document.documentElement.scrollWidth") == width               # nothing overflows
        assert p.locator(".pbal").inner_text() == "$908,230.12" and "−$12,345.67" in p.locator(".p24").inner_text()
        br.close()
