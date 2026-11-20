"""WHAT A PAGE WAITS FOR IS NEVER REFUSED FOR WHAT ONLY KEEPS IT WARM (Testnet, 2026-11-20 21:23 UTC, Vincent signed in:
« c'est flouté je ne peux pas faire enable trading »). His open page kept Testnet's prices warm every 3 s
(`metaAndAssetCtxs`, 20 a read) and spent the pages' whole share of the read budget (`orders.budget`, PAGES); his own
account's view, its one read refused (`Yielded`), answered 500 « State unreadable » five times in 7 s, and the page gave
up — its ticket blurred for good. Now: the reads kept warm stop VIEW_ROOM short of the share; a view refused anyway says
how long to wait (503), and the page asks again after it, never giving up."""
from __future__ import annotations

import json
import re
import threading

import pytest

from openinterests.account import files as af
from openinterests.app import web_decide as W
from openinterests.orders import budget as B
from tests.test_account_routes import B as ACCOUNT_B, GET, _call, desk_scene  # noqa: F401
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


class _Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t


def _spent(budget, w, **ctx):
    try:
        with B.background(), B.warming(ctx.get("warm", False)):
            budget.spend(w)
        return True
    except B.Yielded:
        return False


def test_the_reads_kept_warm_stop_view_room_short_of_the_pages_share_and_a_view_still_reads(tmp_path):
    budget = B.Budget(tmp_path, clock=_Clock())
    warm = 0
    while _spent(budget, 20, warm=True):
        warm += 20
    assert warm <= B.PAGES - B.VIEW_ROOM and warm + 20 > B.PAGES - B.VIEW_ROOM
    view = 0
    while _spent(budget, 20):
        view += 20
    assert view >= B.VIEW_ROOM - 20 and warm + view <= B.PAGES       # the view's room, and the share unchanged


def test_every_warm_job_reads_as_a_read_kept_warm_whoever_started_it(desk_scene, monkeypatch):
    """Codex adversarial review of 43af1586: a stale display's refresh (`_display_entry`) ran its warm job unmarked — the
    mark is in the job itself."""
    svc = desk_scene.tn.sc.service
    seen = []
    monkeypatch.setattr(svc, "_testnet_info", lambda body: seen.append(B._WARM.get()) or {})
    job = svc.warm_job(body={"type": "metaAndAssetCtxs"})
    assert job is not None
    job()                                               # as any caller runs it: the desk's warm, a display's refresh
    assert seen == [True] and B._WARM.get() is False


def test_a_view_whose_read_was_yielded_says_how_long_to_wait_never_unreadable(desk_scene, monkeypatch):
    s = desk_scene
    desk = s.tn.sc.service.web

    def yielded(*_a, **_k):
        raise B.Yielded(24)
    monkeypatch.setattr(desk, "shown_view", yielded)
    status, text = _call(s.port, GET, f"{W.ASSET_VIEW_PATH}?coin=COINA", cookie=s.cookies["B"])
    assert status == 503 and json.loads(text) == {"say": "Busy — try again in 24 s", "wait": 24}


@pytest.mark.render
@pytest.mark.journey
def test_the_page_asks_its_view_again_after_the_wait_and_fills_its_ticket(tmp_path, sdk_types):
    from tests.test_asset_page import Served, scene
    pw_ = pytest.importorskip("playwright.sync_api")
    import os
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    try:
        with pw_.sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM")
                                      else {}))
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            import time
            asked = []

            def view(route):
                asked.append(time.monotonic())
                if len(asked) <= 3:                        # refused, « try again in 3 s »
                    return route.fulfill(status=503, content_type="application/json",
                                         body=json.dumps({"say": "Busy — try again in 3 s", "wait": 3}))
                return route.continue_()
            p.route(re.compile(r".*/api/asset/view\?.*"), view)
            p.goto(srv.url(), wait_until="domcontentloaded")
            p.wait_for_function("document.querySelector('.dside.oi-view[aria-busy]') === null", timeout=20000)
            for _ in range(100):
                if len(asked) >= 4:
                    break
                p.wait_for_timeout(100)
            #: ASKED AGAIN AFTER THE WAIT SAID, NOT SOONER (the former 1.5 s tries, or 2 s once filled), AND STILL ASKED
            gaps = [b_ - a for a, b_ in zip(asked[:4], asked[1:4])]
            assert len(asked) >= 4 and all(g >= 2.8 for g in gaps), gaps
            #: ONE WAIT AT A TIME: any trigger meanwhile asks nothing (Codex adversarial review of 43af1586)
            n = len(asked)
            p.route(re.compile(r".*/api/asset/view\?.*"), lambda r: (asked.append(time.monotonic()), r.fulfill(
                status=503, content_type="application/json", body=json.dumps({"say": "Busy — try again in 5 s",
                                                                              "wait": 5})))[1])
            p.evaluate("window.dispatchEvent(new Event('focus'))")
            p.wait_for_timeout(12000)
            assert len(asked) - n <= 4, len(asked) - n           # at most one ask every 5 s, never one a trigger
            b.close()
    finally:
        srv.server.shutdown()
