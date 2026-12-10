"""THE HOME (framing `openinterests-reviews/90-home-watchlist/CADRAGE.md`, §4 point 4 and §5 lot 4; mock-ups v9 validated
by Vincent on 2026-12-09: « OK, c'est tout bon pour moi. »).

On a real capture's facts (357 markets) and the open interest's hours as the capture writes them (`tests/home_scene.py`):
the open interest's cards, written as the chart's formatter writes them; the period menu, a period longer than the history
greyed; the ⓘ; the watchlist's rows; Markets' first three of each column, exactly as Markets ranks them for the same
setting; a card's title to Markets on its theme with the account's types; a capture late or absent; the account's part
and a visitor's Markets; the nav Home · Markets · Portfolio; the Watchlist's former addresses to the Home; the strategy
editor's service and Notifications kept; the Home's import graph. In a browser: `tests/test_home_journey.py`."""
from __future__ import annotations

import ast
import functools
import http.client
import importlib.util
import json
import re
import threading
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from openinterests.app import columns, home_page, ui
from tests import home_scene as S

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _network(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", "mainnet")


def _text(x):
    from html import unescape
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>", "",
                                                                         x))).strip())


def _section(html, sid):
    return re.search(rf'<section class="[^"]*" id="{sid}".*?</section>', html, re.S).group(0)


# -- the open interest ------------------------------------------------------------------------------------------------

def test_dollars_in_billions_are_written_as_the_chart_s_formatter_writes_them():
    """`(v/1e9).toFixed(2)`: the double's exact value, a tie upward — never Python's tie to even."""
    assert home_page.usd_b(1_125_000_000) == "$1.13B"              # 1.125 exactly: JS « 1.13 », `f"{x:.2f}"` « 1.12 »
    assert home_page.usd_b(8_844_999_999) == "$8.84B" and home_page.usd_b(8_845_000_001) == "$8.85B"
    assert home_page.share(1_125, 10_000) == "11.3%" and home_page.share(5, 0) == "—"


def test_the_cards_say_the_total_then_each_share_before_its_level_the_chart_s_last_points():
    win = S.window("several")
    usd = {k: v[-1] for k, v in win["usd"].items()}
    html = S.page("several")
    chips = re.findall(r'<div class="hchip" data-s="(\w+)">.*?</div>', html)
    assert chips == ["Total", "Crypto", "TradFi", "BTC"]
    total = re.search(r'data-s="Total">(.*?)</div>', html).group(1)
    assert "<em>" not in total and f"<b>{home_page.usd_b(usd['Total'])}</b>" in total
    for k in ("Crypto", "TradFi", "BTC"):
        card = re.search(rf'data-s="{k}">(.*?)</div>', html).group(1)
        pct = D(usd[k]) / D(usd["Total"]) * 100
        assert re.search(r"<em>([\d.]+)%</em><b>\$([\d.]+)B</b>", card).groups() == (
            str(pct.quantize(D("0.1"))), str((D(usd[k]) / D(10) ** 9).quantize(D("0.01")))), k
    #: THE ALL PERIOD'S POINTS IN THE PAGE, THE OPEN HOUR LAST — the chart's
    data = json.loads(re.search(r'<script id="hoid" type="application/json">(.*?)</script>', html).group(1))
    assert data == win and data["w"] == "All"


def test_a_period_the_data_do_not_reach_is_greyed_and_said_once():
    def menu(state, with_history=True, hours=None):
        html = S.page(state, with_history=with_history, hours=hours)
        box = re.search(r'<div class="hdd" data-menu="oi">.*?</div></div>', html).group(0)
        return (re.findall(r'data-k="(\w+)"( disabled)?', box), _text(re.search(r'<div class="hnote">.*?</div>', box).group(0))
                if "hnote" in box else None, re.search(r'class="dd"[^>]*><span>(\w+)</span>', box).group(1))
    #: WITH THE HISTORY BEFORE THE CAPTURE (lot 5): a period starting in the gap between them greyed, never the capture's
    #: few days stretched over its width; the gap said
    items, note, chosen = menu("several")
    assert chosen == "All" and [k for k, off in items if not off] == ["24H", "7D", "180D", "1Y", "All"]
    assert note == "No data 1 Aug to 30 Nov 2026"
    items, note, _ = menu("one")
    assert [k for k, off in items if not off] == ["24H", "180D", "1Y", "All"] and note == "No data 1 Aug to 30 Nov 2026"
    items, note, _ = menu("watching")
    assert [k for k, off in items if not off] == ["24H", "180D", "1Y", "All"] and note == "No data 1 Aug to 30 Nov 2026"
    #: THE CAPTURE ALONE (no history file): a period longer than it greyed
    items, note, chosen = menu("one", with_history=False)
    assert chosen == "All" and [k for k, off in items if not off] == ["24H", "All"]
    assert re.fullmatch(r"History since \d{1,2} [A-Z][a-z]{2}", note)
    items, note, _ = menu("several", with_history=False)
    assert [k for k, off in items if not off] == ["24H", "7D", "All"] and note
    items, note, _ = menu("watching", with_history=False, hours=400 * 24)                  # four hundred days of capture
    assert [k for k, off in items] == list(home_page.PERIODS) and not any(off for _, off in items) and note is None
    items, note, _ = menu("none")
    assert [k for k, off in items if not off] == ["All"] and note is None


def test_the_i_says_the_source_and_the_limits_never_on_the_page_itself():
    html = S.page("several")
    pop = re.search(r'<div class="hpop" role="note" hidden>(.*?)</div>', html).group(1)
    assert _text(pop).startswith("Open interest on Hyperliquid Hyperliquid's perp markets only, all of them, in dollars.")
    assert "TradFi: every non-crypto market" in pop and "%: share of the Total." in pop
    #: THE HISTORY BEFORE THE CAPTURE (lot 5, the scenes' history cut at 2026-07-31 20:00): its first day, its source,
    #: the days its Total is Crypto alone, the days without HIP-3, the days without data before the capture
    assert pop.endswith("<p>History since 20 May 2023.</p><p>Until 31 Jul 2026: Ironflow (CC BY-NC 4.0), every 4 hours.</p>"
                        "<p>Before 13 Oct 2025: Total = Crypto.</p><p>No TradFi 13 Oct 2025 to 29 Apr 2026: missing from the "
                        "source, Total without it.</p><p>No data 1 Aug to 30 Nov 2026.</p>"), pop
    assert "perp markets only" not in _text(html.replace(pop, ""))


def test_the_i_credits_hydromancer_with_a_link_over_the_hours_it_gives():
    """Lot 5, August to 17 November 2026 from Hydromancer (CC BY 4.0: credit and a link); the history ending there, the
    days without data are those until the capture."""
    from datetime import datetime, timezone
    from openinterests.market import home_oi
    capture = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp() * 1000)
    win = {"first": 1_684_555_200_000, "history": [home_oi.HYDROMANCER[1], capture]}
    pop = home_page.info_pop(win)
    assert pop.endswith("<p>History since 20 May 2023.</p><p>Until 31 Jul 2026: Ironflow (CC BY-NC 4.0), every 4 hours.</p>"
                        '<p>1 Aug to 17 Nov 2026: <a href="https://hydromancer.xyz" target="_blank" rel="noopener '
                        'noreferrer">Hydromancer</a> (CC BY 4.0), every 4 hours.</p><p>No data 18 to 30 Nov 2026.</p></div>'), pop


def test_nothing_kept_yet_the_cards_say_a_dash_and_the_chart_is_empty():
    html = S.page("none")
    assert re.findall(r'data-s="\w+">.*?<b>(.*?)</b>', html) == ["—"] * 4
    assert '<script id="hoid" type="application/json">{}</script>' in html


# -- Markets' first three -----------------------------------------------------------------------------------------------

#: AN ACCOUNT'S SETTING: Crypto only at 4h, a theme of its own (Overview: Funding in %/8h and the 1h volume's rise)
ACCOUNT = dict(columns.default(), view="positioning", scope={"tf": "4h", "types": ["Crypto"], "where": [columns.FLOOR]},
               custom={"overview": {"columns": [
                   {"metric": "funding", "order": "highest", "window": "%/8h", "name": "Funding"},
                   {"metric": "volume_change", "order": "highest", "window": "1h"},
                   {"metric": "price_change", "order": "lowest", "window": "24h", "name": "Losers",
                    "where": [{"op": "below", "v": ["0"], "metric": "price_change", "window": "24h"}]}]}})


def _markets_first_three(cap, bases, facts, config, now_ms):
    """{theme: [[coin, …] per column]}: the first three rows of each column of Markets' own page at `config`."""
    out = {}
    for view, _ in columns.VIEWS:
        html = columns.board(cap, bases=bases, config=dict(config, view=view), now_ms=now_ms, extra=facts)
        cols = re.findall(r'<section class="rd(?! ideas)[^"]*" data-col="\d+">(.*?)</section>', html, re.S)
        out[view] = [re.findall(r'class="row cr[^"]*"[^>]* data-coin="([^"]+)"', c)[:3] for c in cols]
    return out


def _home_first_three(html):
    """{theme: [[coin, …] per card]}: each theme's block cut at the next, each card at the next."""
    return {re.match(r'"(\w+)"', th).group(1): [re.findall(r'class="hcr" [^>]*data-coin="([^"]+)"', c)
                                                for c in th.split('<div class="hcard"')[1:]]
            for th in html.split('<div class="hth" data-view=')[1:]}


def _theme(html, view):
    return html.split(f'<div class="hth" data-view="{view}">')[1].split('<div class="hth"')[0]


@pytest.mark.parametrize("config", (columns.default(), ACCOUNT), ids=("product", "account"))
def test_each_card_s_first_three_are_markets_own_for_the_same_setting(config):
    cap, bases, facts = S.real()
    now = cap["t_ms"] + 60_000
    table = columns.facts(cap, bases, facts, now_ms=now)
    got = _home_first_three(home_page.cards(table, config, cats=columns.categories_read(cap)))
    want = _markets_first_three(cap, bases, facts, config, now)
    assert set(got) == {v for v, _ in columns.VIEWS} and got == want
    assert sum(len(c) for cs in got.values() for c in cs) >= 30


def test_the_account_s_types_and_period_rank_its_cards():
    cap, bases, facts = S.real()
    table = columns.facts(cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    crypto = home_page.cards(table, ACCOUNT, cats=True)
    every = home_page.cards(table, columns.default(), cats=True)
    assert "xyz:" in every and "xyz:" not in crypto
    #: OVERVIEW AS THE ACCOUNT CHANGED IT: its three columns, Funding per hour on the Home, whatever its Markets unit
    ov = _theme(crypto, "overview")
    assert re.findall(r'class="hct" href="[^"]*">([^<]+)<', ov)[0] == "Funding"
    assert len(re.findall(r'<div class="hcard"', ov)) == 3
    assert all(x.endswith("%/h") for x in re.findall(r'<b class="hcv[^"]*">([^<]+)</b>', ov.split('<div class="hcard"')[1]))


def test_a_card_s_title_opens_markets_on_its_theme_and_column_with_the_account_s_types():
    cap, bases, facts = S.real()
    table = columns.facts(cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    html = home_page.cards(table, ACCOUNT, cats=True)
    hrefs = re.findall(r'class="hct" href="([^"]+)"', html)
    q = parse_qs(urlsplit(hrefs[-1].replace("&amp;", "&")).query)
    assert urlsplit(hrefs[0]).path == "/markets/" and q["theme"] == ["flows"] and q["type"] == ["Crypto"] and q["col"]
    pos = [parse_qs(urlsplit(x.replace("&amp;", "&")).query)["col"][0] for x in hrefs if "theme=positioning" in x]
    assert pos[:2] == ["oi-rising-as-price-rises", "oi-rising-as-price-falls"]
    assert "type=" not in home_page.cards(table, columns.default(), cats=True)


def _card_states(html):
    """{card title: « rows » | « none » | « dash »}."""
    out = {}
    for c in html.split('<div class="hcard"')[1:]:
        name = re.search(r'class="hct"[^>]*>([^<]+)', c).group(1)
        out[name] = "rows" if 'class="hcr"' in c else "none" if home_page.NONE in c else "dash"
    return out


def test_an_empty_column_says_none_right_now_only_once_its_markets_were_read():
    """UNKNOWN is never FLAT (code review of 40fbaabd): a column whose markets are all unread — no facts pass, the capture
    current — says « — », as a capture not read; « None right now » when markets were read and none qualifies."""
    cap, bases, _facts = S.real()
    got = _card_states(home_page.cards(columns.facts(cap, bases, None, now_ms=cap["t_ms"] + 60_000), columns.default(),
                                       cats=True))
    for name in ("Gainers", "Losers", "Uptrend · 1D", "Oversold · 4H", "Spot buying", "Perps selling"):
        assert got[name] == "dash", name
    #: READ, NONE QUALIFIES: the open interest read on every market, none up 2 % — « None right now »
    assert got["OI rising as price rises"] == "none" and got["Most traded"] == "rows"
    #: NO MARKET AT ALL: nothing read
    assert home_page.NONE not in home_page.cards({}, columns.default(), cats=True)
    late = S.page("stale")
    assert home_page.NONE not in late and 'class="hcr"' not in late and '<div class="hnone">—</div>' in late
    assert "Data delayed" in _text(_section(late, "hmk"))
    assert "Data delayed" not in _text(S.page("several"))


def test_markets_says_no_subtitle_no_scope_line_and_no_link_of_its_own():
    """Vincent, 2026-12-09: no line under a title, no scope line, no « Markets › »: a card's title is the way in."""
    mk = _section(S.page("several"), "hmk")
    assert re.findall(r"<h2>([^<]+)</h2>", mk) == ["Markets"]
    assert "Markets ›" not in _text(mk) and 'href="/markets/"' not in mk and "Price & momentum" not in mk
    assert re.findall(r'data-menu="mtf".*?class="dd"[^>]*><span>(\w+)</span>', mk) == ["24h"]
    assert 'class="hmkc hwait" aria-busy="true" inert=""' in mk                   # blurred until the account's part


# -- the watchlist ----------------------------------------------------------------------------------------------------

def test_the_watchlist_s_rows_say_markets_figures_on_its_own_period():
    table = S.rows()
    html = home_page.watch_block(table, ["BTC", "xyz:NVDA", "GONE"], "4h")
    assert re.findall(r'class="hwr" [^>]*data-coin="([^"]+)"', html) == ["BTC", "xyz:NVDA", "GONE"]
    assert _text(re.search(r'<div class="hwh">.*?</div>', html).group(0)) == (
        "Asset 4h Open interest OI % 4h Funding Vol Perps 4h Vol Spot 4h")
    btc = re.search(r'data-coin="BTC">(.*?)</a>', html).group(1)
    cells = re.findall(r'<span class="hwc[^"]*">(.*?)</span>(?=<span|$)', btc)
    f = table["BTC"]
    assert _text(cells[0]) == columns.value_text("price_change", columns.value(f, "price_change", "4h"), "4h")
    assert _text(cells[1]) == home_page.money(f["oi"]) and re.fullmatch(r"\$\d+\.\d\dB", _text(cells[1]))
    assert _text(cells[3]).endswith("%/h")
    assert re.fullmatch(r"\$[\d.]+[BMK] [+−-]?[\d.]+%", _text(cells[4]))       # Vol Perps, its change under it
    #: NO SPOT MARKET: « — »; NOT IN THE CAPTURE: every figure « — », never a guess
    nvda = re.search(r'data-coin="xyz:NVDA">(.*?)</a>', html).group(1)
    assert _text(re.findall(r'<span class="hwc[^"]*">(.*?)</span>(?=<span|$)', nvda)[5]) == "—"
    gone = re.search(r'data-coin="GONE">(.*?)</a>', html).group(1)
    assert set(re.findall(r'<span class="hdash">(.)</span>', gone)) == {"—"} and "$" not in _text(gone)


def test_a_late_capture_never_shows_its_price_as_current():
    """Code review of 40fbaabd: the capture past its time, a row's price « — », as Markets says it."""
    cap, bases, facts = S.real()
    table = columns.facts(cap, bases, facts, now_ms=S.now_of("stale"))
    assert table["BTC"].get("mark") is not None                                  # the facts keep the mark
    row = home_page.watch_row("BTC", table["BTC"], "24h", late=True)
    assert _text(re.search(r'<span class="hwn">(.*?)</span>(?=<span class="hwc)', row).group(1)) == "BTC —"
    got = home_page.part(table, columns.default(), {"coins": ["BTC"]}, cats=True, late=True, read=False)
    assert ui.price_text(table["BTC"]["mark"]) not in got["watch"]["html"]
    assert ui.price_text(table["BTC"]["mark"]) in home_page.watch_row("BTC", table["BTC"], "24h")


def test_a_funding_column_on_binance_shows_binance_s_rate():
    """Code review of 40fbaabd: the column's venue (`source`), as Markets' row reads it — per hour on the Home."""
    f = dict(S.rows()["BTC"], src={"Binance": {"funding": {"": D("0.00003")}}})
    spec = {"metric": "funding", "order": "highest", "window": "%/8h", "source": "Binance"}
    assert re.search(r'<b class="hcv[^"]*">([^<]+)</b>', home_page.card_row("BTC", f, spec)).group(1) == "0.0030%/h"
    hl = re.search(r'<b class="hcv[^"]*">([^<]+)</b>', home_page.card_row("BTC", f, dict(spec, source=None))).group(1)
    assert hl == home_page.funding_h(f)[0] and hl != "0.0030%/h"


def test_no_watchlist_block_for_an_empty_list_or_a_visitor():
    assert home_page.watch_block(S.rows(), [], "24h") == ""
    html = S.page("several")
    assert '<section class="hsec hwl" id="hwl" hidden></section>' in html and 'class="hwr"' not in html


def test_the_watchlist_money_is_the_mock_ups():
    assert [home_page.money(x) for x in (2_214_000_000, 391_140_000, 950_000, 12)] == [
        "$2.21B", "$391.1M", "$950.0K", "$12.00"]


# -- the account's part and a visitor's Markets ---------------------------------------------------------------------

def test_the_part_says_the_account_s_watchlist_and_its_markets_setting():
    table = S.rows()
    config = dict(ACCOUNT, scope_v=42)
    got = home_page.part(table, config, {"coins": ["ETH"], "v": 3, "tf": "1h"}, cats=True, late=False)
    assert got["watch"]["tf"] == "1h" and got["watch"]["n"] == 1 and 'data-coin="ETH"' in got["watch"]["html"]
    assert got["markets"]["tf"] == "4h" and got["markets"]["scope_v"] == 42 and got["markets"]["scope"] == ACCOUNT["scope"]
    assert got["markets"]["html"] == home_page.cards(table, config, cats=True)
    assert home_page.part(table, config, {"coins": []}, cats=True, late=False)["watch"] == {"tf": "24h", "n": 0, "html": ""}


def test_a_visitor_s_markets_at_another_period_is_the_product_s_setting():
    table = S.rows()
    got = home_page.visitor_markets(table, "1h", cats=True)
    conf = columns.default()
    conf["scope"]["tf"] = "1h"
    assert got == {"tf": "1h", "html": home_page.cards(table, conf, cats=True)}
    assert home_page.visitor_markets(table, "2h", cats=True)["tf"] == "24h"


def test_the_page_refreshes_in_place_through_its_own_hook():
    """`ui.LIVE_JS`'s `again` lets a page that defines `oiInPlace` draw its new version — the chart, the watchlist and an
    open menu kept."""
    js = ui.assets()[ui.SCRIPT_FILE]
    assert "window.oiInPlace&&window.oiInPlace(nw)" in js and "window.oiInPlace=function(nw)" in home_page.JS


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


#: THE DEFAULT PAGE IS THE HOME (Vincent, 2026-12-02: « la page d'ouverture par défaut doit etre la Home, pas Markets »):
#: every way into the app that names no page of its own — the landing's links, the end of a session, Connect closed over
#: an account's page — opens the Home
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


# -- the import graph, nobody's page --------------------------------------------------------------------------------

FORBIDDEN = ("openinterests.account", "openinterests.execution", "openinterests.notify", "openinterests.orders")


def test_the_home_s_module_and_the_ideas_brick_import_no_account_order_execution_or_notify_module():
    for f in ("src/openinterests/app/home_page.py", "src/openinterests/ideas/home_ideas.py"):
        tree = ast.parse((ROOT / f).read_text())
        names = {(n.module or "") + "." + a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)
                 for a in n.names} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not [n for n in names if n.startswith(FORBIDDEN)], (f, names)


def test_reading_the_ideas_brick_loads_no_account_execution_notify_or_page_module():
    """The Break / Bounce engine's views read for a page (`ideas/home_ideas.py`, the former Home's; still a brick):
    nothing of an account, an order or a page loaded."""
    import os
    import subprocess
    import sys
    run = ("import sys\nfrom openinterests.ideas import home_ideas\n"
           "from openinterests.ideas import system_rules\n"
           "home_ideas.read([], {}, system_rules.latest('break-bounce'), current=True)\nprint('\\n'.join(sorted(sys.modules)))")
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    out = subprocess.run([sys.executable, "-c", run], capture_output=True, text=True, env=env)
    assert out.returncode == 0, out.stderr
    loaded = set(out.stdout.split())
    assert "openinterests.ideas.hypotheses" in loaded
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN[:3] + ("openinterests.app",))) == []


def test_the_home_reads_no_personal_file(tmp_path, caplog):
    """Nobody's page (plan A3): rendered by the common pass, it asks no account's file — the capture and the open
    interest's files only; nothing kept yet, an empty chart, never a page unrendered."""
    import logging
    from openinterests.app import pages
    caplog.set_level(logging.ERROR)
    cap, bases, facts = S.real()
    html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert '<script id="hoid" type="application/json">{}</script>' in html and 'class="hcr"' in html
    assert not [r for r in caplog.records if "no account named" in r.getMessage() or "home" in r.getMessage()]


def test_market_outlook_and_trade_signals_are_no_longer_on_the_home():
    """Vincent, 2026-12-09: « Oui, tout retirer » — their bricks still run, the Home no longer reads them."""
    html = S.page("several")
    assert "Market Outlook" not in _text(html) and "Trade Signals" not in _text(html)
    src = (ROOT / "src/openinterests/app/pages.py").read_text()
    home = src[src.index("def home("):src.index("\ndef ", src.index("def home(") + 1)]
    assert "home_ideas" not in home and "outlook" not in home.split('"""')[-1]
