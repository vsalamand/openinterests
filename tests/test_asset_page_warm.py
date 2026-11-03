"""AN ASSET'S PAGE OPENS AT ONCE (Vincent, 2026-11-03: « c'est trop long encore 1 s »): its one remaining wait was the
read of every Testnet market's price at each page. The display's few-seconds cache now serves the page, kept warm while
the trader browses (`/api/warm`, from the pages); a press always reads Testnet afresh, and one request's display scope
never reaches another's press."""
from __future__ import annotations

import threading

from openinterests.research.machine.l4 import service as S
from tests.test_asset_page import browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _count(s):
    calls = []
    real = s.desk.service._testnet_info
    s.desk.service._testnet_info = lambda body: (calls.append(body["type"]), real(body))[1]
    return calls


def test_two_pages_within_seconds_read_testnet_s_prices_once(tmp_path, sdk_types):
    s = scene(tmp_path)
    calls = _count(s)
    s.desk.asset_page("avax")
    s.desk.asset_page("avax")
    assert calls.count("metaAndAssetCtxs") == 1


def test_a_press_still_reads_afresh(tmp_path, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    calls = _count(s)
    s.desk.asset_page("avax")
    n = calls.count("metaAndAssetCtxs")
    s.desk.approve_asset("AVAX")
    assert calls.count("metaAndAssetCtxs") > n


def test_one_request_s_display_never_reaches_another_s_press(tmp_path, sdk_types):
    s = scene(tmp_path)
    svc = s.desk.service
    with svc.display_reads():
        svc._prix_testnet("AVAX")                               # a price in the display's cache
    calls = _count(s)
    inside, done = threading.Event(), threading.Event()

    def page():
        with svc.display_reads():
            inside.set()
            done.wait(5)
    t = threading.Thread(target=page)
    t.start()
    inside.wait(5)
    svc._prix_testnet("AVAX")                                   # this thread: a press's read
    done.set()
    t.join()
    assert calls.count("metaAndAssetCtxs") == 1


def test_browsing_keeps_the_prices_warm_without_flooding(tmp_path, sdk_types):
    s = scene(tmp_path)
    svc = s.desk.service
    ran = []
    svc._background = lambda job: (ran.append(1), job())
    calls = _count(s)
    assert svc.warm_display() is True and calls.count("metaAndAssetCtxs") == 1
    assert svc.warm_display() is False                          # fresh: nothing more read
    s.desk.asset_page("avax")
    assert calls.count("metaAndAssetCtxs") == 1                 # the page served from it
    s.tn.sc.t += S.WARM_MS // 1000 + 1
    assert svc.warm_display() is True and calls.count("metaAndAssetCtxs") == 2


def test_a_page_with_markets_asks_the_desk_to_keep_prices_warm(tmp_path, sdk_types, browser):
    import re
    from tests.test_asset_page import Served
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 760})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    warm = []
    p.on("request", lambda r: warm.append(r.url) if "/api/warm" in r.url else None)
    p.goto(srv.url())
    p.wait_for_timeout(300)
    assert warm and "coin=AVAX" in warm[0]
    srv.server.shutdown()
