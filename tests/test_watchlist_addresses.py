"""THE WATCHLIST'S ADDRESSES FOLLOW ITS NAME (Vincent, 2026-11-18, on `/strategies/`: « tu n'as pas mis à jour l'url de
la page watchlist »): the section renamed « Watchlist » (#1408) is served under `/watchlist/` — Ideas, Library, a
strategy's page, its Builder, its copy's, the new one's, the former Builder and its generic pages — and every former
address under `/strategies/` answers a permanent redirect to the same page under `/watchlist/`, its query kept, so a
bookmark, a Telegram link or a tab left open never breaks. The API (`/api/strategies/…`), the store's folders and the
identifiers do not move.

The redirect is judged on the path the server resolves (`translate_path`: any spelling of the address), by its prefix
alone, before any file, account or strategy is looked up: the same answer whether a strategy exists or not, whoever
asks, the desk and the editor down — and never the file an earlier render left under `strategies/`.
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
NOW = "page under the watchlist"


def _module():
    spec = importlib.util.spec_from_file_location(
        "dashboard_server_watchlist", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "dashboard_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PAGES = ("", "library/", "momentum-breakout-swing/", "momentum-breakout-swing/simple/",
         "momentum-breakout-swing/duplicate/", "new/", "edit/", "preview/", "momentum-breakout-swing/edit/")


def _serve(tmp_path, monkeypatch, mode):
    if mode:
        monkeypatch.setenv("OI_ACCOUNT_MODE", mode)
    else:
        monkeypatch.delenv("OI_ACCOUNT_MODE", raising=False)
    D = _module()
    site = tmp_path / "site"
    for rel in PAGES:
        for top, text in (("strategies", STALE), ("watchlist", NOW)):
            f = site / top / rel / "index.html"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f"<!doctype html><p>{text}")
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


@pytest.mark.parametrize("rel", PAGES)
@pytest.mark.parametrize("query", ("", "?followed=1", "?id=a-b&v=draft"))
def test_every_former_address_of_the_section_leads_to_the_same_page_under_the_watchlist(server, rel, query):
    status, location, body, _ = _get(server, f"/strategies/{rel}{query}")
    assert (status, location) == (301, f"/watchlist/{rel}{query}") and STALE not in body


def test_the_section_s_former_root_without_its_slash_leads_to_the_watchlist(server):
    assert _get(server, "/strategies")[:2] == (301, "/watchlist/")
    assert _get(server, "/strategies/index.html")[:2] == (301, "/watchlist/index.html")


@pytest.mark.parametrize("path", ("//strategies/momentum-breakout-swing/", "/./strategies/momentum-breakout-swing/",
                                  "/x/../strategies/momentum-breakout-swing/", "/%73trategies/momentum-breakout-swing/",
                                  "/strategies%2fmomentum-breakout-swing/", "/STRATEGIES/momentum-breakout-swing/",
                                  "/strategies//momentum-breakout-swing//", "/oi.css/../strategies/momentum-breakout-swing/"))
def test_a_former_address_in_any_spelling_leads_to_the_watchlist_never_to_an_earlier_render_s_file(server, path):
    """Judged on the file the server would resolve, never on the address as written (the security review of 93c136a0,
    the coordinator's finding on 1600495c): no spelling reaches what an earlier render left under `strategies/`."""
    status, location, body, _ = _get(server, path)
    assert (status, location) == (301, "/watchlist/momentum-breakout-swing/") and STALE not in body


def test_the_redirect_says_nothing_of_whether_a_strategy_exists(server):
    """A6 lot 10: the answer to a strategy's address never says whether one was there — by the prefix alone, before any
    lookup: the same status, the same headers, the same empty body for a strategy rendered and one that never was."""
    got, never = _get(server, "/strategies/momentum-breakout-swing/"), _get(server, "/strategies/never-was/")
    assert got[0] == never[0] == 301 and got[2] == never[2] == ""
    assert never[1] == "/watchlist/never-was/"
    strip = lambda hs: sorted((k, v) for k, v in hs if k not in ("Location", "Date"))
    assert strip(got[3]) == strip(never[3])


def test_a_former_address_never_writes_a_header_of_its_own(server):
    """An escaped line break in the address stays escaped in the `Location`: no header written by the address."""
    status, location, _, headers = _get(server, "/strategies/x%0d%0aSet-Cookie:%20oi=1/")
    assert status == 301 and "\r" not in location and "\n" not in location and location.startswith("/watchlist/x")
    assert not [k for k, _ in headers if k.lower() == "set-cookie"]


def test_the_api_of_strategies_does_not_move(tmp_path, monkeypatch):
    """`/api/strategies/…` is the editor's API, forwarded as before — never redirected."""
    s = _serve(tmp_path, monkeypatch, None)
    try:
        status, location, body, _ = _get(s.server_address[1], "/api/strategies")
        assert status == 502 and location is None and "strategy editor" in body
    finally:
        s.shutdown()


def test_the_pages_of_the_watchlist_are_served_at_their_address_in_single_mode(tmp_path, monkeypatch):
    s = _serve(tmp_path, monkeypatch, None)
    try:
        for rel in ("", "library/"):
            status, location, body, _ = _get(s.server_address[1], f"/watchlist/{rel}")
            assert status == 200 and location is None and NOW in body
    finally:
        s.shutdown()


def test_a_former_address_asked_by_head_leads_to_the_watchlist_too(tmp_path, monkeypatch):
    s = _serve(tmp_path, monkeypatch, None)
    try:
        assert _get(s.server_address[1], "/strategies/library/?followed=1", "HEAD")[:2] == (
            301, "/watchlist/library/?followed=1")
    finally:
        s.shutdown()


def test_the_former_playbook_leads_to_the_followed_library_under_the_watchlist():
    assert _module().former_address("/portfolio/playbook/") == "/watchlist/library/?followed=1"


def test_the_section_s_tab_and_its_pages_link_under_the_watchlist():
    """The top bar's tab, Ideas · Library, and the editor's pages: their addresses are the watchlist's."""
    from openinterests.app import pages, ui
    from openinterests.research.strategies import library
    from openinterests.app import playbook
    assert dict(ui.TABS)["Watchlist"] == "watchlist/"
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
