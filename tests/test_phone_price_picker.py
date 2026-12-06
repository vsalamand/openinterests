"""ON A PHONE, A PRICE IS CHOSEN IN ITS OWN WINDOW (Vincent, 2026-11-03, on his phone: « la fenêtre de sélection de stop
et target n'est pas adaptée sur mobile. Il faudrait plutôt un wizard plein écran »; since reviews/47, 2026-11-07, the lower
part of the screen, the chart above it in view; since the mock-up 1796555864-7b22, GO of 2026-12-06, in the ticket under
its row, no title nor ×, Cancel closes it): the price typed there with Save, the named levels under it. A computer keeps
its menu."""
from __future__ import annotations

import pytest
import re

from openinterests.orders import manual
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
    #: IN THE TICKET, UNDER ITS ROW (mock-up 1796555864-7b22, C6, GO of 2026-12-06: « La ligne active s'ouvre dans le
    #: ticket, à sa place »), in place of the lower part of the screen: the rows under it pushed down, the page free
    assert p.evaluate("""(() => { const m = document.querySelector('.pm.full'), r = m.previousElementSibling;
      return m.classList.contains('inl') && !!r && r.classList.contains('hr') && !!r.querySelector('[data-menu="stop"]'); })()""")
    box, row = p.locator(".pm.full").bounding_box(), p.locator('[data-menu="stop"]').bounding_box()
    assert box["y"] >= row["y"] + row["height"] - 1 and 0 <= box["x"] and box["x"] + box["width"] <= 400
    assert 0 <= box["y"] and box["y"] + box["height"] <= 760                 # brought into view
    #: no title nor ×, Cancel closes it
    assert p.is_visible(".pm.full .pin") and p.locator(".pm.full .pmh .x:visible").count() == 0
    assert not p.evaluate("document.documentElement.classList.contains('oi-modal')")
    #: CANCEL SENDS NOTHING
    p.tap(".pm.full .pno")
    p.wait_for_selector(".pm.full", state="detached")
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
    #: THE FIELD ON ITS OWN LINE, CANCEL AND CONFIRM UNDER IT (mock-up 1796555864-7b22, GO and « Ok » of 2026-12-06)
    assert p.locator(".em.pm [data-typed]").count() == 0 and p.locator(".pm.full .pfield .pin").count() == 1
    assert p.locator(".pm.full .pmt .pno").count() == 1 and p.locator(".pm.full .pmt .pgo").count() == 1
    srv.server.shutdown()
