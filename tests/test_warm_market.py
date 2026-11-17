"""THE PRICES KEPT WARM ARE THE MARKET'S, FOR ANYONE (plan A3, lot 3; review of the plan, blocker 2): `/api/warm` answers
any request — a visitor's included — and reads the market only (`metaAndAssetCtxs`, `meta`, `l2Book`); the account's
display reads (`clearinghouseState`, `frontendOpenOrders`) only for the account whose trader the desk drives. Another
account's session never makes the server read anything carrying `user`."""
from __future__ import annotations

import http.client

import pytest

from openinterests.account import request as R
from openinterests.research.momentum_breakout import web_decide as W
from tests.momentum_testnet_double import ACCOUNT as A
from tests.test_account_routes import B, desk_scene  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401

pytestmark = pytest.mark.real_account


def _warm(port, cookie=None, coin="COINA"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.request("GET", f"{W.WARM_PATH}?coin={coin}", headers={"Cookie": cookie} if cookie else {})
    r = c.getresponse()
    r.read()
    return r.status, r.getheader("Cache-Control")


@pytest.fixture
def asked(desk_scene, monkeypatch):
    """Every body the desk would read for a page, recorded, none read."""
    got = []
    monkeypatch.setattr(desk_scene.tn.sc.service, "warm_job", lambda body=None, **k: got.append(body))
    return got


def test_warm_is_the_market_s_for_anyone(desk_scene):
    assert W.ROUTES[("GET", W.WARM_PATH)] == R.MARKET
    for who in (None, "B", "A"):
        assert _warm(desk_scene.port, desk_scene.cookies[who]) == (204, "no-store"), who


def test_b_s_session_and_a_visitor_make_no_read_carrying_an_account(desk_scene, asked):
    for who in ("B", None):
        del asked[:]
        _warm(desk_scene.port, desk_scene.cookies[who])
        assert asked and all("user" not in b for b in asked), (who, asked)
        assert {b["type"] for b in asked} == {"metaAndAssetCtxs", "meta", "l2Book"}, who


def test_the_trader_s_session_keeps_its_display_reads(desk_scene, asked):
    _warm(desk_scene.port, desk_scene.cookies["A"])
    users = {b.get("user") for b in asked if "user" in b}
    assert users == {A} or {u.lower() for u in users} == {A.lower()}
    assert {b["type"] for b in asked if "user" in b} == {"clearinghouseState", "frontendOpenOrders"}


def test_in_single_mode_the_configured_account_s_reads_as_before(desk_scene, asked, monkeypatch):
    monkeypatch.setenv(R.MODE_ENV, R.SINGLE)
    _warm(desk_scene.port)
    assert {b["type"] for b in asked if "user" in b} == {"clearinghouseState", "frontendOpenOrders"}
