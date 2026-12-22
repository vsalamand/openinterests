"""CONNECT, ENABLE TRADING, RENEW AND DISABLE AS FRAMING 107-APP-PAGES DRAWS THEM (group 3, validated by Vincent on
2026-12-22), on a real session with the fake wallet: what each window says, its wait while the wallet is asked, its failure,
the keyboard. What they sign and send: `tests/test_wallet_calls_journey.py`."""
from __future__ import annotations

import json
import os

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import B, NO_SIZE_YET, PRESS, _open, stack  # noqa: F401
from tests.test_wallet_window import _signed_in

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]
#: A SECOND WALLET BESIDE THE FIRST; the first's request left open until the test ends it (`fwend`)
SECOND = """(() => { if (window !== window.top) return; const P = window.__fw.provider, real = P.request;
  P.request = a => window.fwhold !== a.method ? real(a) : new Promise((ok, ko) => { window.fwend = c => c ? ko(Object.assign(new Error('x'), {code: c})) : real(a).then(ok, ko); });
  const say = () => window.dispatchEvent(new CustomEvent('eip6963:announceProvider', {detail: Object.freeze({provider: P,
    info: {uuid: '6b1c3e2a-0000-4000-8000-000000000002', name: 'Second', icon: 'data:image/svg+xml,%3Csvg/%3E', rdns: 'io.oi.second'}})}));
  if (JSON.parse(localStorage.getItem('fw') || '{}').none) return; addEventListener('eip6963:requestProvider', say); say(); })()"""
ACTIVE = "() => { const a = document.activeElement; return a.className || a.tagName; }"
WIDTHS = pytest.mark.parametrize("width", (1280, 400))


def _shot(p, name, width):
    if os.environ.get("OI_SHOTS"):
        p.wait_for_timeout(250)
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/b-{name}-{width}.png")


def _over(p, selector) -> bool:
    """The middle of `selector` is seen: nothing is drawn over it."""
    return p.evaluate("""s => { const e = document.querySelector(s), r = e.getBoundingClientRect();
      const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e.contains(t); }""", selector)


def _failed(p, words, width):
    p.wait_for_selector(f".oitoast:has-text('{words}')")
    assert _over(p, ".oitoast")
    if width < 900:
        assert p.locator(".oitoast").bounding_box()["y"] < 40


def _box(p, width):
    b = p.locator(".oiconn .pbox").bounding_box()
    if width < 900:
        assert (b["x"], b["width"], b["y"] + b["height"]) == (0, 400, 900) and not p.is_visible(".oiconn .x")
    else:
        assert (b["x"], b["width"], b["y"]) == (440, 400, 198) and p.is_visible(".oiconn .x")


@WIDTHS
def test_connect_waits_in_the_row_of_the_wallet_asked_and_comes_back_as_it_was(stack, browser, width):  # noqa: F811
    p = _open(browser, stack, width)
    p.wait_for_timeout(1300)
    p.click(".top .achip")
    p.click(".cpop [data-oi-signout]")
    p.wait_for_url(stack.origin + "/home/", timeout=15000)
    p.wait_for_selector("[data-oi-connect]", timeout=15000)
    p.wait_for_timeout(500)
    p.context.clear_cookies()
    p.context.add_init_script(SECOND)
    p.goto(stack.origin + "/home/")
    p.wait_for_selector("[data-oi-connect]")
    p.click("[data-oi-connect]")
    p.wait_for_selector('.wrow[data-wallet="io.oi.second"]')
    _box(p, width)
    first = p.locator('.wrow[data-wallet="io.oi.fake"]')
    assert first.bounding_box()["height"] == (56 if width < 900 else 48) and "pbox" in p.evaluate(ACTIVE)
    _shot(p, "connect", width)
    #: A ROW REACHED BY THE KEYBOARD KEEPS ITS FOCUS when the wallets are drawn again, a second later
    first.focus()
    p.wait_for_timeout(1200)
    assert p.evaluate("() => document.activeElement.dataset.wallet") == "io.oi.fake"
    p.evaluate("() => { window.fwhold = 'personal_sign'; }")
    first.click()
    p.wait_for_function("() => window.fwend")
    assert first.inner_text().split() == ["Fake", "Wallet", "Confirm", "in", "wallet"] and first.locator("img").is_visible()
    ring = first.locator(".oiask i").evaluate("e => [e.offsetWidth, e.offsetHeight, getComputedStyle(e).borderRadius]")
    assert ring == [14, 14, "50%"]
    second = p.locator('.wrow[data-wallet="io.oi.second"]')
    assert second.is_disabled() and second.evaluate("e => getComputedStyle(e).opacity") == "0.4"
    assert not p.is_visible(".oiconn .x")
    _shot(p, "connect-waiting", width)
    p.keyboard.press("Escape")
    p.mouse.click(5, 5)
    assert p.is_visible(".oiconn .pbox")                                  # nothing closes while the wallet is asked
    p.evaluate("() => window.fwend(-32002)")
    _failed(p, "Not signed in", width)
    assert first.is_enabled() and "Confirm" not in p.inner_text(".oiconn")
    _shot(p, "connect-failed", width)
    p.keyboard.press("Escape")
    assert not p.query_selector(".oiconn") and p.evaluate("() => document.activeElement.hasAttribute('data-oi-connect')")


@WIDTHS
def test_without_a_wallet_the_three_to_install_have_their_own_icon(stack, browser, width):  # noqa: F811
    from tests.test_wallet_window import _open as visitor
    p = visitor(browser, stack, {"none": True}, width=width)
    p.click("[data-oi-connect]")
    p.wait_for_selector(".wrow")
    p.wait_for_timeout(1200)
    assert p.locator(".wrow").all_inner_texts() == ["Rabby\nInstall", "MetaMask\nInstall", "Phantom\nInstall"]
    p.wait_for_function("() => [...document.querySelectorAll('.wrow img')].filter(i => i.naturalWidth > 0).length === 3")
    _shot(p, "connect-none", width)


@WIDTHS
@pytest.mark.parametrize("renew", (False, True))
def test_enable_and_renew_say_what_they_give_and_wait_on_their_button(stack, browser, width, renew):  # noqa: F811
    p = _open(browser, stack, width)
    if renew:
        p.goto(stack.origin + "/asset/avax/")
        p.click(PRESS)
        p.click(".oien .eg")
        p.wait_for_function(NO_SIZE_YET, timeout=15000)
        p.wait_for_timeout(1500)
    p.context.add_init_script(SECOND)
    p.goto(stack.origin + "/portfolio/settings/")
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    name, go, failed = (("Renew trading", "Renew", "Trading not renewed") if renew else
                        ("Enable trading", "Enable trading", "Trading not enabled"))
    p.click("[data-oi-renew]")
    p.wait_for_selector(".oien .pbox")
    _box(p, width)
    said = p.inner_text(".oien .pbox").replace("\xa0", " ").split("\n")
    assert said[0] == name and p.get_attribute(".oien .pbox", "aria-label") == name and said[-2:] == [go, "Revoke on Hyperliquid"]
    assert said[1:4] == ["Can trade on your whole account and sub-accounts", "Cannot withdraw or transfer",
                         "Trading key, kept in this browser"]
    assert said[4].startswith("Valid until ") and len(said) == 7 and p.locator(".oien li svg").count() == 4
    assert "pbox" in p.evaluate(ACTIVE)
    _shot(p, "renew" if renew else "enable", width)
    p.evaluate("() => { window.fwhold = 'eth_signTypedData_v4'; }")
    p.click(".oien .eg")
    p.wait_for_function("() => window.fwend")
    assert p.inner_text(".oien .eg") == "Confirm in wallet" and p.is_disabled(".oien .eg") and not p.is_visible(".oien .x")
    assert p.evaluate("() => { const r = document.querySelector('.erev'); return r.inert && getComputedStyle(r).opacity; }") == "0.4"
    _shot(p, "renew-waiting" if renew else "enable-waiting", width)
    p.keyboard.press("Escape")
    p.mouse.click(5, 5)
    assert p.is_visible(".oien .pbox")
    p.evaluate("() => window.fwend(4001)")                          # refused: as it was, nothing said
    p.wait_for_function("g => document.querySelector('.oien .eg').textContent === g", arg=go)
    assert p.locator(".oitoast").count() == 0 and p.is_enabled(".oien .eg") and not p.evaluate("() => document.querySelector('.erev').inert")
    p.evaluate("() => { window.fwend = null; }")
    p.click(".oien .eg")
    p.wait_for_function("() => window.fwend")
    p.evaluate("() => window.fwend(-32603)")
    _failed(p, failed, width)
    _shot(p, "renew-failed" if renew else "enable-failed", width)
    p.keyboard.press("Escape")
    assert not p.query_selector(".oien") and p.evaluate("() => document.activeElement.hasAttribute('data-oi-renew')")
    p.evaluate("() => { window.fwhold = null; }")
    p.click("[data-oi-renew]")
    p.click(".oien .eg")
    p.wait_for_selector(f".oitoast:has-text('{'Trading renewed' if renew else 'Trading enabled'}')", timeout=15000)
    assert "Enabled until" in p.inner_text(".arows")


@WIDTHS
def test_disable_waits_in_its_own_row_and_the_home_says_it(stack, browser, width):  # noqa: F811
    p = _open(browser, stack, width)
    p.goto(stack.origin + "/asset/avax/")
    p.click(PRESS)
    p.click(".oien .eg")
    p.wait_for_function(NO_SIZE_YET, timeout=15000)
    p.wait_for_timeout(1500)
    p.context.add_init_script(SECOND)
    p.goto(stack.origin + "/portfolio/settings/")
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.wait_for_timeout(1300)
    places = "() => JSON.stringify([...document.querySelectorAll('.arow, .arow button')].map(e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height].map(Math.round); }))"
    text, at = p.inner_text(".arows"), p.evaluate(places)
    for code, words in ((4001, None), (-32603, "Trading not disabled")):
        p.evaluate("() => { window.fwhold = 'eth_signTypedData_v4'; window.fwend = null; }")
        p.click("[data-oi-disable]")
        p.wait_for_function("() => window.fwend")
        assert p.inner_text(".arow:has([data-oi-disable]) small") == "Confirm in wallet" and "Signs you out" not in p.inner_text(".arows")
        assert p.locator(".arows button:enabled").count() == 0 and p.evaluate(places) == at          # nothing moves
        assert p.evaluate("() => [...document.querySelectorAll('.arow')].map(r => getComputedStyle(r).opacity)") == ["1", "0.4", "1", "0.4", "1"]
        assert p.evaluate("() => document.querySelector('.rvk').inert")
        _shot(p, "settings-disabling", width)
        p.evaluate("c => window.fwend(c)", code)
        p.wait_for_function("() => !document.querySelector('.arows.asked')")
        assert p.inner_text(".arows") == text and p.locator(".arows button:enabled").count() == 2
        assert p.evaluate("() => document.activeElement.hasAttribute('data-oi-disable')")
        if words:
            p.wait_for_selector(f".oitoast:has-text('{words}')")
            _shot(p, "settings-not-disabled", width)
        else:
            assert p.locator(".oitoast").count() == 0
    p.evaluate("() => { window.fwhold = null; }")
    p.click("[data-oi-disable]")
    p.wait_for_url(stack.origin + "/home/", timeout=15000)
    p.wait_for_selector(".oitoast:has-text('Trading disabled')", timeout=5000)
    _shot(p, "disabled", width)
    p.goto(stack.origin + "/home/")
    p.wait_for_timeout(500)
    assert p.locator(".oitoast").count() == 0                       # said once


@WIDTHS
def test_an_agent_revoked_at_hyperliquid_is_not_enabled_in_settings(stack, browser, width):  # noqa: F811
    p = _open(browser, stack, width)
    p.goto(stack.origin + "/asset/avax/")
    p.click(PRESS)
    p.click(".oien .eg")
    p.wait_for_function(NO_SIZE_YET, timeout=15000)
    real = stack.desk.trading._ms
    stack.desk.trading._ms = lambda: real() + 600_000
    p.goto(stack.origin + "/portfolio/settings/")
    assert "Enabled until" in p.inner_text(".arows")
    stack.hl.agents = []
    stack.desk.trading._ms = lambda: real() + 910_000                # the list read is kept five minutes
    #: ANOTHER MINUTE: the asset's page left the warm reads no room, the agent then as recorded
    (stack.desk.trading.budget.folder / "window.json").unlink()
    p.goto(stack.origin + "/portfolio/settings/")
    assert "Not enabled" in p.inner_text(".arows") and p.inner_text("[data-oi-renew]") == "Enable"
