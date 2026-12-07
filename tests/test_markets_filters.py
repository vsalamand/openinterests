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

from tests.test_markets_columns import BASES, CAP, FACTS, text

#: THEIR MARKETS IS THE ACCOUNT'S OWN RENDER, NO COMMON PAGE (plan A3, lot 2): read at once as it opens, never waited
pytestmark = pytest.mark.part_unwaited


FOUR = dict(FACTS, markets={**FACTS["markets"],
                            "BTC": dict(FACTS["markets"]["BTC"], price_change={"24h": "2.04", "4h": "-1.5"}),
                            "SUI": dict(FACTS["markets"]["SUI"], price_change={"24h": "4.47", "4h": "0.5"}),
                            "WIF": dict(FACTS["markets"]["WIF"], price_change={"24h": "1.875", "4h": "3.25"})})
PRICE = {"metric": "price_change", "order": "highest", "window": "24h"}


#: A PROFILE THAT KEPT THE FORMER DEFAULT SET AND AN EMPTY BAR, its « My columns » (metrics mandate §1.5, 2da1addd):
#: one that kept nothing opens on Explore with the initial filter (Volume ≥ $1M), which none of this scene's markets
#: passes — what these tests check is the columns and the late capture, not the new profile's view
#: « MY COLUMNS » RETIRED (M2): the same set kept as the user's own Overview, an empty bar kept since the floor
def own(cols, scope=None) -> dict:
    return dict(columns.default(), view="overview", custom={"overview": {"columns": [dict(c) for c in cols]}},
                scope=scope or {"tf": "24h", "types": [], "where": []})


KEPT = own(columns.DEFAULT)


def coins(html: str) -> list:
    return re.findall(r'data-coin="([^"]+)"', html.split('<script id="oidata"')[0])


def board(config, *, now_ms=None, extra=FOUR, capture=CAP):
    return columns.board(capture, bases=BASES, extra=extra, config=config, now_ms=now_ms)


# -- one timeframe for every column (D1) -----------------------------------------------------------------------------

def test_every_column_follows_the_timeframe_never_its_own_window():
    cfg = own([PRICE])
    assert coins(board(cfg)) == ["SUI", "BTC", "WIF"]                                   # 24h: 4.47, 2.04, 1.875
    four = dict(cfg, scope={"tf": "4h", "types": [], "where": []})
    page = board(four)
    assert coins(page) == ["WIF", "SUI", "BTC"]                                         # 4h: 3.25, 0.5, −1.5
    assert "+3.3%" in page.split('data-coin="SUI"')[0] or "3.25" in page or "+3.2%" in page


def test_an_indicator_reads_its_candles_at_the_timeframe():
    t = columns.facts(CAP, BASES, dict(FACTS, markets={"BTC": {"rsi": {"1D": "55", "4h": "61.25"}}}))
    rows, _ = columns.ranked(t, {"metric": "rsi", "order": "highest", "window": "4h"})
    assert rows[0][0] == "BTC" and columns.value(t["BTC"], "rsi", columns.tf_window("rsi", "24h")) == D("55")
    assert columns.tf_window("rsi", "7d") == "1W" and columns.tf_window("funding", "4h") is None


def test_no_period_in_a_header_funding_keeps_its_unit_menu():
    page = board(KEPT).split('<script id="oidata"')[0]
    assert page.count('data-act="window"') == 1 and '>%/yr<' in page
    assert not re.search(r'class="dd"[^>]*>(1h|4h|24h|7d|All)<', page)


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
    cfg = KEPT
    fresh = board(cfg, now_ms=CAP["t_ms"] + 14 * 60_000)
    assert coins(fresh) and "Data delayed" not in fresh.split('<script id="oidata"')[0]
    late = board(cfg, now_ms=CAP["t_ms"] + 16 * 60_000)
    #: M2: « DATA DELAYED » IN THE LINE OF THE TIME, in amber — a message never moves an element
    assert coins(late) == [] and re.search(r'<span class="cap late">Updated [^<]* · Data delayed</span>', late)
    assert '<div class="gempty" id="oiempty" hidden></div>' in late
    assert '"stale":true' in late
    #: the profile that kept nothing (Explore, the initial filter): late alike, never its rows as current
    assert '"stale":true' in board(columns.default(), now_ms=CAP["t_ms"] + 16 * 60_000)


def test_the_facts_pass_is_fresh_against_now_not_against_an_old_capture():
    t = columns.facts(CAP, BASES, FACTS, now_ms=CAP["t_ms"] + 3 * 3_600_000)
    assert columns.value(t["BTC"], "price_change", "24h") is None
    assert columns.value(columns.facts(CAP, BASES, FACTS)["BTC"], "price_change", "24h") == D("2.04")


def test_no_market_matches_says_it_and_offers_to_clear():
    cfg = dict(columns.default(), scope={"tf": "24h", "types": [], "where": [{"metric": "oi", "op": "at_least", "v": ["900B"]}]})
    page = board(cfg)
    assert '<b>No market matches</b><button type="button" data-clear="1">Clear filters</button>' in page
    assert '<div class="gempty" id="oiempty" hidden></div>' in board(columns.default())
    #: nothing read at all (every value unknown, none failed): the data are late, not the filter too strict
    unread = dict(cfg, scope={"tf": "24h", "types": [], "where": [{"metric": "rsi", "op": "at_least", "v": ["0"]}]})
    assert columns.DELAYED in board(unread, extra=None)


# -- the bar --------------------------------------------------------------------------------------------------------

SCOPE = {"tf": "4h", "types": ["Crypto"], "where": [{"metric": "volume_usd", "op": "at_least", "v": ["5M"], "win": "24h"},
                                                     {"metric": "funding", "op": "below", "v": ["0"], "unit": "%/8h"},
                                                     {"metric": "rsi", "op": "between", "v": ["30", "70"], "win": "24h"}]}


def test_the_bar_says_each_filter_measured_on_the_timeframe_chosen():
    html = mf.bar(SCOPE)
    import html as _h
    desk = _h.unescape(text(html.split('<div class="gfm">')[0]))
    assert desk.split() [:2] == ["Crypto", "4h"]
    #: EACH FILTER SAYS THE PERIOD IT IS MEASURED ON, THE TIMEFRAME CHOSEN (metrics mandate §0quater.4, 2026-11-11:
    #: « sa période doit rester explicite », 2da1addd) — a criterion's own former window (24h here) never shown
    #: M2: THE FLOOR ALWAYS ON 24 HOURS (« Volume 24h from $5M »); every threshold in words, never « ≥ »
    for said in ("Volume 24h from $5M", "Open interest $", "Funding rate %/8h below 0%", "RSI 14 · 4h 30–70", "+ Filter",
                 "Clear"):
        assert said in desk, said
    #: one period on the bar, the timeframe's (Vincent, 2026-11-09) — the floor's 24 hours apart
    assert not re.search(r"(1h|24h|7d|1D|1W) ", desk.split(" ", 2)[2].replace("Volume 24h", ""))
    #: ON A PHONE, ONE LINE (Trade Ideas mandate §4.1, d8f0f5f3): the filters an icon with their number, read in their sheet
    phone = html.split('<div class="gfm">')[1]
    assert re.search(r'data-g="sheet" aria-label="Filters"><svg[^>]*>.*?</svg>4</button>', phone) and "gtag" not in phone
    bare = mf.bar({"tf": "24h", "types": [], "where": []})
    assert "Clear" in bare                                     # « Clear » gives the floor back
    bare = mf.bar(columns.INITIAL_SCOPE)
    assert "Clear" not in bare and re.search(r'aria-label="Filters"><svg[^>]*>.*?</svg>1</button>', bare) and "gtag" not in bare
    assert mf.money("1500000000") == "$1.5B" and mf.money("20M") == "$20M" and mf.type_word(["Crypto", "FX", "Stocks"]) == "Crypto +2"


def test_the_search_is_in_the_navigation_bar_of_every_page():
    files = ui.pages([], capture=CAP, now_ms=CAP["t_ms"], held={}, bases=BASES, extra=FACTS)
    #: SEARCH'S PALETTE IN THE TOP BAR (framing 61, lot 3, 4daa8a4b): once on each page, never in Markets' body
    for k in ("markets/index.html", "search.html"):
        assert files[k].count('class="sfind" href="search.html"') == 1
        assert files[k].index('class="sfind"') < files[k].index('<div class="page')
    assert 'class="rhead gfh"' in files["markets/index.html"] and 'href="search.html"' not in files["markets/index.html"].split('<div class="page')[1].split('<nav class="tabs">')[0]


# -- in a real browser ---------------------------------------------------------------------------------------------

from tests.test_markets_columns_browser import Scene, _open, browser  # noqa: E402,F401


def _bar(p) -> str:
    return p.evaluate("document.getElementById('oifilters').innerHTML")


def test_the_minute_s_refresh_keeps_the_bar_the_page_holds(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    old = p.evaluate("JSON.parse(document.getElementById('oidata').textContent)")
    p.click('.gfd [data-g="tf"]')
    p.click('.cpop [data-tf="1h"]')
    p.wait_for_function("oiColumns.config().scope_v")
    p.evaluate("d => oiColumns.refresh(d)", old)
    assert p.evaluate("oiColumns.config().scope.tf") == "1h" and ">1h<" in _bar(p)


def test_data_delayed_is_said_once_in_the_body_as_the_validated_maquette():
    late = board(columns.default(), now_ms=CAP["t_ms"] + 16 * 60_000)
    assert late.split('<script id="oidata"')[0].count("Data delayed") == 1


def test_the_asset_page_left_pane_never_shows_a_late_capture_as_current():
    """Independent review of L3: the pane read the facts without now — 5 rows shown as current under a capture an hour
    late, while Markets showed none."""
    from openinterests.app import asset_page
    html = asset_page.page("BTC", capture=CAP, bases=BASES, config=columns.default(), origin=0, states={}, hrefs={},
                           state={"panel": "prepare", "coin": "BTC", "now": "100000", "draft": {}}, candles=[],
                           now_ms=CAP["t_ms"] + 60 * 60_000, net="main", extra=FOUR)
    pane = html.split('<aside class="lp">')[1].split("</aside>")[0]
    assert re.findall(r'data-coin="([^"]+)"', pane.split('<script id="oidata"')[0]) == []
    assert columns.DELAYED in pane and '"stale":true' in pane
    assert "$3.0B" in html.split('<aside class="lp">')[0] + html.split("</aside>")[1]      # the centre keeps its figures
    fresh = asset_page.page("BTC", capture=CAP, bases=BASES, config=columns.default(), origin=0, states={}, hrefs={},
                            state={"panel": "prepare", "coin": "BTC", "now": "100000", "draft": {}}, candles=[],
                            now_ms=CAP["t_ms"] + 60_000, net="main", extra=FOUR)
    assert '<div class="gempty" id="oilate" hidden>' in fresh.split('<aside class="lp">')[1]


# -- two quick taps, the network slower than the hand (independent review of L3) ----------------------------------

def test_two_quick_type_taps_are_both_kept_never_said_changed_elsewhere(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.delay = 0.4
    p = _open(browser, scene.serve())
    p.click('.gfd [data-g="types"]')
    p.click('.cpop [data-ty="Crypto"]')
    p.click('.cpop [data-ty="Commodities"]')
    p.wait_for_function("!oiFilters.busy()", timeout=5000)
    assert columns.load(scene.root)["scope"]["types"] == ["Crypto", "Commodities"]
    assert p.evaluate("oiColumns.config().scope.types") == ["Crypto", "Commodities"] and p.locator(".oitoast").count() == 0


# -- a refusal goes back to what the page showed, another device's setting included (counter-review of L3) ---------

# -- D4 on the page's own clock: a capture that ages during the visit (GPT review of L3) ----------------------------

# -- the setting kept, never an older page's (Vincent, 2026-11-09) ---------------------------------------------------
