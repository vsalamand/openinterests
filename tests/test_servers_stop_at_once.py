"""A TEST'S SERVER STOPS WHEN ASKED, NOT HALF A SECOND LATER (lot C, measured on #1634's first pass, 2026-12-06: 340 s of
its 597 s were teardowns, 477 of them half a second and 99 a whole one). `socketserver`'s loop looks for its stop every
`poll_interval`, half a second by default, and `shutdown()` waits for that look: every test that serves a scene paid it at
its teardown, per server. `tests/conftest.py` makes the default look `SERVER_POLL`; an interval a caller names is kept."""
from __future__ import annotations

import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests import conftest


def _served(**serve):
    server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    threading.Thread(target=server.serve_forever, kwargs=serve, daemon=True).start()
    socket.create_connection(server.server_address).close()      # it serves: its loop is back waiting, as after a request
    time.sleep(0.05)
    return server


def _stopped_in(server) -> float:
    started = time.monotonic()
    server.shutdown()
    took = time.monotonic() - started
    server.server_close()
    return took


def test_a_server_asked_to_stop_stops_at_once():
    assert conftest.SERVER_POLL <= 0.05
    assert _stopped_in(_served()) < 0.25


def test_an_interval_a_caller_names_is_kept():
    assert _stopped_in(_served(poll_interval=0.5)) > 0.3
