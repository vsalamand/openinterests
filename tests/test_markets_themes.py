"""MARKETS M2, FOUR THEMES (cadrage `openinterests-reviews/77-trade-like-a-machine/v2/build/M2/`, validated by Vincent on
2026-12-01: « ok pour Markets », with its recommendations — the chips as the phone's column selector, ADX the big figure
of Trend; `81-trading-intelligence/DECISIONS-2026-11-30.md`).

Overview (renamed Movers by framing 93-markets-levels, which puts Levels first), Trend, Positioning and Flows, four
columns each, a question each; My columns, Explore and Price × open interest retired — a profile that kept them opens normally, its other views kept; the floor « Volume 24h from $5M »
active for all and always measured on 24 hours; Trend's columns on their own units (ADX 1D, RSI 4H) and its trend
condition; each cell its figure alone, a value not read said « not read »; the phone's landing on a column that fills
its first screen; Flows' coverage said once for the theme."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

from openinterests.app import columns, markets_filters
from tests import account_scene
from tests.price_scene import priced

T = 1_796_100_000_000
#: [open interest (contracts), mark, oracle, hourly funding, 24h notional volume]
CAP = {"t_ms": T, "ctx": {
    "BTC": ["30000", "100000", "100000", "0.0000125", "3000000000"],
    "ETH": ["400000", "3000", "3000", "0.00005", "900000000"],
    "SOL": ["9000000", "150", "150", "-0.00006", "400000000"],
    "AERO": ["40000000", "0.55", "0.55", "0.00001", "40000000"],
    "TINY": ["1000000", "0.5", "0.5", "0.00001", "2000000"],
    "xyz:NVDA": ["2000000", "170", "170", "0.00002", "500000000"]},
    "categories": {"xyz:NVDA": "stocks"}}
BASES = {"24h": {"BTC": ["29000", "99000", "99000", "0", "1"], "ETH": ["390000", "3100", "3100", "0", "1"],
                 "SOL": ["8000000", "160", "160", "0", "1"], "AERO": ["41000000", "0.5", "0.5", "0", "1"],
                 "TINY": ["900000", "0.4", "0.4", "0", "1"], "xyz:NVDA": ["1400000", "180", "180", "0", "1"]},
         "1h": {"TINY": ["900000", "0.4", "0.4", "0", "1"]}}


def trend_inputs(d1: "str | None", h4: "str | None") -> dict:
    """The facts pass's trend inputs (`markets_facts.trend_of`, `levels_of`) for a Daily and a 4H trend « up »,
    « down » or « none » (`readings.trend`); None leaves that unit unread."""
    out = {"close": {}, "di_plus": {}, "di_minus": {}, "atr": {}, "adx": {}, "levels": {}}
    for unit, tag, want in (("1D", "1D", d1), ("4h", "4H", h4)):
        if want is None:
            continue
        up, down = want == "up", want == "down"
        out["close"][unit] = "110" if up else "80" if down else "100"
        out["di_plus"][unit], out["di_minus"][unit] = ("30", "10") if up else ("10", "30") if down else ("20", "20")
        out["adx"][unit], out["atr"][unit] = "30", "10"
        out["levels"][f"EMA 20 · {tag}"], out["levels"][f"EMA 50 · {tag}"] = ("100", "90") if up else ("100", "110") \
            if down else ("100", "100")
    return out


def mk(price, *, vx="1", oi=None, spot=None, perps=None, vol_spot=None, rsi4=None, adx=None, trend=(None, None)):
    out = {"price_change": {w: str(price) for w in ("1h", "4h", "24h", "7d")},
           "volume_x": {w: str(vx) for w in ("1h", "4h", "24h", "7d")}, **trend_inputs(*trend)}
    if spot is not None:
        out["spot_cvd_pct"] = {"24h": str(spot)}
        out["volume_spot"] = {"24h": str(vol_spot)}
    if perps is not None:
        out["cvd_perps_pct"] = {"24h": str(perps)}
    if rsi4 is not None:
        out["rsi"] = {"4h": str(rsi4), "1D": "50"}
    if adx is not None:
        out["adx"]["1D"] = str(adx)
    return out


#: BTC: the Daily up, 4H down, overbought on 4H, buying on spot and perps. ETH: the Daily down. SOL: the Daily not read,
#: oversold on 4H. AERO: no trend. TINY: under the floor ($2M of 24h volume), the biggest gainer. NVDA: a stock, no flow
FACTS = {"t_ms": T - 600_000, "markets": {
    "BTC": mk(2.0, vx="2.5", spot=3.0, perps=2.5, vol_spot=2_000_000_000, rsi4=75, adx=41, trend=("up", "down")),
    "ETH": mk(-3.0, spot=-1.0, perps=-4.0, vol_spot=500_000_000, rsi4=40, adx=33, trend=("down", "none")),
    "SOL": mk(-1.5, spot=-6.0, vol_spot=100_000_000, rsi4=22, trend=(None, "up")),
    "AERO": mk(5.0, vx="3", rsi4=55, adx=12, trend=("none", "none")),
    "TINY": mk(40.0, vx="9", spot=50.0, perps=9.0, vol_spot=1_000, rsi4=90, adx=60, trend=("up", "up")),
    "xyz:NVDA": mk(-4.5, rsi4=31, adx=25, trend=("down", "down"))}}
CAP, BASES = priced(CAP, BASES, FACTS["markets"])


def table():
    return columns.facts(CAP, BASES, FACTS)


def config(view="movers", **k):
    return dict(columns.default(), view=view, **k)


def coins(cfg, i, t=None):
    t = t or table()
    spec = columns.view_columns(cfg)[i]
    return [c for c, _ in columns.ranked(t, spec, scope=columns.scope_of(cfg))[0]]


def board(cfg, **k):
    return columns.board(CAP, bases=BASES, extra=FACTS, config=cfg, now_ms=T, **k).split('<script id="oidata"')[0]


def section(page, i):
    return page.split(f'data-col="{i}"')[1].split("</section>")[0]


def under(page, i, coin):
    got = re.search(r'class="sub lv[^"]*">([^<]*)</div>', section(page, i).split(f'data-coin="{coin}"')[1].split("</a>")[0])
    return got.group(1) if got else None


def write(tmp, markets):
    (account_scene.mine(tmp) / "profile.json").write_text(json.dumps({"risk": {"x": 1}, "markets": markets}))


# -- the four themes -------------------------------------------------------------------------------------------------

def test_five_themes_each_four_columns_as_the_mockup_names_them():
    #: LEVELS FIRST, OVERVIEW RENAMED MOVERS (framing 93-markets-levels, Vincent 2026-12-14: « Markets Levels puis Movers »)
    assert columns.VIEWS == (("levels", "Levels"), ("movers", "Movers"), ("trend", "Trend"),
                             ("positioning", "Positioning"), ("flows", "Flows"))
    titles = {v: [columns.title(c) for c in columns.PROPOSED[v]] for v in columns.VIEW_IDS}
    assert titles == {"levels": ["Previous day", "Previous week", "Previous month", "Quarter · Year"],
                      "movers": ["Gainers", "Losers", "Most traded", "Heavy volume"],
                      "trend": ["Uptrend · 1D", "Downtrend · 1D", "Overbought · 4H", "Oversold · 4H"],
                      "positioning": ["OI rising as price rises", "OI rising as price falls", "Longs pay", "Shorts pay"],
                      "flows": ["Spot buying", "Spot selling", "Perps buying", "Perps selling"]}
    #: EACH COLUMN'S LINE SAYS ITS METRIC AND ITS RULE (the mockup's « ADX 14 · strongest first »)
    assert [columns.caption(c) for c in columns.PROPOSED["trend"]] == [
        "ADX 14 · strongest first", "ADX 14 · strongest first", "RSI 14 · 70 and above", "RSI 14 · 30 and below"]
    assert [columns.caption(c) for c in columns.PROPOSED["positioning"]] == [
        "OI % · up 2% and more · price up", "OI % · up 2% and more · price down", "Funding · 0.0038%/h and above",
        "Funding · −0.0038%/h and below"]
    assert [columns.caption(c) for c in columns.PROPOSED["movers"]] == [
        "Price %", "Price %", "Volume Perps $", "Rel. volume · 2× and above"]
    assert [columns.caption(c) for c in columns.PROPOSED["flows"]] == [
        "Spot CVD % · 2% and above", "Spot CVD % · −2% and below", "Perps CVD % · 2% and above",
        "Perps CVD % · −2% and below"]
    #: A COLUMN WHOSE RULE THE USER CHANGED IS HIS: its rule, never the product's caption; sorted otherwise, its caption
    assert columns.caption(dict(columns.PROPOSED["movers"][0], order="lowest")) == "Price %"
    changed = dict(columns.PROPOSED["movers"][0], where=[{"metric": "price_change", "op": "above", "v": ["1"]}])
    assert columns.caption(changed) is None


def test_each_theme_ranks_by_its_rule_inside_the_floor():
    #: TINY is under the floor ($2M): in no column, whatever its figures
    assert coins(config("movers"), 0) == ["AERO", "BTC"] and coins(config("movers"), 1) == ["xyz:NVDA", "ETH", "SOL"]
    assert coins(config("movers"), 2) == ["BTC", "ETH", "xyz:NVDA", "SOL", "AERO"]
    assert coins(config("movers"), 3) == ["AERO", "BTC"]
    #: TREND: the Daily's trend, strongest ADX first; RSI on 4H whatever the bar's timeframe
    assert coins(config("trend"), 0) == ["BTC"] and coins(config("trend"), 1) == ["ETH", "xyz:NVDA"]
    assert coins(config("trend"), 2) == ["BTC"] and coins(config("trend"), 3) == ["SOL"]
    at_1h = config("trend", scope=dict(columns.default()["scope"], tf="1h"))
    assert coins(at_1h, 2) == ["BTC"] and coins(at_1h, 3) == ["SOL"]
    #: POSITIONING: OI up 2 % and more with the price's sign; the notable funding either way
    assert coins(config("positioning"), 0) == ["BTC"]
    assert coins(config("positioning"), 2) == ["ETH"] and coins(config("positioning"), 3) == ["SOL"]
    #: FLOWS: each venue's share of its volume, 2 % and more, the spot floor kept
    assert coins(config("flows"), 0) == ["BTC"] and coins(config("flows"), 1) == ["SOL"]
    assert coins(config("flows"), 2) == ["BTC"] and coins(config("flows"), 3) == ["ETH"]


def test_a_trend_not_read_is_not_read_never_no_trend():
    t = table()
    spec = columns.PROPOSED["trend"][0]
    rows, unknown = columns.ranked(t, spec, scope=columns.scope_of(config("trend")))
    assert "SOL" in unknown and "AERO" not in unknown
    assert columns.not_read(t, spec, unknown) == 1


# -- the floor, active for all, always 24 hours ----------------------------------------------------------------------

def test_the_floor_is_active_at_the_opening_and_measured_on_24_hours_whatever_the_timeframe():
    assert columns.default()["scope"]["where"] == [{"metric": "volume_usd", "op": "at_least", "v": ["5M"]}]
    t = table()
    #: AT 1H, TINY's « Volume Perps $ 1h » is not read; its 24h volume ($2M) still decides it
    for tf in ("1h", "4h", "24h", "7d"):
        sc = dict(columns.default()["scope"], tf=tf)
        assert columns.crit_window(sc["where"][0], tf) == "24h"
        assert columns.admit(t["TINY"], sc) == "failed" and columns.admit(t["BTC"], sc) == "in"


def test_the_chip_says_volume_24h_from_5m():
    bar = markets_filters.bar(columns.default()["scope"])
    assert "Volume 24h from $5M" in bar and "≥" not in bar
    assert "Volume 24h" in markets_filters.bar({"tf": "4h", "types": [], "where": []})


def test_a_profile_whose_bar_was_kept_before_the_floor_gets_it_once_and_its_removal_is_kept(tmp_path):
    write(tmp_path, {"scope": {"tf": "4h", "types": ["Crypto"], "where": []}, "scope_set_at_ms": 5})
    got = columns.load(tmp_path)["scope"]
    assert got["tf"] == "4h" and got["types"] == ["Crypto"] and got["where"] == [columns.FLOOR]
    #: REMOVED SINCE: kept removed
    write(tmp_path, {"scope": {"tf": "4h", "types": [], "where": []}, "scope_set_at_ms": 1, "scope_floor": True})
    assert columns.load(tmp_path)["scope"]["where"] == []
    #: A VOLUME CRITERION OF ITS OWN BEFORE: his, never doubled
    own = {"metric": "volume_usd", "op": "at_least", "v": ["20M"]}
    write(tmp_path, {"scope": {"tf": "24h", "types": [], "where": [own]}, "scope_set_at_ms": 5})
    assert columns.load(tmp_path)["scope"]["where"] == [own]


# -- the views retired ---------------------------------------------------------------------------------------------

def test_a_profile_that_kept_retired_views_opens_normally_its_other_views_kept(tmp_path):
    mine = [{"metric": "oi", "order": "highest", "type": "All"}]
    edited = [dict(c) for c in columns.PROPOSED["movers"]]
    edited[3] = {"metric": "oi", "order": "highest", "type": "All"}
    #: OVERVIEW KEPT BY THE PROFILE, READ AS MOVERS (framing 93); the retired view opens the first theme, Levels
    write(tmp_path, {"columns": mine, "phone": 0, "set_at_ms": 3,
                     "views": {"view": "explore", "custom": {"explore": {"columns": mine},
                                                            "pxoi": {"columns": mine},
                                                            "overview": {"columns": edited}}},
                     "views_set_at_ms": 4})
    got = columns.load(tmp_path)
    assert got["view"] == "levels" and set(got["custom"]) == {"movers"}
    assert columns.view_columns(dict(got, view="movers")) == edited
    #: « MY COLUMNS » IS NO LONGER A VIEW
    write(tmp_path, {"columns": mine, "phone": 0, "set_at_ms": 3})
    got = columns.load(tmp_path)
    assert got["view"] == "levels" and columns.view_columns(got) == list(columns.PROPOSED["levels"])
    #: A SAVE OVER IT KEEPS WHAT IS KEPT (no block set aside as unreadable)
    write(tmp_path, {"views": {"view": "pxoi", "custom": {"pxoi": {"columns": mine}}}, "views_set_at_ms": 4})
    columns.save_view(tmp_path, "trend")
    assert columns.load(tmp_path)["view"] == "trend"
    assert "markets_unreadable" not in json.loads((account_scene.mine(tmp_path) / "profile.json").read_text())


def test_the_retired_views_are_no_longer_offered():
    page = board(config("movers"))
    for gone in ("Explore", "Price × open interest", "My columns", 'data-g="view"', "+ Column"):
        assert gone not in page


# -- the theme tabs ------------------------------------------------------------------------------------------------

def test_the_themes_are_tabs_a_changed_one_says_edited_and_offers_reset_view():
    page = board(config("trend"))
    tabs = re.search(r'<div class="btabs mtabs"[^>]*>(.*?)</div>', page, re.S).group(1)
    assert re.findall(r'data-view="(\w+)"', tabs) == list(columns.VIEW_IDS)
    assert 'class="on" data-view="trend"' in tabs and "Edited" not in tabs
    edited = [dict(c) for c in columns.PROPOSED["trend"]]
    edited[0]["order"] = "lowest"
    page = board(config("trend", custom={"trend": {"columns": edited}}))
    assert '<span class="tc">Edited</span>' in page and "data-reset" in page


def test_trend_has_no_timeframe_chip_the_others_have():
    assert 'data-g="tf"' not in board(config("trend")).split('id="oifilters"')[1].split('<div class="board')[0]
    assert 'data-g="tf"' in board(config("movers"))


# -- the cells -----------------------------------------------------------------------------------------------------

def test_each_cell_its_figure_alone_the_line_under_it_as_the_mockup():
    page = board(config("trend"))
    #: UPTREND · 1D: the ADX alone, the 4H trend under it in its colour
    assert re.search(r'data-coin="BTC".*?class="px cv">41.0</div><div class="sub lv neg">4H downtrend</div>',
                     section(page, 0), re.S)
    #: OVERSOLD · 4H: the Daily's trend under it; a unit not read said, never blank
    assert under(page, 3, "SOL") == "1D not available"
    #: NO CONFIRMED TREND IS NOT REPEATED UNDER EVERY ROW
    assert under(page, 1, "ETH") is None
    page = board(config("flows"))
    #: THE OTHER VENUE'S SHARE, « not read » when it is not
    assert under(page, 0, "BTC") == "Perps +2.5%" and under(page, 1, "SOL") == "Perps not read"
    page = board(config("positioning"))
    assert under(page, 0, "BTC") == "Price +2.0%"
    assert under(page, 2, "ETH") == "OI $1.2B"
    page = board(config("movers"))
    assert under(page, 3, "AERO") == "$40.0M"


def test_each_foot_counts_the_markets_not_read_flows_said_once_for_the_theme():
    page = board(config("trend"))
    assert "1 market" in section(page, 0) and "1 not read" in section(page, 0)
    page = board(config("flows"))
    assert "not read" not in section(page, 1).split('class="rfoot"')[1]
    cov = re.search(r'<div class="fcov"[^>]*>(.*?)</div>', page, re.S).group(1)
    #: FIVE LIQUID MARKETS; SPOT READ ON BTC, ETH, SOL — ETH leans neither way; PERPS ON BTC, ETH
    assert re.sub(r"<[^>]+>", "", cov) == "Spot 3 of 5 read · 1 no clear pressurePerps 2 of 5 read · 0 no clear pressure"


def test_a_market_without_a_logo_shows_its_initial():
    from openinterests.app import ui
    assert "oiLogoInitial" in ui.LOGO_JS


# -- the phone ---------------------------------------------------------------------------------------------------

def test_the_phone_lands_on_a_column_that_fills_its_first_screen_else_the_fullest():
    assert columns.landing([2, 31, 20, 3]) == 1
    assert columns.landing([2, 5, 7, 3]) == 2 and columns.landing([0, 7, 7, 3]) == 1
    assert columns.landing([9, 31, 20, 3]) == 0 and columns.landing([0, 0, 0, 0]) == 0
    #: TREND OPENS ON DOWNTREND HERE (2 rows), THE FULLEST
    assert 'class="rd ph" data-col="1"' in board(config("trend"))


def test_the_phone_selects_its_column_among_chips_each_with_its_count():
    page = board(config("trend"))
    chips = re.search(r'<div class="csw"[^>]*>(.*?)</div>', page, re.S).group(1)
    got = [(a, re.sub(r"<[^>]+>", "", b)) for a, b in re.findall(r'data-ct="(\d)"[^>]*><span>[^<]*</span><b>([^<]*)</b>', chips)]
    assert got == [("0", "1"), ("1", "2"), ("2", "1"), ("3", "1")]


# -- the search and the entry from the Outlook ----------------------------------------------------------------------

def test_the_search_keeps_a_columns_condition():
    from openinterests.app.columns import SCRIPT
    #: A NAME TYPED passes over the scope, never a column's own condition
    assert re.search(r"Q\?named\(c\)&&status\(F\[c\],s\)===\"in\"", SCRIPT)


def test_the_outlook_entry_names_a_theme_a_universe_and_a_column():
    from openinterests.app.columns import SCRIPT
    for p in ('get("theme")', 'getAll("type")', 'get("col")'):
        assert p in SCRIPT


def test_data_delayed_is_said_in_the_times_line_never_a_line_of_its_own():
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=config("trend"), now_ms=T + 3_600_000)
    assert '<span class="cap late">Data delayed</span>' in page
    assert "ppill" not in page.split('<script id="oidata"')[0]
    #: NOTHING READ IS NEVER « 0 MARKETS » (UNKNOWN is never FLAT): no count at a late column's foot
    assert "0 markets" not in page.split('<script id="oidata"')[0]
    #: NO COUNT IN THE CHIPS, never « 0 »
    chips = re.search(r'<div class="csw"[^>]*>(.*?)</div>', page, re.S).group(1)
    assert re.findall(r"<b>([^<]*)</b>", chips) == ["", "", "", ""]


def test_a_column_where_nothing_is_read_counts_no_zero_in_its_chip():
    """UNKNOWN is never FLAT: a column whose measure no market in the scope has read shows no count in its chip, never
    « 0 »; a column read and passed by none says « 0 »."""
    t = table()
    for f in t.values():
        f["price_change"] = {}
    #: no previous day price: the price's change is not read, whatever the hourly pass says
    page = columns.board(dict(CAP, prev_day={}), bases=BASES, extra=FACTS,
                         config=config("movers"), now_ms=T).split('<script id="oidata"')[0]
    chips = re.search(r'<div class="csw"[^>]*>(.*?)</div>', page, re.S).group(1)
    assert re.findall(r"<b>([^<]*)</b>", chips)[:2] == ["", ""]
    #: TREND, READ: Oversold · 4H with none would say « 0 »
    assert columns.nothing_read(t, columns.PROPOSED["movers"][0], columns.default()["scope"]) is True


# -- the reviews of 417617ff (code and product, 2026-12-01) ----------------------------------------------------------

def test_a_bar_saved_by_the_former_code_gets_the_floor_whatever_its_date(tmp_path):
    """Code review, finding 5: a bar saved before the floor's code was served, even on 2026-12-01, takes it once; a bar
    this code saved never again."""
    write(tmp_path, {"scope": {"tf": "24h", "types": [], "where": []}, "scope_set_at_ms": T})
    assert columns.load(tmp_path)["scope"]["where"] == [columns.FLOOR]
    columns.save_scope(tmp_path, {"tf": "24h", "types": [], "where": [], "v": T}, at_ms=T + 1)
    assert columns.load(tmp_path)["scope"]["where"] == []


def test_in_trend_the_bar_says_its_criteria_on_24_hours_as_measured():
    """Code review, finding 3: a theme without a timeframe measures the bar's criteria on 24 hours — its chips say so."""
    sc = {"tf": "4h", "types": [], "where": [{"metric": "price_change", "op": "above", "v": ["0"]}]}
    assert "Price % 24h above 0%" in markets_filters.bar(sc, fixed=True)
    assert "Price % 4h above 0%" in markets_filters.bar(sc)


def test_a_reading_with_a_trend_added_is_no_longer_that_reading():
    """Code review, finding 4a: « Heavy volume » with « Trend · 1D » added says its rule, trend included."""
    col = dict(columns._rc("Heavy volume"), trend="up")
    got = columns.clean_columns({"columns": [col]})["columns"][0]
    assert "reading" not in got and "Uptrend 1D" in (got.get("name") or columns.rule_text(got))


def test_a_theme_column_whose_rule_changed_gives_its_name_to_its_rule():
    """Code review, finding 4b: Uptrend · 1D turned to a Downtrend no longer says « Uptrend · 1D »; sorted otherwise, it
    keeps its name and its caption, the order said."""
    up = dict(columns.PROPOSED["trend"][0])
    got = columns.clean_columns({"columns": [dict(up, trend="down")]})["columns"][0]
    assert got.get("name") != "Uptrend · 1D" and columns.title(got) == "Downtrend 1D"
    flipped = columns.clean_columns({"columns": [dict(up, order="lowest")]})["columns"][0]
    assert flipped["name"] == "Uptrend · 1D" and columns.caption(flipped) == "ADX 14 · weakest first"
    heavy = columns.clean_columns({"columns": [dict(columns.PROPOSED["movers"][3], order="lowest")]})["columns"][0]
    assert columns.caption(heavy) == "Rel. volume · 2× and above"


def test_no_column_line_writes_a_sign_before_a_figure_nor_a_venue():
    """Product review, IMPORTANT 3 (« jamais ≥ devant un chiffre », « sources derrière un ⓘ »): the rules and the
    readings in words."""
    from openinterests.market import readings
    for words in readings.ANSWER_FACTS.values():
        assert not re.search(r"[≥≤<>]|Binance|Coinbase", words), words
    c = {"metric": "volume_spot", "window": "24h", "op": "at_least", "v": ["1M"]}
    assert columns.cond_text(c) == "Volume Spot $ 24h from $1M"
    assert columns.cond_text({"metric": "price_change", "op": "above", "v": ["0"]}) == "Price % above 0"
    assert not re.search(r"SYMB=\{[^}]*[≥≤<>]", columns.SCRIPT)


def test_a_venue_that_reads_nothing_says_only_its_count():
    """Product review, MINOR: « 0 of 46 read » alone, never « · 0 no clear pressure »."""
    line = columns.coverage_line({"Spot": {"of": 46, "read": 0, "thin": 0, "neutral": 0},
                                  "Perps": {"of": 46, "read": 3, "thin": 0, "neutral": 1}})
    assert re.sub(r"<[^>]+>", "", line) == "Spot 0 of 46 readPerps 3 of 46 read · 1 no clear pressure"
