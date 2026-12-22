"""« SIGN OUT » IS IN THE ACCOUNT MENU ALONE (framing 107-app-pages, group 3: Settings names it no more), so it is there and
closes the session from every kind of page: the desk's own (Settings, Portfolio), the strategy editor's (Notifications),
an asset's, whose menu comes with its view. A real session, the shipped dashboard, the fake wallet."""
from __future__ import annotations

import os

import pytest

from openinterests.account import files as af, request
from openinterests.app import notifications_page
from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import B, _open, stack  # noqa: F401
from tests.test_wallet_window import _connect, _me, _signed_in

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]
PAGES = ("/portfolio/settings/", "/profile/notifications/", "/portfolio/", "/asset/avax/")


@pytest.mark.parametrize("width", (1280, 400))
def test_sign_out_is_in_the_menu_of_every_page_and_closes_the_session(stack, browser, monkeypatch, width):  # noqa: F811
    p = _open(browser, stack, width)

    def notes(route):
        """What the strategy editor answers for the session's account: its process is not in this stack."""
        with monkeypatch.context() as m, af.serving(B.lower()):
            m.setattr(request, "no_trader", lambda: True)
            route.fulfill(content_type="text/html", body=notifications_page.for_session(stack.root))
    p.route("**/profile/notifications/", notes)
    for i, path in enumerate(PAGES):
        if i:
            _connect(p)
            _signed_in(p, B)
        p.goto(stack.origin + path)
        p.wait_for_selector(".top .achip:not([data-oi-connect])")
        assert p.locator(".page [data-oi-signout]").count() == 0, path
        p.click(".top .achip")
        out = p.locator(".cpop .aout")
        out.wait_for(state="visible")
        p.evaluate("() => Promise.all(document.querySelector('.cpop').getAnimations().map(a => a.finished))")
        box = out.bounding_box()
        assert out.inner_text() == "Sign out" and box["y"] + box["height"] <= 900 and box["height"] >= (44 if width < 900 else 32), path
        if os.environ.get("OI_SHOTS"):
            p.screenshot(path=f"{os.environ['OI_SHOTS']}/menu{path.replace('/', '-')}{width}.png")
        out.click()
        p.wait_for_url(stack.origin + "/home/", timeout=15000)
        p.wait_for_selector("[data-oi-connect]", timeout=10000)
        p.wait_for_function("() => !document.documentElement.classList.contains('oi-closed')", timeout=10000)
        assert _me(p) is None, path
