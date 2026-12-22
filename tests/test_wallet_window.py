"""THE CONNECT WINDOW, IN A REAL BROWSER, WITH A FAKE WALLET (plan A5, lot L2, variant (a) `wagmi`; mockups 02b, 02c).

The stack the trial command serves (`scripts/wallet/serve_local.py`): the synthetic day rendered for nobody, the
shipped dashboard's server in « session » mode in front of the desk's real sign-in routes — only the signature's
recovery is the strict test table (`tests/account_signin_table.py`, set by this test code in its own process). The
fake wallet (`tests/fake_wallet.py`) is announced by EIP-6963 and signs through that table. A visitor's « Connect »
opens the window, a wallet chosen signs in and the same address comes back with the account's chip; a refusal (4001)
brings the row back, nothing said; a request already pending (-32002), « Not signed in »; another account in the wallet
closes the session in order, the page masked first; « Sign out » closes it; no address in the browser's storage."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

from openinterests.app import wallet
from tests.account_signin_table import TableSignIn
from tests.fake_wallet import FAKE_WALLET_JS
from tests.test_asset_page import browser  # noqa: F401
from tests.ports import free_port, served

REPO = Path(__file__).resolve().parents[1]
A = "0x" + "a1" * 20
B = "0x" + "b7" * 20


def test_the_wagmi_bundle_is_the_one_built_and_noted():
    """The file served is the file committed: its SHA-256 the one vendor/README.md notes (scripts/wallet/build.sh)."""
    got = hashlib.sha256(wallet.VENDOR.read_bytes()).hexdigest()
    assert got in (wallet.VENDOR.parent / "README.md").read_text()
    assert "eval(" not in wallet.VENDOR.read_text() and "new Function" not in wallet.VENDOR.read_text()


def test_a_step_not_given_is_asked_again_after_a_pause_never_at_once():
    """THE PAGE'S LOOP BOUNDED (Testnet session of 2026-11-23, 08:05:25–08:05:29: a change's step not given, asked again
    at once, six rounds of reads in four seconds): « not given → asked again » waits half a second before it asks."""
    js = wallet.WALLET_JS
    at = js.index('timing(k+"not given → asked again")')
    assert js[at:at + 90].split(";")[1].startswith("return sleep(500).then(step)"), js[at:at + 90]


def _serve_local():
    spec = importlib.util.spec_from_file_location("serve_local", REPO / "scripts" / "wallet" / "serve_local.py")
    sl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sl)
    return sl


def test_the_trial_desk_has_the_service_clock(tmp_path):
    """« Set my risk » on the trial's desk (2026-11-17 session, step 5a: `AttributeError: 'Desk' object has no attribute
    'clock'`): the double carries the clock the real desk's pages read."""
    d = _serve_local().desk(tmp_path)
    assert abs(d.clock() - time.time()) < 5


def _free() -> int:
    return free_port()


@pytest.fixture
def stack(tmp_path, monkeypatch):
    sl = _serve_local()
    port, api = _free(), _free()
    origin = f"http://localhost:{port}"
    env = {"OI_ACCOUNT_MODE": "session", "OI_PUBLIC_ORIGIN": origin, "OI_NETWORK": "mainnet",
           "OI_SESSION_STORE": str(tmp_path / "account-sessions.json")}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    site = sl.prepare(tmp_path / "data", origin)
    from openinterests.app import web_decide as W
    desk = sl.desk(tmp_path / "data")
    desk.signin = TableSignIn(origin)                       # test code, in its own process (plan A5 §8, I3)
    server = W.serve(desk, api)
    dash_log = tmp_path / "dashboard.log"
    dash = subprocess.Popen([sys.executable, str(REPO / "scripts/machine/dashboard_server.py"), "--directory", str(site),
                             "--port", str(port), "--api", str(api), "--strategies", "9"], env={**os.environ, **env},
                            stdout=open(dash_log, "w"), stderr=subprocess.STDOUT)
    served(dash, origin + "/oi.css", dash_log)
    yield types.SimpleNamespace(origin=origin, table=desk.signin)
    dash.terminate()
    server.shutdown()


def _open(browser, stack, wallet_state, width=1280):
    c = browser.new_context(viewport={"width": width, "height": 900})
    #: THE WALLET'S STATE AT THE FIRST PAGE ONLY: a reload keeps what the scene made of it
    c.add_init_script("if (!localStorage.getItem('fw')) localStorage.setItem('fw', %s);" % json.dumps(json.dumps(wallet_state)))
    host = re.escape(stack.origin)
    c.route(re.compile(rf"^(?!{host}).*"), lambda r: r.abort())
    c.expose_function("oiFakeSign", lambda text, addr: stack.table.sign(text, addr))
    c.add_init_script(FAKE_WALLET_JS)
    p = c.new_page()
    p.goto(stack.origin + "/markets/")
    return p


def _me(p):
    return p.evaluate("fetch('/api/account/me',{cache:'no-store'}).then(r=>r.json()).then(j=>j.address)")


def _connect(p, rdns="io.oi.fake"):
    p.click("[data-oi-connect]")
    p.wait_for_selector(f'.oiconn .wrow[data-wallet="{rdns}"]')
    p.click(f'.oiconn .wrow[data-wallet="{rdns}"]')


def _signed_in(p, address):
    p.wait_for_function("a => { const c = document.querySelector('.top .achip'); return c && !c.hasAttribute('data-oi-connect')"
                        " && c.textContent.indexOf(a) >= 0; }", arg=address[:6], timeout=10000)
    assert _me(p) == address.lower()


@pytest.mark.render
@pytest.mark.real_account
def test_a_visitor_connects_signs_and_comes_back_signed_in_nothing_of_the_address_stored(stack, browser):
    p = _open(browser, stack, {"accounts": [A]})
    p.wait_for_selector("[data-oi-connect]")
    assert p.inner_text("[data-oi-connect]") == "Connect"
    _connect(p)
    _signed_in(p, A)
    assert p.url == stack.origin + "/markets/"                          # the same address
    calls = [c["method"] for c in p.evaluate("window.__fwCalls || []")]
    assert "personal_sign" not in calls                                 # a fresh page: the wallet only listened to
    stored = p.evaluate("JSON.stringify(Object.entries(localStorage).filter(e => e[0] !== 'fw').concat(Object.entries(sessionStorage)))")
    assert A[2:10] not in stored.lower() and "io.oi.fake" in stored     # the wallet's id only
    #: the account menu says Sign out; it closes the session, the visitor's chip back
    p.click(".top .achip")
    p.wait_for_selector("[data-oi-signout]")
    p.click("[data-oi-signout]")
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    assert _me(p) is None


def test_the_trial_site_holds_every_common_page(tmp_path):
    """THE TRIAL'S SITE IS THE COMMON PASS'S (CI of #1625, lot H1: about thirty journeys' « Connect » covered on arrival).
    The trial rendered Markets by hand and never the Home: the site's root led to `/home/`, no file there, and the
    dashboard answered an account page's Connect frame (`ui.connect_page`, `data-oi-arrive`), its window opened over the
    page. Every file the dashboard serves to anyone (`pages.COMMON_FILES`) is in the trial's site."""
    from openinterests.app import pages
    site = _serve_local().prepare(tmp_path / "data", "http://localhost:1")
    assert [f for f in pages.COMMON_FILES if not (site / f).is_file()] == []


@pytest.mark.render
@pytest.mark.real_account
def test_the_site_s_root_is_the_home_and_connect_opens_its_window_over_nothing_else(stack, browser):
    """THE HOME, THE SITE'S ROOT (lot H1), a visitor's page like Markets: no Connect window on arrival, nothing over the
    chip; « Connect » opens the window, a wallet chosen signs in, the Home kept."""
    p = _open(browser, stack, {"accounts": [A]})
    p.goto(stack.origin + "/")
    p.wait_for_selector("[data-oi-connect]")
    assert p.url == stack.origin + "/home/"
    #: NO ARRIVAL'S WINDOW: the page is not the Connect frame (`data-oi-arrive`, the one opener at load), and once the
    #: visitor's part answered and a second passed — an arrival's window opened by then (`/api/account/me`, the wallet's
    #: script) — nothing covers the chip
    assert p.get_attribute("html", "data-oi-arrive") is None
    p.wait_for_function("!document.documentElement.hasAttribute('data-oi-part')", timeout=10000)
    p.wait_for_timeout(1000)
    assert p.locator(".psheet").count() == 0
    _connect(p)
    _signed_in(p, A)
    assert p.url == stack.origin + "/home/"


@pytest.mark.render
@pytest.mark.real_account
@pytest.mark.parametrize("method", ["wallet_requestPermissions", "personal_sign"])
def test_a_refusal_brings_the_row_back_nothing_said(stack, browser, method):
    p = _open(browser, stack, {"accounts": [A], "refuse": {method: "reject"}})
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    p.wait_for_function("() => { const b = document.querySelector('.oiconn .wrow'); return b && !b.disabled"
                        " && !b.querySelector('.oisp'); }", timeout=10000)
    assert not p.query_selector(".oitoast") and _me(p) is None
    #: and a second try works
    p.evaluate("() => window.__fw.set({refuse: {}})")
    p.click('.oiconn .wrow[data-wallet="io.oi.fake"]')
    _signed_in(p, A)


@pytest.mark.render
@pytest.mark.real_account
def test_a_request_already_pending_says_not_signed_in(stack, browser):
    p = _open(browser, stack, {"accounts": [A], "refuse": {"wallet_requestPermissions": "pending"}})
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    p.wait_for_selector(".oitoast", timeout=10000)
    assert "Not signed in" in p.inner_text(".oitoast") and _me(p) is None
    assert p.query_selector('.oiconn .wrow[data-wallet="io.oi.fake"]:not([disabled])')


@pytest.mark.render
@pytest.mark.real_account
def test_a_chain_not_accepted_asks_ethereum_then_signs_in(stack, browser):
    p = _open(browser, stack, {"accounts": [A], "chainId": 10})
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, A)


@pytest.mark.render
@pytest.mark.real_account
def test_another_account_in_the_wallet_closes_the_session_masked_first(stack, browser):
    p = _open(browser, stack, {"accounts": [A]})
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, A)
    p.wait_for_function("() => window.oiWallet !== undefined")
    p.wait_for_timeout(1300)                                            # the watch set, after its second
    p.evaluate("() => { window.__fw.set({accounts: ['%s'], authorized: ['%s']});"
               " window.__fw.emit('accountsChanged', ['%s']); }" % (B, B, B))
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.real_account
def test_a_locked_wallet_masks_the_page_until_the_same_address_comes_back(stack, browser):
    p = _open(browser, stack, {"accounts": [A]})
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, A)
    p.wait_for_function("() => window.oiWallet !== undefined")
    p.wait_for_timeout(1300)
    p.evaluate("() => { window.__fw.set({locked: true}); window.__fw.emit('accountsChanged', []); }")
    p.wait_for_function("() => document.documentElement.classList.contains('oi-closed')")
    p.wait_for_timeout(500)
    assert _me(p) == A.lower()                                          # the session stays, the page masked
    assert p.evaluate("document.querySelector('.page').hasAttribute('inert')")
    p.evaluate("() => { window.__fw.set({locked: false}); window.__fw.emit('accountsChanged', ['%s']); }" % A)
    p.wait_for_function("() => !document.documentElement.classList.contains('oi-closed')")
    assert _me(p) == A.lower()


@pytest.mark.render
@pytest.mark.real_account
def test_a_second_tab_follows_the_sign_in_and_the_sign_out(stack, browser):
    p = _open(browser, stack, {"accounts": [A]})
    q = p.context.new_page()
    q.goto(stack.origin + "/watchlist/")
    q.wait_for_selector("[data-oi-connect]")
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, A)
    _signed_in(q, A)
    p.click(".top .achip")
    p.click("[data-oi-signout]")
    q.wait_for_selector("[data-oi-connect]", timeout=10000)


@pytest.mark.render
@pytest.mark.real_account
def test_no_wallet_lists_the_three_to_install(stack, browser):
    p = _open(browser, stack, {"none": True})
    p.wait_for_selector("[data-oi-connect]")
    p.click("[data-oi-connect]")
    p.wait_for_timeout(1200)
    assert [t.strip() for t in p.locator(".oiconn .wrow .wn").all_inner_texts()] == ["Rabby", "MetaMask", "Phantom"]
    assert p.locator(".oiconn .wrow .wi").all_inner_texts() == ["Install ↗"] * 3


def _on_set_my_risk(p):
    """Signed in on Markets, then a personal page drawn by the server for the session: « Set my risk »."""
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, A)
    p.goto(p.url.rsplit("/markets/", 1)[0] + "/portfolio/risk/set/")
    p.wait_for_selector(".top .achip")


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.real_account
def test_on_a_personal_page_sign_out_closes_the_session_and_goes_to_the_home(stack, browser):
    """Codex on ba47eab3: the menu drawn by the server named no address — « Sign out » did nothing there. Scene S-A
    (Vincent, 2026-11-19, « ok pour tout »): signed out, the page goes to the Home (the default page, Vincent
    2026-12-02) — an account's page loaded again for a visitor opened the Connect window by itself."""
    p = _open(browser, stack, {"accounts": [A]})
    _on_set_my_risk(p)
    p.click(".top .achip")
    p.wait_for_selector(".cpop [data-oi-signout]")
    p.click(".cpop [data-oi-signout]")
    p.wait_for_url(stack.origin + "/home/", timeout=10000)
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    p.wait_for_function("() => !document.documentElement.classList.contains('oi-closed')", timeout=10000)
    p.wait_for_timeout(1500)
    assert not p.query_selector(".oiconn")
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.real_account
def test_on_a_personal_page_another_account_closes_the_session(stack, browser):
    """Codex on ba47eab3: the watch started only with a common page's part — a personal page listened to nothing."""
    p = _open(browser, stack, {"accounts": [A]})
    _on_set_my_risk(p)
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.wait_for_timeout(1300)
    p.evaluate("() => { window.__fw.set({accounts: ['%s'], authorized: ['%s']});"
               " window.__fw.emit('accountsChanged', ['%s']); }" % (B, B, B))
    for _ in range(100):
        if _me(p) is None:
            break
        p.wait_for_timeout(100)
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.real_account
def test_a_menu_open_when_the_wallet_locks_is_masked_too(stack, browser):
    """Codex on ba47eab3: the account menu is mounted under the body, outside the page masked — its address and Copy
    stayed visible and usable."""
    p = _open(browser, stack, {"accounts": [A]})
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, A)
    p.wait_for_function("() => window.oiWallet !== undefined")
    p.wait_for_timeout(1300)
    p.click(".top .achip")
    p.wait_for_selector(".cpop .acopy")
    p.evaluate("() => { window.__fw.set({locked: true}); window.__fw.emit('accountsChanged', []); }")
    p.wait_for_function("() => document.documentElement.classList.contains('oi-closed')")
    assert not p.is_visible(".cpop .acopy")


# -- the session in the browser (plan A5, lot L3, §8) ------------------------------------------------------------------

MASKED = "() => document.documentElement.classList.contains('oi-closed')"


def _signed_in_on_markets(browser, stack, state=None):
    p = _open(browser, stack, state or {"accounts": [A]})
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, A)
    _watched(p)
    return p


def _watched(p):
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.wait_for_timeout(1300)                                            # the watch set, after its second


def _chip_of(p, address):
    p.wait_for_function("a => { const c = document.querySelector('.top .achip'); return c && c.textContent.indexOf(a) >= 0; }",
                        arg=address[:6], timeout=10000)


@pytest.mark.render
@pytest.mark.real_account
@pytest.mark.parametrize("event", ["chainChanged", "disconnect"])
def test_another_chain_or_a_disconnect_in_the_wallet_closes_the_session(stack, browser, event):
    p = _signed_in_on_markets(browser, stack)
    p.evaluate("e => window.__fw.emit(e, e === 'chainChanged' ? '0x2105' : {code: 4900})", event)
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.real_account
def test_a_sign_out_from_markets_goes_to_the_home_never_reloads_markets(stack, browser):
    #: « Sign out »: the Home, never the page again (`wallet.end`). Full proof of ff478203 (run 48302246062): the
    #: « closed » the sign-out tells the other tabs reached this page's own channel too (`ui.py`), its part answered 401
    #: and `nobody` reloaded /markets/, aborting the way to /home/ when it came first. The Home's answer held back here,
    #: so that the reload, if any, always comes first
    p = _signed_in_on_markets(browser, stack)
    held, docs = [], []
    p.route("**/home/", lambda r: held.append(r))
    p.on("request", lambda r: docs.append(r.url) if r.resource_type == "document" else None)
    p.click(".top .achip")
    p.wait_for_selector(".cpop [data-oi-signout]")
    p.click(".cpop [data-oi-signout]")
    deadline = 50
    while not held and deadline:
        p.wait_for_timeout(100)
        deadline -= 1
    assert held, "the sign-out never left for the Home"
    p.wait_for_timeout(2000)
    assert [u for u in docs if u.endswith("/markets/")] == [], docs
    held[0].continue_()
    p.wait_for_url(stack.origin + "/home/", timeout=10000)
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.real_account
def test_a_sign_out_that_fails_keeps_the_page_masked_never_reloaded_and_the_next_event_tries_again(stack, browser):
    p = _signed_in_on_markets(browser, stack)
    p.route("**/api/account/signout", lambda r: r.fulfill(status=503, body="{}"))
    p.evaluate("B => { window.__kept = 1; window.__fw.set({accounts: [B], authorized: [B]});"
               " window.__fw.emit('accountsChanged', [B]); }", B)
    p.wait_for_function(MASKED)
    p.wait_for_timeout(1500)
    assert p.evaluate("window.__kept") == 1 and p.evaluate(MASKED) and _me(p) == A.lower()
    p.unroute("**/api/account/signout")
    p.evaluate("B => window.__fw.emit('accountsChanged', [B])", B)
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.real_account
def test_a_personal_page_of_a_follows_another_tab_signing_in_as_b_and_never_closes_b(stack, browser):
    """Codex adversarial review of #1390: a personal page open as A was not masked when another tab signed in as B."""
    p = _open(browser, stack, {"accounts": [A]})
    _on_set_my_risk(p)
    _watched(p)
    q = p.context.new_page()
    q.goto(stack.origin + "/markets/")
    _signed_in(q, A)
    q.evaluate("B => window.__fw.set({accounts: [B]})", B)
    q.evaluate("() => window.oiWalletLoad(() => window.oiWallet.open())")
    q.click('.oiconn .wrow[data-wallet="io.oi.fake"]')
    _signed_in(q, B)
    _chip_of(p, B)                                                      # A's page gone: the session there now, B's
    assert p.url.endswith("/portfolio/risk/set/") and _me(q) == B.lower()


@pytest.mark.render
@pytest.mark.real_account
def test_a_press_from_a_page_of_a_under_b_s_cookie_is_refused(stack, browser):
    """The same, the tab frozen or the message lost: its press says A, the server holds B's session — refused."""
    p = _open(browser, stack, {"accounts": [A]})
    _on_set_my_risk(p)
    status = p.evaluate("""async B => {
      const h = {'Content-Type': 'application/json', 'X-OI-Decide': '1'};
      const post = (u, b) => fetch(u, {method: 'POST', headers: h, body: JSON.stringify(b)});
      const c = await (await post('/api/account/challenge', {address: B, chainId: 1})).json();
      await post('/api/account/verify', {message: c.message, signature: await window.oiFakeSign(c.message, B)});
      return (await post('/api/profile/drawdown', {value: '10'})).status; }""", B)
    assert status == 409 and _me(p) == B.lower()


@pytest.mark.render
@pytest.mark.real_account
def test_a_chain_changed_while_no_page_was_open_closes_the_session_at_the_next_page(stack, browser):
    p = _signed_in_on_markets(browser, stack)
    p.evaluate("() => window.__fw.set({chainId: 8453})")                # no event: no page listened
    p.reload()
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.real_account
def test_strategies_sheet_frame_is_masked_with_its_page_and_never_closes_the_session_itself(stack, browser):
    p = _signed_in_on_markets(browser, stack)
    p.evaluate("() => { const f = document.createElement('iframe'); f.className = 'oisheet';"
               " f.src = 'portfolio/risk/set/'; document.body.appendChild(f); }")
    p.wait_for_function("() => document.querySelector('iframe.oisheet').contentWindow.oiWallet !== undefined",
                        timeout=10000)
    f = p.query_selector("iframe.oisheet").content_frame()
    p.wait_for_timeout(1300)
    #: the wallet's word inside the frame: only the page on top closes
    f.evaluate("B => { window.__fw.set({accounts: [B], authorized: [B]}); window.__fw.emit('accountsChanged', [B]); }", B)
    p.wait_for_timeout(1500)
    assert _me(p) == A.lower() and not p.evaluate(MASKED)
    #: the page on top's: masked, its frame with it
    p.route("**/api/account/signout", lambda r: r.fulfill(status=503, body="{}"))
    p.evaluate("B => window.__fw.emit('accountsChanged', [B])", B)
    p.wait_for_function(MASKED)
    assert not p.is_visible("iframe.oisheet")


@pytest.mark.render
@pytest.mark.real_account
def test_arrived_by_a_link_from_another_site_a_session_s_page_comes_back_signed_in(stack, browser):
    """The session's cookie is SameSite=Strict: a link followed from another site arrives without it (plan A5 §5, I6)."""
    p = _signed_in_on_markets(browser, stack)
    target = stack.origin + "/portfolio/risk/set/"
    p.context.route("http://elsewhere.test/", lambda r: r.fulfill(content_type="text/html",
                                                                   body=f'<a id="go" href="{target}">go</a>'))
    p.goto("http://elsewhere.test/")
    p.click("#go")
    _chip_of(p, A)
    assert p.url == target


@pytest.mark.render
@pytest.mark.real_account
def test_a_tab_of_a_loaded_again_under_b_reads_none_of_a_s_keys_and_a_visitor_s_follow_the_sign_in(stack, browser):
    """A tab's keys outlive its session (a tab restored keeps its `sessionStorage`): none of A's read under B."""
    keys = "() => [localStorage.getItem('oi.ideas'), sessionStorage.getItem('oi.ideas.at')]"
    put = "k => { localStorage.setItem('oi.ideas', k[0]); sessionStorage.setItem('oi.ideas.at', k[1]); }"
    p = _open(browser, stack, {"accounts": [A]})
    p.wait_for_selector("[data-oi-connect]")
    visitor = ['{"long":["v"],"short":[]}', "/watchlist/?v=1"]
    p.evaluate(put, visitor)
    _connect(p)
    _signed_in(p, A)
    assert p.evaluate(keys) == visitor
    p.evaluate(put, ['{"long":["a"],"short":[]}', "/watchlist/?a=1"])
    q = p.context.new_page()
    q.goto(stack.origin + "/markets/")
    _signed_in(q, A)
    q.click(".top .achip")
    q.click("[data-oi-signout]")
    q.wait_for_selector("[data-oi-connect]", timeout=10000)
    q.evaluate("B => window.__fw.set({accounts: [B]})", B)
    _connect(q)
    _signed_in(q, B)
    p.reload()
    _signed_in(p, B)
    assert p.evaluate(keys) == [None, None]


# -- paused, not closed (Vincent, 2026-11-19): « un sign out sur Hyperliquid ne conduit pas à une nouvelle signature lors
# -- de la reconnexion suivante. Il faut le même comportement. » ------------------------------------------------------

def _signatures(stack) -> list:
    """Every sign-in signature the fake wallet gives, by address, in order."""
    got, real = [], stack.table.sign

    def sign(text, address):
        got.append(address.lower())
        return real(text, address)
    stack.table.sign = sign
    return got


def _signed_out_by_the_menu(p, stack):
    p.click(".top .achip")
    p.wait_for_selector(".cpop [data-oi-signout]")
    p.click(".cpop [data-oi-signout]")
    p.wait_for_url(stack.origin + "/home/", timeout=10000)
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    p.wait_for_function("() => !document.documentElement.classList.contains('oi-closed')", timeout=10000)
    assert _me(p) is None


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.real_account
def test_signed_out_then_connected_again_the_same_address_signs_nothing_another_address_signs(stack, browser):
    signed = _signatures(stack)
    p = _open(browser, stack, {"accounts": [A]})
    _on_set_my_risk(p)
    assert signed == [A.lower()]
    #: « Sign out »: paused — every page answers as signed out, a personal page's route refused
    _signed_out_by_the_menu(p, stack)
    assert p.evaluate("fetch('/api/page/risk?which=risk',{cache:'no-store'}).then(r => r.status)") == 401
    #: the same address connected again: back, no signature — its personal pages too
    _connect(p)
    _signed_in(p, A)
    assert signed == [A.lower()]
    p.goto(stack.origin + "/portfolio/risk/set/")
    _chip_of(p, A)
    #: the wallet's disconnect: paused the same way, resumed the same way
    p.goto(stack.origin + "/markets/")
    _watched(p)
    #: ITS PAGE LOADED AGAIN (`wallet.end`, `leave`: « Connect » put in place, THEN the page replaced) — awaited, never
    #: raced (full proof of 9193d13e, run 48119154449: that reload landed after the next « Sign out », « /markets/ »
    #: where « /home/ » was awaited)
    with p.expect_navigation(url=stack.origin + "/markets/", timeout=10000):
        p.evaluate("() => window.__fw.emit('disconnect', {code: 4900})")
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    assert _me(p) is None
    _connect(p)
    _signed_in(p, A)
    assert signed == [A.lower()]
    #: another address: its own signature
    _signed_out_by_the_menu(p, stack)
    p.evaluate("B => window.__fw.set({accounts: [B]})", B)
    _connect(p)
    _signed_in(p, B)
    assert signed == [A.lower(), B.lower()]
    #: and A back: B's sign-in replaced A's paused session in this browser — A signs again
    _signed_out_by_the_menu(p, stack)
    p.evaluate("A => window.__fw.set({accounts: [A]})", A)
    _connect(p)
    _signed_in(p, A)
    assert signed == [A.lower(), B.lower(), A.lower()]


@pytest.mark.render
@pytest.mark.real_account
def test_a_network_change_still_asks_a_signature_and_disable_trading_s_close_too(stack, browser):
    """A network change in the wallet keeps today's rule: connected again on the new chain, the wallet signs. Back on the
    session's own chain, it resumes."""
    signed = _signatures(stack)
    p = _signed_in_on_markets(browser, stack)
    p.evaluate("() => { window.__fw.set({chainId: 8453}); window.__fw.emit('chainChanged', '0x2105'); }")
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    _connect(p)
    _signed_in(p, A)
    assert signed == [A.lower(), A.lower()]
    _watched(p)
    p.evaluate("() => window.oiWallet.signOut(null, true)")             # « Disable trading »'s close, its last step
    p.wait_for_selector("[data-oi-connect]", timeout=10000)
    _connect(p)
    _signed_in(p, A)
    assert signed == [A.lower()] * 3


@pytest.mark.render
@pytest.mark.real_account
def test_disable_trading_s_close_asked_while_a_pause_is_under_way_still_closes(stack, browser):
    """Codex adversarial review of 72b277e1: a wallet disconnect's pause in flight swallowed « Disable trading »'s hard
    close — the session stayed resumable without a signature."""
    signed = _signatures(stack)
    p = _signed_in_on_markets(browser, stack)
    p.evaluate("""() => { const F = window.fetch; let first = true;
      window.fetch = function (u, o) {
        if (first && String(u).indexOf('/api/account/signout') >= 0) {
          first = false; return new Promise(r => setTimeout(r, 1500)).then(() => F.call(window, u, o)); }
        return F.apply(window, arguments); };
      window.__fw.emit('disconnect', {code: 4900});
      setTimeout(() => window.oiWallet.signOut(null, true), 300); }""")
    p.wait_for_selector("[data-oi-connect]", timeout=15000)
    _connect(p)
    _signed_in(p, A)
    assert signed == [A.lower(), A.lower()]


def test_the_trading_scene_runs_on_this_mac_s_clock_and_a_restart_keeps_each_account_s_profile(tmp_path):
    """Scene S-A rehearsal, 2026-11-19: the trading scene's clock stood at the scene's instant — the account's fills,
    read once a minute by that clock, were never read again (a HIP-3 close never journaled), the journal's funding never
    read past an exit of today —; and a restart lost the account's risk. Its clock is the Mac's, and moves; a restart
    keeps each account's Profile with its sessions and trading state."""
    import time as _time
    sl = _serve_local()
    desk = sl.trading_desk(tmp_path / "data")
    first = desk.clock()
    assert abs(first - _time.time()) < 2
    _time.sleep(1.2)
    assert desk.clock() > first
    acct = tmp_path / "data" / "asset" / "momentum" / "testnet" / "accounts" / ("0x" + "d4" * 20)
    acct.mkdir(parents=True)
    for name in ("profile.json", "trading.json", "journal.json"):
        (acct / name).write_text("{}")
    assert {p.name for p in sl.keep(tmp_path / "data") if p.parent == acct} == {"profile.json", "trading.json"}


def test_the_trading_scene_serves_the_proposed_prices_route_alone(tmp_path, monkeypatch):
    """Scene S-A rehearsal, 2026-11-19: Stop and Target windows said « Not read » (no editor behind `/api/strategies/`).
    The scene serves the editor's proposed prices route — and that route alone (Codex code review of f4a1bb54): every
    other answered as without an editor, the dashboard then serving the scene's own Strategies pages."""
    import http.client
    import json as _json
    monkeypatch.setenv("OI_ACCOUNT_MODE", "session")
    monkeypatch.setenv("OI_SESSION_STORE", str(tmp_path / "account-sessions.json"))
    sl = _serve_local()
    desk = sl.trading_desk(tmp_path / "data")
    port = sl.proposed_prices(desk.service._momentum, _free())

    def ask(method, path):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.request(method, path, body=_json.dumps({"coin": "AVAX", "unit": "4h"}) if method == "POST" else None,
                  headers={"Content-Type": "application/json", "X-OI-Decide": "1"})
        return c.getresponse().status
    assert ask("POST", "/api/strategies/assisted") == 401                 # reached: the route asks its session
    assert ask("GET", "/api/strategies/page?path=watchlist/library/") == 502
    assert ask("POST", "/api/strategies/counts") == 502


@pytest.mark.render
@pytest.mark.real_account
def test_closing_connect_on_a_personal_page_without_a_session_leads_to_the_home_never_an_empty_frame(stack, browser):
    """The whole-product review of 2026-11-21: a visitor on `/portfolio/` saw the Connect window open over the page's empty
    frame; closing it left an empty black page. Closed with no session, the frame has nothing to show: the Home, the
    default page. Portfolio's own page, drawn at zero under the bar's Connect (framing 107), stays under the window."""
    p = _open(browser, stack, {"accounts": [A]})
    p.goto(stack.origin + "/portfolio/")
    p.wait_for_selector(".page .pbal", timeout=10000)
    p.click(".top [data-oi-connect]")
    p.wait_for_selector(".oiconn .x", timeout=10000)
    p.click(".oiconn .x")
    p.wait_for_selector(".oiconn", state="detached", timeout=10000)
    assert p.url == stack.origin + "/portfolio/" and p.inner_text(".page .pbal") == "$0.00"
    p.goto(stack.origin + "/portfolio/risk/")
    p.wait_for_selector(".oiconn .x", timeout=10000)
    p.click(".oiconn .x")
    p.wait_for_url(stack.origin + "/home/", timeout=10000)


@pytest.mark.render
@pytest.mark.real_account
def test_portfolio_shows_zero_only_once_the_server_says_nobody_is_signed_in(stack, browser):
    """An account's balance is never drawn « $0.00 » for want of an answer (framing 107): the session asked and not yet
    answered, or the server away, no figure; nobody signed in, said by the server, the page at zero."""
    p = _open(browser, stack, {"accounts": [A]})
    asked = []
    p.route("**/api/account/me", lambda r: asked.append(r))                   # held: no answer yet
    p.goto(stack.origin + "/portfolio/")
    p.wait_for_function("document.querySelector('.top [data-oi-connect]')", timeout=10000)
    assert asked and not p.query_selector(".page .pbal")
    asked[0].fulfill(status=502, body="")                                     # the server away
    p.wait_for_selector(".oiconn .x", timeout=10000)
    assert not p.query_selector(".page .pbal")
    p.unroute("**/api/account/me")
    p.goto(stack.origin + "/portfolio/")                                      # nobody, its own answer
    p.wait_for_selector(".page .pbal", timeout=10000)
    assert p.inner_text(".page .pbal") == "$0.00" and not p.query_selector(".oiconn")


@pytest.mark.render
@pytest.mark.real_account
def test_portfolio_after_a_sign_out_resumes_without_a_signature_and_a_store_unread_is_never_a_zero(stack, browser):
    """Signed out by its menu, Portfolio is the page at zero; the same wallet connected from it, its session is back and
    nothing is signed. And the sessions' file unread, the server answers « nobody » for an account signed in here: its
    page asks to connect, never « $0.00 »."""
    signed = _signatures(stack)
    p = _open(browser, stack, {"accounts": [A]})
    _on_set_my_risk(p)
    _signed_out_by_the_menu(p, stack)
    p.goto(stack.origin + "/portfolio/")
    p.wait_for_selector(".page .pbal", timeout=10000)
    assert p.inner_text(".page .pbal") == "$0.00"
    _connect(p)
    _signed_in(p, A)
    p.wait_for_function("!document.querySelector('.page #oizero') && !document.querySelector('[data-oi-connect]')", timeout=10000)
    assert signed == [A.lower()] and _me(p) == A.lower()
    store = Path(os.environ["OI_SESSION_STORE"])
    store.write_text("{")
    p.goto(stack.origin + "/portfolio/")
    p.wait_for_selector(".oiconn .x", timeout=10000)
    assert not p.query_selector(".page .pbal")
