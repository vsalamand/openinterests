"""PORTFOLIO AND THE PAGES OF ITS MENU, AND THE FORMER ADDRESSES (Portfolio mandate rev. 3 §1.1): Portfolio at
/portfolio/, Risk, Trade journal, Playbook and Settings under it, each with its way back; /positions.html, /journal.html, /profile/capital/ and /watchlist/ answer
301 to their view — before any file an earlier render left there —, the Builder's own addresses under /watchlist/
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

from openinterests.app import portfolio_page, ui

ROOT = Path(__file__).parents[1]


def _server_module():
    spec = importlib.util.spec_from_file_location("srv", ROOT / "scripts/machine/dashboard_server.py")
    srv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(srv)
    return srv


@pytest.mark.parametrize("path, view", [
    ("/positions.html", "/portfolio/"), ("/journal.html", "/portfolio/journal/"),
    ("/performance.html", "/portfolio/journal/"), ("/profile/capital", "/portfolio/risk/"),
    ("/profile/capital/", "/portfolio/risk/"), ("/profile/capital/index.html", "/portfolio/risk/"),
    ("/positions.html?x=1", "/portfolio/")])
def test_each_former_page_leads_to_its_view(path, view):
    assert _server_module().former_address(path) == view


#: `/watchlist/` IS THE STRATEGIES LIBRARY AGAIN (framing 61, lot 4): never moved to the Playbook
@pytest.mark.parametrize("path", ["/watchlist/momentum/edit/", "/watchlist/edit/?id=x", "/watchlist/preview/",
                                  "/watchlist/x/v2/", "/portfolio/", "/profile/notifications/", "/journal.htmlx",
                                  "/strategies", "/watchlist/", "/watchlist/index.html"])
def test_the_builder_s_addresses_and_the_views_are_not_moved(path):
    assert _server_module().former_address(path) is None


def test_the_server_answers_301_before_a_file_left_at_the_former_address(tmp_path):
    srv = _server_module()
    (tmp_path / "positions.html").write_text("stale")
    (tmp_path / "watchlist" / "x" / "edit").mkdir(parents=True)
    (tmp_path / "watchlist" / "x" / "edit" / "index.html").write_text("builder")
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(srv.Handler, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def get(path):
            c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            c.request("GET", path)
            r = c.getresponse()
            return r.status, r.getheader("Location"), r.read()
        assert get("/positions.html")[:2] == (301, "/portfolio/")
        #: THE WATCHLIST OUT OF THE INTERFACE (lot H1): every page of it, a file there or not, 301 to the Home
        assert get("/watchlist/")[:2] == (301, "/home/")
        assert get("/watchlist/x/edit/") == (301, "/home/", b"")
    finally:
        server.shutdown()


def test_a_page_of_the_menu_has_portfolio_lit_its_way_back_and_its_title():
    page = ui.shell("Trade journal", "Portfolio", portfolio_page.frame("Trade journal", "<p>x</p>"))
    assert '<a class="on" aria-current="page" href="portfolio/">Portfolio</a>' in page and '<nav class="tabs">' in page
    #: PORTFOLIO'S TABS ON EVERY PAGE, ITS OWN LIT, NEVER A WAY BACK (Vincent, UX-I2: « fais comme sur pump.fun ou
    #: Hyperliquid »); the tab says the page, no title under it
    assert portfolio_page.nav("Trade journal") + '<div class="pfo pfj"><p>x</p>' in page and "‹ Back" not in page
    assert '<a href="portfolio/journal/" class="on" aria-current="page">Trade journal</a>' in page
    home = portfolio_page.frame("Portfolio", "<p>y</p>")
    assert portfolio_page.nav("Portfolio") in home and "‹ Back" not in home and "pviews" not in home and "ptitle" not in home
    assert [n for n, _ in portfolio_page.PAGES] == ["Portfolio", "Risk", "Trade journal"]  # Settings: the account menu's
    assert portfolio_page.file_of("Portfolio") == "portfolio/index.html"


def test_the_former_pages_send_on_to_their_view():
    assert 'url=/portfolio/risk/"' in portfolio_page.former("profile/capital/index.html")
    assert 'url=/portfolio/journal/"' in portfolio_page.former("performance.html")


def test_the_render_writes_the_pages_and_the_former_pages(tmp_path):
    from openinterests.app import profile_page, trades
    from openinterests.app import strategy_pages
    files = trades.pages([], root=None, capture=None, marks={}, account=None, address=None)
    files.update(profile_page.render(tmp_path, address=None, strategy_dexes=(), now_ms=0))
    files.update(strategy_pages.render(None))
    for name in ("Portfolio", "Trade journal", "Risk"):
        assert '<a class="on" aria-current="page" href="portfolio/">Portfolio</a>' in files[portfolio_page.file_of(name)], name
    for former, view in portfolio_page.FORMER.items():
        assert f'url={portfolio_page.HREFS[view]}"' in files[former], former
    assert "Capital and risk</div>" not in files["portfolio/risk/index.html"] and 'class="backbtn"' not in files[
        "portfolio/risk/index.html"]


def test_no_in_app_link_leads_to_a_former_address():
    src = ROOT / "src" / "openinterests" / "ideas"
    #: with the modules the code organisation's step 2 moved out of both folders (docs/machine/ORG-STEP-2.md)
    moved = [src.parent / "market" / f for f in ("capture.py", "ws.py", "volume.py", "daily_cache.py",
                                                 "markets_facts.py", "markets_sources.py", "binance.py")]
    #: and the orders' and the account's modules step 4 moved out of `momentum_breakout/` (docs/machine/ORG-STEP-4.md)
    moved += sorted((src.parent / "orders").glob("*.py")) + sorted((src.parent / "account").glob("*.py"))
    #: and the pages step 3 moved to `app/` (docs/machine/ORG-STEP-3.md)
    moved += sorted((src.parent / "app").glob("*.py"))
    #: and the rest of `momentum_breakout/` and `strategies/`, wherever step 5 put them (docs/machine/ORG-STEP-5.md)
    moved += [f for d in ("execution", "ideas", "notify") for f in sorted((src.parent / d).rglob("*.py"))]
    moved += [src.parent / "market" / f for f in ("candles.py", "chart.py", "metrics.py", "readings.py")]
    for f in moved:
        text = f.read_text()
        #: `watchlist/` is the library since lot 4, no longer a former address
        assert not re.search(r'href="(positions|journal|performance)\.html"|, "journal\.html", f\)'
                             r'|href="profile/capital/"', text), f.name


def test_settings_notifications_never_the_risk_nor_the_account_menu_s_address_and_network(tmp_path, monkeypatch):
    """Framing 61, N3: the address and the network are the account menu's — « une chose, un seul endroit »."""
    from openinterests.app import profile_page
    monkeypatch.setenv("OI_NETWORK", "testnet")
    files = profile_page.render(tmp_path, address="0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7", strategy_dexes=(), now_ms=0)
    page = files["portfolio/settings/index.html"]
    rows = re.findall(r'class="pset"[^>]*><span>([^<]+)</span><b>([^<]+)</b>', page)
    assert rows == [("Notifications", "›")]
    assert 'href="profile/notifications/"' in page and 'class="btabs pnav"' not in page   # the account menu's page
    for gone in ("Risk", "Trading capital", "Usable", "Max loss"):
        assert gone not in page.split('<div class="pfo')[1]                            # the body


# -- signed out (framing 107) --------------------------------------------------------------------------------------------

def test_signed_out_the_page_at_zero_waits_inert_until_nobody_is_known_to_be_signed_in():
    """One file is every personal address's without a session, and a signed-in person arriving by a link gets it too: its
    zeros lie in a template, put on the page by `LIVE_JS` only once the server said nobody is signed in — a session asked
    and not answered (an error, a server away) draws nothing, never a zero."""
    from openinterests.app import policy, ui
    page = ui.connect_page()
    shown, inert = page.split('<template id="oizero">')
    assert "$0.00" not in shown and '<b class="pbal">$0.00</b>' in inert and "data-oi-arrive" in shown
    drawn = re.sub(r"<(script|style)\b.*?</\1>", "", inert.split("</template>")[0], flags=re.S)
    assert "N/A" not in drawn and "No open positions" in drawn and "<details" not in drawn
    assert page == ui.connect_page()                                       # one file, whatever the minute
    assert "'unsafe-inline'" not in policy.scripts(page).split("script-src")[1].split(";")[0]
    js = ui.LIVE_JS
    assert '{no:r.status!==401}' in js and 'var z=!j.address&&!j.no&&gen().charAt(0)!=="s"&&location.pathname==="/portfolio/"' in js
