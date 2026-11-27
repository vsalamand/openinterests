"""A MARKET'S IMAGE IS HYPERLIQUID'S, BY HYPERLIQUID'S OWN NAME FOR IT (Vincent, 2026-11-27: « beaucoup d'images
d'assets manquent, notamment sur la page Markets »). Hyperliquid names a thousand-unit market's icon after its token
(its app, `config` bundle: `e.startsWith("k") && !e.startsWith("km:") ? e.slice(1) : e`): `kPEPE` is drawn from
`PEPE.svg`, `kPEPE.svg` answers its app's HTML page. The server's rows ask that name (`ui.logo_url`); the rows a page's
script draws (Markets, the asset's pane) are asked again by it in the pages' shared script (`ui.LOGO_JS`)."""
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


@pytest.mark.parametrize("coin, name", CASES)
def test_the_server_s_logo_asks_hyperliquid_s_name(coin, name):
    assert f'src="{BASE}{name}.svg"' in ui.logo(coin)
    assert ui.logo_url(coin) == f"{BASE}{name}.svg"


def test_the_shared_script_names_it_as_the_server_does():
    node = shutil.which("node")
    if node is None:
        pytest.skip("no node")
    fn = re.search(r"function oiLogoName\(c\)\{.*?\}\n", ui.LOGO_JS, re.S).group(0)
    coins = [c for c, _ in CASES]
    out = subprocess.run([node, "-e", fn + f"console.log(JSON.stringify({json.dumps(coins)}.map(oiLogoName)))"],
                         capture_output=True, text=True, check=True).stdout
    assert [BASE + n + ".svg" for n in json.loads(out)] == [ui.logo_url(c) for c in coins]
    assert ui.LOGO_JS in ui.assets()[ui.SCRIPT_FILE]


SVG = b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8"/></svg>'


@pytest.mark.render
def test_an_image_a_script_drew_by_the_market_s_name_is_asked_again_by_hyperliquid_s(browser):
    """As Hyperliquid answers: `PEPE.svg` an image, `kPEPE.svg` its app's HTML page. The row drawn as `columns.SCRIPT`
    draws it — its own handler hiding a failed image — shows PEPE's, before and after the shared script runs; an image
    Hyperliquid has under no name stays hidden as before."""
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
    p.wait_for_timeout(300)
    assert p.evaluate("getComputedStyle(document.getElementById('none')).visibility") == "hidden"
    p.close()
    srv.shutdown()
