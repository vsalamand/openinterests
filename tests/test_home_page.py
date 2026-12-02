"""THE HOME (lot H1; framing `openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md` — « Vivante n'est pas
exécutable », the D7 brief, « D7 — GO WITH CONDITIONS »: O62, O63, O64, O59 —, the validated mockups
`77-trade-like-a-machine/v2/build/D7/`, the removal plan `81-trading-intelligence/RETRAIT-SURFACES.md`).

On a real capture's facts (357 markets) and the engine's views of a close (`hypotheses.view`; `tests/home_scene.py`):
the page per state — no hypothesis, zero, one, several Ready, all out of their zone, the capture late —, the order, the
counts, the Market Outlook's sums and access, the carousel's rules; the nav Home · Markets · Portfolio; the Watchlist's
addresses to the Home; the strategy editor's service and Notifications kept; the Home's import graph."""
from __future__ import annotations

import ast
import functools
import http.client
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.app import home_page, ui
from openinterests.ideas import home_ideas, hypotheses as hx
from tests import home_scene as S

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _network(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


def _read(state):
    return home_ideas.read(S.views(state), S.prices(), S.RULES, current=state != "stale")


def _ideas(html):
    return re.search(r'<section class="ti7".*?</section>', html, re.S).group(0)


def _cards(html):
    return re.findall(r'<a class="rd7[^"]*"[^>]*>.*?</a>', _ideas(html), re.S)


def _text(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()


# -- the page per state ---------------------------------------------------------------------------------------------

def test_no_hypothesis_the_design_system_s_empty_line_and_the_outlook_never_an_invented_idea():
    html = S.page("none")
    ideas = _ideas(html)
    assert '<div class="empty">Signals unavailable</div>' in ideas
    assert "Ready" not in _text(ideas) and "Watching" not in _text(ideas) and "See all" not in ideas
    #: NO PASS YET: no « Updated » it never did, no « next » it will not do (ergonomics review, finding 2)
    assert "st7" not in ideas and "Updated" not in ideas and "next" not in ideas
    assert '<section class="ol9"' in html


def test_zero_ready_the_watching_fill_the_set_five_then_see_all():
    html = S.page("watching")
    ideas = _ideas(html)
    assert "Ready" not in _text(ideas).replace("0 Ready", "") and "data-car" not in ideas      # « 0 Ready » said (O62)
    rows = re.findall(r'<a class="wt7" href="([^"]+)"( hidden)?>', ideas)
    assert len(rows) == 7 and [bool(h) for _, h in rows] == [False] * 5 + [True] * 2
    assert '<button type="button" class="all7" data-all>See all 7<i>›</i></button>' in ideas
    #: HELD FROM PUBLICATION (spec §9.4): Stocks and Indices never shown
    assert "/asset/xyz-googl/" not in ideas and "/asset/xyz-sp500/" not in ideas


def test_one_ready_a_list_never_a_carousel_in_zone_with_its_i():
    html = S.page("one")
    cards = _cards(html)
    assert len(cards) == 1 and "data-car" not in _ideas(html) and 'id="cnt7"' not in html
    assert "1 Ready · 1 in zone" in _text(_ideas(html))
    c = cards[0]
    assert 'class="rd7"' in c and 'href="/asset/paxg/"' in c and "Broke below $3,630.0" in c
    assert 'In zone<button type="button" class="oii"' in c and home_page.IN_ZONE_I.replace("'", "&#x27;") in c
    assert re.findall(r"<em>(\w+)(?:<button[^>]*>.*?</button>)?</em><b>", c) == ["Entry", "Stop", "Target", "RR"]
    assert "Copy trade" not in html


def test_several_ready_in_zone_first_a_carousel_from_three_with_its_counter():
    html = S.page("several")
    ideas = _ideas(html)
    assert '<div class="rg7 car" data-car>' in ideas
    assert '<em class="cnt7" id="cnt7" aria-live="polite">1 / 4</em>' in ideas
    assert "4 Ready · 2 in zone" in _text(ideas)
    states = ["in" if 'class="z7 in"' in c else "out" for c in _cards(html)]
    assert states == ["in", "in", "out", "out"]
    assert [c.split('class="rd7', 1)[1][:5] for c in _cards(html)][2:] == [' mute'] * 2
    #: THE WATCHING OF A MARKET WITH A READY ARE NOT SHOWN TWICE; A MARKET, ONE IDEA IN VIEW
    coins = re.findall(r'href="/asset/([^/]+)/"', ideas)
    assert len(coins) == len(set(coins))


def test_all_out_of_zone_muted_their_distance_to_the_zone_a_link_and_no_copy_trade():
    """« Vivante n'est pas exécutable » (D6), O62: « 4 Ready · 0 in zone »."""
    html = S.page("out")
    assert "4 Ready · 0 in zone" in _text(_ideas(html))
    for c in _cards(html):
        assert 'class="rd7 mute"' in c and re.search(r'href="/asset/[a-z0-9-]+/"', c)
        assert re.search(r'Out of zone · \d+\.\d %', c) and "In zone" not in c
    assert "Copy trade" not in html


def test_stale_data_never_in_zone_not_checked_since_and_data_delayed():
    html = S.page("stale")
    cap, _b, _f = S.real()
    at = home_page._when(cap["t_ms"], "%H:%M")
    assert "In zone" not in html and f"Not checked since {at}" in _ideas(html)
    assert "Data delayed" in html and f"Updated {home_page._when(S.close_ms(), '%H:%M')}" in _ideas(html)
    assert "1 Ready" in _text(_ideas(html)) and "in zone" not in _text(_ideas(html))   # O62: never counted on it
    assert all('class="rd7 mute"' in c for c in _cards(html))


def test_ideas_held_from_publication_are_not_shown():
    """Spec §9.4: the engine's `publishable` — Stocks and Indices held until their session rule."""
    held = [S.view("SOL", "long", hx.BREAK, "71.50", elements={}, atr="0.1", plan=S.OUT_SOL, publishable=False),
            S.view("xyz:GOOGL", "long", hx.BREAK, "290.00", elements={}, atr="0.1", universe="Stocks",
                   publishable=False)]
    got = home_ideas.read(held, S.prices(), S.RULES, current=True)
    assert got["ready"] == [] and got["watching"] == [] and got["counts"] == {"ready": 0, "executable": 0}


# -- the order and the counts ---------------------------------------------------------------------------------------

def test_which_five_watching_is_the_engine_s_selection_shown_by_distance_in_percent():
    """Coordinator's decision (2026-11-30, O57, O60): WHICH five appear is the engine's (`hypotheses.home`: the count,
    fewer not read, the distance in Daily ATR); the Home DISPLAYS them by the distance in %, nearest first — ENA, 1.0 %
    away but last of the engine's ranking, only behind « See all »."""
    got = _read("watching")
    engine = hx.home([home_ideas._thawed(v) for v in S.views("watching")], S.RULES)
    five = [x["coin"] for x in got["watching"][:5]]
    assert sorted(five) == sorted(v["coin"] for v in engine["watching"]) == ["HYPE", "LIT", "TAO", "WLFI", "XRP"]
    assert five == ["XRP", "HYPE", "WLFI", "TAO", "LIT"]          # 0.3, then 2.0 (the engine's order kept), 4.2
    assert [x["coin"] for x in got["watching"][5:]] == ["ENA", "DOGE"]
    html = S.page("watching")
    assert re.findall(r'<a class="wt7" href="/asset/([^/]+)/" hidden>', html) == ["ena", "doge"]
    #: THE SAME WHATEVER THE INPUT'S ORDER
    again = home_ideas.read(list(reversed(S.views("watching"))), S.prices(), S.RULES, current=True)
    assert [x["coin"] for x in again["watching"]] == [x["coin"] for x in got["watching"]]


def test_the_ready_executable_first_then_the_others_each_in_the_engine_s_order():
    got = _read("several")
    assert [(x["coin"], x["zone"]["state"]) for x in got["ready"]] == [
        ("PAXG", "in"), ("xyz:GOLD", "in"), ("AAVE", "out"), ("kPEPE", "out")]     # engine: AAVE, PAXG, kPEPE, GOLD
    assert got["counts"] == {"ready": 4, "executable": 2}
    assert [x["coin"] for x in _read("out")["ready"]] == ["SOL", "AAVE", "kPEPE", "xyz:GOLD"]


def test_the_zone_is_the_engine_s_execution_on_each_side():
    """The one function the server's pre-send control reads (O59): a long below its close, toward its stop."""
    sol = next(x for x in _read("out")["ready"] if x["coin"] == "SOL")
    assert sol["zone"]["state"] == "out" and sol["zone"]["toward"] == "stop"
    assert hx.execution({"close": "72.00", "worst": "73.50"}, "long", sol["price"])["toward"] == "stop"
    assert round(sol["zone"]["gap"], 2) == round((D("72.00") - sol["price"]) / sol["price"] * 100, 2)


def test_five_watching_is_the_rules_file_s():
    assert home_page.WATCHING_SHOWN == hx.parameters(S.RULES)["home_watching"]


def test_the_retail_words_are_the_spec_s():
    x = {"scenario": hx.BREAK, "side": "long", "level": D("281")}
    p = ui.price_text
    assert home_ideas.watch_words(x, p) == "Break above $281.00" and home_ideas.ready_words(x, p) == "Broke above $281.00"
    x.update(side="short")
    assert home_ideas.watch_words(x, p) == "Break below $281.00" and home_ideas.ready_words(x, p) == "Broke below $281.00"
    x.update(scenario=hx.BOUNCE, side="long")
    assert home_ideas.watch_words(x, p) == "Bounce from $281.00" and home_ideas.ready_words(x, p) == "Held $281.00"
    x.update(side="short")
    assert home_ideas.watch_words(x, p) == "Rejection at $281.00" and home_ideas.ready_words(x, p) == "Rejected at $281.00"


# -- the Market Outlook (O2, format G; « Market Outlook, GO ») ------------------------------------------------------

def _outlook(html):
    return re.search(r'<section class="ol9".*?</section>', html, re.S).group(0)


def test_the_outlook_comes_first_overall_then_four_classes_a_small_one_by_its_fixed_market():
    html = S.page("watching")
    main = re.search(r"<main>(.*)</main>", html, re.S).group(1)
    assert main.index('<section class="ol9"') < main.index('<section class="ti7"')
    ol = _outlook(html)
    assert re.findall(r'<a class="gc9" href="[^"]+" data-u="(\w+)"><span class="pn9"><span>([^<]+)</span>', ol) == [
        ("Crypto", "Crypto"), ("Stocks", "Stocks"), ("Commodities", "Commodities"), ("FX", "FX · EUR")]
    #: « C'EST LA MÊME CHOSE » : one class, Stocks — its indices only in its link (Markets' types)
    assert "Indices" not in re.sub(r"<[^>]+>", " ", ol)
    assert re.search(r'<a class="ov9" href="[^"]+"><span class="pn9">Overall</span><b class="ow9 w9dn">Broad weakness</b>', ol)
    words = {u: (tone, w) for u, tone, w in re.findall(r'data-u="(\w+)">.*?<b class="pw9 (\w+)">([^<]+)</b>', ol)}
    assert words == {"Crypto": ("w9dn", "Downtrend"), "Stocks": ("w9dn", "Broad weakness"),
                     "Commodities": ("w9dn", "Downtrend"), "FX": ("w9dn", "Downtrend")}
    assert "Bitcoin" not in ol and "Markets · " not in ol           # no reference, no count, no bar (O2)


def test_each_cell_opens_markets_a_direction_on_its_trend_column_any_other_word_on_most_traded():
    """Markets M2 serves its entry point `?theme=&type=&col=` (validated by Vincent's delegation, « oui aussi »): each
    read cell opens it, a class by its types — Stocks with the indices its word counts (ergonomics review of 47c46484)."""
    from urllib.parse import parse_qs, urlparse
    ol = _outlook(S.page("watching"))
    hrefs = dict(re.findall(r'<a class="gc9" href="([^"]+)" data-u="(\w+)"', ol))
    q = {u: parse_qs(urlparse(href.replace("&amp;", "&")).query) for href, u in hrefs.items()}
    assert q["Crypto"] == {"theme": ["trend"], "type": ["Crypto"], "col": ["downtrend"]}
    assert q["Stocks"] == {"theme": ["overview"], "type": ["Stocks", "Indices"], "col": ["most-traded"]}
    assert all(href.startswith("/markets/?") for href in hrefs)
    assert home_page.markets_href("Uptrend", "FX") == "/markets/?theme=trend&type=FX&col=uptrend"
    assert home_page.markets_href("Broad weakness") == "/markets/?theme=overview&col=most-traded"


def test_the_outlook_s_i_says_its_instant_and_its_scope_never_the_macro_context():
    """O76: our liquid universe, not the global macro context."""
    tip = re.search(r'<h2 id="h7ol">Market Outlook</h2><button type="button" class="oii" aria-label="More" '
                    r'data-tip="([^"]+)"', _outlook(S.page("watching"))).group(1)
    assert tip == S.OUTLOOK["info"] and tip.endswith("Our liquid universe, not the global macro context.")
    assert "crypto, stock, commodity and FX markets" in tip                # the brick's own text (O76)


def test_no_document_every_word_not_read_never_a_guess():
    got = _read("watching")
    html = home_page.page(got, None, updated_ms=S.close_ms(), checked_ms=S.real()[0]["t_ms"],
                          now_ms=S.real()[0]["t_ms"] + 60_000, current=True)
    ol = _outlook(html)
    assert re.findall(r'<b class="(?:pw9|ow9) (\w+)">([^<]+)</b>', ol) == [("w9nr", "Not read")] * 5
    assert 'data-tip="Not read"' in ol


def test_an_outlook_not_recomputed_for_25_hours_says_a_dash_and_opens_nothing():
    """Framing 84, §4.6: computed once a day; past 25 h, « — » everywhere, the ⓘ dating the last computation."""
    now = S.real()[0]["t_ms"] + 60_000
    from openinterests.market import interpretation as it
    old = S.outlook(at_ms=now - it.STALE_MS - 1)
    ol = home_page.outlook_section(old, now_ms=now)
    assert "<a " not in ol and re.findall(r'<b class="(?:pw9|ow9) (\w+)">([^<]+)</b>', ol) == [("w9off", "—")] * 5
    assert "Computed " in ol and "data-tip=\"Overall reads" in ol           # the ⓘ still says the last computation
    fresh = home_page.outlook_section(S.outlook(at_ms=now - it.STALE_MS), now_ms=now)
    assert re.findall(r'<b class="pw9 (\w+)">', fresh) == ["w9dn"] * 4


def test_the_outlook_reads_the_brick_s_document_alone_never_a_word_of_its_own(tmp_path):
    """« Ne recalcule rien toi-même » (coordinator, 2026-12-01): the Home imports no reading of the market; the words
    are the brick's document, read by the brick's own reader (`interpretation.load`) — torn, absent or of another
    schema: none. The test that ties both sides on the file the brick writes is the brick's
    (`tests/test_interpretation.py::test_the_home_reads_the_file_the_brick_writes`)."""
    from openinterests.app import pages
    from openinterests.market import interpretation as it
    src = (ROOT / "src/openinterests/app/home_page.py").read_text()
    assert "market_reading" not in src and "readings" not in src and "interpretation.shown(doc, now_ms)" in src
    assert pages.outlook_doc(tmp_path) is None
    (tmp_path / it.FILE).write_text(json.dumps(S.OUTLOOK))
    assert pages.outlook_doc(tmp_path) == S.OUTLOOK
    (tmp_path / it.FILE).write_text(json.dumps(dict(S.OUTLOOK, schema="market-outlook/0")))
    assert pages.outlook_doc(tmp_path) is None
    (tmp_path / it.FILE).write_text("{torn")
    assert pages.outlook_doc(tmp_path) is None


def test_o64_every_cell_is_a_link_reachable_by_keyboard_at_touch_height():
    ol = _outlook(S.page("watching"))
    assert ol.count('<a class="gc9"') == 4 and ol.count('<a class="ov9"') == 1 and "tabindex" not in ol
    assert ".gc9{display:flex;flex-direction:column;gap:4px;padding:12px;min-height:44px" in home_page.CSS
    assert "min-height:44px" in home_page.CSS.split(".ov9{")[1].split("}")[0]


# -- the carousel (O63) ---------------------------------------------------------------------------------------------

def test_o63_the_carousel_never_scrolls_by_itself_and_keeps_the_card_viewed():
    js = home_page.JS
    for never in ("setTimeout", "smooth", "scrollIntoView", "scrollBy", "scrollTo"):
        assert never not in js, never
    #: ITS ONE TIMER AGES « In zone », never moves the carousel
    assert re.findall(r"setInterval\((\w+),", js) == ["aged"] and "scrollLeft" not in js.split("function aged")[1]
    assert 'sessionStorage.setItem(K,x.dataset.id)' in js and "window.oiInPlace=" in js
    assert "back();aged();return true;" in js                       # after the page's own refresh, the card viewed again
    #: THE CARDS CARRY THE IDEA'S IDENTITY, the one the page keeps
    assert all(re.search(r'data-id="[^"]+:short:(break|bounce):\d+"', c) for c in _cards(S.page("several")))


def test_the_page_refreshes_in_place_through_its_own_hook():
    """`ui.LIVE_JS`'s `again` lets a page that defines `oiInPlace` draw its new version — never a reload that would lose
    the card viewed and the rows opened."""
    js = ui.assets()[ui.SCRIPT_FILE]
    assert "window.oiInPlace&&window.oiInPlace(nw)" in js


# -- the nav, the addresses -----------------------------------------------------------------------------------------

def test_the_nav_is_home_markets_portfolio_and_the_home_lights_home():
    assert [t for t, _ in ui.TABS] == ["Home", "Markets", "Portfolio"] and ui.PHONE_TABS == ui.TABS
    html = S.page("none")
    desk = re.search(r'<nav class="desk">(.*?)</nav>', html).group(1)
    tabs = re.search(r'<nav class="tabs">(.*?)</nav>', html).group(1)
    assert re.findall(r'href="([^"]+)">(\w+)</a>', desk) == [("home/", "Home"), ("markets/", "Markets"),
                                                             ("portfolio/", "Portfolio")]
    assert re.findall(r"</svg>(\w+)</a>", tabs) == ["Home", "Markets", "Portfolio"]
    assert '<a class="on" href="home/">Home</a>' in desk and "Watchlist" not in desk + tabs
    assert '<html lang="en" data-oi-part="wait">' in html and "data-oi-chip" in html     # nobody's page


def _dashboard():
    spec = importlib.util.spec_from_file_location("dashboard_server_home", ROOT / "scripts/machine/dashboard_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Editor(BaseHTTPRequestHandler):
    """The strategy editor's port: answers its API, and Notifications' page for a session without a trader."""

    def log_message(self, *a):
        return

    def do_GET(self):
        body = (b"<!doctype html><p>notifications by the editor" if self.path.startswith("/api/strategies/page")
                else json.dumps({"editor": self.path}).encode())
        self.send_response(200)
        self.send_header("Content-Type", "text/html" if self.path.startswith("/api/strategies/page")
                         else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def served(tmp_path, monkeypatch):
    monkeypatch.delenv("OI_ACCOUNT_MODE", raising=False)
    D_ = _dashboard()
    editor = ThreadingHTTPServer(("127.0.0.1", 0), _Editor)
    threading.Thread(target=editor.serve_forever, daemon=True).start()
    site = tmp_path / "site"
    for rel, text in (("home/index.html", "the home"), ("watchlist/index.html", "stale ideas"),
                      ("watchlist/library/index.html", "stale library"), ("index.html", "stale root"),
                      ("watchlist/a-pub/index.html", "stale strategy"),
                      ("profile/notifications/index.html", "notifications of the minute")):
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text(f"<!doctype html><p>{text}")
    handler = type("H", (D_.Handler,), {"api_port": 9, "strategies_port": editor.server_address[1]})
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(handler, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()
    editor.shutdown()


def _get(port, path, method="GET"):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    c.putrequest(method, path, skip_accept_encoding=True)
    c.endheaders()
    r = c.getresponse()
    return r.status, r.getheader("Location"), r.read().decode("utf-8", "replace")


@pytest.mark.parametrize("path", ("/watchlist/", "/watchlist/library/", "/watchlist/library/?followed=1",
                                  "/watchlist/a-pub/", "/watchlist/a-pub/simple/", "/watchlist/a-pub/edit/",
                                  "/watchlist/new/", "/watchlist/by/0xabc/", "/watchlist", "/WATCHLIST/a-pub/",
                                  "//watchlist/a-pub/", "/x/../watchlist/a-pub/", "/%77atchlist/library/",
                                  "/strategies/", "/strategies/library/?followed=1", "/strategies/a-pub/",
                                  "/", "/index.html", "/portfolio/playbook/"))
def test_every_watchlist_address_the_root_and_the_playbook_lead_to_the_home(served, path):
    """RETRAIT-SURFACES §2: before the relay to the editor, whatever was there, in any spelling."""
    status, location, body = _get(served, path)
    assert (status, location) == (301, "/home/") and "stale" not in body


def test_the_home_is_served_and_markets_former_file_still_leads_to_markets(served):
    assert _get(served, "/home/")[0] == 200 and "the home" in _get(served, "/home/")[2]
    assert _get(served, "/screener.html?a=b")[:2] == (301, "/markets/?a=b")
    assert _get(served, "/", "HEAD")[:2] == (301, "/home/")


#: THE DEFAULT PAGE IS THE HOME (Vincent, 2026-12-02: « la page d'ouverture par défaut doit etre la Home, pas Markets »;
#: `81-trading-intelligence/DECISIONS-2026-11-30.md`, « Page d'ouverture par défaut »): every way into the app that names
#: no page of its own — the landing's links, the end of a session, Connect closed over an account's page — opens the Home.
#: A link that means Markets (its tab, Search's Cancel, a market's back, an Outlook cell) still names Markets
LANDING_PAGES = sorted((ROOT / "web" / "landing").rglob("*.html"))


@pytest.mark.parametrize("page", LANDING_PAGES, ids=lambda p: str(p.relative_to(ROOT / "web" / "landing")))
def test_the_landing_opens_the_app_on_the_home(page):
    text = page.read_text()
    links = re.findall(r'href="(https://app\.openinterests\.trade[^"]*)"', text)
    assert links and set(links) == {"https://app.openinterests.trade/home/"}
    assert re.findall(r'href="([^"]+)">Open app</a>', text)


def test_signing_out_disabling_trading_or_closing_connect_on_an_account_s_page_leads_to_the_home():
    wallet = (ROOT / "src" / "openinterests" / "app" / "wallet.py").read_text()
    assert "/markets/" not in wallet
    assert 'location.replace("/home/")' in wallet and wallet.count('TO="/home/"') == 2


def test_the_strategy_editor_s_api_and_notifications_are_kept(served):
    """RETRAIT-SURFACES « Ce qui doit rester »: `/api/strategies/*` still the editor's (the ticket's Stop and Target
    windows, `/api/strategies/assisted`), Notifications still served."""
    for path in ("/api/strategies/assisted", "/api/strategies/x/follow"):
        status, location, body = _get(served, path)
        assert status == 200 and location is None and json.loads(body) == {"editor": path}
    status, location, body = _get(served, "/profile/notifications/")
    assert status == 200 and location is None and "notifications of the minute" in body


def test_the_minute_s_render_still_writes_notifications_and_the_editor_s_service_is_still_deployed(tmp_path):
    from openinterests.account import files as af
    from openinterests.app import strategy_pages
    with af.account("0x2e50aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6ba7"):
        files = strategy_pages.render(tmp_path, fiches=[], now_ms=1_794_300_000_000)
    assert "profile/notifications/index.html" in files and "Notifications" in files["profile/notifications/index.html"]
    paper = (ROOT / "scripts/machine/paper.py").read_text()
    assert "strategy_pages.render(live[\"root\"]" in paper
    assert "openinterests-strategy-editor" in (ROOT / "scripts/deploy_testnet.sh").read_text()


def test_the_common_pass_renders_the_home_for_everybody():
    from openinterests.app import pages
    assert ui.HOME_FILE == "home/index.html" and ui.HOME_FILE in pages.COMMON_FILES
    assert _dashboard().PUBLIC.fullmatch("home/index.html")


def test_the_asset_page_ignores_from_ideas():
    """RETRAIT-SURFACES §3: no « Ideas · Followed » pane any more — the Markets column, as any other way in."""
    src = (ROOT / "src/openinterests/app/web_decide.py").read_text()
    assert 'from_ideas = origin == "ideas"' not in src and src.count("from_ideas = False") == 2


# -- the import graph -----------------------------------------------------------------------------------------------

FORBIDDEN = ("openinterests.account", "openinterests.execution", "openinterests.notify")


def test_the_home_s_modules_import_no_account_order_execution_or_notify_module():
    for f in ("src/openinterests/app/home_page.py", "src/openinterests/ideas/home_ideas.py"):
        tree = ast.parse((ROOT / f).read_text())
        names = {(n.module or "") + "." + a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                 for a in n.names} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not [n for n in names if n.startswith(FORBIDDEN + ("openinterests.orders",))], (f, names)


def test_reading_the_home_s_ideas_loads_no_account_execution_notify_or_page_module():
    run = ("import sys\nfrom openinterests.ideas import home_ideas\n"
           "from openinterests.ideas import system_rules\n"
           "home_ideas.read([], {}, system_rules.latest('break-bounce'), current=True)\nprint('\\n'.join(sorted(sys.modules)))")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    out = subprocess.run([sys.executable, "-c", run], capture_output=True, text=True, env=env)
    assert out.returncode == 0, out.stderr
    loaded = set(out.stdout.split())
    assert "openinterests.ideas.hypotheses" in loaded
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN + ("openinterests.app",))) == []


def test_the_home_reads_no_personal_file(tmp_path, caplog):
    """Nobody's page (plan A3): rendered by the common pass, it asks no account's file — the registry and the capture
    only."""
    import logging
    from openinterests.app import pages
    caplog.set_level(logging.ERROR)
    cap, bases, facts = S.real()
    html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert '<div class="empty">Signals unavailable</div>' in html          # no pass yet: no idea, never an invented one
    assert not [r for r in caplog.records if "no account named" in r.getMessage() or "home ideas" in r.getMessage()]


def test_the_home_reads_the_pass_s_document(tmp_path):
    from openinterests.app import pages
    (tmp_path / home_ideas.VIEWS).parent.mkdir(parents=True)
    (tmp_path / home_ideas.VIEWS).write_text(json.dumps(S.doc("several")))
    cap, bases, facts = S.real()
    html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert "4 Ready · 2 in zone" in _text(_ideas(html)) and len(_cards(html)) == 4
    assert f"Updated {home_page._when(S.close_ms(), '%H:%M')}" in _ideas(html)
    (tmp_path / home_ideas.VIEWS).write_text("{torn")
    assert '<div class="empty">Signals unavailable</div>' in pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"])


# -- in a real browser ----------------------------------------------------------------------------------------------

@pytest.fixture
def browser():
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as pw:
        b = pw.chromium.launch(**({"executable_path": os.environ["OI_CHROMIUM"]} if os.environ.get("OI_CHROMIUM") else {}))
        yield b
        b.close()


def _open(browser, html, width):
    files = dict(ui.assets())

    def serve(route):
        path = route.request.url.split("oi.test/", 1)[1].split("?")[0]
        if path.startswith("home/"):
            return route.fulfill(status=200, body=html, content_type="text/html")
        if path in files:
            kind = "text/css" if path.endswith(".css") else "application/javascript"
            return route.fulfill(status=200, body=files[path], content_type=kind)
        return route.fulfill(status=401 if path.startswith("api/") else 404, body="{}")

    p = browser.new_page(viewport={"width": width, "height": 844}, has_touch=width < 900, is_mobile=width < 900)
    p.route("**/*", lambda r: serve(r) if "oi.test" in r.request.url else r.abort())
    p.goto("http://oi.test/home/")
    p.wait_for_selector(".home7")
    return p


CAR = "document.querySelector('[data-car]')"


@pytest.mark.render
@pytest.mark.journey
def test_o63_the_card_viewed_stays_through_a_reload_and_a_refresh_in_place_and_nothing_scrolls_by_itself(browser):
    p = _open(browser, S.page("several"), 390)
    assert p.inner_text("#cnt7") == "1 / 4"
    p.evaluate(f"(() => {{const t={CAR};t.scrollLeft=t.children[2].offsetLeft-t.children[0].offsetLeft;}})()")
    p.wait_for_function("document.getElementById('cnt7').textContent === '3 / 4'")
    p.reload()
    p.wait_for_function("document.getElementById('cnt7').textContent === '3 / 4'")
    #: THE PAGE'S OWN REFRESH IN PLACE (`ui.LIVE_JS`'s `again` hands it the new version)
    p.evaluate("(() => {const nw=new DOMParser().parseFromString(document.documentElement.outerHTML,'text/html')"
               ".querySelector('.page');nw.querySelector('.ti7 .st7').textContent='Updated 20:00 · next 00:00 UTC';"
               "window.oiInPlace(nw);})()")
    assert p.inner_text(".ti7 .st7") == "Updated 20:00 · next 00:00 UTC" and p.inner_text("#cnt7") == "3 / 4"
    x = p.evaluate(f"{CAR}.scrollLeft")
    p.wait_for_timeout(2500)
    assert p.evaluate(f"{CAR}.scrollLeft") == x
    assert p.evaluate("document.documentElement.scrollWidth") == 390


@pytest.mark.render
@pytest.mark.journey
@pytest.mark.parametrize("width", [1280, 400])
def test_see_all_and_the_outlook_by_keyboard_at_touch_height(browser, width):
    p = _open(browser, S.page("several"), width)
    assert p.evaluate("document.querySelectorAll('.wt7[hidden]').length") == 2
    p.click("[data-all]")
    assert p.evaluate("document.querySelectorAll('.wt7[hidden]').length") == 0 and not p.query_selector("[data-all]")
    #: THE OUTLOOK BY KEYBOARD: each cell a link, at least the touch height
    p.focus('a.gc9[data-u="Stocks"]')
    assert p.evaluate("document.activeElement.dataset.u") == "Stocks"
    heights = p.evaluate("[].map.call(document.querySelectorAll('a.gc9,a.ov9'), a => a.getBoundingClientRect().height)")
    assert len(heights) == 5 and min(heights) >= 44
    #: ON A COMPUTER THE READY IN ONE COLUMN, THE WATCHING BESIDE THEM (O2, format G); NEVER A CAROUSEL
    if width >= 900:
        r, w = p.evaluate("[document.querySelector('.tr7').getBoundingClientRect().left,"
                          " document.querySelector('.tw7').getBoundingClientRect().left]")
        assert w > r
        lefts = p.evaluate(f"[].map.call({CAR}.children, c => Math.round(c.getBoundingClientRect().left))")
        assert len(set(lefts)) == 1
    assert p.evaluate("document.documentElement.scrollWidth") == width


# -- the correctness review of 3dada4b0: never a stale « In zone » ---------------------------------------------------

def test_views_of_a_missed_close_never_say_in_zone_and_the_page_says_the_data_is_late():
    """Finding 1: the pass missed a close — its Ready may have ended since: « not checked », « Data delayed »."""
    cap, _b, _f = S.real()
    now = S.close_ms() + home_ideas.VIEWS_CURRENT_MS + 60_000
    got = home_ideas.read(S.views("several"), S.prices(), S.RULES, current=True, now_ms=now, closed_ms=S.close_ms())
    assert got["late"] and {x["zone"]["state"] for x in got["ready"]} == {"not_checked"}
    assert got["counts"]["executable"] == 0
    html = home_page.page(got, S.OUTLOOK, updated_ms=S.close_ms(), checked_ms=cap["t_ms"], now_ms=now, current=True)
    assert "In zone" not in html and "Data delayed" in html and " in zone" not in _text(_ideas(html))
    fresh = home_ideas.read(S.views("several"), S.prices(), S.RULES, current=True, now_ms=S.close_ms() + 3_600_000,
                            closed_ms=S.close_ms())
    assert not fresh["late"] and fresh["counts"]["executable"] == 2


def test_a_ready_past_its_validity_is_no_ready():
    v = S.views("one")
    until = int(v[0]["plan"]["valid_until_ms"])
    before = home_ideas.read(v, S.prices(), S.RULES, current=True, now_ms=until - 1, closed_ms=until - H4_)
    after = home_ideas.read(v, S.prices(), S.RULES, current=True, now_ms=until, closed_ms=until - H4_)
    assert [x["coin"] for x in before["ready"]] == ["PAXG"] and after["ready"] == []
    assert after["counts"] == {"ready": 0, "executable": 0}


H4_ = hx.H4


def test_an_old_close_says_its_day():
    cap, _b, _f = S.real()
    got = _read("one")
    later = S.close_ms() + 86_400_000
    html = home_page.page(got, S.OUTLOOK, updated_ms=S.close_ms(), checked_ms=cap["t_ms"], now_ms=later, current=False)
    assert f"Updated {home_page._when(S.close_ms(), '%-d %b %H:%M')} · " in html


def test_the_page_carries_the_instant_its_in_zone_stops_being_true():
    """Finding 2: the earlier of the capture's age past 15 minutes and the views' past their close's next."""
    from openinterests.app import columns
    cap, _b, _f = S.real()
    html = S.page("one")
    late = int(re.search(r'<div class="home7" data-late="(\d+)"', html).group(1))
    assert late == min(cap["t_ms"] + columns.CAPTURE_STALE_MS, S.close_ms() + home_ideas.VIEWS_CURRENT_MS)


def test_a_malformed_document_never_leaves_the_minute_without_its_home(tmp_path):
    from openinterests.app import pages
    doc = S.doc("one")
    doc["views"][0]["plan"].pop("close")
    doc["close_ms"] = "not a number"
    (tmp_path / home_ideas.VIEWS).parent.mkdir(parents=True)
    (tmp_path / home_ideas.VIEWS).write_text(json.dumps(doc))
    cap, bases, facts = S.real()
    html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert '<div class="empty">Signals unavailable</div>' in html and '<section class="ol9"' in html


@pytest.mark.render
@pytest.mark.journey
def test_in_zone_ages_in_the_browser_whether_or_not_a_new_version_comes(browser):
    """Finding 2: the page opened, then no new version (the render stopped, the network lost): past its `data-late`,
    « In zone » becomes « Not checked since », the card muted, the count of those in zone gone."""
    html = S.page("one")
    late = int(re.search(r'data-late="(\d+)"', html).group(1))
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.clock.install(time=(late - 60_000) / 1000)
    files = dict(ui.assets())

    def serve(route):
        path = route.request.url.split("oi.test/", 1)[1].split("?")[0]
        if path.startswith("home/"):
            return route.fulfill(status=200, body=html, content_type="text/html")
        if path in files:
            return route.fulfill(status=200, body=files[path],
                                 content_type="text/css" if path.endswith(".css") else "application/javascript")
        return route.abort()

    p.route("**/*", lambda r: serve(r) if "oi.test" in r.request.url else r.abort())
    p.goto("http://oi.test/home/")
    assert "In zone" in p.inner_text(".rd7") and "1 in zone" in p.inner_text(".ti7 .sb7")
    p.clock.run_for(120_000)
    assert "In zone" not in p.inner_text(".rd7") and "Not checked since" in p.inner_text(".rd7")
    assert "in zone" not in p.inner_text(".ti7 .sb7") and p.get_attribute(".rd7", "class") == "rd7 mute"


# -- the ergonomics review of faff0cc0 (revue-produit-ux §8) ---------------------------------------------------------

def _late_gold():
    return S.view("xyz:GOLD", "short", hx.BOUNCE, "3650.0", elements={"a": S.N}, atr="0.2", plan=S.LATE_GOLD,
                  universe="Commodities")


def test_the_home_decides_no_end_a_ready_past_its_zone_toward_the_target_stays_out_of_zone():
    """D6, Q-LATE-PRICE, O59 (coordinator, 2026-12-01: « La Home ne décide aucune fin »): GOLD short, its zone
    $3,645–3,660, the live price $3,632.3 past its far edge — `late` is judged on the closed 1h candles by the engine's
    hourly pass, never by the display: until that pass ends it, the Ready stays, « Out of zone », not executable, no
    Copy trade, out of the count of those in zone (O62)."""
    got = home_ideas.read([_late_gold()] + S.views("one"), S.prices(), S.RULES, current=True)
    gold = next(x for x in got["ready"] if x["coin"] == "xyz:GOLD")
    assert (gold["zone"]["state"], gold["zone"]["toward"]) == ("out", "target")
    assert got["counts"] == {"ready": 2, "executable": 1}
    html = home_page.page(got, S.OUTLOOK, updated_ms=S.close_ms(), checked_ms=S.real()[0]["t_ms"],
                          now_ms=S.real()[0]["t_ms"] + 60_000, current=True)
    card = next(c for c in _cards(html) if "/asset/xyz-gold/" in c)
    assert 'class="rd7 mute"' in card and "Out of zone" in card and "In zone" not in card and "Copy trade" not in html


def test_the_home_decides_no_end_a_ready_past_its_stop_stays_out_of_zone():
    """AAVE short, stop $92.00, the live price $92.522: the stop's end is the engine's, on a closed hour."""
    stopped = S.view("AAVE", "short", hx.BOUNCE, "93.00", elements={}, atr="0.2",
                     plan=S.plan("short", close="91.00", worst="89.00", stop="92.00", target="84.00"))
    got = home_ideas.read([stopped], S.prices(), S.RULES, current=True)
    assert [(x["coin"], x["zone"]["state"]) for x in got["ready"]] == [("AAVE", "out")]
    assert got["counts"] == {"ready": 1, "executable": 0}
    assert not hasattr(home_ideas, "_ended")                              # no end rule of the display's own


def test_out_of_zone_says_both_sides():
    got = home_ideas.read([_late_gold()] + S.views("out"), S.prices(), S.RULES, current=True)
    assert {x["zone"]["toward"] for x in got["ready"] if x["zone"]["state"] == "out"} == {"stop", "target"}


def test_unread_views_say_signals_unavailable_never_no_signals(tmp_path):
    """Finding 2 (UNKNOWN is never FLAT): no pass read — absent or torn — is not « nothing qualified »; no « next »
    promised by a pass that is not running."""
    from openinterests.app import pages
    cap, bases, facts = S.real()
    html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    ideas = _ideas(html)
    assert '<div class="empty">Signals unavailable</div>' in ideas and "next" not in ideas and "No signals" not in ideas
    (tmp_path / home_ideas.VIEWS).parent.mkdir(parents=True)
    (tmp_path / home_ideas.VIEWS).write_text(json.dumps(dict(S.doc("none"), close_ms=S.close_ms())))
    ideas = _ideas(pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000))
    assert '<div class="empty">No signals</div>' in ideas and re.search(r"Updated \d\d:\d\d · next \d\d:\d\d UTC", ideas)


def test_the_scene_s_rr_is_the_engine_s_from_the_worst_entry():
    """Finding 3: every RR shown rebuilds from its Entry, Stop and Target (`hypotheses.net_rr`)."""
    for v in S.views("several") + S.views("out"):
        if v.get("plan"):
            p = v["plan"]
            rr = hx.net_rr(s=hx.SIDES[v["side"]], worst=D(p["worst"]), stop=D(p["stop"]), target=D(p["target"]),
                           fee_rate=S.FEE)
            assert D(p["net_rr"]) == rr and rr >= 1, v["coin"]


def test_the_rr_says_net_from_the_worst_entry_behind_its_i():
    card = _cards(S.page("one"))[0]
    assert re.search(r'<em>RR<button type="button" class="oii" aria-label="More" data-tip="([^"]+)"', card)
    assert home_page.RR_I in card.replace("&#x27;", "'")


def test_stale_prices_mute_the_watching_distances_too():
    """Finding 4: on a late capture the Watching's « % away » is said as late as the Ready's zone."""
    html = S.page("stale")
    assert all('class="wt7 mute"' in r for r in re.findall(r'<a class="wt7[^"]*"', _ideas(html)))
    assert all('class="wt7"' in r for r in re.findall(r'<a class="wt7[^"]*"', _ideas(S.page("one"))))
    assert 'querySelectorAll(".wt7")' in home_page.JS                     # and when the page ages in the browser


def test_in_zone_is_the_card_s_anchor():
    """Finding 5: what answers « can I take it now » reads first — the text's colour and weight, no new colour."""
    assert ".z7.in{color:var(--oi-text);font-weight:600}" in home_page.CSS


def test_views_written_at_their_close_plus_15_minutes_stay_current_until_the_next_close_plus_25_minutes():
    """Measured on Testnet (#1609, #1611): the close's pass starts at :03 and wrote its views at C + 15 min 11 s at
    08:00 — with a threshold of 4 h 15, the Home said « late » for 11 seconds at each close. The views of C stay
    current until the next close's are due with margin: C + 4 h 25 min."""
    c = S.close_ms()
    observed = c + hx.H4 + 15 * 60_000 + 11_000                  # the next close's views not written yet, at 08:00
    for now, late in ((observed, False), (c + hx.H4 + 25 * 60_000, False), (c + hx.H4 + 25 * 60_000 + 1, True)):
        got = home_ideas.read(S.views("one"), S.prices(), S.RULES, current=True, now_ms=now, closed_ms=c)
        assert got["late"] is late, (now - c) // 1000


# -- the ergonomics review of the integrated Home (ef08d7e3) ---------------------------------------------------------

def test_a_cell_not_read_opens_nothing():
    """BLOCKER 1 (part): « Crypto · Not read » opened a list of Markets with no relation to the word."""
    ol = home_page.outlook_section(None, now_ms=S.real()[0]["t_ms"])
    assert "<a " not in ol and "›" not in ol
    assert re.findall(r'<b class="(?:pw9|ow9) (\w+)">([^<]+)</b>', ol) == [("w9nr", "Not read")] * 5
    partial = dict(S.OUTLOOK, cells=[dict(c, word="Not read") if c["cell"] == "FX" else c for c in S.OUTLOOK["cells"]])
    ol = home_page.outlook_section(partial, now_ms=S.real()[0]["t_ms"])
    assert '<div class="gc9" data-u="FX"><span class="pn9"><span>FX · EUR</span></span><b class="pw9 w9nr">Not read</b>' in ol


def test_a_watching_whose_price_has_passed_its_level_says_at_level_never_away():
    """IMPORTANT 1, the real views of 1 Dec 08:00: XRP short, a rejection at $0.95546, the price $0.95961 above it —
    the contact under way, never « 0.4 % away »."""
    xrp = S.view("XRP", "short", hx.BOUNCE, "0.95546", elements={}, atr="0.1")
    near = S.view("TAO", "short", hx.BOUNCE, "185.0", elements={}, atr="0.5")              # price 181.35, below
    brk = S.view("HYPE", "long", hx.BREAK, "64.00", elements={}, atr="0.5")               # price 64.798, above
    got = home_ideas.read([xrp, near, brk], dict(S.prices(), XRP=D("0.95961")), S.RULES, current=True)
    said = {x["coin"]: x["at_level"] for x in got["watching"]}
    assert said == {"XRP": True, "TAO": False, "HYPE": True}
    html = home_page.page(got, S.OUTLOOK, updated_ms=S.close_ms(), checked_ms=S.real()[0]["t_ms"],
                          now_ms=S.real()[0]["t_ms"] + 60_000, current=True)
    row = lambda coin: re.search(rf'<a class="wt7[^"]*" href="/asset/{coin}/".*?</a>', html, re.S).group(0)  # noqa: E731
    assert "<em>At level</em>" in row("xrp") and "away" not in row("xrp") and "% away" in row("tao")
    assert [x["coin"] for x in got["watching"]][:2] == ["HYPE", "XRP"] or [x["coin"] for x in got["watching"]][:2] == ["XRP", "HYPE"]


def test_zero_ready_is_said_on_its_line():
    """IMPORTANT 2 (O62): with no Ready, « 0 Ready » at its place — never only an absence."""
    ideas = _ideas(S.page("watching"))
    assert re.search(r'<div class="sb7 z9"><span>0 Ready</span></div>', ideas)
    assert ideas.index("0 Ready") < ideas.index("Watching")
    assert "0 Ready" not in _ideas(S.page("none"))                   # no pass read: nothing counted


def test_out_of_zone_says_its_side_behind_its_i():
    """MINOR, and the coordinator's « par une précision derrière un ⓘ, sans règle nouvelle »."""
    got = home_ideas.read([_late_gold()] + S.views("out"), S.prices(), S.RULES, current=True)
    html = home_page.page(got, S.OUTLOOK, updated_ms=S.close_ms(), checked_ms=S.real()[0]["t_ms"],
                          now_ms=S.real()[0]["t_ms"] + 60_000, current=True)
    tips = re.findall(r'Out of zone · [\d.]+ %<button type="button" class="oii" aria-label="More" data-tip="([^"]+)"', html)
    assert set(tips) == {"Price above the zone", "Price below the zone"}


# -- the second pass of the ergonomics review (dde90165) --------------------------------------------------------------

def test_in_zone_s_i_promises_no_check_that_is_not_wired():
    """IMPORTANT: « the server's check decides before sending » while no order path calls `hypotheses.send_check` yet
    (the asset page's lot) — the ⓘ says what the Home knows: the price it reads, and when."""
    assert "check" not in home_page.IN_ZONE_I and "send" not in home_page.IN_ZONE_I
    assert home_page.IN_ZONE_I == "On the price of the minute"


def test_out_of_zone_s_side_card_by_card():
    """MINOR: each card its own side — GOLD short past its far edge, below; AAVE and kPEPE shorts back toward their
    stop, above; SOL long back toward its stop, below."""
    got = home_ideas.read([_late_gold()] + S.views("out"), S.prices(), S.RULES, current=True)
    html = home_page.page(got, S.OUTLOOK, updated_ms=S.close_ms(), checked_ms=S.real()[0]["t_ms"],
                          now_ms=S.real()[0]["t_ms"] + 60_000, current=True)
    side = {}
    for c in _cards(html):
        coin = re.search(r'href="/asset/([^/]+)/"', c).group(1)
        side.setdefault(coin, set()).add(re.search(r'Out of zone · [\d.]+ %<button[^>]*data-tip="([^"]+)"', c).group(1))
    assert side["aave"] == {"Price above the zone"} and side["kpepe"] == {"Price above the zone"}
    assert side["sol"] == {"Price below the zone"} and "Price below the zone" in side["xyz-gold"]


def test_at_level_on_the_four_sides():
    """MINOR: a long's bounce waits above its level, a short's break above it; a short's rejection and a long's break
    under it."""
    p = S.prices()
    cases = (("TAO", "long", hx.BOUNCE, "180.0", False), ("TAO", "long", hx.BOUNCE, "182.0", True),
             ("TAO", "short", hx.BREAK, "180.0", False), ("TAO", "short", hx.BREAK, "182.0", True),
             ("TAO", "short", hx.BOUNCE, "182.0", False), ("TAO", "short", hx.BOUNCE, "180.0", True),
             ("TAO", "long", hx.BREAK, "182.0", False), ("TAO", "long", hx.BREAK, "180.0", True))
    for coin, side, scenario, level, at in cases:                          # TAO at $181.35
        v = home_ideas._thawed(S.view(coin, side, scenario, level, elements={}, atr="0.1"))
        assert home_ideas._at_level(v, p[coin]) is at, (side, scenario, level)
