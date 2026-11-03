"""ON A PHONE, A PRICE IS CHOSEN ON A FULL SCREEN (Vincent, 2026-11-03, on his phone: « la fenêtre de sélection de stop
et target n'est pas adaptée sur mobile. Il faudrait plutôt un wizard plein écran »): its name and × on top, the price
typed there with Save, the named levels under it; the page under it does not move. A computer keeps its menu."""
from __future__ import annotations

import re

from openinterests.research import manual
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_on_a_phone_the_stop_is_chosen_on_a_full_screen(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.tap('[data-menu="stop"]')
    p.wait_for_selector(".pm.full")
    box = p.locator(".pm.full").bounding_box()
    assert box["x"] <= 0 and box["y"] <= 0 and box["width"] >= 400 and box["height"] >= 760
    assert p.inner_text(".pm.full h3") == "Stop" and p.is_visible(".pm.full .pin") and p.is_visible(".pm.full .x")
    assert p.evaluate("document.documentElement.classList.contains('oi-modal')")      # the page under it holds
    #: × SENDS NOTHING
    p.tap(".pm.full .x")
    p.wait_for_selector(".pm.full", state="detached")
    assert not p.evaluate("document.documentElement.classList.contains('oi-modal')")
    assert not (manual.draft(s.root, "AVAX") or {}).get("stop")
    #: A PRICE TYPED THERE, SAVED
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "10")
    p.tap(".pm.full .pgo")
    p.wait_for_selector('[data-menu="stop"].eb')
    assert manual.draft(s.root, "AVAX")["stop"] == "10"
    #: A PRICE THAT IS NO NUMBER: said there, nothing written
    p.tap('[data-menu="target"]')
    p.fill(".pm.full .pin", "ten")
    p.tap(".pm.full .pgo")
    p.wait_for_selector(".pm.full .psay:not(:empty)")
    assert not (manual.draft(s.root, "AVAX") or {}).get("target")
    srv.server.shutdown()


def test_a_computer_chooses_in_the_same_window_with_its_price_field(tmp_path, sdk_types, browser):
    """Vincent's test, 2026-11-03: « il faudrait que ce soit plutôt aussi un wizard comme sur mobile » — the same window,
    centred, its typed price in it."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('[data-menu="stop"]')
    p.wait_for_selector(".em.pm.full")
    assert p.locator(".em.pm [data-typed]").count() == 0 and p.locator(".pm.full .pmt .pin").count() == 1
    srv.server.shutdown()
