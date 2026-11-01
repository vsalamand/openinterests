"""DETECTION IN THE BROWSER (Builder cadrage 42, § 1; maquettes b1, b2, w1): the Builder's Confirmation section — its
unit, + Add, its rules as cards with their switch — and the Watching page — « Watching · Waiting for … », Dismiss alone.
`SHOTS=<dir>` writes the 400 and 1 280 px captures."""
from __future__ import annotations

import os
import socket

import pytest

import tests.test_strategies_builder_v2 as V2
from openinterests.research import recommendations as recs
from openinterests.research.strategies import configuration as cf
from openinterests.research.strategies import store
from tests.test_strategies_builder_v2 import ID, page  # noqa: F401 - fixture: the real page on a throwaway store
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

pytestmark = pytest.mark.render


def _shot(p, name):
    if os.environ.get("SHOTS"):
        p.screenshot(path=os.path.join(os.environ["SHOTS"], f"{name}-{p.viewport_size['width']}.png"))


@pytest.fixture
def no_confirmation(monkeypatch):
    base = V2.route_b

    def route():
        d = base()
        comp = d["result"]["composition"]
        comp.update(ends=cf.CONTRACT, after_fill={"kind": "hold"}, entry={"kind": "confirmation", "max_over": "0.005"})
        d["selection"]["criteria"] = [c for c in d["selection"]["criteria"] if c.get("role") != "entry"]
        return d
    monkeypatch.setattr(V2, "route_b", route)


@pytest.fixture
def confirmation_page(no_confirmation, page):  # noqa: F811
    return page


def test_the_confirmation_is_optional_its_rules_added_on_its_unit_each_a_card(confirmation_page):
    p, root = confirmation_page
    p.locator("#rsec-entry").scroll_into_view_if_needed()
    assert p.inner_text("#rsec-entry .rsech h3").startswith("Confirmation")
    assert p.locator("#rsec-entry .kcard").count() == 0 and p.locator("[data-ek]").count() == 0
    assert "Confirmation" in p.inner_text("#brail")
    p.click("#badd-entry")
    p.wait_for_selector("#blayer .sheet")
    assert p.inner_text(".sheeth h3") == "Add to Confirmation · 1H"
    p.locator('#blayer [data-seg="etrig"] [data-v="ema"]').click()
    p.locator('#blayer [data-seg="en"] [data-v="50"]').click()
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.querySelectorAll('#rsec-entry .kcard').length === 1", timeout=10000)
    p.click("#badd-entry")
    p.wait_for_selector("#blayer .sheet")
    p.locator('#blayer [data-seg="etrig"] [data-v="level"]').click()
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.querySelectorAll('#rsec-entry .kcard').length === 2", timeout=10000)
    d = store.draft(root, ID)
    assert d["result"]["composition"]["entry"]["kind"] == "trigger"
    assert [c["element"] for c in d["selection"]["criteria"] if c.get("role") == "entry"] == ["m.close_vs_ema", "level.condition"]
    assert p.locator("#rsec-entry .kcard [data-sw]").count() == 2                     # each its switch
    p.locator("#rsec-entry").scroll_into_view_if_needed()
    _shot(p, "b11-confirmation-section")


def _free() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.parametrize("width", [400, 1280])
def test_the_watching_page_says_what_it_waits_for_and_offers_dismiss_alone(tmp_path, sdk_types, width):
    import playwright.sync_api as playwright
    from openinterests.research.momentum_breakout import ui
    from tests.journey_scene import JourneyScene, serve
    js = JourneyScene(tmp_path)
    rid = js.ids["B"]
    [w] = [x for x in recs.waiting(js.sc.root) if x["id"] == rid]
    w.update(ends={"contract": True, "fails": []}, valid_until_ms=recs.NO_END_MS, valid_until="2100-01-01T00:00:00.000Z")
    w["waiting"]["watch_only"] = True
    recs.write_waiting(js.sc.root, w)
    js.render()
    port, api = _free(), _free()
    server = serve(js, port, api)
    url = f"http://127.0.0.1:{port}{ui.wait_href(rid)}"
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
            p = b.new_page(viewport={"width": width, "height": 900})
            p.route("**/hyperliquid**", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
            p.goto(url)
            p.wait_for_selector('#oidecide button[data-g="dismiss"]')
            assert p.locator('#oidecide button[data-g="approve"]').count() == 0
            assert p.locator(".dh").inner_text().startswith("Watching") or "Watching" in p.locator(".dh").inner_text()
            _shot(p, "b11-watching")
            p.click('#oidecide button[data-g="dismiss"]')
            p.wait_for_function("!document.querySelector('#oidecide button[data-g=\"dismiss\"]')")
            b.close()
    finally:
        server.shutdown()
    [w] = [x for x in recs.waiting(js.sc.root) if x["id"] == rid]
    assert recs.dismissed(w)
