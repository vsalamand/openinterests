"""ONE ASSET PAGE FOR EVERYBODY (plan A3, lot 3, « piste A »): `/api/page/asset` is the market's route — the same bytes
for the trader's account, for another account and for a visitor: no address, no ticket of an account, no position, no
order, no closed trade, no word of Markets, no chip; its account's part read by the page (`/api/asset/view`, the
trader's; `/api/asset/pane`, the account's own). In « session » mode, A the trader's account with an order on the book
and a closed trade, B another account; the clock of the scene, frozen."""
from __future__ import annotations

import json
import logging

import pytest

from openinterests.account import request as R
from openinterests.account import files as af, profile
from openinterests.app import web_decide as W
from tests.momentum_testnet_double import ACCOUNT as A
from tests.test_account_routes import B, ORIGIN, TableSignIn, _call, _sessions
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = pytest.mark.real_account


@pytest.fixture
def served(tmp_path, monkeypatch, sdk_types):
    """A's order on the book on AVAX, and what Markets says of it, as the minute's render wrote them for A."""
    with af.account(A):
        s = scene(tmp_path)
        s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
        st = s.desk.approve_asset("AVAX")["state"]
        assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
        s.tn.cycle(dt=2)
        s.tn.cycle()
        (af.mine(s.root)).mkdir(parents=True, exist_ok=True)
        (af.mine(s.root) / af.MARKET_STATES).write_text(json.dumps({"words": {"AVAX": "Short"}, "hrefs": {}}))
    s.plan = st["plan_id"]
    s.cookies = _sessions(tmp_path, monkeypatch)
    s.desk.signin = TableSignIn(ORIGIN)
    server = W.serve(s.desk, 0)
    s.port = server.server_address[1]
    yield s
    server.shutdown()


def test_the_asset_page_is_the_same_bytes_for_a_b_and_nobody_and_holds_nothing_of_a(served, caplog):
    s = served
    caplog.set_level(logging.ERROR, logger="openinterests.account")
    got = {who: _call(s.port, "GET", f"{W.ASSET_PAGE_PATH}?slug=avax&from=0", cookie=s.cookies[who])
           for who in ("A", "B", None)}
    assert {who: status for who, (status, _) in got.items()} == {"A": 200, "B": 200, None: 200}
    assert got["A"][1] == got["B"][1] == got[None][1]
    page = got[None][1]
    for mark in (A, A.lower(), profile.short_address(A), B, B.lower(), s.plan, 'data-plan="', 'class="pill side short">Short<', 'class="tc"'):
        assert mark not in page, mark
    #: ITS CHIP'S PLACE, ITS TICKET, TABS AND IDEAS BLURRED AND INERT, ITS MARKETS COLUMN READ APART
    assert '<html lang="en" data-oi-part="wait" data-oi-view>' in page and "data-oi-chip" in page
    assert '<div class="dside oi-view" aria-busy="true" inert="">' in page
    assert '<div class="dpos oi-view" aria-busy="true" inert="">' in page
    assert 'data-pane="/api/asset/pane?coin=avax&amp;from=0"' in page
    assert ">Portfolio</a>" in page                              # removed by the page only on a 401 or a 403
    #: NOBODY'S PAGE NEVER ASKS A PERSONAL FILE
    assert not [r for r in caplog.records if "no account named" in r.getMessage()]


def test_the_view_fills_it_for_the_trader_s_account_only(served):
    """A's view: its ticket (the order on the book), its tabs and counts, its chip, its header's word; B: 403, a
    visitor: 401 — both read by the page as a visitor's."""
    s = served
    status, text = _call(s.port, "GET", f"{W.ASSET_VIEW_PATH}?coin=AVAX&ideas=1", cookie=s.cookies["A"])
    v = json.loads(text)
    assert status == 200 and f'data-plan="{s.plan}"' in v["panel"] and v["counts"]["Orders"] == 1
    #: AN ORDER RESTING DRAWS NO WORD (Vincent, 2026-11-21: « on s'en fout de on the book »)
    assert profile.short_address(A) in v["chip"] and v["pill"] == ""
    assert v["active"] == "Orders" and v["tf"] == "24h"
    assert _call(s.port, "GET", f"{W.ASSET_VIEW_PATH}?coin=AVAX&ideas=1", cookie=s.cookies["B"])[0] == 403
    assert _call(s.port, "GET", f"{W.ASSET_VIEW_PATH}?coin=AVAX&ideas=1")[0] == 401


def test_the_trader_s_render_of_the_page_is_what_the_view_fills(served):
    """The page as the account's own render drew it — the desk named for A — holds what A's view brings: its ticket,
    its tabs, its word; the browser's fill is proved on the references (`capture_screens.py`)."""
    s = served
    with af.account(A):
        mine = s.desk.asset_page("avax", "0")
        v = s.desk.asset_view("AVAX", ideas=True)
    assert v["panel"] in mine and v["pill"] in mine
    for tab, pane in v["panes"].items():
        assert f'data-panel="{tab}"' in mine and pane in mine, tab


def test_a_visitor_s_markets_column_is_served_at_the_product_s_setting_and_holds_nothing_of_an_account(served, caplog):
    """Vincent, 2026-11-20 (Testnet): « il n'y a pas de markets dans la colonne de gauche de l'actif » — nobody's page
    asked its column (`data-pane`) and was refused, 401, the column left empty. A visitor's: the market's rows at the
    product's setting, no word of an account, no personal file asked; A's still served."""
    s = served
    caplog.set_level(logging.ERROR, logger="openinterests.account")
    status, text = _call(s.port, "GET", f"{W.PANE_PATH}?coin=avax&from=0")
    html = json.loads(text)["html"]
    assert status == 200 and html.startswith('<aside class="lp">') and 'id="oidata"' in html
    for mark in (A, A.lower(), B.lower(), 'class="pill side short">Short<'):
        assert mark not in html, mark
    assert not [r for r in caplog.records if "no account named" in r.getMessage()]
    status, text = _call(s.port, "GET", f"{W.PANE_PATH}?coin=avax&from=0", cookie=s.cookies["A"])
    assert status == 200 and json.loads(text)["html"].startswith('<aside class="lp">')


def test_a_visitor_s_markets_column_reads_testnet_s_listing_through_the_pages_shared_reads(served, monkeypatch):
    """Codex adversarial review of befc375f: open to anyone, the column read Testnet's listing at each request, outside
    the pages' shared reads — five requests, one read of the listing."""
    from openinterests.execution import network
    s = served
    svc = s.desk.service
    monkeypatch.setattr(network, "shown", lambda *_a, **_k: "Testnet")
    real, seen = svc._reader, []
    monkeypatch.setattr(svc, "_reader", lambda body: (seen.append(body["type"]), real(body))[1])
    svc._testnet_seen.clear()                   # the scene's own read forgotten: the column reads it (15 s fresh since)
    for _ in range(5):
        assert _call(s.port, "GET", f"{W.PANE_PATH}?coin=avax&from=0")[0] == 200
    assert 1 <= seen.count("metaAndAssetCtxs") <= 1


@pytest.mark.parametrize("query", ("coin=AVAX&profile=1", "coin=AVAX&profile=1&x=;", "coin=AVAX&profile=1&x=%zz"))
def test_a_signed_account_s_view_asked_profile_through_the_public_door_is_never_profiled(served, monkeypatch, query):
    """THE PROFILER, AN OPERATOR'S SWITCH ON EVERY ROUTE (amendment 3.7, the public door): the asset page's guard has a
    sibling here — the view, open to any signed account, and any fresh key signs in. Through Caddy (X-Forwarded-For
    set), with the queries its matcher let through, the view answers as ever and nothing is profiled; from the machine
    itself it still is."""
    calls = []
    real = W._profiled
    monkeypatch.setattr(W, "_profiled", lambda what, call: (calls.append(what), real(what, call))[1])
    s = served
    status, text = _call(s.port, "GET", f"{W.ASSET_VIEW_PATH}?{query}", cookie=s.cookies["A"],
                         extra={"X-Forwarded-For": "203.0.113.7"})
    assert status == 200 and "panel" in json.loads(text) and calls == []
    assert _call(s.port, "GET", f"{W.ASSET_VIEW_PATH}?{query}", cookie=s.cookies["A"])[0] == 200
    assert calls == ["asset view AVAX"]
