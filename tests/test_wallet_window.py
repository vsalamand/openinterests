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
import socket
import subprocess
import sys
import time
import types
import urllib.request
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import wallet
from tests.account_signin_table import TableSignIn
from tests.fake_wallet import FAKE_WALLET_JS
from tests.test_asset_page import browser  # noqa: F401

REPO = Path(__file__).resolve().parents[1]
A = "0x" + "a1" * 20
B = "0x" + "b7" * 20


def test_the_wagmi_bundle_is_the_one_built_and_noted():
    """The file served is the file committed: its SHA-256 the one vendor/README.md notes (scripts/wallet/build.sh)."""
    got = hashlib.sha256(wallet.VENDOR.read_bytes()).hexdigest()
    assert got in (wallet.VENDOR.parent / "README.md").read_text()
    assert "eval(" not in wallet.VENDOR.read_text() and "new Function" not in wallet.VENDOR.read_text()


def _serve_local():
    spec = importlib.util.spec_from_file_location("serve_local", REPO / "scripts/wallet/serve_local.py")
    sl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sl)
    return sl


def test_the_trial_desk_has_the_service_clock(tmp_path):
    """« Set my risk » on the trial's desk (2026-11-17 session, step 5a: `AttributeError: 'Desk' object has no attribute
    'clock'`): the double carries the clock the real desk's pages read."""
    d = _serve_local().desk(tmp_path)
    assert abs(d.clock() - time.time()) < 5


def _free() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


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
    from openinterests.research.momentum_breakout import web_decide as W
    desk = sl.desk(tmp_path / "data")
    desk.signin = TableSignIn(origin)                       # test code, in its own process (plan A5 §8, I3)
    server = W.serve(desk, api)
    dash = subprocess.Popen([sys.executable, str(REPO / "scripts/machine/dashboard_server.py"), "--directory", str(site),
                             "--port", str(port), "--api", str(api), "--strategies", "9"], env={**os.environ, **env})
    for _ in range(100):
        try:
            urllib.request.urlopen(origin + "/oi.css", timeout=1)
            break
        except OSError:
            time.sleep(0.1)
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
    p.goto(stack.origin + "/")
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
    assert p.url == stack.origin + "/"                                  # the same address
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
    q.goto(stack.origin + "/strategies/")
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
    p.goto(p.url + "portfolio/risk/set/")
    p.wait_for_selector(".top .achip")


@pytest.mark.render
@pytest.mark.real_account
def test_on_a_personal_page_sign_out_closes_the_session(stack, browser):
    """Codex on ba47eab3: the menu drawn by the server named no address — « Sign out » did nothing there."""
    p = _open(browser, stack, {"accounts": [A]})
    _on_set_my_risk(p)
    p.click(".top .achip")
    p.wait_for_selector(".cpop [data-oi-signout]")
    p.click(".cpop [data-oi-signout]")
    p.wait_for_function("() => !document.documentElement.classList.contains('oi-closed')", timeout=10000)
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
