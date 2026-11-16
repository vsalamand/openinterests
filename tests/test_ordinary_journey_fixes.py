"""THE ORDINARY JOURNEY FIXES OF THE OVERALL REVIEW (openinterests-reviews/52, authorized by Vincent on 2026-11-10):
Set my risk ends where it was opened from — the asset and its preparation, Risk, else Portfolio —; an asset's page
lights the tab it was opened from; Search keeps each market's price and volume on a desktop; a sheet is a modal dialog
for the keyboard — focus inside when it opens, back on its button when it shuts. Headless browser, real script and
style; the asset's own link checked on the desk's scene."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.account_scene import mine

SITE = "http://oi.test/"
KINDS = {".js": "application/javascript", ".css": "text/css"}
ADDR = "0x2e50a1b2c3d4e5f60718293a4b5c6d7e8f906ba7"


def _site(pw, width, files):
    """A browser on `files` by path (a directory serves its index.html); a POST answers {"ok": true}."""
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": width, "height": 800})

    def route(r):
        path = r.request.url[len(SITE):].split("?")[0]
        if r.request.method == "POST":
            return r.fulfill(status=200, body='{"ok": true}', content_type="application/json")
        body = files.get(path or "index.html", files.get(path.rstrip("/") + "/index.html" if path else ""))
        r.fulfill(status=200 if body is not None else 404, body=body or "",
                  content_type=KINDS.get(path[path.rfind("."):], "text/html"))
    p.route(SITE + "**", route)
    p.route(re.compile(r"https?://(?!oi\.test/).*"), lambda q: q.abort())
    p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
    return b, p


def test_the_trade_block_opens_set_my_risk_with_its_way_back(tmp_path, sdk_types):
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    (mine(s.root) / "profile.json").unlink()
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    #: AND IT CARRIES THE PAGE AS IT WAS, ITS IDEA TOO, WHEN FOLLOWED (`data-back`; tests/test_detour_returns_to_the_idea.py)
    assert ('<a class="srk" data-back href="/portfolio/risk/set/?from=/asset/avax/">Set my risk</a>'
            in s.desk.asset_page("avax", "0"))


def _set_page():
    from openinterests.research.momentum_breakout import profile_page, ui
    with ui.account(ADDR, 2):
        return profile_page.set_page(alloc=D("500"), dd=None, risk={"mode": "pct", "value": "1"}, account=D("964.96"))


@pytest.mark.render
@pytest.mark.parametrize("given, lands", [("/asset/avax/", "asset/avax/"), ("/portfolio/risk/", "portfolio/risk/"),
                                          #: THE ASSET AS IT WAS LEFT, its column and its idea (Vincent, 2026-11-16)
                                          ("/asset/avax/?from=ideas&idea=avax-long", "asset/avax/?from=ideas&idea=avax-long"),
                                          ("/asset/xyz-tsla/?from=2&idea=xyz:TSLA-long-1",
                                           "asset/xyz-tsla/?from=2&idea=xyz:TSLA-long-1"),
                                          #: AND ENCODED, as a card's choice writes it (Codex's review of 7d217c56)
                                          ("/asset/xyz-tsla/?from=2&idea=xyz%3ATSLA-long-1",
                                           "asset/xyz-tsla/?from=2&idea=xyz%3ATSLA-long-1"),
                                          ("//evil.test/x", "portfolio/"), ("/\\evil.test/x", "portfolio/"),
                                          ("/%2F%2Fevil.test/x", "portfolio/"), ("/\tevil.test", "portfolio/"),
                                          #: DOT SEGMENTS NORMALIZED INTO `//host` (Codex's review of 45808092)
                                          ("/asset/..//evil.test/", "portfolio/"), ("/a/./..//evil.test/x", "portfolio/"),
                                          ("/.//evil.test/x", "portfolio/"), ("/..//evil.test/x", "portfolio/"),
                                          ("https://evil.test/x", "portfolio/"), (None, "portfolio/")])
def test_set_my_risk_ends_where_it_was_opened_from_and_says_saved(given, lands):
    from urllib.parse import quote
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    landing = ui.shell("Landing", "Markets", '<p id="here">here</p>')
    files = {"portfolio/risk/set/index.html": _set_page(), "asset/avax/index.html": landing,
             "asset/xyz-tsla/index.html": landing,
             "portfolio/risk/index.html": landing, "portfolio/index.html": landing, **ui.assets()}
    with sync_playwright() as pw:
        b, p = _site(pw, 400, files)
        p.goto(SITE + "portfolio/risk/set/?q=3" + (f"&from={quote(given, safe='')}" if given else ""))
        p.click('[data-save="3"]')
        p.wait_for_selector("#here")
        assert p.url == SITE + lands
        assert p.locator(".oitoast b").inner_text() == "Saved"
        b.close()


@pytest.mark.render
def test_an_asset_s_page_lights_the_tab_it_was_opened_from():
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    files = {"portfolio/index.html": ui.shell("Portfolio", "Portfolio", "<p>p</p>"),
             "index.html": ui.shell("Markets", "Markets", "<p>m</p>"),
             "asset/btc/index.html": ui.shell("BTC", "Markets", "<p>a</p>", wide=True), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _site(pw, 1280, files)
        p.goto(SITE + "portfolio/")
        p.goto(SITE + "asset/btc/")
        assert p.locator("nav.desk a.on").inner_text() == "Portfolio"
        p.goto(SITE)
        p.goto(SITE + "asset/btc/")
        assert p.locator("nav.desk a.on").inner_text() == "Markets"
        b.close()


@pytest.mark.render
def test_search_keeps_each_market_s_price_and_volume_on_a_desktop():
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    cap = {"t_ms": 1, "ctx": {"BTC": ["30000", "100000", "100000", "0.00001", "3e9"]}}
    files = {"index.html": ui.shell("Search", "Search", ui.search_body([], capture=cap)), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _site(pw, 1280, files)
        p.goto(SITE)
        row = p.locator(".row.srch").first
        assert row.locator(".sub").is_visible() and row.locator(".end .px").is_visible()
        b.close()


@pytest.mark.render
def test_a_sheet_is_a_modal_dialog_for_the_keyboard():
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    body = ('<button type="button" id="open" data-sheet="oiset">Settings</button>'
            + ui.sheet("oiset", "Settings", '<input id="first" value="x"><button type="button">Save</button>'))
    files = {"index.html": ui.shell("Portfolio", "Portfolio", body), **ui.assets()}
    with sync_playwright() as pw:
        b, p = _site(pw, 1280, files)
        p.goto(SITE)
        p.focus("#open")
        p.keyboard.press("Enter")
        assert p.locator(".cpop").get_attribute("aria-modal") == "true"
        assert p.evaluate("document.activeElement.closest('.cpop') !== null")
        p.keyboard.press("Escape")
        assert p.locator(".cpop").count() == 0 and p.evaluate("document.activeElement.id") == "open"
        b.close()
