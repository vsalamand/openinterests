"""ON A PHONE, A PRICE IS CHOSEN IN ITS OWN WINDOW (Vincent, 2026-11-03, on his phone: « la fenêtre de sélection de stop
et target n'est pas adaptée sur mobile. Il faudrait plutôt un wizard plein écran »; since reviews/47, 2026-11-07, the lower
part of the screen, the chart above it in view): its name and × on top, the price typed there with Save, the named levels
under it; the page under it does not move. A computer keeps its menu."""
from __future__ import annotations

import pytest
import re

from openinterests.research import manual
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.mark.render
@pytest.mark.journey
def test_on_a_phone_the_stop_is_chosen_on_a_full_screen(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.tap('[data-menu="stop"]')
    p.wait_for_selector(".pm.full")
    box = p.locator(".pm.full").bounding_box()
    #: ITS OWN WINDOW, THE PHONE'S WIDTH, DOWN TO ITS BOTTOM — AND THE CHART ABOVE IT IN VIEW (« choosing a price by seeing
    #: it », reviews/47 R1–R10, decided by Vincent 2026-11-07, b1c0584b): the price is chosen while its levels are seen
    assert box["x"] <= 0 and box["width"] >= 400 and abs(box["y"] + box["height"] - 760) <= 1
    chart = p.locator("#oichart canvas, .tv-lightweight-charts canvas").first.bounding_box()
    assert chart and chart["y"] < box["y"] and box["y"] >= 760 * 0.4
    #: the Stop says the trade's side (R8)
    assert p.inner_text(".pm.full h3") == "Stop Long" and p.is_visible(".pm.full .pin") and p.is_visible(".pm.full .x")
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
