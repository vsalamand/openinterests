#!/usr/bin/env python3
"""THE DASHBOARD'S SERVER — its static pages, and `/api/` forwarded to the
approval service's web desk (Vincent, 2026-10-04: Approve, Confirm and
Reject on the plan's page).

    python3 scripts/machine/dashboard_server.py --directory SITE --port 8787 --api 8789

Listens on 127.0.0.1 only: the SSH tunnel brings it to Vincent's phone. It
holds no key and no secret: it forwards a request's session cookie and its
press header to the desk (127.0.0.1:API), and the desk's answer back —
nothing else. The desk unreachable, the page says so and Telegram still
decides.
"""
from __future__ import annotations

import argparse
import functools
import http.client
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

FORWARDED = ("Cookie", "Content-Type", "X-OI-Decide")
RETURNED = ("Content-Type", "Set-Cookie", "Cache-Control")


class Handler(SimpleHTTPRequestHandler):
    api_port = 8789
    #: THE STRATEGY EDITOR'S PROCESS, when its port is given (`--strategies`): its own API
    strategies_port = None

    def log_message(self, fmt, *args):
        return

    def _forward(self, method):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if 0 < n <= 4096 else None
        port = (self.strategies_port if self.strategies_port and self.path.startswith("/api/strategies")
                else self.api_port)
        try:
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=120 if port == self.strategies_port else 20)
            c.request(method, self.path, body=body,
                      headers={k: self.headers[k] for k in FORWARDED if self.headers.get(k)})
            r = c.getresponse()
            data, status = r.read(), r.status
            headers = [(k, r.getheader(k)) for k in RETURNED if r.getheader(k)]
        except OSError:
            data = json.dumps({"say": "The strategy editor is not running." if port == self.strategies_port
                               else "Decisions here are unavailable now — Telegram still works."}).encode()
            status, headers = 502, [("Content-Type", "application/json")]
        self.send_response(status)
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self):
        #: EVERY PAGE REVALIDATED (Vincent, 2026-10-10: the list showed states of an older copy):
        #: the pages are re-rendered each minute, so a browser asks again each visit — a 304 when unchanged
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self._forward("GET")
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            return self._forward("POST")
        self.send_error(405)


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--directory", required=True)
    a.add_argument("--port", type=int, default=8787)
    a.add_argument("--api", type=int, default=8789)
    a.add_argument("--strategies", type=int, default=None)
    args = a.parse_args(argv)
    Handler.api_port = args.api
    Handler.strategies_port = args.strategies
    ThreadingHTTPServer(("127.0.0.1", args.port),
                        functools.partial(Handler, directory=args.directory)).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
