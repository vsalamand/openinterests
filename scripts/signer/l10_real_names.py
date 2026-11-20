"""THE SIGNER'S TRIALS ON THE REAL NAMES, IN CHROME (trading plan, lot L10; beta Mainnet mandate §11.2 as amendment 3.6
point 1 has it: Chrome alone at the opening). The trials of lot L1 (`tests/test_orders_signer.py`: a1 the SDK's bytes,
b the key never leaves, c another site, i3/m1 a new key registered by the signer's own origin, d everything but the
prepared action shown refused) replayed against THE SIGNER SERVED on its public name in HTTPS — its own CSP,
`frame-ancestors`, origin checks, storage —, in Google Chrome, framed by a page of THE APP'S PUBLIC ORIGIN. That page and
the app's two routes the signer calls (`/api/orders/prepared`, `/api/orders/agent/register`) are answered by the trials'
own double inside the browser (Playwright's routing): nothing reaches the app's server, no account, no key of anyone,
no order — the signer alone is the one served. Plus: the key kept through Chrome closed and opened again.

Run by hand, never by the CI (it reads the public names), from the repository's root:
    OI_L10_APP=https://testnet.openinterests.trade OI_L10_SIGNER=https://sign-testnet.openinterests.trade \\
        ~/.cache/openinterests/venv312/bin/python -m pytest scripts/signer/l10_real_names.py -q -p no:cacheprovider
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from urllib.parse import urlsplit

import pytest

from tests.test_orders_signer import A, PAGE, V  # noqa: F401 — the trials' own figures
#: THE L1 TRIALS THEMSELVES, run here against this module's `scene` (pytest resolves a fixture from where a test is
#: collected): the same assertions, word for word
from tests.test_orders_signer import (  # noqa: F401
    test_a1_every_builder_s_action_is_signed_as_the_sdk_signs_it,
    test_b_the_key_never_leaves_the_signer,
    test_c_another_site_neither_frames_the_signer_nor_is_answered,
    test_d_nothing_but_the_prepared_action_shown_for_this_account_s_agent_within_30_s_is_signed,
)
from tests.test_orders_signer import _app

APP, SIG = os.environ.get("OI_L10_APP"), os.environ.get("OI_L10_SIGNER")
#: ANOTHER SITE, answered by the double as the app is (no network): it frames the signer and messages it
THIRD = "https://another-site.example"
pytestmark = pytest.mark.skipif(not (APP and SIG), reason="OI_L10_APP and OI_L10_SIGNER name the public origins")


@pytest.fixture(scope="module")
def chrome():
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as pw:
        yield pw


def _double(ctx, s):
    """THE APP'S ORIGIN AND ANOTHER SITE, ANSWERED IN THE BROWSER: the trials' page, our two routes' doubles — what the
    local trials' server answers (`tests/test_orders_signer.scene`), the signer's origin left to the network."""
    def app(route):
        r = route.request
        path = urlsplit(r.url).path
        origin = r.headers.get("origin")
        if r.method == "POST" and path == "/api/orders/agent/register":
            h = r.all_headers()
            s.registered.append({"path": path, "origin": h.get("origin"), "body": json.loads(r.post_data or "{}"),
                                 "site": h.get("sec-fetch-site"), "cookie": h.get("cookie"),
                                 "type": h.get("content-type")})
            refused = getattr(s.App, "refuse", False)
            return route.fulfill(status=409 if refused else 200, body="",
                                 headers={} if refused else {"Access-Control-Allow-Origin": SIG,
                                                             "Access-Control-Allow-Credentials": "true"})
        if path.startswith("/api/orders/prepared"):
            got = s.prepared.get(r.url.split("id=")[-1])
            if isinstance(got, int):
                return route.fulfill(status=got, body="", headers={"Access-Control-Allow-Origin": SIG})
            return route.fulfill(status=200 if got else 404, body=json.dumps(got) if got else "",
                                 headers={"Content-Type": "application/json",
                                          **({"Access-Control-Allow-Origin": SIG} if origin == SIG else {})})
        return route.fulfill(status=200 if path == "/" else 404, body=PAGE % (SIG.encode(), SIG.encode()),
                             headers={"Content-Type": "text/html"})
    for origin in (APP, THIRD):
        ctx.route(origin + "/**", app)


@pytest.fixture
def scene(chrome, monkeypatch):
    """The local trials' scene, on the public names: `app` the app's public origin (its page, its routes: the double),
    `sig` the signer AS SERVED, `third` another site."""
    s = type("S", (), {})()
    s.app, s.sig, s.third, s.prepared, s.registered = APP, SIG, THIRD, {}, []
    s.App = type("App", (), {})
    s.ctx = chrome.chromium.launch(channel="chrome").new_context()
    #: THE APP'S SESSION COOKIE, as ours is set: SameSite=Strict, the app's host only
    s.ctx.add_cookies([{"name": "oi_session", "value": "s1", "domain": urlsplit(APP).hostname, "path": "/",
                        "sameSite": "Strict", "httpOnly": True, "secure": True}])
    _double(s.ctx, s)
    yield s
    s.ctx.browser.close()


def test_l10_the_key_is_kept_through_chrome_closed_and_opened_again(chrome):
    """« La clé survit-elle ? » (trading plan, L10): a key made at « Enable trading », Chrome closed, opened again on the
    same profile — the same agent's address, no « Enable trading » asked again."""
    s = type("S", (), {})()
    s.prepared, s.registered, s.App = {}, [], type("App", (), {})
    account = "0x" + "e7" * 20
    with tempfile.TemporaryDirectory() as profile:
        def opened():
            ctx = chrome.chromium.launch_persistent_context(profile, channel="chrome", headless=True)
            ctx.add_cookies([{"name": "oi_session", "value": "s1", "domain": urlsplit(APP).hostname, "path": "/",
                              "sameSite": "Strict", "httpOnly": True, "secure": True}])
            _double(ctx, s)
            p = ctx.new_page()
            p.goto(APP + "/")
            p.wait_for_function("document.getElementById('signer').contentWindow && window.callSigner")
            p.wait_for_timeout(500)
            return ctx, p
        ctx, p = opened()
        made = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": account})
        assert made["ok"] is True and made["result"].startswith("0x")
        ctx.close()
        ctx, p = opened()
        kept = p.evaluate("m => callSigner(m)", {"type": "address", "account": account})["result"]
        ctx.close()
    assert kept == made["result"]
    slot = "oi.agent.testnet." + hashlib.sha256(account.encode()).hexdigest()[:16]
    assert slot not in json.dumps(made)


def test_i3_m1_on_the_real_names_a_new_key_is_registered_from_the_signer_s_origin_with_the_strict_cookie(scene):
    """L1's i3/m1 on the public names. ONE OBSERVABLE CHANGES: `Sec-Fetch-Site` is added by Chrome's network stack after
    Playwright's routing reads a request, so it is not seen here; SAME-SITE IS PROVED BY THE SESSION'S COOKIE ITSELF —
    `SameSite=Strict`, which Chrome sends on a same-site request only — reaching our registration route from the
    signer's origin. The rest, word for word: the signer's own origin, the body, a simple request, a refusal said
    « not registered » with no key given, the key kept under its network's name."""
    s = scene
    p = _app(s)
    e5 = "0x" + "e5" * 20
    made = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": e5})
    assert made["ok"] is True and made["result"].startswith("0x")
    (reg,) = s.registered
    assert reg["path"] == "/api/orders/agent/register" and reg["origin"] == s.sig
    assert reg["body"] == {"account": e5, "agent": made["result"]} and "oi_session=s1" in (reg["cookie"] or "")
    assert reg["type"].startswith("text/plain")
    s.App.refuse = True
    refused = p.evaluate("m => callSigner(m, null, 4000)", {"type": "renew", "account": e5})
    assert refused["ok"] is False and refused["error"] == "not registered" and "result" not in refused
    q = s.ctx.new_page()
    q.goto(s.sig + "/")
    slots = q.evaluate("Object.keys(localStorage)")
    assert slots and all(k.startswith("oi.agent.testnet.") for k in slots), slots
