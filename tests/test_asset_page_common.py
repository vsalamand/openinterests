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
    #: ITS CHIP'S PLACE, ITS TICKET, TABS AND IDEAS BLURRED AND INERT, ITS MARKET DATA SERIES READ AFTER THE CHART
    assert '<html lang="en" data-oi-part="wait" data-oi-view>' in page and "data-oi-chip" in page
    assert '<div class="dside oi-view" aria-busy="true" inert="">' in page
    assert '<div class="dpos oi-view" aria-busy="true" inert="">' in page
    assert 'data-series="/api/asset/pane?coin=avax"' in page
    assert ">Portfolio</a>" in page                              # removed by the page only on a 401 or a 403
    #: NOBODY'S PAGE NEVER ASKS A PERSONAL FILE
    assert not [r for r in caplog.records if "no account named" in r.getMessage()]


def test_nobody_s_page_never_waits_for_a_market_read_it_keeps(served):
    """Measured on Mainnet (2026-12-21, 64 opens): a page opened more than DISPLAY_STALE_MS after its dex's last read
    waited for `metaAndAssetCtxs`, 0.49 s median, about 70 % of its time. Drawn on the read kept, at any age, its read
    asked again in the background, once; its price none from that read (older than TESTNET_FRESH_MS, `display_mids`)."""
    from openinterests.execution.l4 import service as S
    s = served
    assert _call(s.port, "GET", f"{W.ASSET_PAGE_PATH}?slug=avax&from=0")[0] == 200
    s.tn.sc.t += S.DISPLAY_STALE_MS // 1000 + 1
    calls, jobs = [], []
    real = s.desk.service._reader
    s.desk.service._reader = lambda body: (calls.append(body["type"]), real(body))[1]
    s.desk.service.spawn = jobs.append
    status, page = _call(s.port, "GET", f"{W.ASSET_PAGE_PATH}?slug=avax&from=1")
    assert status == 200 and "metaAndAssetCtxs" not in calls, calls
    assert s.desk.service.display_mids() is None                # no price from the read kept
    assert len(jobs) == 1
    jobs[0]()
    assert calls.count("metaAndAssetCtxs") == 1
    assert s.desk.service.display_mids() is not None             # read again: the next page's prices


def test_an_idea_card_s_price_is_never_a_read_kept_past_a_display_s_age(served):
    """Adversarial review of 1ad3d105: drawn on the read kept at any age, nobody's page would compute an idea card's
    « RR · gross » on a price hours old, undated. Past DISPLAY_STALE_MS the card has no price, as before."""
    from openinterests.execution.l4 import service as S
    s = served
    with s.desk.service.display_reads():
        assert s.desk._order_mark("AVAX", None) is not None
    s.tn.sc.t += S.DISPLAY_STALE_MS // 1000 + 1
    with s.desk.service.display_reads(), s.desk.service.display_kept():
        assert s.desk._order_mark("AVAX", None) is None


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
