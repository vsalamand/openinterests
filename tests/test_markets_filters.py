"""MARKETS' GLOBAL FILTERS, THE INTERFACE (cadrage `openinterests-reviews/50-markets-global-filters`, maquettes v7 and
D1 – D5 validated by Vincent on 2026-11-09; lot L3): one timeframe for every column — no period in a header, Funding's
unit its own —; the bar on the line the search held, the search in the navigation bar; the asset type a column's
condition; a threshold never carried over to another period; a capture older than 15 minutes never shown as current;
the empty states; the asset page's left pane says its scope; the script draws and keeps exactly what the server does."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import columns, markets_filters as mf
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
KEPT = dict(columns.default(), mine=True, view="mine", scope={"tf": "24h", "types": [], "where": []})


def coins(html: str) -> list:
    return re.findall(r'data-coin="([^"]+)"', html.split('<script id="oidata"')[0])


def board(config, *, now_ms=None, extra=FOUR, capture=CAP):
    return columns.board(capture, bases=BASES, extra=extra, config=config, now_ms=now_ms)


# -- one timeframe for every column (D1) -----------------------------------------------------------------------------

def test_every_column_follows_the_timeframe_never_its_own_window():
    cfg = {"columns": [dict(PRICE)], "phone": 0}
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


def test_the_migration_script_is_dry_unless_asked(tmp_path, monkeypatch, capsys):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("mm", Path(__file__).resolve().parents[1] / "scripts/machine/markets_migrate.py")
    mm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mm)
    columns.save(tmp_path, {"columns": [{"metric": "price_change", "order": "highest", "window": "4h",
                                         "filter": {"op": "at_least", "v": ["5"]}}], "phone": 0}, at_ms=1)
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(tmp_path))
    assert mm.main([]) == 0 and "filter at least 5 on 4h removed" in capsys.readouterr().out
    assert columns.load(tmp_path)["columns"][0]["filter"]
    assert mm.main(["--write"]) == 0 and "written" in capsys.readouterr().out
    assert "filter" not in columns.load(tmp_path)["columns"][0]


# -- data late (D4) and the empty states ----------------------------------------------------------------------------

def test_a_capture_older_than_fifteen_minutes_is_never_shown_as_current():
    cfg = KEPT
    fresh = board(cfg, now_ms=CAP["t_ms"] + 14 * 60_000)
    assert coins(fresh) and "Data delayed" not in fresh.split('<script id="oidata"')[0]
    late = board(cfg, now_ms=CAP["t_ms"] + 16 * 60_000)
    #: THE VALIDATED MAQUETTE (s16b): « Data delayed » in the body, the « Updated » line in amber
    assert coins(late) == [] and '<span class="cap late">Updated' in late
    #: SAID AS « NEW ORDERS PAUSED » IS (Vincent, 2026-11-10): the grey pill, never a card
    assert '<div class="gempty" id="oiempty"><div class="ppill"><i></i>Data delayed</div></div>' in late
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
    for said in ("Volume Perps $ 4h ≥ $5M", "Open interest $", "Funding rate %/8h < 0%", "RSI 14 · 4h 30–70", "+ Filter",
                 "Clear"):
        assert said in desk, said
    #: one period on the bar, the timeframe's (Vincent, 2026-11-09)
    assert not re.search(r"(1h|24h|7d|1D|1W) ", desk.split(" ", 2)[2])
    #: ON A PHONE, ONE LINE (Trade Ideas mandate §4.1, d8f0f5f3): the filters an icon with their number, read in their sheet
    phone = html.split('<div class="gfm">')[1]
    assert re.search(r'data-g="sheet" aria-label="Filters"><svg[^>]*>.*?</svg>4</button>', phone) and "gtag" not in phone
    bare = mf.bar({"tf": "24h", "types": [], "where": []})
    assert "Clear" not in bare and re.search(r'aria-label="Filters"><svg[^>]*>.*?</svg></button>', bare) and "gtag" not in bare
    assert mf.money("1500000000") == "$1.5B" and mf.money("20M") == "$20M" and mf.type_word(["Crypto", "FX", "Stocks"]) == "Crypto +2"


def test_the_search_is_in_the_navigation_bar_of_every_page():
    files = ui.pages([], capture=CAP, now_ms=CAP["t_ms"], held={}, bases=BASES, extra=FACTS)
    #: SEARCH'S PALETTE IN THE TOP BAR (framing 61, lot 3, 4daa8a4b): once on each page, never in Markets' body
    for k in ("markets/index.html", "search.html"):
        assert files[k].count('class="sfind" href="search.html"') == 1
        assert files[k].index('class="sfind"') < files[k].index('<div class="page')
    assert 'class="rhead gfh"' in files["markets/index.html"] and 'href="search.html"' not in files["markets/index.html"].split('<div class="page')[1].split('<nav class="tabs">')[0]


# -- in a real browser ---------------------------------------------------------------------------------------------

from tests.test_markets_columns_browser import Scene, _board, _open, _same_as_the_server, _settled, browser  # noqa: E402,F401


def _bar(p) -> str:
    return p.evaluate("document.getElementById('oifilters').innerHTML")


def _served_bar(scene) -> str:
    """The bar as the server writes it for the setting kept: its view's menu first (metrics mandate §1.5, 2da1addd)."""
    kept = columns.load(scene.root)
    return mf.bar(kept["scope"], view=dict(columns.VIEWS)[kept.get("view") or "mine"])


def test_the_script_draws_the_bar_exactly_as_the_server(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.keep_scope(SCOPE)
    scene.render()
    p = _open(browser, scene.serve())
    served = _bar(p)
    p.evaluate("oiFilters.draw()")
    assert _bar(p) == served and "RSI 14 · 4h 30–70" in served


def test_a_type_and_a_timeframe_apply_at_once_and_are_kept(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('.gfd [data-g="types"]')
    p.click('.cpop [data-ty="Commodities"]')
    p.wait_for_function("oiColumns.config().scope_v")
    assert columns.load(scene.root)["scope"]["types"] == ["Commodities"]
    assert set(re.findall(r'data-coin="([^"]+)"', _board(p))) == {"xyz:GOLD"}
    p.keyboard.press("Escape")
    p.click('.gfd [data-g="tf"]')
    p.click('.cpop [data-tf="4h"]')
    p.wait_for_function("oiColumns.config().scope.tf==='4h'&&!document.querySelector('.cpop')")
    p.wait_for_function("(v=>oiColumns.config().scope_v>v)(%d)" % columns.load(scene.root)["scope_v"] if False else "true")
    p.wait_for_timeout(300)
    assert columns.load(scene.root)["scope"] == {"tf": "4h", "types": ["Commodities"], "where": []}
    _same_as_the_server(p, scene)
    assert _bar(p) == _served_bar(scene)


def test_a_criterion_from_its_menu_a_preset_and_min_max(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.desk.clock = lambda: CAP["t_ms"] / 1000
    p = _open(browser, scene.serve())
    p.click('.gfd [data-m="oi"]')
    p.click('.cpop [data-pre="100M"]')
    p.wait_for_function("(oiColumns.config().scope.where||[]).length===1&&oiColumns.config().scope_v")
    assert columns.load(scene.root)["scope"]["where"] == [{"metric": "oi", "op": "at_least", "v": ["100M"]}]
    assert set(re.findall(r'data-coin="([^"]+)"', _board(p))) == {"BTC", "SUI"}
    #: Min – Max typed, saved
    p.click('.gfd [data-m="volume_usd"]')
    p.fill('.cpop .pv[data-k=lo]', "50M")
    p.fill('.cpop .pv[data-k=hi]', "1B")
    p.click('.cpop .pgo')
    p.wait_for_function("oiColumns.config().scope.where.length===2")
    p.wait_for_timeout(300)
    kept = columns.load(scene.root)["scope"]["where"]
    assert kept[0] == {"metric": "volume_usd", "op": "between", "v": ["50M", "1B"]}
    assert set(re.findall(r'data-coin="([^"]+)"', _board(p))) == {"SUI"}
    _same_as_the_server(p, scene)
    #: Clear: everything back
    p.click('.gfd [data-g="clear"]')
    p.wait_for_function("!oiColumns.config().scope.where.length")
    p.wait_for_timeout(300)
    assert columns.load(scene.root)["scope"]["where"] == []


def test_the_phone_sheet_is_a_draft_until_show_n_markets(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), width=400)
    assert p.is_visible('.gfm [data-g="sheet"]') and not p.is_visible('.gfd [data-g="types"]')
    p.click('.gfm [data-g="sheet"]')
    p.click('.cpop [data-dty="Crypto"]')
    p.click('.cpop [data-pre="100M"][data-m="oi"]')
    assert p.inner_text('.cpop [data-show]') == "Show 2 markets"
    assert columns.load(scene.root)["scope"]["where"] == [] and not p.evaluate("(oiColumns.config().scope||{}).types||0")
    p.click('.cpop [data-show]')
    p.wait_for_function("oiColumns.config().scope_v")
    assert columns.load(scene.root)["scope"] == {"tf": "24h", "types": ["Crypto"], "where": [{"metric": "oi", "op": "at_least", "v": ["100M"]}]}
    #: ONE LINE ON A PHONE (Trade Ideas mandate §4.1, d8f0f5f3): the filters an icon with their number, no tags
    assert p.inner_text(".gfm .gfil") == "2" and p.get_attribute(".gfm .gfil", "aria-label") == "Filters"
    assert p.locator(".gtag").count() == 0
    #: a filter is removed in its sheet, a draft again until « Show »
    p.click('.gfm [data-g="sheet"]')
    p.click('.cpop [data-pre=""][data-m="oi"]')
    assert columns.load(scene.root)["scope"]["where"] == [{"metric": "oi", "op": "at_least", "v": ["100M"]}]
    p.click('.cpop [data-show]')
    p.wait_for_function("!oiColumns.config().scope.where.length")
    _settled(p)
    assert columns.load(scene.root)["scope"] == {"tf": "24h", "types": ["Crypto"], "where": []}
    assert p.inner_text(".gfm .gfil") == "1"


def test_a_save_refused_as_older_takes_the_kept_setting_and_says_not_saved(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.keep_scope({"tf": "24h", "types": [], "where": []})
    scene.render()
    p = _open(browser, scene.serve())
    v = columns.load(scene.root)["scope_v"]
    columns.save_scope(scene.root, {"tf": "7d", "types": [], "where": [], "v": v}, at_ms=3)     # another device
    p.click('.gfd [data-g="tf"]')
    p.click('.cpop [data-tf="4h"]')
    p.wait_for_selector(".oitoast.no")
    assert "Not saved" in p.inner_text(".oitoast") and p.evaluate("oiColumns.config().scope.tf") == "7d"
    assert columns.load(scene.root)["scope"]["tf"] == "7d" and _bar(p) == _served_bar(scene)


def test_the_minute_s_refresh_keeps_the_bar_the_page_holds(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    old = p.evaluate("JSON.parse(document.getElementById('oidata').textContent)")
    p.click('.gfd [data-g="tf"]')
    p.click('.cpop [data-tf="1h"]')
    p.wait_for_function("oiColumns.config().scope_v")
    p.evaluate("d => oiColumns.refresh(d)", old)
    assert p.evaluate("oiColumns.config().scope.tf") == "1h" and ">1h<" in _bar(p)


def test_another_device_s_scope_brought_by_the_refresh_redraws_the_bar(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    scene.keep_scope({"tf": "7d", "types": ["Crypto"], "where": []}, at_ms=5)
    scene.render()
    new = p.evaluate("fetch('index.html').then(r=>r.text()).then(t=>JSON.parse(new DOMParser().parseFromString(t,'text/html').getElementById('oidata').textContent))")
    p.evaluate("d => oiColumns.refresh(d)", new)
    assert _bar(p) == _served_bar(scene) and ">7d<" in _bar(p)


def test_the_asset_type_row_removed_by_its_cross_never_another_condition(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.keep_columns([{"metric": "price_change", "order": "highest", "window": "24h", "type": "Crypto",
                         "where": [{"metric": "oi", "op": "at_least", "v": ["1M"]}]}])
    scene.render()
    p = _open(browser, scene.serve())
    p.click('[data-col="0"] [data-act="menu"]')
    assert p.locator(".cpop .cond").count() == 2
    p.locator(".cpop .cond").nth(0).locator(".cx").click()                              # « Asset type »'s ×
    p.click(".cpop .pgo")
    p.wait_for_function("!oiColumns.config().columns[0].type")
    kept = columns.load(scene.root)["columns"][0]
    assert "type" not in kept and kept["where"] == [{"metric": "oi", "op": "at_least", "v": ["1M"]}]


def test_the_last_column_s_menu_stays_inside_the_window(tmp_path, browser):
    """Seen on the real screens (r12): the menu measured empty, then filled — its right part off the window."""
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('[data-col="3"] [data-act="menu"]')
    p.click(".cpop .padd")
    assert p.evaluate("document.querySelector('.cpop').getBoundingClientRect().right") <= 1280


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


def test_two_quick_removals_on_a_phone_both_hold(tmp_path, browser):
    """Two saves on a phone, the second tapped while the first is on the network: both kept, never « changed elsewhere ».
    Since the phone's bar is one line (Trade Ideas mandate §4.1, d8f0f5f3) its filters are removed in their sheet — the
    first removal is « Show », the second the timeframe tapped at once."""
    scene = Scene(tmp_path)
    scene.keep_scope({"tf": "24h", "types": ["Crypto"], "where": [{"metric": "oi", "op": "at_least", "v": ["1M"]}]})
    scene.render()
    scene.delay = 0.4
    p = _open(browser, scene.serve(), width=400)
    p.click('.gfm [data-g="sheet"]')
    p.click('.cpop [data-pre=""][data-m="oi"]')
    p.click('.cpop [data-dty="All"]')
    p.click('.cpop [data-show]')
    assert p.evaluate("oiFilters.busy()")                               # the first save still on the network
    p.click('.gfm [data-g="tf"]')
    p.click('.cpop [data-tf="4h"]')
    p.wait_for_function("!oiFilters.busy()", timeout=5000)
    assert columns.load(scene.root)["scope"] == {"tf": "4h", "types": [], "where": []} and p.locator(".oitoast").count() == 0


def test_two_quick_column_taps_are_both_kept(tmp_path, browser):
    scene = Scene(tmp_path)
    scene.delay = 0.4
    p = _open(browser, scene.serve())
    p.click('[data-col="0"] [data-act="order"]')
    p.click('[data-col="3"] [data-act="order"]')
    p.wait_for_timeout(1500)
    kept = columns.load(scene.root)["columns"]
    assert kept[0]["order"] == "lowest" and kept[3]["order"] == "highest" and p.locator(".oitoast").count() == 0
    _same_as_the_server(p, scene)


def test_closing_the_phone_s_filter_list_keeps_the_sheet_s_draft(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve(), width=400)
    p.click('.gfm [data-g="sheet"]')
    p.click('.cpop [data-dty="Crypto"]')
    p.click('.cpop [data-dadd]')
    p.click(".cscrim", position={"x": 20, "y": 20})
    assert p.is_visible('.cpop [data-show]') and "on" in p.get_attribute('.cpop [data-dty="Crypto"]', "class")


# -- a refusal goes back to what the page showed, another device's setting included (counter-review of L3) ---------

def _brought(p, scene):
    """The minute's render, after another device's save: what `again()` hands the page."""
    scene.render()
    nd = p.evaluate("fetch('index.html').then(r=>r.text()).then(t=>JSON.parse(new DOMParser()"
                    ".parseFromString(t,'text/html').getElementById('oidata').textContent))")
    p.evaluate("d => oiColumns.refresh(d)", nd)


def test_a_refused_filter_goes_back_to_the_other_device_s_setting_never_erases_it(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    scene.keep_scope({"tf": "7d", "types": ["Crypto"], "where": []}, at_ms=5)                   # the phone
    _brought(p, scene)
    assert p.evaluate("oiColumns.config().scope.tf") == "7d"
    p.click('.gfd [data-m="oi"]')
    p.fill('.cpop .pv[data-k=lo]', "abc")
    p.click(".cpop .pgo")
    p.wait_for_selector(".oitoast.no")
    _settled(p)
    assert p.evaluate("oiColumns.config().scope") == {"tf": "7d", "types": ["Crypto"], "where": []}
    #: the next tap keeps the phone's setting
    p.click('.gfd [data-m="oi"]')
    p.click('.cpop [data-pre="100M"]')
    _settled(p)
    assert columns.load(scene.root)["scope"] == {"tf": "7d", "types": ["Crypto"],
                                                 "where": [{"metric": "oi", "op": "at_least", "v": ["100M"]}]}


def test_a_refused_column_goes_back_to_the_other_device_s_columns(tmp_path, browser):
    scene = Scene(tmp_path)
    p = _open(browser, scene.serve())
    p.click('[data-col="0"] [data-act="order"]')                                           # a first series
    _settled(p)
    other = columns.load(scene.root)["columns"]
    other[3]["order"] = "highest"
    scene.keep_columns(other, at_ms=CAP["t_ms"] + 10)                                       # the phone
    _brought(p, scene)
    p.click('[data-col="1"] [data-act="filter"]')
    p.fill(".cpop .pv", "a lot")
    p.click(".cpop .pgo")
    p.wait_for_selector(".cpop .psay:not(:empty)")
    _settled(p)
    assert [c["order"] for c in p.evaluate("oiColumns.config().columns")] == \
        [c["order"] for c in columns.load(scene.root)["columns"]] == ["lowest", "highest", "highest", "highest"]


# -- D4 on the page's own clock: a capture that ages during the visit (GPT review of L3) ----------------------------

CLOCK = ("(()=>{const D0=Date;window.__now=%d;Date=class extends D0{constructor(...a){super(...(a.length?a:[window.__now]));}"
         "static now(){return window.__now;}};})()")


def _ages(p, minutes):
    p.evaluate("m => {window.__now += m * 60000; document.dispatchEvent(new Event('visibilitychange'));}", minutes)


def test_markets_open_past_fifteen_minutes_no_longer_shows_the_capture_as_current(tmp_path, browser):
    scene = Scene(tmp_path)
    url = scene.serve()
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.add_init_script(CLOCK % (CAP["t_ms"] + 60_000))
    p.goto(url)
    assert re.findall(r'data-coin="([^"]+)"', _board(p))
    _ages(p, 10)                                                       # 11 minutes old: still current
    assert re.findall(r'data-coin="([^"]+)"', _board(p))
    _ages(p, 6)                                                        # 17 minutes, the server silent
    assert re.findall(r'data-coin="([^"]+)"', _board(p)) == []
    assert p.inner_text("#oiempty") == "Data delayed" and "late" in p.get_attribute(".rhead .cap", "class")


def test_an_asset_s_pane_open_past_fifteen_minutes_says_data_delayed_the_rest_untouched(tmp_path, browser):
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    import socket
    import threading
    from openinterests.app import asset_page
    from openinterests.research.momentum_breakout import chart
    site = tmp_path / "site"
    (site / "asset").mkdir(parents=True)
    for k, v in ui.assets().items():
        (site / k).write_text(v)
    (site / chart.LIBRARY_FILE).write_text(chart.library())
    (site / "asset" / "btc.html").write_text(asset_page.page(
        "BTC", capture=CAP, bases=BASES, config=KEPT, origin=0, states={}, hrefs={},
        state={"panel": "prepare", "coin": "BTC", "now": "100000", "draft": {}}, candles=[],
        now_ms=CAP["t_ms"] + 60_000, net="main", extra=FOUR))

    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(site), **k)

        def log_message(self, *a):
            return
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever, daemon=True).start()
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.add_init_script(CLOCK % (CAP["t_ms"] + 60_000))
    p.goto(f"http://127.0.0.1:{port}/asset/btc.html")
    pane = lambda: p.inner_html("aside.lp .board")                      # noqa: E731
    centre = p.inner_html(".dside")
    assert re.findall(r'data-coin="([^"]+)"', pane()) and not p.is_visible("#oilate")
    _ages(p, 16)
    assert re.findall(r'data-coin="([^"]+)"', pane()) == [] and p.is_visible("#oilate")
    assert p.inner_text("#oilate") == "Data delayed"
    assert p.inner_html(".dside") == centre                             # the trade panel untouched


# -- the setting kept, never an older page's (Vincent, 2026-11-09) ---------------------------------------------------

def test_a_page_written_before_a_save_shows_the_setting_kept(tmp_path, browser):
    """Back from an asset, the minute's page still held the column changed a moment ago: it now asks the setting kept —
    and keeps showing a column on a phone (issue #1342: adopted at the opening, the setting lost the phone's column, none
    shown at 400 px)."""
    scene = Scene(tmp_path)                                            # the page written now, the default columns
    kept = columns.load(scene.root)["columns"]
    kept[1] = {"metric": "volume_usd", "order": "highest", "window": "24h"}
    scene.keep_columns(kept, at_ms=CAP["t_ms"] + 5)                     # saved after the page was written
    p = _open(browser, scene.serve())
    p.wait_for_function("oiColumns.config().columns[1].metric==='volume_usd'", timeout=5000)
    _same_as_the_server(p, scene)


def test_a_phone_s_column_gone_from_the_setting_kept_gives_way_to_its_landing_never_to_none(tmp_path, browser):
    """Issue #1342, its other branch: the phone showed its fourth column; the setting kept since has two — the phone
    shows one of them (its landing), never none."""
    scene = Scene(tmp_path)
    kept = columns.load(scene.root)["columns"]
    scene.keep_columns(kept[:2], at_ms=CAP["t_ms"] + 5)                 # two columns, saved after the page was written
    p = scene_browser = browser.new_page(viewport={"width": 400, "height": 860}, is_mobile=True, has_touch=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.add_init_script("try{localStorage.setItem('oiTab.mine','3')}catch(e){}")
    p.goto(scene.serve())
    p.wait_for_function("oiColumns.config().columns.length === 2", timeout=5000)
    _settled(p)
    assert p.evaluate("document.querySelectorAll('.board section.rd.ph').length") == 1
    scene_browser.close()


def test_a_phone_keeps_one_column_through_the_minute_s_refresh_in_place(tmp_path, browser):
    """Codex's adversarial review of the fix of #1342: the minute's refresh in place adopts the setting too
    (`oiColumns.refresh`) — without a tab chosen it left the phone with no column. Every adoption keeps the column shown."""
    scene = Scene(tmp_path)
    p = browser.new_page(viewport={"width": 400, "height": 860}, is_mobile=True, has_touch=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(scene.serve())
    _settled(p)
    assert p.evaluate("document.querySelectorAll('.board section.rd.ph').length") == 1
    p.evaluate("oiColumns.refresh(JSON.parse(document.getElementById('oidata').textContent))")
    _settled(p)
    assert p.evaluate("document.querySelectorAll('.board section.rd.ph').length") == 1
    p.close()


def _asset_scene(tmp_path):
    from openinterests.app import asset_page
    from openinterests.research.momentum_breakout import chart
    scene = Scene(tmp_path)
    (scene.site / "asset").mkdir()
    (scene.site / chart.LIBRARY_FILE).write_text(chart.library())

    def page():
        (scene.site / "asset" / "btc.html").write_text(asset_page.page(
            "BTC", capture=CAP, bases=BASES, config=columns.load(scene.root), origin=0, states={}, hrefs={},
            state={"panel": "prepare", "coin": "BTC", "now": "100000", "draft": {}}, candles=[],
            now_ms=CAP["t_ms"] + 60_000, net="main", extra=FOUR))
    page()
    return scene, page


