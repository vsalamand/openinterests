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
from tests.test_account_routes import POST, _call, desk_scene, sdk_types  # noqa: F401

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
def test_a_ticket_past_the_entries_line_is_not_read_past_the_pages_share_it_is(desk_scene, monkeypatch, full):
    """§4.3, the read budget (`orders.budget`; the simulated load, L1: 25 tickets filled the minute alone; Vincent's
    objection to #1445, O1, and the architecture review's G1): a ticket's reads are a page's — under the entries' line,
    else not read: answered, nothing drawn, the page keeping the ticket it shows. NEVER BOUNDED BY THE PAGES' SHARE
    (framing 66, « Décision du 2026-11-23, 18h », after the second pass on this mechanism: « les lectures d'un ticket ne
    sont bornées que par la ligne des entrées, jamais par la part des pages »): that share full, the ticket read."""
    from openinterests.orders import budget as B
    from openinterests.market import candles as cd
    s = desk_scene
    monkeypatch.setenv(R.MODE_ENV, R.SESSION)
    monkeypatch.setenv(R.NO_TRADER_ENV, "1")
    desk, read = s.tn.sc.service.web, []
    monkeypatch.setattr(desk.service, "_reader", desk.trading.budget.reader(lambda body: read.append(body) or {}))
    ticket = {"type": "userAbstraction", "user": "0x" + "a1" * 20}           # what the ticket reads of the account
    monkeypatch.setattr(desk, "prepare", lambda coin, changes: desk.service._reader(ticket))
    if full == "the entries' line":
        cd.pacer_for(s.base, "markets-facts", clock=desk.trading.clock).take(B.MINUTE - B.RESERVE, 1 << 62)
    else:
        desk.trading.budget.pages.take(B.PAGES, 1 << 62)
    status, text = _call(s.port, POST, W.PREPARE_PATH, cookie=s.cookies["A"], body={"coin": "COINA",
                                                                                     "changes": {"kind": "market"}})
    if full == "the entries' line":                        # not read: answered, nothing drawn
        assert (status, json.loads(text), read) == (200, {"ok": True}, [])
    else:                                                   # read (its answer, the stub's)
        assert status == 200 and ticket in read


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
