"""ONE FRAME ON EVERY PAGE (Vincent, 2026-11-10: « la barre en haut ne bouge pas à chaque fois que je change de page »):
on a desktop, Markets' full-width page and Portfolio's pages put the top bar's links and the account chip at the same
place, and their content from the same left edge."""
from __future__ import annotations

import pytest

from openinterests.research.momentum_breakout import portfolio_page as pf, ui

BOX = """s => { const e = document.querySelector(s); const r = e.getBoundingClientRect(); return [Math.round(r.left),
 Math.round(r.right)]; }"""


@pytest.mark.render
@pytest.mark.parametrize("width", [1280, 2000])
def test_the_top_bar_and_the_left_edge_do_not_move_between_pages(width, monkeypatch):
    from playwright.sync_api import sync_playwright
    from tests.test_portfolio_components import _page
    monkeypatch.setenv("OI_NETWORK", "testnet")
    with ui.account("0x2e50a1b2c3d4e5f60718293a4b5c6d7e8f906ba7", 3):
        pages = {
            "markets": ui.shell("Markets", "Markets", '<div id="edge">Open interest $</div>', wide=True),
            "portfolio": ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", '<div id="edge">Positions</div>')),
            "risk": ui.shell("Risk", "Portfolio", pf.frame("Risk", '<div id="edge">Trading capital</div>')),
        }
    seen = {}
    with sync_playwright() as pw:
        for name, html in pages.items():
            b, p = _page(pw, width, {"index.html": html, **ui.assets()})
            seen[name] = (p.evaluate(BOX, "nav.desk"), p.evaluate(BOX, ".achip"), p.evaluate(BOX, ".page")[0])
            b.close()
    assert seen["markets"] == seen["portfolio"] == seen["risk"], seen
