"""MARKETS M2 IN A REAL BROWSER (cadrage `openinterests-reviews/77-trade-like-a-machine/v2/build/M2/`, validated by Vincent
on 2026-12-01): the themes' tabs switch in place and are kept; what the script draws is what the server writes next; a
theme changed says « Edited » and « Reset view » gives it back; on a phone, the column chips — a tap shows a column, the
open one's ▾ opens « Edit this column »; the search passes over the floor, never a column's condition; an Outlook tile's
address opens its theme, its universe and its column; back from an asset, the rows and the scroll as they were; the list
never reorders under the finger; a market without a logo shows its initial."""
from __future__ import annotations

import json
import re
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest

from openinterests.app import columns, ui
from tests.ports import free_port
from tests.test_markets_columns_browser import ICON, SVG, browser  # noqa: F401
from tests.price_scene import priced
from tests.test_markets_themes import BASES, CAP, FACTS, T, mk

pytestmark = pytest.mark.part_unwaited


class Scene:
    """Markets rendered from the setting kept in `root`, served with the desk's endpoints."""

    def __init__(self, tmp_path, *, cap=CAP, facts=FACTS, bases=BASES):
        from openinterests.app.web_decide import Desk
        self.root, self.site = tmp_path / "root", tmp_path / "site"
        self.root.mkdir()
        self.site.mkdir()
        self.cap, self.facts, self.bases = cap, facts, bases
        self.desk = Desk.__new__(Desk)
        self.desk.service = type("S", (), {"_momentum": self.root})()
        self.desk.clock = lambda: T / 1000
        self.render()

    def render(self) -> str:
        files = ui.pages([], capture=self.cap, now_ms=T, held={}, bases=self.bases, config=columns.load(self.root),
                         extra=self.facts)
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
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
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


def _open(browser, url, width=1280, icons=True):
    p = browser.new_page(viewport={"width": width, "height": 900 if width >= 900 else 844})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    if icons:
        p.route(ICON, lambda r: r.fulfill(status=200, content_type="image/svg+xml", body=SVG))
    p.goto(url)
    return p


def _until(cond, seconds=5):
    end = time.time() + seconds
    while not cond():
        assert time.time() < end, "never true"
        time.sleep(0.05)


def _many(n=80):
    """`n` liquid gainers: more rows than a column's first fifty."""
    cap = dict(CAP, ctx=dict(CAP["ctx"], **{f"C{i:02d}": ["1000000", "10", "10", "0.00001", "50000000"] for i in range(n)}))
    facts = dict(FACTS, markets=dict(FACTS["markets"], **{f"C{i:02d}": mk(1 + i / 10) for i in range(n)}))
    cap, _ = priced(cap, {}, facts["markets"])
    return cap, facts


def test_back_from_an_asset_the_rows_and_the_scroll_are_kept(tmp_path, browser):
    cap, facts = _many()
    scene = Scene(tmp_path, cap=cap, facts=facts)
    #: MOVERS (formerly Overview, framing 93-markets-levels): its Gainers, the eighty rows
    columns.save_view(scene.root, "movers")
    scene.render()
    p = _open(browser, scene.serve(), width=390)
    p.click('#oichips [data-ct="0"]')
    #: THE NEXT FIFTY LOADED AT THE LIST'S END, THEN THE PLACE
    p.evaluate("window.scrollTo(0,document.body.scrollHeight)")
    p.wait_for_function("document.querySelectorAll('.rd.ph [data-coin]').length>50")
    p.evaluate("window.scrollTo(0,3600)")
    p.wait_for_timeout(400)
    y = p.evaluate("window.scrollY")
    assert y > 3000
    p.reload()
    p.wait_for_function("document.querySelectorAll('.rd.ph [data-coin]').length>50")
    _until(lambda: abs(p.evaluate("window.scrollY") - y) < 4)
    assert p.get_attribute(".rd.ph", "data-col") == "0"
    #: THE COLUMN'S LINE STAYS ON TOP AND NAMES IT
    assert p.is_visible(".rd.ph .chd.stuck .mct") and p.inner_text(".rd.ph .chd .mct") == "Gainers"


# -- the reviews of 417617ff (code and product, 2026-12-01) ----------------------------------------------------------
