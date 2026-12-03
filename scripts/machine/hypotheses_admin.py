#!/usr/bin/env python3
"""THE ADMIN'S HYPOTHESIS REGISTRY — the registry and each hypothesis's page (A1, validated by Vincent on 2026-11-30,
night: `openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`) — and THE ENGINE SETTINGS, read only
(A2's Consultation, `app/admin_engine.py`; Vincent, 2026-12-02: « ok vas y »), served to the operators only.

    OI_NETWORK=testnet python scripts/machine/hypotheses_admin.py    # http://127.0.0.1:8792/hypotheses/, /engine/

WHO REACHES IT: whoever holds an SSH key of the machine — the operators —, through the tunnel
(`deploy/dashboard-tunnel.sh` on Testnet; on Mainnet `ssh -L 9792:127.0.0.1:9792`). It listens on 127.0.0.1 ONLY, a
fixed address, never a setting: its port is its network's (`PORTS`, the unit's `OI_NETWORK`; Mainnet's the Testnet one
plus 1000, as every Mainnet port, `deploy/mainnet/units.py`); no Caddy site, no public port, no other service forwards
to it. It answers a request named for this machine's loopback only (its `Host`):
a page of another site, in the operator's browser, that rebinds its own name to 127.0.0.1 is refused.

WHAT IT DOES: GET and HEAD, nothing else — it reads the files the hypotheses' passes write under `OI_MOMENTUM_DIR`
(the registry, the views, the selection lines, the kept candles) and the engine's version in force, and draws them; it writes nothing, holds no key (it
refuses to start next to one), sends no message and places no order.
"""
from __future__ import annotations

import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.app import admin_engine as ae  # noqa: E402
from openinterests.app import admin_hypotheses as ah  # noqa: E402
from openinterests.ideas import hypotheses_pass as hp  # noqa: E402
from openinterests.ideas import hypothesis_registry as hr  # noqa: E402
from openinterests.ideas import system_rules  # noqa: E402
from openinterests.market import kept_candles  # noqa: E402
from openinterests.simulation.pilot import PilotRefusal, refuse_keys  # noqa: E402

#: THE ONE ADDRESS IT LISTENS ON — the loopback, never a setting — AND ITS PORT BY NETWORK, never a setting either
#: (Trade Signals on Mainnet, openinterests-reviews 81, DECISIONS-2026-11-30.md, 2026-12-01: Mainnet's the Testnet one
#: plus 1000, as `deploy/mainnet/units.py` renders every Mainnet port; `deploy/mainnet-env.sh`, LOCAL_PORTS, checks it
#: on the loopback)
HOST = "127.0.0.1"
PORTS = {"testnet": 8792, "mainnet": 9792}
#: THE NAMES A REQUEST MAY CARRY IN ITS `Host`: this machine's loopback (the tunnel brings the operator's own)
LOOPBACK = {"127.0.0.1", "localhost", "[::1]"}
#: THE QUERY THE REGISTRY READS, nothing else kept
QUERY = ("period", "q", "side", "scenario", "state", "reason", "version", "selection", "all")
HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
           "Referrer-Policy": "no-referrer",
           "Content-Security-Policy": ("default-src 'self'; script-src 'self' 'unsafe-inline'; "
                                       "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                                       "font-src https://fonts.gstatic.com; img-src 'self' data: https://app.hyperliquid.xyz; "
                                       "connect-src https://api.hyperliquid.xyz; frame-ancestors 'none'; "
                                       "form-action 'self'; base-uri 'self'")}


def host_allowed(value: "str | None") -> bool:
    """A `Host` naming this machine's loopback, any port (the tunnel may bring it to another): nothing else."""
    if not value:
        return False
    m = re.fullmatch(r"(\[[0-9a-fA-F:]+\]|[^:\[\]]+)(?::(\d{1,5}))?", value.strip())
    return bool(m) and m.group(1).lower() in LOOPBACK


def answer(root: Path, path: str, *, now_ms: int) -> tuple:
    """`(status, content type, body)` for a GET of `path` (its query included)."""
    parts = urlsplit(path)
    route = parts.path
    if route in ("/", ""):
        return 302, ah.BASE, b""
    if route == "/" + ah.STYLE_FILE or route == "/" + ah.chart.LIBRARY_FILE:
        files = ah.assets()
        kind = "text/css" if route.endswith(".css") else "application/javascript"
        return 200, f"{kind}; charset=utf-8", files[route[1:]].encode()
    if route == ah.BASE:
        q = {k: v for k, v in parse_qsl(parts.query) if k in QUERY}
        try:
            hyps = hr.hypotheses(root)
        except OSError:
            hyps = None                                   # NOT READ: said, never an empty registry
        known = (root / hp.SELECTION).exists() or not hyps
        body = ah.registry_page(hyps, now_ms=now_ms, q=q, views=hp.views_doc(root), known=known)
        return 200, "text/html; charset=utf-8", ah.frame("Hypotheses", body).encode()
    if route == ae.BASE:
        #: THE VERSION THE PASSES JUDGE WITH, read as they read it — refused, said, never a value guessed
        try:
            rules = hp.rules_in_force()
        except system_rules.RulesRefusal as exc:
            return 503, "text/html; charset=utf-8", ah.frame(ae.TITLE, ae.refused(exc), active=ae.BASE).encode()
        try:
            hyps = hr.hypotheses(root)
        except OSError:
            hyps = None                                   # NOT READ: said, never zero
        body = ae.page(rules, hyps, hp.views_doc(root), now_ms=now_ms)
        return 200, "text/html; charset=utf-8", ah.frame(ae.TITLE, body, active=ae.BASE).encode()
    if route.startswith(ah.BASE):
        identity = unquote(route[len(ah.BASE):])
        try:
            hyps = hr.hypotheses(root)
        except OSError:
            return 503, "text/html; charset=utf-8", ah.frame("Hypotheses", '<div class="cempty">Registry not read</div>').encode()
        x = hyps.get(identity)
        if x is None:
            return 404, "text/html; charset=utf-8", ah.frame("Hypotheses", ah.not_found(identity)).encode()
        candles = kept_candles.stored(root, x["coin"], "4h")
        q = {k: v for k, v in parse_qsl(parts.query) if k in QUERY}
        body = ah.hypothesis_page(x, candles=candles, now_ms=now_ms, known=(root / hp.SELECTION).exists(), q=q)
        return 200, "text/html; charset=utf-8", ah.frame(ah.ui.short(x["coin"]), body).encode()
    return 404, "text/plain; charset=utf-8", b"Not found"


def handler_for(root: Path, clock=time.time):
    class Handler(BaseHTTPRequestHandler):
        server_version = "oi-admin"
        sys_version = ""

        def log_message(self, fmt, *args):
            sys.stderr.write("admin: " + (fmt % args) + "\n")

        def _send(self, status, kind, body, head_only=False):
            self.send_response(status)
            if status in (301, 302):
                self.send_header("Location", kind)
                kind = "text/plain; charset=utf-8"
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            for k, v in HEADERS.items():
                self.send_header(k, v)
            self.end_headers()
            if not head_only:
                self.wfile.write(body)

        def _get(self, head_only):
            if not host_allowed(self.headers.get("Host")):
                return self._send(421, "text/plain; charset=utf-8", b"Misdirected request", head_only)
            try:
                status, kind, body = answer(root, self.path, now_ms=int(clock() * 1000))
            except Exception as exc:                      # noqa: BLE001 — said, never a page half drawn
                self.log_message("render failed: %r", exc)
                status, kind, body = 500, "text/plain; charset=utf-8", b"Not available"
            self._send(status, kind, body, head_only)

        def do_GET(self):
            self._get(False)

        def do_HEAD(self):
            self._get(True)

        def _refused(self):
            self._send(405, "text/plain; charset=utf-8", b"Read only")

        do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _refused
    return Handler


def address(environ) -> tuple:
    """`(HOST, its network's port)`: the network the unit declares (`OI_NETWORK`), else PilotRefusal — never a default."""
    net = environ.get("OI_NETWORK", "")
    if net not in PORTS:
        raise PilotRefusal(f"OI_NETWORK is {net!r}: neither testnet nor mainnet")
    return HOST, PORTS[net]


def main(argv=None, environ=None, serve=True) -> int:
    argv = sys.argv[1:] if argv is None else argv
    environ = os.environ if environ is None else environ
    try:
        if argv:
            raise PilotRefusal("no argument: the address is fixed, the root is OI_MOMENTUM_DIR")
        refuse_keys(dict(environ))
        if not environ.get("OI_MOMENTUM_DIR"):
            raise PilotRefusal("missing ['OI_MOMENTUM_DIR']")
        host, port = address(environ)
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    server = ThreadingHTTPServer((host, port), handler_for(Path(environ["OI_MOMENTUM_DIR"])))
    print(f"hypotheses admin: http://{host}:{port}{ah.BASE}", file=sys.stderr)
    if serve:
        server.serve_forever()
    server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
