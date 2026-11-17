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
import urllib.request

import pytest

from openinterests.orders import relay as RL
from openinterests.orders import signer as SG
from openinterests.orders import state as ST
from tests.account_signin_table import TableSignIn
from tests.fake_wallet import FAKE_WALLET_JS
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
    env = {"OI_ACCOUNT_MODE": "session", "OI_PUBLIC_ORIGIN": origin, "OI_NETWORK": "testnet",
           "OI_SESSION_STORE": str(tmp_path / "account-sessions.json")}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    site = sl.prepare(tmp_path / "data", origin)
    from openinterests.research.momentum_breakout import web_decide as W
    desk = sl.trading_desk(tmp_path / "data")
    desk.signin = TableSignIn(origin)                           # test code, in its own process (plan A5 §8, I3)
    hl, typed = Hyperliquid(), {}
    desk.trading = t = RL.Trading(desk.service._momentum, net="testnet", signer=signer, hl=hl)
    t._recover_typed = lambda data, sig: typed.get((json.dumps(data, sort_keys=True), sig["r"]))
    if not REAL:
        t._recover_l1 = lambda prep, sig: prep["agent"]
    servers = [W.serve(desk, api), SG.serve(sport, origin)]
    dash = subprocess.Popen([sys.executable, str(REPO / "scripts/machine/dashboard_server.py"), "--directory", str(site),
                             "--port", str(port), "--api", str(api)], env={**os.environ, **env})
    for _ in range(100):
        try:
            urllib.request.urlopen(origin + "/oi.css", timeout=1)
            break
        except OSError:
            time.sleep(0.1)

    def sign_typed(text, address):
        r = "0x" + hashlib.sha256(f"{text}|{address}".encode()).hexdigest()
        typed[(json.dumps(json.loads(text), sort_keys=True), hex(int(r, 16)))] = address.lower()
        return r + "1" * 64 + "1b"
    yield types.SimpleNamespace(origin=origin, signer=signer, hl=hl, table=desk.signin, sign_typed=sign_typed,
                                root=desk.service._momentum)
    dash.terminate()
    for s in servers:
        s.shutdown()


def _open(browser, stack, width):
    c = browser.new_context(viewport={"width": width, "height": 900})
    c.add_init_script("if (!localStorage.getItem('fw')) localStorage.setItem('fw', %s);"
                      % json.dumps(json.dumps({"accounts": [B], "chainId": 42161})))
    ours = "|".join(re.escape(o) for o in (stack.origin, stack.signer))
    c.route(re.compile(rf"^(?!(?:{ours})/).*"), lambda r: r.abort())
    c.expose_function("oiFakeSign", lambda text, addr: stack.table.sign(text, addr))
    c.expose_function("oiFakeSignTyped", stack.sign_typed)
    c.add_init_script(FAKE_WALLET_JS)
    p = c.new_page()
    p.goto(stack.origin + "/")
    p.wait_for_selector("[data-oi-connect]")
    _connect(p)
    _signed_in(p, B)
    return p


PRESS = "#oiprep [data-oi-press]"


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
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{PRESS}'); return b && b.textContent === 'Place order'"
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
    p.wait_for_function(f"(() => {{ const b = document.querySelector('{PRESS}'); return b && b.textContent === 'Place order'; }})")
    assert _me(p) == B.lower() and len(stack.hl.sent) == 2              # nothing more sent by the reload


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
    assert p.inner_text(PRESS) == "Place order" and not p.query_selector(".oien")
    assert ST.State(stack.root, B, "testnet").agent() is not None
