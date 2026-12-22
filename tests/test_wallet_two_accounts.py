"""TWO ACCOUNTS IN ONE BROWSER, AND THE SCREENS THAT ASK « CONNECT » (plan A5, lot L4; beta Mainnet mandate §11.1).

The stack: an asset scene whose trader is A (an order possible on AVAX, its Profile, its follows and Markets' words of
its own), the shipped dashboard's server in « session » mode in front of the real desk, signed trading configured as the
beta has it (trading plan, lot L2: any other account its own ticket, over Hyperliquid's double); the sign-in's recovery
the strict test table, the wallet the fake one (`tests/fake_wallet.py`). The browser keeps its back-forward cache, as a
user's does; the pages of an account are `no-store`, which Chromium does not keep there (measured: `persisted` false):
the back button gives back a new load, judged as it shows."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import types

import pytest

from tests.ports import served

from openinterests.account import profile
from tests.account_signin_table import TableSignIn
from tests.fake_wallet import FAKE_WALLET_JS
from tests.momentum_testnet_double import ACCOUNT as A
from tests.test_wallet_window import MASKED, REPO, _chip_of, _connect, _free, _me, _serve_local, _signed_in
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
#: IMPORTED AT COLLECTION, never inside a test: a test's fixture may stand a fake `hyperliquid` in sys.modules (its
#: __spec__ None), and `test_orders_enable_journey` asks `find_spec("hyperliquid")` when it is first imported (CI of
#: #1625, run 46701491179: « ValueError: hyperliquid.__spec__ is None » in 8 tests of this file)
from tests.test_orders_enable_journey import INFO, WS, _hl, stream

pytestmark = [pytest.mark.render, pytest.mark.real_account]
B = "0x" + "b7" * 20
#: WHAT IS A'S ALONE: its address in every form, its follow, Markets' word of its own, the capital its Profile says
MARKS_OF_A = (A[2:].lower(), A[2:].upper(), profile.short_address(A), "a-only-strategy", "a-only-word", "73519",
              "73,519")


@pytest.fixture
def scene(tmp_path, monkeypatch, sdk_types):
    from openinterests.account import files as af
    from openinterests.app import web_decide as W
    from tests.test_account_routes import _a_s_own_files
    from tests.test_asset_page import scene as asset_scene
    port, api = _free(), _free()
    origin = f"http://localhost:{port}"
    env = {"OI_ACCOUNT_MODE": "session", "OI_PUBLIC_ORIGIN": origin,
           "OI_SESSION_STORE": str(tmp_path / "account-sessions.json")}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    with af.account(A):
        s = asset_scene(tmp_path / "desk")
        _a_s_own_files(s.root)
    site = _serve_local().prepare(tmp_path / "data", origin)
    s.desk.signin = TableSignIn(origin)                     # test code, in its own process (plan A5 §8, I3)
    #: SIGNED TRADING, AS THE BETA SERVES IT (trading plan, lot L2): B, any account but the trader's, gets its own ticket
    #: — A's path stays the trader's (independent review of UX-B2: B was left without a ticket nor Portfolio)
    from openinterests.orders import relay
    from tests.test_orders_relay import Hyperliquid
    hl = Hyperliquid()
    s.desk.trading = relay.Trading(s.desk.service._momentum, net="testnet", signer=origin, hl=hl, desk=s.desk)
    s.desk.trading.budget.minute = 10 ** 9           # the double's minute is not Hyperliquid's: `test_orders_read_budget`
    server = W.serve(s.desk, api)
    dash_log = tmp_path / "dashboard.log"
    dash = subprocess.Popen([sys.executable, str(REPO / "scripts/machine/dashboard_server.py"), "--directory", str(site),
                             "--port", str(port), "--api", str(api), "--strategies", "9"], env={**os.environ, **env},
                            stdout=open(dash_log, "w"), stderr=subprocess.STDOUT)
    served(dash, origin + "/oi.css", dash_log)
    yield types.SimpleNamespace(origin=origin, table=s.desk.signin, hl=hl, browser_reads=[])
    dash.terminate()
    server.shutdown()


@pytest.fixture
def browser():
    """Chromium WITH its back-forward cache (plan A5 §8, I2): Playwright turns it off by default."""
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as pw:
        b = pw.chromium.launch(ignore_default_args=["--disable-back-forward-cache"],
                               **({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
        yield b
        b.close()


def _context(browser, scene, accounts, width=1280):
    import re
    c = browser.new_context(viewport={"width": width, "height": 900})
    c.add_init_script("if (!localStorage.getItem('fw')) localStorage.setItem('fw', %s);"
                      % json.dumps(json.dumps({"accounts": accounts})))
    c.route(re.compile(rf"^(?!{re.escape(scene.origin)}).*"), lambda r: r.abort())
    #: A SIGNED ACCOUNT'S VIEW READ BY ITS BROWSER (trading plan, lot L5): Hyperliquid's double answers it
    c.route(INFO, lambda r: _hl(scene, r))
    c.route_web_socket(WS, stream(scene))
    c.expose_function("oiFakeSign", lambda text, addr: scene.table.sign(text, addr))
    c.add_init_script(FAKE_WALLET_JS)
    return c


def _page(c, scene, path):
    p = c.new_page()
    p.goto(scene.origin + path)
    return p


def _pass_to(q, to):
    """In tab `q`, the wallet gives another account: the session closed in order, the page a visitor's."""
    q.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    q.wait_for_timeout(1300)                                            # the watch set, after its second
    q.evaluate("a => { window.__fw.set({accounts: [a], authorized: [a]}); window.__fw.emit('accountsChanged', [a]); }", to)
    q.wait_for_selector(".top [data-oi-connect]", timeout=10000)


def _shown(p) -> str:
    return p.evaluate("document.body.innerText")


def _stored(p) -> str:
    return p.evaluate("JSON.stringify(Object.entries(localStorage).filter(e => e[0] !== 'fw')"
                      ".concat(Object.entries(sessionStorage)))")


def _ticket(p, word):
    p.wait_for_function("w => (document.querySelector('#oiprep .go') || {}).textContent === w", arg=word, timeout=10000)


def test_the_trader_s_asset_page_listens_to_its_wallet(scene, browser):
    """Codex adversarial review of #1390, finding 1: an asset's page never started the watch — its chip and menu arrive
    with its account's view, after `oi.js`. Another account in the wallet closes the session there too."""
    p = _page(_context(browser, scene, [A]), scene, "/")
    _connect(p)
    _signed_in(p, A)
    p.goto(scene.origin + "/asset/avax/")
    _chip_of(p, A)
    _pass_to(p, B)
    assert _me(p) is None


@pytest.mark.parametrize("width", [400, 1280])
def test_a_visitor_s_asset_page_says_connect_and_its_ticket_connect_to_trade(scene, browser, width):
    """Mockup UX-B1 02: the chip « Connect »; the ticket as it opens, its one step « Connect to trade »."""
    p = _page(_context(browser, scene, [A], width), scene, "/asset/avax/")
    p.wait_for_selector(".top [data-oi-connect]", timeout=10000)
    assert p.inner_text(".top [data-oi-connect]") == "Connect"
    _ticket(p, "Connect to trade")
    assert p.is_visible("#oiprep .lsx")
    p.click("#oiprep .go")
    p.click('.oiconn .wrow[data-wallet="io.oi.fake"]')
    _signed_in(p, A)                                                    # the same address, A's ticket
    assert p.url == scene.origin + "/asset/avax/"
    _ticket(p, "Set a size")                                            # a blank ticket (framing 88, C17)


@pytest.mark.parametrize("path", ["/portfolio/", "/portfolio/risk/set/"])
def test_a_personal_page_without_a_session_is_the_connect_window_then_the_page_itself(scene, browser, path):
    """Mockup UX-B1 22: an account's address without a session — the minute's (the dashboard) or one the desk renders —
    is the page's frame, empty, the Connect window open; signed in, the same address. Portfolio's own is the page at zero,
    its window opened by the bar's Connect (framing 107)."""
    p = _page(_context(browser, scene, [A]), scene, path)
    if path == "/portfolio/":
        p.wait_for_selector(".page .pbal", timeout=10000)
        assert p.inner_text(".page .pbal") == "$0.00" and not p.query_selector(".oiconn")
        p.click(".top [data-oi-connect]")
    p.wait_for_selector('.oiconn .wrow[data-wallet="io.oi.fake"]', timeout=10000)
    assert p.inner_text(".top [data-oi-connect]") == "Connect" and (path == "/portfolio/" or p.inner_text(".page").strip() == "")
    p.click('.oiconn .wrow[data-wallet="io.oi.fake"]')
    p.wait_for_function("() => !document.documentElement.hasAttribute('data-oi-arrive')"
                        " && !document.querySelector('.page .pbal')", timeout=10000)
    assert _me(p) == A.lower() and p.url == scene.origin + path        # the synthetic site has no Portfolio: its 404


#: MARKETS' TWO SAVES, each with its own answer to a session refused: the page's setting (`markets_filters.flush`), a list's
#: (`columns.cflush`)
def _change_markets(p, what):
    if what == "list":
        p.click('#oithemes [data-view="movers"]')
        p.click('.mls [data-l="1"]')
        p.click('#oifilters [data-cut="own:0"]')
    else:
        p.click('#oictl [data-tf="1h"]')


@pytest.mark.parametrize("what", ("period", "list"))
def test_a_visitor_s_change_to_markets_asks_connect(scene, browser, what):
    """UX-B1 decision 14, mockup 00b: a visitor changing a view is asked to connect — no « Not saved ». Markets at its
    address: the site's root is the Home since lot H1."""
    p = _page(_context(browser, scene, [A]), scene, "/markets/")
    p.wait_for_selector(".top [data-oi-connect]", timeout=10000)
    _change_markets(p, what)
    p.wait_for_selector('.oiconn .wrow[data-wallet="io.oi.fake"]', timeout=10000)
    assert not p.query_selector(".oitoast, .mtoast")


@pytest.mark.parametrize("what", ("period", "list"))
def test_an_account_s_markets_whose_session_ended_is_read_anew_on_its_next_change(scene, browser, what):
    """Codex adversarial review of 8128e40f: a save answered 401 kept A's setting and chip under the Connect window.
    Markets at its address: the site's root is the Home since lot H1."""
    p = _page(_context(browser, scene, [A]), scene, "/markets/")
    _connect(p)
    _signed_in(p, A)
    p.context.clear_cookies()                                           # the session gone, no tab told
    _change_markets(p, what)
    p.wait_for_selector(".top [data-oi-connect]", timeout=10000)
    assert profile.short_address(A) not in _shown(p) and not p.query_selector(".oiconn")


def test_a_price_menu_open_on_the_trader_s_asset_page_is_masked_with_it(scene, browser):
    """Codex adversarial review of 8128e40f: the asset page's own windows hang under the body, outside the page masked."""
    p = _page(_context(browser, scene, [A]), scene, "/")
    _connect(p)
    _signed_in(p, A)
    p.goto(scene.origin + "/asset/avax/")
    _ticket(p, "Set a size")                                            # a blank ticket (framing 88, C17)
    p.click('#oiprep [data-menu="stop"]')
    #: IN THE TICKET NOW (mock-up 1796555864-7b22, C6, GO of 2026-12-06): inside the page masked, never over it
    p.wait_for_selector("#oiprep > .pm")
    p.route("**/api/account/signout", lambda r: r.fulfill(status=503, body="{}"))
    p.wait_for_timeout(1300)                                            # the watch set, after its second
    p.evaluate("B => { window.__fw.set({accounts: [B], authorized: [B]}); window.__fw.emit('accountsChanged', [B]); }", B)
    p.wait_for_function(MASKED)
    assert not p.is_visible("#oiprep > .pm") and not p.is_visible("body > .pm")


#: THE CHIP'S GREEN DOT: « To set », the account's risk profile below its three settings (`ui.account_chip`; Portfolio
#: mandate rev. 3 §1.2) — its menu then leads to Set my risk
def _dot(p) -> "tuple[bool, bool]":
    """(the chip's green dot, its menu's « Set my risk »)."""
    return tuple(p.evaluate("() => { const m = document.getElementById('oiacct');"
                            " return [!!document.querySelector('.top .achip .odot'),"
                            " !!(m && m.content && m.content.querySelector('.arisk'))]; }"))


def _b_usable(p, scene, width):
    """B's asset page at `width` (independent review of UX-B2): B's chip, its green dot (B's risk profile, 0 of 3), its
    own ticket — its first step « Enable trading », B's agent never approved —, its Portfolio tab; and its Portfolio's
    page of its own, Risk: B's, nothing set, « Set my risk »."""
    p.set_viewport_size({"width": width, "height": 900})
    p.goto(scene.origin + "/asset/avax/")
    _chip_of(p, B)
    _ticket(p, "Enable trading")
    assert p.is_visible(f'{"nav.desk" if width > 600 else "nav.tabs"} a:text-is("Portfolio")') and _dot(p) == (True, True)
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/b-asset-{width}.png")
    p.goto(scene.origin + "/portfolio/risk/")
    _chip_of(p, B)
    p.wait_for_selector('.page a:text-is("Set my risk")', timeout=10000)
    assert _dot(p) == (True, True) and "Trading capital" in _shown(p)
    assert not [m for m in MARKS_OF_A if m in _shown(p)]
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/b-risk-{width}.png")


@pytest.mark.journey
def test_two_accounts_in_one_browser_b_sees_nothing_of_a_and_a_finds_its_own_again(scene, browser):
    """§11.1 of the mandate: A with what exists — its Profile, its asset page and ticket, its follow, Markets' words,
    its choices kept in the browser —; a second tab; there, the wallet passes to B. Nothing of A on screen, none of A's
    keys read, A's address nowhere in the browser's storage nor in any response received once A's session closed; A's
    tab and the page its back button gives back show nothing of A, and B can use them (independent review of UX-B2): its
    own ticket, its Portfolio tab, its own Risk; back to A, A's own values."""
    c = _context(browser, scene, [A])
    got, judged = [], [False]

    def received(r):
        if judged[0] and r.url.startswith(scene.origin):
            try:
                got.append((r.url, r.body().decode("utf-8", "replace")))
            except Exception:                               # noqa: BLE001 — a file from the cache, a page already left
                pass
    c.on("response", received)
    #: A: signed in, its asset page, then its Profile's first step answered; its choices kept in the browser
    p = _page(c, scene, "/")
    _connect(p)
    _signed_in(p, A)
    p.goto(scene.origin + "/asset/avax/")
    _ticket(p, "Set a size")                                            # a blank ticket (framing 88, C17)
    assert _dot(p) == (False, False)                                    # A's risk profile: its three settings set
    p.goto(scene.origin + "/portfolio/risk/set/")
    p.fill("input", "73519")
    p.click("text=Continue")
    p.wait_for_selector("text=2 of 3")
    p.evaluate("() => { localStorage.setItem('oi.ideas', '{\"long\":[\"a-key\"],\"short\":[]}');"
               " sessionStorage.setItem('oi.ideas.at', '/strategies/?a=1'); }")
    #: a second tab, A's; there the wallet passes to B — A's session closed first: from then on, nothing of A
    q = _page(c, scene, "/")
    _signed_in(q, A)
    _pass_to(q, B)
    judged[0] = True
    _connect(q)
    _signed_in(q, B)
    _chip_of(p, B)                                                      # A's tab: B's page now
    p.wait_for_selector("text=1 of 3")
    assert p.input_value("input") == ""                               # B's Profile: no capital of A's
    #: A'S BACK BUTTON: the asset page as A left it, given back — masked, then B's
    p.go_back()
    early = p.evaluate(MASKED) or profile.short_address(A) not in _shown(p)
    p.wait_for_function("() => document.querySelector('.top .achip') && !document.documentElement.classList"
                        ".contains('oi-closed')", timeout=10000)
    _chip_of(p, B)                                                      # B's chip there, never a ticket of A's
    assert early and p.url == scene.origin + "/asset/avax/"
    #: B USABLE THERE (independent review of UX-B2): its own ticket, its Portfolio tab and page — at a phone's width too
    _ticket(p, "Enable trading")
    _b_usable(p, scene, 1280)
    _b_usable(p, scene, 400)
    p.set_viewport_size({"width": 1280, "height": 900})
    p.goto(scene.origin + "/asset/avax/")
    _ticket(p, "Enable trading")
    for page in (p, q):
        shown, stored = _shown(page), _stored(page)
        assert not [m for m in MARKS_OF_A if m in shown or m in stored or m in stored.lower()], (page.url, shown[:300])
        assert page.evaluate("[localStorage.getItem('oi.ideas'), sessionStorage.getItem('oi.ideas.at')]") == [None, None]
    assert [u for u, _ in got if "/api/account/part" in u] and [u for u, _ in got if "/portfolio/risk/set/" in u]
    assert not [(u, m) for u, body in got for m in MARKS_OF_A if m in body]
    #: BACK TO A: A's own values, as A left them
    judged[0] = False
    _pass_to(q, A)
    _connect(q)
    _signed_in(q, A)
    p.goto(scene.origin + "/portfolio/risk/set/")
    _chip_of(p, A)
    p.wait_for_function("() => /^73,?519$/.test((document.querySelector('input') || {}).value || '')")
    assert _dot(p) == (False, False)
    part = p.evaluate("fetch('/api/account/part', {cache: 'no-store'}).then(r => r.json())")
    assert part["account"] == A.lower() and part["markets"]["states"] == {"COINA": "a-only-word"}
