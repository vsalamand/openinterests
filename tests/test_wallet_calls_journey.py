"""WHAT CONNECT, ENABLE, RENEW AND DISABLE ASK OF THE WALLET, OF ITS SIGNER AND OF OUR SERVER, IN THEIR ORDER (framing
107-app-pages, group 3: the windows are drawn anew, never what they sign nor send). `CALLS` was written from the served
module (bdbd79dfa, `wallet.py` untouched) by this same test, `OI_CALLS=<file>`: the new windows give the same, byte for byte
but for what each run draws at random or reads on a clock (nonces, instants, keys, signatures, identifiers). Each gesture
is accepted, refused in the wallet, and answered twice: pressed again while the wallet is asked, its answer given twice."""
from __future__ import annotations

import json
import os
import re

import pytest

from tests.test_asset_page import browser  # noqa: F401
from tests.test_orders_enable_journey import B, NO_SIZE_YET, PRESS, _open, stack  # noqa: F401
from tests.test_wallet_window import _signed_in

pytestmark = [pytest.mark.render, pytest.mark.journey, pytest.mark.real_account]
SIGN = {"connect": "personal_sign", "enable": "eth_signTypedData_v4", "renew": "eth_signTypedData_v4",
        "disable": "eth_signTypedData_v4"}
CASES = [(g, c) for g in SIGN for c in ("accepted", "refused", "twice")]
#: THE WALLET'S REQUESTS, AND WHAT THE PAGE ASKS ITS SIGNER, SEEN AS THEY ARE MADE; `fwhold`, the request the wallet leaves
#: open until the test has it answered — twice
WATCH = r"""(() => {
  if (window !== window.top) { addEventListener('message', e => { if (e.data && e.data.type) oiSaw('signer ' + JSON.stringify(e.data)); }); return; }
  const P = window.__fw.provider, real = P.request;
  P.request = a => { oiSaw('wallet ' + JSON.stringify(a));
    if (window.fwhold !== a.method) return real(a);
    return new Promise((ok, ko) => { window.fwanswer = () => real(a).then(v => { ok(v); ok(v); ko(new Error('late')); }); }); };
})()"""
#: READ ON THE PAGE'S OWN CLOCK, whatever the gesture: never part of it
OTHERS = re.compile(r"/api/orders/nostop|/api/account/(part|me)\b|\"method\":\"(eth_accounts|eth_chainId|wallet_getPermissions)\"")
#: WHERE EACH ACCEPTED GESTURE ENDS: its last call
END = {"connect": "/api/account/verify", "enable": "/api/orders/relay", "renew": "/api/orders/agent/approve",
       "disable": "/api/account/signout"}


def _same(line: str) -> str:
    """A call without what a run draws or reads on a clock. A message to sign is read as its text."""
    def text(m):
        return json.dumps(bytes.fromhex(m.group(1)).decode())
    if '"personal_sign"' in line:
        line = re.sub(r'"0x([0-9a-f]{100,})"', text, line)
    line = re.sub(B, "ME", line, flags=re.I)
    line = re.sub(r"0x[0-9a-fA-F]{40,}", "HEX", line)
    line = re.sub(r"\d{4}-\d\d-\d\dT[\d:.]+Z", "INSTANT", line)
    line = re.sub(r"Nonce: \w+", "Nonce: N", line)
    line = re.sub(r"localhost:\d+", "HOST", line)
    line = re.sub(r"\b\d{12,}\b", "MS", line)
    line = re.sub(r'(prepared\?id=)\w+|("v":)2[78]', lambda m: (m.group(1) or m.group(2)) + "X", line)
    return re.sub(r'(\\*"(?:id|prep|shown|gid)\\*":)(\\*"[^"\\]+\\*"|\d+)', r"\1ID", line)


def _press(p, selector):
    p.wait_for_selector(selector)
    p.evaluate("s => document.querySelector(s).click()", selector)


def _calls(browser, stack, gesture, case) -> list:  # noqa: F811
    p = _open(browser, stack, 1280)
    if gesture == "connect":
        p.wait_for_timeout(1300)
        _press(p, ".top .achip")
        _press(p, ".cpop [data-oi-signout]")
        p.wait_for_url(stack.origin + "/home/", timeout=15000)
        p.wait_for_selector("[data-oi-connect]", timeout=15000)
        p.wait_for_timeout(500)
        #: CLOSED FOR GOOD: else resumed, nothing signed
        p.context.clear_cookies()
    elif gesture != "enable":
        p.goto(stack.origin + "/asset/avax/")
        p.click(PRESS)
        p.click(".oien .eg")
        p.wait_for_function(NO_SIZE_YET, timeout=15000)
        for _ in range(100):
            if len(stack.hl.sent) == 2:
                break
            p.wait_for_timeout(100)
        p.wait_for_timeout(500)
    saw, said = [], []
    p.on("console", lambda m: said.append(m.text))
    p.context.expose_function("oiSaw", lambda line: saw.append(_same(line)))
    p.context.add_init_script(WATCH)
    p.goto(stack.origin + {"connect": "/markets/", "enable": "/asset/avax/"}.get(gesture, "/portfolio/settings/"))
    button = {"connect": '.oiconn .wrow[data-wallet="io.oi.fake"]', "disable": "[data-oi-disable]"}.get(gesture, ".oien .eg")
    opener = {"connect": "[data-oi-connect]", "enable": PRESS, "renew": "[data-oi-renew]"}.get(gesture)
    if gesture == "connect":
        p.wait_for_selector("[data-oi-connect]")
    else:
        p.wait_for_function("() => window.oiWallet !== undefined", timeout=10000)
    p.wait_for_timeout(2000)                                # the session's watch set, its own reads made
    saw.clear()
    p.context.on("request", lambda r: saw.append(_same(f"{r.method} {re.sub('^https?://[^/]+', '', r.url)} {r.post_data or ''}".strip()))
                 if re.search(r"/api/(account|orders)/", r.url) else None)
    if case == "refused":
        p.evaluate("m => window.__fw.set({refuse: {[m]: 'reject'}})", SIGN[gesture])
    elif case == "twice":
        p.evaluate("m => { window.fwhold = m; }", SIGN[gesture])
    if opener:
        _press(p, opener)
    _press(p, button)
    if case == "twice":
        try:
            p.wait_for_function("() => window.fwanswer")
        except Exception as e:
            raise AssertionError(("the wallet never asked", p.url, saw, said)) from e
        for _ in range(2):
            p.evaluate("s => { const b = document.querySelector(s); if (b) b.click(); }", button)
        p.wait_for_timeout(300)
        p.evaluate("() => { window.fwanswer(); }")

    def mine():
        return [c for c in saw if not OTHERS.search(c)]
    for _ in range(150):
        if case == "refused" and any(SIGN[gesture] in c for c in saw) or any(END[gesture] in c for c in saw):
            break
        p.wait_for_timeout(100)
    p.wait_for_timeout(1200)
    got = mine()
    if case != "refused":
        assert any(END[gesture] in c for c in got), (p.url, got, said)  # what was asked, when its end is not reached
        got = got[:next(i for i, c in enumerate(got) if END[gesture] in c) + 1]
        assert sum(END[gesture] in c for c in mine()) == 1            # its last call made once
    p.context.close()
    return got


#: EACH GESTURE ACCEPTED, as the served module makes it: answered twice, the same; refused in the wallet, it stops at the
#: request refused — and Connect then undoes its connection
CALLS = {
    'connect': [
        ('wallet {"method":"wallet_requestPermissions","params":[{"eth_accounts":{}}]}'),
        ('POST /api/account/resume {"address":"ME","chainId":42161}'),
        ('POST /api/account/challenge {"address":"ME","chainId":42161}'),
        ('wallet {"method":"personal_sign","params":["HOST wants you to sign in with your Ethereum account:\\nM'
         'E\\n\\nSign in to Open Interests.\\n\\nURI: http://HOST\\nVersion: 1\\nChain ID: 42161\\nNonce: N\\nIssued A'
         't: INSTANT\\nExpiration Time: INSTANT","ME"]}'),
        ('POST /api/account/verify {"message":"HOST wants you to sign in with your Ethereum account:\\nME\\n\\nSi'
         'gn in to Open Interests.\\n\\nURI: http://HOST\\nVersion: 1\\nChain ID: 42161\\nNonce: N\\nIssued At: INST'
         'ANT\\nExpiration Time: INSTANT","signature":"HEX"}'),
    ],
    'enable': [
        ('GET /api/orders/agent'),
        ('signer {"type":"renew","account":"ME","id":ID}'),
        ('POST /api/orders/agent/register {"account":"ME","agent":"HEX"}'),
        ('POST /api/orders/agent/approval {}'),
        ('wallet {"method":"eth_signTypedData_v4","params":["ME","{\\"domain\\":{\\"name\\":\\"HyperliquidSignTrans'
         'action\\",\\"version\\":\\"1\\",\\"chainId\\":42161,\\"verifyingContract\\":\\"HEX\\"},\\"types\\":{\\"Hyperliquid'
         'Transaction:ApproveAgent\\":[{\\"name\\":\\"hyperliquidChain\\",\\"type\\":\\"string\\"},{\\"name\\":\\"agentAdd'
         'ress\\",\\"type\\":\\"address\\"},{\\"name\\":\\"agentName\\",\\"type\\":\\"string\\"},{\\"name\\":\\"nonce\\",\\"type'
         '\\":\\"uint64\\"}],\\"EIP712Domain\\":[{\\"name\\":\\"name\\",\\"type\\":\\"string\\"},{\\"name\\":\\"version\\",\\"ty'
         'pe\\":\\"string\\"},{\\"name\\":\\"chainId\\",\\"type\\":\\"uint256\\"},{\\"name\\":\\"verifyingContract\\",\\"type\\'
         '":\\"address\\"}]},\\"primaryType\\":\\"HyperliquidTransaction:ApproveAgent\\",\\"message\\":{\\"hyperliquidC'
         'hain\\":\\"Testnet\\",\\"agentAddress\\":\\"HEX\\",\\"agentName\\":\\"openinterests valid_until MS\\",\\"nonce\\"'
         ':MS}}"]}'),
        ('POST /api/orders/agent/approve {"id":ID,"signature":"HEX"}'),
        ('POST /api/orders/prepare {"coin":"AVAX"}'),
        ('signer {"type":"sign","account":"ME","prep":ID,"shown":["updateLeverage",1,5,true],"id":ID}'),
        ('GET /api/orders/prepared?id=X'),
        ('POST /api/orders/relay {"id":ID,"signature":{"r":"HEX","s":"HEX","v":X}}'),
    ],
    'renew': [
        ('GET /api/orders/agent'),
        ('signer {"type":"renew","account":"ME","id":ID}'),
        ('POST /api/orders/agent/register {"account":"ME","agent":"HEX"}'),
        ('POST /api/orders/agent/approval {}'),
        ('wallet {"method":"eth_signTypedData_v4","params":["ME","{\\"domain\\":{\\"name\\":\\"HyperliquidSignTrans'
         'action\\",\\"version\\":\\"1\\",\\"chainId\\":42161,\\"verifyingContract\\":\\"HEX\\"},\\"types\\":{\\"Hyperliquid'
         'Transaction:ApproveAgent\\":[{\\"name\\":\\"hyperliquidChain\\",\\"type\\":\\"string\\"},{\\"name\\":\\"agentAdd'
         'ress\\",\\"type\\":\\"address\\"},{\\"name\\":\\"agentName\\",\\"type\\":\\"string\\"},{\\"name\\":\\"nonce\\",\\"type'
         '\\":\\"uint64\\"}],\\"EIP712Domain\\":[{\\"name\\":\\"name\\",\\"type\\":\\"string\\"},{\\"name\\":\\"version\\",\\"ty'
         'pe\\":\\"string\\"},{\\"name\\":\\"chainId\\",\\"type\\":\\"uint256\\"},{\\"name\\":\\"verifyingContract\\",\\"type\\'
         '":\\"address\\"}]},\\"primaryType\\":\\"HyperliquidTransaction:ApproveAgent\\",\\"message\\":{\\"hyperliquidC'
         'hain\\":\\"Testnet\\",\\"agentAddress\\":\\"HEX\\",\\"agentName\\":\\"openinterests valid_until MS\\",\\"nonce\\"'
         ':MS}}"]}'),
        ('POST /api/orders/agent/approve {"id":ID,"signature":"HEX"}'),
    ],
    'disable': [
        ('GET /api/orders/agent'),
        ('POST /api/orders/agent/disable {}'),
        ('wallet {"method":"eth_signTypedData_v4","params":["ME","{\\"domain\\":{\\"name\\":\\"HyperliquidSignTrans'
         'action\\",\\"version\\":\\"1\\",\\"chainId\\":42161,\\"verifyingContract\\":\\"HEX\\"},\\"types\\":{\\"Hyperliquid'
         'Transaction:ApproveAgent\\":[{\\"name\\":\\"hyperliquidChain\\",\\"type\\":\\"string\\"},{\\"name\\":\\"agentAdd'
         'ress\\",\\"type\\":\\"address\\"},{\\"name\\":\\"agentName\\",\\"type\\":\\"string\\"},{\\"name\\":\\"nonce\\",\\"type'
         '\\":\\"uint64\\"}],\\"EIP712Domain\\":[{\\"name\\":\\"name\\",\\"type\\":\\"string\\"},{\\"name\\":\\"version\\",\\"ty'
         'pe\\":\\"string\\"},{\\"name\\":\\"chainId\\",\\"type\\":\\"uint256\\"},{\\"name\\":\\"verifyingContract\\",\\"type\\'
         '":\\"address\\"}]},\\"primaryType\\":\\"HyperliquidTransaction:ApproveAgent\\",\\"message\\":{\\"hyperliquidC'
         'hain\\":\\"Testnet\\",\\"agentAddress\\":\\"HEX\\",\\"agentName\\":\\"openinterests valid_until MS\\",\\"nonce\\"'
         ':MS}}"]}'),
        ('POST /api/orders/agent/approve {"id":ID,"signature":"HEX"}'),
        ('signer {"type":"erase","account":"ME","id":ID}'),
        ('POST /api/account/signout {"address":"ME","close":true}'),
    ],
}
UNDONE = 'wallet {"method":"wallet_revokePermissions","params":[{"eth_accounts":{}}]}'


@pytest.mark.parametrize("gesture, case", CASES)
def test_a_gesture_signs_and_sends_what_the_served_page_did(stack, browser, gesture, case):  # noqa: F811
    got = _calls(browser, stack, gesture, case)
    if os.environ.get("OI_CALLS"):
        with open(os.environ["OI_CALLS"], "a") as f:
            f.write(json.dumps([gesture, case, got]) + "\n")
        return
    want = CALLS[gesture]
    if case == "refused":
        want = want[:next(i for i, c in enumerate(want) if SIGN[gesture] in c) + 1] + [UNDONE] * (gesture == "connect")
    assert got == want
