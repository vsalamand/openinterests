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
        #: that kept nothing opens on Overview (`tests/test_markets_views_browser.py`)
        if kept:
            #: « MY COLUMNS » RETIRED (M2): the same set kept as the user's own Overview
            columns.save_views(self.root, {"view": "overview", "custom": {"overview": {"columns": [
                dict(c) for c in columns.DEFAULT]}}}, at_ms=1)
            #: AN EMPTY BAR KEPT SINCE THE FLOOR (M2): the user's, never given the floor again
            columns.save_scope(self.root, {"tf": "24h", "types": [], "where": []}, at_ms=columns.FLOOR_SINCE_MS + 1)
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
#: `tests/test_market_logo.py::test_an_image_refused_is_drawn_from_the_same_ticker_on_another_dex`.
ICON = re.compile(r"^https://app\.hyperliquid\.xyz/coins/[^/?#]+\.svg$")
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8"/></svg>'


def _answer_icons(p):
    """Every route outside the scene refused, Hyperliquid's icons served (a route added later is asked first)."""
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(ICON, lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=SVG))


def _open(browser, url, width=1280):
    p = browser.new_page(viewport={"width": width, "height": 900})
    _answer_icons(p)
    p.goto(url)
    return p


def _board(p) -> str:
    """The board as the browser holds it; a logo hidden by its own error (Hyperliquid unreachable here) aside."""
    return re.sub(r' style="visibility: hidden;"', "", p.evaluate("document.querySelector('.board').innerHTML"))


def _kept(root) -> list:
    """The columns of the theme kept (M2: « My columns » retired, the user's own Overview in its place)."""
    return columns.view_columns(columns.load(root))


def _server_board(scene) -> str:
    return re.search(r'<div class="board">(.*?)</div><script id="oidata"', scene.render(), re.S).group(1)


def _settled(p):
    """Every save of the page answered (a change is shown at once, kept when its answer comes: review of L3)."""
    p.wait_for_function("!oiColumns.saving()&&!(window.oiFilters&&oiFilters.busy())")


def _same_as_the_server(p, scene):
    """What the script drew, parsed by the browser, against the server's next render parsed by the same browser."""
    _settled(p)
    drawn = _board(p)
    q = p.context.browser.new_page()
    q.route(re.compile(r".*"), lambda r: r.abort())
    q.route(ICON, lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=SVG))
    q.set_content(f'<div class="board">{_server_board(scene)}</div>')
    #: THE PHONE'S COLUMN (`ph`) IS THE DEVICE'S CHOICE — a gesture's column (M2), the server's its landing: compared apart
    strip = lambda x: x.replace('class="rd ph"', 'class="rd"')                 # noqa: E731
    assert strip(drawn) == strip(_board(q))
    q.close()


def test_the_script_redraws_exactly_what_the_server_wrote(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    #: A DEX'S MARKET AMONG THEM, ITS ICON SHOWN: the fallback never rewrote what is compared
    p.wait_for_function("(()=>{const i=document.querySelector('.board .row.cr:has(.dex) img.logo');"
                        "return !!i&&i.complete&&i.naturalWidth>0})()")
    before = _board(p)
    p.evaluate("oiColumns.draw()")
    assert _board(p) == before and before.count('class="row cr"') > 0
    assert "data-oi-" not in before


def test_each_gesture_is_kept_on_the_server_and_rendered_alike(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    #: THE ORDER: Funding rate % lowest first → highest first
    p.click('[data-col="3"] [data-act="order"]')
    p.wait_for_selector('[data-col="3"] [aria-label="Highest first"]')
    _settled(p)
    assert _kept(scene.root)[3]["order"] == "highest"
    _same_as_the_server(p, scene)
    #: FUNDING'S UNIT, a header's only menu (global filters, D1: the period is the bar's timeframe)
    assert p.locator('[data-act="window"]').count() == 1
    p.click('[data-col="3"] [data-act="window"]')
    p.click('.cpop [data-w="%/8h"]')
    p.wait_for_selector('[data-col="3"] .dd:text("%/8h")')
    _settled(p)
    _same_as_the_server(p, scene)
    #: THE FILTER: Volume % at least 50 — outlined, three markets dropped
    p.click('[data-col="1"] [data-act="filter"]')
    p.click('.cpop [data-op="at_least"]')
    p.fill(".cpop .pv", "50")
    p.click(".cpop .pgo")
    p.wait_for_selector('[data-col="1"] .cbtn.on')
    _settled(p)
    assert _kept(scene.root)[1]["filter"] == {"op": "at_least", "v": ["50"]}
    assert re.findall(r'data-coin="([^"]+)"', p.inner_html('[data-col="1"]')) == ["WIF"]
    _same_as_the_server(p, scene)
    #: A COMBINED COLUMN, NAMED
    p.click('[data-col="1"] [data-act="menu"]')
    p.click(".cpop .padd")
    p.select_option(".cpop .cond .co", "below")
    p.fill(".cpop .cond .pv", "0")
    p.fill(".cpop .pname", "Squeeze watch")
    p.click(".cpop .pgo")
    p.wait_for_selector('[data-col="1"] .ctn:text("Squeeze watch")')
    _settled(p)
    assert p.inner_text('[data-col="1"] .chd2 .cmeta') == "Volume %"
    _same_as_the_server(p, scene)
    #: REMOVE, then « + COLUMN », offered only under four columns (M2: « restons à 4 colonnes max »)
    assert p.locator('[data-act="add"]').count() == 0
    p.click('[data-col="3"] [data-act="menu"]')
    p.click(".cpop .pdel")
    p.wait_for_selector('[data-col="3"]', state="detached")
    _settled(p)
    _same_as_the_server(p, scene)
    p.click('[data-act="add"]')
    p.click(".cpop .pgo")
    p.wait_for_selector('[data-col="3"]')
    _settled(p)
    assert _kept(scene.root)[3]["metric"] == "price_change" and p.locator('[data-act="add"]').count() == 0
    _same_as_the_server(p, scene)


def test_a_refusal_keeps_the_menu_open_and_says_why(tmp_path, browser):
    scene = Scene(tmp_path)
    kept = columns.load(scene.root)
    p = _open(browser, scene.serve())
    p.click('[data-col="1"] [data-act="filter"]')
    p.fill(".cpop .pv", "a lot")
    p.click(".cpop .pgo")
    p.wait_for_selector(".cpop .psay:not(:empty)")
    _settled(p)
    assert "number" in p.inner_text(".cpop .psay") and columns.load(scene.root) == kept


@pytest.mark.journey
def test_a_phone_shows_one_column_and_its_chips_switch_them(tmp_path, browser):
    """On a phone, one column; every column of the theme in chips above it (M2, Vincent 2026-11-30: « sur mobile on ne
    comprend pas qu'on peut changer de colonne »), the open one's ▾ its editor, a sheet. The column chosen is kept on the
    device, reload included (D3, Vincent 2026-11-13: « après un choix explicite, conserve-le »)."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), width=400)
    shown = lambda: [i for i in range(4) if p.is_visible(f'[data-col="{i}"]')]      # noqa: E731
    assert shown() == [0] and not p.is_visible('[data-act="add"]')
    p.click('#oichips [data-ct="3"]')
    p.wait_for_selector('#oichips .on[data-ct="3"]')
    assert shown() == [3]
    p.click('#oichips [data-ct="3"]')
    assert p.inner_text(".cpop.sheet .ph3") == "Column"
    assert p.evaluate("getComputedStyle(document.querySelector('.cpop')).position") == "fixed"
    p.reload()
    assert shown() == [3]


def test_a_source_chosen_in_the_menu_is_kept_and_read_again(tmp_path, browser):
    """§0quinquies.12 (independent review of UX-M2, objection 1): Funding rate % on Binance — chosen in the column's
    menu among the sources that give it, saved on the server, its values Binance's, the server's next render the
    same; Coinbase, which does not give funding, not offered (2026-12-01: never a disabled button)."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('[data-col="3"] [data-act="menu"]')
    assert not p.locator('.cpop [data-src="Coinbase"]').count() and not p.is_disabled('.cpop [data-src="Binance"]')
    p.click('.cpop [data-src="Binance"]')
    p.click(".cpop .pgo")
    p.wait_for_function("() => !document.querySelector('.cpop')")
    _settled(p)
    assert _kept(scene.root)[3]["source"] == "Binance"
    assert re.findall(r'data-coin="([^"]+)"', p.inner_html('[data-col="3"]')) == ["BTC", "WIF"]
    _same_as_the_server(p, scene)
    p.reload()
    p.click('[data-col="3"] [data-act="menu"]')
    assert p.get_attribute('.cpop [data-src="Binance"]', "class") == "on"

def test_an_open_menu_is_never_closed_by_the_minute(tmp_path, browser):
    """Vincent's test (2026-11-03): « au bout d'un moment, quand j'ouvre un filtre ou une colonne, la window se ferme
    toute seule » — a custom column lost. The page's minute refresh waits while a menu is open."""
    scene = Scene(tmp_path)
    url = scene.serve()
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.clock.install()
    p.goto(url)
    p.evaluate("window.oiSamePage = 1")
    p.click('[data-col="1"] [data-act="menu"]')
    p.wait_for_selector(".cpop")
    _settled(p)
    index = scene.site / "markets" / "index.html"
    index.write_text(index.read_text().replace('<div class="board">', '<div class="board"><!-- the next minute -->', 1))
    p.clock.run_for(62_000)
    p.wait_for_timeout(800)
    assert p.evaluate("window.oiSamePage") == 1 and p.locator(".cpop").count() == 1
