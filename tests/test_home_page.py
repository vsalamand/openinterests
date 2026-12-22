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
from tests import markets_table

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
    got = home_page.total_changes(cap, {"1h": _ctx(BTC=(10, 80), xyz_A=(100, 4)), "24h": _ctx(BTC=(10, 100), xyz_A=(100, 5)),
                                        "7d": {}})
    #: CONTRACTS TIMES PRICE ON BOTH SIDES; no capture kept within ten minutes of the period's start: unread
    assert got == {"1h": D("25"), "4h": None, "24h": D(0), "7d": None}
    assert set(home_page.total_changes(None, {}).values()) == {None}


def test_the_total_s_change_counts_the_markets_both_captures_hold():
    cap = {"t_ms": 1, "ctx": _ctx(BTC=(10, 100), xyz_A=(100, 5), NEW=(1, 1))}
    #: XYZ UNREAD AN HOUR AGO: unknown, never +50 %; a market of no weight is left out of both sides, never a change's sign
    got = home_page.total_changes(cap, {"1h": _ctx(BTC=(10, 100)), "4h": _ctx(BTC=(10, 100), xyz_A=(100, 5)),
                                        "24h": _ctx(BTC=(10, 100), xyz_A=(100, 5), GONE=(4, 1))})
    assert got["1h"] is None and got["4h"] == 0 and got["24h"] == 0
    #: LISTED SINCE, NOT TRADED YET: no open interest is a figure, not a hole
    cap["ctx"].update(_ctx(ZERO=(0, 5)))
    assert home_page.total_changes(cap, {"1h": _ctx(BTC=(10, 80), xyz_A=(100, 4))})["1h"] == D("25")


def test_a_strip_s_figure_that_cannot_be_computed_is_n_a_and_never_stops_the_pages(tmp_path, monkeypatch):
    from openinterests.app import pages
    monkeypatch.setattr(home_page, "total_changes", lambda *a: 1 / 0)
    cap, bases, facts = S.real()
    with S.history(False):
        S.write_history(tmp_path, 48, cap["t_ms"])
        html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert _text(re.search(r'<em data-w="24h"[^>]*>(.*?)</em>', _strip(html)).group(1)) == "N/A" and 'class="hr" ' in html


def test_the_strip_s_change_is_the_captures_own():
    from openinterests.market import capture
    cap, bases, _facts = S.real()
    dollars = lambda ctx: sum(D(v[capture.OI]) * D(v[capture.MARK]) for v in ctx.values())        # noqa: E731
    want = columns.value_text("oi_change", (dollars(cap["ctx"]) / dollars(bases["24h"]) - 1) * 100)
    assert _text(re.search(r'<em data-w="24h"[^>]*>(.*?)</em>', _strip(S.page("several"))).group(1)) == want


def test_the_strip_is_late_on_its_own_data_s_age(tmp_path):
    """The capture current, the open interest's sums older than it may be: the strip alone says it."""
    from openinterests.app import pages
    cap, bases, facts = S.real()
    now = cap["t_ms"] + 60_000
    def drawn(age):
        with S.history(False):
            S.write_history(tmp_path / str(age), 48, now - age * 60_000)
            return pages.home(tmp_path / str(age), cap, bases, facts, now_ms=now)
    old, fresh = drawn(20), drawn(5)
    assert "Data delayed" in _strip(old) and "$" not in re.sub(r'<span class="wt".*?</span>', "", _text_of_strip(old))
    assert "Data delayed" not in _strip(fresh) and '<main class="hm late"' not in old and 'class="hr" ' in old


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
    assert "Data delayed" in main and home_page.NONE not in main and 'data-coin="' not in main
    shown = re.sub(r'<span class="wt" aria-hidden="true">.*?</span>', "", main.split("<script>")[0] + main.split("</script>")[1])
    assert not re.search(r"\$\d|\d%", _text(shown))
    assert "Data delayed" not in _text(S.page("several"))


def test_one_period_for_the_page():
    html = S.page("several")
    assert set(re.findall(r'data-tf="(\w+)" aria-pressed="true"', html)) == {"24h"} and 'data-menu="' not in html
    assert re.findall(r'data-tf="(\w+)"', _strip(html)) == ["1h", "4h", "24h", "7d"]


# -- the lists ---------------------------------------------------------------------------------------------------------

#: AN ACCOUNT'S SETTING: Crypto only at 4h, a theme of its own (Movers: Funding in %/8h and the 1h volume's rise)
ACCOUNT = dict(columns.default(), view="positioning", scope={"tf": "4h", "types": ["Crypto"], "where": [columns.FLOOR]},
               custom={"movers": {"columns": [
                   {"metric": "funding", "order": "highest", "window": "%/8h", "name": "Funding"},
                   {"metric": "volume_change", "order": "highest", "window": "1h"},
                   {"metric": "price_change", "order": "lowest", "window": "24h", "name": "Losers",
                    "where": [{"op": "below", "v": ["0"], "metric": "price_change", "window": "24h"}]}]}})


def _lists(html) -> dict:
    """{theme: {list: its html}}, the open one first said by `_open`."""
    out = {}
    for th in re.findall(r'<section class="hth".*?</section>', html, re.S):
        view = re.search(r'data-view="(\w+)"', th).group(1)
        th = th.split('<template id="hl-')[0]
        parts = re.split(r'<(?:div class="hl"|template) data-l="([^"]+)">', th)[1:]
        out[view] = dict(zip(parts[::2], parts[1::2]))
    return out


def _markets_first_three(cap, bases, facts, config, now_ms):
    """{theme: [[coin, …] per list]}: the first three rows of each list of Markets' own page at `config`."""
    out = {}
    for view, _ in columns.VIEWS:
        cfg = dict(config, view=view)
        out[view] = [markets_table.coins(columns.board(
            cap, bases=bases, now_ms=now_ms, extra=facts,
            #: the list alone in a theme without « All », its own period kept
            config=dict(cfg, view="trend" if view == "trend" else "positioning",
                        custom={"trend" if view == "trend" else "positioning": {"columns": [s]}})))[:3]
            for s in columns.view_columns(cfg) if not columns.is_ideas(s)]
    return out


def _open(html) -> dict:
    return dict(re.findall(r'data-view="(\w+)" id="[^"]*">(?:<template data-l.*?</template>)*<div class="hl" data-l="([^"]+)"',
                           html, re.S))


def _coins(html) -> list:
    return re.findall(r'class="hr" [^>]*data-coin="([^"]+)"', html)


@pytest.mark.parametrize("config", (columns.default(), ACCOUNT), ids=("product", "account"))
def test_each_list_s_rows_are_markets_own_for_the_same_setting(config):
    table = S.rows()
    cap, bases, facts = S.real()
    page = _markets_first_three(cap, bases, facts, config, cap["t_ms"])          # as Markets' own table draws them
    got = _lists(home_page.cards(table, config, cats=True))
    assert list(got) == [v for v, _ in columns.VIEWS]
    n = 0
    for view, lists in got.items():
        conf = dict(config, view=view)
        want = [[c for c, _f in columns.ranked(table, s, scope=columns.scope_of(conf))[0]][:home_page.ROWS]
                for s in columns.saved_columns(conf) if not columns.is_ideas(s)]
        assert [_coins(x) for k, x in lists.items() if k != "all"] == want, view
        assert [x[:3] for x in want] == page[view], view
        n += sum(map(len, want))
    assert n >= 60


def test_all_is_every_market_of_the_theme_s_lists_by_the_size_of_its_move():
    table = S.rows()
    conf = dict(columns.default(), view="levels")
    held = {c for s in columns.saved_columns(conf) for c, _f in columns.ranked(table, s, scope=columns.scope_of(conf))[0]}
    got = _lists(home_page.cards(table, conf, cats=True))
    want = sorted(held, key=lambda c: (-abs(columns.value(table[c], "oi_change", "24h")), c))
    assert _coins(got["levels"]["all"]) == want[:10]
    moves = [abs(columns.value(table[c], "price_change", "24h")) for c in _coins(got["movers"]["all"])]
    every = [abs(columns.value(f, "price_change", "24h")) for f in table.values() if columns.admit(f, columns.scope_of(conf)) == "in"]
    assert moves == sorted(every, reverse=True)[:10]
    assert not {"all"} & (set(got["trend"]) | set(got["positioning"]) | set(got["flows"]))


def test_a_row_of_all_speaks_of_the_nearest_level_among_the_lists_that_hold_it():
    from tests.test_markets_levels import market
    f = market("99.8", "100", "80", week=("99.9", "70"))
    f["lvl"]["month"] = {"x": D("0.1"), "n": "0.1% over", "l": "Low"}
    assert home_page.near_of("A", f, {"day": {"A"}, "week": {"A"}}) == "week"
    #: THE LONGER PERIOD ON A TIE; a list that does not hold it is not said
    assert home_page.near_of("A", f, {"week": {"A"}, "month": {"A"}}) == "month"
    assert home_page.near_of("A", f, {"day": {"A"}, "month": {"B"}}) == "day"


def test_a_theme_opens_on_all_else_its_first_list_with_five_rows_else_its_fullest():
    table = S.rows()
    html = home_page.cards(table, columns.default(), cats=True)
    got, opened = _lists(html), _open(html)
    assert opened["levels"] == opened["movers"] == "all"
    for view in ("trend", "positioning", "flows"):
        sizes = {k: len(_coins(x)) for k, x in got[view].items()}
        assert opened[view] == next((k for k, n in sizes.items() if n >= 5), max(sizes, key=sizes.get)), view


def test_the_menu_names_every_list_with_its_count_and_a_typed_name_is_kept():
    conf = dict(columns.default(), custom={"flows": {"columns": [
        {"metric": "oi_change", "order": "highest", "window": "24h", "name": "<b>mine</b>"},
        {"metric": "oi_change", "order": "lowest", "window": "24h", "name": "<b>mine</b>"}]}})
    table = S.rows()
    html = home_page.cards(table, conf, cats=True)
    menu = lambda v: re.search(rf'<template id="hl-{v}".*?</template>', html, re.S).group(0)     # noqa: E731
    assert re.findall(r"<span>([^<]+)</span>", menu("levels")) == ["All", "Prev day", "Prev week", "Prev month", "Quarter, year"]
    assert re.findall(r"<span>([^<]+)</span>", menu("positioning")) == ["New longs", "New shorts", "Longs pay", "Shorts pay"]
    assert "<b>mine" not in html and "&lt;b&gt;mine&lt;/b&gt;" in menu("flows")
    #: TWO LISTS OF ONE NAME ARE TWO LISTS
    assert len(_lists(html)["flows"]) == 2
    n = len(columns.ranked(table, columns.PROPOSED["positioning"][0], scope=columns.INITIAL_SCOPE)[0])
    assert re.search(r"<em>(\d+)</em>", menu("positioning")).group(1) == str(n)


def test_trend_is_read_on_24_hours_whatever_the_period():
    table = S.rows()
    at = lambda tf: _lists(home_page.visitor_markets(table, tf, cats=True)["html"])               # noqa: E731
    week, day = at("7d"), at("24h")
    assert {k: _coins(x) for k, x in week["trend"].items()} == {k: _coins(x) for k, x in day["trend"].items()}
    assert "Change 24h" in week["trend"]["uptrend"] and _coins(week["movers"]["all"]) != _coins(day["movers"]["all"])
    assert "Change 7d" in week["movers"]["all"] and "ADX 1d" in week["trend"]["uptrend"]


def test_an_arrow_opens_markets_on_its_list_with_the_period_and_the_account_s_types():
    html = home_page.cards(S.rows(), ACCOUNT, cats=True)
    q = {v: {k: parse_qs(urlsplit(re.search(r'class="hct" href="([^"]+)"', x).group(1).replace("&amp;", "&")).query)
             for k, x in ls.items()} for v, ls in _lists(html).items()}
    assert q["flows"]["spot-buying"] == {"theme": ["flows"], "col": ["spot-buying"], "tf": ["4h"], "type": ["Crypto"]}
    #: FROM THE SAVED NAME, NEVER THE ONE SHOWN
    assert list(q["positioning"])[:2] == ["oi-rising-as-price-rises", "oi-rising-as-price-falls"]
    assert "&amp;type=" not in home_page.cards(S.rows(), columns.default(), cats=True)


def test_an_empty_list_says_none_right_now_only_once_its_markets_were_read():
    """UNKNOWN is never FLAT (code review of 40fbaabd): a list whose markets are all unread says « N/A »; « None right now »
    when markets were read and none qualifies. The price's change is the capture's own."""
    cap, bases, _facts = S.real()
    bases = {w: {c: [cap["ctx"][c][0], *v[1:]] for c, v in rows.items() if c in cap["ctx"]} for w, rows in bases.items()}
    got = _lists(home_page.cards(columns.facts(cap, bases, None, now_ms=cap["t_ms"] + 60_000), columns.default(), cats=True))
    said = lambda x: "rows" if _coins(x) else home_page.NONE if home_page.NONE in x else "N/A"    # noqa: E731
    assert said(got["movers"]["gainers"]) == said(got["movers"]["all"]) == "rows"
    for view, k in (("trend", "uptrend"), ("trend", "oversold"), ("flows", "spot-buying")):
        assert said(got[view][k]) == "N/A", k
    assert said(got["positioning"]["oi-rising-as-price-rises"]) == home_page.NONE
    assert home_page.NONE not in home_page.cards({}, columns.default(), cats=True)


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


def test_a_curve_is_given_only_beside_a_change_that_is_said():
    table = {"A": {"curve": {"1h": "0z", "24h": "z0"}}, "B": {"curve": {}}, "C": {}}
    assert home_page.curve_map(table) == {"A": ["0z", "", "z0", ""]}
    row = lambda f, view="movers", m="price_change": re.search(r'<span class="md"([^>]*)>', home_page.card_row(   # noqa: E731
        "BTC", f, {"metric": m, "order": "highest"}, view=view)).group(1)
    f = S.rows()["BTC"]
    assert row(f) == ' data-cv="neg"' and row(f, "positioning", "oi_change") == ' data-cv="neg"'
    assert row(dict(f, price_change={})) == "" and row(f, "trend", "rsi") == "" and row(f, "flows", "spot_cvd_pct") == ""


def test_a_funding_list_on_binance_shows_binance_s_rate():
    """Code review of 40fbaabd: the list's venue (`source`), as Markets reads it — a year's rate."""
    f = dict(S.rows()["BTC"], src={"Binance": {"funding": {"": D("0.00003")}}})
    spec = {"metric": "funding", "order": "highest", "window": "%/8h", "source": "Binance"}
    fig = lambda s: re.search(r'<span class="fg[^"]*">([^<]+)</span>', home_page.card_row("BTC", f, s)).group(1)   # noqa: E731
    assert fig(spec) == columns.pct(D("0.00003") * 24 * 365 * 100) != fig(dict(spec, source=None))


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


@pytest.mark.parametrize("broken", ("facts", "curve_map", "oi_block", "_theme"))
def test_a_block_that_fails_is_not_read_and_never_stops_the_pages(tmp_path, monkeypatch, caplog, broken):
    from openinterests.app import pages
    cap, bases, facts = S.real()
    owner = columns if broken == "facts" else home_page
    real = getattr(owner, broken)

    def fail(*a, **k):
        if broken == "_theme" and a[2] != "movers" or broken == "oi_block" and not a[0] or not k.get("read", True):
            return real(*a, **k)
        raise RuntimeError("broken block")
    monkeypatch.setattr(owner, broken, fail)
    with S.history(False):
        S.write_history(tmp_path, 48, cap["t_ms"])
        html = pages.home(tmp_path, cap, bases, facts, now_ms=cap["t_ms"] + 60_000)
    assert "broken block" in caplog.text
    movers, levels = (html.split(f'id="hth-{v}"')[1].split("</section>")[0] for v in ("movers", "levels"))
    assert ('data-coin="' in movers) is (broken in ("curve_map", "oi_block"))
    assert ('data-coin="' in levels) is (broken != "facts")
    #: SAID AS LATE DATA IS, never places blurred for ever
    said = {"facts": (True, True), "_theme": (True, False)}.get(broken, (False, False))
    assert tuple("Data delayed" in x for x in (movers, levels)) == said
    assert ("Data delayed" in html.split('id="hoi"')[1].split("</section>")[0]) is (broken == "oi_block")


def test_levels_not_read_are_n_a_never_none_right_now():
    """The facts pass late: a market under the list's open interest is out of it, which says nothing of the levels."""
    cap, bases, _facts = S.real()
    html = home_page.cards(columns.facts(cap, bases, {}, now_ms=cap["t_ms"]), columns.default(), cats=True)
    levels = html.split('id="hth-levels"')[1].split("</section>")[0]
    assert "None right now" not in levels and '<div class="hnone">' in levels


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
    assert ui.price_text(table["BTC"]["mark"]) not in html and "Data delayed" in html
    assert 'class="hsp"' not in html and '>BTC</b>' in html                      # its name stays, no curve


def test_no_watchlist_block_for_an_empty_list_or_a_visitor():
    assert home_page.watch_block(S.rows(), [], "24h") == ""
    html = S.page("several")
    assert '<section class="hwl" id="hwl" hidden></section>' in html and 'data-star="' not in html


# -- the account's part and a visitor's lists ------------------------------------------------------------------------

def test_the_part_says_the_account_s_watchlist_and_its_lists_at_one_period():
    table = S.rows()
    config = dict(ACCOUNT, scope_v=42)
    got = home_page.part(table, config, {"coins": ["ETH"], "v": 3, "tf": "1h"}, cats=True, late=False)
    #: THE WATCHLIST'S FORMER PERIOD NO LONGER READ; its version, the star's POST needs
    assert got["watch"]["tf"] == got["markets"]["tf"] == "4h" and got["watch"]["n"] == 1 and got["watch"]["v"] == 3
    assert 'data-coin="ETH"' in got["watch"]["html"]
    assert got["markets"]["scope_v"] == 42 and got["markets"]["scope"] == ACCOUNT["scope"]
    assert got["markets"]["html"] == home_page.cards(table, config, cats=True, most=home_page.FEWER)
    alone = home_page.part(table, config, {"coins": []}, cats=True, late=False)
    assert alone["watch"] == {"tf": "4h", "n": 0, "v": None, "html": ""}
    assert alone["markets"]["html"] == home_page.cards(table, config, cats=True)


def test_a_visitor_s_lists_at_another_period_is_the_product_s_setting():
    table = S.rows()
    got = home_page.visitor_markets(table, "1h", cats=True)
    conf = columns.default()
    conf["scope"]["tf"] = "1h"
    assert got == {"tf": "1h", "html": home_page.cards(table, conf, cats=True)}
    assert home_page.visitor_markets(table, "2h", cats=True)["tf"] == "24h"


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
    assert 'id="hoi"' in html and 'class="hr"' in html
    assert not [r for r in caplog.records if "no account named" in r.getMessage() or "home" in r.getMessage()]


def test_market_outlook_and_trade_signals_are_no_longer_on_the_home():
    """Vincent, 2026-12-09: « Oui, tout retirer » — their bricks still run, the Home no longer reads them."""
    html = S.page("several")
    assert "Market Outlook" not in _text(html) and "Trade Signals" not in _text(html)
    src = (ROOT / "src/openinterests/app/pages.py").read_text()
    home = src[src.index("def home("):src.index("\ndef ", src.index("def home(") + 1)]
    assert "home_ideas" not in home and "outlook" not in home.split('"""')[-1]
