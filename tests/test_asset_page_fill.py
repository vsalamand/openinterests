"""AN ASSET'S PAGE FOR NOBODY FILLED BY ITS ACCOUNT'S VIEW, IN A REAL BROWSER (plan A3, lot 3, « piste A »): the page
everybody gets — its chip's place, its ideas, ticket and tabs blurred and inert — reads `/api/asset/view` at once and
becomes what the account's own render drew: its chip, its header's word, its ticket, its tabs and counts, the tab it
opens on. Until then nothing in the ticket answers a tap. A visitor (401) and another account than the trader's (403):
a visitor's page — no chip, no ticket, no Portfolio tab. A view that fails: the ticket kept blurred, asked again."""
from __future__ import annotations

import re

import pytest

from tests.test_asset_page import Served, browser, scene  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.part_unwaited]
FILLED = "document.documentElement.getAttribute('data-oi-part')!=='wait'"


def _order_on_the_book(tmp_path):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    s.tn.cycle()
    return s


def _open(browser, srv, *, view=None, width=1280):
    """The page, its view answered by the desk — or by `view(route)` when given (held, refused, failed)."""
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    sent = []
    p.on("request", lambda q: sent.append(q.url) if "/api/asset/prepare" in q.url else None)
    if view is not None:
        p.route(re.compile(r".*/api/asset/view.*"), view)
    p.goto(srv.url())
    p.sent = sent
    return p


def test_the_page_becomes_the_account_s_render_its_order_on_the_book(tmp_path, sdk_types, browser):
    s = _order_on_the_book(tmp_path)
    srv = Served(s, tmp_path)
    p = _open(browser, srv)
    p.wait_for_function(FILLED, timeout=5000)
    assert not p.query_selector(".oi-view") and not p.query_selector("[data-oi-chip]")
    assert p.query_selector(".top .achip") and p.inner_text(".dh .name .pill").strip().lower() == "on the book"
    assert p.get_attribute('.btabs [data-tab="Orders"]', "class") == "on" and p.inner_text('.btabs [data-tab="Orders"] .tc') == "1"
    assert "Cancel order" in p.inner_text("#oiprep")
    srv.server.shutdown()


@pytest.mark.parametrize("width", [400, 1280])
def test_the_position_card_shows_its_liquidation_on_a_phone_and_a_desktop(tmp_path, sdk_types, browser, width):
    """Decision 6 (Vincent, 2026-11-21: « Oui »): « Liq. price » in the position card at both widths — before, only the
    desktop's Position tab said it, and nothing on a phone. Hyperliquid's price as the position is read."""
    s = _order_on_the_book(tmp_path)
    s.fill_at("10.2")
    srv = Served(s, tmp_path)
    p = _open(browser, srv, width=width)
    p.wait_for_function(FILLED, timeout=5000)
    p.wait_for_selector("#oiprep .hr:has-text('Liq. price')", state="visible", timeout=5000)
    line = p.inner_text("#oiprep .hr:has-text('Liq. price')")
    assert re.sub(r"\s+", " ", line).strip() == "Liq. price $9.6632", line
    srv.server.shutdown()


def test_on_a_phone_the_order_s_word_fits_beside_the_name(tmp_path, sdk_types, browser):
    """Decision 6: « On the book », longer than « Pending », on one line in the header at 400 px, no page scrolled
    sideways; the card's title « Long · on the book »."""
    s = _order_on_the_book(tmp_path)
    srv = Served(s, tmp_path)
    p = _open(browser, srv, width=400)
    p.wait_for_function(FILLED, timeout=5000)
    pill = p.query_selector(".dh .name .pill")
    assert pill.inner_text().strip().lower() == "on the book" and pill.is_visible()
    box = pill.bounding_box()
    assert box["x"] + box["width"] <= 400 and box["height"] < 30, box
    assert p.evaluate("document.documentElement.scrollWidth") <= 400
    assert p.inner_text("#oiprep .sumh") == "Long · on the book"
    srv.server.shutdown()


def test_until_its_view_answers_the_ticket_is_blurred_and_answers_no_tap(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    held = []
    p = _open(browser, srv, view=lambda r: held.append(r))
    p.wait_for_selector("#oiprep")
    p.wait_for_timeout(300)
    assert p.get_attribute("html", "data-oi-part") == "wait" and p.query_selector(".dside.oi-view")
    assert p.evaluate("getComputedStyle(document.querySelector('.dside')).pointerEvents") == "none"
    #: THE TICKET'S PLACE IS A NEUTRAL CARD (independent review of be330711, finding 2): nothing in it to press
    assert not p.query_selector("#oiprep button, #oiprep [data-set], #oiprep [data-menu]")
    p.click("#oiprep", force=True)
    p.wait_for_timeout(300)
    assert p.sent == []                                           # nothing sent from the place held
    held[0].fallback()
    p.wait_for_function(FILLED, timeout=5000)
    assert not p.query_selector(".oi-view")
    srv.server.shutdown()


def test_until_its_view_answers_no_key_reaches_the_ticket(tmp_path, sdk_types, browser):
    """Codex on 8f0bf92b: blurred is inert to the keyboard too — Limit focused, then Enter and Space pressed: nothing
    sent, and the page still fills from its first view."""
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    held = []
    p = _open(browser, srv, view=lambda r: held.append(r))
    p.wait_for_selector("#oiprep")
    assert not p.query_selector("#oiprep button, #oiprep [tabindex], #oiprep a")    # nothing to focus in its place
    for key in ("Enter", "Space"):
        p.keyboard.press(key)
    p.wait_for_timeout(300)
    assert p.sent == []
    held[0].fallback()
    p.wait_for_function(FILLED, timeout=5000)
    assert not p.query_selector(".oi-view") and p.query_selector(".top .achip")
    srv.server.shutdown()


@pytest.mark.parametrize("status", [401, 403])
def test_no_account_or_another_than_the_trader_s_a_visitor_s_page(tmp_path, sdk_types, browser, status):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = _open(browser, srv, view=lambda r: r.fulfill(status=status, body='{"say":"Not signed in."}',
                                                       content_type="application/json"))
    p.wait_for_function(FILLED, timeout=5000)
    #: A VISITOR'S (plan A5, lot L4; mockup UX-B1 02): « Connect », the ticket's one step « Connect to trade »; ANOTHER
    #: ACCOUNT'S: no ticket, the chip its part's (the double's account), never « Connect »
    p.wait_for_function("() => !document.querySelector('[data-oi-chip]')", timeout=5000)
    if status == 401:
        assert p.inner_text("#oiprep .go") == "Connect to trade" and p.inner_text(".top .achip[data-oi-connect]") == "Connect"
    else:
        assert not p.query_selector("#oiprep") and not p.query_selector("[data-oi-connect]")
    assert "Portfolio" not in p.inner_text("nav.desk") and not p.query_selector(".oi-view")
    srv.server.shutdown()


def test_a_view_that_fails_keeps_the_ticket_blurred_and_is_asked_again(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    calls = []

    def view(r):
        calls.append(r)
        if len(calls) == 1:
            return r.fulfill(status=500, body='{"say":"State unreadable."}', content_type="application/json")
        return r.fallback()
    p = _open(browser, srv, view=view)
    p.wait_for_timeout(600)
    assert p.query_selector(".dside.oi-view")                      # never a preparation the desk does not hold
    p.wait_for_function("!document.querySelector('.oi-view')", timeout=5000)
    assert len(calls) >= 2 and p.query_selector(".top .achip")
    srv.server.shutdown()
