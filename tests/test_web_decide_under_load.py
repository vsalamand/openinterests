"""THE DECISIONS SERVICE UNDER THE SIMULATED LOAD (beta Mainnet mandate §11.3.4; `scripts/load/charge.py`, the run of
2026-11-20): two defects the load found, each a test before its correction.

1. A BURST OF CONNECTIONS QUEUED, NEVER REFUSED: the web desk listened with `socketserver`'s default backlog of five —
   twenty pages pressing in the same second found it full (refused at once on macOS; on Linux the SYN dropped and
   retried a second later, then three).
2. A TICKET'S PREPARATION WHOSE HYPERLIQUID READ FAILS IS ANSWERED: « Prepare » (`PREPARE_PATH`) let a read refused
   (429, 500, a timeout) escape its handler — the connection closed with no answer, the page's fetch a network error;
   it says « State unreadable » as an asset's view does (`_view`)."""
from __future__ import annotations

import json

import pytest

from openinterests.account import request as R
from openinterests.app import web_decide as W
from tests.test_account_routes import GET, POST, _call, desk_scene, sdk_types  # noqa: F401

pytestmark = pytest.mark.real_account


def test_the_web_desk_queues_a_burst_of_connections(desk_scene):
    """Its listening socket holds 128 connections waiting to be accepted — `listen(5)` before."""
    server = W.serve(desk_scene.tn.sc.service.web, 0)
    try:
        assert server.request_queue_size >= 128
    finally:
        server.shutdown()


def _script(name):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parents[1] / "scripts" / "machine" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_public_door_queues_a_burst_of_connections(tmp_path, monkeypatch):
    """The dashboard's server — every page's request goes through it to the desk — the same: 128, never five."""
    mod = _script("dashboard_server")
    served = []
    monkeypatch.setattr(mod.Server, "serve_forever", lambda self: served.append(self))
    assert mod.main(["--directory", str(tmp_path), "--port", "0"]) == 0
    assert served[0].request_queue_size >= 128
    served[0].server_close()


def test_the_strategy_editor_queues_a_burst_of_builder_checks():
    """The run's twenty Builder « Check » sent together: nine connections reset by the editor's backlog of five."""
    mod = _script("strategy_editor")
    server = mod.serve(0, None)
    try:
        assert server.request_queue_size >= 128
    finally:
        server.server_close()


def test_a_preparation_whose_read_fails_is_answered(desk_scene, monkeypatch):
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    desk = s.tn.sc.service.web

    def refused(*_a, **_k):
        raise OSError("HTTP Error 429: Too Many Requests")
    monkeypatch.setattr(desk, "prepare", refused)
    status, text = _call(s.port, POST, W.PREPARE_PATH, cookie=s.cookies["A"], body={"coin": "COINA",
                                                                                     "changes": {"kind": "market"}})
    assert status == 500 and json.loads(text) == {"say": "State unreadable (OSError)."}


@pytest.mark.parametrize("full", ("the entries' line", "the pages' share"))
def test_a_ticket_past_the_pages_share_is_not_read_its_change_kept_its_page_asks_its_view(desk_scene, monkeypatch, full):
    """§4.3, the read budget (`orders.budget`; the simulated load, L1: 25 tickets filled the minute alone; Vincent's
    objection to #1445, O1, and the architecture review's G1): a ticket's reads are a page's — within the pages' own
    share and under the entries' line, else not read: answered, nothing drawn. AND ITS PAGE ASKS ITS VIEW (framing 67,
    « États »: « ok » alone left the button unusable until the next change): the wait said, as a view says it."""
    from openinterests.orders import budget as B
    from openinterests.market import candles as cd
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    desk, read = s.tn.sc.service.web, []
    monkeypatch.setattr(desk.service, "_reader", desk.trading.budget.reader(lambda body: read.append(body) or {}))
    ticket = {"type": "userAbstraction", "user": "0x" + "a1" * 20}           # what the ticket reads of the account
    #: THE CHANGE SAVED FOR REAL, ITS TICKET'S DRAWING READING (`Desk._answer_view`)
    monkeypatch.setattr(desk, "_answer_view", lambda coin: desk.service._reader(ticket))
    if full == "the entries' line":
        cd.pacer_for(s.base, "markets-facts", clock=desk.trading.clock).take(B.MINUTE - B.RESERVE, 1 << 62)
    else:
        desk.trading.budget.pages.take(B.PAGES, 1 << 62)
    status, text = _call(s.port, POST, W.PREPARE_PATH, cookie=s.cookies["A"], body={"coin": "COINA",
                                                                                     "changes": {"kind": "market"}})
    got = json.loads(text)
    assert (status, read, got["ok"], got["wait"]) == (200, [], True, W.PREPARE_WAIT_S) and got["say"].startswith("Busy")
    #: SAVED, ITS REVISION SAID (Codex adversarial review of 72df03e2: none said, the page's next change on its former
    #: revision refused « changed in another page »); a change on a former revision refused — never « ok » because its
    #: drawing was refused too
    assert isinstance(got["rev"], int) and got["rev"] > 0
    status, text = _call(s.port, POST, W.PREPARE_PATH, cookie=s.cookies["A"], body={"coin": "COINA", "changes": {
        "stop": "1", "base": got["rev"] - 1, "page": True}})
    stale = json.loads(text)
    assert (status, stale["ok"], stale["rev"]) == (200, False, got["rev"]) and "another page" in stale["say"]


def _page_reads(desk, monkeypatch) -> list:
    """An asset's page reading one light read (2) through the machine's budget, in its request's context — its read
    made, or not (`Yielded`) and the page served all the same."""
    from openinterests.orders import budget as B
    made = []

    def page(*_a, **_k):
        try:
            desk.trading.budget.spend(2)
            made.append(2)
        except B.Yielded:
            pass
        return "<!doctype html><title>AVAX</title>"
    monkeypatch.setattr(desk, "asset_page", page)
    monkeypatch.setattr(desk, "prime_display", lambda coin: None)
    monkeypatch.setattr(desk, "coin_of", lambda slug: slug.upper() or None)   # the page's market, as its fake page
    return made


def test_a_visitor_s_page_reads_with_the_warm_prices_and_never_says_a_page_open(desk_scene, monkeypatch):
    """Framing 67, « Recommandation » 2 and 3: a visitor's page (no session) reads in the class of the prices kept warm
    — together at most PAGES - VIEW_ROOM = 40 a minute, the signed sessions keeping their room —, and never writes the
    presence that lowers the background; a signed session's request on the same page reads past those 40 and writes it."""
    from openinterests.orders import budget as B
    from openinterests.market import candles as cd
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    desk = s.tn.sc.service.web
    made, present = _page_reads(desk, monkeypatch), s.base / "reads" / cd.PRESENT
    #: EACH A PAGE OF ITS OWN (`from`): the same page asked again within PAGE_KEPT_S is its kept bytes, no render
    for i in range(40):
        assert _call(s.port, GET, W.ASSET_PAGE_PATH + f"?slug=coina&from={i}")[0] == 200
    assert sum(made) == B.PAGES - B.VIEW_ROOM and not present.exists()
    made.clear()
    assert _call(s.port, GET, W.ASSET_PAGE_PATH + "?slug=coina&from=signed", cookie=s.cookies["A"])[0] == 200
    assert made == [2] and present.exists()


@pytest.mark.parametrize("path", (W.ASSET_VIEW_PATH, W.PREPARE_PATH))
def test_a_signed_session_s_view_or_preparation_says_its_asset_page_open(desk_scene, monkeypatch, path):
    """Its view and its preparation as its page: the background's lower level on Testnet (`candles.PRESENT`)."""
    from openinterests.market import candles as cd
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    desk = s.tn.sc.service.web
    monkeypatch.setattr(desk, "prepare", lambda coin, changes: {"ok": True})
    monkeypatch.setattr(desk, "shown_view", lambda coin, **k: {"ok": True})
    monkeypatch.setattr(desk, "prime_display", lambda coin: None)
    _call(s.port, POST, path + ("?coin=COINA" if path == W.ASSET_VIEW_PATH else ""), cookie=s.cookies["A"],
          body={"coin": "COINA", "changes": {}})
    assert (s.base / "reads" / cd.PRESENT).exists()


def test_an_idea_s_prices_read_for_an_entry_are_admitted_at_the_reserve(desk_scene):
    """Codex adversarial review of bfbf3236: an entry's idea check read its prices past the line (`idea_dead`, counted
    after admission elsewhere). Counted before they are read: an entry's admitted at the reserve, any other counted."""
    from openinterests.orders import budget as B
    from openinterests.market import candles as cd
    desk = desk_scene.tn.sc.service.web
    cd.pacer_for(desk_scene.base, "markets-facts", clock=desk.trading.clock).take(B.MINUTE - B.RESERVE - 20, 1 << 62)
    with B.low(), pytest.raises(B.Busy):
        desk._idea_count(20)                                # its candles' inclusive end: one more than it says
    desk._idea_count(20)                                    # not an entry's: counted
