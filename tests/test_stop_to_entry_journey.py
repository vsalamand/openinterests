"""« MOVE STOP » OF THE +1R MESSAGE, IN A BROWSER (`openinterests-reviews/111-raise-stop`, Vincent, 2026-12-23: « Ok »), on the
signed stack of `tests/test_orders_enable_journey` (AVAX on Hyperliquid's double): `?stop=entry` opens « Move stop »'s
served window filled at the entry the page reads now, once, nothing sent before its Confirm; the price back past the
entry, « Wrong side of the price »; no position, « Position closed »; the stop at the entry, « Stop already moved ».
The captures of each state under `OI_SHOTS` (1280 and 400)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from tests.test_asset_page import browser  # noqa: F401 — the fixture
from tests.test_asset_page_106_lot6b_journey import HELD, SHEET, _shot, _spy
from tests.test_drag_position_stop import _position, _prepares
from tests.test_orders_enable_journey import stack  # noqa: F401 — the fixture
from tests.test_terminal_manage_journey import _free, _toast

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]
SENT_BY_LINK = "/asset/avax/?stop=entry"


def _entry_under_the_price(stack, browser, width):
    """The position held from $10.40, its stop $10, the price $10.50."""
    p = _position(stack, browser, width)
    stack.hl.entry = D("10.4")
    return p


@pytest.mark.parametrize("width", (1280, 400))
def test_the_link_opens_move_stop_filled_at_the_entry_and_its_confirm_moves_it_once(stack, browser, width):
    p = _entry_under_the_price(stack, browser, width)
    spied, sent = _spy(p), _prepares(p)
    p.goto(stack.origin + SENT_BY_LINK)
    p.wait_for_selector(".pm .pin", state="visible", timeout=20000)
    assert p.input_value(".pm .pin") == "10.400" and p.inner_text(".pm h3").startswith("Stop")
    assert "stop=" not in p.url and (width > 900 or p.evaluate(SHEET))
    assert p.evaluate("document.activeElement.className") != "pin"       # a phone's keyboard never over Confirm
    p.wait_for_timeout(700)
    assert spied == [] and stack.hl.sent == []
    _shot(p, f"entry-open-{width}.png")
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated")
    _free(p)
    (move,) = [x["action"] for x in stack.hl.sent]
    assert len(sent) == 1 and sent[0]["gesture"] == "move_stop", sent
    assert D(move["modifies"][0]["order"]["t"]["trigger"]["triggerPx"]) == D("10.4")
    #: AT THE ENTRY: « $0.00 », no sign, the text's colour
    p.wait_for_function("(() => { const e = document.querySelector('#oiprep [data-row=\"stop\"] .hat');"
                        " return e && e.textContent === '$0.00' && e.classList.contains('nil'); })()", timeout=10000)
    _shot(p, f"entry-after-{width}.png")
    #: THE MESSAGE PRESSED AGAIN: said, nothing offered
    p.goto(stack.origin + SENT_BY_LINK)
    _toast(p, "Stop already moved")
    _shot(p, f"entry-already-{width}.png")
    assert p.query_selector(".pm") is None and not p.evaluate("!!window.oiProposal") and len(stack.hl.sent) == 1


@pytest.mark.parametrize("way", ("back", "scrim"))
def test_on_a_phone_the_sheet_left_takes_the_window_and_its_proposal_away(stack, browser, way):
    """Review of f10c7aed, findings 2 and 3: an average entry off the tick says « $0.00 », no sign; the sheet closed by
    the system's back or its scrim, the window and the price proposed gone, the stop in force taken again."""
    p = _position(stack, browser, 400)
    stack.hl.entry = D("10.40003")
    p.goto(stack.origin + SENT_BY_LINK)
    p.wait_for_selector(".pm .pin", state="visible", timeout=20000)
    p.wait_for_timeout(700)
    assert p.inner_text(".pm .pat") == "At the stop $0.00"
    p.evaluate("history.back()") if way == "back" else p.click(".pscrim", position={"x": 200, "y": 20})
    p.wait_for_function(f"!{SHEET} && !document.querySelector('.pm') && !window.oiProposal", timeout=5000)
    assert "/asset/avax/" in p.url and stack.hl.sent == []


@pytest.mark.parametrize("width", (1280, 400))
def test_the_price_back_under_the_entry_holds_move_stop(stack, browser, width):
    p = _position(stack, browser, width)
    stack.hl.entry = D("10.6")
    spied = _spy(p)
    p.goto(stack.origin + SENT_BY_LINK)
    p.wait_for_selector("#oiprep [data-oi-move]", state="visible", timeout=20000)
    assert p.evaluate(HELD) == [True, "Wrong side of the price"] and p.query_selector(".pm") is None
    _shot(p, f"entry-back-{width}.png")
    p.wait_for_timeout(700)
    p.click("#oiprep [data-oi-keep]")
    p.wait_for_function("!window.oiProposal", timeout=3000)
    assert spied == [] and stack.hl.sent == []


@pytest.mark.parametrize("width", (1280, 400))
def test_the_position_gone_is_said_the_page_as_it_opens(stack, browser, width):
    p = _position(stack, browser, width)
    stack.hl.position = D("0")
    p.goto(stack.origin + SENT_BY_LINK)
    _toast(p, "Position closed")
    _shot(p, f"entry-closed-{width}.png")
    assert p.query_selector(".pm") is None and not p.evaluate(SHEET) and stack.hl.sent == []
