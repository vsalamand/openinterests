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
import re
import time
from decimal import Decimal as D

import pytest

from tests.inplace_harness import Held
from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import BLANK, GO, PLACE, _head, _trading, stack  # noqa: F401
from tests.test_orders_relay import Hyperliquid

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]

#: EACH STATE OF THE BLOCK AS DRAWN: its head, whether something in it carries the wait, whether it is in the page's
#: loading blur (`blur`), its rows; each toast
RECORD = """(() => { window.__st = []; const P = document.querySelector('#oiprep');
  document.querySelectorAll('.oitoast').forEach(t => { t.dataset.seen = 1; });     // an earlier gesture's, said before
  const snap = () => { const h = P.querySelector('.sumh');
    const busy = !!P.querySelector('[aria-busy=true],.oiwait');
    const rows = [...P.querySelectorAll('.hr')].map(r => r.innerText.replace(/\\s+/g, ' ').trim()).join(' | ');
    const s = JSON.stringify({head: h ? h.textContent : 'ticket', busy, blur: P.classList.contains('oi-view'), rows,
                              button: (P.querySelector('.go') || {}).textContent || '', win: !!document.querySelector('.pm')});
    const last = window.__st[window.__st.length - 1]; if (!last || last.s !== s) window.__st.push({s}); };
  snap(); new MutationObserver(snap).observe(P, {subtree: true, childList: true, characterData: true, attributes: true});
  new MutationObserver(snap).observe(document.body, {childList: true});
  new MutationObserver(() => [...document.querySelectorAll('.oitoast:not(.wait)')].forEach(t => { if (!t.dataset.seen) {
    t.dataset.seen = 1; window.__st.push({s: JSON.stringify({toast: t.innerText.replace(/\\s+/g, ' ').trim()})}); } }))
    .observe(document.body, {childList: true, subtree: true, attributes: true, attributeFilter: ["class"]}); })()"""


def states(p):
    return [json.loads(x["s"]) for x in p.evaluate("window.__st")]


def after_wait(seen):
    """The states from the first one carrying the wait on."""
    first = next(i for i, s in enumerate(seen) if s.get("busy"))
    return seen[first:]


def shown(seen):
    """THE STATES DRAWN OUTSIDE THE PAGE'S LOADING BLUR. A gesture's end whose view is not drawn END_WAIT_MS after it
    (`asset_page`, `oiSigned.end`; Testnet session of 2026-11-23) puts the block in that blur, blurred and inert (what
    the gesture changed no longer shown as it stood), then gives its button back and says the end (`ui.SIGNED_JS`,
    `back`): never the block as it stood before the press, drawn. Nightly proof of 4d2b33b9 (run 46673766632): its
    read-back released 1.5 s after the last step, its view not drawn within END_WAIT_MS of the end: the ticket given back
    under the blur, read as « the ticket shown again »."""
    return [s for s in seen if not s.get("blur")]


def said_over_the_blur(seen, toast):
    """The end said while the block is in the loading blur: the last state drawn before the toast."""
    return [s for s in seen[:toast] if "head" in s][-1].get("blur")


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


@pytest.mark.parametrize("late", (False, True), ids=("read-back", "read-back-past-the-end-s-bound"))
def test_place_order_goes_from_its_wait_straight_to_the_order_on_the_book(stack, browser, late):
    """A4: never the ticket shown again between « Placing order… » and the order on the book, its read-back held 1.5 s
    or past END_WAIT_MS (`late`): then the block in the page's loading blur until it is drawn (`shown`)."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.evaluate(RECORD)
    p.click(GO)
    h = held_views(p)
    for _ in range(200):                                        # the sequence ends at Hyperliquid
        if len(stack.hl.sent) == 3:
            break
        p.wait_for_timeout(50)
    if late:                                                    # its read-back still held at the end's bound
        p.wait_for_selector("#oiprep.oi-view", state="attached", timeout=10000)
    else:
        p.wait_for_timeout(1500)                                # its read-back held meanwhile
    release(h)
    _head(p, "Long · Limit")
    p.wait_for_timeout(300)
    seen = after_wait(states(p))
    assert all(s.get("busy") for s in shown(seen) if s.get("head") == "ticket"), seen  # the ticket never back unbusy
    assert not late or any(s.get("blur") for s in seen if s.get("head") == "ticket"), seen
    last = [s for s in seen if "head" in s][-1]
    assert not last["blur"]
    assert last["head"] == "Long · Limit" and not last["busy"]
    #: ITS PRICE ON THE CHART, NAMED (review 85, Vincent, 2026-12-01: « je ne vois pas l'entry de l'order sur le chart »):
    #: the account's view of a limit resting drew its stop and Target, never its entry
    p.wait_for_function("() => [...document.querySelectorAll('#oichart .oiheld')].some(n => n.textContent === 'Entry')",
                        timeout=10000)
    held = p.evaluate("() => Object.fromEntries(Object.entries(document.getElementById('oichart').oiChart.oiHeld)"
                      ".map(([k, l]) => [k, l.options().price]))")
    assert held == {"Entry": 10.2, "Stop": 10.0, "Target": 12.0}, held


@pytest.mark.parametrize("width", (1280, 400))
def test_modify_order_closes_its_window_at_once_its_row_carries_the_wait_then_the_new_figures_then_the_toast(
        stack, browser, width):
    """L4-1, L4-3: the window closed at Confirm, the Stop row's value a spinner in its place — nothing moves —; then the
    order as Hyperliquid holds it, never the old values after the window closed; then « Order updated »."""
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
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
    drawn = [s for s in shown(seen[:toast]) if "head" in s and not s["busy"]]
    assert drawn or said_over_the_blur(seen, toast), seen
    assert all("$9.9000" in s["rows"] for s in drawn), seen                         # never the old stop once waiting
    #: WAITED FOR, NEVER READ AT AN INSTANT: « Enable trading » reads the page again 0, 2 and 6 s after it (`ui.SIGNED_JS`,
    #: `again`, a `pageshow`), and the session's check masks the whole page meanwhile (`wallet.py`, `recheck`) — its 2 s
    #: one lands with this toast, a few ms in which `innerText` is empty (seen on 90f1b001 as on its successors)
    p.wait_for_function("document.querySelector('#oiprep').innerText.indexOf('$9.9000') >= 0", timeout=5000)


def test_a_new_price_at_the_entry_s_step_shows_the_new_figures_its_protections_removed_in_one_cancel(stack, browser):
    """Framing 66, revision 3: the ask past the confirmed limit once the stop and the Target are placed — the IOC never
    sent, both removed in one cancel; the page as at a press's new price (`AGAIN`): the block's « New price - confirm
    again » with the figures of now and their one « Place order », no toast besides."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    moved, exchange, reader = [False], stack.hl.exchange, stack.desk.service._reader

    def protections_then_the_ask_moves(pl):
        got = exchange(pl)
        if pl["action"].get("grouping") == "positionTpsl":
            moved[0] = True
        return got

    def book(body):
        got = reader(body)
        if moved[0] and body.get("type") == "l2Book":       # the ask above the limit (10.5 × 1.002)
            got = dict(got, levels=[[dict(got["levels"][0][0], px="10.59")], [dict(got["levels"][1][0], px="10.6")]])
        return got
    stack.hl.exchange, stack.desk.service._reader = protections_then_the_ask_moves, book
    p.evaluate(RECORD)
    p.click(GO)
    p.wait_for_function("(() => { const y = document.querySelector('#oiprep .why'); return y && y.textContent === "
                        "'New price - confirm again'; })", timeout=30000)
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep [aria-busy=true]')", timeout=10000)
    p.wait_for_timeout(500)
    kinds = [x["action"].get("grouping") or x["action"]["type"] for x in stack.hl.sent]
    assert kinds[-2:] == ["positionTpsl", "cancel"] and "na" not in kinds, kinds                 # the IOC never sent
    assert len(stack.hl.sent[-1]["action"]["cancels"]) == 2
    assert stack.hl.resting == {} and stack.hl.position == 0
    assert not [s for s in states(p) if s.get("toast")], states(p)             # the block says it, no toast


def test_cancel_order_says_cancelled_once_the_ticket_is_back(stack, browser):
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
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
    p.wait_for_function(BLANK)
    seen = after_wait(states(p))
    toast = next(i for i, s in enumerate(seen) if s.get("toast"))
    assert all(s.get("busy") for s in shown(seen[:toast]) if s.get("head") == "Long · Limit"), seen
    assert any(s.get("head") == "ticket" for s in seen[:toast]) or said_over_the_blur(seen, toast)  # drawn, then said


def test_the_end_is_said_only_once_a_view_read_after_it_is_drawn_never_on_a_failed_or_outnumbered_one(stack, browser):
    """Codex adversarial review of 757451ef: the end's own read failed, then outnumbered by a newer read — « Cancelled »
    never said over the order still drawn; the wait kept until a view read after the end is drawn, or END_WAIT_MS — then
    said, the block in the page's loading blur until a view is drawn (Testnet session of 2026-11-23)."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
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
    assert p.inner_text("#oiprep .sumh") == "Long · Limit"                 # still the wait, never said
    h.count = 0
    h.release(2)
    _toasted(p, "Cancelled")
    #: SAID BY THE RELAY'S ANSWER WITHIN ITS BOUND (Testnet session of 2026-11-23: `oiSigned`'s END_WAIT_MS), NEVER OVER
    #: THE ORDER STILL DRAWN: the ticket drawn by then, or the block in the page's loading blur until it is
    assert p.evaluate(BLANK) or p.evaluate("!!document.querySelector('#oiprep').closest('.oi-view')")
    p.wait_for_function(BLANK, timeout=10000)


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
    _head(p, "Long · Limit")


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
    p.wait_for_function(BLANK)
    seen = after_wait(states(p))
    toast = next(i for i, s in enumerate(seen) if s.get("toast"))
    assert all(s.get("busy") for s in shown(seen[:toast]) if s.get("head") == "Long"), seen


def test_close_position_says_closing_on_the_block_s_button_after_a_read_drawn_while_its_sheet_was_open(stack, browser):
    """C6 again (scene S-A rehearsal, 2026-11-19: Confirm pressed, « Sending to Hyperliquid… » toasted, the block's « Close
    position » unchanged): a position followed every five seconds (lot L5) is drawn again while the Close sheet is open —
    the button the sheet was opened from replaced by an identical one. Its Confirm puts the wait on the button shown."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long")
    exchange = stack.hl.exchange
    stack.hl.exchange = lambda pl: (time.sleep(3), exchange(pl))[1]
    p.click('#oiprep [data-go="close"]')
    p.wait_for_selector(".wz .cl")
    p.evaluate("window.__old = document.querySelector('#oiprep [data-go=\"close\"]')")
    p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")     # the five seconds' read
    p.wait_for_function("!window.__old.isConnected", timeout=10000)                               # drawn under the sheet
    p.click(".wz .cl")
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep [data-go=\"close\"]'); return b && "
                        "b.getAttribute('aria-busy') === 'true' && b.textContent === 'Closing…'; })()", timeout=5000)
    _toasted(p, "Closed")


#: THE TITLE'S WORD BESIDE « AVAX-USD » (asset_page.pill): « Pending », « Long », « Short », or none
PILL = "(() => { const x = document.querySelector('.dh .name .pill'); return x ? x.textContent : ''; })()"


def _pill(p, word, timeout=20000):
    p.wait_for_function(f"{PILL} === {json.dumps(word)}", timeout=timeout)


def test_the_title_s_word_follows_the_block_in_place_pending_long_and_none(stack, browser):
    """Scene S-A rehearsal, 2026-11-19: « PENDING » beside « AVAX-USD » stayed after « Cancel order » succeeded, « LONG »
    after « Close position » — the title drawn at the page's load only. Each view drawn in place draws its word too:
    « Pending » with the order on the book, none once cancelled, « Long » with the position, none once closed."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    assert p.evaluate(PILL) == ""
    p.evaluate("window.__same = 1")
    p.click(GO)
    _head(p, "Long · Limit")
    _pill(p, "")                                              # no word for an order resting (2026-11-21)
    p.click('#oiprep [data-go="cancel-order"]')
    p.wait_for_function(BLANK, timeout=30000)
    _pill(p, "")
    from openinterests.orders import manual
    from openinterests.account import files as af
    from tests.test_orders_enable_journey import B
    with af.account(B):
        manual.save_draft(stack.root, "AVAX", {"kind": "market", "stop": "10", "target": "12"}, now_ms=int(time.time() * 1000))
    p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long", timeout=45000)        # a market order opened and read back: 20 s ran out twice under CI load
    _pill(p, "Long")
    p.click('#oiprep [data-go="close"]')
    p.click(".wz .cl")
    _toasted(p, "Closed")
    _pill(p, "")
    assert p.evaluate("window.__same") == 1                                                  # in place, never reloaded


@pytest.mark.parametrize("width", (1280, 400))
def test_a_position_without_a_stop_says_set_stop_on_its_line_on_every_page_leading_to_it(stack, browser, width):
    """Framing 74, lot 1 (Vincent's decision of 2026-11-27: the banner « AVAX position has no stop » removed): on every
    page the top bar's positions button — their number and P&L, nothing else —, a click listing them, the line of a
    position without a stop saying « Set stop »; on an asset's page, another market's, its Positions tab the account's,
    open, the same line. « Set stop » opens its stop's window there, over the line (framing 74, lot 3 — until then the
    position's page, `#stop`); the stop set, the line says it. On a phone, the page's title gives its place to Available
    and the button (decision of 2026-11-27)."""
    p = _trading(stack, browser, width, {"kind": "market", "stop": "10", "target": "12"})
    row = '.bpanel[data-panel="Positions"] ' + ('.cpl' if width >= 900 else '.apr') + '[data-coin="AVAX"]'
    #: THE TRADING PAGE'S LAST VIEW LANDED AND THE PAGE GONE BEFORE THE CLEAR: its view after enabling posts the flat
    #: account's reads to the desk (`oiOwnRead`, `Trading.shown`); one landing after the clear refilled `_given` for
    #: GIVEN_MS and the bar drew no position (full proof of 8eb43a37, run 47911998723, [400]; CI of #1625). The page
    #: never goes network-idle (it reads on a timer): it is left, then a post the desk already received ends
    p.goto("about:blank")
    p.wait_for_timeout(500)
    stack.hl.position, stack.hl.entry = D("2"), D("10.5")
    #: THE POSITION OPENED ELSEWHERE, AFTER THE READS ITS PAGES GAVE: the bar answers from them up to GIVEN_MS (the
    #: read budget, #1445) — their minute passed here, as for a page opened a minute later
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    #: CRITERION 4: Markets, Watchlist, Portfolio and another market's page
    for page in ("/", "/watchlist/", "/portfolio/", "/asset/btc/"):
        p.goto(stack.origin + page)
        try:
            p.wait_for_selector(".top .posb", timeout=15000)
        except Exception as e:
            #: SAID WHERE AND WHAT, if it ever times out again (CI of #1625, run 46734719370, [400], cause not proven:
            #: it passes on this Mac): the page asked, the address reached and the top bar as it stood
            top = p.evaluate("(() => { const t = document.querySelector('.top'); return t ? t.outerHTML : 'no .top'; })()")
            raise AssertionError(f"no positions button on {page} (at {p.url}): {top[:1500]}") from e
        assert " ".join(p.inner_text(".top .posb").split()).startswith("1 position " if width >= 900 else "1 ")
        assert not p.is_visible(".top .ttl")
        #: NO BANNER SHOWN: the asset page carries the script that swaps the spotting banners (#1748), never one
        assert p.inner_text(".top .avl i") == "Available" and p.locator(".oiban").count() == 0
        assert "stop" not in p.inner_text(".top .oiacc").lower()               # count and P&L only (2026-11-27)
        p.click(".top .posb")
        #: THE BUTTON'S LIST A LINK TO THE ASSET, NO GESTURE IN IT (framing 88, C21): « Set stop » on the asset's page
        line = '.cpop[data-of="oipos"] a.apl[data-coin="AVAX"]'
        p.wait_for_selector(line)
        assert p.get_attribute(line, "href") == "/asset/avax/" and not p.query_selector(line + " [data-lg]")
        if __import__("os").environ.get("OI_SHOTS"):
            p.screenshot(path=f"{__import__('os').environ['OI_SHOTS']}/74-positions{page.replace('/', '-')}{width}.png")
        p.keyboard.press("Escape")
        if page == "/asset/btc/":
            if width < 900:                                     # a phone opens on its chart (framing 106)
                p.click('.dtabs3 [data-pt="pos"]')
                p.click('.btabs [data-tab="Positions"]')
            assert p.get_attribute('.btabs [data-tab="Positions"]', "class") == "on"
            assert p.query_selector(f'{row} .setstp[data-lg="stop"]')
    #: ON A COMPUTER THE RIGHT COLUMN'S ROW, ITS GESTURES BEHIND ITS « ⋯ » (framing 90, C26); ON A PHONE ITS CARD
    if width >= 900:
        p.click('.btabs [data-tab="Positions"]')                # its table, closed at the window's foot (the fixed frame)
        p.click(f"{row} .lgm summary")
    p.click(f'{row} .setstp[data-lg="stop"]')
    p.wait_for_selector(".pm .pin", timeout=15000)              # its stop's window, open here, over the line
    assert p.evaluate("location.pathname") == "/asset/btc/"
    assert "Stop" in p.inner_text(".pm h3")
    p.fill(".pm .pin", "9,5")
    p.click(".pm .pmt .pgo")
    _toasted(p, "Stop set")
    p.wait_for_selector(f'{row} .setstp[data-lg="stop"]', state="detached", timeout=10000)
    if width >= 900:
        assert float(p.get_attribute(f'{row} [data-lg="move_stop"]', "data-v")) == 9.5
    else:
        assert "$9.5" in p.inner_text(row)


class _GoogleOrder(Hyperliquid):
    """The double, its account holding one limit resting on the builder's dex xyz: GOOGL, a buy at 172.50."""

    def info(self, body):
        if body["type"] == "frontendOpenOrders" and body.get("dex") == "xyz":
            return [{"coin": "xyz:GOOGL", "oid": 9001, "cloid": None, "side": "B", "limitPx": "172.5", "sz": "5.0",
                     "origSz": "5.0", "timestamp": 0, "isTrigger": False, "isPositionTpsl": False, "reduceOnly": False,
                     "orderType": "Limit", "triggerPx": "0.0"}]
        return super().info(body)


@pytest.mark.parametrize("width", (1280, 400))
def test_an_order_alone_on_xyz_is_in_the_top_bar_and_its_line_leads_to_its_asset(stack, browser, width):
    """Framing 88, C21 (Vincent, 2026-12-08: « si j'ai un ordre en attente sur Google et qu'il est toujours pas passé,
    j'aimerais pouvoir avoir un endroit rapide pour voir que j'en ai un et aller sur la page »): no position, one limit
    resting on xyz — the button says « 1 order », its list « Open orders », the order's line « Buy », « Limit
    $172.50 », a link to its asset's page, which it opens. ITS MARK SMALL (« juste ajouter le mark price en petit »), from
    the xyz dex's own prices, on a page that is not the asset's (Home): the page asks that dex's stream once the line is
    drawn (`ui.LIVE_JS`, `subDex`), its price put in place."""
    p = _trading(stack, browser, width, {"kind": "market", "stop": "10", "target": "12"})
    p.goto("about:blank")
    p.wait_for_timeout(500)
    stack.hl.__class__ = _GoogleOrder
    with stack.desk.trading._lock:
        stack.desk.trading._given.clear()
    subs = []

    def prices(ws):
        """Hyperliquid's stream, its prices: xyz's when that dex's `allMids` is asked — the page's own subscription."""
        def on(m):
            d = json.loads(m)
            sub = d.get("subscription") or {}
            if d.get("method") == "subscribe" and sub.get("type") == "allMids":
                subs.append(sub.get("dex", ""))
                mids = {"xyz:GOOGL": "176.27"} if sub.get("dex") == "xyz" else {"AVAX": "10.5"}
                ws.send(json.dumps({"channel": "allMids", "data": {"mids": mids}}))
        ws.on_message(on)
    p.context.route_web_socket(re.compile(r"^wss://api\.hyperliquid-testnet\.xyz/ws$"), prices)
    p.goto(stack.origin + "/")
    p.wait_for_selector(".top .posb", timeout=15000)
    assert " ".join(p.inner_text(".top .posb").split()) == "1 order"   # on a phone too: a count alone reads as positions
    p.click(".top .posb")
    line = '.cpop[data-of="oipos"] a.apl[data-coin="xyz:GOOGL"]'
    p.wait_for_selector(line)
    assert p.inner_text('.cpop[data-of="oipos"] .aplh') == "Open orders"
    assert [p.inner_text(line + x) for x in (" .apln .pos", " .aplf i", " .aplf b")] == ["Buy", "Limit", "$172.50"]
    assert " ".join(p.inner_text(line + " .apln b").split()) == "GOOGL xyz"
    p.wait_for_function(f"(() => {{ const e = document.querySelector({json.dumps(line + ' .apln em')});"
                        " return e && e.textContent === '$176.27'; })()", timeout=10000)
    assert "xyz" in subs
    if __import__("os").environ.get("OI_SHOTS"):
        p.screenshot(path=f"{__import__('os').environ['OI_SHOTS']}/c21-order-alone-{width}.png")
    p.click(line)
    p.wait_for_function("location.pathname === '/asset/xyz-googl/'", timeout=10000)


#: THE TICKET'S BUTTONS THE GESTURE'S TOAST COVERS, as drawn: none (Vincent: « a message never shifts an element » —
#: covering the action just used is not acceptable either)
COVERED = """(() => { const ts = [...document.querySelectorAll('.oitoast')].slice(-1).map(t => t.getBoundingClientRect());
  return [...document.querySelectorAll('#oiprep button, #oiprep [data-menu]')].filter(b => {
    const r = b.getBoundingClientRect(); return r.width && r.height && ts.some(t => r.left < t.right && r.right > t.left
      && r.top < t.bottom && r.bottom > t.top); }).map(b => b.textContent.trim()); })()"""


@pytest.mark.parametrize("width,height", ((1280, 900), (1440, 760), (400, 860)))
def test_a_toast_never_covers_the_ticket_s_buttons(stack, browser, width, height):
    """« Cancelled » drawn over « Place order » for its four seconds (the Testnet rehearsal of 2026-11-18): every toast
    placed where no button of the ticket is — the one just pressed first."""
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.set_viewport_size({"width": width, "height": height})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.evaluate("document.querySelector('#oiprep .go').scrollIntoView({block: 'end'})")
    p.click(GO)
    _head(p, "Long · Limit")
    p.evaluate("document.querySelector('#oiprep [data-go=cancel-order]').scrollIntoView({block: 'end'})")
    p.click('#oiprep [data-go="cancel-order"]')
    _toasted(p, "Cancelled")
    p.wait_for_function(BLANK)
    if __import__("os").environ.get("OI_SHOTS"):
        p.screenshot(path=f"{__import__('os').environ['OI_SHOTS']}/toast-cancelled-{width}.png")
    assert p.evaluate(COVERED) == []


#: EVERY TOAST AS IT IS SEEN, its element numbered: its class and its words
TOASTS = """(() => { window.__toasts = []; let n = 0; const seen = () => [...document.querySelectorAll('.oitoast')].forEach(t => {
    if (!t.dataset.n) t.dataset.n = ++n; const x = {n: +t.dataset.n, wait: t.classList.contains('wait'),
      no: t.classList.contains('no'), text: t.innerText.replace(/\\s+/g, ' ').trim(), at: performance.now()};
    const last = window.__toasts.filter(y => y.n === x.n).pop();
    if (!last || last.wait !== x.wait || last.text !== x.text) window.__toasts.push(x); });
  window.__pressed = 0; document.addEventListener('click', () => { window.__pressed = performance.now(); }, true);
  new MutationObserver(seen).observe(document.body, {childList: true, subtree: true, characterData: true,
                                                     attributes: true, attributeFilter: ['class']}); })()"""


@pytest.mark.parametrize("width", (1280, 400))
def test_one_toast_carries_the_wait_at_once_then_turns_into_the_outcome(stack, browser, width):
    """Vincent, 2026-11-18: « faire comprendre à l'utilisateur qu'une action est en cours, afin qu'il n'ait pas
    l'impression de lenteur et de bug » — Hyperliquid's pattern: at the press, within 100 ms, the button's wait and ONE
    toast, its spinner and « Sending to Hyperliquid… »; that same toast then says the outcome — « Order placed »,
    « Order updated », « Cancelled » —, never a second one."""
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    exchange = stack.hl.exchange
    stack.hl.exchange = lambda pl: (time.sleep(0.3), exchange(pl))[1]
    p.evaluate(TOASTS)
    for press, said in ((lambda: p.click(GO), "Order placed"),
                        (lambda: (p.click('#oiprep [data-menu="stop"]'), p.fill(".pm .pin", "9,9"),
                                  p.click(".pm .pmt .pgo")), "Order updated"),
                        (lambda: p.click('#oiprep [data-go="cancel-order"]'), "Cancelled")):
        p.evaluate("window.__toasts = []; document.querySelectorAll('.oitoast').forEach(t => t.remove())")
        press()
        p.wait_for_function("window.__toasts.length > 0", timeout=2000)
        first = p.evaluate("window.__toasts[0].at - window.__pressed")
        assert first < 100 and p.evaluate("window.__toasts[0]")["wait"]
        assert p.evaluate("window.__toasts[0].text") == "Sending to Hyperliquid…"
        assert p.query_selector("#oiprep [aria-busy=true], #oiprep .oiwait")             # the press's own wait
        _toasted(p, said)
        seen = p.evaluate("window.__toasts")
        assert {x["n"] for x in seen} == {seen[0]["n"]}, seen                           # never a second toast
        assert seen[-1]["text"] == said and not seen[-1]["wait"] and not seen[-1]["no"]
        p.wait_for_function("!document.querySelector('#oiprep [aria-busy=true]')", timeout=10000)


@pytest.mark.parametrize("width", (1280, 400))
def test_a_stop_triggered_in_part_is_said_once_its_account_read_by_the_page_a_late_answer_never_drawn(stack, browser,
                                                                                                     width):
    """Lot L5 (UX-B1 20; mandate §4.3, §6.5): a position held, the page follows it every few seconds, its account read by
    the page at Hyperliquid — the server reads none of it outside a gesture. Its stop triggered and sold a part: one toast
    « Stop triggered · 1.2 of 2 AVAX sold », the rest « Set stop › », the banner without its button; a view asked before,
    answered after, never drawn over it."""
    p = _trading(stack, browser, width, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long")
    p.wait_for_timeout(1000)
    server, b = [], "0x" + "b7" * 20
    stack.hl.info = lambda body: (server.append(body), type(stack.hl).info(stack.hl, body))[1]
    p.evaluate("window.__t = []; new MutationObserver(m => m.forEach(r => r.addedNodes.forEach(n => {"
               " if (n.classList && n.classList.contains('oitoast')) window.__t.push(n.innerText); })))"
               ".observe(document.body, {childList: true})")
    old = Held(p, "**/api/asset/view*")                         # the next refresh, its reads made before the trigger
    old.wait(p)
    (cl,) = [o["c"] for o in stack.hl.resting.values() if o.get("tpsl") == "sl"]
    stack.hl.status = {cl: {"status": "order", "order": {"status": "filled", "order": {"oid": 501, "cloid": cl,
                                                                                         "origSz": "2", "sz": "0.0"}}}}
    stack.hl.fills, stack.hl.resting, stack.hl.position = [{"coin": "AVAX", "oid": 501, "sz": "1.2"}], {}, D("0.8")
    _toasted(p, "Stop triggered")
    assert "1.2 of 2 AVAX sold" in p.inner_text(".oitoast.no")
    p.wait_for_function("document.querySelector('#oiprep [data-row=stop]').innerText.indexOf('Set stop') >= 0")
    #: ITS LINE IN THE ACCOUNT'S POSITIONS SAYS « SET STOP » (framing 74, lot 1: the banner gone)
    p.wait_for_selector('.bpanel[data-panel="Positions"] .apr[data-coin="AVAX"] .setstp[data-lg="stop"]', state="attached", timeout=10000)
    if __import__("os").environ.get("OI_SHOTS"):
        p.screenshot(path=f"{__import__('os').environ['OI_SHOTS']}/20-stop-triggered-{width}.png", full_page=width < 900)
    old.release(0)                                             # the stop still active in its reads: never drawn
    p.wait_for_timeout(6000)                                   # and one refresh more: said once
    assert "Set stop" in p.inner_text("#oiprep [data-row=stop]")
    assert p.evaluate("window.__t.filter(t => t.indexOf('Stop triggered') >= 0).length") == 1
    assert [x for x in server if b in json.dumps(x)] == [] and any(b in json.dumps(x) for x in stack.browser_reads)


#: THE POSITION SHOWN OPEN: the block of a position held, readable (not in the page's loading blur, `oi-view`)
SHOWN_OPEN = ("(() => { const P = document.querySelector('#oiprep'); return !!P && P.dataset.kind === 'held' && "
              "!P.closest('.oi-view'); })()")


@pytest.mark.parametrize("how", ("429", "aborted"))
def test_a_gesture_end_is_said_when_no_view_can_be_drawn(stack, browser, how):
    """THE GESTURE'S OUTCOME IS THE RELAY'S ANSWER (Testnet session of 2026-11-23, 08:14:32–08:16:33: the close relayed
    « Closed », then no view drawn for two minutes — every read of the page at Hyperliquid failing — and « Closing… » on
    its button all that time): the page's reads at Hyperliquid refused from the Confirm on; within 5 s of the close at
    Hyperliquid, « Closed » said, the button no longer « Closing… », the position no longer shown open."""
    from tests.test_orders_enable_journey import INFO
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long")
    p.click('#oiprep [data-go="close"]')
    p.wait_for_selector(".wz .cl")
    cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}
    p.route(INFO, (lambda r: r.fulfill(status=429, headers=cors, body="")) if how == "429" else (lambda r: r.abort()))
    stack.ws_refuse = "429" if how == "429" else "abort"    # its stream's posts likewise (lever W)
    p.click(".wz .cl")
    for _ in range(300):
        if not stack.hl.position:
            break
        p.wait_for_timeout(20)
    assert not stack.hl.position
    _toasted_within = ("[...document.querySelectorAll('.oitoast')].some(t => t.innerText.indexOf('Closed') >= 0) && "
                       "!document.querySelector('#oiprep [aria-busy=true]') && !" + SHOWN_OPEN)
    p.wait_for_function(_toasted_within, timeout=5000)
    assert "Closing…" not in p.inner_text("#oiprep")


def test_a_read_older_than_the_outcome_landing_after_it_never_shows_the_position_again(stack, browser):
    """A VIEW ASKED BEFORE THE CLOSE, ANSWERED AFTER « Closed »: its answer — the position as it stood — is never drawn
    over the outcome. The page's reads at Hyperliquid refused from the Confirm on; « Closed » said; the old view then
    lands: the position still not shown open."""
    from tests.test_orders_enable_journey import INFO
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long")
    p.click('#oiprep [data-go="close"]')
    p.wait_for_selector(".wz .cl")
    old = Held(p, "**/api/asset/view*", count=1)
    p.evaluate("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")     # asked before
    old.wait(p)
    cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}
    p.route(INFO, lambda r: r.fulfill(status=429, headers=cors, body=""))
    stack.ws_refuse = "429"                                 # its stream's posts likewise (lever W)
    p.click(".wz .cl")
    p.wait_for_function("[...document.querySelectorAll('.oitoast')].some(t => t.innerText.indexOf('Closed') >= 0) && !"
                        + SHOWN_OPEN, timeout=8000)
    old.release(0)                                              # the old read lands, the position as it stood
    p.wait_for_timeout(1500)
    assert not p.evaluate(SHOWN_OPEN)
