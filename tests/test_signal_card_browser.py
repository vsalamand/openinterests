"""A TRADE SIGNAL ON ITS ASSET'S PAGE, IN A REAL BROWSER, AT 1 280 AND 400 PX (mockups
`openinterests-reviews/77-trade-like-a-machine/v2/build/W1/`; O63, design-system rule 6: the ticket never moves):
- a Watching: its card above the ticket, no « Copy trade »; the pass confirms it, the page's own read redraws the card in
  place — Ready in its zone, « Copy trade » — and the ticket stays where it was, to the pixel; out of its zone (the
  price under it), muted, its distance, nothing offered, the ticket still where it was;
- « Copy trade » fills the ticket with the plan — a limit at the zone's worst price, its stop and target — and sends
  nothing: « Place order » is the user's.
Screens in `OI_SIGNAL_SHOTS` when set (the validation page's)."""
from __future__ import annotations

import os
import re

import pytest

from tests import signal_scene as sc
from tests.test_asset_page import Served, browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = [pytest.mark.render, pytest.mark.journey]


def _shot(p, name):
    if os.environ.get("OI_SIGNAL_SHOTS"):
        p.screenshot(path=os.path.join(os.environ["OI_SIGNAL_SHOTS"], name), full_page=False)
        if p.viewport_size["width"] < 900:
            #: ON A PHONE, THE CARD AND THE TICKET IN VIEW too (a full page lays the fixed tab bar over its middle)
            p.evaluate("() => document.getElementById('oiideas').scrollIntoView({block: 'start'})")
            p.screenshot(path=os.path.join(os.environ["OI_SIGNAL_SHOTS"], name.replace(".png", "-card.png")),
                         full_page=False)
            p.evaluate("() => window.scrollTo(0, 0)")


def _unfold(p):
    """THE CARD ARRIVES FOLDED (Vincent, 2026-12-06: « Trade ID replié à arrivée »): its header alone until pressed —
    pressed here once, the trader's choice then kept across its redraws."""
    p.wait_for_selector("#oiideas .idea.sg1")
    if p.get_attribute("#oiideas .ih", "aria-expanded") == "false":
        p.click("#oiideas .ih")
        p.wait_for_selector('#oiideas .ih[aria-expanded="true"]')


def _ticket_at(p) -> tuple:
    """Where the ticket stands: the top of its block and of its « Place order », in the page."""
    return p.evaluate("""() => {const b=document.getElementById('oiprep'),g=b&&b.querySelector('.go');
      const y=e=>Math.round(e.getBoundingClientRect().top+window.scrollY);return [y(b), g?y(g):null];}""")


def _price(s, now, mark):
    """The market at `mark`: a new capture (the engine's prices, the card's zone) and the order network's book (the
    header's and the ticket's) — one price on the screen."""
    from decimal import Decimal
    from openinterests.market import capture
    s.tn.book.tick("AVAX", Decimal(mark))
    s.tn.main.mids["AVAX"] = mark
    ctx = {"AVAX": ["2000000", mark, mark, "-0.00001", "50000000"], "BTC": ["30000", "100000", "100000", "0.00001", "3e9"]}
    capture.append(s.root, {"t_ms": now - 30_000, "ctx": ctx, "prev_day": {"AVAX": "10", "BTC": "98000"}})


def _read(p, said):
    p.evaluate("() => window.oiViewRead()")
    p.wait_for_function("t => (document.querySelector('#oiideas')||{}).textContent.includes(t)", arg=said)


@pytest.mark.parametrize("width", (1280, 400))
def test_watching_then_ready_on_the_same_page_the_ticket_never_moves_and_copy_trade_sends_nothing(
        tmp_path, sdk_types, browser, width):
    s = scene(tmp_path, mark="9.9")                     # under the level: the break not made yet
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now, state="watching")
    sc.chart(s.root, now, broke=False, close="9.9")
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiprep")
    _unfold(p)
    card = p.inner_text("#oiideas")
    assert "Watching" in card and "Trigger" in card and "Copy trade" not in card and "Entry zone" not in card
    watching = _ticket_at(p)
    _shot(p, f"asset-watching-{width}.png")
    #: THE CLOSE BREAKS THE LEVEL, THE PASS CONFIRMS IT: the same identity, Ready — the page's own read redraws the card
    #: and the chart in place
    sc.chart(s.root, now)
    sc.write(s.root, now)
    _price(s, now, "10.5")
    _read(p, "Ready")
    card = p.inner_text("#oiideas")
    assert "in zone" in card and "Entry zone" in card and "Copy trade" in card, card
    assert _ticket_at(p) == watching
    #: OUT OF ITS ZONE (the market's price under it): muted, its distance, nothing offered — the ticket where it was
    _price(s, now, "10.3")
    _read(p, "Out of zone")
    card = p.inner_text("#oiideas")
    assert "Out of zone · 1.0 %" in card and "Copy trade" not in card and "in zone" not in card, card
    assert _ticket_at(p) == watching

    _price(s, now, "10.5")
    _read(p, "in zone")
    #: « COPY TRADE »: the ticket holds the plan, nothing sent
    p.click("#oiideas [data-use]")
    p.wait_for_function("() => (document.getElementById('oiprep')||{}).textContent.includes('10.6')")
    ticket = p.inner_text("#oiprep")
    assert "Limit" in ticket and "Place order" in ticket, ticket
    #: NOTHING SENT (R8): no trade written, no order at the exchange — « Place order » is the user's
    from openinterests.orders import manual
    assert manual.live(s.root, "AVAX", s.desk.service._approval_dir) is None and s.entries() == []
    assert manual.draft(s.root, "AVAX")["origin"]["signal"]
    srv.server.shutdown()


def _open(srv, browser, width):
    p = browser.new_page(viewport={"width": width, "height": 900}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiprep")
    _unfold(p)
    return p


@pytest.mark.parametrize("width", (1280, 400))
def test_a_bounce_watching_says_its_band_then_its_contact_s_close(tmp_path, sdk_types, browser, width):
    """W1's Bounce: before its contact, « Touch $a–$b » (the level within the band the engine reads); its potential
    target, the range's other edge."""
    s = scene(tmp_path)
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now, state="watching", scenario="bounce", level="10.0", invalidation="9.9", objective="11.2",
             tolerance="0.1")
    sc.bounce_chart(s.root, now)
    srv = Served(s, tmp_path)
    p = _open(srv, browser, width)
    card = p.inner_text("#oiideas")
    assert "Bounce from $10.000" in card and "Touch $" in card and "Potential target" in card and "$11.200" in card, card
    assert "Copy trade" not in card
    _shot(p, f"asset-bounce-watching-{width}.png")
    srv.server.shutdown()


@pytest.mark.parametrize("width", (1280, 400))
def test_a_ready_with_the_user_s_own_position_shows_the_plan_never_copy_trade(tmp_path, sdk_types, browser, width):
    """W1's « Ready with a position taken during the Watching »: the position's panel in the ticket's place, as served;
    the card its plan, no « Copy trade »; nothing of the position written to the engine's registry."""
    s = scene(tmp_path)
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now, state="watching")
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "9.8", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    s.tn.cycle()
    s.fill_at("10.2")
    s.fill_at("10.5", cycles=1)
    before = sc.registry_bytes(s.root)
    sc.write(s.root, now)
    sc.chart(s.root, now)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    _unfold(p)
    card = p.inner_text("#oiideas")
    assert "Entry zone" in card and "Copy trade" not in card, card
    assert "Close position" in p.inner_text(".dside"), p.inner_text(".dside")
    _shot(p, f"asset-held-{width}.png")
    assert sc.registry_bytes(s.root).startswith(before)
    srv.server.shutdown()


@pytest.mark.parametrize("width", (1280, 400))
def test_a_page_opened_out_of_the_zone_says_it_everywhere_alike(tmp_path, sdk_types, browser, width):
    """The market at 10.30, under the zone 10.40–10.60: the header, the ticket and the card say the same price; the
    card « Out of zone · 1.0 % », muted, nothing offered (UX review of 8f3ff675, finding 1)."""
    s = scene(tmp_path, mark="10.3")
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now)
    sc.chart(s.root, now, close="10.3")
    srv = Served(s, tmp_path)
    p = _open(srv, browser, width)
    card = p.inner_text("#oiideas")
    assert "Out of zone · 1.0 %" in card and "Copy trade" not in card, card
    assert "$10.300" in p.inner_text(".dh") and "$10.300" in p.inner_text("#oiprep")
    _shot(p, f"asset-out-{width}.png")
    srv.server.shutdown()


@pytest.mark.parametrize("width", (1280, 400))
def test_a_page_opened_in_the_zone_offers_copy_trade_which_fills_the_ticket_only(tmp_path, sdk_types, browser, width):
    """The market at 10.50, in the zone 10.40–10.60: « Ready · in zone », « Copy trade »; pressed, the ticket holds the
    plan — a limit at 10.60, the stop and the target — and nothing is sent."""
    from openinterests.orders import manual
    s = scene(tmp_path)
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now)
    sc.chart(s.root, now)
    srv = Served(s, tmp_path)
    p = _open(srv, browser, width)
    card = p.inner_text("#oiideas")
    assert "Ready · in zone" in card and "Copy trade" in card, card
    _shot(p, f"asset-ready-{width}.png")
    p.click("#oiideas [data-use]")
    p.wait_for_function("() => (document.getElementById('oiprep')||{}).textContent.includes('10.600')")
    assert manual.live(s.root, "AVAX", s.desk.service._approval_dir) is None and s.entries() == []
    _shot(p, f"asset-copied-{width}.png")
    srv.server.shutdown()
