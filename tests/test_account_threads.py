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

from openinterests.execution.l4 import registry
from openinterests.account import files as af
from openinterests.market import chart
from openinterests.app import trades, web_decide as W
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
    from openinterests.execution import trader
    from openinterests.ideas.strategies import editor as ed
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
    src = Path(__file__).resolve().parents[1] / "src" / "openinterests"
    #: the former `research/` package, wherever step 5 put it (docs/machine/ORG-STEP-5.md), with the web service and
    #: its pages (step 3)
    former = [*(src / d / f for d, fs in (("market", ("candles.py", "chart.py", "metrics.py", "readings.py")),
                                          ("orders", ("record.py", "fees.py", "funding.py", "manual.py")),
                                          ("notify", ("momentum.py", "momentum_texts.py", "recommendations.py")),
                                          ("simulation", ("model.py", "telegram_text.py")))
                for f in fs),
              *(f for d in ("app", "execution", "ideas", "simulation/exp1") for f in (src / d).rglob("*.py"))]
    out = [f"{p.relative_to(src)}:{n}" for p in sorted(former)
           for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
           if any(k in line for k in ("Thread(target=", ".submit(", "pool.map(", "_jobs.put("))
           and not any(k in line for k in ("carried(", "copy_context", *LOOPS))]
    assert out == []


def test_a_restart_rewrites_an_open_recommendation_card_with_its_account_s_plan_and_risk(tmp_path, sdk_types):
    """The approval service's start-up recovery runs before any Telegram turn: it names the configured account first
    (`Service.demarrer`), so an open card is rewritten with its plan and its risk, never as a bare text."""
    from openinterests.execution.l4 import service as S
    from tests.test_momentum_notify import CHAT, JETON, utc
    from tests.test_parcours_common import Path_
    with af.account(SCENE_ACCOUNT):
        s = Path_(tmp_path)
        r = s.recs["other"]
        s.propose()
        s.tap("o", s.proposal(r["id"])["message_id"], r["id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    shown = s.tn.sc.double.envoyes[card]["text"]
    assert "Size" in shown and "not set" not in shown
    sc, tn = s.tn.sc, s.tn
    sc.service.fermer()
    sc.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT, "repertoire": str(sc.approval),
                            "momentum": str(sc.root)}, transport=sc.double, now=lambda: utc(sc.t),
                           testnet_info=tn.book.http, mainnet_info=tn.main)
    (sc.root / "testnet").mkdir(exist_ok=True)
    trader_state = sc.root / "testnet" / "state.json"
    if not trader_state.exists():
        trader_state.write_text(json.dumps({"account": SCENE_ACCOUNT}))
    sc.service.demarrer()                                              # the restart: no account named by any turn
    assert sc.double.envoyes[card]["text"] == shown


def test_an_unnamed_account_is_never_taken_for_a_missing_window(tmp_path, caplog):
    """A card's window read with no account named is a bug, never « no window »: it is raised, and said in the
    journal wherever a reader would have swallowed it."""
    from openinterests.execution.l4.reponse import Repondeur
    from openinterests.account import profile

    def window(_proposition):
        raise af.NoAccount("no account named")
    me = types.SimpleNamespace(_fenetre=window)
    import openinterests.execution.l4.reponse as R
    monkey = R.carte_a_la_demande
    R.carte_a_la_demande = lambda p: True
    try:
        with pytest.raises(af.NoAccount):
            Repondeur._fenetre_de(me, {"intention_id": "x"})
    finally:
        R.carte_a_la_demande = monkey
    with caplog.at_level("ERROR", logger="openinterests.account"):
        assert profile.read_profile(tmp_path) is None                 # a reader still reads « unknown »…
    assert any("no account named" in m for m in caplog.messages)       # …and the journal says why
