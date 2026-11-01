"""THE SEARCH FILTERS WHAT IT SHOWS (Vincent, 2026-10-19: « le bouton search ne sert à rien. J'ai essayé de chercher un
coin et rien n'apparaissait » — ENA). The page set `hidden` on every other row, but a row is a flex box: `hidden`
lost to `display:flex` and the list never changed, ENA far below BTC. In a headless browser, on the page and the
stylesheet the site serves: typing shows the markets it names; nothing typed, none — Markets lists them all (manual trade
process mandate §1.7, lot 0)."""
from __future__ import annotations

import re

import pytest

from openinterests.research.momentum_breakout import ui
from tests.test_momentum_ui import capture_of

pytestmark = pytest.mark.render
SITE = "http://oi.test/"


def test_typing_a_coin_shows_its_market_alone(monkeypatch):
    from playwright.sync_api import sync_playwright
    files = {"search.html": ui.shell("Search", "Markets", ui.search_body(
        [], capture=capture_of(BTC=(81934, 2_600_000_000), ETH=(2395, 1_100_000_000), ENA=(0.41, 90_000_000),
                               ENS=(14.2, 20_000_000)))), **ui.assets()}
    kinds = {"oi.css": "text/css", "oi.js": "application/javascript"}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 400, "height": 860})
        p.route(SITE + "**", lambda r: r.fulfill(status=200, content_type=kinds.get(r.request.url[len(SITE):], "text/html"),
                                                 body=files.get(r.request.url[len(SITE):], "")))
        p.route(re.compile(r"https://.*"), lambda r: r.abort())
        p.route_web_socket(re.compile(r"wss://.*"), lambda ws: None)
        p.goto(SITE + "search.html")

        def shown():
            return p.evaluate("() => [...document.querySelectorAll('[data-name]')]"
                              ".filter(r => r.offsetParent !== null).map(r => r.dataset.name)")
        assert shown() == []
        p.keyboard.type("ENA")
        assert shown() == ["ena"]
        p.fill("#q", "en")
        p.dispatch_event("#q", "input")
        assert shown() == ["ens", "ena"]                       # Markets' order: open interest in dollars
        p.fill("#q", "")
        p.dispatch_event("#q", "input")
        assert shown() == []
        b.close()
