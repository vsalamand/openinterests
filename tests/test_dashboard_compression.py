"""THE PAGES TRAVEL COMPRESSED (Vincent, 2026-11-04: « optimise … le poids des pages »): Markets weighs 805 KB and an
asset's page 720 KB, almost all of it the columns' figures as JSON — text that gzip divides by about ten. The
dashboard's server compresses what a browser accepts compressed: its static pages and the desk's answers it forwards;
a page unchanged still answers 304."""
from __future__ import annotations

import gzip
import importlib.util
import json
import socket
import threading
from email.utils import formatdate
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("dashboard_server", ROOT / "scripts" / "machine" / "dashboard_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


BIG = json.dumps({"facts": {f"C{i}": {"v": {"oi|": i * 1.5, "price_change|24h": -i / 7}} for i in range(4000)}})


class Desk(BaseHTTPRequestHandler):
    def log_message(self, *a):
        return

    def do_GET(self):
        data = BIG.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def _serve(tmp_path):
    m = _script()
    site = tmp_path / "site"
    site.mkdir()
    (site / "markets").mkdir()
    (site / "markets" / "index.html").write_text("<!doctype html><title>Markets</title>" + BIG)
    (site / "tiny.html").write_text("<p>x</p>")
    api = _port()
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", api), Desk).serve_forever, daemon=True).start()
    m.Handler.api_port = api
    port = _port()
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), partial(m.Handler, directory=str(site))).serve_forever,
                     daemon=True).start()
    return f"http://127.0.0.1:{port}", site


def _get(url, **headers):
    """Through http.client, as the server itself talks to the desk (urllib is sealed in this suite)."""
    import http.client
    from urllib.parse import urlsplit
    u = urlsplit(url)
    c = http.client.HTTPConnection(u.hostname, u.port, timeout=10)
    c.request("GET", u.path + (f"?{u.query}" if u.query else ""), headers=headers)
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read()


def test_a_page_and_an_answer_travel_compressed_when_the_browser_accepts_it(tmp_path):
    base, site = _serve(tmp_path)
    for path, original in (("/markets/", (site / "markets" / "index.html").read_bytes()), ("/api/asset/view?coin=BTC", BIG.encode())):
        status, headers, body = _get(base + path, **{"Accept-Encoding": "gzip, deflate, br"})
        assert status == 200 and headers.get("Content-Encoding") == "gzip" and "Accept-Encoding" in headers.get("Vary", "")
        assert gzip.decompress(body) == original and len(body) * 5 < len(original)
        status, headers, body = _get(base + path)                                   # a client that does not accept it
        assert status == 200 and "Content-Encoding" not in headers and body == original


def test_a_page_unchanged_still_answers_304_and_a_small_one_is_sent_as_it_is(tmp_path):
    base, site = _serve(tmp_path)
    since = formatdate((site / "markets" / "index.html").stat().st_mtime + 1, usegmt=True)
    status, _h, body = _get(base + "/markets/", **{"Accept-Encoding": "gzip", "If-Modified-Since": since})
    assert status == 304 and body == b""
    status, headers, body = _get(base + "/tiny.html", **{"Accept-Encoding": "gzip"})
    assert status == 200 and "Content-Encoding" not in headers and body == b"<p>x</p>"


def test_a_browser_gone_before_its_answer_is_written_leaves_no_traceback(tmp_path):
    """MAINNET, 2026-11-25 14:54:01: a visitor navigated away while the dashboard forwarded an asset view — `BrokenPipeError`
    in `_forward`'s write, printed as a traceback in the journal among the real errors. The browser is gone: nothing to
    send, the connection closed, nothing printed."""
    m = _script()
    h = m.Handler.__new__(m.Handler)

    class Gone:
        def write(self, _data):
            raise BrokenPipeError(32, "Broken pipe")
    for err in (BrokenPipeError, ConnectionResetError):
        class G(Gone):
            def write(self, _data, err=err):
                raise err()
        h.wfile, h.close_connection = G(), False
        h._send_body(b"{}")
        assert h.close_connection is True
