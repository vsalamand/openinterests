"""THE SIGNER'S ORIGIN — trading plan, lot L1; beta Mainnet mandate rev. 3 §5, §9.1.

The agent key is born, kept and used in a page of its own origin (`OI_SIGNER_ORIGIN`, the host's one setting, as
`OI_PUBLIC_ORIGIN`): two files, `index.html` and `signer.js` (built by `scripts/signer/build.sh`, committed, its SHA-256
held by the fast suite), served with a policy that lets only our app's origin frame it and only our app's origin be
fetched. The app's origin and the network are written in the page by this server, never by a page of the app.
On this Mac, `scripts/wallet/serve_local.py` serves it on a second port; on the public host, the « Opening » of
workstream 2 (`deploy/`, ratified with Vincent)."""
from __future__ import annotations

import html
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from openinterests.account import routes

ENV = "OI_SIGNER_ORIGIN"
HERE = Path(__file__).parent
#: THE SHA-256 OF THE COMMITTED BUNDLE — the fast suite compares; a rebuilt bundle is committed with its new value
BUNDLE_SHA256 = "169ffefdd99c413b12a808a1fcbef831db6136a01ad6161575d1d88da9c6a162"


#: THIS MACHINE'S NAMES: the scenes' two ports of one host (`scripts/wallet/serve_local.py`)
LOCAL = ("localhost", "127.0.0.1")


def origin(environ=None) -> str:
    """OI_SIGNER_ORIGIN: `scheme://host[:port]`, never the app's own origin — or ValueError. Outside this machine
    (security review 2026-11-18, M3): `https`, on another host than the app's — never the app's host on another port,
    whose pages would share the signer's storage reach."""
    env = os.environ if environ is None else environ
    got, app = env.get(ENV) or "", env.get(routes.ORIGIN_ENV) or ""
    host = got.split("://", 1)[-1].split(":", 1)[0]
    apart = host in LOCAL and app.split("://", 1)[-1].split(":", 1)[0] in LOCAL or (
        got.startswith("https://") and host != app.split("://", 1)[-1].split(":", 1)[0])
    if not routes._ORIGIN.fullmatch(got) or got == app or not apart:
        raise ValueError(f"{ENV}={got!r}: the signer's own origin, scheme://host[:port], apart from the app's — https on "
                         "another host outside this machine")
    return got


def headers(app: str) -> list:
    """Only our app frames it, only our app is fetched, only its own script runs."""
    return [("Content-Security-Policy", f"default-src 'none'; script-src 'self'; connect-src {app}; "
                                        f"frame-ancestors {app}; base-uri 'none'; form-action 'none'"),
            ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"), ("Cache-Control", "no-store")]


def files(app: str, environ=None) -> dict:
    """The signer's two files, its page served for THE TRADING NETWORK (security review 2026-11-18, I4: never a setting
    of its own) — none configured, or not the desk's: ValueError, no page."""
    from openinterests.orders import relay
    net = relay.network(environ)
    if net is None:
        raise ValueError(f"{relay.ENV} is unset: no trading, no signer")
    page = (HERE / "index.html").read_text().format(app=html.escape(app),
                                                    mainnet="true" if net == "mainnet" else "false")
    return {"/": ("text/html; charset=utf-8", page.encode()),
            "/signer.js": ("text/javascript; charset=utf-8", (HERE / "signer.js").read_bytes())}


def serve(port: int, app: str) -> ThreadingHTTPServer:
    """The signer's two files on 127.0.0.1:`port`, in a daemon thread; anything else 404."""
    import threading
    served, extra = files(app), headers(app)

    class Signer(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_GET(self):
            ctype, body = served.get(self.path.split("?", 1)[0], ("text/plain", b"not found"))
            self.send_response(200 if body != b"not found" else 404)
            for k, v in [("Content-Type", ctype), ("Content-Length", str(len(body))), *extra]:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", port), Signer)
    threading.Thread(target=server.serve_forever, name="signer", daemon=True).start()
    return server
