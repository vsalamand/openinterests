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


# -- the trade alerts' links (framing 114-trade-alerts, Vincent, 2026-12-24: « Oui ») --------------------------------------

def _planned(stack, dollars):
    """The loss planned, as the watcher notes it, for the account whose position is shown."""
    from openinterests.account import files as af
    from openinterests.spotting import store
    from openinterests.execution import network
    for folder in af.accounts_with_data(stack.root, network.current()):
        store._replace(folder / store.DIR / store.TRADE_ALERTS,
                       {"AVAX": {"key": "AVAX Long 1", "size": str(stack.hl.position), "entry": str(stack.hl.entry),
                                 "planned": dollars}})


@pytest.mark.parametrize("width", (1280, 400))
def test_the_risk_s_link_fills_move_stop_where_the_size_held_loses_what_was_planned(stack, browser, width):
    p = _entry_under_the_price(stack, browser, width)
    size = stack.hl.position
    _planned(stack, str(D("0.1") * abs(size)))              # 10 cents a token under $10.40
    p.goto(stack.origin + "/asset/avax/?stop=plan")
    p.wait_for_selector(".pm .pin", state="visible", timeout=20000)
    assert p.input_value(".pm .pin") == "10.300" and "stop=" not in p.url and (width > 900 or p.evaluate(SHEET))
    p.wait_for_timeout(700)
    assert stack.hl.sent == []
    _shot(p, f"plan-open-{width}.png")
    p.click(".pm .pmt .pgo")
    _toast(p, "Stop updated")
    (move,) = [x["action"] for x in stack.hl.sent]
    assert D(move["modifies"][0]["order"]["t"]["trigger"]["triggerPx"]) == D("10.3")


def test_the_risk_s_link_without_a_plan_noted_opens_the_page_as_it_is(stack, browser):
    p = _entry_under_the_price(stack, browser, 1280)
    p.goto(stack.origin + "/asset/avax/?stop=plan")
    p.wait_for_selector('#oiprep[data-kind="held"]', timeout=20000)
    p.wait_for_timeout(1500)
    assert p.query_selector(".pm") is None and not p.evaluate("!!window.oiProposal") and stack.hl.sent == []


@pytest.mark.parametrize("width", (1280, 400))
def test_the_missing_stop_s_link_opens_set_stop_on_the_screen(stack, browser, width):
    """On a phone the window opened below the screen; « Remove stop » and the RR of the stop gone were shown."""
    p = _entry_under_the_price(stack, browser, width)
    p.goto("about:blank")
    p.wait_for_timeout(500)
    for k in [k for k, o in stack.hl.resting.items() if o["tpsl"] == "sl"]:
        del stack.hl.resting[k]
    with stack.desk.trading._lock:                          # the reads its page gave a moment ago
        stack.desk.trading._given.clear()
    p.goto(stack.origin + "/asset/avax/#stop")
    p.wait_for_selector(".pm .pin", state="visible", timeout=20000)
    p.wait_for_timeout(700)
    box = p.locator(".pm .pin").bounding_box()
    assert 0 <= box["y"] < p.viewport_size["height"] and (width > 900 or p.evaluate(SHEET))
    assert "Remove stop" not in p.inner_text(".pm") and "RR" not in p.inner_text("#oiprep").split("\n")
    assert stack.hl.sent == []
    _shot(p, f"bare-open-{width}.png")
