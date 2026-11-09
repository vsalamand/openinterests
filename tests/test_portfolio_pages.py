"""PORTFOLIO'S FOUR VIEWS AND THE FORMER ADDRESSES (Portfolio mandate §1.1, lot A): Positions at /portfolio/, History,
Risk and Playbook under it, one bar of views; /positions.html, /journal.html, /profile/capital/ and /strategies/ answer
301 to their view — before any file an earlier render left there —, the Builder's own addresses under /strategies/
untouched; the render leaves a page that sends on at each former address, and no in-app link leads to one."""
from __future__ import annotations

import functools
import http.client
import importlib.util
import re
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import portfolio_page, ui

ROOT = Path(__file__).parents[1]


def _server_module():
    spec = importlib.util.spec_from_file_location("srv", ROOT / "scripts/machine/dashboard_server.py")
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    return srv


@pytest.mark.parametrize("path, view", [
    ("/positions.html", "/portfolio/"), ("/journal.html", "/portfolio/history/"),
    ("/performance.html", "/portfolio/history/"), ("/profile/capital", "/portfolio/risk/"),
    ("/profile/capital/", "/portfolio/risk/"), ("/profile/capital/index.html", "/portfolio/risk/"),
    ("/strategies", "/portfolio/playbook/"), ("/strategies/", "/portfolio/playbook/"),
    ("/strategies/index.html", "/portfolio/playbook/"), ("/positions.html?x=1", "/portfolio/")])
def test_each_former_page_leads_to_its_view(path, view):
    assert _server_module().former_address(path) == view


@pytest.mark.parametrize("path", ["/strategies/momentum/edit/", "/strategies/edit/?id=x", "/strategies/preview/",
                                  "/strategies/x/v2/", "/portfolio/", "/profile/notifications/", "/journal.htmlx"])
def test_the_builder_s_addresses_and_the_views_are_not_moved(path):
    assert _server_module().former_address(path) is None


def test_the_server_answers_301_before_a_file_left_at_the_former_address(tmp_path):
    srv = _server_module()
    (tmp_path / "positions.html").write_text("stale")
    (tmp_path / "strategies" / "x" / "edit").mkdir(parents=True)
    (tmp_path / "strategies" / "x" / "edit" / "index.html").write_text("builder")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(srv.Handler, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def get(path):
            c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            c.request("GET", path)
            r = c.getresponse()
            return r.status, r.getheader("Location"), r.read()
        assert get("/positions.html")[:2] == (301, "/portfolio/")
        assert get("/strategies/")[:2] == (301, "/portfolio/playbook/")
        assert get("/strategies/x/edit/") == (200, None, b"builder")
    finally:
        server.shutdown()


def test_a_view_has_portfolio_lit_and_its_views_bar():
    page = portfolio_page.page("History", "<p>x</p>")
    assert '<a class="on" href="portfolio/">Portfolio</a>' in page
    bar = re.search(r'<nav class="pviews">(.*?)</nav>', page).group(1)
    assert re.findall(r'<a class="(on)?" href="([^"]+)">(\w+)</a>', bar) == [
        ("", "portfolio/", "Positions"), ("on", "portfolio/history/", "History"), ("", "portfolio/risk/", "Risk"),
        ("", "portfolio/playbook/", "Playbook")]
    assert portfolio_page.file_of("Positions") == "portfolio/index.html"


def test_the_former_pages_send_on_to_their_view():
    assert 'url=/portfolio/risk/"' in portfolio_page.former("profile/capital/index.html")
    assert 'url=/portfolio/history/"' in portfolio_page.former("performance.html")


def test_the_render_writes_the_four_views_and_the_former_pages(tmp_path):
    from openinterests.research.momentum_breakout import profile_page, trades
    from openinterests.research.strategies import pages as strategy_pages
    files = trades.pages([], root=None, capture=None, marks={}, account=None, address=None)
    files.update(profile_page.render(tmp_path, address=None, strategy_dexes=(), now_ms=0))
    files.update(strategy_pages.render(None))
    for view in ("Positions", "History", "Risk", "Playbook"):
        assert '<nav class="pviews">' in files[portfolio_page.file_of(view)], view
    for former, view in portfolio_page.FORMER.items():
        assert f'url={portfolio_page.HREFS[view]}"' in files[former], former
    assert "Capital and risk</div>" not in files["portfolio/risk/index.html"] and 'class="backbtn"' not in files[
        "portfolio/risk/index.html"]


def test_no_in_app_link_leads_to_a_former_address():
    src = ROOT / "src" / "openinterests" / "research"
    for f in list((src / "momentum_breakout").glob("*.py")) + list((src / "strategies").glob("*.py")):
        text = f.read_text()
        assert not re.search(r'href="(positions|journal|performance)\.html"|, "journal\.html", f\)|href="strategies/"'
                             r'|href="profile/capital/"', text), f.name
