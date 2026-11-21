"""AN ASSET'S PAGE OPENS AT ONCE (Vincent, 2026-11-03: « c'est trop long encore 1 s »): its one remaining wait was the
read of every Testnet market's price at each page. The display's few-seconds cache now serves the page, kept warm while
the trader browses (`/api/warm`, from the pages); a press always reads Testnet afresh, and one request's display scope
never reaches another's press."""
from __future__ import annotations

import json
import threading

from openinterests.research.machine.l4 import service as S
from tests.test_asset_page import browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _count(s):
    calls = []
    #: THE NETWORK ITSELF (`_reader`): a display's answers are cached before it (2026-11-03, every display read)
    real = s.desk.service._reader
    s.desk.service._reader = lambda body: (calls.append(body["type"]), real(body))[1]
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
    s.desk._background = lambda job: job()
    calls = _count(s)
    assert s.desk.warm() is True and calls.count("metaAndAssetCtxs") == 1
    assert s.desk.warm() is False                               # fresh: nothing more read
    s.desk.asset_page("avax")
    assert calls.count("metaAndAssetCtxs") == 1                 # the page served from it
    s.tn.sc.t += S.WARM_MS // 1000 + 1
    assert s.desk.warm() is True and calls.count("metaAndAssetCtxs") == 2


def test_browsing_keeps_all_the_page_s_reads_warm(tmp_path, sdk_types):
    """Profiled on the VPS (2026-11-04): an asset's page took 1.0 s, 0.67 s of it waiting on its four Testnet reads —
    the markets, their contracts, the account's position and its orders, none of them the asset's own. Browsing keeps
    the four warm, as fresh as the display allows: the next page reads nothing."""
    s = scene(tmp_path)
    s.desk._background = lambda job: job()
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    s.tn.sc.t += S.TESTNET_FRESH_MS // 1000 + 1                 # what the preparation read is no longer fresh
    calls = _count(s)
    #: the page names its asset (`/api/warm?coin=AVAX`): its book too, which the block's quote reads (§0octies)
    assert s.desk.warm(coin="AVAX") is True
    assert {"metaAndAssetCtxs", "clearinghouseState", "frontendOpenOrders", "l2Book"} <= set(calls)
    assert "meta" not in calls                                  # its listing `metaAndAssetCtxs`'s own (the read budget)
    n = len(calls)
    s.desk.asset_page("avax")
    assert len(calls) == n, calls[n:]                           # the page read nothing itself
    assert s.desk.warm(coin="AVAX") is False and len(calls) == n    # fresh: nothing more read


def test_a_cold_page_asks_all_its_reads_together(tmp_path, sdk_types, monkeypatch):
    """The same page, nothing warm: its reads — the xyz DEX's position and orders too, read after the others until
    then, one more wait — are all asked at its start, together, each once."""
    from openinterests.app import web_decide
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    s.tn.sc.t += S.DISPLAY_STALE_MS // 1000 + 1                # nothing warm: older than a display serves (2026-11-17)
    calls = _count(s)
    primed = []
    real = web_decide.Desk._prime
    monkeypatch.setattr(web_decide.Desk, "_prime", lambda self, coin: (real(self, coin), primed.append(len(calls)))[0])
    s.desk.asset_page("avax")
    assert primed == [len(calls)], calls[primed[0]:]           # nothing read after the start's reads
    assert len(calls) == 6 and sorted(set(calls)) == ["clearinghouseState", "frontendOpenOrders", "l2Book",
                                                      "metaAndAssetCtxs"]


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


def test_the_bases_of_the_changes_are_read_once_a_capture(tmp_path, sdk_types, monkeypatch):
    """Measured on the VPS (2026-11-03): the market's state 1 h, 4 h, 24 h and 72 h ago, read from the captures' files
    at each page, took 0.55 s; they change with the captures, every five minutes — anchored on the capture's own time
    (`columns.bases`; audit of 2026-11-21), read again with a new capture only, never with the minute."""
    from openinterests.market import capture
    s = scene(tmp_path)
    real, reads = capture.ctx_at, []
    monkeypatch.setattr(capture, "ctx_at", lambda *a, **k: (reads.append(1), real(*a, **k))[1])
    s.desk.asset_page("avax")
    n = len(reads)
    s.desk.asset_page("avax")
    assert n and len(reads) == n
    s.tn.sc.t += 61
    s.desk.asset_page("avax")
    assert len(reads) == n                                          # the same capture: its bases kept
    capture.append(s.root, {"t_ms": s.now_ms() - 1_000, "ctx": {"AVAX": ["2000000", "10.5", "10.5", "-0.00001", "50000000"]}})
    s.desk.asset_page("avax")
    assert len(reads) == 2 * n


def test_a_press_reads_each_testnet_answer_once(tmp_path, sdk_types):
    """Review order took about 7 s on Vincent's phone (2026-11-03): 24 Testnet reads one after the other, the same ones
    again — the account's book three times. A press reads each answer once, afresh, and shares it while it lasts;
    the next press reads again."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    svc = s.desk.service
    seen = []
    real = svc._reader
    svc._reader = lambda body: (seen.append(json.dumps(body, sort_keys=True)), real(body))[1]
    with svc.press_reads():
        assert s.desk.approve_asset("AVAX")["ok"]
    assert seen and len(seen) == len(set(seen)), [b for b in set(seen) if seen.count(b) > 1]
    n = len(seen)
    with svc.press_reads():
        s.desk.asset("AVAX")
    assert len(seen) > n                                        # a new press reads again


def test_through_the_real_handler_a_press_reads_each_testnet_answer_once(tmp_path, sdk_types):
    """Independent review of 1616b18b (not verified there): the press scope as the real HTTP handler applies it —
    Review order posted to the desk's own server reads each Testnet answer once."""
    from openinterests.app import web_decide as W
    from tests.test_momentum_web_decide import _call
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    svc = s.desk.service
    seen = []
    real = svc._reader
    svc._reader = lambda body: (seen.append(json.dumps(body, sort_keys=True)), real(body))[1]
    server = W.serve(s.desk, 0)
    try:
        status, got, _ = _call(server.server_address[1], W.APPROVE_ASSET_PATH, body={"coin": "AVAX"})
    finally:
        server.shutdown()
    assert got["ok"], got.get("say")
    assert seen and len(seen) == len(set(seen)), [b for b in set(seen) if seen.count(b) > 1]


def test_the_latest_capture_is_decoded_once_while_its_file_is_unchanged(tmp_path, sdk_types, monkeypatch):
    """Profiled on the VPS (2026-11-04): a warm asset page took 0.35 s, 0.16 s of it decompressing today's capture file
    — 418 members — twice, to find its last capture. The service keeps it until the file changes (every five minutes)."""
    from openinterests.market import capture
    s = scene(tmp_path)
    real, reads = capture.latest, []
    monkeypatch.setattr(capture, "latest", lambda *a, **k: (reads.append(1), real(*a, **k))[1])
    s.desk.coin_of("avax")
    s.desk.asset_page("avax")
    s.desk.asset_page("avax")
    assert len(reads) <= 1, len(reads)


def test_the_left_pane_s_figures_are_computed_once_while_their_inputs_hold(tmp_path, sdk_types, monkeypatch):
    """Profiled on the VPS (2026-11-04): a warm asset page spent 0.15 s of its 0.35 s computing the left pane — every
    market's facts and each value's text — from the capture, the minute's bases and the facts file, none of which had
    changed. They are kept while those hold; the page is the same."""
    from openinterests.research.momentum_breakout import columns
    s = scene(tmp_path)
    counted = {"facts": 0, "per_market": 0}
    for name in counted:
        real = getattr(columns, name)
        monkeypatch.setattr(columns, name, lambda *a, _r=real, _n=name, **k: (counted.__setitem__(_n, counted[_n] + 1), _r(*a, **k))[1])
    s.desk.asset_page("avax")
    assert counted == {"facts": 1, "per_market": 0}             # the page never waits for its column's figures
    first = s.desk.asset_pane("avax")
    second = s.desk.asset_pane("avax")
    assert counted == {"facts": 1, "per_market": 1}
    assert first == second
    s.desk.asset_page("avax")                                   # the same minute: the column ready, with the page
    assert counted == {"facts": 1, "per_market": 1}
    s.tn.sc.t += 61                                             # a new minute: the bases move
    s.desk.asset_page("avax")
    s.desk.asset_pane("avax")
    assert counted == {"facts": 2, "per_market": 2}
