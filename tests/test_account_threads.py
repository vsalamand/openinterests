"""A JOB RUNS UNDER THE ACCOUNT IT WAS SUBMITTED FOR, ON WHATEVER THREAD RUNS IT (plan A2, lot L2; Codex review of
1651738e). The account is a context variable: a thread, a pool's worker, a queue's consumer starts with none. Every
mechanism of the services that later runs work touching a personal file carries the submitter's context (or names
the account per request); before, a card opened before its chart was drawn on the drawer's thread, read no account's
events, and the user saw « Opening card… » and no card."""
from __future__ import annotations

import http.client
import json
import threading
import types
from concurrent.futures import ThreadPoolExecutor

import pytest

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import account_files as af, chart, trades, web_decide as W
from tests.conftest import SCENE_ACCOUNT
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

pytestmark = pytest.mark.real_account
A = "0x" + "a1" * 20


def test_a_card_opened_before_its_chart_is_sent_reading_its_account_s_events(tmp_path, sdk_types):
    from tests.test_parcours_common import Path_, _drawing
    with af.account(SCENE_ACCOUNT):                                    # as the approval service's Telegram turn names it
        s = Path_(tmp_path)
        r = s.recs["other"]
        s.propose()
        drawn = {}
        s.tn.sc.service.draw = _drawing(s, drawn)
        assert s.tap("o", s.proposal(r["id"])["message_id"], r["id"]).get("differee") is True
    s.tn.sc.service.attendre_les_cartes()
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    sent = s.tn.sc.double.envoyes[card]
    assert sent.get("photo") == str(chart.picture_path(s.tn.sc.root, r["id"]))
    assert [b["text"] for b in sent["reply_markup"]["inline_keyboard"][0]] == ["Review order", "Reject"]


def _seen_on_workers(submit) -> list:
    seen = []
    with af.account(A):
        submit(lambda *_a: seen.append(af.named()))
    return seen


def test_the_card_drawer_runs_its_drawing_and_its_card_under_the_submitter_s_account():
    seen = []
    drawer = chart.CardDrawer(lambda: seen.append(af.named()), threading.Lock())
    with af.account(A):
        drawer.defer(lambda why: seen.append(af.named()))
    drawer.join()
    assert seen == [A, A]


def test_the_desk_s_background_job_its_warm_pool_and_its_page_reads_keep_the_account():
    done = threading.Event()
    seen = _seen_on_workers(lambda job: W.Desk._background(None, lambda: (job(), done.set())))
    done.wait(5)
    desk = types.SimpleNamespace(_page_bodies=lambda dex, coin: [{"n": 1}, {"n": 2}], _background=None)
    desk._background = lambda job: W.Desk._background(desk, job)
    warmed, flag = [], threading.Event()
    desk.service = types.SimpleNamespace(warm_job=lambda body: lambda: (warmed.append(af.named()),
                                                                       len(warmed) == 2 and flag.set()),
                                         _testnet_info=lambda body: warmed.append(af.named()))
    with af.account(A):
        W.Desk.warm(desk)
    flag.wait(5)
    with af.account(A):
        W.Desk._prime(desk, "BTC")
    assert seen == [A] and warmed == [A] * 4


def test_the_book_s_reads_keep_the_account(tmp_path):
    seen = []

    def post(body):
        seen.append(af.named())
        return [] if body["type"] == "frontendOpenOrders" else {"assetPositions": [], "withdrawable": "1"}
    with af.account(A):
        trades.book(tmp_path, A, now_ms=1, post=post)
    assert seen and set(seen) == {A}


def test_a_pool_s_map_carries_the_account_to_every_worker():
    """The strategy editor's assisted prices read their candles so (`manual_assist`): `account_files.carried`."""
    with af.account(A):
        with ThreadPoolExecutor(max_workers=3) as pool:
            got = list(pool.map(af.carried(lambda _i: af.named()), range(6)))
    assert got == [A] * 6


def test_each_request_of_the_desk_and_of_the_editor_names_the_trader_s_account(tmp_path):
    from openinterests.research.momentum_breakout import trader
    from openinterests.research.strategies import editor as ed
    state = trader.paths(tmp_path)["state"]
    state.parent.mkdir(parents=True)
    state.write_text(json.dumps({"account": A}))
    service = types.SimpleNamespace(_momentum=tmp_path, _now=lambda: "2026-11-16T00:00:00Z", _verrou=threading.Lock())
    server = W.serve(W.Desk(service, W.Sessions(tmp_path / "s.json")), 0)
    try:
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
        c.request("POST", "/api/profile/allocated", body=json.dumps({"amount": "400"}),
                  headers={"Content-Type": "application/json", "X-OI-Decide": "1"})
        assert c.getresponse().status == 200
    finally:
        server.shutdown()
    assert (af.account_root(tmp_path, A) / "profile.json").is_file()
    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
        c.request("GET", "/api/strategies")
        assert c.getresponse().status == 200                         # its follows read: the account named
    finally:
        server.shutdown()


#: THE THREADS THAT CARRY NO JOB OF A SUBMITTER: a server's loop (each request names its account), a queue's consumer
#: (its jobs are carried when put)
LOOPS = ("target=server.serve_forever", "target=self._run")


def test_every_thread_pool_and_queue_of_the_services_carries_the_submitter_s_context():
    """The family, read: a thread started, a job submitted or mapped to a pool, a job put on a worker's queue — each one
    carries the context it was submitted in (`account_files.carried`, or `contextvars.copy_context`)."""
    from pathlib import Path
    src = Path(__file__).resolve().parents[1] / "src" / "openinterests" / "research"
    out = [f"{p.relative_to(src)}:{n}" for p in sorted(src.rglob("*.py"))
           for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
           if any(k in line for k in ("Thread(target=", ".submit(", "pool.map(", "_jobs.put("))
           and not any(k in line for k in ("carried(", "copy_context", *LOOPS))]
    assert out == []
