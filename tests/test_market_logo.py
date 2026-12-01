"""A MARKET'S IMAGE IS HYPERLIQUID'S, BY HYPERLIQUID'S OWN NAME FOR IT (Vincent, 2026-11-27: « beaucoup d'images
d'assets manquent, notamment sur la page Markets »). Hyperliquid names a thousand-unit market's icon after its token
(its app, `config` bundle: `e.startsWith("k") && !e.startsWith("km:") ? e.slice(1) : e`): `kPEPE` is drawn from
`PEPE.svg`, `kPEPE.svg` answers its app's HTML page. Every image a page draws by the market's name and refused — the
server's rows, Markets' and the pane's scripts — is asked again by Hyperliquid's in the pages' shared script
(`ui.LOGO_JS`); the pinned pages untouched."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from openinterests.app import ui
from tests.test_asset_page import browser  # noqa: F401 — the fixture

BASE = "https://app.hyperliquid.xyz/coins/"
CASES = [("kPEPE", "PEPE"), ("kBONK", "BONK"), ("BTC", "BTC"), ("xyz:NVDA", "xyz:NVDA"), ("km:US500", "km:US500"),
         ("KAITO", "KAITO")]


def test_the_shared_script_names_it_as_hyperliquid_does():
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    fn = re.search(r"function oiLogoName\(c\)\{.*?\}\n", ui.LOGO_JS, re.S).group(0)
    coins = [c for c, _ in CASES]
    out = subprocess.run([node, "-e", fn + f"console.log(JSON.stringify({json.dumps(coins)}.map(oiLogoName)))"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [n for _, n in CASES]
    assert ui.LOGO_JS in ui.assets()[ui.SCRIPT_FILE]


SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8"/></svg>'


@pytest.mark.render
def test_an_image_a_script_drew_by_the_market_s_name_is_asked_again_by_hyperliquid_s(browser):
    """As Hyperliquid answers: `PEPE.svg` an image, `kPEPE.svg` its app's HTML page. An image drawn as `ui.logo` and
    `columns.SCRIPT` draw it — its own handler hiding a failed image — shows PEPE's, failed before the shared script ran or
    drawn after it; an image Hyperliquid has under no name stays hidden as before."""
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            if self.path == "/":
                body, kind = PAGE.encode(), "text/html"
            elif self.path in ("/coins/PEPE.svg", "/coins/BTC.svg"):
                body, kind = SVG, "image/svg+xml"
            else:
                body, kind = b"<!doctype html><title>app</title>", "text/html"
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    img = (f'<img class="logo" id="{{0}}" src="{base}/coins/{{1}}.svg" alt="" '
           """onerror="this.style.visibility='hidden'">""")
    PAGE = ("<!doctype html><body>" + img.format("early", "kPEPE") + img.format("none", "kNOPE")
            + img.format("btc", "BTC") + f"<script>{ui.LOGO_JS}</script>"
            + "<script>document.body.insertAdjacentHTML('beforeend'," + json.dumps(img.format("late", "kPEPE")) + ")</script>")
    p = browser.new_page()
    p.goto(base + "/")
    shown = "id => { const i = document.getElementById(id); return i.complete && i.naturalWidth > 0 && i.style.visibility !== 'hidden'; }"
    for one in ("early", "late", "btc"):
        p.wait_for_function(shown, arg=one, timeout=5000)
    assert p.get_attribute("#late", "src").endswith("/coins/PEPE.svg")
    #: NONE SERVED: ITS INITIAL (M2, Vincent's remark on MRNA, AVGO, BE — a hole read as missing)
    p.wait_for_selector("span#none.logo.lt")
    assert p.inner_text("#none") == "N"
    p.close()
    srv.shutdown()


#: AN ICON HYPERLIQUID DOES NOT SERVE FOR A BUILDER'S MARKET, THE SAME TICKER'S ON ANOTHER DEX (Vincent, 2026-11-27 « ok
#: go »: about twelve of the 46 Markets icons still empty after #1556 — `io:NVDA` drawn from `xyz:NVDA.svg`): the names
#: asked in turn after the market's own refused — Hyperliquid's name for it, the builder `xyz`'s, then its own dex's
NAMES = [("io:NVDA", ["xyz:NVDA", "NVDA"]), ("xyz:NVDA", ["NVDA"]), ("flx:kPEPE", ["xyz:kPEPE", "PEPE"]),
         ("kPEPE", ["PEPE"]), ("BTC", []), ("km:US500", ["xyz:US500", "US500"])]


def test_a_builder_s_market_asks_the_same_ticker_on_another_dex_in_turn():
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    fns = "".join(re.search(rf"function {f}\(c\)\{{.*?\}}\n(?=\S)", ui.LOGO_JS, re.S).group(0)
                  for f in ("oiLogoName", "oiLogoNames"))
    coins = [c for c, _ in NAMES]
    out = subprocess.run([node, "-e", fns + f"console.log(JSON.stringify({json.dumps(coins)}.map(oiLogoNames)))"],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [n for _, n in NAMES]


@pytest.mark.render
def test_an_image_refused_is_drawn_from_the_same_ticker_on_another_dex(browser):  # noqa: F811
    """`io:NVDA.svg` refused, `xyz:NVDA.svg` served: NVDA's icon shown; `io:SOLX` refused on `xyz` too, Hyperliquid's own
    `SOLX.svg` shown; a ticker no dex has shows its initial (M2)."""
    served = {"/coins/xyz:NVDA.svg", "/coins/SOLX.svg"}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            path = self.path.replace("%3A", ":")
            if self.path == "/":
                body, kind = PAGE.encode(), "text/html"
            elif path in served:
                body, kind = SVG, "image/svg+xml"
            else:
                body, kind = b"<!doctype html><title>app</title>", "text/html"
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    img = (f'<img class="logo" id="{{0}}" src="{base}/coins/{{1}}.svg" alt="" '
           """onerror="this.style.visibility='hidden'">""")
    PAGE = ("<!doctype html><body>" + img.format("nvda", "io:NVDA") + img.format("solx", "io:SOLX")
            + img.format("none", "io:NOPE") + f"<script>{ui.LOGO_JS}</script>")
    p = browser.new_page()
    p.goto(base + "/")
    shown = "id => { const i = document.getElementById(id); return i.complete && i.naturalWidth > 0 && i.style.visibility !== 'hidden'; }"
    for one in ("nvda", "solx"):
        p.wait_for_function(shown, arg=one, timeout=5000)
    assert p.get_attribute("#nvda", "src").endswith("/coins/xyz:NVDA.svg")
    assert p.get_attribute("#solx", "src").endswith("/coins/SOLX.svg")
    #: A TICKER NO DEX HAS: ITS INITIAL (M2), never a hole
    p.wait_for_selector("span#none.logo.lt")
    assert p.inner_text("#none") == "N"
    p.close()
    srv.shutdown()
