"""THE DECISION HEADER'S STATUS ALWAYS CARRIES THE DESK'S ANSWER (Vincent, 2026-10-14): on the production copy the
line stayed empty when the desk answered closed, not executed or not proposed, or was unreachable, and a page's own
reason showed over a close the desk announced. Each state now says its reason, in the desk's words, or the three
labels Vincent validated: « Declined », « New figures · confirm again ». No phrase says what a button does: Approve and
Confirm stand alone (Vincent, 2026-10-19)."""
from __future__ import annotations

import json

import pytest

from openinterests.research.momentum_breakout import web

PLAN = "momentum-breakout-swing--mbs-ZRO-2026101208-2026101300"


def _page(own: str = "") -> str:
    return (f'<!doctype html><base href="http://localhost/"><b id="oistatus" class="no" data-block="{own}"></b>'
            f'<div class="held"><div class="bact">{web.decision_panel({"plan_id": PLAN})}</div></div>')


def _shown(states, own="", press=None, answer=None, down=False) -> list:
    """The status line after the first read, and after a press when one is given."""
    playwright = pytest.importorskip("playwright.sync_api")
    seen = list(states)
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()

        def state(route):
            if down:
                return route.abort()
            route.fulfill(status=200, content_type="application/json", body=json.dumps(seen[0]))
        page.route("**/api/state*", state)
        page.route("**/api/" + (press or "none"), lambda r: r.fulfill(status=200, content_type="application/json",
                                                                       body=json.dumps(answer)))
        page.set_content(_page(own))
        page.wait_for_timeout(600)
        got = [page.inner_text("#oistatus")]
        if press:
            page.click(f'button[data-g="{press}"]')
            page.wait_for_timeout(600)
            got.append(page.inner_text("#oistatus"))
        b.close()
    return got


@pytest.mark.render
@pytest.mark.parametrize("state,own,shown", [
    ({"panel": "closed", "say": "Closed: the signal expired before any entry."}, "",
     "Not takeable · the signal expired before any entry"),
    #: the page's own reason never over a close the desk announces (xyz:SPCX on the copy)
    ({"panel": "closed", "say": "Closed: the signal expired before any entry."}, "not listed on Testnet",
     "Not takeable · the signal expired before any entry"),
    ({"panel": "not_proposed", "say": "Not proposed yet."}, "", "Not takeable · not proposed yet"),
    ({"panel": "not_executed", "say": "Nothing was sent: the $17.51 available to trade does not cover the $238.00 position."},
     "", "Not takeable · the $17.51 available to trade does not cover the $238.00 position"),
    ({"panel": "rejected"}, "", "Declined"),
    ({"panel": "confirming", "quote": {"id": "q1"}}, "", ""),
    ({"panel": "confirming", "quote": {"id": "q1"}, "block": "available to trade $5.37, $38.84 needed"}, "",
     "Not takeable · available to trade $5.37, $38.84 needed"),
    ({"panel": "to_decide"}, "", ""),
    #: Vincent, 2026-10-14 (« oui c'est tout bon »): the order being sent after Confirm, a new proposal in progress
    ({"panel": "approved", "steps": None}, "", "Sending…"),
    ({"panel": "reopening"}, "", "New proposal · waiting"),
])
def test_the_status_line_says_the_desk_s_answer(state, own, shown):
    assert _shown([state], own=own) == [shown]


@pytest.mark.render
def test_an_unreachable_desk_is_said_never_an_empty_line():
    assert _shown([{}], down=True) == ["Not takeable · decisions here are unavailable now"]


@pytest.mark.render
def test_new_figures_at_confirm_say_confirm_again():
    before = {"panel": "confirming", "quote": {"id": "q1"}}
    after = {"panel": "confirming", "quote": {"id": "q2"}}
    got = _shown([before], press="confirm", answer={"ok": True, "say": "New figures — confirm again.", "state": after})
    assert got == ["", "New figures · confirm again"]


def test_the_status_words_are_in_the_page_s_script():
    """The ordinary lane's guard of the same words (the browser runs them in the render lane)."""
    js = web.DECIDE_JS
    assert "Takeable" not in js.replace("Not takeable", "") and "confirm to send" not in js
    for words in ("Declined", "New figures · confirm again",
                  "decisions here are unavailable now", "not proposed yet", "Sending…", "New proposal · waiting"):
        assert words in js
