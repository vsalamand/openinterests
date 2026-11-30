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


def test_a_warm_job_started_outside_a_page_s_route_is_still_a_page_s_read_kept_warm(desk_scene, monkeypatch):
    """Codex adversarial review of c9176d4f: started from `/api/state` (no pages' scope), its read was uncapped."""
    svc = desk_scene.tn.sc.service
    seen = []
    monkeypatch.setattr(svc, "_testnet_info", lambda body: seen.append((B._BACK.get(), B._WARM.get(), B.entering())) or {})
    with B.low(True):                                   # even from inside an entry's reads
        job = svc.warm_job(body={"type": "metaAndAssetCtxs"})
        job()
    assert seen == [(True, True, False)]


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
            b.close()
    finally:
        srv.server.shutdown()


def _page_after_fill(pw, srv, answer):
    """The trader's asset page filled, then every view answered `answer` — the asks counted. The page's clock is
    Playwright's (`_run`): the seconds the page waits pass in steps, never in real time."""
    import os
    import time
    b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
    p = b.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.clock.install()
    p.goto(srv.url(), wait_until="domcontentloaded")
    p.wait_for_function("document.querySelector('.dside.oi-view[aria-busy]') === null", timeout=15000)
    p.wait_for_timeout(1500)
    asked = []
    p.route(re.compile(r".*/api/asset/view\?.*"), lambda r: (asked.append(time.monotonic()), r.fulfill(**answer))[1])
    return b, p, asked


def _run(p, ms, step=500):
    """`ms` of the page's time (its `performance.now()`, real moments included), in steps of `step` at most — each
    step's timers fired, then a real moment for the reads they asked to be answered and their answers handled, as they
    would be within that step in real time."""
    end = p.evaluate("performance.now()") + ms
    while (left := end - p.evaluate("performance.now()")) > 0:
        p.clock.run_for(max(1, min(step, int(left))))
        p.wait_for_timeout(40)


@pytest.mark.render
@pytest.mark.journey
def test_one_wait_at_a_time_no_trigger_asks_the_view_meanwhile(tmp_path, sdk_types):
    """Codex adversarial review of 43af1586: each refusal its own timer, the page's other triggers asking meanwhile. A
    re-quote every 10 s (`data-requote`) during a 30 s wait asks nothing."""
    from tests.test_asset_page import Served, scene
    pw_ = pytest.importorskip("playwright.sync_api")
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    try:
        with pw_.sync_playwright() as pw:
            b, p, asked = _page_after_fill(pw, srv, {"status": 503, "content_type": "application/json",
                                                     "body": json.dumps({"say": "Busy — try again in 30 s",
                                                                         "wait": 30})})
            p.evaluate("document.getElementById('oiprep').dataset.requote = '1'")
            _run(p, 26000)                               # re-quotes at ≈ 10, 20 s: the first refused, the next held
            assert len(asked) == 1, len(asked)
            b.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_a_503_that_is_not_the_desk_s_busy_is_a_failure_never_a_wait(tmp_path, sdk_types):
    """Codex adversarial review of 43af1586: only the desk's own « Busy » opens an unbounded wait — a proxy's 503 is a
    failure, asked again at the failures' pace."""
    from tests.test_asset_page import Served, scene
    pw_ = pytest.importorskip("playwright.sync_api")
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    try:
        with pw_.sync_playwright() as pw:
            b, p, asked = _page_after_fill(pw, srv, {"status": 503, "content_type": "application/json",
                                                     "body": json.dumps({"say": "Service Unavailable"})})
            p.evaluate("document.getElementById('oiprep').dataset.requote = '1'")
            _run(p, 16000)
            assert 1 <= len(asked) <= 8, len(asked)      # its failures' pace (2 s), never a loop
            b.close()
    finally:
        srv.server.shutdown()


@pytest.mark.render
@pytest.mark.journey
def test_two_refusals_in_flight_the_longer_wait_holds(tmp_path, sdk_types):
    """Codex adversarial review of c9176d4f: a first refusal's timer (5 s) cleared a second refusal's longer wait (30 s)
    and asked at 5 s. Two re-quotes in flight — the later answered first « 5 s », then the earlier « 30 s »: nothing asked
    before the 30 s."""
    import time
    from tests.test_asset_page import Served, scene
    pw_ = pytest.importorskip("playwright.sync_api")
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    try:
        with pw_.sync_playwright() as pw:
            b, p, asked = _page_after_fill(pw, srv, {"status": 200})
            held = []
            busy = lambda w: {"status": 503, "content_type": "application/json",
                              "body": json.dumps({"say": f"Busy — try again in {w} s", "wait": w})}

            def view(route):
                asked.append(time.monotonic())
                if len(asked) == 1:
                    return held.append(route)               # the first held in flight
                route.fulfill(**busy(5))                     # the second refused « 5 s »
                if held:
                    held.pop().fulfill(**busy(30))           # then the first « 30 s »
            p.route(re.compile(r".*/api/asset/view\?.*"), view)
            p.evaluate("document.getElementById('oiprep').dataset.requote = '1'")
            for _ in range(50):                              # 25 s of the page's time at most
                if len(asked) >= 2:
                    break
                _run(p, 500)
            assert len(asked) == 2
            _run(p, 15000)                                   # past the 5 s, within the 30 s
            assert len(asked) == 2, [round(t - asked[0], 1) for t in asked]
            b.close()
    finally:
        srv.server.shutdown()
