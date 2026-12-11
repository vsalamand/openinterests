"""THE VISITOR'S AND THE TRADER'S JOURNEY UNDER THE ENFORCED POLICY (framing 91, lot 6: « la politique de scripts
appliquée sur toutes les pages »): the stack the beta serves — the shipped dashboard's server in « session » mode in
front of the real desk, an asset scene whose trader is A, signed trading as the beta has it, the fake wallet —, every
page a visitor and then the signed-in trader open, at 400 and 1 280 px, the wallet connected and the sign-in signed on
the way: not one refusal of the browser (`securitypolicyviolation`, or a console line naming the Content Security
Policy). A script the policy refuses is a page that no longer works: its connect, its ticket, its sign-in."""
from __future__ import annotations

import pytest

from tests.test_orders_enable_journey import WATCH_CSP
from tests.test_wallet_two_accounts import A, _context, browser, scene  # noqa: F401 — the stack's fixtures
from tests.test_wallet_window import _connect, _signed_in
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam the stack's desk needs

pytestmark = [pytest.mark.render, pytest.mark.real_account]
#: THE PAGES OF THE APP'S HOST: the visitor's, then the trader's own
PATHS = ("/home/", "/markets/", "/search.html", "/asset/avax/", "/portfolio/", "/portfolio/journal/", "/portfolio/risk/",
         "/portfolio/risk/set/", "/portfolio/settings/", "/profile/notifications/")


def _visit(p, origin, said) -> list:
    seen = []
    for path in PATHS:
        r = p.goto(origin + path)
        p.wait_for_load_state("load")
        p.wait_for_timeout(600)                                     # the page's own reads, after its load
        heads = r.headers
        assert "content-security-policy-report-only" not in heads, path
        assert "script-src 'self' 'unsafe-hashes'" in heads["content-security-policy"], path
        assert heads["x-content-type-options"] == "nosniff" and heads["referrer-policy"] and heads["permissions-policy"]
        seen += [f"{path}: {v}" for v in p.evaluate("window.__csp")] + [f"{path}: {t}" for t in said]
        said.clear()
    return seen


@pytest.mark.parametrize("width", [400, 1280])
def test_every_page_runs_under_its_enforced_policy_visitor_then_trader(scene, browser, width):  # noqa: F811
    c = _context(browser, scene, [A], width)
    c.add_init_script(WATCH_CSP)
    said = []
    p = c.new_page()
    p.on("console", lambda m: said.append(m.text) if "Content Security Policy" in m.text else None)
    seen = _visit(p, scene.origin, said)
    p.goto(scene.origin + "/markets/")
    _connect(p)                                                     # the wallet's library loaded, its window drawn
    _signed_in(p, A)                                                # the sign-in signed, the session opened
    seen += _visit(p, scene.origin, said)
    assert seen == []
