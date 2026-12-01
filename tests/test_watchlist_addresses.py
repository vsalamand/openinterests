"""THE WATCHLIST OUT OF THE INTERFACE (lot H1; `openinterests-reviews/81-trading-intelligence/RETRAIT-SURFACES.md`, §2:
« redirection permanente de toute page `/watchlist/…` vers la Home, avant le relais vers l'éditeur ; les anciennes
redirections `/strategies/*` et `/portfolio/playbook*` repointées »). Every page of the section — Ideas, Library, a
strategy's page, its Builder, its copy's, the new one's, the former Builder and its generic pages, a public profile —
and every former address under `/strategies/` answers a permanent redirect to the Home, so a bookmark, a Telegram link or
a tab left open never breaks. The API (`/api/strategies/…`), the store's folders, the code and the data do not move.

The redirect is judged on the path the server resolves (`translate_path`: any spelling of the address), by its prefix
alone, before any file, account or strategy is looked up: the same answer whether a strategy exists or not, whoever
asks, the desk and the editor down — and never the file an earlier render left under `watchlist/` or `strategies/`.
"""
from __future__ import annotations

import functools
import http.client
import importlib.util
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

STALE = "stale file of an earlier render"
HOME = "/home/"


def _module():
    spec = importlib.util.spec_from_file_location(
        "dashboard_server_watchlist", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "dashboard_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PAGES = ("", "library/", "momentum-breakout-swing/", "momentum-breakout-swing/simple/",
         "momentum-breakout-swing/duplicate/", "new/", "edit/", "preview/", "momentum-breakout-swing/edit/",
         "by/0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7/")


def _serve(tmp_path, monkeypatch, mode):
    if mode:
        monkeypatch.setenv("OI_ACCOUNT_MODE", mode)
    else:
        monkeypatch.delenv("OI_ACCOUNT_MODE", raising=False)
    D = _module()
    site = tmp_path / "site"
    for rel in PAGES:
        for top in ("strategies", "watchlist"):
            f = site / top / rel / "index.html"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f"<!doctype html><p>{STALE}")
    #: NOTHING LISTENS on the desk's nor the editor's port: a lookup would answer 503, never a redirect
    handler = type("H", (D.Handler,), {"api_port": 9, "strategies_port": 9})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture(params=(None, "session"), ids=("single", "session"))
def server(request, tmp_path, monkeypatch):
    s = _serve(tmp_path, monkeypatch, request.param)
    yield s.server_address[1]
    s.shutdown()


def _get(port, path, method="GET"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.putrequest(method, path, skip_accept_encoding=True)
    c.endheaders()
    r = c.getresponse()
    return r.status, r.getheader("Location"), r.read().decode("utf-8", "replace"), r.getheaders()


@pytest.mark.parametrize("top", ("watchlist", "strategies"))
@pytest.mark.parametrize("rel", PAGES)
@pytest.mark.parametrize("query", ("", "?followed=1", "?id=a-b&v=draft"))
def test_every_page_of_the_watchlist_and_its_former_section_leads_to_the_home(server, top, rel, query):
    status, location, body, _ = _get(server, f"/{top}/{rel}{query}")
    assert (status, location) == (301, HOME) and STALE not in body


@pytest.mark.parametrize("path", ("/watchlist", "/strategies", "/watchlist/index.html", "/strategies/index.html"))
def test_the_section_s_root_in_every_form_leads_to_the_home(server, path):
    assert _get(server, path)[:2] == (301, HOME)


@pytest.mark.parametrize("path", ("//watchlist/momentum-breakout-swing/", "/./watchlist/momentum-breakout-swing/",
                                  "/x/../watchlist/momentum-breakout-swing/", "/%77atchlist/momentum-breakout-swing/",
                                  "/watchlist%2fmomentum-breakout-swing/", "/WATCHLIST/momentum-breakout-swing/",
                                  "/watchlist//momentum-breakout-swing//", "/oi.css/../watchlist/momentum-breakout-swing/",
                                  "//strategies/momentum-breakout-swing/", "/%73trategies/momentum-breakout-swing/",
                                  "/STRATEGIES/momentum-breakout-swing/"))
def test_an_address_in_any_spelling_leads_to_the_home_never_to_an_earlier_render_s_file(server, path):
    """Judged on the file the server would resolve, never on the address as written (the security review of 93c136a0,
    the coordinator's finding on 1600495c): no spelling reaches what an earlier render left there."""
    status, location, body, _ = _get(server, path)
    assert (status, location) == (301, HOME) and STALE not in body


def test_the_redirect_says_nothing_of_whether_a_strategy_exists(server):
    """A6 lot 10: the same status, the same headers, the same empty body for a strategy rendered and one that never
    was."""
    got, never = _get(server, "/watchlist/momentum-breakout-swing/"), _get(server, "/watchlist/never-was/")
    assert got[0] == never[0] == 301 and got[2] == never[2] == "" and got[1] == never[1] == HOME
    strip = lambda hs: sorted((k, v) for k, v in hs if k not in ("Location", "Date"))
    assert strip(got[3]) == strip(never[3])


def test_an_address_never_writes_a_header_of_its_own(server):
    """An escaped line break in the address: the `Location` is the Home's, nothing of the address in a header."""
    status, location, _, headers = _get(server, "/watchlist/x%0d%0aSet-Cookie:%20oi=1/")
    assert (status, location) == (301, HOME)
    assert not [k for k, _ in headers if k.lower() == "set-cookie"]


def test_the_api_of_strategies_does_not_move(tmp_path, monkeypatch):
    """`/api/strategies/…` is the editor's API, forwarded as before — never redirected."""
    s = _serve(tmp_path, monkeypatch, None)
    try:
        status, location, body, _ = _get(s.server_address[1], "/api/strategies")
        assert status == 502 and location is None and "strategy editor" in body
    finally:
        s.shutdown()


def test_an_address_asked_by_head_leads_to_the_home_too(tmp_path, monkeypatch):
    s = _serve(tmp_path, monkeypatch, None)
    try:
        assert _get(s.server_address[1], "/watchlist/library/?followed=1", "HEAD")[:2] == (301, HOME)
        assert _get(s.server_address[1], "/strategies/library/?followed=1", "HEAD")[:2] == (301, HOME)
    finally:
        s.shutdown()


def test_the_former_playbook_leads_to_the_home():
    m = _module()
    for path in ("/portfolio/playbook", "/portfolio/playbook/", "/portfolio/playbook/index.html"):
        assert m.former_address(path) == HOME


def test_the_section_s_code_and_its_common_files_are_kept():
    """RETRAIT-SURFACES: interface only — the pages' code, their common files and their addresses inside the code kept."""
    from openinterests.app import pages, ui
    from openinterests.ideas.strategies import library
    from openinterests.app import playbook
    assert "Watchlist" not in dict(ui.TABS)
    assert library.HREF == "watchlist/library/" and playbook.COMMON == ("watchlist/", "watchlist/library/")
    assert {"watchlist/index.html", "watchlist/library/index.html"} <= set(pages.COMMON_FILES)
    assert playbook.rel_of("/watchlist/library/index.html?x") == "watchlist/library/"
    assert playbook.missing(None, "/watchlist/new/") == (404, "/watchlist/library/")


def test_the_render_removes_the_pages_an_earlier_render_left_under_the_former_folder(tmp_path):
    """The section's former folder is written no more: its pages — a strategy's, its owner's Builder, Ideas, the
    library — are removed by the render that writes the watchlist's, nothing else touched."""
    from openinterests.app import dashboard
    from openinterests.app import strategy_pages as pages
    site = tmp_path / "site"
    stale = ("strategies/index.html", "strategies/library/index.html", "strategies/a-pub/index.html",
             "strategies/a-pub/simple/index.html", "strategies/a-pub/edit/index.html")
    for rel in stale + ("portfolio/index.html", "strategies/notes.txt"):
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text("x")
    dashboard.write_site({"watchlist/index.html": "now"}, site, owned=pages.OWNED)
    assert not any((site / rel).exists() for rel in stale)
    assert (site / "portfolio/index.html").exists() and (site / "strategies/notes.txt").exists()
    assert (site / "watchlist/index.html").read_text() == "now"
