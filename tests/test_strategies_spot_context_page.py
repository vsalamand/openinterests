"""THE SPOT CONTEXT IN THE BUILDER (Builder cadrage 42, § 7, lot C; maquette b1 « Spot CVD · 24h · net buying · Binance
spot »): found by its name in Context's Add, its window and its side chosen, then its card in « Must be true ».
`SHOTS=<dir>` writes the 400 and 1 280 px captures."""
from __future__ import annotations

import os

import pytest

from tests.test_strategies_builder_v2 import page  # noqa: F401 - fixture: the real page on a throwaway store


def _shot(p, el, name):
    if os.environ.get("SHOTS"):
        (p.locator(el) if el else p).screenshot(
            path=os.path.join(os.environ["SHOTS"], f"{name}-{p.viewport_size['width']}.png"))


@pytest.mark.retired
def test_spot_cvd_is_added_to_the_context_and_said_on_its_card(page):  # noqa: F811
    p, _root = page
    p.click("#badd-context")
    p.fill("#bq", "spot")
    names = [x for x in p.locator("#blayer .pick:visible .knm").all_inner_texts()]
    assert {"Spot CVD", "Spot volume change"} <= set(names)
    _shot(p, None, "c-add-spot")
    p.click('#blayer .pick[data-add="m.spot_cvd"]')
    sheet = p.locator("#blayer")
    sheet.get_by_role("button", name="24h", exact=True).click()
    sheet.get_by_role("button", name="net buying", exact=True).click()
    sheet.get_by_role("button", name="Add", exact=True).click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    card = p.locator("#rsec-context .kcard").filter(has_text="Spot CVD")
    assert card.locator(".kval").inner_text() == "24h · net buying · Binance spot"
    p.locator("#rsec-context").scroll_into_view_if_needed()
    _shot(p, "#rsec-context", "c-context-spot-cvd")
