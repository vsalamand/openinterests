"""THE SIGNED GESTURES AS THE TRADER SEES THEM, BETWEEN THE PRESS AND THE END (L3 + L4 Testnet scene, 2026-11-18) — the
stack of the scene (`tests/test_orders_enable_journey.stack`) over Hyperliquid's double, each state of the block recorded
as it is drawn (revue-produit-ux §4 bis; `tests/inplace_harness.py` for the reads held).

Vincent's words, the defects: « il y a eu un bref moment où le bloc initial est réapparu après la phase de « place order » »;
« pendant un bref moment lorsque la fenêtre se ferme on voit les anciennes valeurs »; behind « Cancelled » the order block
still shown; « Le bouton n'affichait pas Closing »; « Ça n'aide pas de laisser la fenêtre du stop ouverte pendant le loading
state »; « New orders paused » « peu utile et peu voyant ». The rules: the button — or the row changed — carries the wait;
the page goes from that wait straight to the state read back from Hyperliquid, never through an older one; the end said by
a toast once that state is drawn; no read drawn during a gesture; nothing moves."""
from __future__ import annotations

import json
import time
from decimal import Decimal as D

import pytest

from tests.inplace_harness import Held
from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import GO, PLACE, _head, _trading, stack  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]

#: EACH STATE OF THE BLOCK AS DRAWN: its head, whether something in it carries the wait, its rows; each toast
RECORD = """(() => { window.__st = []; const P = document.querySelector('#oiprep');
  const snap = () => { const h = P.querySelector('.sumh');
    const busy = !!P.querySelector('[aria-busy=true],.oiwait');
    const rows = [...P.querySelectorAll('.hr')].map(r => r.innerText.replace(/\\s+/g, ' ').trim()).join(' | ');
    const s = JSON.stringify({head: h ? h.textContent : 'ticket', busy, rows, button: (P.querySelector('.go') || {}).textContent || '',
                              win: !!document.querySelector('.pm')});
    const last = window.__st[window.__st.length - 1]; if (!last || last.s !== s) window.__st.push({s}); };
  snap(); new MutationObserver(snap).observe(P, {subtree: true, childList: true, characterData: true, attributes: true});
  new MutationObserver(snap).observe(document.body, {childList: true});
  new MutationObserver(() => [...document.querySelectorAll('.oitoast')].forEach(t => { if (!t.dataset.seen) {
    t.dataset.seen = 1; window.__st.push({s: JSON.stringify({toast: t.innerText.replace(/\\s+/g, ' ').trim()})}); } }))
    .observe(document.body, {childList: true}); })()"""


def states(p):
    return [json.loads(x["s"]) for x in p.evaluate("window.__st")]


def after_wait(seen):
    """The states from the first one carrying the wait on."""
    first = next(i for i, s in enumerate(seen) if s.get("busy"))
    return seen[first:]


def held_views(p):
    """Every read of the asset's view from now on held until released — so that the gap between the end of a gesture
    and its read-back is as wide as a slow read makes it."""
    return Held(p, "**/api/asset/view*", count=None)


def release(h):
    for i in range(len(h.routes)):
        h.release(i)
    h.count = 0                                                 # the reads after it go through


def _toasted(p, word):
    p.wait_for_function("[...document.querySelectorAll('.oitoast')].some(t => t.innerText.indexOf("
                        f"{json.dumps(word)}) >= 0)", timeout=30000)


def test_place_order_goes_from_its_wait_straight_to_the_order_on_the_book(stack, browser):
    """A4: never the ticket shown again between « Placing order… » and the order on the book."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.evaluate(RECORD)
    p.click(GO)
    h = held_views(p)
    for _ in range(200):                                        # the sequence ends at Hyperliquid
        if len(stack.hl.sent) == 3:
            break
        p.wait_for_timeout(50)
    p.wait_for_timeout(1500)                                    # its read-back held meanwhile
    release(h)
    _head(p, "Long · order on the book")
    p.wait_for_timeout(300)
    seen = after_wait(states(p))
    assert all(s.get("busy") for s in seen if s.get("head") == "ticket"), seen       # the ticket never back unbusy
    assert seen[-1]["head"] == "Long · order on the book" and not seen[-1]["busy"]


@pytest.mark.parametrize("width", (1280, 400))
def test_modify_order_closes_its_window_at_once_its_row_carries_the_wait_then_the_new_figures_then_the_toast(
        stack, browser, width):
    """L4-1, L4-3: the window closed at Confirm, the Stop row's value a spinner in its place — nothing moves —; then the
    order as Hyperliquid holds it, never the old values after the window closed; then « Order updated »."""
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · order on the book")
    stack.hl.sent.clear()
    exchange = stack.hl.exchange                                # each step held a moment: the wait seen
    stack.hl.exchange = lambda pl: (time.sleep(0.4), exchange(pl))[1]
    box = p.evaluate("(() => { const r = document.querySelector('#oiprep [data-row=stop]').getBoundingClientRect();"
                     " return [r.top + window.scrollY, r.height]; })()")
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", "9,9")
    p.evaluate(RECORD)
    p.click(".pm .pmt .pgo")
    p.wait_for_selector(".pm", state="detached", timeout=1000)  # closed at once, before any step is sent
    assert len(stack.hl.sent) == 0
    assert p.query_selector('#oiprep [data-row="stop"] .oiwait')
    assert p.evaluate("(() => { const r = document.querySelector('#oiprep [data-row=stop]').getBoundingClientRect();"
                      " return [r.top + window.scrollY, r.height]; })()") == box                     # nothing moved
    if __import__("os").environ.get("OI_SHOTS"):
        p.screenshot(path=f"{__import__('os').environ['OI_SHOTS']}/l4-row-wait-{width}.png")
    _toasted(p, "Order updated")
    seen = after_wait(states(p))
    toast = next(i for i, s in enumerate(seen) if s.get("toast"))
    drawn = [s for s in seen[:toast] if "head" in s and not s["busy"]]
    assert drawn and all("$9.9000" in s["rows"] for s in drawn), seen                # never the old stop once waiting
    assert "$9.9000" in p.inner_text("#oiprep")


def test_cancel_order_says_cancelled_once_the_ticket_is_back(stack, browser):
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · order on the book")
    p.evaluate(RECORD)
    p.click('#oiprep [data-go="cancel-order"]')
    h = held_views(p)
    for _ in range(200):
        if stack.hl.resting == {}:
            break
        p.wait_for_timeout(50)
    p.wait_for_timeout(1500)
    release(h)
    _toasted(p, "Cancelled")
    p.wait_for_function(PLACE + "()")
    seen = after_wait(states(p))
    toast = next(i for i, s in enumerate(seen) if s.get("toast"))
    assert all(s.get("busy") for s in seen[:toast] if s.get("head") == "Long · order on the book"), seen
    assert any(s.get("head") == "ticket" for s in seen[:toast])                       # the ticket drawn, then said


def test_the_end_is_said_only_once_a_view_read_after_it_is_drawn_never_on_a_failed_or_outnumbered_one(stack, browser):
    """Codex adversarial review of 757451ef: the end's own read failed, then outnumbered by a newer read — « Cancelled »
    never said over the order still drawn; the wait kept until a view read after the end is drawn."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · order on the book")
    p.click('#oiprep [data-go="cancel-order"]')
    h = held_views(p)
    h.wait(p, 1)                                                # the end's own read
    assert stack.hl.resting == {}
    h.routes[0].fulfill(status=500, content_type="application/json", body="{}")
    h.wait(p, 2)                                                # read again
    p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")       # a newer read
    h.wait(p, 3)
    h.release(1)                                                # the outnumbered one lands
    p.wait_for_timeout(800)
    said = "[...document.querySelectorAll('.oitoast')].some(t => t.innerText.indexOf('Cancelled') >= 0)"
    assert not p.evaluate(said) and p.query_selector("#oiprep [aria-busy=true]")
    assert p.inner_text("#oiprep .sumh") == "Long · order on the book"                 # still the wait, never said
    h.count = 0
    h.release(2)
    _toasted(p, "Cancelled")
    assert p.evaluate(PLACE + "()")                             # the ticket drawn before it was said


def test_a_press_whose_wallet_module_does_not_load_is_given_back_and_the_next_one_places(stack, browser):
    """Codex adversarial review of 01481c05: the wallet's module refused, the press kept its block busy for good — every
    later gesture refused on the page. Now given back at once; the next press loads it again and places. Its key
    unasked meanwhile (no module, no signer): « Place order » unseen (Codex adversarial re-pass on e7eb28ce) — the press
    made by the page's script, as a click that reached it."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.route("**/oi-wallet.js", lambda r: r.abort())
    p.reload()
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.evaluate("delete window.oiWallet")                        # as a page whose module never came
    assert p.evaluate("getComputedStyle(document.querySelector('#oiprep .go')).visibility") == "hidden"
    p.evaluate("document.querySelector('#oiprep .go').click()")
    p.wait_for_function("!document.querySelector('#oiprep[aria-busy=true]') && " + PLACE + "() && "
                        "!document.querySelector('#oiprep .go').disabled", timeout=10000)
    assert stack.hl.sent == []
    p.unroute("**/oi-wallet.js")
    p.click(GO, timeout=20000)                                  # its key asked again, the module loaded: seen
    _head(p, "Long · order on the book")


def test_close_position_keeps_closing_on_its_button_whatever_read_lands_meanwhile(stack, browser):
    """C6: « Closing… » until the ticket is back — a read of the page landing during the close (the minute's, a previous
    gesture's follow-up) never redraws the position under it."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long")
    exchange = stack.hl.exchange
    stack.hl.exchange = lambda pl: (time.sleep(3), exchange(pl))[1]
    p.click('#oiprep [data-go="close"]')
    p.wait_for_selector(".wz .cl")
    p.evaluate(RECORD)
    before = Held(p, "**/api/asset/view*", count=1)
    p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")     # asked before the press
    before.wait(p)
    p.click(".wz .cl")
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep [aria-busy=true]'); return b && "
                        "b.textContent === 'Closing…'; })()", timeout=10000)
    closing = "(() => { const b = document.querySelector('#oiprep [aria-busy=true]'); return b && b.textContent; })()"
    before.release(0)                                           # its answer lands during the close
    p.wait_for_timeout(800)
    assert p.evaluate(closing) == "Closing…"
    p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")     # asked during it
    p.wait_for_timeout(800)
    assert p.evaluate(closing) == "Closing…"
    _toasted(p, "Closed")
    p.wait_for_function(PLACE + "()")
    seen = after_wait(states(p))
    toast = next(i for i, s in enumerate(seen) if s.get("toast"))
    assert all(s.get("busy") for s in seen[:toast] if s.get("head") == "Long"), seen


def test_a_position_without_a_stop_is_said_on_every_page_its_set_stop_leading_to_it(stack, browser):
    """UX-B1 10c: « AVAX position has no stop » under the top bar of every page while it lasts, « Set stop » leading to
    the position's page, its stop's window open; on that page the banner without its button (« Set stop › » is on
    screen, 10); the stop set, the banner gone. (The ticket of another market keeps « New orders paused »:
    `test_orders_desk`.)"""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    stack.hl.position, stack.hl.entry = D("2"), D("10.5")
    for page in ("/", "/asset/btc/"):                           # a common page, another market's page
        p.goto(stack.origin + page)
        p.wait_for_selector(".oiban", timeout=15000)
        assert p.inner_text(".oiban span") == "AVAX position has no stop"
        assert p.get_attribute(".oiban a", "href") == "/asset/avax/#stop" and p.inner_text(".oiban a") == "Set stop"
        if __import__("os").environ.get("OI_SHOTS"):
            p.screenshot(path=f"{__import__('os').environ['OI_SHOTS']}/10c-banner{page.replace('/', '-')}1280.png")
    p.click(".oiban a")
    p.wait_for_selector(".pm .pin", timeout=15000)              # its stop's window, open on the position's page
    assert p.evaluate("location.hash") == "" and "Stop" in p.inner_text(".pm h3")
    assert p.query_selector(".oiban") and not p.query_selector(".oiban a")
    p.fill(".pm .pin", "9,5")
    p.click(".pm .pmt .pgo")
    _toasted(p, "Stop set")
    p.wait_for_selector(".oiban", state="detached", timeout=10000)
