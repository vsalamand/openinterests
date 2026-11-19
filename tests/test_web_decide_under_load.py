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
