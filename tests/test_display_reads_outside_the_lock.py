"""A PAGE'S NETWORK WAIT NEVER HOLDS A PRESS (manual trade mandate §0septies.5, « lectures d'affichage hors du verrou
des appuis »). Profiled on the VPS (2026-11-04): an asset's page and its view waited 0.3–0.7 s on Testnet's answers,
inside the press lock — a press made meanwhile waited for them. Their reads are asked before the lock; under it, the
page reads its few-seconds cache."""
from __future__ import annotations

import http.client
import threading

import pytest

from openinterests.research.momentum_breakout import web_decide
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


@pytest.mark.parametrize("path", [f"{web_decide.ASSET_PAGE_PATH}?slug=avax", f"{web_decide.ASSET_VIEW_PATH}?coin=AVAX"])
def test_a_page_waiting_on_the_network_does_not_hold_the_press_lock(tmp_path, sdk_types, path):
    s = scene(tmp_path)
    s.tn.sc.t += 10                                             # nothing fresh in the display's cache
    svc = s.desk.service
    real, entered, release = svc._reader, threading.Event(), threading.Event()

    def slow(body):
        entered.set()
        release.wait(5)
        return real(body)
    svc._reader = slow
    server = web_decide.serve(s.desk, 0)
    answers = []

    def get():
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=30)
        c.request("GET", path)
        r = c.getresponse()
        answers.append((r.status, r.read()))
    t = threading.Thread(target=get)
    t.start()
    try:
        assert entered.wait(5)
        free = svc._verrou.acquire(timeout=1)                   # a press, while the page waits on Testnet
        if free:
            svc._verrou.release()
        assert free, "the page held the press lock while it waited on the network"
    finally:
        release.set()
        t.join(10)
        server.shutdown()
    assert answers and answers[0][0] == 200


def test_a_plan_change_reads_as_a_display_and_a_press_still_reads_afresh(tmp_path, sdk_types):
    """Measured in the browser (2026-11-04): changing the plan took 0.36–0.76 s — the preparation read Testnet afresh, as
    a press, under the press lock. It sends nothing: it keeps the draft and shows the block; the press verifies the
    figures again (manual trade mandate §0septies.2). It reads as a display; a press still reads afresh."""
    import json
    from tests.test_asset_page_warm import _count
    s = scene(tmp_path)
    s.desk._background = lambda job: job()
    s.desk.warm(coin="AVAX")
    calls = _count(s)
    server = web_decide.serve(s.desk, 0)
    try:
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=30)
        c.request("POST", web_decide.PREPARE_PATH, body=json.dumps({"coin": "AVAX", "changes": {"direction": "short"}}),
                  headers={"Content-Type": "application/json", web_decide.HEADER: "1"})
        r = c.getresponse()
        answer = json.loads(r.read())
        c.close()
    finally:
        server.shutdown()
    assert r.status == 200 and answer.get("ok") is True
    assert calls == [], calls                                   # served by what browsing keeps warm
    s.desk.approve_asset("AVAX")
    assert "metaAndAssetCtxs" in calls                          # the press reads afresh
