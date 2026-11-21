"""THE BOTTOM BAR HIDES WHAT SCROLLS UNDER IT (Vincent, 2026-11-21, on his phone: « quand je scrolle vers le bas sur
mobile, on voit l'écran sous la barre de navigation du bas, alors que la barre […] devrait être sticky »). Safari on
iOS 26 moves a `position:fixed; bottom:0` element while its address bar shrinks on scroll, leaving a strip under the
bar where the page shows (developer.apple.com/forums/thread/800798, bugs.webkit.org/show_bug.cgi?id=297779). The bar's
background reaches below its own box, so that strip is the bar's colour. Here Safari's move is played by lifting the bar
by `LIFT` px on each served page that has it, scrolled to its middle: every point of the strip under it is the bar's."""
from __future__ import annotations

from pathlib import Path

import pytest

from openinterests.app import ui
from tests.test_asset_page import browser  # noqa: F401

pytestmark = pytest.mark.render
ROOT = Path(__file__).resolve().parent / "fixtures"
SITE = "http://oi.test/"
PAGES = ("momentum/web/screener.html", "momentum/web/journal.html", "momentum/web/positions.html",
         "manual/web/asset-position.html", "ideas/web/library-list.html")
#: SAFARI'S MOVE, AT MOST: its address bar's height between full and minimised
LIFT = 48
STRIP = """(lift) => { const nav = document.querySelector('nav.tabs');
  nav.style.transform = 'translateY(-' + lift + 'px)'; const r = nav.getBoundingClientRect(), bad = [];
  for (let y = r.bottom + 1; y < innerHeight; y += 6) for (let x = 4; x < innerWidth; x += 48) {
    const e = document.elementFromPoint(x, y); if (e && !nav.contains(e)) bad.push(x + ',' + Math.round(y) + ' ' + e.tagName + '.' + e.className); }
  nav.style.transform = ''; return bad; }"""


@pytest.mark.parametrize("ref", PAGES)
def test_the_strip_under_a_lifted_bar_is_the_bar_s(browser, ref):  # noqa: F811
    css = ui.assets()[ui.STYLE_FILE]
    html = (ROOT / ref).read_text()
    p = browser.new_page(viewport={"width": 400, "height": 800}, is_mobile=True, has_touch=True)
    p.route("**/*", lambda r: r.fulfill(body=css, content_type="text/css") if r.request.url.endswith(".css")
            else r.fulfill(body=html, content_type="text/html") if r.request.url == SITE else r.abort())
    p.goto(SITE)
    p.evaluate("window.scrollTo(0, document.documentElement.scrollHeight / 2)")
    assert p.evaluate("getComputedStyle(document.querySelector('nav.tabs')).display") != "none"
    assert p.evaluate(STRIP, LIFT) == []
    p.close()
