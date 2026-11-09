"""ONE ⓘ, ONE SHEET, ONE TOAST (Portfolio mandate §0ter.4, lot A): the ⓘ says its one line on a tap and closes on a
tap outside; a sheet is Markets' — at the bottom on a phone, a panel under its button on a desktop —, closed by its
scrim, a tap outside or Escape; the toast is the asset page's. Headless browser, real script and style."""
from __future__ import annotations

import re

import pytest

pytestmark = pytest.mark.render
SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}


def _page(pw, width, files):
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": width, "height": 800})

    def site(route):
        path = route.request.url[len(SITE):].split("?")[0]
        body = files.get(path or "index.html")
        route.fulfill(status=200 if body is not None else 404, body=body or "",
                      content_type=KINDS.get(path[path.rfind("."):], "text/html"))
    p.route(SITE + "**", site)
    p.route(re.compile(r"https://.*"), lambda q: q.abort())
    p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
    p.goto(SITE)
    return b, p


@pytest.mark.parametrize("width", [400, 1280])
def test_the_info_the_sheet_and_the_toast(width):
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    body = ('<div style="padding:40px">Size ' + ui.info("Sized for your profile") + '</div>'
            + '<p id="away" style="height:300px">x</p>'
            + ui.sheet("oiset", "Settings", '<div class="srow"><span>Network</span><b>Testnet</b></div>'))
    gear = '<button type="button" class="iconbtn" id="gear" data-sheet="oiset">⚙</button>'
    files = {"index.html": ui.shell("Portfolio", "Portfolio", body, network="Testnet", gear=gear), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _page(pw, width, files)
        p.click(".oii")
        assert p.locator(".oitip").inner_text() == "Sized for your profile"
        tip, i = p.locator(".oitip").bounding_box(), p.locator(".oii").bounding_box()
        assert tip["y"] >= i["y"] + i["height"] and tip["x"] >= 0 and tip["x"] + tip["width"] <= width
        p.click("#away")
        assert p.locator(".oitip").count() == 0
        p.click("#gear")
        pop = p.locator(".cpop")
        assert pop.locator(".ph3").inner_text() == "Settings" and "Testnet" in pop.inner_text()
        box = pop.bounding_box()
        if width < 900:                               # a bottom sheet over a scrim
            assert p.locator(".cpop.sheet").count() == 1 and abs(box["y"] + box["height"] - 800) <= 1
            p.mouse.click(width / 2, 100)             # the scrim
        else:                                         # a panel under the gear, inside the window
            g = p.locator("#gear").bounding_box()
            assert box["y"] >= g["y"] + g["height"] and box["x"] + box["width"] <= width - 8
            p.keyboard.press("Escape")
        assert p.locator(".cpop, .cscrim").count() == 0
        p.evaluate("oiUI.toast(true, 'Saved', '')")
        assert p.locator(".oitoast b").inner_text() == "Saved"
        b.close()
