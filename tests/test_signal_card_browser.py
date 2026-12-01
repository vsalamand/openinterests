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


def _ticket_at(p) -> tuple:
    """Where the ticket stands: the top of its block and of its « Place order », in the page."""
    return p.evaluate("""() => {const b=document.getElementById('oiprep'),g=b&&b.querySelector('.go');
      const y=e=>Math.round(e.getBoundingClientRect().top+window.scrollY);return [y(b), g?y(g):null];}""")


def _price(s, now, mark):
    """A new capture of the market at `mark` (the price the card judges its zone on, Markets' own)."""
    from openinterests.market import capture
    ctx = {"AVAX": ["2000000", mark, mark, "-0.00001", "50000000"], "BTC": ["30000", "100000", "100000", "0.00001", "3e9"]}
    capture.append(s.root, {"t_ms": now - 30_000, "ctx": ctx, "prev_day": {"AVAX": "10", "BTC": "98000"}})


def _read(p, said):
    p.evaluate("() => window.oiViewRead()")
    p.wait_for_function("t => (document.querySelector('#oiideas')||{}).textContent.includes(t)", arg=said)


@pytest.mark.parametrize("width", (1280, 400))
def test_watching_then_ready_on_the_same_page_the_ticket_never_moves_and_copy_trade_sends_nothing(
        tmp_path, sdk_types, browser, width):
    s = scene(tmp_path)
    now = int(s.desk.clock() * 1000)
    sc.write(s.root, now, state="watching")
    sc.chart(s.root, now)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900}, has_touch=width < 900, is_mobile=width < 900)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiprep")
    p.wait_for_selector("#oiideas .idea.sg1")
    card = p.inner_text("#oiideas")
    assert "Watching" in card and "Trigger" in card and "Copy trade" not in card and "Entry zone" not in card
    watching = _ticket_at(p)
    _shot(p, f"asset-watching-{width}.png")
    #: THE PASS CONFIRMS IT: the same identity, Ready — the page's own read redraws the card in place
    sc.write(s.root, now)
    _read(p, "Ready")
    card = p.inner_text("#oiideas")
    assert "in zone" in card and "Entry zone" in card and "Copy trade" in card, card
    assert _ticket_at(p) == watching
    _shot(p, f"asset-ready-{width}.png")
    #: OUT OF ITS ZONE (the market's price under it): muted, its distance, nothing offered — the ticket where it was
    _price(s, now, "10.3")
    _read(p, "Out of zone")
    card = p.inner_text("#oiideas")
    assert "Out of zone · 1.0 %" in card and "Copy trade" not in card and "in zone" not in card, card
    assert _ticket_at(p) == watching
    _shot(p, f"asset-out-{width}.png")
    _price(s, now, "10.5")
    _read(p, "in zone")
    #: « COPY TRADE »: the ticket holds the plan, nothing sent
    p.click("#oiideas [data-use]")
    p.wait_for_function("() => (document.getElementById('oiprep')||{}).textContent.includes('10.6')")
    ticket = p.inner_text("#oiprep")
    assert "Limit" in ticket and "Place order" in ticket, ticket
    _shot(p, f"asset-copied-{width}.png")
    srv.server.shutdown()
