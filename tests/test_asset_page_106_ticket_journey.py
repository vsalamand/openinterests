"""THE TICKET OF FRAMING 106, LOT 6, IN A BROWSER (`openinterests-reviews/106-asset-page`, Vincent, 2026-12-21:
« j'adore, bravo. Je valide ! »), on the signed stack of `tests/test_orders_enable_journey` (AVAX on Hyperliquid's
double, mid $10.5):

- the Margin follows the size as it is typed, to the cent: the size × the ticket's price ÷ the leverage;
- over the largest size, the gauge's figure goes on (« 113% » in `down`), the knob held at the end;
- the account's foot says Hyperliquid's Available and Margin used once its account is read;
- on a phone (build rule 13): Long and Short at the bottom while nothing is held, a press choosing that side by the
  ticket's own gesture and opening the ticket as a sheet — no order ever sent by the bar —, closed by Escape; a position
  held, one « Position » button that opens its block as the sheet.

Behaviour only: the column's layout is seen on the captures (`scripts/test_impact_guard.py`)."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal as D

import pytest

from openinterests.app import account_bar
from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_orders_enable_journey import GO, NO_SIZE_YET, PLACE, _trading, stack  # noqa: F401 — the fixture

DRAFT = {"kind": "market", "stop": "10", "target": "12"}


def _ready(p):
    p.wait_for_function(PLACE + "() && !document.querySelector('#oiprep .go').disabled", timeout=20000)


def _text_is(p, sel, want, timeout=10000):
    p.wait_for_function("([s, w]) => { const e = document.querySelector(s); return e && e.textContent.trim() === w; }",
                        arg=[sel, want], timeout=timeout)


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", (1280, 400))
def test_the_margin_and_the_gauge_follow_the_size_typed(stack, browser, width):
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, width, DRAFT)
    _ready(p)
    row = p.locator('#oiprep [data-row="margin"]')
    lev, at = D(row.get_attribute("data-lev")), D(row.get_attribute("data-at"))
    for typed in ("1", "1.5"):
        p.fill("#oiszi", typed)
        want = (D(typed) * at / lev).quantize(D("0.01"), ROUND_HALF_UP)
        _text_is(p, '#oiprep [data-row="margin"] [data-mg]', f"${want:,}")
    #: OVER THE LARGEST SIZE: the figure goes on, in `down`, the knob at the end
    smax = D(p.get_attribute("#oiprep .sgz", "data-smax"))
    big = (smax * D("1.13")).quantize(D("0.01"))
    p.fill("#oiszi", str(big))
    pct = (big * 100 / smax).quantize(D(1), ROUND_HALF_UP)
    assert pct > 100
    _text_is(p, "#oiprep .sgp b", str(pct))
    assert "over" in p.get_attribute("#oiprep .sgz", "class")
    assert p.evaluate("document.querySelector('#oiprep .sgt').style.getPropertyValue('--p')") == "100%"
    p.fill("#oiszi", "1")
    p.wait_for_function("!document.querySelector('#oiprep .sgz').classList.contains('over')")
    assert not stack.hl.sent, "nothing sent by typing"


@pytest.mark.render
@pytest.mark.journey
def test_the_account_s_foot_says_available_and_margin_used(stack, browser):
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 1280, DRAFT)
    _ready(p)
    p.click(GO)
    p.wait_for_selector('#oiprep [data-go="close"]', timeout=45000)
    #: THE DOUBLE STATES ITS POSITION'S MARGIN USED, $1 (`tests/test_orders_relay.Hyperliquid`)
    used = account_bar._usd(D("1"))
    p.wait_for_selector("#oiacc:not([hidden])", timeout=20000)
    _text_is(p, "#oiacc [data-mu]", used, timeout=20000)
    assert p.inner_text("#oiacc [data-av]").startswith("$")


@pytest.mark.render
@pytest.mark.journey
def test_on_a_phone_long_and_short_open_the_ticket_as_a_sheet_then_one_position_button(stack, browser):
    stack.hl.withdrawable = "1000.0"
    p = _trading(stack, browser, 400, DRAFT)
    _ready(p)
    bar = p.locator(".pbar")
    assert bar.is_visible() and bar.locator("button").all_inner_texts() == ["Long", "Short"]
    #: SHORT: the ticket's own side gesture, then the sheet
    bar.locator('[data-pb="short"]').click()
    p.wait_for_function("document.documentElement.classList.contains('oisheet')")
    p.wait_for_function("document.querySelector('#oiprep').classList.contains('sh')", timeout=20000)
    assert p.evaluate("getComputedStyle(document.querySelector('.dright')).position") == "fixed"
    assert p.locator("#oiprep .go").is_visible() and not bar.is_visible()
    p.keyboard.press("Escape")
    p.wait_for_function("!document.documentElement.classList.contains('oisheet')")
    assert bar.is_visible()
    #: LONG again, the sheet's handle closes it
    bar.locator('[data-pb="long"]').click()
    p.wait_for_function("!document.querySelector('#oiprep').classList.contains('sh')", timeout=20000)
    p.click(".dright .phandle")
    p.wait_for_function("!document.documentElement.classList.contains('oisheet')")
    assert not stack.hl.sent, "the bar never sends an order"
    #: A POSITION HELD (its stop and Target left with the side changed: a size alone, R8): one « Position » button,
    #: its block as the sheet
    p.wait_for_function(NO_SIZE_YET, timeout=20000)
    p.fill("#oiszi", "1")
    p.press("#oiszi", "Enter")
    _ready(p)
    p.click(GO)
    p.wait_for_selector('#oiprep [data-go="close"]', state="attached", timeout=45000)
    p.wait_for_function("(() => { const b = document.querySelectorAll('.pbar button');"
                        " return b.length === 1 && b[0].textContent === 'Position'; })", timeout=20000)
    bar.locator("button").click()
    p.wait_for_function("document.documentElement.classList.contains('oisheet')")
    assert p.locator('#oiprep [data-go="close"]').is_visible()
