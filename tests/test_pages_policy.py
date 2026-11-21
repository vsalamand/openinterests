"""THE STRICT CONTENT POLICY OF THE PAGES THAT SIGN (trading plan, lot L6; mandate §5; risk A1): every inline script
the asset's page runs is allowed — its own, the Markets column's read apart, the two that carry data —, never one an
injection adds; the dashboard sends the desk's policy on those pages, the report-only one on every other."""
from __future__ import annotations

import functools
import http.client
import re
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import columns, idea_list, markets_filters, policy
from openinterests.app import ui
from tests.test_profile_saved_shows_at_once import _serve, _server_module

PAGES = sorted((Path(__file__).parent / "fixtures" / "manual" / "web").glob("asset-*.html"))
SIGNER = "http://localhost:8785"


def _allowed(page: str) -> set:
    got = policy.strict(page, SIGNER)
    return set(re.findall(r"'sha256-[^']+'", got.split(";")[0]))


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.stem)
def test_every_inline_script_of_the_asset_s_page_runs(path):
    page = path.read_text()
    inline = [b for a, b in re.findall(r"<script([^>]*)>(.*?)</script>", page, re.S) if "src=" not in a]
    assert len(inline) >= 4 and all(policy._sha(b) in _allowed(page) for b in inline)
    assert policy._sha("this.style.visibility='hidden'") in _allowed(page)        # the logo's handler, on every row
    head, connect, frames = policy.strict(page, SIGNER).split("; ")
    assert head.startswith("script-src 'self' 'unsafe-hashes' 'sha256-") and "unsafe-inline" not in head
    assert "https://api.hyperliquid.xyz" in connect and "https://api.hyperliquid-testnet.xyz" in connect
    assert frames == f"frame-src 'self' {SIGNER}"


def test_the_markets_column_read_apart_runs_its_own_scripts():
    """`asset_page.PANE_JS` puts the column's scripts in once read: allowed whether or not the page carries them."""
    allowed = _allowed("")
    for body in (markets_filters.SCRIPT, columns.SCRIPT, columns.PANE_SCRIPT, idea_list.SCRIPT):
        assert policy._sha(body) in allowed


@pytest.mark.parametrize("body", (
    "alert(1)",
    'window.oiNow={"a":1};alert(1);' + ui.SEED_GUARD,
    "window.oiNow=alert(1);" + ui.SEED_GUARD,
    'oiTimeframes(document.getElementById("oichart"),document.getElementById("oitf"),{}),alert(1));',
    'oiTimeframes(document.getElementById("oichart"),document.getElementById("oitf"),alert(1));',
    "window.oiNow={};" + ui.SEED_GUARD + "alert(1)",
    "window.oiNow={}" + ";alert(1)//".ljust(len(ui.SEED_GUARD) + 1),          # its data JSON, its words around not ours
))
def test_a_script_an_injection_adds_never_runs(body):
    page = PAGES[0].read_text().replace("<body>", f"<body><script>{body}</script>", 1)
    assert policy._sha(body) not in _allowed(page) and not policy.ours(body)


def _get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request("GET", path)
    r = c.getresponse()
    r.read()
    return r


def test_the_dashboard_sends_the_desk_s_policy_and_reports_only_elsewhere(tmp_path):
    srv = _server_module()

    class Desk(BaseHTTPRequestHandler):
        def log_message(self, *a):
            return

        def do_GET(self):
            data = b"<!doctype html>live"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            if "settings" in self.path:
                self.send_header("Content-Security-Policy", "script-src 'self'")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    (tmp_path / "markets").mkdir()
    (tmp_path / "markets" / "index.html").write_text("markets")
    desk = _serve(Desk)
    site = _serve(functools.partial(type("H", (srv.Handler,), {"api_port": desk.server_port}), directory=str(tmp_path)))
    try:
        signs, other, plain = (_get(site.server_port, p) for p in ("/portfolio/settings/", "/portfolio/risk/", "/markets/"))
        assert sorted(signs.headers.get_all("Content-Security-Policy")) == sorted([srv.FRAMING[0][1], "script-src 'self'"])
        assert signs.getheader("Content-Security-Policy-Report-Only") is None
        for r in (other, plain):
            assert r.getheader("Content-Security-Policy-Report-Only").startswith("script-src 'self';")
            assert r.headers.get_all("Content-Security-Policy") == [srv.FRAMING[0][1]]
    finally:
        site.shutdown()
        desk.shutdown()


def test_an_asset_s_page_rendered_now_runs_every_inline_script_the_visitor_s_one_included(tmp_path):
    """Codex review of 20d1edaf: the visitor's script in every page's head (`ui.VISITOR_JS`), refused by the asset's
    strict policy, left the Portfolio tab flashing there. Rendered now, never only the pinned references."""
    from tests.test_asset_page import scene
    page = scene(tmp_path).desk.asset_page("avax")
    inline = [b for a, b in re.findall(r"<script([^>]*)>(.*?)</script>", page, re.S) if "src=" not in a]
    assert ui.VISITOR_BODY in inline
    assert all(policy._sha(b) in _allowed(page) for b in inline), [b[:60] for b in inline
                                                                    if policy._sha(b) not in _allowed(page)]
