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

import pytest

from openinterests.app import columns
from tests import account_scene
from tests import markets_table as tb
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
    return columns.board(CAP, bases=BASES, extra=FACTS, config=cfg, now_ms=T, **k)


def write(tmp, markets):
    (account_scene.mine(tmp) / "profile.json").write_text(json.dumps({"risk": {"x": 1}, "markets": markets}))


# -- the four themes -------------------------------------------------------------------------------------------------

def test_five_themes_each_its_lists_in_the_metrics_words():
    #: LEVELS FIRST, OVERVIEW RENAMED MOVERS (framing 93-markets-levels, Vincent 2026-12-14: « Markets Levels puis Movers »)
    assert columns.VIEWS == (("levels", "Levels"), ("movers", "Movers"), ("trend", "Trend"),
                             ("positioning", "Positioning"), ("flows", "Flows"))
    #: THE SAVED NAMES UNCHANGED, the addresses' and the profiles' …
    titles = {v: [columns.title(c) for c in columns.PROPOSED[v]] for v in columns.VIEW_IDS}
    assert titles == {"levels": ["Previous day", "Previous week", "Previous month", "Quarter · Year"],
                      "movers": ["Gainers", "Losers", "Most traded", "Heavy volume"],
                      "trend": ["Uptrend · 1D", "Downtrend · 1D", "Overbought · 4H", "Oversold · 4H"],
                      "positioning": ["OI rising as price rises", "OI rising as price falls", "Longs pay", "Shorts pay"],
                      "flows": ["Spot buying", "Spot selling", "Perps buying", "Perps selling"]}
    #: … WHAT THE PAGE CALLS THEM (framing 107)
    said = {v: [n for i, n, _c in tb.lists(board(config(v))) if i >= 0] for v in columns.VIEW_IDS}
    assert said == {"levels": ["Prev day", "Prev week", "Prev month", "Quarter, year"],
                    "movers": ["Gainers", "Losers", "Most traded", "Heavy volume"],
                    "trend": ["Uptrend 1d", "Downtrend 1d", "Overbought 4h", "Oversold 4h"],
                    "positioning": ["New longs", "New shorts", "Longs pay", "Shorts pay"],
                    "flows": ["Spot buying", "Spot selling", "Perps buying", "Perps selling"]}


@pytest.mark.parametrize("view,at,said", [
    ("movers", 0, ["Change above 0%"]), ("movers", 1, ["Change below 0%"]), ("movers", 2, []),
    ("movers", 3, ["Rel. volume from 2×"]), ("trend", 0, ["Trend 1d up"]), ("trend", 1, ["Trend 1d down"]),
    ("trend", 2, ["RSI 4h from 70"]), ("trend", 3, ["RSI 4h up to 30"]),
    ("positioning", 0, ["OI % above 2%", "Change above 0%"]), ("positioning", 1, ["OI % above 2%", "Change below 0%"]),
    #: PER YEAR, as every funding figure: 0.0038 % an hour is 33.3 %
    ("positioning", 2, ["Funding APR above 33.3%"]), ("positioning", 3, ["Funding APR below −33.3%"]),
    ("flows", 1, ["CVD spot % below −2%", "Volume spot from $1M"]), ("flows", 2, ["CVD perps % above 2%"])])
def test_every_rule_of_a_list_is_said_the_page_s_floor_after_it(view, at, said):
    """BUILD-NOTES: every condition that narrows the open list is shown, each once."""
    spec = columns.PROPOSED[view][at]
    page = board(tb.alone(spec, "trend" if view == "trend" else "flows", scope=columns.default()["scope"]))
    assert tb.conditions(page) == said + ["24h volume from $5M"]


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
    page = board(tb.alone(columns.PROPOSED["trend"][3], "trend"))
    assert tb.cell(page, "SOL", "m-t1") == ("N/A", "") and tb.cell(page, "SOL", "m-t4") == ("Up", "")
    #: THE FOOT COUNTS THE MARKETS A FIGURE OF THE THEME IS MISSING FOR
    assert tb.foot(page) == "No data for 1"


# -- the floor, active for all, always 24 hours ----------------------------------------------------------------------

def test_the_floor_is_active_at_the_opening_and_measured_on_24_hours_whatever_the_timeframe():
    assert columns.default()["scope"]["where"] == [{"metric": "volume_usd", "op": "at_least", "v": ["5M"]}]
    t = table()
    #: AT 1H, TINY's « Volume Perps $ 1h » is not read; its 24h volume ($2M) still decides it
    for tf in ("1h", "4h", "24h", "7d"):
        sc = dict(columns.default()["scope"], tf=tf)
        assert columns.crit_window(sc["where"][0], tf) == "24h"
        assert columns.admit(t["TINY"], sc) == "failed" and columns.admit(t["BTC"], sc) == "in"


def test_the_floor_is_said_over_24_hours_at_every_period():
    for tf in columns.TIMEFRAMES:
        page = board(config("movers", scope=dict(columns.default()["scope"], tf=tf)))
        assert tb.conditions(page) == ["24h volume from $5M"], tf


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
    page = tb.drawn(board(config("movers")))
    for gone in ("Explore", "Price × open interest", "My columns"):
        assert gone not in page


# -- the theme tabs ------------------------------------------------------------------------------------------------

def test_the_themes_are_tabs_the_open_one_said_to_a_reader():
    tabs = re.search(r'id="oithemes" role="tablist">(.*?)</div>', board(config("trend")), re.S).group(1)
    assert re.findall(r'data-view="(\w+)"', tabs) == list(columns.VIEW_IDS)
    assert re.findall(r'data-view="(\w+)" role="tab" aria-selected="true"', tabs) == ["trend"]


def test_trend_has_no_period_its_heads_say_24h_the_others_have_one():
    page = board(config("trend"))
    assert "data-tf=" not in tb.drawn(page) and {"Change 24h", "OI % 24h"} <= set(tb.heads(page))
    page = board(config("positioning", scope=dict(columns.default()["scope"], tf="7d")))
    assert re.findall(r'data-tf="(\w+)" aria-pressed="true"', tb.drawn(page)) == ["7d", "7d"]    # a computer's, a phone's
    assert "Change" in tb.heads(page)


# -- the cells -----------------------------------------------------------------------------------------------------

def test_each_cell_its_figure_alone():
    page = board(tb.alone(columns.PROPOSED["trend"][0], "trend"))
    #: UPTREND: no « Trend 1d » column, the list says it; the 4H trend in ink, never coloured
    assert "Trend 1d" not in tb.heads(page) and tb.cell(page, "BTC", "m-ax") == ("41.0", "")
    assert tb.cell(page, "BTC", "m-t4") == ("Down", "") and tb.cell(page, "BTC", "m-rs") == ("75.0", "")
    page = board(tb.alone(columns.PROPOSED["flows"][1], "flows"))
    #: A FLOW NOT READ « N/A », its bar none, never a bar at zero
    assert tb.cell(page, "SOL", "m-cs") == ("−6.0%", "neg") and tb.cell(page, "SOL", "m-cp") == ("N/A", "")
    assert 'class="flw"' not in re.search(r'<td class="m-dr m-fp[^"]*">(.*?)</td>', tb.row(page, "SOL")).group(1)


def sides(top, retail, at=T):
    """A market's line as the pull keeps it (`oi_levels.lines`)."""
    x = lambda v: None if v is None else {"long": v}                                                # noqa: E731
    return {"as_of_ms": at, "share": 0.9, "held": {"top": x(top), "whales": x(0.5), "retail": x(retail)}}


def test_who_holds_each_side_is_two_columns_of_positioning_that_rank_and_filter():
    """FRAMING 110 (`markets-sorted-1280`), Vincent's « Ok » of 2026-12-23."""
    held = {"BTC": sides(0.374, 0.6949), "ETH": sides(None, 0.5), "SOL": sides(0.8, 0.7, at=T - 61 * 60_000)}
    show = lambda spec, **k: columns.board(CAP, bases=BASES, extra=dict(FACTS, held=held), now_ms=T,          # noqa: E731
                                           config=tb.alone(spec, scope=k or None))
    page = show({"metric": "oi", "order": "highest"})
    assert tb.heads(page)[3:5] == ["Top traders", "Retail"]
    assert tb.cell(page, "BTC", "m-sd m-tt") == ("Shorts 63%", "") and tb.cell(page, "BTC", "m-sd m-rt") == ("Longs 69%", "")
    assert "--l:37%" in tb.row(page, "BTC") and tb.cell(page, "ETH", "m-sd m-rt") == ("Even", "")
    #: TOO FEW ACCOUNTS, NOT COLLECTED, OR READ OVER AN HOUR AGO: « N/A », no bar
    assert [tb.cell(page, c, "m-sd m-tt")[0] for c in ("ETH", "SOL", "AERO")] == ["N/A"] * 3 and "lsb" not in tb.row(page, "SOL")
    #: A FILTER JUDGES THE FIGURE AS SHOWN, said in its words, the same at every period
    page = show({"metric": "retail_long", "order": "highest", "where": [{"metric": "top_long", "op": "at_most", "v": ["37"]}]},
                tf="1h", types=[], where=[{"metric": "retail_long", "op": "at_least", "v": ["69"]}])
    assert tb.coins(page) == ["BTC"] and tb.conditions(page) == ["Top traders short from 63%", "Retail long from 69%"]


def test_each_theme_has_one_foot_the_same_for_all_its_lists():
    #: FIVE LIQUID MARKETS; SPOT READ ON BTC, ETH, SOL — ETH leans neither way; PERPS ON BTC, ETH
    said = "CVD spot % No data for 2, no clear pressure 1 CVD perps % No data for 3"
    for spec in columns.PROPOSED["flows"]:
        assert tb.foot(board(tb.alone(spec, "flows", scope=columns.default()["scope"]))) == said


def test_a_market_without_a_logo_shows_its_initial():
    from openinterests.app import ui
    assert "oiLogoInitial" in ui.LOGO_JS


# -- the phone ---------------------------------------------------------------------------------------------------

def test_a_theme_without_all_opens_on_a_list_that_holds_five_rows_else_the_fullest():
    assert columns.landing([2, 31, 20, 3]) == 1
    assert columns.landing([2, 4, 3]) == 1 and columns.landing([0, 4, 4, 3]) == 1
    assert columns.landing([5, 31, 20, 3]) == 0 and columns.landing([0, 0, 0, 0]) == 0
    #: TREND OPENS ON DOWNTREND HERE (2 rows), THE FULLEST
    assert re.search(r'data-l="1" aria-pressed="true"', board(config("trend")))


def test_each_list_says_its_count():
    assert [c for _i, _n, c in tb.lists(board(config("trend")))] == [1, 2, 1, 1]
    assert tb.lists(board(config("movers")))[0] == (-1, "All", 5)


def test_all_of_levels_is_the_markets_of_its_lists_the_largest_open_interest_move_first():
    from tests import home_scene as S
    cap, bases, extra = S.real()
    t = columns.facts(cap, bases, extra, now_ms=cap["t_ms"] + 60_000)
    cfg = columns.default()
    page = columns.board(cap, bases=bases, extra=extra, now_ms=cap["t_ms"] + 60_000, config=cfg)
    each = [{c for c, _ in columns.ranked(t, s, scope=columns.scope_of(cfg))[0]} for s in columns.PROPOSED["levels"]]
    got = tb.coins(page)
    assert set(got) == set().union(*each) and tb.lists(page)[0][2] == len(got) > max(map(len, each))
    moves = [abs(columns.value(t[c], "oi_change", "24h")) for c in got if columns.value(t[c], "oi_change", "24h") is not None]
    assert moves == sorted(moves, reverse=True) and len(moves) > 10
    #: A ROW SPEAKS OF ITS NEAREST LEVEL AMONG THE LISTS THAT HOLD IT, its period said
    for c in got:
        near = min(t[c]["lvl"][s["level"]]["x"] for s, m in zip(columns.PROPOSED["levels"], each) if c in m)
        said = tb.cell(page, c, "m-lv")[0]
        assert said.startswith("At ") if near == 0 else said.startswith(f"{near}% "), (c, near, said)


# -- the search and the entry from the Outlook ----------------------------------------------------------------------

def test_data_delayed_is_said_beside_the_period_no_figure_nor_count():
    page = columns.board(CAP, bases=BASES, extra=FACTS, config=config("positioning"), now_ms=T + 3_600_000)
    assert '<div class="mctl" id="oictl"><span class="mlate">Data delayed</span>' in page and tb.coins(page) == []
    #: NOTHING READ IS NEVER « 0 » (UNKNOWN is never FLAT)
    assert [c for _i, _n, c in tb.lists(page)] == [None] * 4 and "No market" not in tb.drawn(page)


def test_a_list_where_nothing_is_read_counts_no_zero():
    """UNKNOWN is never FLAT: a list whose measure no market in the scope has read shows no count, never « 0 »; a list
    read and passed by none says « 0 »."""
    t = table()
    for f in t.values():
        f["price_change"] = {}
    #: no previous day price: the price's change is not read, whatever the hourly pass says
    page = columns.board(dict(CAP, prev_day={}), bases=BASES, extra=FACTS, config=config("movers"), now_ms=T)
    assert [c for i, _n, c in tb.lists(page) if i in (0, 1)] == [None, None]
    assert columns.nothing_read(t, columns.PROPOSED["movers"][0], columns.default()["scope"]) is True
    none = dict(FACTS, markets={c: {**f, "rsi": {"4h": "50", "1D": "50"}} for c, f in FACTS["markets"].items()})
    assert tb.lists(columns.board(CAP, bases=BASES, extra=none, config=config("trend"), now_ms=T))[3][2] == 0


# -- the reviews of 417617ff (code and product, 2026-12-01) ----------------------------------------------------------

def test_a_bar_saved_by_the_former_code_gets_the_floor_whatever_its_date(tmp_path):
    """Code review, finding 5: a bar saved before the floor's code was served, even on 2026-12-01, takes it once; a bar
    this code saved never again."""
    write(tmp_path, {"scope": {"tf": "24h", "types": [], "where": []}, "scope_set_at_ms": T})
    assert columns.load(tmp_path)["scope"]["where"] == [columns.FLOOR]
    columns.save_scope(tmp_path, {"tf": "24h", "types": [], "where": [], "v": T}, at_ms=T + 1)
    assert columns.load(tmp_path)["scope"]["where"] == []


def test_in_trend_the_page_s_filters_are_measured_on_the_day():
    """Code review, finding 3: a theme without a period measures the page's filters on 24 hours."""
    sc = {"tf": "4h", "types": [], "where": [{"metric": "rsi", "op": "above", "v": ["60"]}]}
    assert tb.conditions(board(tb.alone(columns.PROPOSED["trend"][2], "trend", scope=sc)))[-1] == "RSI 1d above 60"
    assert tb.conditions(board(tb.alone(columns.PROPOSED["movers"][2], scope=sc))) == ["RSI 4h above 60"]


def test_a_reading_with_a_trend_added_is_no_longer_that_reading():
    """Code review, finding 4a: « Heavy volume » with « Trend · 1D » added says its rule, trend included."""
    col = dict(columns._rc("Heavy volume"), trend="up")
    got = columns.clean_columns({"columns": [col]})["columns"][0]
    assert "reading" not in got and "Uptrend 1D" in (got.get("name") or columns.rule_text(got))


def test_a_product_s_name_stays_while_it_is_true_and_gives_way_when_it_is_not():
    """Code review, finding 4b: Uptrend · 1D turned to a Downtrend no longer says « Uptrend · 1D »; sorted otherwise, or
    narrowed, it keeps its name (framing 107: a condition changed from its pill never renames the list)."""
    clean = lambda c: columns.clean_columns({"columns": [c]})["columns"][0]                              # noqa: E731
    up, heavy = dict(columns.PROPOSED["trend"][0]), dict(columns.PROPOSED["movers"][3])
    assert columns.title(clean(dict(up, trend="down"))) == "Downtrend 1D"
    assert clean(dict(up, order="lowest"))["name"] == "Uptrend · 1D"
    at = lambda v: clean(dict(heavy, where=[dict(heavy["where"][0], v=[v])])).get("name")                  # noqa: E731
    assert at("3") == "Heavy volume" and at("1.5") != "Heavy volume"
    day = dict(columns.PROPOSED["levels"][0])
    assert clean(dict(day, pct="0.5", where=[]))["name"] == "Previous day" != clean(dict(day, level="week")).get("name")


def test_no_column_line_writes_a_sign_before_a_figure_nor_a_venue():
    """Product review, IMPORTANT 3 (« jamais ≥ devant un chiffre », « sources derrière un ⓘ »): the rules and the
    readings in words."""
    from openinterests.market import readings
    for words in readings.ANSWER_FACTS.values():
        assert not re.search(r"[≥≤<>]|Binance|Coinbase", words), words
    c = {"metric": "volume_spot", "window": "24h", "op": "at_least", "v": ["1M"]}
    assert columns.cond_text(c) == "Volume Spot $ 24h from $1M"
    assert columns.cond_text({"metric": "price_change", "op": "above", "v": ["0"]}) == "Price % above 0"
