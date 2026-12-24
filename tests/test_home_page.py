"""THE HOME (framings `openinterests-reviews/107-app-pages` and `109-spotting`, mock-ups validated by Vincent on 2026-12-23).

On a real capture's facts (357 markets) and the open interest's hours as the capture writes them (`tests/home_scene.py`):
the strip, its change over 24 hours; the ⓘ; Trending from the scan's record, old or absent; the watchlist's rows; a capture
late or absent; the account's part; the nav Home · Markets · Portfolio; the Watchlist's former addresses to the Home; the strategy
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


# -- the strip ---------------------------------------------------------------------------------------------------------

def _strip(html):
    return re.search(r'<section class="hoi[^"]*".*?</section>', html, re.S).group(0)


def test_dollars_in_billions_a_tie_upward():
    assert home_page.usd_b(1_125_000_000) == "$1.13B" and home_page.usd_b(8_844_999_999) == "$8.84B"


def test_the_strip_says_the_total_and_its_three_parts_which_make_it():
    win = S.window("several", "30D")
    usd = {k: v[-1] for k, v in win["usd"].items()}
    html = _strip(S.page("several"))
    assert f'<b class="tot">{home_page.usd_b(usd["Total"])}</b>' in html
    parts = re.findall(r'<i class="lab">([^<]+)</i><span class="usd">([^<]+)</span><span>([\d.]+)%</span>', html)
    assert [p[0] for p in parts] == ["BTC", "Other crypto", "TradFi"]
    assert [p[1] for p in parts] == [home_page.usd_b(x) for x in (usd["BTC"], usd["Crypto"] - usd["BTC"], usd["TradFi"])]
    assert abs(sum(D(p[2]) for p in parts) - 100) <= D("0.2")


def _ctx(**markets):
    """{coin: a capture's five values}, `coin=(contracts, price)`; « xyz_A » is xyz:A."""
    return {c.replace("_", ":"): [str(q), str(px), str(px), "0", "0"] for c, (q, px) in markets.items()}


def test_the_total_s_change_is_measured_between_two_captures_one_period_apart():
    cap = {"t_ms": 1, "ctx": _ctx(BTC=(10, 100), xyz_A=(100, 5))}                  # $1,500
    #: CONTRACTS TIMES PRICE ON BOTH SIDES; no capture kept within ten minutes of the period's start: unread
    assert home_page.total_change(cap, _ctx(BTC=(10, 80), xyz_A=(100, 4))) == D("25")
    assert home_page.total_change(cap, cap["ctx"]) == 0
    assert home_page.total_change(cap, {}) is home_page.total_change(cap, None) is home_page.total_change(None, {}) is None


def test_the_total_s_change_counts_the_markets_both_captures_hold():
    cap = {"t_ms": 1, "ctx": _ctx(BTC=(10, 100), xyz_A=(100, 5), NEW=(1, 1))}
    #: XYZ UNREAD A DAY AGO: unknown, never +50 %; a market of no weight is left out of both sides, never a change's sign
    assert home_page.total_change(cap, _ctx(BTC=(10, 100))) is None
    assert home_page.total_change(cap, _ctx(BTC=(10, 100), xyz_A=(100, 5))) == 0
    assert home_page.total_change(cap, _ctx(BTC=(10, 100), xyz_A=(100, 5), GONE=(4, 1))) == 0
    #: LISTED SINCE, NOT TRADED YET: no open interest is a figure, not a hole
    cap["ctx"].update(_ctx(ZERO=(0, 5)))
    assert home_page.total_change(cap, _ctx(BTC=(10, 80), xyz_A=(100, 4))) == D("25")


def test_a_strip_s_figure_that_cannot_be_computed_is_n_a_and_never_stops_the_pages(tmp_path, monkeypatch):
    from openinterests.app import pages
    monkeypatch.setattr(home_page, "total_change", lambda *a: 1 / 0)
    cap, bases, facts = S.real()
    S.write_trending(tmp_path, S.record(cap["t_ms"], **S.SPOTTED))
    with S.history(False):
        S.write_history(tmp_path, 48, cap["t_ms"])
        html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert _change(html) == "N/A" and _cards(html)


def _change(html):
    return _text(re.search(r"<em[^>]*>(.*?)</em>", _strip(html)).group(1))


def test_the_strip_s_change_is_the_captures_own():
    from openinterests.market import capture
    cap, bases, _facts = S.real()
    dollars = lambda ctx: sum(D(v[capture.OI]) * D(v[capture.MARK]) for v in ctx.values())        # noqa: E731
    want = columns.value_text("oi_change", (dollars(cap["ctx"]) / dollars(bases["24h"]) - 1) * 100)
    assert _change(S.page("several")) == want
    #: THE PERIOD IS THE WATCHLIST'S ALONE: none for everybody's page
    assert "<button type=\"button\" data-tf" not in S.page("several") and '<i class="lab per">24h</i>' in S.page("several")


def test_the_strip_is_late_on_its_own_data_s_age(tmp_path):
    """The capture current, the open interest's sums older than it may be: the strip alone says it."""
    from openinterests.app import pages
    cap, bases, facts = S.real()
    now = cap["t_ms"] + 60_000
    def drawn(age):
        with S.history(False):
            S.write_history(tmp_path / str(age), 48, now - age * 60_000)
            S.write_trending(tmp_path / str(age), S.record(cap["t_ms"], **S.SPOTTED))
            return pages.home(tmp_path / str(age), cap, bases, facts, now_ms=now)
    old, fresh = drawn(20), drawn(5)
    assert "Data delayed" in _strip(old) and "$" not in re.sub(r'<span class="wt".*?</span>', "", _text_of_strip(old))
    assert "Data delayed" not in _strip(fresh) and '<main class="hm late"' not in old and _cards(old)[0]["chg"] == "+4.9%"


def _text_of_strip(html):
    return _strip(html).split("<template")[0]


def test_the_i_says_the_source_and_the_limits_never_on_the_page_itself():
    html = S.page("several")
    note = re.search(r'<template id="hoinfo".*?</template>', html).group(0)
    assert _text(note) == ("Open interest on Hyperliquid Its perp markets only, all of them, in dollars. "
                           "TradFi: stocks, indices, commodities, FX, pre-IPO, rates.")
    assert 'data-sheet="hoinfo"' in html and "perp markets only" not in _text(html.replace(note, ""))


@pytest.mark.parametrize("state", ("stale", "out", "none"))
def test_late_or_not_read_no_figure_is_said_current(state):
    html = S.page(state)
    main = html[html.index('<main class="hm late"'):html.index("</main>")]
    assert "Data delayed" in main
    #: THE LIVE FIGURES ALONE: the strip's, each card's 24h change and price, its curve where no capture is read
    shown = lambda x: _text(re.sub(r'<span class="wt" aria-hidden="true">.*?</span>', "", x))    # noqa: E731
    assert not re.search(r"\$\d|\d%", shown(_strip(main)))
    assert {(c["px"], shown(c["chg_html"])) for c in _cards(main)} == (set() if state == "none" else {("", "")})
    #: WHAT WAS SPOTTED STAYS LEGIBLE: the logo, the name, the age, the values and their z-scores
    for c in _cards(main):
        assert c["html"].count('class="wt"') == 2 and ui.short(c["coin"]) in shown(c["html"]) and c["age"].endswith("ago")
        assert any(v and z for _k, v, z, _on in c["lines"]) and ("<path" in c["html"]) is (state == "stale")
    assert "Data delayed" not in _text(S.page("several"))


# -- trending ----------------------------------------------------------------------------------------------------------

def _cards(html) -> list:
    """Each card in the page's order: its class, its attributes, its text."""
    out = []
    for half in re.findall(r'<div class="thf" data-c="\w+".*?</div></div>', html, re.S):
        for a in re.findall(r'<a class="tcd.*?</a>', half, re.S):
            chg = re.search(r'<span class="tpc"><b class="\w*">(.*?)</b>', a).group(1)
            out.append({**dict(re.findall(r'data-(\w+)="([^"]*)"', a)), "class": re.search(r'data-c="(\w+)"', half).group(1),
                        "html": a, "chg": _text(chg), "chg_html": chg, "price": _text(re.search(r'<span class="tcx">(.*?)</span></span>', a).group(1)),
                        "curve": re.search(r'<span class="tcv( \w+)?">', a).group(1), "tones": re.findall(r'<em class="([\w ]+)">(.*?)</em>', a), "age": _text(re.search(r'class="tag">(.*?)</i>', a).group(1)),
                        "lines": [(k, _text(v), _text(z), bool(on)) for on, k, v, z in
                                  re.findall(r'<span class="trd( on)?"><i>(.*?)</i><b>(.*?)</b><em[^>]*>(.*?)</em>', a)]})
    return out


def test_trending_is_the_record_in_its_order_with_the_page_s_own_price_and_change():
    cards, table = _cards(S.page("several")), S.rows()
    assert {c: [x["coin"] for x in cards if x["class"] == c] for c in S.SPOTTED} == {c: list(v) for c, v in S.SPOTTED.items()}
    zec = cards[0]
    assert (zec["px"], zec["chg"], zec["age"]) == (ui.price_text(table["ZEC"]["mark"]), "+4.9%", "33m ago")
    assert zec["lines"][0] == ("OI", "+4.2%", "4.3", True) and 'href="/asset/zec/"' in zec["html"] and zec["lw"] == "Broke Prev week High"
    #: EACH MARKET ITS CURVE, the spotted hour in white; the level white when it is strong
    assert all(x["html"].count("<path") == 2 for x in cards) and "<i class=on style" in zec["html"] and "<i style" in cards[1]["html"]
    assert cards[1]["rsi"] == "Bullish RSI divergence" and "lw" not in cards[2]
    #: THE PRICE IS READ ON THE CARD; its curve in the 24h change's colour, as Markets' (Vincent, 2026-12-24)
    assert all(x["price"] == x["px"] != "" for x in cards)
    assert {(x["chg"][0], x["curve"]) for x in cards} == {("+", " pos"), ("−", " neg")}


def test_a_z_score_takes_the_colour_of_its_side_from_2_and_a_ground_from_3():
    cards = _cards(S.page("several"))
    assert [x["tones"] for x in cards[:3]] == [[("pos x", "4.3"), ("pos x", "6.1"), ("pos", "2.7"), ("pos", "2.2")],
                                               [("neg x", "−3.4")], [("pos x", "5.0"), ("neg", "−2.1")]]
    #: JUDGED AS SHOWN: « 2.9 » has no ground, « 3.0 » has one; under the scan's mark, no colour
    drawn = lambda z, strong=True: home_page._reading({"label": "OI", "value": "+1%", "z": z, "strong": strong})   # noqa: E731
    assert [re.search(r"<em(.*?)>(.*?)</em>", drawn(z)).groups() for z in (2.0, 2.9, 3.0, -3.0, -2.9)] == [
        (' class="pos"', "2.0"), (' class="pos"', "2.9"), (' class="pos x"', "3.0"), (' class="neg x"', "−3.0"), (' class="neg"', "−2.9")]
    assert "<em>1.9</em>" in drawn(1.9, False)


def test_late_data_leave_no_price_on_a_card_and_a_curve_without_colour():
    cards = _cards(S.page("stale"))
    assert cards and all('<span class="tcx"><span class="wt"' in x["html"] and x["curve"] is None and x["px"] == "" for x in cards)


def test_a_value_not_read_is_a_dash_and_a_missing_z_score_an_empty_place():
    cards = _cards(S.page("several"))
    assert "<i>Shorts closed</i><b><s></s></b><em><s></s></em>" in cards[1]["html"]
    assert cards[2]["lines"][1] == ("OI", "+0.6%", "", False) and "<i>OI</i><b>+0.6%</b><em></em>" in cards[2]["html"]
    #: A MINUS IS A MINUS, never on 0.0
    assert [z for _k, _v, z, _on in cards[1]["lines"]] == ["−3.4", "−0.2", "1.1", "0.0", ""]


def test_an_old_record_is_shown_with_its_age_and_no_record_is_no_block(tmp_path):
    from openinterests.app import pages
    cap, bases, facts = S.real()
    now = cap["t_ms"] + 60_000
    drawn = lambda: pages.home(tmp_path, cap, bases, facts, now_ms=now)                           # noqa: E731
    assert 'id="htr"' not in drawn() and 'id="hoi"' in drawn() and 'id="hwl"' in drawn()
    S.write_trending(tmp_path, S.record(cap["t_ms"] - 3 * 86_400_000, **S.SPOTTED))
    cards = _cards(drawn())
    assert len(cards) == 13 and cards[0]["age"] == "72h ago" and cards[0]["chg"] == "+4.9%"
    #: TORN, OR OF ANOTHER FORM: no block, the page whole
    for bad in ("{", "[]", '{"v": 2, "lists": {}}', '{"v": 1, "lists": {"Crypto": 7}}'):
        (tmp_path / home_page.TRENDING).write_text(bad)
        assert 'id="htr"' not in drawn() and 'id="hoi"' in drawn()


def test_the_same_record_and_capture_a_minute_later_are_the_same_bytes(tmp_path):
    """The minute's read redraws only what changed (`ui.LIVE_JS`): no clock in the page."""
    from openinterests.app import pages
    cap, bases, facts = S.real()
    S.write_trending(tmp_path, S.record(cap["t_ms"] - 8 * 60_000, **S.SPOTTED))
    drawn = lambda c, after: pages.home(tmp_path, c, bases, facts, now_ms=cap["t_ms"] + after * 60_000)   # noqa: E731
    assert drawn(cap, 1) == drawn(cap, 2) and drawn(None, 1) == drawn(None, 2)
    #: A NEW CAPTURE IS ANOTHER VERSION
    named = lambda html: re.search(r'data-served="(\w+)"', html).group(1)                          # noqa: E731
    assert named(drawn(cap, 1)) != named(drawn({**cap, "t_ms": cap["t_ms"] + 60_000}, 2))


def test_a_curve_is_the_page_s_own_day_of_marks_and_ends_at_the_price_shown():
    cap = {"t_ms": 86_400_000 * 9, "ctx": {"A": ["1", "110", "110", "0", "4000000"]}, "prev_day": {"A": "100"}}
    kept = {cap["t_ms"] - h * 3_600_000: {"A": 100 + h} for h in (30, 24, 23, 1)}
    lines = home_page.trend_lines({"lists": {"Crypto": [{"coin": "A"}, {"coin": "GONE"}]}}, cap, kept)
    #: UNDER MARKETS' $5M A DAY TOO; from the 24h change's own base
    assert [round(px) for _t, px in lines["A"]] == [100, 123, 101, 110] and list(lines) == ["A"]


def test_a_range_shows_the_price_between_its_low_and_its_high_never_further_than_one_percent():
    from tests.test_markets_levels import market
    at = lambda px: re.search(r'<b style="left:([\d.]+)%"', columns.range_drawing(market(px, "100", "80")["lvl"]["day"]) or "")  # noqa: E731
    assert float(at("90").group(1)) == 50 and float(at("100").group(1)) == 76 and float(at("80").group(1)) == 24
    assert float(at("100.5").group(1)) == 88 and at("101.1") is None and at("79") is None
    #: JUDGED AS SHOWN, as the list is: « 1.0% over » is in it, and drawn at the end
    assert float(at("101.04").group(1)) == 100 and float(at("79.18").group(1)) == 0
    words = lambda px, listed="": _text(home_page.level_words(market(px, "100", "80"), "day", listed))   # noqa: E731
    assert words("99.9") == "0.1% under Prev day High" and words("99.9", "Prev day") == "0.1% under High"
    assert words("80.01") == "At Prev day Low"


# -- the watchlist ----------------------------------------------------------------------------------------------------

def _watched(html) -> dict:
    """{coin: {cell: its text}}"""
    out = {}
    for row in html.split('<div class="hwr"')[1:]:
        cells = re.findall(r'<span class="(\w+)" role="cell">(.*?)</span>(?=<span class="\w+" role="cell">|</div>)', row, re.S)
        out[re.search(r'data-coin="([^"]+)"', row).group(1)] = {k: _text(x) for k, x in cells}
    return out


def test_the_watchlist_s_rows_say_markets_figures_at_the_page_s_period():
    table = S.rows()
    html = home_page.watch_block(table, ["BTC", "xyz:NVDA", "GONE"], "4h")
    got = _watched(html)
    assert list(got) == ["BTC", "xyz:NVDA", "GONE"]
    assert re.findall(r'role="columnheader">([^<]*)</span>', html) == [
        "Price", "Change", "", "Level", "Volume", "Volume spot", "Open interest", "OI %", "Funding APR"]
    btc, f = got["BTC"], table["BTC"]
    said = lambda m: columns.value_text(m, columns.value(f, m, "4h"), "4h")                       # noqa: E731
    assert btc["wp"] == ui.price_text(f["mark"]) and btc["wc"] == said("price_change") and btc["wi"] == said("oi")
    assert btc["wo"].replace(" ", "") == said("volume_usd") + said("volume_x")
    #: NO SPOT MARKET: nothing; NOT IN THE CAPTURE: « N/A », never a guess
    assert got["xyz:NVDA"]["ws"] == "" and {got["GONE"][k] for k in ("wp", "wc", "wi")} == {"N/A"}
    assert got["GONE"]["wlv"] == "Level N/A"                         # its name is a phone's, its head a computer's


def test_a_watched_market_says_its_nearest_level_within_one_percent():
    from tests.test_markets_levels import market
    cell = lambda f: _watched(home_page.watch_block({"A": f}, ["A"], "24h"))["A"]["wlv"]          # noqa: E731
    assert cell(market("99.3", "100", "80")) == "0.7% under Prev day High"
    assert cell({k: v for k, v in market("99.3", "100", "80").items() if k != "lvl"}) == "Level N/A"


@pytest.mark.parametrize("broken", ("facts", "trend_lines", "oi_block", "trend_block"))
def test_a_block_that_fails_is_not_read_and_never_stops_the_pages(tmp_path, monkeypatch, caplog, broken):
    from openinterests.app import pages
    cap, bases, facts = S.real()
    owner = columns if broken == "facts" else home_page
    real = getattr(owner, broken)

    def fail(*a, **k):
        if broken == "oi_block" and not a[0]:
            return real(*a, **k)
        raise RuntimeError("broken block")
    monkeypatch.setattr(owner, broken, fail)
    S.write_trending(tmp_path, S.record(cap["t_ms"], **S.SPOTTED))
    with S.history(False):
        S.write_history(tmp_path, 48, cap["t_ms"])
        html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert "broken block" in caplog.text
    assert len(_cards(html)) == (0 if broken == "trend_block" else 13)
    #: SAID AS LATE DATA IS, never places blurred for ever
    assert ("Data delayed" in html.split('id="hoi"')[1].split("</section>")[0]) is (broken == "oi_block")
    if _cards(html):
        assert ("Data delayed" in html.split('id="htr"')[1].split("</section>")[0]) is (broken == "facts")


def test_a_level_that_does_not_exist_is_no_level_unread():
    """The facts pass keeps them apart (`markets_facts.period_levels_of`): no candle in the period, or `period_unread`."""
    cap, bases, facts = S.real()
    now = cap["t_ms"] + 60_000
    day = str(cap["t_ms"] - cap["t_ms"] % 86_400_000)
    def cell(**row):
        row = {"period_of": {"": day}, **row}
        doc = dict(facts, markets=dict(facts["markets"], BTC={k: v for k, v in dict(facts["markets"]["BTC"], **row).items() if v}))
        table = columns.facts(cap, bases, doc, now_ms=now)
        return _watched(home_page.watch_block(table, ["BTC"], "24h"))["BTC"]["wlv"]
    far = {"day": "90000", "week": "90000", "quarter": "90000", "year": "90000"}
    low = dict.fromkeys(far, "1")
    #: LISTED THIS WEEK: no previous month, no former quarter; what exists is read, and far
    assert cell(period_high=far, period_low=low) == ""
    assert cell(period_high=far, period_low=low, period_unread={"month": "late"}) == "Level N/A"
    #: YESTERDAY'S PERIODS, OR NO DAILY CANDLE READ: nothing known
    assert cell(period_high=far, period_low=low, period_of={"": "0"}) == "Level N/A"
    assert cell(period_high=None, period_low=None) == "Level N/A"


def test_a_late_capture_never_shows_its_price_as_current():
    cap, bases, facts = S.real()
    table = columns.facts(cap, bases, facts, now_ms=S.now_of("stale"))
    assert table["BTC"].get("mark") is not None                                  # the facts keep the mark
    got = home_page.part(table, columns.default(), {"coins": ["BTC"]}, cats=True, late=True, read=False)
    html = got["watch"]["html"]
    assert ui.price_text(table["BTC"]["mark"]) not in html and got["markets"]["late"] is True
    assert 'class="hsp"' not in html and '>BTC</b>' in html                      # its name stays, no curve


def test_no_watchlist_block_for_an_empty_list_or_a_visitor():
    assert home_page.watch_block(S.rows(), [], "24h") == ""
    html = S.page("several")
    assert '<section class="hwl" id="hwl" hidden></section>' in html and 'data-star="' not in html


# -- the account's part ----------------------------------------------------------------------------------------------

def test_the_part_says_the_account_s_watchlist_at_markets_period():
    table = S.rows()
    config = dict(columns.default(), scope={"tf": "4h", "types": ["Crypto"], "where": [columns.FLOOR]}, scope_v=42)
    got = home_page.part(table, config, {"coins": ["ETH"], "v": 3, "tf": "1h"}, cats=True, late=False)
    #: THE WATCHLIST'S FORMER PERIOD NO LONGER READ; its version, the star's POST needs
    assert got["watch"]["tf"] == got["markets"]["tf"] == "4h" and got["watch"]["n"] == 1 and got["watch"]["v"] == 3
    assert 'data-coin="ETH"' in got["watch"]["html"]
    assert re.findall(r'data-tf="(\w+)" aria-pressed="true"', got["watch"]["html"]) == ["4h"]
    assert got["markets"]["scope_v"] == 42 and got["markets"]["scope"] == config["scope"]
    alone = home_page.part(table, config, {"coins": []}, cats=True, late=False)
    assert alone["watch"] == {"tf": "4h", "n": 0, "v": None, "html": ""}


def test_the_page_refreshes_in_place_through_its_own_hook():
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
    assert '<a class="on" aria-current="page" href="home/">Home</a>' in desk and "Watchlist" not in desk + tabs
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
    interest's files only; nothing kept yet, its strip « N/A », never a page unrendered."""
    import logging
    from openinterests.app import pages
    caplog.set_level(logging.ERROR)
    cap, bases, facts = S.real()
    html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert 'id="hoi"' in html and 'id="hwl"' in html
    assert not [r for r in caplog.records if "no account named" in r.getMessage() or "home" in r.getMessage()]


def test_market_outlook_and_trade_signals_are_no_longer_on_the_home():
    """Vincent, 2026-12-09: « Oui, tout retirer » — their bricks still run, the Home no longer reads them."""
    html = S.page("several")
    assert "Market Outlook" not in _text(html) and "Trade Signals" not in _text(html)
    src = (ROOT / "src/openinterests/app/pages.py").read_text()
    home = src[src.index("def home("):src.index("\ndef ", src.index("def home(") + 1)]
    assert "home_ideas" not in home and "outlook" not in home.split('"""')[-1]
