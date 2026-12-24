"""SETTINGS, NOTIFICATIONS, THE ACCOUNT MENU AND THE SEARCH IN A BROWSER (framing 107-app-pages, group 3, validated by
Vincent on 2026-12-22)."""
from __future__ import annotations

import json
import os
import re

import pytest

from openinterests.app import notifications_page as N, ui
from tests.test_profile_saved_shows_at_once import _server_module

SITE = "http://oi.test/"
ADDR = "0x" + "ab" * 20
NOW = 1_797_864_000_000
HREF = "https://t.me/OpenInterestsBot?start=" + "A" * 43
pytestmark = pytest.mark.render
DASHBOARD = _server_module()


def _notes(**kw):
    with ui.account(ADDR, 3):
        return N.page(prefs=None, card=N.card(**{"linked": None, "on": False, "last": None, "href": HREF, "now_ms": NOW, **kw}))


def _open(browser, path, files, *, width=1280, height=900, answer=None):
    """`files`: a path's body, or what gives it at each read; `answer(route)` for the desk's addresses. EVERY PAGE WITH THE
    SCRIPTS POLICY THE DASHBOARD SENDS (2026-12-22: Notifications' own script was refused on the served product, its
    switch did nothing, and these tests, served without the policy, were green)."""
    p = browser.new_page(viewport={"width": width, "height": height})
    every = {**ui.assets(), **files}

    def site(route):
        at = route.request.url[len(SITE):].split("?")[0]
        if at.startswith("api/"):
            return answer(route) if answer else route.fulfill(status=404, body="")
        body = every.get(at)
        body = body() if callable(body) else body
        kind = {"js": "application/javascript", "css": "text/css", "json": "application/json"}.get(at.rsplit(".", 1)[-1], "text/html")
        headers = {"Content-Type": kind + "; charset=utf-8"}
        if kind == "text/html":
            headers["Content-Security-Policy"] = DASHBOARD.page_policy((body or "").encode())
        route.fulfill(status=200 if body is not None else 404, body=body or "", headers=headers)
    p.route(SITE + "**", site)
    p.route(re.compile(r"https://.*"), lambda q: q.abort())
    p.goto(SITE + path)
    return p


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        yield b
        b.close()


def test_back_from_telegram_its_state_is_read_at_once(browser):
    """Linked in Telegram's own tab, the page kept « Connect Telegram » until its next minute."""
    now = {"page": _notes()}
    p = _open(browser, "profile/notifications/", {"profile/notifications/": lambda: now["page"]})
    assert p.is_visible("text=Connect Telegram")
    now["page"] = _notes(linked={}, on=True, href=None)
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_selector("text=Connected", timeout=3000)
    assert p.locator("text=Connect Telegram").count() == 0
    p.close()


def test_a_read_that_left_while_a_tap_was_being_written_never_puts_the_former_switch_back(browser):
    """The tab left and found again before the write's answer: the read, rendered before the write, answers after it."""
    held, reads = [], []
    page = _notes(linked={}, on=True, href=None)

    def answer(route):
        return held.append(route) if route.request.method == "POST" else route.fulfill(status=404, body="")
    p = _open(browser, "profile/notifications/", {"profile/notifications/": page}, answer=answer)
    p.route(SITE + "profile/notifications/", lambda route: reads.append(route))
    sw = p.locator("#nfal")
    sw.click()
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    for _ in range(100):
        if held and reads:
            break
        p.wait_for_timeout(20)
    with p.expect_response("**/api/profile/alerts"):
        held[0].fulfill(status=200, content_type="application/json", body='{"ok": true}')
    p.wait_for_timeout(100)
    with p.expect_response("**/profile/notifications/"):
        reads[0].fulfill(status=200, content_type="text/html", body=page)
    p.wait_for_timeout(200)
    assert sw.get_attribute("aria-checked") == "false"
    #: THE NEXT RETURN READS AGAIN
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    for _ in range(100):
        if len(reads) == 2:
            break
        p.wait_for_timeout(20)
    reads[1].fulfill(status=200, content_type="text/html", body=page)
    p.wait_for_selector("#nfal[aria-checked=true]", timeout=3000)
    p.close()


@pytest.mark.parametrize("width", [400, 1280])
def test_the_alerts_switch_is_written_at_the_tap_and_goes_back_when_refused(browser, width):
    """One switch: the last alert counts from the tap (its line goes); refused, all as it was; nothing said."""
    said, ok = [], {"ok": True}

    def answer(route):
        if route.request.method != "POST":
            return route.fulfill(status=404, body="")
        said.append(json.loads(route.request.post_data))
        route.fulfill(status=200, content_type="application/json", body=json.dumps(ok))
    last = {"fate": "sent", "t_ms": NOW - 3_600_000, "words": None}
    page = _notes(linked={}, on=True, last=last, href=None)
    p = _open(browser, "profile/notifications/", {"profile/notifications/": page}, width=width, answer=answer)
    sw, row = p.locator("#nfal"), p.locator("text=Last alert")
    assert sw.get_attribute("aria-checked") == "true" and row.is_visible()
    ok["ok"] = False
    with p.expect_response("**/api/profile/alerts"):
        sw.click()
    p.wait_for_function("document.querySelector('#nfal').getAttribute('aria-checked') === 'true'")
    assert row.is_visible() and said == [{"on": False}]
    ok["ok"] = True
    with p.expect_response("**/api/profile/alerts"):
        sw.click()
    p.wait_for_timeout(50)
    assert sw.get_attribute("aria-checked") == "false" and not row.is_visible() and p.locator(".oitoast").count() == 0
    #: OFF, A TAP REFUSED: off still, and no last alert back
    ok["ok"] = False
    with p.expect_response("**/api/profile/alerts"):
        sw.click()
    p.wait_for_timeout(50)
    assert sw.get_attribute("aria-checked") == "false" and not row.is_visible()
    p.click("[data-sheet=nfirst]")
    assert p.inner_text(".cpop[data-of=nfirst]").split("\n")[0] == "Sent first" and p.locator(".cpop p").count() == 5
    p.close()


@pytest.mark.parametrize("width", [400, 1280])
def test_trade_alerts_is_its_own_switch_on_as_the_page_opens(browser, width):
    """Framing 114-trade-alerts (Vincent, 2026-12-24: « par défaut, tu l'actives, mais je veux qu'on puisse la
    désactiver »): written alone at the tap, the watchlist's switch and its last alert untouched."""
    said = []

    def answer(route):
        if route.request.method != "POST":
            return route.fulfill(status=404, body="")
        said.append(json.loads(route.request.post_data))
        route.fulfill(status=200, content_type="application/json", body='{"ok": true}')
    page = _notes(linked={}, on=True, last={"fate": "sent", "t_ms": NOW - 3_600_000, "words": None}, href=None)
    p = _open(browser, "profile/notifications/", {"profile/notifications/": page}, width=width, answer=answer)
    sw = p.locator("#nftr")
    assert sw.get_attribute("aria-checked") == "true"
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=os.path.join(os.environ["OI_SHOTS"], f"trade-alerts-{width}.png"))
    with p.expect_response("**/api/profile/alerts"):
        sw.click()
    p.wait_for_timeout(50)
    assert said == [{"trades": False}] and sw.get_attribute("aria-checked") == "false"
    assert p.get_attribute("#nfal", "aria-checked") == "true" and p.locator("text=Last alert").is_visible()
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=os.path.join(os.environ["OI_SHOTS"], f"trade-alerts-off-{width}.png"))
    p.close()


@pytest.mark.parametrize("path, title", [("portfolio/settings/", "Settings"), ("profile/notifications/", "Notifications")])
def test_asked_signed_out_the_page_has_its_own_title(browser, path, title):
    """An empty Portfolio stood under Connect; closing it still leads to the Home (`wallet.py`)."""
    p = _open(browser, path, {path: ui.connect_page()}, width=400,
              answer=lambda r: r.fulfill(status=401 if r.request.url.endswith("/me") else 404, body=""))
    p.wait_for_selector("h1")
    assert p.inner_text("h1") == title and p.inner_text(".top .ttl") == title and p.locator("nav a.on").count() == 0
    assert "$0.00" not in p.inner_text(".page")
    p.close()


def test_copy_closes_the_menu_and_says_it(browser):
    with ui.account(ADDR, 1):
        page = ui.shell("Markets", "Markets", "", network="Testnet")
    p = _open(browser, "markets/", {"markets/": page})
    p.click(".achip")
    menu = p.inner_text(".cpop").split("\n")
    assert [x for x in menu if x.strip()][1:] == ["Copy", "Network", "Testnet", "Set my risk", "Notifications", "Settings"]
    p.click("text=Copy")
    p.wait_for_selector("text=Address copied")
    assert p.locator(".cpop").count() == 0
    p.close()


def _rows(n):
    return json.dumps({"rows": [{"c": f"xyz:M{i}" if i % 2 else f"M{i}", "n": f"M{i}", "x": "xyz" if i % 2 else None, "p": "$1.00",
                                 "d": None if i == 3 else "+1.0%", "t": "pos", "h": f"/asset/m{i}/", "l": "x.svg", "w": None} for i in range(n)]})


@pytest.mark.parametrize("width, height", [(400, 860), (375, 520), (1280, 900)])
def test_the_search_keeps_every_market_its_ends_and_its_field(browser, width, height):
    """Every market, scrolled, `xyz:` its dex; the arrows stop at both ends; the field keeps its height on a short screen."""
    with ui.account(ADDR, 3):
        page = ui.shell("Markets", "Markets", "", network="Testnet")
    p = _open(browser, "markets/", {"markets/": page, "search.json": _rows(40)}, width=width, height=height)
    p.keyboard.press("Control+k")
    p.wait_for_selector(".krow:not(.kwt)")
    assert p.locator(".krow").count() == 40 and p.locator(".krow").nth(3).locator(".kna").inner_text() == "N/A"
    on = "document.querySelector('.krow[aria-selected=true]').id"
    p.keyboard.press("ArrowUp")
    assert p.evaluate(on) == "kr0"
    for _ in range(45):
        p.keyboard.press("ArrowDown")
    assert p.evaluate(on) == "kr39" and p.locator("#kr39").bounding_box()["y"] < height
    head = p.locator(".khead").bounding_box()
    assert round(head["height"]) == (44 if width < 900 else 36) and 0 <= head["y"] < height
    p.fill(".khead input", "xyz:")
    assert p.locator(".krow").count() == 20
    p.close()


def test_a_search_never_read_is_tried_again(browser):
    with ui.account(ADDR, 3):
        page = ui.shell("Markets", "Markets", "", network="Testnet")
    now = {"rows": None}
    p = _open(browser, "markets/", {"markets/": page, "search.json": lambda: now["rows"]})
    p.keyboard.press("Control+k")
    p.wait_for_selector("text=Not read")
    now["rows"] = _rows(3)
    p.click("text=Try again")
    p.wait_for_selector(".krow:not(.kwt)")
    assert p.locator(".krow").count() == 3 and p.evaluate("document.activeElement.tagName") == "INPUT"
    p.close()


def test_a_renewal_is_said_once_the_page_is_read_again(browser):
    with ui.account(ADDR, 3):
        page = ui.shell("Settings", "Settings", ui.account_page("Settings", ui.account_row(
            "Trading", '<button type="button" class="abt" data-oi-renew="Trading renewed">Renew</button>', second="Enabled until 15 May 2027")))
    p = _open(browser, "portfolio/settings/", {"portfolio/settings/": page,
                                               "oi-wallet.js": "window.oiWallet={enable:function(c,done){done();},watch:function(){}};"})
    p.click("text=Renew")
    p.wait_for_selector(".oitoast >> text=Trading renewed")
    p.reload()
    p.wait_for_timeout(200)
    assert p.locator(".oitoast").count() == 0
    p.close()
