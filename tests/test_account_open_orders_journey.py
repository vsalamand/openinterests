"""EVERY OPEN ORDER OF THE ACCOUNT, IN THE BROWSER (Vincent, 2026-11-19): the stack of the Testnet scene
(`tests/test_orders_enable_journey.stack`) over Hyperliquid's double — the app's limit placed by « Place order », and a
limit placed in Hyperliquid's own app —: the asset's Orders tab and Portfolio's Open orders list both, the other one
« Not managed », with no gesture of ours; `OI_SHOTS` names a folder for the scene's captures (400 and 1280 px)."""
from __future__ import annotations

import os

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import GO, _head, _trading, stack  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]


def _one_dex(hl):
    """The double answers every dex alike: a builder's dex (`dex`) here holds nothing."""
    info = hl.info
    hl.info = lambda body: (([] if body["type"] == "frontendOpenOrders" else
                             {"withdrawable": "0.0", "marginSummary": {"accountValue": "0.0"}, "assetPositions": []})
                            if body.get("dex") and body["type"] in ("frontendOpenOrders", "clearinghouseState")
                            else info(body))


@pytest.mark.parametrize("width", (1280, 400))
def test_the_app_s_order_and_one_placed_on_hyperliquid_are_both_listed(stack, browser, width):
    shots = os.environ.get("OI_SHOTS")
    _one_dex(stack.hl)
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Place order'"
                        " && !b.disabled; })", timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
    #: A LIMIT SELL PLACED IN HYPERLIQUID'S OWN APP — no cloid of ours
    stack.hl.resting[999] = {"c": None, "b": False, "px": "13", "sz": "1", "orig": "1"}
    p.goto(stack.origin + "/asset/avax/")
    _head(p, "Long · Limit")
    p.wait_for_function("(() => { const t = document.querySelector('.btabs [data-tab=\"Orders\"] .tc');"
                        " return t && t.textContent === '2'; })", timeout=20000)
    if p.is_visible('.dtabs3 [data-pt="pos"]'):                # a phone: its Positions tab first (framing 106)
        p.click('.dtabs3 [data-pt="pos"]')
    p.click('.btabs [data-tab="Orders"]')
    pane = p.inner_text('.bpanel[data-panel="Orders"]')
    assert pane.count("Not managed") >= 1 and "Limit sell" in pane and "Limit buy" in pane
    if shots:
        p.screenshot(path=f"{shots}/asset-orders-{width}.png", full_page=True)
    p.goto(stack.origin + "/portfolio/")
    #: ON A DESKTOP, ITS « OPEN ORDERS » TAB; ON A PHONE, EVERY SECTION IN ITS ONE LIST
    p.wait_for_function("document.body.textContent.indexOf('Not managed') >= 0", timeout=20000)
    if width >= 900:
        p.click('[data-tabs="ptab"] [data-t="ord"]')
    text = p.inner_text("body")
    if shots:
        p.screenshot(path=f"{shots}/portfolio-open-orders-{width}.png", full_page=True)
    assert "NOT MANAGED" in text.upper() and (p.inner_text('[data-t="ord"] em') == "2" and "Limit sell" in text if width >= 900
                                              else "2 pending orders" in text and "1 AVAX · Limit $13.000" in text)
