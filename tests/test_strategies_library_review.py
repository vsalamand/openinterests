"""STRATEGIES, LOT 4 — THE INDEPENDENT REVIEW'S DEFECTS (2026-11-13, 3/5), each its counter-case: a copy's page missing
after Save, an archive unseen until the minute's render, routes that wrote a platform strategy, a Save that wrote over an
archive or a newer version, an inactive strategy followed without a word, the Playbook's size, the screener's double,
the wraps at 400 px, a confirmation closed by the minute's reload."""
from __future__ import annotations

import functools
import http.client
import importlib.util
import json
import re
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.research import ideas
from openinterests.research.strategies import editor, library, picker, playbook, store
from tests.test_strategies_library import FIELDS, NOW, _copy

ROOT = Path(__file__).parents[1]


@pytest.fixture
def root(tmp_path):
    ideas.install(tmp_path, now_iso=NOW)
    return tmp_path


def _serve(handler):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def _call(port, method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    data = json.dumps(body).encode() if body is not None else None
    c.request(method, path, body=data, headers={"Content-Type": "application/json", "X-OI-Decide": "1"})
    r = c.getresponse()
    return r.status, r.read()


def _store(root) -> dict:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted((root / store.ROOT_NAME).rglob("*")) if p.is_file()}


# -- BLOCKER 1 and IMPORTANT 2: the pages, at once ---------------------------------------------------------------------

def test_a_copy_s_page_and_the_library_exist_right_after_save_through_the_dashboard(root, tmp_path):
    """Counter-case: Duplicate → Save sent the user to /strategies/<id>/, a 404 until the minute's render."""
    ident = _copy(root)
    page = editor.page(root, f"/strategies/{ident}/")
    assert page and "Spot bid · Breakout (copy)" in page and f'href="strategies/{ident}/simple/">Edit' in page
    assert f'data-sid="{ident}"' in editor.page(root, "/strategies/")
    assert editor.page(root, f"/strategies/{ident}/simple/") and editor.page(root, "/strategies/nothing-here/") is None
    #: THE DASHBOARD ASKS THE EDITOR FIRST, the minute's file otherwise (the editor down, or no such page)
    spec = importlib.util.spec_from_file_location("srv", ROOT / "scripts/machine/dashboard_server.py")
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    api = _serve(editor.handler(editor.Editor(root)))
    site = tmp_path / "site"
    (site / "strategies" / "x" / "edit").mkdir(parents=True)
    (site / "strategies" / "x" / "edit" / "index.html").write_text("former builder")
    handler = type("H", (srv.Handler,), {"strategies_port": api.server_port})
    dash = _serve(functools.partial(handler, directory=str(site)))
    try:
        status, body = _call(dash.server_port, "GET", f"/strategies/{ident}/")
        assert status == 200 and "Spot bid · Breakout (copy)" in body.decode()
        assert _call(dash.server_port, "GET", "/strategies/x/edit/") == (200, b"former builder")    # never the editor's
        assert _call(dash.server_port, "GET", "/strategies/nothing-here/")[0] == 404                 # the file, absent
    finally:
        dash.shutdown()
        api.shutdown()


def test_archive_and_restore_show_at_once_on_the_library_and_the_strategy_s_page(root):
    """Counter-case: after Archive or Restore the strategy left both lists until the minute's render, and its old page
    still offered Edit, Archive and Delete."""
    ident = _copy(root)
    editor.Editor(root).archive(ident)
    lib = editor.page(root, "/strategies/")
    assert f'data-sid="{ident}"' in lib.split('class="slib" data-list="archived"')[1]
    assert f'data-sid="{ident}"' not in lib.split('class="slib" data-list="archived"')[0]
    page = editor.page(root, f"/strategies/{ident}/")
    assert 'data-act="restore"' in page and ">Edit<" not in page and 'data-act="archive"' not in page
    editor.Editor(root).restore(ident)
    assert f'data-sid="{ident}"' in editor.page(root, "/strategies/").split('class="slib" data-list="archived"')[0]


# -- IMPORTANT 3: every route that writes is the owner's, checked before any write ---------------------------------------

def test_every_route_that_writes_a_platform_strategy_is_refused_before_any_write(root):
    """Counter-case: /rename on a platform strategy wrote its name, then answered an error; /edit, /save, /discard,
    /restore, /scan checked nothing."""
    api = _serve(editor.handler(editor.Editor(root)))
    bodies = {"rename": {"name": "Taken over"}, "simple": {"name": "Spot bid · Breakout", "fields": FIELDS},
              "edit": {"op": "noop"}, "scan": {}}
    try:
        for verb in sorted(editor.OWNED):
            before = _store(root)
            status, body = _call(api.server_port, "POST", f"/api/strategies/spot-bid-breakout/{verb}", bodies.get(verb, {}))
            assert (status, "only its owner" in json.loads(body)["say"]) == (422, True), verb
            assert _store(root) == before, verb
        assert _call(api.server_port, "POST", "/api/strategies/spot-bid-breakout/unfollow", {})[0] == 200   # anyone's
    finally:
        api.shutdown()
    assert store.name(root, "spot-bid-breakout") == "Spot bid · Breakout"


# -- IMPORTANT 4: a Save checks everything before writing anything ----------------------------------------------------

def test_a_save_over_an_archive_or_a_newer_version_writes_nothing_and_says_why(root):
    """Counter-case: a second tab's Save after the archive wrote version 2, then answered « an archived strategy cannot
    be observed »."""
    e = editor.Editor(root)
    ident = _copy(root)
    e.archive(ident)
    before = _store(root)
    with pytest.raises(editor.Refused, match="archived"):
        e.simple(ident, {"name": store.name(root, ident), "fields": dict(FIELDS, candles="4"), "active": True, "base": 1})
    assert _store(root) == before
    e.restore(ident)
    assert e.simple(ident, {"name": store.name(root, ident), "fields": dict(FIELDS, candles="4"), "base": 1})["version"] == 2
    before = _store(root)
    with pytest.raises(editor.Refused, match="changed elsewhere since you opened it .version 2.: reload"):
        e.simple(ident, {"name": store.name(root, ident), "fields": dict(FIELDS, candles="5"), "base": 1})
    assert _store(root) == before and store.draft(root, ident) is None
    page = playbook.builder(root, ident)
    assert '"version": 2' in page and "base:D.version" in page


# -- IMPORTANT 5: an inactive strategy followed says it gives no idea ----------------------------------------------------

def test_a_followed_inactive_strategy_says_it_gives_no_idea(root):
    ident = _copy(root)
    assert editor.Editor(root).follow(ident) == {"id": ident, "followed": True, "active": False}
    html = library.playbook(root)
    row = html.split(f'data-sid="{ident}"')[1].split('class="slr"')[0]
    assert "Inactive · no ideas" in row
    assert "Inactive · no ideas" not in html.split('data-sid="short-build-up-breakdown"')[1].split('class="slr"')[0]
    assert "Inactive · no ideas until it is switched on" in library.JS


# -- conformity (S2, S3) and the minor ones ------------------------------------------------------------------------------

def test_the_playbook_size_is_the_profile_s_max_loss_and_the_builder_s_size_row_unchanged(root):
    from openinterests.research.momentum_breakout import profile
    from openinterests.research.strategies import builder_simple
    assert library.size_words(root) == "Your risk settings"
    profile.write_risk(root, "usd", "9.65", at_ms=0)
    assert library.size_words(root) == "Profile · $9.65" and "Profile · $9.65" in library.playbook(root)
    assert "Profile · $9.65" in playbook.fiche(root, "spot-bid-breakout")              # one size, said alike (S3)
    assert 'row("size","Size","Your risk settings",null,true)' in builder_simple.SCRIPT


def test_a_comparison_never_breaks_and_an_open_confirmation_holds_the_minute_s_refresh():
    level = {"element": "m.level", "params": {"level": "EMA 20 · 1D"}, "comparison": "above", "values": ["0"]}
    assert picker.words(level).endswith("> 0 %")
    assert 'box.setAttribute("data-still","")' in playbook.FICHE_JS and 'box.removeAttribute("data-still")' in playbook.FICHE_JS
    assert ".scond .prow{display:block}" in playbook.CSS                              # the label over its value, 400 px
    assert "Already in" in __import__("openinterests.research.strategies.builder_simple", fromlist=["x"]).SCRIPT


@pytest.mark.render
@pytest.mark.journey
def test_duplicate_then_save_lands_on_the_copy_s_page_and_the_screener_refuses_a_double(root):
    """The journey: a platform strategy's page, Duplicate, the screener — RSI added, added again: « Already in », once —,
    each card's markets now, Save: the copy's page, at once."""
    import os
    from http.server import SimpleHTTPRequestHandler
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import ui
    site = root / "site"
    for k, v in ui.assets().items():
        (site / k).parent.mkdir(parents=True, exist_ok=True)
        (site / k).write_text(v)
    API = editor.handler(editor.Editor(root))

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(site), **k)

        def log_message(self, *a):
            return

        def _api(self, method):
            if self.path == "/api/strategies/counts" and method == "POST":
                n = int(self.headers.get("Content-Length") or 0)
                items = json.loads(self.rfile.read(n) or b"{}").get("items") or []
                data = json.dumps({"counts": [[1, 2] for _ in items]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                return self.wfile.write(data)
            api = API.__new__(API)
            api.rfile, api.wfile, api.headers, api.path = self.rfile, self.wfile, self.headers, self.path
            api.request_version, api.requestline, api.command = self.request_version, self.requestline, method
            api.client_address, api.server, api.close_connection = self.client_address, self.server, True
            getattr(api, "do_" + method)()

        def do_GET(self):
            if self.path.startswith("/api/"):
                return self._api("GET")
            page = editor.page(root, self.path) if self.path.startswith("/strategies/") else None
            if page is None:
                return super().do_GET()
            data = page.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            return self._api("POST")
    srv = _serve(H)
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
            p.goto(base + "/strategies/spot-bid-breakout/")
            p.click('.pbact a[href="strategies/spot-bid-breakout/duplicate/"]')
            p.wait_for_selector("#bcancel")
            p.wait_for_function("document.querySelectorAll('#bcrit .kcnt').length===2 && "
                                "[...document.querySelectorAll('#bcrit .kcnt')].every(s=>s.textContent==='1 of 2 markets now')")
            p.click('[data-addto="context"]')
            p.click('[data-pk="m:rsi"] [data-pkadd]')
            p.click('[data-pk="m:rsi"] [data-pkadd]')
            assert p.inner_text('[data-pk="m:rsi"] .pcnt') == "Already in"
            p.click("#bsx")
            assert p.locator("#bcrit .kcard[data-card]").count() == 3
            p.click("#bsave")
            p.wait_for_url(re.compile(r"/strategies/spot-bid-breakout-copy/$"))
            assert "Spot bid · Breakout (copy)" in p.inner_text(".ptitle") and p.is_visible('.pbact a:text("Edit")')
            b.close()
    finally:
        srv.shutdown()
    assert store.owns(root, "spot-bid-breakout-copy") and len(store.versions(root, "spot-bid-breakout-copy")) == 1
