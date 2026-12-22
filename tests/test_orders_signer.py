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
import subprocess
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

import pytest

from openinterests.orders import signer as SG
from tests.test_asset_page import browser  # noqa: F401
from tests.ports import free_port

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
    return free_port()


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
    if t == "noop":
        return [t]
    return [t, a["asset"], a["leverage"], a["isCross"]]


@pytest.fixture
def scene(browser, monkeypatch):
    monkeypatch.setenv("OI_TRADING", "testnet")                  # the signer's network, the trading one (I4)
    monkeypatch.setenv("OI_NETWORK", "testnet")
    app, sig, third = (f"http://localhost:{p}" for p in (_free(), _free(), _free()))
    prepared, servers, registered = {}, [SG.serve(int(sig.rsplit(":", 1)[1]), app)], []

    class App(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_POST(self):
            """OUR REGISTRATION ROUTE'S DOUBLE (I3): what reached it — its origin, its site, its cookie, its body —, and
            the answer our route gives (`refuse`: 409, no CORS)."""
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            registered.append({"path": self.path, "origin": self.headers.get("Origin"), "body": json.loads(body),
                               "site": self.headers.get("Sec-Fetch-Site"), "cookie": self.headers.get("Cookie"),
                               "type": self.headers.get("Content-Type")})
            refused = getattr(App, "refuse", False)
            self.send_response(409 if refused else 200)
            if not refused:
                self.send_header("Access-Control-Allow-Origin", sig)
                self.send_header("Access-Control-Allow-Credentials", "true")
            self.end_headers()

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
    #: THE APP'S SESSION COOKIE, as ours is set: SameSite=Strict, the app's host (a host's cookie, whatever its port)
    ctx.add_cookies([{"name": "oi_session", "value": "s1", "domain": "localhost", "path": "/", "sameSite": "Strict",
                      "httpOnly": True}])
    yield type("S", (), {"app": app, "sig": sig, "third": third, "prepared": prepared, "ctx": ctx,
                         "registered": registered, "App": App})
    ctx.close()
    for s in servers:
        s.shutdown()


def _key(s, account, key):
    """The test's key put in the signer's own storage, from a page of the signer's origin (no hook in the product)."""
    p = s.ctx.new_page()
    p.goto(s.sig + "/")
    slot = "oi.agent.testnet." + hashlib.sha256(account.encode()).hexdigest()[:16]     # its network named (M1)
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
    for t in ("export", "getKey", "dump", "importKey", "", None):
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
    #: « DISABLE TRADING » (lot L6): « erase » forgets the account's key — returns nothing of it —, no other account's
    erased = p.evaluate("m => callSigner(m)", {"type": "erase", "account": e5})
    assert erased["ok"] is True and "result" not in erased
    assert p.evaluate("m => callSigner(m)", {"type": "address", "account": e5})["result"] is None
    assert p.evaluate("m => callSigner(m)", {"type": "address", "account": A})["result"]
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


def test_i3_m1_a_new_key_is_registered_by_the_signer_s_origin_itself_under_its_network(scene):
    """Security review 2026-11-18, I3: « Enable trading »'s new key — its address goes to our server from the signer's
    own origin, same-site, with the session's cookie (a POST no page script can make from there), never through the
    page; refused there, the page is told nothing. M1: the key is kept under its network's name."""
    s = scene
    p = _app(s)
    e5 = "0x" + "e5" * 20
    made = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": e5})
    assert made["ok"] is True and made["result"].startswith("0x")
    (reg,) = s.registered
    assert reg["path"] == "/api/orders/agent/register" and reg["origin"] == s.sig and reg["site"] == "same-site"
    assert reg["body"] == {"account": e5, "agent": made["result"]} and "oi_session=s1" in (reg["cookie"] or "")
    assert reg["type"].startswith("text/plain")                  # a simple request: no preflight, no custom header
    s.App.refuse = True
    refused = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": e5})
    assert refused["ok"] is False and refused["error"] == "not registered" and "result" not in refused
    q = s.ctx.new_page()
    q.goto(s.sig + "/")
    slots = q.evaluate("Object.keys(localStorage)")
    assert slots and all(k.startswith("oi.agent.testnet.") for k in slots), slots


def _signs(p, s, agent, step):
    """Whether the signer signs, now, an action our server prepared for `agent` (its record of the account's agent)."""
    now = int(time.time() * 1000)
    return _sign(p, s, {"account": A, "agent": agent, "nonce": now + step, "expiresAfter": now + 20_000, "isMainnet": False,
                        "action": {"type": "updateLeverage", "asset": 4, "isCross": False, "leverage": 3}})


def _held(s):
    """How many keys the signer holds (the plain slot repeats the one last signed with)."""
    q = s.ctx.new_page()
    q.goto(s.sig + "/")
    got = q.evaluate("new Set(Object.values(localStorage)).size")
    q.close()
    return got


# -- WHO SIGNED, FOUND FROM THE SIGNATURE ALONE (secp256k1's recovery and Keccak-256 written apart: neither the signer's
# library nor the SDK, absent here), checked on the SDK's own vectors first
_P, _N = 2 ** 256 - 2 ** 32 - 977, 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _add(a, b):
    if a is None or b is None:
        return a or b
    if a[0] == b[0] and (a[1] + b[1]) % _P == 0:
        return None
    m = (3 * a[0] ** 2 * pow(2 * a[1], -1, _P) if a == b else (b[1] - a[1]) * pow(b[0] - a[0], -1, _P)) % _P
    x = (m * m - a[0] - b[0]) % _P
    return x, (m * (a[0] - x) - a[1]) % _P


def _mul(k, p):
    out = None
    while k:
        out, p, k = _add(out, p) if k & 1 else out, _add(p, p), k >> 1
    return out


def _keccak(data):
    mask, a = 2 ** 64 - 1, [[0] * 5 for _ in range(5)]
    rot = lambda v, n: ((v << n) | (v >> (64 - n))) & mask if n else v                      # noqa: E731
    pad = bytearray(data) + b"\x01" + bytes(135 - len(data) % 136)
    pad[-1] |= 0x80
    for at in range(0, len(pad), 136):
        for i in range(17):
            a[i % 5][i // 5] ^= int.from_bytes(pad[at + 8 * i:at + 8 * i + 8], "little")
        lfsr = 1
        for _ in range(24):
            c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
            a = [[a[x][y] ^ c[(x + 4) % 5] ^ rot(c[(x + 1) % 5], 1) for y in range(5)] for x in range(5)]
            x, y, held = 1, 0, a[1][0]
            for t in range(24):
                x, y = y, (2 * x + 3 * y) % 5
                held, a[x][y] = a[x][y], rot(held, (t + 1) * (t + 2) // 2 % 64)
            a = [[a[x][y] ^ (~a[(x + 1) % 5][y] & a[(x + 2) % 5][y] & mask) for y in range(5)] for x in range(5)]
            for j in range(7):
                if lfsr & 1:
                    a[0][0] ^= 1 << (2 ** j - 1)
                lfsr = (lfsr << 1) ^ (0x171 if lfsr & 0x80 else 0)
    return b"".join(a[i % 5][i // 5].to_bytes(8, "little") for i in range(4))


def _signer_of(vector, sig):
    """The address whose key made `sig` over the action of `vector`, on Testnet (`source` « b »)."""
    word = lambda n: n.to_bytes(32, "big")                                                    # noqa: E731
    domain = _keccak(_keccak(b"EIP712Domain(string name,string version,uint256 chainId,address verifyingContract)")
                     + _keccak(b"Exchange") + _keccak(b"1") + word(1337) + word(0))
    agent = _keccak(_keccak(b"Agent(string source,bytes32 connectionId)") + _keccak(b"b")
                    + bytes.fromhex(vector["hash"].removeprefix("0x")))
    z = int.from_bytes(_keccak(b"\x19\x01" + domain + agent), "big")
    r, s = int(sig["r"], 16), int(sig["s"], 16)
    y = pow(r ** 3 + 7, (_P + 1) // 4, _P)
    y = y if y % 2 == sig["v"] - 27 else _P - y
    q = _mul(pow(r, -1, _N), _add(_mul(s, (r, y)), _mul(-z % _N, _G)))
    return "0x" + _keccak(word(q[0]) + word(q[1]))[-20:].hex()


def test_the_signature_is_the_named_agent_s_whether_the_older_or_the_newer_key_is_named(scene):
    s, v = scene, V["vectors"][4]
    assert _signer_of(v, v["signature"]) == V["address"]                                # the recovery itself
    _key(s, A, V["key"])
    s.ctx.clock.set_fixed_time(datetime.fromtimestamp(v["nonce"] / 1000, timezone.utc))
    p = _app(s)
    new = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": A})["result"]
    newer = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": A})["result"]
    for agent in (V["address"], newer, new, newer):              # the older then the newer, then both ways again
        got = _sign(p, s, {"account": A, "agent": agent, "action": v["action"], "nonce": v["nonce"],
                           "expiresAfter": v["expiresAfter"], "isMainnet": False})
        assert _signer_of(v, got["result"]) == agent


def test_keys_erased_while_the_action_is_fetched_never_sign(scene):
    s = scene
    _key(s, A, V["key"])
    p = _app(s)
    new = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": A})["result"]
    now = int(time.time() * 1000)
    for i, agent in enumerate((V["address"], new)):
        s.prepared[str(i) * 32] = {"account": A, "agent": agent, "nonce": now, "expiresAfter": now + 20_000,
                                   "isMainnet": False, "action": {"type": "noop"}}
    fetched = []
    s.ctx.route("**/api/orders/prepared*", lambda r: (fetched.append(r)))
    p.evaluate("""a => { window.both = Promise.all(['0', '1'].map(i => callSigner(
      {type: 'sign', account: a, prep: i.repeat(32), shown: ['noop']}, null, 8000))); }""", A)
    for _ in range(50):
        if len(fetched) == 2:
            break
        p.wait_for_timeout(100)
    assert p.evaluate("m => callSigner(m)", {"type": "erase", "account": A})["ok"] is True
    for r in fetched:
        r.continue_()
    assert [(x["ok"], x["error"]) for x in p.evaluate("window.both")] == [(False, "no key")] * 2 and _held(s) == 0


#: THE LAST COMMIT WHOSE SIGNER READ THE PLAIN SLOT ALONE
FORMER = "e79707709"


def test_a_key_renewed_and_used_is_found_by_the_former_release_after_a_rollback(scene):
    """The release put back reads one slot: it holds the key our server named and that signed, never one only made."""
    s = scene
    _key(s, A, V["key"])
    p = _app(s)
    renew = lambda: p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": A})["result"]  # noqa: E731
    new = renew()
    assert _signs(p, s, new, 1)["ok"] is True
    renew()                                                       # made, never approved: not the one put back
    path = "src/openinterests/orders/signer/signer.js"
    former = subprocess.run(["git", "show", f"{FORMER}:{path}"], cwd=Path(__file__).parents[1], capture_output=True,
                            check=True).stdout
    s.ctx.route(s.sig + "/signer.js", lambda r: r.fulfill(content_type="text/javascript", body=former))
    p.reload()
    p.wait_for_timeout(500)
    assert p.evaluate("m => callSigner(m)", {"type": "address", "account": A})["result"] == new
    assert _signs(p, s, new, 2)["ok"] is True


@pytest.mark.parametrize("refused", (True, False))
def test_a_renewal_not_approved_leaves_the_key_in_use_signing_even_after_a_reload(scene, refused):
    """Defect read on 2026-12-22: « Renew » wrote the new key over the one in use before anything approved it — refused by
    our server, by the wallet or by Hyperliquid, this browser could no longer place, change nor close anything."""
    s = scene
    _key(s, A, V["key"])
    p = _app(s)
    s.App.refuse = refused                                        # not registered; else registered, never approved
    assert p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": A})["ok"] is not refused
    assert _signs(p, s, V["address"], 1).get("ok") is True
    p.reload()
    p.wait_for_timeout(500)
    asked = p.evaluate("m => callSigner(m)", {"type": "address", "account": A, "agent": V["address"]})
    assert asked["result"] == V["address"] and _signs(p, s, V["address"], 2).get("ok") is True


def test_the_agent_our_server_records_names_the_key_that_signs_whatever_the_presses_and_tabs(scene):
    """Two tabs press « Renew »: neither loses the other's key. The page reads which address is held, never chooses the
    key that signs; the first signature of the agent recorded forgets the keys before it — never one an hour young, whose
    approval may be under way elsewhere —; « Disable trading » forgets them all."""
    s = scene
    _key(s, A, V["key"])
    p, q = _app(s), _app(s)
    one, two = (x.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": A})["result"] for x in (p, q))
    assert len({one, two, V["address"]}) == 3 and _held(s) == 3
    held = lambda a: p.evaluate("m => callSigner(m)", {"type": "address", "account": A, "agent": a})["result"]  # noqa: E731
    assert [held(a) for a in (V["address"], one, two)] == [V["address"], one, two] and held("0x" + "d4" * 20) is None
    assert _signs(p, s, "0x" + "d4" * 20, 1)["error"] == "another agent" and _held(s) == 3
    assert _signs(p, s, two, 2)["ok"] is True                     # approved: the former key forgotten, the young one kept
    assert held(V["address"]) is None and held(one) == one
    assert _signs(p, s, V["address"], 3)["error"] == "another agent"
    assert _signs(q, s, one, 4)["ok"] is True and held(two) == two       # a later record: never lost to an older one's
    #: A KEY MADE OVER AN HOUR AGO, its approval over since: forgotten by the first signature of one made after it
    r = s.ctx.new_page()
    r.goto(s.sig + "/")
    r.evaluate("""() => { const [k] = Object.keys(localStorage).filter(x => x.split('.').length > 4).sort(), v = localStorage.getItem(k), at = k.split('.');
      localStorage.removeItem(k); at[4] = String(Date.now() - 3700000); localStorage.setItem(at.join('.'), v); }""")
    assert held(one) == one and _signs(q, s, two, 5)["ok"] is True and held(one) is None and _held(s) == 1
    assert p.evaluate("m => callSigner(m)", {"type": "erase", "account": A})["ok"] is True and _held(s) == 0
    assert _signs(p, s, two, 6)["error"] == "no key"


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
    #: PERPETUALS ONLY (security review 2026-11-18, M2; HIP-3 kept in the beta, Vincent): a spot pair (10000 + its index,
    #: official SDK 0.24.0), and the ids no market has (20000 to 109999: builder dexes start at 110000)
    for name, asset in (("spot pair", 10_000), ("spot pair, its last", 19_999), ("id of no market", 50_000),
                        ("id below the first builder dex", 100_000)):
        out[f"an order on a {name}: not a perpetual"] = base | {"action": {**order, "orders": [
            {**x, "a": asset} for x in order["orders"]]}}
        out[f"a leverage on a {name}: not a perpetual"] = base | {"action": {**lev, "asset": asset}}
        out[f"a cancel on a {name}: not a perpetual"] = base | {"action": {"type": "cancel", "cancels": [
            {"a": asset, "o": 7}]}}
        out[f"a cancel by cloid on a {name}: not a perpetual"] = base | {"action": {"type": "cancelByCloid", "cancels": [
            {"asset": asset, "cloid": "0x" + "ab" * 16}]}}
    return out


def test_d_nothing_but_the_prepared_action_shown_for_this_account_s_agent_within_30_s_is_signed(scene):
    s = scene
    _key(s, A, V["key"])
    p = _app(s)
    for name, case in _refusals().items():
        prep, show = case if isinstance(case, tuple) else (case, None)
        got = _sign(p, s, prep, show=show if show is not None else (shown(prep["action"]) if prep["action"]["type"]
                                                                    in ("order", "updateLeverage", "cancel",
                                                                        "cancelByCloid") else []))
        why = next(r for k, r in (("perpetual", "not a perpetual market"), ("type", "action type not allowed"),
                                  ("builder", "action type not allowed"),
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
    #: A HIP-3 PERPETUAL (a builder dex's market: 110000 + 10000 × its dex's rank + its index) — entries, protections,
    #: management: signed as Hyperliquid's own (Vincent: HIP-3 stays in the beta)
    order = V["vectors"][4]["action"]
    for k, (asset, action) in enumerate(((110_000, {**ok["action"], "asset": 110_000}),
                                         (120_003, {**order, "orders": [{**x, "a": 120_003} for x in order["orders"]]}),
                                         (110_007, {"type": "cancel", "cancels": [{"a": 110_007, "o": 7}]}),
                                         (110_000, {"type": "cancelByCloid", "cancels": [{"asset": 110_000,
                                                                                         "cloid": "0x" + "ab" * 16}]}))):
        got = _sign(p, s, dict(ok, nonce=now + 10 + k, action=action))
        assert got["ok"] is True, (asset, got)
    #: A RENEWAL MADE WHILE THE ACTION IS FETCHED never takes the key in use away: the action is its agent's, still the
    #: one recorded — signed; replaced since, our route says so (409): « another agent », nothing signed
    ok2 = dict(ok, nonce=now + 1)
    ident = hashlib.md5(json.dumps(ok2, sort_keys=True).encode()).hexdigest()
    s.prepared[ident] = ok2
    got = p.evaluate("""([m, r]) => { const w = callSigner(m, null, 4000); callSigner(r); return w; }""",
                     [{"type": "sign", "account": A, "prep": ident, "shown": shown(ok2["action"])},
                      {"type": "renew", "account": A}])
    assert got.get("ok") is True
    s.prepared["4" * 32] = 409
    assert p.evaluate("m => callSigner(m, null, 4000)", {"type": "sign", "account": A, "prep": "4" * 32,
                                                         "shown": []})["error"] == "another agent"
