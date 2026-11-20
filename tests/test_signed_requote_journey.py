"""« NEW PRICE - CONFIRM AGAIN » IN A REAL BROWSER (Vincent, 2026-11-19): a signed « Place order » re-quoted at its press —
the stack of the scene (`tests/test_orders_enable_journey.stack`) over Hyperliquid's double. The ask moved past the limit
the ticket showed: the pressed button carries the wait, NOTHING reaches Hyperliquid, the block goes from that wait straight
to its new figures — the lines that changed marked, his words, its one press —; a view asked before the press and answered
after it is never drawn over them. That press places the new figures; « Cancel » gives the ticket back, nothing sent."""
from __future__ import annotations

import json
import os
from decimal import Decimal as D

import pytest

from tests.inplace_harness import Held
from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import GO, PLACE, _head, _trading, stack  # noqa: F401
from tests.test_signed_requote import WORDS

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]

MARKET = {"kind": "market", "stop": "10", "target": "12"}
#: EACH STATE OF THE BLOCK AS DRAWN: whether it carries a wait, its line, its press's quote
RECORD = """(() => { window.__st = []; const P = document.querySelector('#oiprep');
  const snap = () => { const g = P.querySelector('.go'), w = P.querySelector('.why');
    const s = JSON.stringify({busy: P.getAttribute('aria-busy') === 'true' || !!P.querySelector('[aria-busy=true]'),
                              why: w ? w.textContent : '', quote: g ? g.dataset.quote || '' : '', button: g ? g.textContent : ''});
    const last = window.__st[window.__st.length - 1]; if (last !== s) window.__st.push(s); };
  snap(); new MutationObserver(snap).observe(P, {subtree: true, childList: true, characterData: true, attributes: true}); })()"""
VIEW = "**/api/asset/view*"


def _book(stack):
    """The Testnet book the desk quotes on (the scene's double, `tests/momentum_testnet_double.Book`)."""
    import inspect
    return inspect.unwrap(stack.desk.service._reader).__self__        # under the read budget's count (`orders.budget`)


def _view_now(p):
    """A view asked now, as the page asks one at its return (`pageshow`)."""
    p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")


def _new_price(stack, browser, width):
    """The ticket open, enabled; the ask moved above its limit; « Place order » pressed — a view asked before the press
    held until after it. `(page, the quote shown, the views held, how many were asked before the press, its states)`."""
    p = _trading(stack, browser, width, MARKET)
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    shown = p.get_attribute(GO, "data-quote")
    with p.expect_response(lambda r: "/api/asset/view" in r.url and "panel" in (r.text() or "")) as got:
        _view_now(p)
    stale = got.value.text()                                     # the ticket as it was before the press
    h = Held(p, VIEW, count=None)
    _view_now(p)                                                 # asked before the press, answered after it
    h.wait(p, 1)
    _book(stack).marks["AVAX"] = D("10.6")                       # the ask above the limit shown (10.5 × 1.002)
    p.evaluate(RECORD)
    shots = os.environ.get("OI_SHOTS")
    if shots:
        p.screenshot(path=f"{shots}/requote-ticket-{width}.png")
    before = len(h.routes)
    p.click(GO)
    #: THE WAIT ON THE PRESSED CONTROL: its spinner and its words, in its own place
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep .go[aria-busy=true]'); return b && "
                        "b.textContent === 'Placing order…' && b.querySelector('.oisp'); })", timeout=15000)
    if shots:
        p.screenshot(path=f"{shots}/requote-wait-{width}.png")
    h.wait(p, before + 1)                                        # the end's view, asked once the press is answered
    h.count = len(h.routes)                                      # the reads after it go through
    h.release(before)
    p.wait_for_function(f"(() => {{ const w = document.querySelector('#oiprep .why'); return w && w.textContent === "
                        f"{json.dumps(WORDS)}; }})", timeout=15000)
    for i in range(before):                                      # the views asked before the press, answered late
        h.answer(i, stale)
    p.wait_for_timeout(600)
    return p, shown, [json.loads(x) for x in p.evaluate("window.__st")]


@pytest.mark.parametrize("width", (1280, 400))
def test_a_new_price_at_the_press_is_shown_in_place_nothing_sent_then_one_press_places_it(stack, browser, width):
    p, shown, seen = _new_price(stack, browser, width)
    #: NOTHING SENT TO HYPERLIQUID: no leverage, no protection, no entry
    assert stack.hl.sent == []
    new = p.get_attribute(GO, "data-quote")
    assert new and new != shown and p.inner_text(GO) == "Place order" and not p.is_disabled(GO)
    #: FROM THE WAIT STRAIGHT TO THE NEW FIGURES: never the ticket shown again, unbusy, nor its quote after them
    first = next(i for i, s in enumerate(seen) if s["busy"])
    drawn = [s for s in seen[first:] if not s["busy"]]
    assert drawn and all(s["why"] == WORDS and s["quote"] == new for s in drawn), seen
    #: THE TRADER'S CONFIRM BLOCK: the lines that changed marked, the former struck
    assert p.locator("#oiprep .hr.chg s").count() >= 1
    assert p.locator("#oiprep .oitoast, .oitoast.no").count() == 0          # said by the block, no toast besides
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/requote-new-price-{width}.png")
    #: ITS ONE PRESS: judged again — the book unchanged since, the new figures placed
    p.click(GO)
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep .go[aria-busy=true]'); return b && "
                        "b.textContent === 'Placing order…'; })", timeout=15000)
    _head(p, "Long")
    lev, prot, entry = [x["action"] for x in stack.hl.sent]
    assert (lev["type"], prot["grouping"], entry["orders"][0]["t"]) == ("updateLeverage", "positionTpsl",
                                                                       {"limit": {"tif": "Ioc"}})
    assert D(entry["orders"][0]["p"]) > D("10.6")                # the new limit, above the ask that moved
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/requote-placed-{width}.png")


def test_cancel_gives_the_ticket_back_in_place_nothing_sent(stack, browser):
    p, shown, _seen = _new_price(stack, browser, 400)
    p.click('#oiprep [data-go="cancel"]')
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .why') && "
                        "document.querySelector('#oiprep').dataset.requote === '1'", timeout=15000)
    assert stack.hl.sent == [] and p.locator("#oiprep .hr.chg").count() == 0
