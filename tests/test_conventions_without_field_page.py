"""THE CONVENTIONS WITHOUT A FIELD IN THE BUILDER (Builder cadrage 42, § 3, § 7; maquettes b1 and b4), on a version in the
contract's form: the Plan counts no candles (no « Trigger · Within », no rest), the Confirmation sheet has no « Wait up
to », the exit rule offers no time exit (R2), and « Invalidated if » is one choice — None, C, EMA, Level — its sense the
direction's. `SHOTS=<dir>` writes the 400 and 1 280 px captures."""
from __future__ import annotations

import os

import pytest

import tests.test_strategies_builder_v2 as V2
from openinterests.ideas.strategies import configuration as cf
from openinterests.ideas.strategies import store
from tests.test_strategies_builder_v2 import ID, page  # noqa: F401 - fixture: the real page on a throwaway store


@pytest.fixture(autouse=True)
def in_the_contract_s_form(monkeypatch):
    base = V2.route_b

    def route():
        d = base()
        comp = d["result"]["composition"]
        comp["ends"] = cf.CONTRACT
        comp["entry"].pop("wait", None)
        comp["after_fill"] = {"kind": "hold"}
        return d
    monkeypatch.setattr(V2, "route_b", route)


def _shot(p, name):
    if os.environ.get("SHOTS"):
        p.screenshot(path=os.path.join(os.environ["SHOTS"], f"{name}-{p.viewport_size['width']}.png"))


@pytest.mark.retired
def test_the_plan_counts_no_candles_and_the_invalidation_is_one_choice(page):  # noqa: F811
    p, root = page
    p.locator("#rsec-plan").scroll_into_view_if_needed()
    inv = p.inner_text("#binv")
    assert "None" in inv and "Within" not in inv and "Rests" not in inv
    p.click('#binv [data-rr="cfg"]')
    p.wait_for_selector("#blayer .sheet")
    seg = p.locator('#blayer [data-seg="cinv"] button')
    assert seg.all_inner_texts() == ["None", "C", "EMA", "Level"]
    assert p.locator('#blayer [data-seg="cclose"]').count() == 0                  # its sense, the direction's
    seg.nth(1).click()
    _shot(p, "b10-invalidated-if")
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    comp = store.draft(root, ID)["result"]["composition"]
    assert comp["configuration"]["invalidation"] == [{"close": "below", "of": "definition"}]
    assert "Daily close under C" in p.inner_text("#binv")


@pytest.mark.retired
def test_the_confirmation_sheet_has_no_wait_and_the_exit_no_time_exit(page):  # noqa: F811
    p, _root = page
    #: THE CONFIRMATION'S OWN SECTION (lot B11): its sheet opened by + Add
    p.click("#badd-entry")
    p.wait_for_selector("#blayer .sheet")
    #: a rule picked from its group (maquette b2), then its own settings
    p.locator('#blayer .pick[data-pick="breakout"][data-dir="above"]').click()
    p.wait_for_selector("#blayer [data-sa='0']")
    assert "Wait up to" not in p.inner_text("#blayer")
    _shot(p, "b10-confirmation-no-wait")
    p.locator("#blayer [data-sa='0']").click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    p.click('#bexits [data-rm="after_fill"]')
    p.wait_for_selector("#blayer .sheet")
    assert p.locator('#blayer [data-seg="kind"] button').all_inner_texts() == ["Hold", "Close beyond"]
