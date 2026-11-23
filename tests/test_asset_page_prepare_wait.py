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
NOT_READ = {"ok": True, "rev": 7, "say": "Busy — try again in 60 s", "wait": 1}


class Waiting(Served):
    """The page's answers, a change of its ticket answered NOT_READ; each request asked kept with its instant."""

    def kind(self, url: str) -> "str | None":
        if url[len(SITE):].split("?")[0] == "api/asset/prepare":
            return "prepare"
        if url[len(SITE):].split("?")[0] == "api/strategies/assisted":
            return "assisted"
        return super().kind(url)

    #: WHAT A LATER CHANGE GETS: None, NOT_READ again; « refused », the desk's 500; « lost », no answer
    then = None

    def route(self, r):
        self.at = getattr(self, "at", [])
        self.at.append((self.kind(r.request.url), time.monotonic()))
        if self.kind(r.request.url) == "assisted":
            #: THE PROPOSED PRICES: deferred at first (the editor's `wait`), then answered
            self.asked.append("assisted")
            first = self.asked.count("assisted") == 1
            body = {"unit": "1h", "entry": [], "stop": [], "target": [], **({"wait": 1} if first else {})}
            return r.fulfill(status=200, body=json.dumps(body), content_type="application/json")
        if self.kind(r.request.url) == "prepare":
            self.asked.append("prepare")
            self.bodies = getattr(self, "bodies", []) + [json.loads(r.request.post_data or "{}")]
            if self.then == "queued" and self.asked.count("prepare") == 1:
                self.first = r                              # answered by the test, once a second change is queued
                return None
            if self.then == "drawn":                        # drawn around a read refused, its wait said
                body = dict(self.api["/api/asset/view"], ok=True, wait=1)
                body.pop("ideas", None)
                return r.fulfill(status=200, body=json.dumps(body), content_type="application/json")
            if self.then and self.asked.count("prepare") > 1:
                if self.then == "lost":
                    return r.abort()
                return r.fulfill(status=500, body=json.dumps({"say": "State unreadable (OSError)."}),
                                 content_type="application/json")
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


@pytest.mark.parametrize("then", ("refused", "lost"))
def test_a_later_change_failing_while_its_view_is_asked_never_gives_back_the_former_button(tmp_path, sdk_types, browser,
                                                                                         then):
    """Codex adversarial review of 6ff22e7f: after a change answered with the wait, a later change refused by the desk
    (500) or never answered gave the former quote's button back before any view was drawn. Held until one is."""
    s = Waiting(browser, states(tmp_path)["asset-prepared"], 1280)
    s.then = then
    p = s.p
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    p.wait_for_timeout(300)
    s.hold |= {"view", "ideas"}
    p.click('[data-set="kind"][data-v="market"]')
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.held:
            break
    assert s.held and p.evaluate(GO) is False
    p.click('[data-set="kind"][data-v="limit"]')            # a later change, failing
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.asked.count("prepare") > 1:
            break
    p.wait_for_timeout(400)
    assert s.asked.count("prepare") == 2 and p.evaluate(GO) is False
    s.release("view", "ideas")
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep .go'); return b && !b.disabled; })()",
                        timeout=8000)


def test_a_ticket_drawn_around_a_read_refused_asks_its_view_again_after_its_wait(tmp_path, sdk_types, browser):
    """A change answered with its ticket drawn around a read the desk refused (« could not be read », its `wait`): the
    page draws it and asks its view again after the wait — before, nothing was asked again."""
    s = Waiting(browser, states(tmp_path)["asset-prepared"], 1280)
    s.then = "drawn"
    p = s.p
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    p.wait_for_timeout(300)
    p.click('[data-set="kind"][data-v="market"]')
    asked = None
    for _ in range(40):
        p.wait_for_timeout(100)
        kinds = [k for k, _t in s.at]
        if "prepare" in kinds and any(k in ("view", "ideas") for k in kinds[kinds.index("prepare") + 1:]):
            asked = [t for k, t in s.at if k in ("view", "ideas")][-1] - [t for k, t in s.at if k == "prepare"][0]
            break
    assert asked is not None and 0.8 < asked < 3.0, s.at


def test_the_next_change_names_the_revision_a_change_not_drawn_was_saved_under(tmp_path, sdk_types, browser):
    """Codex adversarial review of 72df03e2: a change saved and not drawn said no revision, the page's next change named
    its former one — refused « changed in another page », the Target lost. The revision said is the next one's base."""
    s = Waiting(browser, states(tmp_path)["asset-prepared"], 1280)
    p = s.p
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    p.wait_for_timeout(300)
    p.click('[data-set="kind"][data-v="market"]')
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.asked.count("prepare") == 1:
            break
    p.wait_for_timeout(300)
    p.click('[data-set="kind"][data-v="limit"]')
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.asked.count("prepare") == 2:
            break
    assert [b["changes"].get("base") for b in s.bodies][1] == "7", s.bodies


def test_a_change_saved_undrawn_then_a_queued_change_refused_never_gives_back_the_former_button(tmp_path, sdk_types,
                                                                                               browser):
    """Codex adversarial review of fbefbab2: a second change queued while the first was in flight — the first saved and
    answered without a panel (its ticket not read), the second refused without one: the former quote's button was given
    back, the first change never displayed. Held until a current panel is drawn."""
    s = Waiting(browser, states(tmp_path)["asset-prepared"], 1280)
    s.then = "queued"
    p = s.p
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    p.wait_for_timeout(300)
    s.hold |= {"view", "ideas"}
    p.click('[data-set="kind"][data-v="market"]')          # the first change: in flight
    for _ in range(30):
        p.wait_for_timeout(100)
        if getattr(s, "first", None):
            break
    p.click('[data-set="kind"][data-v="limit"]')           # the second: queued behind it
    p.wait_for_timeout(200)
    s.first.fulfill(status=200, body=json.dumps(NOT_READ), content_type="application/json")
    for _ in range(30):
        p.wait_for_timeout(100)
        if s.asked.count("prepare") == 2:
            break
    p.wait_for_timeout(500)
    assert s.asked.count("prepare") == 2 and p.evaluate(GO) is False      # the second refused: still held
    s.release("view", "ideas")
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep .go'); return b && !b.disabled; })()",
                        timeout=8000)


def test_the_proposed_prices_deferred_are_asked_again_after_their_wait(tmp_path, sdk_types, browser):
    """Codex adversarial review of fbefbab2: the proposed prices' request no longer held until the proxy's deadline —
    deferred, its answer says the wait; the page asks again then, until the options come."""
    s = Waiting(browser, states(tmp_path)["asset-prepared"], 1280)
    p = s.p
    p.wait_for_function(f"!({WAITING})", timeout=8000)
    for _ in range(40):
        p.wait_for_timeout(100)
        if s.asked.count("assisted") >= 2:
            break
    at = [t for k, t in s.at if k == "assisted"]
    assert len(at) == 2 and 0.8 < at[1] - at[0] < 3.0, s.at
