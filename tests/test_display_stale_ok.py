"""THE ASSET PAGE SHOWS THE LAST KNOWN DISPLAY READ AT ONCE (Vincent, 2026-11-17, « ok continue »): measured on Testnet,
about one opening in five waited on a Hyperliquid read once the display's read was older than 5 s. A display read up to
60 s old is now served at once, dated when read, and read again in the background — one refresh per answer —; older,
the page waits for a fresh read as before. A PRESS — Approve, Confirm — never uses the display's reads, at any age: a
stop reached since refuses it."""
from __future__ import annotations

import contextvars
import json

import pytest

from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import service as S
from openinterests.research.momentum_breakout import candles as cd
from tests.test_recommendations_approve import SOL, Scene, desk

MARKETS = json.dumps({"type": "metaAndAssetCtxs"}, sort_keys=True)


def _scene(tmp_path, monkeypatch):
    """The recommendation's scene, its network's reads and the page reads counted, each refresh kept, not run."""
    s = Scene(tmp_path)
    calls, jobs, counted = [], [], []
    real = s.service._reader
    s.service._reader = lambda body: (calls.append(json.dumps(body, sort_keys=True)), real(body))[1]
    s.service.spawn = jobs.append
    monkeypatch.setattr(cd, "page_read", lambda root, body, who: counted.append(who))
    return s, desk(s, tmp_path), calls, jobs, counted


def _shown(s):
    """The mark the page shows, and its time, as an asset's display reads it."""
    with s.service.display_reads():
        return s.service._prix_testnet("SOL")


def test_the_bound_is_sixty_seconds_and_the_fresh_window_unchanged():
    assert S.DISPLAY_STALE_MS == 60_000 and S.TESTNET_FRESH_MS == 5_000


@pytest.mark.parametrize("age", [6, 30, 60])
def test_a_display_read_up_to_60_s_old_is_served_at_once_and_refreshed_once(tmp_path, monkeypatch, age):
    s, _d, calls, jobs, counted = _scene(tmp_path, monkeypatch)
    read_at = s.t * 1000
    assert _shown(s) == ("110.20", read_at) and calls == [MARKETS] and counted == ["display"]
    s.mark, s.t = "112.00", s.t + age
    #: AT ONCE: the read it has, dated when read — nothing read, nothing counted, one refresh asked
    assert _shown(s) == ("110.20", read_at)
    assert calls == [MARKETS] and counted == ["display"] and len(jobs) == 1
    #: SHOWN AGAIN WHILE IT RUNS: no second refresh of the same answer
    assert _shown(s) == ("110.20", read_at) and len(jobs) == 1
    jobs[0]()
    assert calls == [MARKETS, MARKETS] and counted == ["display", "warm"]     # a real read, counted as the page's
    assert _shown(s) == ("112.00", s.t * 1000) and len(jobs) == 1            # the new read in place, fresh


def test_within_the_fresh_window_no_refresh_is_asked(tmp_path, monkeypatch):
    s, _d, calls, jobs, _counted = _scene(tmp_path, monkeypatch)
    _shown(s)
    s.t += S.TESTNET_FRESH_MS // 1000
    _shown(s)
    assert calls == [MARKETS] and jobs == []


def test_older_than_60_s_the_page_waits_for_a_fresh_read(tmp_path, monkeypatch):
    s, _d, calls, jobs, counted = _scene(tmp_path, monkeypatch)
    _shown(s)
    s.mark, s.t = "112.00", s.t + S.DISPLAY_STALE_MS // 1000 + 1
    assert _shown(s) == ("112.00", s.t * 1000)
    assert calls == [MARKETS, MARKETS] and counted == ["display", "display"] and jobs == []


def test_a_refresh_started_in_a_display_reads_afresh_and_dates_its_read(tmp_path, monkeypatch):
    """As production runs it: in a copy of the page's context — its display scope on —, the refresh is its own read,
    never the stale answer it replaces, re-dated as new."""
    s, _d, calls, _jobs, counted = _scene(tmp_path, monkeypatch)
    s.service.spawn = lambda job: contextvars.copy_context().run(job)
    _shown(s)
    s.mark, s.t = "112.00", s.t + 30
    assert _shown(s)[0] == "110.20"                             # served at once; refreshed meanwhile
    assert calls == [MARKETS, MARKETS] and counted == ["display", "warm"]
    assert _shown(s) == ("112.00", s.t * 1000)


def test_the_page_s_warm_and_the_display_s_refresh_never_read_the_same_answer_twice(tmp_path, monkeypatch):
    s, d, _calls, jobs, _counted = _scene(tmp_path, monkeypatch)
    _shown(s)
    s.t += 30
    _shown(s)
    assert len(jobs) == 1 and s.service.warm_job() is None     # `/api/warm` meanwhile: the read is under way


@pytest.mark.parametrize("age", [0, 30, 60])
def test_approve_never_uses_the_display_s_read_at_any_age(tmp_path, monkeypatch, age):
    """The page shows the read it has; the price has since passed the stop (109.34): Approve reads afresh, refuses."""
    s, d, calls, _jobs, _counted = _scene(tmp_path, monkeypatch)
    assert d.state(SOL["id"])["refusal"] is None
    s.mark, s.t = "109.00", s.t + age
    if age:
        assert d.state(SOL["id"])["refusal"] is None            # the display: the read it has, at once
    n = calls.count(MARKETS)
    with s.service.press_reads():                               # as the web's handler presses
        out = d.press(SOL["id"], "approve")
    assert out["ok"] is False and calls.count(MARKETS) > n, out.get("say")
    assert not [l for l in registry.read(s.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]


@pytest.mark.parametrize("age", [0, 30, 60])
def test_confirm_never_uses_the_display_s_read_at_any_age(tmp_path, monkeypatch, age):
    s, d, calls, _jobs, _counted = _scene(tmp_path, monkeypatch)
    with s.service.press_reads():
        assert d.press(SOL["id"], "approve")["state"]["panel"] == "confirming"
    quote = d.state(SOL["id"])["quote"]["id"]                   # the display's reads, cached
    s.mark, s.t = "109.00", s.t + age
    if age:
        d.state(SOL["id"])
    n = calls.count(MARKETS)
    with s.service.press_reads():
        out = d.press(SOL["id"], "confirm", quote_at=quote)
    assert out["ok"] is False and calls.count(MARKETS) > n, out.get("say")
    assert not [l for l in registry.read(s.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]


@pytest.mark.parametrize("age", [0, 30, 60])
def test_a_display_read_inside_a_press_is_the_press_s_own(tmp_path, monkeypatch, age):
    """The page's state after a press is read in the press's scope: never the display's cache there either."""
    s, _d, calls, jobs, _counted = _scene(tmp_path, monkeypatch)
    _shown(s)
    s.mark, s.t = "109.00", s.t + age
    with s.service.press_reads(), s.service.display_reads():
        assert s.service._prix_testnet("SOL") == ("109.00", s.t * 1000)
        assert s.service._display_read({"type": "metaAndAssetCtxs"})[1][0]["markPx"] == "109.00"
    assert calls.count(MARKETS) == 2 and jobs == []             # afresh once, shared while the press lasts


def test_the_web_s_threads_run_the_refresh_and_without_them_a_display_reads_now(tmp_path, monkeypatch):
    """No thread in L4 (§2quater.6): the web adapter, when it serves, gives the service its threads; a service the web
    does not serve keeps the rule before — past TESTNET_FRESH_MS, a display reads now."""
    from openinterests.research.momentum_breakout import web_decide as W
    s, d, calls, _jobs, _counted = _scene(tmp_path, monkeypatch)
    s.service.spawn = None
    _shown(s)
    s.mark, s.t = "112.00", s.t + S.TESTNET_FRESH_MS // 1000 + 1
    assert _shown(s) == ("112.00", s.t * 1000) and calls == [MARKETS, MARKETS]
    server = W.serve(d, 0)
    try:
        assert s.service.spawn == d._background
    finally:
        server.shutdown()


class _SlowSet(set):
    """The warm reads under way, read slowly: every thread inside the check at once, as concurrent requests can be."""

    def __contains__(self, key):
        import time
        time.sleep(0.02)
        return super().__contains__(key)

    def __len__(self):
        import time
        time.sleep(0.02)
        return super().__len__()


@pytest.mark.parametrize("bodies", [1, S.WARM_JOBS + 8])
def test_concurrent_requests_never_refresh_one_answer_twice_nor_pass_the_cap(tmp_path, monkeypatch, bodies):
    """Security review of the first head: the check and the mark of a warm read were two steps — requests racing passed
    the check together. As the web serves (`web_decide.serve`), they are one."""
    import threading
    from openinterests.research.momentum_breakout import web_decide as W
    s, d, _calls, _jobs, _counted = _scene(tmp_path, monkeypatch)
    W.serve(d, 0).shutdown()
    svc = s.service
    svc._warming = _SlowSet()
    start, got = threading.Barrier(24), []

    def ask(i):
        start.wait()
        got.append(svc.warm_job(body={"type": "l2Book", "coin": f"C{i % bodies}"}))
    threads = [threading.Thread(target=ask, args=(i,)) for i in range(24)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sum(1 for j in got if j is not None) == min(bodies, S.WARM_JOBS)
