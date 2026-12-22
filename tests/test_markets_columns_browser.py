"""MARKETS' COLUMNS IN A REAL BROWSER (manual trade process mandate, revision 6, §0quinquies.1 to .5, lot 5): the page's
script redraws exactly what the server wrote; each gesture — order, window, filter, a combined and named column,
« + Column », Remove — is kept on the server through the desk, and the next render writes what the script drew.
Hyperliquid unreachable: the scene's figures only."""
from __future__ import annotations

import json
import os
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from openinterests.app import columns
from openinterests.app import ui
from tests.test_markets_columns import BASES, CAP, FACTS
from tests.ports import free_port



#: THEIR MARKETS IS THE ACCOUNT'S OWN RENDER, NO COMMON PAGE (plan A3, lot 2): read at once as it opens, never waited
pytestmark = pytest.mark.part_unwaited


class Scene:
    """The site's Markets rendered from the configuration kept in `root`, served with the desk's endpoint."""

    def __init__(self, tmp_path, *, kept=True):
        from openinterests.app.web_decide import Desk
        self.root, self.site = tmp_path / "root", tmp_path / "site"
        self.root.mkdir()
        self.site.mkdir()
        #: A PROFILE THAT KEPT THE FORMER DEFAULT SET AND AN EMPTY BAR: its « My columns » (metrics mandate §1.5) — one
        #: that kept nothing opens on Levels (`tests/test_markets_views_browser.py`)
        if kept:
            #: « MY COLUMNS » RETIRED (M2): the same set kept as the user's own Movers (formerly Overview)
            columns.save_views(self.root, {"view": "movers", "custom": {"movers": {"columns": [
                dict(c) for c in columns.DEFAULT]}}}, at_ms=1)
            #: AN EMPTY BAR KEPT SINCE THE FLOOR (M2): the user's, never given the floor again
            columns.save_scope(self.root, {"tf": "24h", "types": [], "where": []}, at_ms=1)
        self.desk = Desk.__new__(Desk)
        self.desk.service = type("S", (), {"_momentum": self.root})()
        self.desk.clock = lambda: CAP["t_ms"] / 1000
        self.delay = 0                              # the network's round trip, seconds (two quick taps, review of L3)
        self.render()

    def keep_scope(self, scope, *, at_ms=2) -> dict:
        """ANOTHER SAVE OF THE BAR, BUILT ON THE VERSION KEPT — as the desk's would be: the scene keeps a bar since metrics
        lot C (2da1addd), and a save naming no version over it is refused as older (`columns.Stale`)."""
        return columns.save_scope(self.root, dict(scope, v=columns.load(self.root)["scope_v"]), at_ms=at_ms)

    def keep_columns(self, cols, *, at_ms=2) -> dict:
        """ANOTHER SAVE OF « MY COLUMNS », BUILT ON THE VERSION KEPT: the columns alone — a document naming the views
        (`custom`, as `columns.load` and `columns.default` return since metrics lot C) is the views' save instead."""
        kept = columns.load(self.root)
        return columns.save(self.root, {"view": kept["view"], "custom": dict(kept["custom"], **{kept["view"]: {
            "columns": [dict(c) for c in cols]}}), "views_v": kept.get("views_v")},
                            at_ms=at_ms)

    def render(self) -> str:
        files = ui.pages([], capture=CAP, now_ms=CAP["t_ms"], held={}, bases=BASES, config=columns.load(self.root),
                         extra=FACTS)
        for k, v in files.items():
            (self.site / k).parent.mkdir(parents=True, exist_ok=True)
            (self.site / k).write_text(v)
        return files["markets/index.html"]

    def serve(self):
        scene = self

        class H(SimpleHTTPRequestHandler):
            def __init__(self, *a, **k):
                super().__init__(*a, directory=str(scene.site), **k)

            def log_message(self, *a):
                return

            def do_GET(self):
                if self.path.startswith("/api/markets/columns"):
                    data = json.dumps({"ok": True, **columns.load(scene.root)}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    return self.wfile.write(data)
                return super().do_GET()

            def do_POST(self):
                import time
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                time.sleep(scene.delay)
                code, out = (scene.desk.set_scope(body) if self.path.endswith("/api/markets/scope")
                             else scene.desk.set_columns(body))
                data = json.dumps(out).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        port = free_port()
        self.server = ThreadingHTTPServer(("127.0.0.1", port), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{port}/markets/"


@pytest.fixture
def browser():
    """A real Chromium for the test that asks for one: only such a test skips where Playwright is missing (the fast
    lane), never the module's other tests."""
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
        yield b
        b.close()


#: EVERY MARKET'S ICON ANSWERED AS HYPERLIQUID ANSWERS ONE IT HAS (main 195d20ea, proof 46191541804: ten browser tests
#: failed): with icons refused, the shared script's fallback (`ui.LOGO_JS`, c1608a0e — a builder's market whose icon is
#: refused takes the same ticker's on another dex) rewrites each dex row's image in the browser (`src`, `data-oi-first`,
#: `data-oi-try`), and the board no longer reads as the markup the server wrote. Production's own icons load, and a
#: redraw's images are refused and rewritten alike, so the guarantee compared here — the script redraws exactly what
#: the server wrote — is the markup's, never the network's; the fallback itself is proven by
#: `tests/test_market_logo.py::test_a_builder_s_market_asks_the_same_ticker_on_another_dex_in_turn`.
ICON = re.compile(r"^https://app\.hyperliquid\.xyz/coins/[^/?#]+\.svg$")
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8"/></svg>'


def _answer_icons(p):
    """Every route outside the scene refused, Hyperliquid's icons served (a route added later is asked first)."""
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(ICON, lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=SVG))


def _open(browser, url, width=1280, query=""):
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.set_default_timeout(8000)
    _answer_icons(p)
    #: THE PAGE'S CLOCK AT THE CAPTURE'S: on today's date the page would call it late
    p.add_init_script(f"{{const d=Date.now;const o={CAP['t_ms']}-d();Date.now=()=>d()+o;}}")
    p.goto(url + query)
    return p


def _board(p) -> str:
    """The table as the browser holds it; a logo hidden by its own error (Hyperliquid unreachable here) aside."""
    return re.sub(r' style="visibility: hidden;"', "", p.evaluate("document.getElementById('oitable').innerHTML"))


def _settled(p):
    """Every save of the page answered (a change is shown at once, kept when its answer comes: review of L3)."""
    p.wait_for_function("!oiColumns.saving()&&!(window.oiFilters&&oiFilters.busy())")


def test_the_script_redraws_exactly_what_the_server_wrote(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    #: A DEX'S MARKET AMONG THEM, ITS ICON SHOWN: the fallback never rewrote what is compared
    p.wait_for_function("(()=>{const i=document.querySelector('#oitable tr:has(.dex) img.logo');"
                        "return !!i&&i.complete&&i.naturalWidth>0})()")
    before = _board(p)
    p.evaluate("oiColumns.draw()")
    assert _board(p) == before and before.count("<tr data-net") > 0
    assert "data-oi-" not in before


def test_an_open_menu_is_never_closed_by_the_minute(tmp_path, browser):
    """Vincent's test (2026-11-03): « au bout d'un moment, quand j'ouvre un filtre ou une colonne, la window se ferme
    toute seule » — a custom column lost. The page's minute refresh waits while a menu is open."""
    import datetime
    scene = Scene(tmp_path)
    url = scene.serve()
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    _answer_icons(p)
    p.clock.install(time=datetime.datetime.fromtimestamp(CAP["t_ms"] / 1000, datetime.timezone.utc))
    p.goto(url)
    p.evaluate("window.oiSamePage = 1")
    p.click('#oifilters [data-g="add"]')
    p.wait_for_selector(".cpop")
    index = scene.site / "markets" / "index.html"
    index.write_text(index.read_text().replace('<div class="oi-markets">', '<div class="oi-markets"><!-- the next minute -->', 1))
    p.clock.run_for(62_000)
    p.wait_for_timeout(800)
    assert p.evaluate("window.oiSamePage") == 1 and p.locator(".cpop").count() == 1


def test_a_reading_chosen_from_another_reading_is_that_reading_alone(tmp_path, browser):
    """Review of 817a2ece: on a list that is a reading (« OI rising as price rises »), choosing another carried the first
    one's conditions into it (« price above 0 » and « price below 0 »): an empty list for good."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), query="?theme=positioning&col=0")
    p.click('.mls [aria-pressed="true"]')
    p.locator(".cpop .mit", has_text="Signal").click()
    p.locator(".cpop .mit", has_text=p.evaluate("oiColumns.name({name:'OI rising as price falls'})")).click()
    _settled(p)
    kept = columns.load(scene.root)["custom"]["positioning"]["columns"][0]
    want = columns.clean_columns({"columns": [dict(columns._readings.answer_column("OI rising as price falls"),
                                                   name="OI rising as price falls",
                                                   reading="OI rising as price falls")]})["columns"][0]
    assert kept.get("reading") == "OI rising as price falls", kept
    assert kept.get("where") == want.get("where"), kept
