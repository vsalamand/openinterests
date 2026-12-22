"""THE TICKET FILLED FROM THE EVENT, IN A BROWSER (epic-spotting-notifications, story 7.3; screens validated in
openinterests-reviews/95-spotting-notifications, `asset-event`, `asset-filled`, `asset-stop-passed`, and
96-value-measure, `spot-ended-at-press`), on the signed stack of `tests/test_orders_enable_journey` (AVAX at
Hyperliquid's double, mid $10.5), at 1280 and 400 px:

- a live event's card above Long / Short, « Set Long stop & target »; its stop already passed: one neutral line, the
  button kept, nothing written, nothing under the card moved;
- the event the ticket can use: one press sets Stop and Target, the size follows, the button hidden — no order sent;
- an event the last close ended while `live.json` still names it: the press reads « Ended » with its end, the button's
  place kept empty at its height, no toast, nothing under the card moved, nothing written."""
from __future__ import annotations

import os
import time
from decimal import Decimal as D

import pytest

from openinterests.account import files as af
from openinterests.market import daily_cache, kept_candles
from openinterests.orders import manual
from openinterests.spotting import detect as dt
from openinterests.spotting import fill as sf
from openinterests.spotting import live, store
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_orders_enable_journey import B, GO, _trading, stack  # noqa: F401 — the fixture

H, DAY = dt.H, dt.DAY
CARD, BUTTON = "#oiprep .spc", "#oiprep .spc [data-spotfill]"


def _k(t, o, h, low, c):
    return {"t": t, "o": D(o), "h": D(h), "l": D(low), "c": D(c), "v": D(1)}


def _market(root, now):
    """Seventy closed Daily candles: PDL $10.2, PDH $11.2 yesterday, every other day $9–$12."""
    today = now // DAY
    rows = [_k(d * DAY, "10.5", "12.0", "9.0", "10.5") for d in range(today - 70, today)]
    rows[-1] = _k((today - 1) * DAY, "10.5", "11.2", "10.2", "10.5")
    daily_cache._save(root, "AVAX", from_day=today - 70, to_day=today, full_day=today, rows=rows)


def _event(root, now, *, low, at=None, later=()):
    """A sweep of PDL $10.2 on AVAX at the close `at` (this hour's by default), its candle's low `low`, kept with the
    `later` candles, written to the store and to `live.json` as the run writes them."""
    close = now // H * H if at is None else at
    e = {"id": dt.event_id("AVAX", dt.RECLAIM, ["PDL"], close), "coin": "AVAX", "kind": dt.RECLAIM,
         "levels": [{"name": "PDL", "price": "10.2"}], "close_ms": close, "close": "10.3", "extreme": low,
         "move": dt.UP, "mean_rate": None, "bridged_hour_ms": None}
    store.write_events(root, [e])
    kept_candles._save(root, "AVAX", "1h", [_k(close - H, "10.4", "10.45", low, "10.3"), *later], close - 30 * DAY)
    live.write(root, now // H * H, {"AVAX": {"id": e["id"], "kind": e["kind"], "close_ms": close}})
    return e


def _shot(p, name, width):
    shots = os.environ.get("OI_SHOTS")
    if shots:
        p.screenshot(path=f"{shots}/{name}-{width}.png")


def _open_ticket(p, width):
    """The ticket in reach: on a phone, Long at the bottom opens it as a sheet (build rule 13)."""
    if width < 900:
        p.locator('.pbar [data-pb="long"]').click()
        p.wait_for_function("document.documentElement.classList.contains('oisheet')")
        #: THE SHEET TAKES TAPS: its 400 ms guard against the opening tap ended (framing 106, lot 6, `pguard`)
        p.wait_for_function("!document.querySelector('.dright.pguard')")


def _card(p, event_id, timeout=20000):
    p.wait_for_function("id => { const c = document.querySelector('#oiprep .spc'); return c && c.dataset.spot === id; }",
                        arg=event_id, timeout=timeout)


def _tap(p, sel):
    """A finger's press where the button is drawn — never Playwright's `click`, which first scrolls the sheet to bring
    the button « into view », a move no tap makes, and the place measured under the card would be its own."""
    #: FOUND AND MEASURED IN ONE STEP: the ticket drawn again between the two (a view answered meanwhile), Playwright's
    #: `bounding_box` measured the button replaced, and answered None (full proof 51171953162)
    x, y = p.wait_for_function("""s => { const e = document.querySelector(s), r = e && e.getBoundingClientRect();
        return r && r.width && r.height ? [r.x + r.width / 2, r.y + r.height / 2] : null; }""", arg=sel, timeout=15000).json_value()
    p.mouse.click(x, y)


def _top(p, sel):
    return p.evaluate("s => document.querySelector(s).getBoundingClientRect().top", sel)


def _height(p, sel):
    """Measured in one step too: never a node the ticket's next view replaced."""
    return p.evaluate("s => document.querySelector(s).getBoundingClientRect().height", sel)


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.real_account
@pytest.mark.parametrize("width", (1280, 400))
def test_the_event_s_button_fills_the_ticket_says_a_passed_stop_and_an_end(stack, browser, width):
    root, now = stack.root, int(time.time() * 1000)
    _market(root, now)
    #: 1. THE STOP ALREADY PASSED: the candle's low $10.6 over the price, the Long's stop $10.599
    passed = _event(root, now, low="10.6")
    p = _trading(stack, browser, width, {"kind": "market", "stop": "10", "target": "12"})
    _card(p, passed["id"])
    _open_ticket(p, width)
    assert p.inner_text(BUTTON) == "Set Long stop & target"
    assert p.inner_text("#oiprep .spc .spl") == "Swept PDL $10.200"
    with af.account(B):
        before = manual.draft(root, "AVAX")
    under = _top(p, "#oiprep .lsx")
    _shot(p, "asset-event", width)
    _tap(p, BUTTON)
    p.wait_for_selector(".oitoast.info", timeout=15000)
    assert p.inner_text(".oitoast.info b") == "Price passed the stop $10.599"
    assert "unchanged" not in p.inner_text(".oitoast.info").lower()
    _shot(p, "asset-stop-passed", width)
    assert p.is_visible(BUTTON) and _top(p, "#oiprep .lsx") == under
    with af.account(B):
        assert manual.draft(root, "AVAX") == before
    #: 2. THE EVENT THE TICKET CAN USE: Stop $10.149, Target PDH $11.2, the size its own rule's, the button hidden
    usable = _event(root, now, low="10.15")
    p.reload()
    _card(p, usable["id"])
    _open_ticket(p, width)
    #: THE BUTTON SAYS THE SIDE THE TICKET DRAWS (contract `ticket_fill`; adversarial review of 9034205d, D2): Short
    #: chosen, « Set Short » at once and once saved; Long again, « Set Long »
    for side, word in (("short", "Short"), ("long", "Long")):
        with p.expect_response(lambda r: r.url.endswith("/api/asset/prepare")):
            _tap(p, f'#oiprep .lsx [data-set="direction"][data-v="{side}"]')
            assert p.inner_text(BUTTON) == f"Set {word} stop & target"
        p.wait_for_function("w => { const b = document.querySelector('#oiprep .spc [data-spotfill]');"
                            " return b && b.textContent === 'Set ' + w + ' stop & target'; }", arg=word)
        assert p.get_attribute(BUTTON, "data-side") == side
    _tap(p, BUTTON)
    p.wait_for_function("(() => { const s = document.querySelector('#oiprep [data-menu=\"stop\"].eb');"
                        " return s && s.dataset.v === '10.149'; })", timeout=20000)
    assert p.get_attribute('#oiprep [data-menu="stop"]', "data-v") == "10.149"
    assert p.get_attribute('#oiprep [data-menu="target"]', "data-v") == "11.2"
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep .go');"
                        " return b && b.textContent === 'Place order'; })", timeout=20000)
    assert not p.is_visible(BUTTON) and p.locator(BUTTON).count() == 1
    assert p.locator(".oitoast").count() == 0 or "passed" not in p.inner_text(".oitoast >> nth=-1")
    _shot(p, "asset-filled", width)
    assert not stack.hl.sent, "the button never sends an order"
    #: 3. ENDED AT THE PRESS: the sweep an hour ago, the last close back under PDL, `live.json` still naming it
    close = now // H * H - H
    ended = _event(root, now, low="10.15", at=close, later=[_k(close, "10.3", "10.35", "10.0", "10.1")])
    with af.account(B):
        manual.drop_draft(root, "AVAX")
    p.reload()
    _card(p, ended["id"])
    _open_ticket(p, width)
    with af.account(B):
        before = manual.draft(root, "AVAX")
    height, under = _height(p, BUTTON), _top(p, "#oiprep .lsx")
    toasts = p.locator(".oitoast").count()
    _tap(p, BUTTON)
    p.wait_for_selector("#oiprep .spc .spb.gap", state="attached", timeout=15000)
    assert p.inner_text("#oiprep .spc .spt") == f"Ended {sf.end_text(close + H, int(time.time() * 1000))}"
    assert p.locator(BUTTON).count() == 0
    assert _height(p, "#oiprep .spc .spb.gap") == height
    assert _top(p, "#oiprep .lsx") == under and p.locator(".oitoast").count() == toasts
    _shot(p, "spot-ended-at-press", width)
    with af.account(B):
        assert manual.draft(root, "AVAX") == before
    assert not stack.hl.sent
