"""THE PRODUCT'S SIGNER IN A REAL BROWSER (trading plan, lot L1; the feasibility's trials replayed, `faisabilite/signer/
RESULTS.md`): the signer served by `orders.signer` on its own origin, framed by an app page of another; the app's
prepared actions served by a double of our route (`/api/orders/prepared`, CORS to the signer alone), a third origin
playing « another site ».
- a1: the signer signs every builder's action as the official SDK 0.24.0 does, byte for byte (`orders_signer_vectors`);
- b: the key is never read from the app's page, no message returns it;
- c: another site neither frames the signer nor is answered;
- d: whatever is not a prepared action of this account's agent, of the shape and figures the page shows, on the network
  served, expiring within 30 s of the signer's own clock with a nonce of now — refused, nothing signed."""
from __future__ import annotations

import hashlib
import json
import socket
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

import pytest

from openinterests.orders import signer as SG
from tests.test_asset_page import browser  # noqa: F401

pytestmark = [pytest.mark.render, pytest.mark.journey]
V = json.loads(Path(__file__).with_name("orders_signer_vectors.json").read_text())
A = "0x" + "a1" * 20
PAGE = b"""<!doctype html><meta charset="utf-8"><iframe id="signer" src="%s/"></iframe><script>
window.replies=[];window.addEventListener("message",function(e){window.replies.push({origin:e.origin,data:e.data});});
var n=0;window.callSigner=function(m,target,ms){return new Promise(function(ok){var id=++n;
 function on(e){if(e.data&&e.data.id===id){window.removeEventListener("message",on);ok(e.data);}}
 window.addEventListener("message",on);setTimeout(function(){ok({timeout:true});},ms||1500);
 (target||document.getElementById("signer").contentWindow).postMessage(Object.assign({},m,{id:id}),"%s");});};</script>"""


def _free() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _o(w):
    return [w["a"], w["b"], w["p"], w["s"], w["r"], w["t"]["trigger"]["triggerPx"] if "trigger" in w["t"] else None]


def shown(a):
    """What the page shows of an action — the signer's own summary, written apart."""
    t = a["type"]
    if t == "order":
        return [t, a["grouping"], [_o(w) for w in a["orders"]]]
    if t == "batchModify":
        return [t, [[m["oid"], *_o(m["order"])] for m in a["modifies"]]]
    if t == "cancel":
        return [t, [[c["a"], c["o"]] for c in a["cancels"]]]
    if t == "cancelByCloid":
        return [t, [[c["asset"], c["cloid"]] for c in a["cancels"]]]
    return [t, a["asset"], a["leverage"], a["isCross"]]


@pytest.fixture
def scene(browser, monkeypatch):
    monkeypatch.setenv("OI_TRADING", "testnet")                  # the signer's network, the trading one (I4)
    monkeypatch.setenv("OI_NETWORK", "testnet")
    app, sig, third = (f"http://localhost:{p}" for p in (_free(), _free(), _free()))
    prepared, servers = {}, [SG.serve(int(sig.rsplit(":", 1)[1]), app)]

    class App(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            got = prepared.get(self.path.split("id=")[-1]) if self.path.startswith("/api/orders/prepared") else None
            if isinstance(got, int):                                     # our route's refusal, its status alone
                self.send_response(got)
                self.send_header("Access-Control-Allow-Origin", sig)
                self.end_headers()
                return
            body = json.dumps(got).encode() if got else PAGE % (sig.encode(), sig.encode())
            self.send_response(200 if got or self.path == "/" else 404)
            self.send_header("Content-Type", "application/json" if got else "text/html")
            if self.headers.get("Origin") == sig:
                self.send_header("Access-Control-Allow-Origin", sig)
            self.end_headers()
            self.wfile.write(body)
    for port in (app, third):
        servers.append(ThreadingHTTPServer(("127.0.0.1", int(port.rsplit(":", 1)[1])), App))
        threading.Thread(target=servers[-1].serve_forever, daemon=True).start()
    ctx = browser.new_context()
    yield type("S", (), {"app": app, "sig": sig, "third": third, "prepared": prepared, "ctx": ctx})
    ctx.close()
    for s in servers:
        s.shutdown()


def _key(s, account, key):
    """The test's key put in the signer's own storage, from a page of the signer's origin (no hook in the product)."""
    p = s.ctx.new_page()
    p.goto(s.sig + "/")
    slot = "oi.agent." + hashlib.sha256(account.encode()).hexdigest()[:16]
    p.evaluate("([k, v]) => localStorage.setItem(k, v)", [slot, key[2:]])
    p.close()


def _app(s, url=None):
    p = s.ctx.new_page()
    p.goto(url or s.app + "/")
    p.wait_for_function("document.getElementById('signer').contentWindow && window.callSigner")
    p.wait_for_timeout(300)
    return p


def _sign(p, s, prep, *, account=A, show=None):
    ident = hashlib.md5(json.dumps(prep, sort_keys=True).encode()).hexdigest()
    s.prepared[ident] = prep
    return p.evaluate("m => callSigner(m, null, 4000)", {"type": "sign", "account": account, "prep": ident,
                                                         "shown": shown(prep["action"]) if show is None else show})


def test_a1_every_builder_s_action_is_signed_as_the_sdk_signs_it(scene):
    s = scene
    _key(s, A, V["key"])
    s.ctx.clock.set_fixed_time(datetime.fromtimestamp(V["vectors"][0]["nonce"] / 1000, timezone.utc))
    p = _app(s)
    assert p.evaluate("m => callSigner(m)", {"type": "address", "account": A})["result"] == V["address"]
    for v in V["vectors"]:
        got = _sign(p, s, {"account": A, "agent": V["address"], "action": v["action"], "nonce": v["nonce"],
                           "expiresAfter": v["expiresAfter"], "isMainnet": False})
        assert got == {"id": got["id"], "ok": True, "result": v["signature"]}, v["name"]


def test_b_the_key_never_leaves_the_signer(scene):
    s = scene
    _key(s, A, V["key"])
    p = _app(s)
    for read in ("localStorage.length", "document.title", "location.href"):
        assert "SecurityError" in p.evaluate(f"() => {{ try {{ return String(document.getElementById('signer')"
                                             f".contentWindow.{read}); }} catch (e) {{ return e.name; }} }}")
    for t in ("export", "getKey", "dump", "importKey", "erase", "", None):
        assert p.evaluate("m => callSigner(m)", {"type": t, "account": A})["error"] == "unknown message type"
    #: AN ADDRESS ASKED NEVER MAKES A KEY (trading plan rev. 2 §3): only « renew », at « Enable trading », does — a new
    #: one each time, the former replaced (Hyperliquid: an agent's address is never approved again once replaced)
    e5 = "0x" + "e5" * 20
    assert p.evaluate("m => callSigner(m)", {"type": "address", "account": e5, "create": True})["result"] is None
    made = p.evaluate("m => callSigner(m)", {"type": "renew", "account": e5})["result"]
    assert p.evaluate("m => callSigner(m)", {"type": "address", "account": "0x" + "f6" * 20})["result"] is None
    assert made and made == p.evaluate("m => callSigner(m)", {"type": "address", "account": e5})["result"]
    again = p.evaluate("m => callSigner(m)", {"type": "renew", "account": e5})["result"]
    assert again and again != made and again == p.evaluate("m => callSigner(m)", {"type": "address", "account": e5})["result"]
    assert p.evaluate("m => callSigner(m)", {"type": "renew", "account": "bad"})["error"] == "bad account"
    assert p.evaluate("u => fetch(u + '/signer.js').then(() => 'read', e => e.name)", s.sig) == "TypeError"
    assert V["key"][2:] not in json.dumps(p.evaluate("window.replies"))


def test_c_another_site_neither_frames_the_signer_nor_is_answered(scene):
    s = scene
    _key(s, A, V["key"])
    p = s.ctx.new_page()
    p.goto(s.third + "/")
    p.wait_for_timeout(500)
    assert p.evaluate("m => callSigner(m)", {"type": "address", "account": A}) == {"timeout": True}
    top = p.evaluate("u => { window.w = window.open(u + '/'); return true; }", s.sig)
    p.wait_for_timeout(800)
    assert top and p.evaluate("m => callSigner(m, window.w)", {"type": "address", "account": A}) == {"timeout": True}
    #: nor acted on unanswered: no key made for an account another site named
    fresh = "0x" + "d8" * 20
    p.evaluate("m => callSigner(m, window.w)", {"type": "renew", "account": fresh})
    assert _app(s).evaluate("m => callSigner(m)", {"type": "address", "account": fresh})["result"] is None


def _refusals():
    now = int(time.time() * 1000)
    lev = {"type": "updateLeverage", "asset": 4, "isCross": False, "leverage": 3}
    order = V["vectors"][4]["action"]                                       # a limit and its Target
    base = {"account": A, "agent": V["address"], "action": lev, "nonce": now, "expiresAfter": now + 20_000,
            "isMainnet": False}
    out = {f"type {t}": {**base, "action": {"type": t, "destination": A, "amount": "1"}} for t in (
        "withdraw3", "usdSend", "spotSend", "approveAgent", "vaultTransfer", "approveBuilderFee", "usdClassTransfer",
        "Order", "order ")}
    out.update({"a builder's fee riding along": {**base, "action": {**order, "builder": {"b": A, "f": 10}}},
                "no expiry": {k: v for k, v in base.items() if k != "expiresAfter"},
                "expiry 31 s ahead": {**base, "expiresAfter": now + 31_000},
                "expiry past": {**base, "expiresAfter": now - 1}, "nonce a day ahead": {**base, "nonce": now + 86_400_000},
                "another account": {**base, "account": "0x" + "b7" * 20},
                "another agent": {**base, "agent": "0x" + "c3" * 20}, "mainnet": {**base, "isMainnet": True}})
    w = order["orders"][0]
    for name, change in (("market", {"a": 2}), ("side", {"b": not w["b"]}), ("size", {"s": "1"}),
                         ("price", {"p": "1"}), ("reduce-only", {"r": not w["r"]})):
        out[f"another {name} than shown"] = (base | {"action": order}, shown({**order, "orders": [{**w, **change},
                                                                                                    *order["orders"][1:]]}))
    out["another trigger than shown"] = (base | {"action": order}, shown({**order, "orders": [
        w, {**order["orders"][1], "t": {"trigger": {**order["orders"][1]["t"]["trigger"], "triggerPx": "1"}}}]}))
    return out


def test_d_nothing_but_the_prepared_action_shown_for_this_account_s_agent_within_30_s_is_signed(scene):
    s = scene
    _key(s, A, V["key"])
    p = _app(s)
    for name, case in _refusals().items():
        prep, show = case if isinstance(case, tuple) else (case, None)
        got = _sign(p, s, prep, show=show if show is not None else (shown(prep["action"]) if prep["action"]["type"]
                                                                    in ("order", "updateLeverage") else []))
        why = next(r for k, r in (("type", "action type not allowed"), ("builder", "action type not allowed"),
                                  ("expiry", "expiresAfter out of bounds"), ("nonce", "nonce out of bounds"),
                                  ("than shown", "not what the page shows"), ("account", "another account"),
                                  ("agent", "another agent"), ("mainnet", "another network")) if k in name)
        assert got.get("ok") is False and "result" not in got and got["error"] == why, (name, got)
    #: not prepared (our route says 404): refused; the same leverage within its bounds: signed
    assert p.evaluate("m => callSigner(m, null, 4000)", {"type": "sign", "account": A, "prep": "0" * 32, "shown": []})[
        "error"] == "not prepared"
    now = int(time.time() * 1000)
    ok = {"account": A, "agent": V["address"], "nonce": now, "expiresAfter": now + 29_000, "isMainnet": False,
          "action": {"type": "updateLeverage", "asset": 4, "isCross": False, "leverage": 3}}
    assert _sign(p, s, ok)["ok"] is True
    #: THE KEY READ AT THE SIGNATURE, NOT AT THE REQUEST (Codex adversarial review of 4024ae92): renewed while the action
    #: is fetched — the key held before never signs; an action our route says is another agent's (409): « another agent »
    ok2 = dict(ok, nonce=now + 1)
    ident = hashlib.md5(json.dumps(ok2, sort_keys=True).encode()).hexdigest()
    s.prepared[ident] = ok2
    got = p.evaluate("""([m, r]) => { const w = callSigner(m, null, 4000); callSigner(r); return w; }""",
                     [{"type": "sign", "account": A, "prep": ident, "shown": shown(ok2["action"])},
                      {"type": "renew", "account": A}])
    assert got.get("ok") is False and got["error"] == "another agent"
    s.prepared["4" * 32] = 409
    assert p.evaluate("m => callSigner(m, null, 4000)", {"type": "sign", "account": A, "prep": "4" * 32,
                                                         "shown": []})["error"] == "another agent"
