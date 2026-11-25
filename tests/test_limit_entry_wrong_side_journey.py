"""A LIMIT ENTRY ON THE WRONG SIDE OF THE PRICE, REFUSED IN A REAL BROWSER (Mainnet, 2026-11-25; Vincent: « il faut
refuser un limit buy s'il ne correspond à ce qui est voulu par le user »): the signed ticket of the scene's stack
(`tests/test_orders_enable_journey.stack`), its limit on the wrong side of the price — its one sentence above « Place
order », greyed; nothing reaches Hyperliquid. The BTC shape (a buy above the price) and the AAVE shape (a sell under
it)."""
from __future__ import annotations

import json
import os

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import GO, _trading, stack  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]

SHAPES = {"buy": ({"kind": "limit", "entry": "11", "stop": "10", "target": "12"}, "A buy limit sits below the price."),
          "sell": ({"direction": "short", "kind": "limit", "entry": "10", "stop": "11", "target": "9"},
                   "A sell limit sits above the price.")}


@pytest.mark.parametrize("shape", ("buy", "sell"))
@pytest.mark.parametrize("width", (1280, 400))
def test_the_ticket_says_why_and_place_order_stays_greyed(stack, browser, width, shape):
    draft, words = SHAPES[shape]
    p = _trading(stack, browser, width, draft)
    p.wait_for_function(f"(() => {{ const w = document.querySelector('#oiprep .why'), b = document.querySelector('{GO}');"
                        f" return w && w.textContent === {json.dumps(words)} && b && b.disabled"
                        " && b.textContent === 'Place order'; })", timeout=15000)
    #: GREYED ON BOTH SIDES: a short's press was drawn in its side's colour though disabled, as if it could be pressed
    bg = p.evaluate(f"getComputedStyle(document.querySelector('{GO}')).backgroundColor")
    assert max(int(x) for x in bg[bg.index("(") + 1:-1].split(",")[:3]) < 60, bg        # #1F1F23, never the side's
    shots = os.environ.get("OI_SHOTS")
    if shots:
        p.locator("#oiprep").scroll_into_view_if_needed()
        p.screenshot(path=f"{shots}/limit-wrong-side-{shape}-{width}.png")
    p.click(GO, force=True)                                  # greyed: pressed all the same, nothing is sent
    p.wait_for_timeout(400)
    assert stack.hl.sent == []
