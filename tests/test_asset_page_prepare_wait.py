"""A CHANGE OF THE TICKET NOT READ FOR WANT OF THE PAGES' SHARE, IN A REAL BROWSER (framing 67, « États »: a preparation
refused for want of its share answered « ok » alone — the button left unusable until the next change).

The desk keeps the change and answers the wait (`web_decide.PREPARE_WAIT_S`): the page asks its view then — the view says
its own wait if it must —, which draws the ticket; nothing said « Not saved », the button never left frozen. The page is
the validated « asset-prepared » reference, served with its scene's answers (`test_asset_page_wait.Served`)."""
from __future__ import annotations

import json
import time

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_asset_page_references import states
from tests.test_asset_page_wait import SITE, WAITING, Served
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.part_unwaited]
#: THE DESK'S ANSWER (`web_decide._pressed`, PREPARE_PATH): the change kept, its ticket not read
NOT_READ = {"ok": True, "say": "Busy — try again in 60 s", "wait": 1}


class Waiting(Served):
    """The page's answers, a change of its ticket answered NOT_READ; each request asked kept with its instant."""

    def kind(self, url: str) -> "str | None":
        if url[len(SITE):].split("?")[0] == "api/asset/prepare":
            return "prepare"
        return super().kind(url)

    def route(self, r):
        self.at = getattr(self, "at", [])
        self.at.append((self.kind(r.request.url), time.monotonic()))
        if self.kind(r.request.url) == "prepare":
            self.asked.append("prepare")
            return r.fulfill(status=200, body=json.dumps(NOT_READ), content_type="application/json")
        return super().route(r)


GO = """() => { const b = document.querySelector('#oiprep .go'); return b ? !b.disabled : null; }"""


def test_a_change_not_read_asks_the_view_which_draws_the_ticket_its_button_usable(tmp_path, sdk_types, browser):
    """And until that view is drawn the ticket's button stays held (Codex adversarial review of 80b7ba3e: given back at
    once, the former quote's « Place order » could be pressed meanwhile)."""
    s = Waiting(browser, states(tmp_path)["asset-prepared"], 1280)
    p = s.p
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    p.wait_for_timeout(300)
    assert p.evaluate(GO) is True
    s.hold |= {"view", "ideas"}                            # the view asked after the change: not answered yet
    p.click('[data-set="kind"][data-v="market"]')
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.held:
            break
    assert s.held and "prepare" in [k for k, _t in s.at]   # the change answered NOT_READ, its view asked, pending
    assert p.evaluate(GO) is False                          # held meanwhile: no press on the former quote
    s.release("view", "ideas")
    asked = None
    for _ in range(40):
        p.wait_for_timeout(100)
        kinds = [k for k, _t in s.at]
        if "prepare" in kinds and any(k in ("view", "ideas") for k in kinds[kinds.index("prepare") + 1:]):
            asked = [t for k, t in s.at if k in ("view", "ideas")][-1] - [t for k, t in s.at if k == "prepare"][0]
            break
    assert asked is not None, s.at                          # its view asked again after the change's answer
    assert asked < 3.0
    p.wait_for_timeout(300)
    ticket = p.inner_text("#oiprep")
    assert "Not saved" not in ticket and "Busy" not in ticket
    assert p.evaluate("""() => { const b = document.querySelector('#oiprep .go');
                                 return !!b && !b.disabled && !document.getElementById('oiprep').hasAttribute('aria-busy'); }""")
