"""THE ASSET PAGE'S OWN READS AT HYPERLIQUID, BY RESULT (Testnet session of 2026-11-23, 08:14:32–08:16:33: no view drawn for
two minutes after a close, the page's reads failing at Hyperliquid — the browser's console full of refusals). These reads
are the USER'S BROWSER'S, counted by Hyperliquid against the browser's own IP address (its 1 200 a minute) — never the
VPS's. A page following a position reads what its view needs every 15 s and nothing twice: the banner of positions
without a stop drawn from the view that already carries it, no minute's view beside the 15 s one, nothing while the tab
is hidden; a refusal of Hyperliquid (429) or a read that fails is asked again later and later, never every 2 s.

The clock of each page is the browser's fake one (`BrowserContext.clock`), moved a second at a time; each request to
Hyperliquid's `/info` counted with its documented weight (`orders.budget.weight`)."""
from __future__ import annotations

import pytest

from openinterests.orders import budget as B
from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import GO, INFO, PLACE, _head, _trading, stack  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}


def _following(stack, browser):
    """A position held from the asset's page — its block followed —, the context's clock the test's from then on."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=15000)
    p.click(GO)
    _head(p, "Long")
    p.context.clock.install()
    p.reload()
    _head(p, "Long")
    return p


def _tab(p):
    q = p.context.new_page()
    q.goto(p.url)
    _head(q, "Long")
    return q


def _tick(p, ms):
    """The pages' clock moved `ms`: a timer of the page's chart failing on an empty series (its lines blurred) is the
    chart's, not a read — the clock moved on all the same."""
    from playwright.sync_api import Error
    try:
        p.context.clock.run_for(ms)
    except Error:
        pass


def _minute(stack, pages, seconds=60):
    """`(the requests to /info, their weight, the asks of the banner's own route)` while the pages' clock moves `seconds`."""
    asked = []
    for q in pages:
        q.on("request", lambda r: asked.append(r.url) if "/api/orders/nostop" in r.url else None)
    start = len(stack.browser_reads)
    for _ in range(seconds):
        _tick(pages[0], 1000)
        pages[0].wait_for_timeout(40)
    pages[0].wait_for_timeout(500)
    reads = stack.browser_reads[start:]
    return len(reads), sum(B.weight(b) for b in reads), len(asked)


def test_one_tab_following_a_position_reads_its_view_every_15_s_and_nothing_twice(stack, browser):
    p = _following(stack, browser)
    calls, weight, banner = _minute(stack, [p])
    print(f"one tab following a position, a minute: {calls} /info calls, weight {weight}, banner asks {banner}")
    assert banner == 0                                      # the view carries the banner's positions
    assert calls <= 4 * 6 and weight <= 4 * 60              # four views a minute at most, each its own reads


def test_two_tabs_following_a_position_stay_well_under_the_browser_s_minute(stack, browser):
    p = _following(stack, browser)
    q = _tab(p)
    calls, weight, banner = _minute(stack, [p, q])
    print(f"two tabs following a position, a minute: {calls} /info calls, weight {weight}, banner asks {banner}")
    assert banner == 0 and weight <= 2 * 4 * 60 and weight < B.MINUTE // 2


def test_a_hidden_tab_reads_nothing_and_reads_at_once_when_shown_again(stack, browser):
    p = _following(stack, browser)
    p.evaluate("Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'hidden'});"
               "document.dispatchEvent(new Event('visibilitychange'))")
    calls, _weight, _banner = _minute(stack, [p])
    assert calls == 0
    start = len(stack.browser_reads)
    p.evaluate("Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => 'visible'});"
               "document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_timeout(1500)
    assert len(stack.browser_reads) > start


@pytest.mark.parametrize("how", ("429", "aborted"))
def test_a_failed_read_is_not_retried_every_two_seconds(stack, browser, how):
    """Hyperliquid refusing the page's reads (its 429 on the browser's address) or the read failing, from a « Close » on:
    the outcome said (B1), the page's views then asked again later and later — at most four batches of reads in the
    30 s after —, never every 2 s; the position never shown open again."""
    from tests.test_orders_gestures_journey import SHOWN_OPEN
    p = _following(stack, browser)
    tried = []

    def refuse(r):
        if r.request.method == "OPTIONS":
            return r.fulfill(status=204, headers=CORS)
        tried.append(1)
        if how == "429":
            return r.fulfill(status=429, headers=CORS, body="")
        return r.abort()
    p.click('#oiprep [data-go="close"]')
    p.wait_for_selector(".wz .cl")
    p.route(INFO, refuse)
    p.click(".wz .cl")
    for _ in range(20):                                     # the gesture's own steps and its bound (END_WAIT_MS)
        _tick(p, 500)
        p.wait_for_timeout(100)
    assert not stack.hl.position
    del tried[:]
    _minute(stack, [p], seconds=30)
    print(f"{how}: {len(tried)} requests to /info in the 30 s after the close")
    assert len(tried) <= 4 * 4                                  # a batch is up to four reads
    assert not p.evaluate(SHOWN_OPEN)
