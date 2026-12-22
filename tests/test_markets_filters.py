"""MARKETS' GLOBAL FILTERS, THE INTERFACE (cadrage `openinterests-reviews/50-markets-global-filters`, maquettes v7 and
D1 – D5 validated by Vincent on 2026-11-09; lot L3): one timeframe for every column — no period in a header, Funding's
unit its own —; the bar on the line the search held, the search in the navigation bar; the asset type a column's
condition; a threshold never carried over to another period; a capture older than 15 minutes never shown as current;
the empty states; the asset page's left pane says its scope; the script draws and keeps exactly what the server does."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.app import columns, markets_filters as mf
from openinterests.app import ui

from tests.price_scene import priced
from tests import markets_table as tb
from tests.test_markets_columns import BASES, CAP, FACTS

#: THEIR MARKETS IS THE ACCOUNT'S OWN RENDER, NO COMMON PAGE (plan A3, lot 2): read at once as it opens, never waited
pytestmark = pytest.mark.part_unwaited


FOUR = dict(FACTS, markets={**FACTS["markets"],
                            "BTC": dict(FACTS["markets"]["BTC"], price_change={"24h": "2.04", "4h": "-1.5"}),
                            "SUI": dict(FACTS["markets"]["SUI"], price_change={"24h": "4.47", "4h": "0.5"}),
                            "WIF": dict(FACTS["markets"]["WIF"], price_change={"24h": "1.875", "4h": "3.25"})})
#: THE 4H CHANGES FROM THE CAPTURE 4 HOURS BEFORE; 24h, from the scene's own previous day prices
BASES = priced(CAP, BASES, {c: {"price_change": {"4h": f["price_change"]["4h"]}} for c, f in FOUR["markets"].items()})[1]
PRICE = {"metric": "price_change", "order": "highest", "window": "24h"}


#: A PROFILE THAT KEPT THE FORMER DEFAULT SET AND AN EMPTY BAR, its « My columns » (metrics mandate §1.5, 2da1addd):
#: one that kept nothing opens on Explore with the initial filter (Volume ≥ $1M), which none of this scene's markets
#: passes — what these tests check is the columns and the late capture, not the new profile's view
#: « MY COLUMNS » RETIRED (M2): the same set kept as the user's own Movers (formerly Overview), an empty bar kept since
#: the floor
def own(cols, scope=None) -> dict:
    return dict(columns.default(), view="movers", custom={"movers": {"columns": [dict(c) for c in cols]}},
                scope=scope or {"tf": "24h", "types": [], "where": []})


KEPT = own(columns.DEFAULT)


coins = tb.coins


def board(config, *, now_ms=None, extra=FOUR, capture=CAP):
    return columns.board(capture, bases=BASES, extra=extra, config=config, now_ms=now_ms)


# -- one timeframe for every column (D1) -----------------------------------------------------------------------------

def test_every_list_follows_the_period_never_its_own_window():
    cfg = tb.alone(PRICE)
    assert coins(board(cfg)) == ["SUI", "BTC", "WIF"]                                   # 24h: 4.47, 2.04, 1.875
    page = board(dict(cfg, scope={"tf": "4h", "types": [], "where": []}))
    assert coins(page) == ["WIF", "SUI", "BTC"]                                         # 4h: 3.25, 0.5, −1.5
    assert tb.cell(page, "SUI", "m-ch") == ("+0.5%", "pos") and tb.cell(page, "BTC", "m-ch") == ("−1.5%", "neg")


def test_an_indicator_reads_its_candles_at_the_timeframe():
    t = columns.facts(CAP, BASES, dict(FACTS, markets={"BTC": {"rsi": {"1D": "55", "4h": "61.25"}}}))
    rows, _ = columns.ranked(t, {"metric": "rsi", "order": "highest", "window": "4h"})
    assert rows[0][0] == "BTC" and columns.value(t["BTC"], "rsi", columns.tf_window("rsi", "24h")) == D("55")
    assert columns.tf_window("rsi", "7d") == "1W" and columns.tf_window("funding", "4h") is None


def test_no_period_in_a_header_the_page_says_it_once():
    page = board(KEPT)
    assert not [h for h in tb.heads(page) if re.search(r"\b(1h|4h|24h|7d|All)\b", h)] and "Funding APR" in tb.heads(page)
    bar = tb.drawn(page).split('id="oictl"')[1].split("</div>")[0]
    assert re.findall(r'data-tf="(\w+)" aria-pressed="(\w+)"', bar) == [
        ("1h", "false"), ("4h", "false"), ("24h", "true"), ("7d", "false")]


def test_a_condition_follows_the_timeframe_a_retired_one_is_never_read_at_another_period():
    t = columns.facts(CAP, BASES, FOUR)
    col = {"metric": "oi", "order": "highest", "where": [{"metric": "price_change", "window": "24h", "op": "at_least", "v": ["1"]}]}
    assert [c for c, _ in columns.ranked(t, col, scope={"tf": "4h"})[0]] == ["WIF"]     # 4h ≥ 1: WIF alone
    #: A CONDITION KEPT ON 30 DAYS (a window retired, D1): never judged on 24h with its threshold — not read
    old = {"metric": "oi", "order": "highest", "where": [{"metric": "price_change", "window": "30d", "op": "at_least", "v": ["1"]}]}
    assert columns.clean_columns({"columns": [old]})["columns"][0]["where"][0]["window"] == "30d"
    rows, unknown = columns.ranked(t, old)
    assert rows == [] and {"BTC", "SUI", "WIF"} <= set(unknown)
    #: and a column's own filter on a retired window: not read either
    own = {"metric": "price_change", "order": "highest", "window": "30d", "filter": {"op": "at_least", "v": ["1"]}}
    assert columns.clean_columns({"columns": [own]})["columns"][0]["window"] == "30d"
    assert columns.ranked(t, own)[0] == []


def test_the_asset_type_is_a_condition_of_any_column_unread_is_unknown():
    t = columns.facts(CAP, BASES, FOUR)
    gold = {"metric": "price_change", "order": "highest", "window": "24h", "type": "Commodities"}
    assert columns.clean_columns({"columns": [gold]})["columns"][0]["type"] == "Commodities"
    assert columns.ranked(t, gold)[0] == []                                              # the gold's price % not read
    crypto = dict(gold, type="Crypto")
    assert [c for c, _ in columns.ranked(t, crypto)[0]] == ["SUI", "BTC", "WIF"]
    t["BTC"]["type"] = None
    assert columns.status(t["BTC"], crypto) == "unknown"


# -- the migration: never a threshold carried over -----------------------------------------------------------------

def test_the_migration_removes_each_threshold_on_another_period_and_says_it():
    doc = {"columns": [{"metric": "oi", "order": "highest", "type": "Commodities"},
                       {"metric": "price_change", "order": "highest", "window": "4h", "filter": {"op": "at_least", "v": ["5"]}},
                       {"metric": "volume_change", "order": "highest", "window": "24h", "filter": {"op": "at_least", "v": ["50"]},
                        "where": [{"metric": "funding", "window": "%/yr", "op": "below", "v": ["0"]},
                                  {"metric": "price_change", "window": "30d", "op": "at_least", "v": ["10"]},
                                  {"metric": "oi_change", "window": "24h", "op": "at_least", "v": ["2"]}]},
                       {"metric": "rsi", "order": "highest", "window": "4h"}], "phone": 2}
    new, said = columns.migrate(doc)
    c = new["columns"]
    assert c[0] == doc["columns"][0]                                                    # the type stays
    assert c[1] == {"metric": "price_change", "order": "highest", "window": "24h"}       # the 4h filter removed
    assert c[2]["filter"] == {"op": "at_least", "v": ["50"]} and [w["metric"] for w in c[2]["where"]] == ["funding", "oi_change"]
    assert c[3]["window"] == "1D" and new["phone"] == 2
    assert said == ["Open interest $: asset type Commodities kept, now among its conditions",
                    "Price %: filter at least 5 on 4h removed", "Price %: 4h → 24h, the timeframe's",
                    "Volume %: condition Price % at least 10 on 30d removed", "RSI 14: 4h → 1D, the timeframe's"]
    assert columns.migrate(new) == (new, [said[0]])                    # once is enough: the type only said again
    columns.clean_columns(new)


# -- data late (D4) and the empty states ----------------------------------------------------------------------------

def test_a_capture_older_than_fifteen_minutes_is_never_shown_as_current():
    fresh = board(KEPT, now_ms=CAP["t_ms"] + 14 * 60_000)
    assert coins(fresh) and "Data delayed" not in tb.drawn(fresh)
    late = board(KEPT, now_ms=CAP["t_ms"] + 16 * 60_000)
    assert coins(late) == [] and all(n is None for _, _, n in tb.lists(late)) and '"stale":true' in late
    #: SAID ONCE AT EACH WIDTH, in the bar of the periods: the computer's, the phone's
    assert tb.drawn(late).count('<span class="mlate">Data delayed</span>') == 2
    #: the profile that kept nothing: late alike, never its rows as current
    plain = board(columns.default(), now_ms=CAP["t_ms"] + 16 * 60_000)
    assert '"stale":true' in plain and coins(plain) == []


def test_the_facts_pass_is_fresh_against_now_not_against_an_old_capture():
    t = columns.facts(CAP, BASES, FACTS, now_ms=CAP["t_ms"] + 3 * 3_600_000)
    assert columns.value(t["BTC"], "volume_change", "24h") is None
    assert columns.value(columns.facts(CAP, BASES, FACTS)["BTC"], "volume_change", "24h") == D("20")


def test_no_market_matches_says_it_and_offers_to_clear():
    strict = {"tf": "24h", "types": [], "where": [{"metric": "oi", "op": "at_least", "v": ["900B"]}]}
    page = board(dict(KEPT, scope=strict), extra=dict(FOUR))
    #: ONLY WHEN HIS FILTERS EMPTY IT: under the floor's $5M this scene has markets
    assert coins(page) == [] and "No market matches" in tb.drawn(page) and "Clear filters" in tb.drawn(page)
    assert "No market matches" not in tb.drawn(board(KEPT))


# -- the bar --------------------------------------------------------------------------------------------------------

SCOPE = {"tf": "4h", "types": ["Crypto"], "where": [{"metric": "volume_usd", "op": "at_least", "v": ["5M"], "win": "24h"},
                                                     {"metric": "funding", "op": "below", "v": ["0"], "unit": "%/8h"},
                                                     {"metric": "rsi", "op": "between", "v": ["30", "70"], "win": "24h"}]}


def test_each_filter_is_said_in_words_with_the_period_it_is_measured_on():
    page = board(dict(KEPT, scope=SCOPE))
    #: THE FLOOR ALWAYS ON 24 HOURS, funding shown per year whatever the unit kept, the others at the period chosen (4h),
    #: a criterion's own former window never shown; never « ≥ »
    assert tb.conditions(page) == ["24h volume from $5M", "Funding APR below 0%", "RSI 4h 30 to 70"]
    assert mf.narrowed(SCOPE) and mf.narrowed({"tf": "24h", "types": [], "where": []})     # « Clear » gives the floor back
    assert not mf.narrowed(columns.INITIAL_SCOPE)
    assert mf.money("1500000000") == "$1.5B" and mf.money("20M") == "$20M" and mf.type_word(["Crypto", "FX", "Stocks"]) == "Crypto +2"


def test_the_search_is_in_the_navigation_bar_of_every_page():
    files = ui.pages([], capture=CAP, now_ms=CAP["t_ms"], held={}, bases=BASES, extra=FACTS)
    #: SEARCH'S PALETTE IN THE TOP BAR (framing 61, lot 3, 4daa8a4b): once on each page, never in Markets' body
    for k in ("markets/index.html", "search.html"):
        assert files[k].count('class="sfind" href="search.html"') == 1
        assert files[k].index('class="sfind"') < files[k].index('<div class="page')
    assert 'href="search.html"' not in files["markets/index.html"].split('<div class="page')[1].split('<nav class="tabs">')[0]


# -- in a real browser ---------------------------------------------------------------------------------------------

from tests.test_markets_columns_browser import Scene, _open, _settled, browser  # noqa: E402,F401


def test_the_minute_s_refresh_keeps_the_period_the_page_holds(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    old = p.evaluate("JSON.parse(document.getElementById('oidata').textContent)")
    p.click('#oictl [data-tf="1h"]')
    _settled(p)
    p.evaluate("d => oiColumns.refresh(d)", old)
    assert p.evaluate("oiColumns.config().scope.tf") == "1h" and p.inner_text('#oictl [aria-pressed="true"]') == "1h"


# -- two quick taps, the network slower than the hand (independent review of L3) ----------------------------------

def test_two_quick_type_taps_are_both_kept_never_said_changed_elsewhere(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.delay = 0.4
    p = _open(browser, scene.serve())
    p.click('#oifilters [data-g="types"]')
    for word in ("Crypto", "Commodities"):
        p.locator(".cpop .mit", has_text=word).click()
    p.wait_for_function("!oiFilters.busy()", timeout=5000)
    assert columns.load(scene.root)["scope"]["types"] == ["Crypto", "Commodities"]
    assert p.evaluate("oiColumns.config().scope.types") == ["Crypto", "Commodities"] and p.locator(".mtoast").count() == 0

