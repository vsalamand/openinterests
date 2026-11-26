"""WHAT A PRESS SAYS AT ONCE, AND HOW FAST A PAGE OPENS (Vincent's test on his phone, 2026-11-03: « il ne se passe rien
quand je clique », then the page opens seconds later; a « Review order » refused at 06:53 UTC whose reason he never saw).

- A tap on a link says at once that the page is opening: the bar at the top, the row pressed.
- « Review order » shows it is working on both its buttons — the panel's and the phone's bottom one — and a refusal is
  said beside the button pressed.
- The account's book is read DEX by DEX at once, not one after the other (the page waited on each read in turn).
"""
from __future__ import annotations

import pytest
import re
import time
from decimal import Decimal as D

from openinterests.app import trades
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.mark.render
@pytest.mark.journey
def test_place_order_works_visibly_and_a_refusal_is_said_in_the_block(tmp_path, sdk_types, browser):
    """Vincent, 2026-11-03: a press shows at once that it works, and a refusal is said where he looks. Since the one
    press (§0octies, A): the bottom button brings the block back; the block's own button sends — busy at once, its
    refusal said in the block, on screen."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    held = []
    p.route("**/api/asset/place", lambda r: held.append(r))
    p.goto(srv.url())
    p.evaluate("window.scrollTo(0, 0)")
    p.wait_for_selector(".adock:not([hidden])")
    p.click(".adock .go")
    p.wait_for_selector(".adock", state="hidden")
    p.click('#oiprep [data-go="place"]')
    p.wait_for_timeout(150)
    assert p.get_attribute("#oiprep", "aria-busy") == "true" and p.is_disabled('#oiprep [data-go="place"]')
    for _ in range(100):
        if held:
            break
        p.wait_for_timeout(50)
    held[0].fulfill(status=200, content_type="application/json",
                    body='{"ok": false, "say": "Testnet refuses this order now: the price is at or under the stop"}')
    p.wait_for_selector("#oiprep .why:not(:empty)")
    assert "at or under the stop" in p.inner_text("#oiprep .why")
    assert p.get_attribute("#oiprep", "aria-busy") != "true" and p.is_enabled('#oiprep [data-go="place"]')
    srv.server.shutdown()


def test_a_tap_on_a_link_says_at_once_that_the_page_is_opening(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760}, has_touch=True, is_mobile=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    #: THE MARKETS TAB, AT ITS OWN ADDRESS SINCE 2026-11-18 (`ui.MARKETS`, no longer `index.html`)
    from openinterests.app import ui
    p.evaluate("""(m) => { const a = Array.from(document.querySelectorAll('a[href$="' + m + '"]'))
        .find(x => x.offsetParent !== null); a.id = 'oi-tapped'; }""", ui.MARKETS)
    #: read in the same task as the tap, after the page's own handler: what the screen shows from the first frame
    p.evaluate("""() => { window.addEventListener('click', e => { if (e.target.closest('#oi-tapped')) { e.preventDefault();
        window.oiAfter = [document.documentElement.classList.contains('oi-nav'),
                          document.getElementById('oi-tapped').classList.contains('oi-pressed')]; } }); }""")
    p.tap("#oi-tapped")
    assert p.evaluate("window.oiAfter") == [True, True]
    srv.server.shutdown()


def test_the_book_reads_its_dexes_at_once(monkeypatch):
    calls = []

    def post(q):
        calls.append(q["type"])
        time.sleep(0.3)
        if q["type"] == "clearinghouseState":
            return {"withdrawable": "10", "assetPositions": [
                {"position": {"coin": "BTC" if not q.get("dex") else "xyz:GOLD", "szi": "1", "entryPx": "2"}}]}
        return []
    t = time.time()
    b = trades.book(None, "0xabc", now_ms=1, post=post)
    took = time.time() - t
    assert sorted(calls) == ["clearinghouseState"] * 2 + ["frontendOpenOrders"] * 2
    assert took < 0.9, f"read one after the other ({took:.2f}s)"
    #: WITHOUT ITS FUNDS READ (the ticket's « at the stops »), no free margin: the account's mode unread, never guessed
    assert b["dexes"][""]["usable"] is None and set(b["positions"]) == {"BTC", "xyz:GOLD"}


def test_a_send_under_way_says_sending(tmp_path, sdk_types, browser):
    """Mock-up m3 (ratified 2026-11-05): while the press is sent, its button says « Sending… » and cannot be pressed
    again; refused, its word comes back."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    held = []
    p.route("**/api/asset/place", lambda r: held.append(r))
    p.goto(srv.url())
    p.click('#oiprep [data-go="place"]')
    p.wait_for_timeout(150)
    assert p.inner_text('#oiprep [data-go="place"]') == "Sending…" and p.is_disabled('#oiprep [data-go="place"]')
    for _ in range(100):
        if held:
            break
        p.wait_for_timeout(50)
    held[0].fulfill(status=200, content_type="application/json", body='{"ok": false, "say": "Not now"}')
    p.wait_for_selector('#oiprep [data-go="place"]:not([disabled])')
    assert p.inner_text('#oiprep [data-go="place"]') == "Place order"
    srv.server.shutdown()
