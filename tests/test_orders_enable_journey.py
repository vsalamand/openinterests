"""« ENABLE TRADING », THE WHOLE JOURNEY IN A REAL BROWSER (trading plan, lot L1; UX-B1 sheet 03): the stack the Testnet
scene serves (`scripts/wallet/serve_local.py --trading`) — the shipped dashboard's server in « session » mode, the
desk's real routes, the product's signer on its own origin — over Hyperliquid's double. A wallet signs in (the fake
wallet, `tests/fake_wallet.py`), opens an asset: its ticket says « Enable trading »; the sheet says what the key may
do and until when; the wallet signs the approval on its own chain; the server checks, relays and reads the agent back;
the first signed action — the market's leverage, unchanged — is prepared, signed by the signer, relayed once and read
back; the press then says « Place order », again after a reload. The wallet's signature is recovered through the strict table
(`tests/account_signin_table.py`); the agent's, for real when the pinned SDK is installed (this Mac's run), else trusted
to be the signer's (CI's journeys have no SDK: the real recovery is `test_orders_sdk.py`'s)."""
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

import pytest

from tests.ports import served

from openinterests.orders import relay as RL
from openinterests.orders import signer as SG
from openinterests.orders import state as ST
from tests.account_signin_table import TableSignIn
from tests.fake_wallet import FAKE_WALLET_JS
from tests.inplace_harness import Held
from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_relay import Hyperliquid
from tests.test_wallet_window import REPO, _connect, _free, _me, _serve_local, _signed_in

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]
B = "0x" + "b7" * 20
REAL = importlib.util.find_spec("hyperliquid") is not None and importlib.util.find_spec("eth_account") is not None


@pytest.fixture
def stack(tmp_path, monkeypatch):
    sl = _serve_local()
    port, api, sport = _free(), _free(), _free()
    origin, signer = f"http://localhost:{port}", f"http://localhost:{sport}"
    env = {"OI_ACCOUNT_MODE": "session", "OI_PUBLIC_ORIGIN": origin, "OI_NETWORK": "testnet", "OI_TRADING": "testnet",
           "OI_SESSION_STORE": str(tmp_path / "account-sessions.json")}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    site = sl.prepare(tmp_path / "data", origin)
    from openinterests.app import web_decide as W
    desk = sl.trading_desk(tmp_path / "data")
    desk.signin = TableSignIn(origin)                           # test code, in its own process (plan A5 §8, I3)
    hl, typed = Hyperliquid(), {}
    hl.withdrawable = "1000.0"
    desk.trading = t = RL.Trading(desk.service._momentum, net="testnet", signer=signer, hl=hl, desk=desk)
    t.budget.minute = 10 ** 9                       # the double's minute is not Hyperliquid's: `test_orders_read_budget`
    t._recover_typed = lambda data, sig: typed.get((json.dumps(data, sort_keys=True), sig["r"]))
    if not REAL:
        t._recover_l1 = lambda prep, sig: prep["agent"]
    servers = [W.serve(desk, api), SG.serve(sport, origin)]
    dash_log = tmp_path / "dashboard.log"
    dash = subprocess.Popen([sys.executable, str(REPO / "scripts/machine/dashboard_server.py"), "--directory", str(site),
                             "--port", str(port), "--api", str(api)], env={**os.environ, **env},
                            stdout=open(dash_log, "w"), stderr=subprocess.STDOUT)
    served(dash, origin + "/oi.css", dash_log)

    def sign_typed(text, address):
        r = "0x" + hashlib.sha256(f"{text}|{address}".encode()).hexdigest()
        typed[(json.dumps(json.loads(text), sort_keys=True), hex(int(r, 16)))] = address.lower()
        return r + "1" * 64 + "1b"
    yield types.SimpleNamespace(origin=origin, signer=signer, hl=hl, table=desk.signin, sign_typed=sign_typed,
                                root=desk.service._momentum, browser_reads=[], desk=desk)
    dash.terminate()
    for s in servers:
        s.shutdown()


#: HYPERLIQUID'S READS MADE BY THE PAGE ITSELF (lot L5; mandate §4.3): answered by the same double, from another site
INFO = "https://api.hyperliquid-testnet.xyz/info"


def _hl(stack, route):
    cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}
    if route.request.method == "OPTIONS":
        return route.fulfill(status=204, headers=cors)
    body = json.loads(route.request.post_data)
    stack.browser_reads.append(body)
    try:
        got = type(stack.hl).info(stack.hl, body)
    except OSError:
        return route.fulfill(status=502, headers=cors)
    route.fulfill(status=200, headers=cors, content_type="application/json", body=json.dumps(got, default=str))


#: THE PAGE'S STREAM AT HYPERLIQUID (lever W: a gesture's after-reads posted on it): its subscriptions passed on to the
#: real stream as before; its `post`s answered by the same double — refused « 429 » or never answered when the test sets
#: `stack.ws_refuse` ("429", "abort"), as its `info` route is
WS = re.compile(r"^wss://api\.hyperliquid(-testnet)?\.xyz/ws$")


def stream(stack):
    def handle(ws):
        server = ws.connect_to_server()

        def on(m):
            try:
                d = json.loads(m)
            except (TypeError, ValueError):
                d = None
            if not isinstance(d, dict) or d.get("method") != "post":
                return server.send(m)
            body, refuse = d["request"]["payload"], getattr(stack, "ws_refuse", None)
            if refuse == "abort":
                return
            if refuse == "429":
                resp = {"type": "error", "payload": "429 Too Many Requests"}
            else:
                stack.browser_reads.append(body)
                try:
                    resp = {"type": "info", "payload": {"type": body.get("type"), "data": type(stack.hl).info(stack.hl, body)}}
                except OSError:
                    return
            ws.send(json.dumps({"channel": "post", "data": {"id": d["id"], "response": resp}}, default=str))
        ws.on_message(on)
    return handle


def _open(browser, stack, width):
    c = browser.new_context(viewport={"width": width, "height": 900})
    c.add_init_script("if (!localStorage.getItem('fw')) localStorage.setItem('fw', %s);"
                      % json.dumps(json.dumps({"accounts": [B], "chainId": 42161})))
    ours = "|".join(re.escape(o) for o in (stack.origin, stack.signer))
    c.route(re.compile(rf"^(?!(?:{ours})/).*"), lambda r: r.abort())
    c.route(INFO, lambda r: _hl(stack, r))
    c.route_web_socket(WS, stream(stack))
    c.expose_function("oiFakeSign", lambda text, addr: stack.table.sign(text, addr))
    c.expose_function("oiFakeSignTyped", stack.sign_typed)
    c.add_init_script(FAKE_WALLET_JS)
    p = c.new_page()
    p.goto(stack.origin + "/")
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, B)
    return p


PRESS, GO = '#oiprep [data-go="enable"]', "#oiprep .go"
PLACE = f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Place order'; }})"
#: THE TICKET ENABLED, NOTHING PREPARED YET: its button names the first level missing (manual-trade mandate §1.3) — under
#: capital contract R8 (2026-11-29) the stop is optional, the size first: « Set a size »
NO_SIZE_YET = (f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Set a size'"
               " && b.disabled; })")
#: THE TICKET BACK BLANK AFTER ITS ORDER OR ITS POSITION ENDED (Vincent, 2026-11-27): its button names the size missing,
#: no price of the trade left in it
BLANK = (f"(() => {{ const b = document.querySelector('{GO}'), P = document.querySelector('#oiprep');"
         " return b && b.textContent === 'Set a size' && !P.hasAttribute('aria-busy')"
         " && !P.querySelector('[data-menu=stop].eb,[data-menu=target].eb,[data-menu=entry].eb'); })")


@pytest.mark.parametrize("width", (1280, 400))
def test_enable_trading_approves_the_named_agent_then_signs_the_first_action(stack, browser, width):
    p = _open(browser, stack, width)
    p.goto(stack.origin + "/asset/avax/")
    p.wait_for_selector(PRESS)
    assert p.inner_text(PRESS) == "Enable trading"
    p.click(PRESS)
    p.wait_for_selector(".oien .pbox")
    rows = p.inner_text(".oien .pbox")
    for said in ("Enable trading", "Trades on your whole account and its sub-accounts", "Cannot withdraw or transfer",
                 "Key kept in this browser", "Valid until", "Cancel", "Revoke on Hyperliquid ↗"):
        assert said in rows
    assert p.get_attribute(".oien .erev", "href") == "https://app.hyperliquid-testnet.xyz/API"
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/03-enable-{width}.png")
    p.click(".oien .eg")
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Set a size'"
                        " && b.disabled && !document.querySelector('.oien'); })", timeout=15000)
    for _ in range(100):                                       # the first signed action follows the approval
        if len(stack.hl.sent) == 2:
            break
        p.wait_for_timeout(100)
    approve, leverage = [x["action"] for x in stack.hl.sent]
    agent = approve["agentAddress"]
    assert approve["signatureChainId"] == "0xa4b1" and approve["hyperliquidChain"] == "Testnet"
    assert approve["agentName"].startswith("openinterests valid_until ")
    assert leverage == {"type": "updateLeverage", "asset": 1, "isCross": True, "leverage": 5}
    assert stack.hl.sent[1]["expiresAfter"] - stack.hl.sent[1]["nonce"] <= 30_000
    assert ST.State(stack.root, B, "testnet").agent()["address"] == agent
    calls = [c["method"] for c in p.evaluate("window.__fwCalls || []")]
    assert calls.count("eth_signTypedData_v4") == 1                       # one wallet signature, then none
    p.reload()
    p.wait_for_function(NO_SIZE_YET)
    assert _me(p) == B.lower() and len(stack.hl.sent) == 2              # nothing more sent by the reload


#: EVERY MOMENT THE SESSION'S MASK IS ON (`wallet.py`, `html.oi-closed`: the whole page hidden), seen as it is set — a
#: MutationObserver on <html>'s class and its value before each change, so a mask lifted before the next frame — or in
#: the same task (Codex adversarial review of 53ab50da) — is seen too
MASKS = """(() => { window.__mask = []; const H = document.documentElement, on = v => / oi-closed /.test(' ' + (v || '') + ' ');
  new MutationObserver(ms => ms.forEach(m => { if (on(m.oldValue) || on(H.className)) window.__mask.push(performance.now() | 0); }))
    .observe(H, {attributes: true, attributeFilter: ['class'], attributeOldValue: true}); })()"""


def test_enable_trading_reads_the_page_again_without_ever_masking_it(stack, browser):
    """Defect seen on Testnet's journey (2026-11-23): « Enable trading » reads the page again 0, 2 and 6 s after it
    (`ui.SIGNED_JS`, `again`) by a `pageshow` it dispatches itself; the session's watch took it for the page restored
    from the browser's cache (`wallet.py`, `recheck`) — the whole page hidden until /api/account/me answered, three
    times, the session unchanged. Now never masked; the page still read again (its 6 s read)."""
    p = _open(browser, stack, 1280)
    p.goto(stack.origin + "/asset/avax/")
    p.wait_for_selector(PRESS)
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.wait_for_timeout(1300)                                    # the session's watch set (`test_wallet_window._watched`)
    p.evaluate(MASKS)
    views = []
    p.on("request", lambda r: views.append(time.monotonic()) if "/api/asset/view" in r.url else None)
    p.click(PRESS)
    p.click(".oien .eg")
    for _ in range(100):
        if len(stack.hl.sent) == 2:
            break
        p.wait_for_timeout(100)
    t = time.monotonic()
    p.wait_for_timeout(7500)
    assert p.evaluate("window.__mask") == []
    assert any(t + 4.5 < v < t + 7.5 for v in views), [round(v - t, 2) for v in views]


@pytest.fixture
def cached_browser():
    """A browser that keeps a page left in its back/forward cache (Playwright turns it off; its headless shell never
    restores one: Chromium's own headless here)."""
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as pw:
        b = pw.chromium.launch(ignore_default_args=["--disable-back-forward-cache"],
                               **({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM")
                                  else {"channel": "chromium"}))
        yield b
        b.close()


def test_a_page_restored_from_the_browser_s_cache_is_still_masked_until_its_session_is_asked(stack, cached_browser):
    """The protection the fix above keeps (plan A5 §5, lot L3): the page shown again from the back/forward cache — a
    `pageshow` the browser makes — is masked at once and asks its session before showing an account's figure."""
    p = _open(cached_browser, stack, 1280)

    def cacheable(route):                       # the product's pages say `no-store`: never kept in that cache otherwise
        r = route.fetch()
        route.fulfill(response=r, headers={k: v for k, v in r.headers.items() if k.lower() != "cache-control"})
    p.context.route(stack.origin + "/**", cacheable)
    p.goto(stack.origin + "/asset/avax/")
    p.wait_for_selector(PRESS)
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.wait_for_timeout(1300)
    p.evaluate(MASKS + "; window.__shown = []; window.addEventListener('pageshow', "
               "e => window.__shown.push([e.persisted, e.isTrusted]))")
    p.evaluate("location.href = '/markets/'")
    p.wait_for_url("**/markets/")
    asked = Held(p, "**/api/account/me", count=1)               # its session's answer held: the page masked meanwhile
    p.go_back(wait_until="commit")
    p.wait_for_function("() => window.__shown && window.__shown.length > 0", timeout=10000)
    assert p.evaluate("window.__shown") == [[True, True]]                 # restored from the cache, by the browser
    asked.wait(p)
    p.wait_for_timeout(300)
    assert p.evaluate("getComputedStyle(document.querySelector('.page')).visibility") == "hidden"
    asked.release(0)
    p.wait_for_function("() => !document.documentElement.classList.contains('oi-closed')", timeout=10000)
    assert p.inner_text(PRESS) == "Enable trading"

ENABLED = (f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Enable trading' && "
           "b.dataset.go === 'enable' && !b.disabled; })")
DEV = ("no key", "another agent", "signer", "status ")


def _orders(p):
    """Every call the page makes to the desk's trading routes, in order."""
    seen = []
    p.on("request", lambda r: seen.append(r.url.split("?")[0].rsplit("/api/orders/", 1)[-1])
         if "/api/orders/" in r.url else None)
    return seen


def _no_developer_text(p):
    said = " ".join(p.evaluate("[...document.querySelectorAll('.oitoast')].map(t => t.innerText)"))
    assert not any(w in said for w in DEV), said


def test_a_second_browser_without_the_key_says_enable_trading_and_its_approval_replaces_the_agent(stack, browser):
    """Trading plan rev. 2 §3 (« a second browser enabling trading replaces the first browser's agent »), mandate §5:
    the account enabled from a first browser, a second one — its signer's storage empty — opens the asset: the server
    records the account enabled, yet its ticket says « Enable trading », never « Place order », and nothing is prepared
    nor sent. Pressed: sheet 03, the wallet's approval of a NEW key under the same name, the agent recorded replaced."""
    p1 = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    first = ST.State(stack.root, B, "testnet").agent()["address"]
    p1.wait_for_function(PLACE, timeout=15000)
    p2 = _open(browser, stack, 1280)
    calls = _orders(p2)
    p2.goto(stack.origin + "/asset/avax/")
    p2.wait_for_function(ENABLED, timeout=15000)
    p2.wait_for_timeout(1500)                                  # the page's reads settled: still « Enable trading »
    assert p2.evaluate(ENABLED) and not p2.query_selector('#oiprep [data-go="place"]')
    assert stack.hl.sent == [] and not {"prepare", "relay"} & set(calls)
    p2.click(GO)
    p2.wait_for_selector(".oien .pbox")
    p2.click(".oien .eg")
    p2.wait_for_function(PLACE, timeout=15000)
    for _ in range(100):
        if len(stack.hl.sent) == 2:
            break
        p2.wait_for_timeout(100)
    approve = stack.hl.sent[0]["action"]
    assert approve["type"] == "approveAgent" and approve["agentName"].startswith("openinterests valid_until ")
    second = ST.State(stack.root, B, "testnet").agent()["address"]
    assert approve["agentAddress"] == second != first
    assert [a["address"] for a in stack.hl.agents] == [second]           # the same name: the first agent replaced
    _no_developer_text(p2)
    #: THE FIRST BROWSER, BACK ON ITS PAGE (Codex adversarial review of 4024ae92: a check once passed never kept for good):
    #: asked again, its ticket says « Enable trading » without a press
    p1.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p1.wait_for_function(ENABLED, timeout=15000)


def test_a_key_another_browser_replaced_is_never_used_its_press_leads_to_enable_trading(stack, browser):
    """The first browser's key, no longer the agent the server records (another browser enabled since): its « Place
    order » pressed is refused before anything is prepared or sent — no « no key », no wait — and the page returns to
    « Enable trading », its sheet open; reloaded, it says « Enable trading » at once; enabled again, a fresh key — never
    the replaced one — is approved."""
    p1 = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    first = ST.State(stack.root, B, "testnet").agent()["address"]
    p1.wait_for_function(PLACE.replace("'Place order'", "'Place order' && !b.disabled"), timeout=15000)
    p2 = _open(browser, stack, 1280)
    p2.goto(stack.origin + "/asset/avax/")
    p2.wait_for_function(ENABLED, timeout=15000)
    p2.click(GO)
    p2.click(".oien .eg")
    p2.wait_for_function(PLACE, timeout=15000)
    second = ST.State(stack.root, B, "testnet").agent()["address"]
    assert second != first
    for _ in range(100):
        if len(stack.hl.sent) == 2:
            break
        p2.wait_for_timeout(100)
    stack.hl.sent.clear()
    calls = _orders(p1)
    p1.click(GO)                                                # the first browser's page, drawn before the change
    p1.wait_for_selector(".oien .pbox", timeout=15000)
    p1.wait_for_function(ENABLED, timeout=15000)
    assert not {"prepare", "relay"} & set(calls) and stack.hl.sent == []
    _no_developer_text(p1)
    p1.click(".oien .ex")
    p1.reload()
    p1.wait_for_function(ENABLED, timeout=15000)
    p1.click(GO)
    p1.click(".oien .eg")
    p1.wait_for_function(PLACE, timeout=15000)
    third = ST.State(stack.root, B, "testnet").agent()["address"]
    assert third not in (first, second) and stack.hl.sent[0]["action"]["agentAddress"] == third
    _no_developer_text(p1)


def _renew(p, stack):
    p.goto(stack.origin + "/portfolio/settings/")
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.click("[data-oi-renew]")
    p.wait_for_selector(".oien .pbox")
    p.click(".oien .eg")


def _places(p, stack, agent):
    """The asset opened again: « Place order », pressed, signed by the key of `agent` and sent to Hyperliquid."""
    stack.hl.sent.clear()
    p.goto(stack.origin + "/asset/avax/")
    p.wait_for_function(PLACE.replace("'Place order'", "'Place order' && !b.disabled"), timeout=15000)
    given = []
    p.context.on("response", lambda r: given.append(r.json()["agent"])
                 if "/api/orders/prepared" in r.url and r.status == 200 else None)
    p.click(GO)
    for _ in range(200):
        if stack.hl.position:
            break
        p.wait_for_timeout(100)
    assert stack.hl.position and given and set(given) == {agent}
    assert ST.State(stack.root, B, "testnet").agent()["address"] == agent


@pytest.mark.parametrize("case", ("refused in the wallet", "not registered", "refused by Hyperliquid",
                                  "closed before it is sent"))
def test_a_renewal_that_does_not_end_leaves_this_browser_trading_with_its_key(stack, browser, case):
    """Defect read on 2026-12-22: « Renew » wrote the new key over the one in use at the press — whatever then failed,
    the page said « Enable trading » while Settings said « Enabled until », and the position could not be closed."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    agent = ST.State(stack.root, B, "testnet").agent()["address"]
    p.wait_for_function(PLACE, timeout=15000)
    if case == "not registered":
        p.context.route("**/api/orders/agent/register", lambda r: r.fulfill(status=409, body="{}"))
    elif case == "refused by Hyperliquid":
        stack.hl.refuse_types = {"approveAgent"}
    elif case == "refused in the wallet":
        p.evaluate("() => window.__fw.set({refuse: {eth_signTypedData_v4: 'reject'}})")
    else:
        #: THE PAGE CLOSED WHILE THE WALLET ASKS, never by a request held by a route: Chromium lets it go when its page
        #: closes (10 times in 40), the approval lands and the new key signs, rightly (run 51067090264)
        p.evaluate("() => window.__fw.set({refuse: {eth_signTypedData_v4: 'open'}})")
    with p.context.expect_event("request", lambda r: "/agent/register" in r.url):
        _renew(p, stack)
    if case == "closed before it is sent":
        p.wait_for_function("() => (window.__fwCalls || []).some(c => c.method === 'eth_signTypedData_v4')")
        q = p.context.new_page()
        p.close()
        p = q
    else:
        p.wait_for_function("() => !document.querySelector('.oien .eg').disabled", timeout=15000)
    stack.hl.refuse_types = set()
    _places(p, stack, agent)


@pytest.mark.parametrize("case", ("ended", "its page's answer lost", "Hyperliquid's answer and list lost"))
def test_a_renewal_applied_is_the_key_that_signs_even_when_its_answer_is_lost(stack, browser, case):
    """Applied at Hyperliquid, the former agent is replaced there: the new key is the one this browser signs with, though
    the page never heard it."""
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    former = ST.State(stack.root, B, "testnet").agent()["address"]
    p.wait_for_function(PLACE, timeout=15000)
    info = stack.hl.info
    if case == "its page's answer lost":
        p.route("**/api/orders/agent/approve", lambda r: (r.fetch(), r.abort()))
    elif case != "ended":
        def unread(body):
            if body["type"] == "extraAgents":
                raise OSError("down")
            return info(body)
        stack.hl.lose, stack.hl.info = {"approveAgent"}, unread
    _renew(p, stack)
    for _ in range(150):
        if stack.hl.agents[0]["address"] != former:
            break
        p.wait_for_timeout(100)
    p.wait_for_timeout(1500)
    stack.hl.lose, stack.hl.info = set(), info
    new = stack.hl.agents[0]["address"]
    assert new != former
    _places(p, stack, new)


def test_a_key_check_unanswered_never_shows_place_order_and_is_asked_again(stack, browser):
    """Codex adversarial re-pass on e7eb28ce: the account enabled elsewhere, this browser's check unanswered (the agent's
    record unread) — « Place order » stays unseen, its place kept; answered on a retry: « Enable trading »."""
    _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p2 = _open(browser, stack, 1280)
    p2.route("**/api/orders/agent", lambda r: r.fulfill(status=502, body="{}"))
    p2.goto(stack.origin + "/asset/avax/")
    p2.wait_for_selector('#oiprep [data-go="place"]', state="attached", timeout=15000)
    p2.wait_for_timeout(2000)
    assert p2.evaluate("getComputedStyle(document.querySelector('#oiprep [data-go=\"place\"]')).visibility") == "hidden"
    p2.unroute("**/api/orders/agent")
    p2.wait_for_function(ENABLED, timeout=15000)
    assert stack.hl.sent == []


def test_a_first_action_refused_after_the_approval_never_hides_the_approved_agent(stack, browser):
    """Codex adversarial review of 567ebbce: once Hyperliquid has approved and listed the agent, the page says trading is
    enabled — a refused first action does not undo the approval — and says the first action was not confirmed."""
    stack.hl.refuse_types = {"updateLeverage"}
    p = _open(browser, stack, 1280)
    p.goto(stack.origin + "/asset/avax/")
    p.wait_for_selector(PRESS)
    p.click(PRESS)
    p.click(".oien .eg")
    p.wait_for_function("document.body.innerText.indexOf('Signed action not confirmed') >= 0", timeout=15000)
    p.wait_for_function(NO_SIZE_YET)
    assert not p.query_selector(".oien") and ST.State(stack.root, B, "testnet").agent() is not None


@pytest.mark.parametrize("width", (1280, 400))
def test_place_order_then_close_position_signed_by_the_browser_alone(stack, browser, width):
    """Trading plan, lot L2: the ticket's figures placed — the leverage, the position's stop and Target, the `Ioc` entry,
    each signed in this browser, no wallet signature —, the position shown with its stop and Target as they rest; then
    « Close position », its review, its reduce-only close until flat; the ticket back."""
    from openinterests.orders import manual
    from openinterests.account import files as af
    from tests.profile_scene import set_profile
    with af.account(B):
        set_profile(stack.root, "10000", risk=("usd", "1"))
        manual.save_draft(stack.root, "AVAX", {"kind": "market", "stop": "10", "target": "12"}, now_ms=int(time.time() * 1000))
    p = _open(browser, stack, width)
    p.goto(stack.origin + "/asset/avax/")
    p.click(PRESS)
    p.click(".oien .eg")
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Place order'"
                        " && !b.disabled; })", timeout=15000)
    for _ in range(100):                                       # the approval and its first signed action, done
        if len(stack.hl.sent) == 2:
            break
        p.wait_for_timeout(100)
    stack.hl.sent.clear()
    shots = os.environ.get("OI_SHOTS")
    exchange = stack.hl.exchange                                # the entry and the close held a moment: their wait seen
    stack.hl.exchange = lambda pl: (time.sleep(1.5) if pl["action"].get("grouping") == "na" else None, exchange(pl))[1]

    def busy(word, shot):
        """THE BUTTON CARRIES THE WAIT (Vincent, 2026-11-18): its spinner and its words; no line added above it."""
        p.wait_for_function(f"(() => {{ const b = document.querySelector('#oiprep [aria-busy=true]'); return b && "
                            f"b.textContent === '{word}' && b.querySelector('.oisp'); }})", timeout=15000)
        assert not p.query_selector("#oiprep .cif")
        if shots:
            p.screenshot(path=f"{shots}/{shot}-{width}.png")
    p.click(GO)
    busy("Placing order…", "06-button-placing")
    p.wait_for_function("(() => { const h = document.querySelector('#oiprep .sumh'); return h && h.textContent === 'Long'; })",
                        timeout=20000)
    lev, prot, entry = [x["action"] for x in stack.hl.sent]
    assert (lev["type"], lev["isCross"], prot["grouping"], entry["orders"][0]["t"]) == (
        "updateLeverage", False, "positionTpsl", {"limit": {"tif": "Ioc"}})
    block = p.inner_text("#oiprep")
    #: ITS STOP AND TARGET AT THEIR PRICES, EACH ITS P&L BESIDE IT (framing 88, C17: « the position's P&L beside its Stop
    #: and Target »)
    rows = block.replace("\t", "\n")
    assert re.search(r"Stop\n−\$[\d.,]+\n\$10\.000\n", rows) and re.search(r"Target\n\+\$[\d.,]+\n\$12\.000\n", rows), rows
    assert "not resting" not in block and stack.hl.position > 0
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/07-position-signed-{width}.png")
    stack.hl.sent.clear()
    p.click('#oiprep [data-go="close"]')
    p.wait_for_selector(".wz .wzc .hr")
    #: THE INTERMITTENT EMPTY REVIEW (CI, #1466's head 8a58d445, 2 runs of 3: `.wz .wzc` read empty beside a `.hr`):
    #: kept under watch until explained (Vincent, 2026-11-21) — on a failure, every window open and the block's state
    wins = p.evaluate("[...document.querySelectorAll('.wz')].map(w => ({text: w.innerText.slice(0, 200), "
                      "html: w.outerHTML.slice(0, 600)}))")
    block = p.evaluate("(() => { const b = document.querySelector('#oiprep'); return b && {signed: b.hasAttribute("
                       "'data-signed'), template: !!b.querySelector('template[data-oi-close]'), busy: "
                       "!!b.querySelector('[aria-busy=true]')}; })()")
    assert "limit 1% from mid" in p.inner_text(".wz .wzc"), {"windows": wins, "block": block}
    p.click(".wz .cl")
    busy("Closing…", "07b-button-closing")
    #: THE TICKET BACK BLANK ONCE THE POSITION IS CLOSED (Vincent, 2026-11-27): its preparation consumed by its entry
    p.wait_for_function(BLANK, timeout=20000)
    assert "Closed" in p.evaluate("[...document.querySelectorAll('.oitoast:not(.no)')].map(t => t.innerText).join(' ')")                 # its end said, as a success
    if shots:
        p.wait_for_timeout(300)
        p.screenshot(path=f"{shots}/07c-closed-{width}.png")
    (close,) = [x["action"] for x in stack.hl.sent]
    assert close["orders"][0]["r"] is True and stack.hl.position == 0 and stack.hl.resting == {}
    calls = [c["method"] for c in p.evaluate("window.__fwCalls || []")]
    assert calls.count("eth_signTypedData_v4") == 1                       # « Enable trading »'s alone


def _trading(stack, browser, width, draft):
    """Lot L3's journeys: the account's risk and its draft, the page opened, trading enabled (its first action done)."""
    from openinterests.orders import manual
    from openinterests.account import files as af
    from tests.profile_scene import set_profile
    with af.account(B):
        set_profile(stack.root, "10000", risk=("usd", "1"))
        manual.save_draft(stack.root, "AVAX", draft, now_ms=int(time.time() * 1000))
    p = _open(browser, stack, width)
    p.goto(stack.origin + "/asset/avax/")
    p.click(PRESS)
    p.click(".oien .eg")
    for _ in range(150):
        if len(stack.hl.sent) == 2:
            break
        p.wait_for_timeout(100)
    stack.hl.sent.clear()
    return p


def _head(p, words, timeout=20000):
    p.wait_for_function(f"(() => {{ const h = document.querySelector('#oiprep .sumh'); return h && h.textContent === "
                        f"{json.dumps(words)}; }})", timeout=timeout)


@pytest.mark.parametrize("width", (1280, 400))
def test_a_limit_rests_on_the_book_then_cancel_order_removes_it_and_its_stop(stack, browser, width):
    """Trading plan, lot L3 (UX-B1 05, 08): the ticket's limit — its one uncovered case behind the ⓘ of its Stop line
    (framing 88 §6: the Order line left the ticket) — placed: the leverage, the position's stop alone, the `Gtc` limit
    with its Target attached; the order on the book; « Cancel order », its button carrying the wait; « Cancelled », the
    ticket back, nothing left at Hyperliquid."""
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Place order'"
                        " && !b.disabled; })", timeout=15000)
    tip = '#oiprep [data-row="stop"] .oii'
    assert p.get_attribute(tip, "data-tip") == "A rest filled after the stop closed the position has no stop"
    shots = os.environ.get("OI_SHOTS")
    if shots:
        p.click(tip)
        p.screenshot(path=f"{shots}/05-limit-tip-{width}.png")
        p.keyboard.press("Escape")
    p.click(GO)
    _head(p, "Long · Limit")
    assert [x["action"].get("grouping") or x["action"]["type"] for x in stack.hl.sent] == [
        "updateLeverage", "positionTpsl", "normalTpsl"]
    if shots:
        p.screenshot(path=f"{shots}/08-order-resting-{width}.png")
    exchange = stack.hl.exchange                                  # the cancel held a moment: its wait seen
    stack.hl.exchange = lambda pl: (time.sleep(1.2), exchange(pl))[1]
    p.click('#oiprep [data-go="cancel-order"]')
    p.wait_for_function("(() => { const b = document.querySelector('#oiprep [aria-busy=true]'); return b && "
                        "b.textContent === 'Cancelling…'; })", timeout=15000)
    #: THE TICKET BACK BLANK (Vincent, 2026-11-27: « le bloc de trade ne se réinitialise pas après l'annulation d'un
    #: ordre : il garde les chiffres précédents »): the preparation its entry took is consumed, as the trader's Review
    #: order consumes it — never the cancelled order's figures offered again
    p.wait_for_function(BLANK, timeout=30000)
    assert "Cancelled" in p.evaluate("[...document.querySelectorAll('.oitoast:not(.no)')].map(t => t.innerText).join(' ')")
    assert stack.hl.resting == {} and stack.hl.position == 0
    assert [c["method"] for c in p.evaluate("window.__fwCalls || []")].count("eth_signTypedData_v4") == 1


def test_set_stop_on_a_position_without_one_by_the_stop_s_window(stack, browser):
    """Trading plan, lot L3 (UX-B1 10): a position held with no stop resting — « Set stop › » in its place; its price
    window, a price typed with a comma, Confirm: the position's stop alone, signed here; « Stop set », the stop shown."""
    from decimal import Decimal as D
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    stack.hl.position, stack.hl.entry = D("2"), D("10.5")
    p.reload()
    p.wait_for_selector('#oiprep [data-menu="stop"].set', timeout=20000)
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/10-not-protected-1280.png")
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", "9,5")
    p.click(".pm .pmt .pgo")
    _said(p, "Stop set", timeout=20000)
    (sent,) = [x["action"] for x in stack.hl.sent]
    assert sent["grouping"] == "positionTpsl" and sent["orders"][0]["t"]["trigger"]["triggerPx"] == "9.5"
    p.wait_for_function("document.querySelector('#oiprep').innerText.indexOf('$9.500') >= 0", timeout=15000)


@pytest.mark.parametrize("width", (1280, 400))
def test_a_limit_filled_in_part_then_cancel_the_rest_keeps_the_stop_and_the_position_s_target(stack, browser, width):
    """Trading plan, lot L3 (UX-B1 09), the case Testnet's bots do not let a scene show (BILAN §3): the limit filled in
    part — « Long · partly filled », its stop waiting for the entry's end, its Target for the full fill, « Cancel the
    rest »; pressed: the rest cancelled — its attached Target with it (H1) —, the position's Target placed — the stop
    kept."""
    from decimal import Decimal as D
    p = _trading(stack, browser, width, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{GO}'); return b && b.textContent === 'Place order'"
                        " && !b.disabled; })", timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
    stack.hl.fill_rest(D("2"))
    p.reload()
    _head(p, "Long · partly filled")
    block = p.inner_text("#oiprep")
    #: ITS STOP'S WAIT NAMED BY ITS ⓘ; NO ORANGE WORD IN THE BLOCK (framing 88, C18: « after the full fill » gone)
    assert "after the full fill" not in block and p.query_selector('#oiprep [data-tip="After the entry · cancel the rest first"]')
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/09-limit-partial-{width}.png")
    stack.hl.sent.clear()
    p.click('#oiprep [data-wz="cancel-rest"]')
    _said(p, "Cancelled", timeout=30000)
    _head(p, "Long")
    #: THE ATTACHED TARGET GONE WITH ITS PARENT (H1, signed trials of 2026-11-16, cancel-keeps-protected-SUI: a parent
    #: filled in part too; the double aligned in 00be4580) — nothing left to remove after the position's Target
    assert [x["action"].get("grouping") or x["action"]["type"] for x in stack.hl.sent] == ["cancel", "positionTpsl"]
    assert sorted((v["tpsl"], v["pos"]) for v in stack.hl.resting.values()) == [("sl", True), ("tp", True)]
    assert stack.hl.position == D("2")


def _said(p, word, timeout=30000):
    p.wait_for_function("[...document.querySelectorAll('.oitoast:not(.no)')].some(t => t.innerText.indexOf("
                        f"{json.dumps(word)}) >= 0)", timeout=timeout)


def test_move_stop_move_target_and_reduce_on_a_signed_position_by_today_s_windows(stack, browser):
    """Trading plan, lot L4: a position placed here shows the trader's gestures — its Stop and Target windows, « Reduce »
    and its quarters —, each sent at its Confirm, signed here, its end a toast; no wallet signature but the approval."""
    from decimal import Decimal as D
    p = _trading(stack, browser, 1280, {"kind": "market", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE, timeout=15000)
    p.click(GO)
    _head(p, "Long")
    stack.hl.sent.clear()
    for key, price, word in (("stop", "10,2", "Stop updated"), ("target", "13", "Target updated")):
        p.click(f'#oiprep [data-menu="{key}"]')
        p.fill(".pm .pin", price)
        p.click(".pm .pmt .pgo")
        _said(p, word)
        p.wait_for_selector(".pm", state="detached")
    p.wait_for_function("document.querySelector('#oiprep').innerText.indexOf('$10.200') >= 0", timeout=15000)
    assert [c["method"] for c in p.evaluate("window.__fwCalls || []")].count("eth_signTypedData_v4") == 1
    stack.hl.position = D("4")                                  # 4 held: a quarter above Hyperliquid's $10
    p.reload()
    _head(p, "Long")
    sent = len(stack.hl.sent)
    #: A VALUE OF THE PAGE NEVER BECOMES MARKUP (security review of 509f0bde, DOM XSS): a coin, a size, a part written as
    #: markup into the review are shown as text — no element injected, no handler run
    bad = '"><img src=x onerror="window.__oiX=1">'
    p.evaluate("b => { const P = document.querySelector('#oiprep'); P.dataset.coin = b; P.dataset.size = b; }", bad)
    p.click('#oiprep [data-wz="reduce"]')
    p.evaluate("b => { document.querySelector('.wz .wzp button.on').dataset.v = b; }", bad)
    p.click(".wz .wzf .go")
    p.wait_for_selector('.wz .wzf [data-oi-reduce]')
    assert not p.query_selector(".wz img") and p.evaluate("window.__oiX") is None and bad in p.inner_text(".wz .wzc")
    p.click(".wz .wzf .no")
    p.reload()
    _head(p, "Long")
    for keep in (True, False):
        #: ITS PART, THEN ITS REVIEW AS THE TRADER'S (Codex adversarial review of 509f0bde): Next sends nothing
        p.click('#oiprep [data-wz="reduce"]')
        p.click('.wz .wzp [data-v="0.25"]')
        p.click(".wz .wzf .go")
        p.wait_for_selector('.wz .wzf [data-oi-reduce]')
        assert p.inner_text(".wz .wzf [data-oi-reduce]") == "Reduce 25%" and len(stack.hl.sent) == sent
        assert "4 AVAX · Long" in p.inner_text(".wz .wzc")
        p.click(".wz .wzf .no" if keep else ".wz .wzf [data-oi-reduce]")
    assert not p.query_selector(".wz")
    _said(p, "Reduced")
    assert [x["action"]["type"] for x in stack.hl.sent] == ["batchModify", "batchModify", "order"]
    assert stack.hl.position == 3 and stack.hl.sent[-1]["action"]["orders"][0]["r"] is True


def test_modify_order_by_the_stop_s_window_of_the_order_on_the_book(stack, browser):
    """Trading plan, lot L4 (§6.4): the order on the book, its stop moved away by its window — « Cancel », then the limit
    placed again at the new figures, its stop first, then the limit and its attached Target in one `order` (the decision
    of 2026-11-23) —; « Order updated », the new figures read back."""
    p = _trading(stack, browser, 1280, {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    p.wait_for_function(PLACE, timeout=15000)
    p.click(GO)
    _head(p, "Long · Limit")
    stack.hl.sent.clear()
    p.click('#oiprep [data-menu="stop"]')
    p.fill(".pm .pin", "9,9")
    p.click(".pm .pmt .pgo")
    _said(p, "Order updated")
    assert [x["action"]["type"] + "/" + x["action"].get("grouping", "") for x in stack.hl.sent] == [
        "cancel/", "cancel/", "order/positionTpsl", "order/normalTpsl"]
    limit, target = stack.hl.sent[-1]["action"]["orders"]
    assert limit["s"] == target["s"] and stack.hl.sent[2]["action"]["orders"][0]["t"]["trigger"]["triggerPx"] == "9.9"
    p.wait_for_function("document.querySelector('#oiprep').innerText.indexOf('$9.9000') >= 0", timeout=15000)


#: EVERY REFUSAL OF A CONTENT POLICY, IN EVERY FRAME, KEPT FOR THE TEST — but this harness's own: Playwright evaluates its
#: waits' predicates by `eval` in the page (`UtilityScript.evaluate`, no source file), refused as it should be
#: A REFUSAL ONLY: every page's policy is enforced since framing 91, lot 6 (`policy.py`) — a report, were one sent, is
#: no refusal
WATCH_CSP = ("window.__csp=[];document.addEventListener('securitypolicyviolation',function(e){"
             "if(e.blockedURI==='eval'&&!e.sourceFile)return;if(e.disposition==='report')return;"
             "window.__csp.push(e.violatedDirective+' '+e.blockedURI+' '+e.sourceFile+':'+e.lineNumber);});")


def test_the_pages_that_sign_run_under_their_policy_and_disable_trading_ends_all_three(stack, browser):
    """Trading plan, lot L6 (mandate §5; UX-B1 mockup 12): the asset's page and Settings served with their policy
    enforced — trading enabled, the Markets column read apart, Settings opened: not one refusal. Settings says the agent's
    end; « Disable trading »: one wallet signature approving, under the agent's name, an address our server made; the
    agent forgotten; this browser's key erased; the session closed."""
    p = _open(browser, stack, 1280)
    p.context.add_init_script(WATCH_CSP)
    said = []
    p.on("console", lambda m: said.append(m.text)
         if "Content Security Policy" in m.text and "report-only" not in m.text else None)
    r = p.goto(stack.origin + "/asset/avax/")
    assert "script-src 'self' 'unsafe-hashes'" in r.headers["content-security-policy"]
    p.click(PRESS)
    p.click(".oien .eg")
    p.wait_for_function(NO_SIZE_YET, timeout=15000)
    p.wait_for_selector("#oimd .mdc, .bpanel .mdc", state="attached", timeout=15000)
    assert p.evaluate("window.__csp") == [] and said == []
    agent = ST.State(stack.root, B, "testnet").agent()
    r = p.goto(stack.origin + "/portfolio/settings/")
    assert "frame-src 'self' " + stack.signer in r.headers["content-security-policy"]
    text = p.inner_text(".psets")
    for row in ("Trading · Enabled until", "Renew", "Disable trading", "Revoke on Hyperliquid ↗", "This browser · Signed in",
                "Sign out", "Withdraw on Hyperliquid ↗"):
        assert row in text
    assert p.evaluate("window.__csp") == [] and said == []
    if os.environ.get("OI_SHOTS"):
        p.screenshot(path=f"{os.environ['OI_SHOTS']}/12-settings-1280.png")
    stack.hl.sent.clear()
    p.click("[data-oi-disable]")
    #: ON THE HOME, NEVER SETTINGS AGAIN (scene S-A, Vincent 2026-11-19: « ça ouvre automatiquement la fenêtre de
    #: connexion » — Settings is an account's page: a visitor's opens Connect by itself)
    p.wait_for_url(stack.origin + "/home/", timeout=15000)
    p.wait_for_selector("[data-oi-connect]", timeout=15000)
    p.wait_for_timeout(1500)
    assert not p.query_selector(".oiconn")
    assert _me(p) is None and ST.State(stack.root, B, "testnet").agent() is None
    [approve] = [x["action"] for x in stack.hl.sent]
    assert approve["type"] == "approveAgent" and approve["agentAddress"] != agent["address"]
    assert approve["agentName"].startswith("openinterests valid_until ")
    assert p.evaluate("window.__csp") == [] and said == []
    s = p.context.new_page()
    s.goto(stack.signer + "/")
    assert s.evaluate("Object.keys(localStorage).filter(k => k.indexOf('oi.agent.') === 0)") == []


def test_a_wallet_disconnect_during_disable_trading_still_closes_the_session_for_good(stack, browser):
    """Codex adversarial re-pass of a834d040: a wallet event while « Disable trading » awaited its approval or its key's
    erasure paused the session and left the page — the close never sent, the session resumable without a signature. The
    close is armed from the press (Vincent, 2026-11-19: sign-out pauses; « Disable trading » closes)."""
    signed, real = [], stack.table.sign
    stack.table.sign = lambda text, address: (signed.append(address.lower()), real(text, address))[1]
    p = _open(browser, stack, 1280)
    p.goto(stack.origin + "/asset/avax/")
    p.click(PRESS)
    p.click(".oien .eg")
    p.wait_for_function(NO_SIZE_YET, timeout=15000)
    p.goto(stack.origin + "/portfolio/settings/")
    p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.wait_for_timeout(1300)                                            # the watch set, after its second
    p.evaluate("""() => { const F = window.fetch;
      window.fetch = function (u, o) {
        if (String(u).indexOf('/api/orders/agent/approve') >= 0) {
          setTimeout(() => window.__fw.emit('disconnect', {code: 4900}), 200);
          return new Promise(r => setTimeout(r, 2500)).then(() => F.call(window, u, o)); }
        return F.apply(window, arguments); }; }""")
    p.click("[data-oi-disable]")
    p.wait_for_url(stack.origin + "/home/", timeout=15000)
    p.wait_for_selector("[data-oi-connect]", timeout=15000)
    assert _me(p) is None
    _connect(p)
    _signed_in(p, B)
    assert signed == [B.lower(), B.lower()]                             # closed, not paused: the wallet signed again
