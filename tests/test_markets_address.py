"""MARKETS AT ITS OWN ADDRESS (Vincent, 2026-11-18, on `127.0.0.1:8787/index.html`: « tu pourras renommer ça en
/markets »): Markets is served at `/markets/`; Markets' former file `/screener.html` answers a permanent redirect to
`/markets/`, the query kept, so Telegram's older links never break. THE SITE'S ROOT AND `/index.html` LEAD TO THE HOME
since lot H1 (Home · Markets · Portfolio, D7). Every link that leads to Markets — the tab, a page's back, Search's Cancel, Telegram's « Markets › »
— names `/markets/`. The API, the data folders and the CSS do not move.

The redirect is the Watchlist's (#1409, `dashboard_server.former_section`): judged on the path the server resolves (any
spelling), before any file or account is looked up — never the file an earlier render left at the root.
"""
from __future__ import annotations

import functools
import http.client
import importlib.util
import re
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

STALE = "stale file of an earlier render"
NOW = "markets under its address"
ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location(
        "dashboard_server_markets", ROOT / "scripts" / "machine" / "dashboard_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _serve(tmp_path, monkeypatch, mode):
    if mode:
        monkeypatch.setenv("OI_ACCOUNT_MODE", mode)
    else:
        monkeypatch.delenv("OI_ACCOUNT_MODE", raising=False)
    D = _module()
    site = tmp_path / "site"
    (site / "markets").mkdir(parents=True)
    for rel in ("index.html", "screener.html"):
        (site / rel).write_text(f"<!doctype html><p>{STALE}")
    (site / "markets" / "index.html").write_text(f"<!doctype html><p>{NOW}")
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


@pytest.mark.parametrize("query", ("", "?from=3", "?a=b&c=d"))
def test_markets_former_file_leads_to_markets_and_the_root_to_the_home(server, query):
    status, location, body, _ = _get(server, "/screener.html" + query)
    assert (status, location) == (301, "/markets/" + query) and STALE not in body
    for root in ("/", "/index.html"):
        status, location, body, _ = _get(server, root + query)
        assert (status, location) == (301, "/home/") and STALE not in body


@pytest.mark.parametrize("path, to", (("//", "/home/"), ("/./", "/home/"), ("/x/../", "/home/"),
                                      ("/%69ndex.html", "/home/"), ("/./index.html", "/home/"),
                                      ("/x/../index.html", "/home/"), ("/oi.css/../index.html", "/home/"),
                                      ("/markets/../", "/home/"), ("/markets/../screener.html", "/markets/"),
                                      ("/INDEX.HTML", "/home/"), ("//screener.html", "/markets/")))
def test_a_former_address_in_any_spelling_never_reaches_an_earlier_render_s_file(server, path, to):
    """Judged on the file the server would resolve, never on the address as written: no spelling reaches what an
    earlier render left at the root."""
    status, location, body, _ = _get(server, path)
    assert (status, location) == (301, to) and STALE not in body


def test_markets_is_served_at_its_address_in_both_modes(server):
    status, location, body, _ = _get(server, "/markets/")
    assert status == 200 and location is None and NOW in body
    assert _get(server, "/markets")[:2] == (301, "/markets/")       # the folder without its slash, the base class's


def test_the_redirect_never_writes_a_header_of_its_own(server):
    status, location, _, headers = _get(server, "/screener.html?x%0d%0aSet-Cookie:%20oi=1")
    assert status == 301 and "\r" not in location and "\n" not in location and location.startswith("/markets/?x")
    assert not [k for k, _ in headers if k.lower() == "set-cookie"]


def test_the_root_asked_by_head_leads_to_the_home_and_screener_to_markets(tmp_path, monkeypatch):
    s = _serve(tmp_path, monkeypatch, None)
    try:
        assert _get(s.server_address[1], "/?from=1", "HEAD")[:2] == (301, "/home/")
        assert _get(s.server_address[1], "/screener.html?from=1", "HEAD")[:2] == (301, "/markets/?from=1")
    finally:
        s.shutdown()


def test_the_api_does_not_move(tmp_path, monkeypatch):
    s = _serve(tmp_path, monkeypatch, None)
    try:
        status, location, _, _ = _get(s.server_address[1], "/api/account/part")
        assert status == 502 and location is None
    finally:
        s.shutdown()


def test_a_market_s_former_page_leads_to_markets_at_once():
    """Telegram's older links (a market's page, until 2026-10-16): straight to `/markets/`, never through the root."""
    D = _module()
    assert D.former_address("/market/btc/") == D.former_address("/momentum-breakout/btc/") == "/markets/"


def test_markets_is_rendered_under_its_folder_and_every_link_names_it():
    """The render writes `markets/index.html`, never the root's index.html nor `screener.html`; the tab, the session
    mode's public list (`COMMON_FILES`), Search's Cancel, a page's back and the scans' redirect name `/markets/`."""
    from openinterests.app import columns, trade_view
    from openinterests.app import market_page as market, pages, ui
    from openinterests.app.ui import pages as ui_pages
    assert dict(ui.TABS)["Markets"] == "markets/"
    assert "markets/index.html" in pages.COMMON_FILES
    assert not {"index.html", "screener.html"} & set(pages.COMMON_FILES)
    files = ui_pages([], capture=None, now_ms=1_794_300_000_000, held={}, config=columns.default(), common=True)
    assert "markets/index.html" in files and not {"index.html", "screener.html"} & set(files)
    page = files["markets/index.html"]
    assert re.findall(r'<nav class="desk">.*?href="([^"]+)">Markets</a>', page) == ["markets/"]
    assert '<a class="scancel" href="markets/">Cancel</a>' in files["search.html"]
    assert 'href="markets/"' in market.head("ETH", None, back=ui.MARKETS)
    assert 'class="backbtn" href="markets/"' in trade_view.header(
        {"instrument": "ETH", "side": "long"}, "")
    assert "url=/markets/" in pages.SCREENER_OF_TODAY
    assert 'href="screener.html"' not in pages.page_strategy(1_794_300_000_000)


def test_telegram_s_markets_link_names_markets():
    from openinterests.notify import recommendations as rt
    text = rt.part_text({}, [], [], url="https://oi.example/", first=False, last=True)
    assert '<a href="https://oi.example/markets/">Markets ›</a>' in text


def test_the_render_removes_markets_former_files_an_earlier_render_left(tmp_path):
    """The root's index.html and `screener.html` are written no more: the render that writes `markets/index.html`
    removes them, nothing else touched."""
    from openinterests.app import pages
    from openinterests.app import dashboard
    site = tmp_path / "site"
    site.mkdir()
    for rel in ("index.html", "screener.html", "search.html", "journal.html"):
        (site / rel).write_text("x")
    dashboard.write_site({"markets/index.html": "now"}, site, owned=pages.FORMER)
    assert not (site / "index.html").exists() and not (site / "screener.html").exists()
    assert (site / "search.html").exists() and (site / "journal.html").exists()
    assert (site / "markets" / "index.html").read_text() == "now"


def test_the_testnet_deploy_checks_markets_the_home_and_the_root_s_redirect():
    """`scripts/deploy_testnet.sh` checks `/markets/` and `/home/` answer 200 and the root its redirect to the Home."""
    text = (ROOT / "scripts" / "deploy_testnet.sh").read_text()
    pages = re.search(r"^PAGES=\((.*)\)$", text, re.M).group(1)
    assert '"markets/"' in pages and '"home/"' in pages and '""' not in pages
    assert '"301 http://127.0.0.1:8787/home/"' in text


def test_the_capture_tool_opens_markets_at_its_address():
    import importlib.util as u
    spec = u.spec_from_file_location("capture_screens_markets", ROOT / "scripts" / "capture_screens.py")
    m = u.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert {path for name, path, _ in m.LIVE if name.startswith("markets")} == {"markets/"}


@pytest.mark.parametrize("path, canonical", (("/asset/BTC/", "/asset/btc/"), ("/asset/Btc", "/asset/btc/"),
                                             ("/asset/xyz:nvda/", "/asset/xyz-nvda/"),
                                             ("/asset/XYZ:NVDA/?from=ideas", "/asset/xyz-nvda/?from=ideas")))
def test_an_asset_s_address_in_another_spelling_leads_to_its_page(server, path, canonical):
    """The whole-product review of 2026-11-21: `/asset/BTC/` or `/asset/xyz:nvda/` answered 401 with the Connect window
    of an account's page — never the asset. Its canonical address (`ui.slug`: lower case, a builder's market « xyz-nvda »)
    by a permanent redirect, its query kept."""
    status, location, _body, _ = _get(server, path)
    assert (status, location) == (301, canonical)
