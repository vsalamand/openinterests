"""THE WAY BACK STAYS IN REACH (Vincent, 2026-10-19: « la nav du haut n'était pas sticky, donc quand je scroll, si je veux
revenir en arrière, je dois remonter tout en haut pour voir le bouton back »). On a trade page, the top bar and the back
button stay on screen while one scrolls — on a phone the back button sits at the bar's left, on its line (Vincent,
2026-10-20); on a desktop the bar's tabs are the way back, the button stays put (held, it would lie over the chart) —;
scrolled back, nothing has moved. Headless browser, real page on the double."""
from __future__ import annotations

import json
import re

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = pytest.mark.render
SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}


@pytest.mark.parametrize("width", [400, 1280])
def test_after_scrolling_the_way_back_and_the_menu_are_still_on_screen(width, tmp_path, sdk_types):
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    r = s.recs["other"]
    s.propose()
    files = {**s.site(), **ui.assets()}
    key = ui.file_of(ui.trade_href(r["instrument"], int(s.proposal(r["id"])["intention_id"].split("-")[2])))
    d = s.desk()

    def site(route):
        path = route.request.url[len(SITE):].split("?")[0]
        if path.startswith("api/state"):
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(d.state(r["id"])))
        body = files.get(path + "index.html" if path.endswith("/") else path)
        route.fulfill(status=200 if body is not None else 404, body=body or "",
                      content_type=KINDS.get(path[path.rfind("."):], "text/html"))
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": width, "height": 420})
        p.route(SITE + "**", site)
        p.route(re.compile(r"https://.*"), lambda q: q.abort())
        p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
        p.goto(SITE + key[:-len("index.html")])
        p.wait_for_selector("#oidecide button")
        box = lambda sel: p.locator(sel).first.bounding_box()     # noqa: E731
        rest = box(".backbtn")
        if width < 900:                     # Vincent, 2026-10-20: on the phone the way back is on the top line
            menu = box(".acctm summary")
            mid = lambda b: b["y"] + b["height"] / 2                    # noqa: E731
            assert rest["y"] < 30 and abs(mid(rest) - mid(menu)) <= 3, (rest, menu)
            assert rest["y"] + rest["height"] <= box(".dh")["y"]                 # the title below it, not under it
        assert p.evaluate("document.documentElement.scrollHeight") > 820          # a page that scrolls
        p.mouse.wheel(0, 2000)
        p.wait_for_timeout(300)
        assert p.evaluate("window.scrollY") > 400
        way = box(".backbtn" if width < 900 else 'nav.desk a[href="index.html"]')
        menu = box(".acctm summary")
        assert 0 <= way["y"] <= 80 and 0 <= menu["y"] <= 40, (way, menu)
        #: clickable: the element at its centre is it (nothing laid over it)
        hit = p.evaluate("([x, y]) => !!document.elementFromPoint(x, y).closest('.backbtn, nav.desk a')",
                         [way["x"] + way["width"] / 2, way["y"] + way["height"] / 2])
        assert hit
        p.mouse.wheel(0, -5000)
        p.wait_for_timeout(300)
        assert box(".backbtn") == rest                                          # at rest, where it was
        b.close()
