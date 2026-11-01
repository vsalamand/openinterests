"""THE ENTRY CHOSEN AT THE TRADE, IN THE BROWSER (Builder cadrage 42; Vincent, 2026-11-01: « on doit comprendre en 2 s :
Market buy ou Limit buy ; si Limit buy, je peux choisir une option d'entry »): the real page of the four journeys' scene
and its real desk — Market buy · Limit buy on top of the Trade block, the limits' menu with each RR and price, a limit
that cannot live greyed with its reason, the figures following the entry chosen, then Approve and Confirm « Place order »;
« #limit » (Telegram's Define Entry) opens it on Limit buy, its menu open. `SHOTS=<dir>` writes the 400 and 1 280 px
captures. A TEST SCENE: Testnet doubles, no network, no key."""
from __future__ import annotations

import json
import os
import socket
from pathlib import Path

import pytest

from openinterests.research import recommendations as recs
from tests.journey_scene import JourneyScene, serve
from tests.test_entry_choice_desk import OPTIONS
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

pytestmark = pytest.mark.render


def _free() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def site(tmp_path, sdk_types):
    js = JourneyScene(tmp_path)
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["entry_options"] = {"at_ms": js.sc.t * 1000, "options": OPTIONS}
    path.write_text(json.dumps(r))
    js.render()
    port, api = _free(), _free()
    server = serve(js, port, api)
    page = next(p for p in js.site.rglob("index.html") if f'data-plan="{js.ids["immediate"]}"' in p.read_text())
    yield js, f"http://127.0.0.1:{port}/{page.relative_to(js.site).parent.as_posix()}/"
    server.shutdown()


def _open(pw, url, width):
    b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
    p = b.new_page(viewport={"width": width, "height": 900})
    #: THE CHART'S CANDLES ARE HYPERLIQUID'S: none here, the page draws without them
    p.route("**/hyperliquid**", lambda r: r.fulfill(status=200, content_type="application/json", body="[]"))
    p.goto(url)
    p.wait_for_selector('#oidecide button[data-g="approve"]')
    return b, p


def _shot(p, name, width):
    if os.environ.get("SHOTS"):
        Path(os.environ["SHOTS"]).mkdir(parents=True, exist_ok=True)
        p.screenshot(path=str(Path(os.environ["SHOTS"]) / f"{name}-{width}.png"), full_page=True)


def _row(p, name):
    return p.locator(".tb .hr", has=p.locator(f"span:text-is('{name}')")).locator("b").first.inner_text().strip()


@pytest.mark.parametrize("width", [400, 1280])
def test_market_buy_or_limit_buy_then_a_limit_from_its_menu(site, width):
    import playwright.sync_api as playwright
    js, url = site
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, width)
        try:
            side = p.locator("[data-entry-side] button")
            assert side.all_inner_texts() == ["Market buy", "Limit buy"]
            assert side.nth(0).get_attribute("aria-pressed") == "true"
            assert _row(p, "Entry") == "≤ $3.4569" and _row(p, "RR") == "0.6"
            assert p.locator("[data-entry-menu]").is_hidden()
            _shot(p, "b3-market-buy", width)
            side.nth(1).click()
            menu = p.locator("[data-entry-menu]")
            assert menu.is_visible()
            got = {o.get_attribute("data-n"): o for o in menu.locator(".o").all()}
            assert got["Fib 50 %"].inner_text().split("\n") == ["Fib 50 %", "RR 2.7", "$3.3000"]
            assert "off" in got["Fib 61.8 %"].get_attribute("class") and "under the stop" in got["Fib 61.8 %"].inner_text()
            _shot(p, "b3-limit-menu", width)
            got["Fib 50 %"].click()
            p.wait_for_function("document.querySelector('[data-entry-pick]') && !document.querySelector('[data-entry-pick]').hidden")
            assert p.locator("[data-entry-pick]").inner_text().replace("⌄", "").strip() == "Fib 50 % · $3.3000"
            assert side.nth(1).get_attribute("aria-pressed") == "true" and menu.is_hidden()
            p.wait_for_function("document.querySelector('[data-lev]').textContent.indexOf('10') === 0")
            assert (_row(p, "RR"), _row(p, "Leverage"), _row(p, "Target")) == ("2.7", "10× isolated", "$3.6200")
            assert _row(p, "Size").startswith("833 COIND")
            _shot(p, "b3-limit-fib50", width)
            p.click('#oidecide button[data-g="approve"]')
            p.wait_for_selector('#oidecide button[data-g="confirm"]')
            assert p.locator('#oidecide button[data-g="confirm"]').inner_text() == "Place order"
            assert p.locator("[data-entry-side]").is_hidden()
            assert _row(p, "Entry") == "Limit · $3.3000 · Fib 50 %"
            _shot(p, "b3-limit-approved", width)
        finally:
            b.close()


def test_define_entry_opens_the_page_on_limit_buy_its_menu_open(site):
    import playwright.sync_api as playwright
    js, url = site
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url + "#limit", 400)
        try:
            p.wait_for_selector("[data-entry-menu] .o")
            assert p.locator("[data-entry-side] button").nth(1).get_attribute("aria-pressed") == "true"
            assert p.locator("[data-entry-menu]").is_visible()
            #: nothing is chosen by opening it: Market stays the entry until a limit is picked
            assert not [e for e in recs.events_of(js.sc.root, js.ids["immediate"]) if e["kind"] == recs.ENTRY_CHOICE]
            _shot(p, "b3-define-entry", 400)
        finally:
            b.close()


@pytest.mark.parametrize("width", [400, 1280])
def test_cancelled_if_under_the_plan_for_a_limit_and_never_at_market(site, width):
    """A version in the new form (R1): the limit's ends in one line under the plan, before Approve; Market has none."""
    import playwright.sync_api as playwright
    js, url = site
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["ends"] = {"contract": True, "fails": [{"what": "Confirmation", "unit": "1h", "level": "3.3",
                                              "words": "1H close < 3.3"}]}
    path.write_text(json.dumps(r))
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, width)
        try:
            assert p.locator(".tb .hr.ends").is_hidden()
            p.locator("[data-entry-side] button").nth(1).click()
            p.locator('[data-entry-menu] .o[data-n="Fib 50 %"]').click()
            p.wait_for_selector(".tb .hr.ends", state="visible")
            assert p.locator(".tb .hr.ends").inner_text().replace("\n", " ") == \
                "Cancelled if 1H close < 3.3 · Target or stop first"
            _shot(p, "b4-cancelled-if", width)
        finally:
            b.close()


def test_market_buy_after_a_limit_goes_back_to_the_entry_at_once(site):
    import playwright.sync_api as playwright
    js, url = site
    js.desk.press(js.ids["immediate"], "entry_choose", value="Fib 50 %")
    with playwright.sync_playwright() as pw:
        b, p = _open(pw, url, 1280)
        try:
            p.wait_for_function("!document.querySelector('[data-entry-pick]').hidden")
            p.locator("[data-entry-side] button").nth(0).click()
            p.wait_for_function("document.querySelector('[data-entry-pick]').hidden")
            assert [e["name"] for e in recs.events_of(js.sc.root, js.ids["immediate"])
                    if e["kind"] == recs.ENTRY_CHOICE] == ["Fib 50 %", "Market"]
        finally:
            b.close()
