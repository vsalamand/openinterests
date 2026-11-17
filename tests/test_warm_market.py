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
    """Every body the desk would read for a page, recorded, none read — COINA a market of the latest capture."""
    from tests.test_parcours_common import _capture
    _capture(desk_scene.tn.sc.root, desk_scene.tn.sc.t * 1000 - 60_000, COINA="3.45")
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


# -- anyone may ask it: never an unbounded cache nor unbounded reads (security review of 98d60ec6) ---------------------

@pytest.mark.parametrize("coin", ["NOPE", "xyz:EVIL", "a" * 300])
def test_a_market_not_listed_warms_what_no_coin_warms(desk_scene, asked, coin):
    from urllib.parse import quote
    _warm(desk_scene.port, None, quote(coin))
    unknown = list(asked)
    del asked[:]
    c = http.client.HTTPConnection("127.0.0.1", desk_scene.port, timeout=20)
    c.request("GET", W.WARM_PATH)
    c.getresponse().read()
    assert unknown == asked and all("coin" not in b and b.get("dex") in (None, "") for b in unknown), unknown


def test_the_warm_cache_and_its_jobs_are_bounded(desk_scene, monkeypatch):
    from openinterests.research.machine.l4 import service as sv
    s = desk_scene.tn.sc.service
    monkeypatch.setattr(s, "_testnet_info", lambda body: {"ok": True})
    jobs = [s.warm_job(body={"type": "l2Book", "coin": f"C{i}"}) for i in range(sv.WARM_JOBS + 5)]
    assert sum(1 for j in jobs if j is not None) == sv.WARM_JOBS                   # at most so many at once
    for j in jobs:
        if j is not None:
            j()
    for i in range(sv.SEEN_MAX + 50):
        job = s.warm_job(body={"type": "l2Book", "coin": f"D{i}"})
        if job is not None:
            job()
    assert len(s._testnet_seen) <= sv.SEEN_MAX


def test_a_failed_warm_read_is_paced_as_a_success(desk_scene, monkeypatch):
    """Codex on b25c1164: Testnet failing at once, anyone's warm never asks it again before the warm's pace."""
    s = desk_scene.tn.sc.service
    calls = []

    def failing(body):
        calls.append(body)
        raise OSError("429")
    monkeypatch.setattr(s, "_testnet_info", failing)
    body = {"type": "l2Book", "coin": "COINA"}
    job = s.warm_job(body=body)
    job()
    assert s.warm_job(body=body) is None and len(calls) == 1
