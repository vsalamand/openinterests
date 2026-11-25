"""A PAGE WHILE THE DESK RESTARTS — Mainnet, 2026-11-25 14:27:35Z: the approval service restarting took about 20 s to
listen; meanwhile the asset's page (`GET /asset/btc/?from=1`, a page navigation) got the dashboard's raw JSON 502
`{"say": "Decisions here are unavailable now — Telegram still works."}` as a whole page (`dashboard_server._forward`'s
fallback for an unreachable desk). Now a page navigation gets a page — the minute's file where there is one, else a
page that asks for itself again in a few seconds —, never JSON; an API call keeps its JSON answer."""
from __future__ import annotations

import functools
import http.client
import importlib.util
import json
import socket
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest


def _closed_port() -> int:
    """A port nothing listens on: the desk restarting."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def front(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "dashboard_server", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "dashboard_server.py")
    D = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(D)
    site = tmp_path / "site"
    (site / "portfolio" / "settings").mkdir(parents=True)
    (site / "portfolio" / "settings" / "index.html").write_text("<!doctype html><p>the minute's Settings")
    (site / "oi.css").write_text("body{}")
    handler = type("H", (D.Handler,), {"api_port": _closed_port(), "strategies_port": None})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(method, path, mode="single"):
        monkeypatch.setenv(D.MODE_ENV, mode)
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=10)
        c.request(method, path, body=b"{}" if method == "POST" else None,
                  headers={"Content-Type": "application/json"} if method == "POST" else {})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read().decode("utf-8", "replace")
    yield ask
    server.shutdown()


@pytest.mark.parametrize("path,mode", [("/asset/btc/?from=1", "single"), ("/asset/btc/?from=1", "session"),
                                       ("/asset/xyz-nvda/", "session"), ("/portfolio/settings/", "session")])
def test_a_page_while_the_desk_restarts_is_a_page_that_asks_again(front, path, mode):
    status, headers, body = front("GET", path, mode)
    assert status == 503 and headers["Content-Type"].startswith("text/html"), (status, headers, body[:200])
    assert '<meta http-equiv="refresh"' in body and "Decisions here are unavailable" not in body
    assert int(headers["Retry-After"]) <= 5 and headers["Cache-Control"] == "no-store"
    with pytest.raises(ValueError):
        json.loads(body)


def test_a_page_with_its_minute_s_file_still_gets_it(front):
    """« Single » mode: the minute's render of Settings, as before (`_forward`'s `fallback`)."""
    status, _headers, body = front("GET", "/portfolio/settings/", "single")
    assert status == 200 and "the minute's Settings" in body


@pytest.mark.parametrize("method,path", [("GET", "/api/asset/view?coin=BTC"), ("POST", "/api/asset/prepare"),
                                         ("GET", "/api/page/asset?slug=btc")])
def test_an_api_call_while_the_desk_restarts_keeps_its_json(front, method, path):
    status, headers, body = front(method, path)
    assert status == 502 and headers["Content-Type"] == "application/json"
    assert json.loads(body) == {"say": "Decisions here are unavailable now — Telegram still works."}
