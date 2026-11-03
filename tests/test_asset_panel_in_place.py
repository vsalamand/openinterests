"""THE PREPARATION ANSWERS IN PLACE (Vincent's screen recording, 2026-11-03: « quand je clique sur short, limite ou
market, ça recharge la page. Ça devrait être interactif » — and no feedback on most taps). A tap shows its choice at
once; the desk's answer replaces the panel and redraws the chart's prices — the page is never reloaded."""
from __future__ import annotations

import re

from openinterests.research import manual
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _open(s, tmp_path, browser):
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.evaluate("window.oiSamePage = 1")
    return srv, p


def test_short_limit_and_a_stop_answer_without_reloading(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    p.tap('[data-set="direction"][data-v="short"]')
    p.wait_for_selector('[data-set="direction"][data-v="short"].s')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    assert manual.draft(s.root, "AVAX")["direction"] == "short"
    p.tap('[data-set="kind"][data-v="limit"]')
    p.wait_for_selector('[data-menu="entry"]')
    p.tap('[data-menu="stop"]')
    p.fill(".pm.full .pin", "11")
    p.tap(".pm.full .pgo")
    p.wait_for_selector(".pm.full", state="detached")
    p.wait_for_selector('[data-menu="stop"].eb')
    assert manual.draft(s.root, "AVAX")["stop"] == "11"
    assert p.evaluate("window.oiSamePage") == 1                 # never reloaded
    assert p.evaluate("(window.oiCharts || []).length") >= 1
    srv.server.shutdown()


def test_a_tap_shows_its_choice_before_the_desk_answers(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv, p = _open(s, tmp_path, browser)
    held = []
    p.route("**/api/asset/prepare", lambda r: held.append(r))  # the desk slow to answer: held
    p.tap('[data-set="direction"][data-v="short"]')
    assert p.evaluate("""() => [document.querySelector('[data-set="direction"][data-v="short"]').classList.contains('s'),
        document.getElementById('oiprep').getAttribute('aria-busy')]""") == [True, "true"]
    assert manual.draft(s.root, "AVAX") is None or manual.draft(s.root, "AVAX").get("direction") != "short"
    srv.server.shutdown()
