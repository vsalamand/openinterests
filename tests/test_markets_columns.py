"""MARKETS IN COLUMNS (manual trade process mandate, revision 6, §0quinquies.1 to .5, lots 0 and 5): every market of
the capture read by one function; each column ranked by its metric and window, highest or lowest first; its filter and
its conditions all to hold; a market whose value is not read is undetermined — never shown, kept apart from a failure;
the product's default set; the user's columns kept on the server; each row its state."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D

import pytest

from openinterests.app import columns
from openinterests.app import ui
from tests import markets_table as tb
from tests.account_scene import mine
from tests.markets_table import alone

#: [open interest (contracts), mark, oracle, hourly funding, 24h notional volume]
CAP = {"t_ms": 1_793_000_000_000, "ctx": {
    "BTC": ["30000", "100000", "100000", "0.0000125", "3000000000"],
    "SUI": ["90000000", "3.4475", "3.45", "-0.000008", "400000000"],
    "WIF": ["95000000", "0.815", "0.815", "-0.000021", "73000000"],
    "JUP": ["50000000", "0.495", "0.495", "-0.000003", "20000000"],
    "xyz:GOLD": ["1000", "4000", "4000", "0.00001", "50000000"]},
    "prev_day": {"BTC": "98000", "SUI": "3.3", "WIF": "0.80"},
    "categories": {"xyz:GOLD": "commodities"}}
DAY_BEFORE = {"BTC": ["29000", "99000", "99000", "0.00001", "2500000000"],
              "SUI": ["86000000", "3.3", "3.3", "-0.00001", "400000000"],
              "WIF": ["90000000", "0.8", "0.8", "-0.00002", "40000000"]}
BASES = {"24h": DAY_BEFORE, "1h": {"SUI": ["89000000", "3.4", "3.4", "0", "1"]}}
#: THE HOURLY FACTS PASS (`strategies.markets_facts`, the Builder's judge): its values, in Markets' units
FACTS = {"t_ms": CAP["t_ms"] - 600_000, "markets": {
    "BTC": {"volume_change": {"24h": "20"}, "price_change": {"24h": "2.04"}, "rsi": {"4h": "61.25"}},
    "SUI": {"volume_change": {"24h": "0"}, "price_change": {"24h": "4.47"}, "spot_cvd": {"24h": "1200000"}},
    "WIF": {"volume_change": {"24h": "82.5"}, "price_change": {"24h": "1.875"}, "spot_cvd": {"24h": "-2100000"},
            "src": {"Binance": {"funding": {"": "0.00003"}}}},
    }}
#: THE OTHER SOURCES A COLUMN ASKED (§0quinquies.12): Binance's funding of two markets, per hour as Hyperliquid's
FACTS["markets"]["BTC"]["src"] = {"Binance": {"funding": {"": "0.0000125"}}}
SQUEEZE = {"metric": "volume_change", "order": "highest", "window": "24h", "name": "Squeeze watch",
           "filter": {"op": "at_least", "v": ["50"]},
           "where": [{"metric": "funding", "window": "%/yr", "op": "below", "v": ["0"]},
                     {"metric": "oi", "op": "below", "v": ["300M"]}]}


def text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


#: A PROFILE THAT KEPT THE FORMER DEFAULT SET AND NO FILTER: its « My columns » (metrics mandate §1.5) — a profile that
#: kept nothing opens on Levels with the initial filter (`tests/test_markets_views.py`)
#: « MY COLUMNS » RETIRED (M2, Vincent 2026-11-30): THE SAME SET KEPT AS THE USER'S OWN MOVERS (formerly Overview) — a
#: theme he changed, the columns' mechanics unchanged
def theme(cols, scope=None, view="movers") -> dict:
    """A profile whose theme `view` the user changed to `cols`, with its bar (none active by default)."""
    return {"view": view, "custom": {view: {"columns": [dict(c) for c in cols]}},
            "scope": scope or {"tf": "24h", "types": [], "where": []}}


MINE = theme(columns.DEFAULT)


def board(**k):
    """The board as rendered, its data and script aside."""
    k.setdefault("config", MINE)
    return columns.board(CAP, bases=BASES, extra=FACTS, **k).split('<script id="oidata"')[0]


def test_each_fact_is_its_definition_on_the_capture_or_the_facts_pass():
    t = columns.facts(CAP, BASES, FACTS)
    assert t["BTC"]["oi"] == D("30000") * D("100000")
    assert t["SUI"]["oi_change"]["24h"] == (D("90000000") / D("86000000") - 1) * 100
    assert t["SUI"]["oi_change"]["1h"] == (D("90000000") / D("89000000") - 1) * 100
    #: THE BUILDER'S VALUES, as the facts pass wrote them
    assert t["WIF"]["volume_change"]["24h"] == D("82.5") and t["BTC"]["rsi"]["4h"] == D("61.25")
    #: Funding in its display unit: the hourly rate × the unit's hours × 100
    assert columns.value(t["WIF"], "funding", "%/yr") == D("-0.000021") * 8760 * 100
    assert columns.value(t["WIF"], "funding", "%/8h") == D("-0.000021") * 8 * 100


def test_a_value_not_read_is_none_never_zero():
    t = columns.facts(CAP, BASES, FACTS)
    assert t["JUP"]["oi_change"]["24h"] is None and columns.value(t["JUP"], "volume_change", "24h") is None
    assert t["BTC"]["oi_change"]["4h"] is None                       # no capture 4 hours before
    assert t["SUI"]["volume_change"]["24h"] == 0                       # unchanged: 0, a value read
    #: A FACTS PASS OLDER THAN TWO HOURS IS NOT READ: never its values shown as now
    old = dict(FACTS, t_ms=CAP["t_ms"] - 3 * 3_600_000)
    assert columns.value(columns.facts(CAP, BASES, old)["WIF"], "volume_change", "24h") is None


def test_hyperliquid_s_asset_types_a_first_dex_market_unlisted_is_crypto():
    t = columns.facts(CAP)
    assert t["BTC"]["type"] == "Crypto" and t["xyz:GOLD"]["type"] == "Commodities"
    assert columns.category_of("km:XYZ", {}) is None                   # unlisted elsewhere: never guessed


def test_three_statuses_failed_apart_from_unknown():
    f = {"funding": D("-0.00001"), "volume_change": {"24h": None}, "oi": D("400000000"), "type": "Crypto"}
    spec = dict(SQUEEZE)
    #: one condition read and failed (open interest above $300M) decides, whatever is unread
    assert columns.status(f, spec) == "failed"
    #: none failed, the ranking value unread: undetermined, never in
    assert columns.status(dict(f, oi=D("1")), spec) == "unknown"
    assert columns.status(dict(f, oi=D("1"), volume_change={"24h": D("60")}), spec) == "in"


def test_the_squeeze_column_ranks_what_holds_everything():
    t = columns.facts(CAP, BASES, FACTS)
    rows, unknown = columns.ranked(t, SQUEEZE)
    #: WIF holds all three; SUI's volume did not move (0 < 50); BTC's and GOLD's funding is positive; JUP undetermined
    assert [c for c, _ in rows] == ["WIF"] and unknown == ["JUP"]


def test_the_comparisons_are_the_builder_s():
    assert columns.holds(D("5"), "above", ["4"]) and not columns.holds(D("4"), "above", ["4"])
    assert columns.holds(D("4"), "at_least", ["4"]) and columns.holds(D("4"), "at_most", ["4"])
    assert columns.holds(D("3"), "below", ["4"]) and columns.holds(D("4"), "between", ["4", "5"])
    assert columns.number("300M") == D("300000000") and columns.number("−2.5") == D("-2.5")
    assert columns.number("x") is None


def test_a_column_ranks_both_ways_by_its_window():
    t = columns.facts(CAP, BASES, FACTS)
    rows, _ = columns.ranked(t, {"metric": "funding", "order": "lowest", "window": "%/h"})
    assert [c for c, _ in rows] == ["WIF", "SUI", "JUP", "xyz:GOLD", "BTC"]
    #: THE WINDOW IS THE TIMEFRAME'S (global filters, D1): the scope's, for every column
    rows, unknown = columns.ranked(t, {"metric": "oi_change", "order": "highest", "window": "24h"}, scope={"tf": "1h"})
    assert [c for c, _ in rows] == ["SUI"] and "BTC" in unknown


def test_a_kept_set_of_figures_its_lists_named_by_their_figure_the_ranked_one_marked():
    for i, spec in enumerate(columns.DEFAULT):
        page = board(config=alone(spec))
        assert [n for _i, n, _c in tb.lists(page)] == [columns.FIGURES[spec["metric"]]]
    #: ITS OWN COLUMN, after the change, when none of the table's holds the figure; the figure sorted says its order
    assert tb.heads(board(config=alone(columns.DEFAULT[1]))) == [
        "Market", "Price", "Change", "Volume %", "Top traders", "Retail", "", "Volume", "Open interest", "OI %", "Funding APR"]
    page = board(config=alone(columns.DEFAULT[3]))
    assert "Volume %" not in tb.heads(page) and re.findall(r"aria-sort=(\w+)", page) == ["ascending"]
    assert 'class="m-fd sorted"' in page


def test_a_list_by_open_interest_holds_every_market_its_type_keeps_its_own():
    page = board(config=alone(columns.DEFAULT[0]))
    assert tb.coins(page) == ["BTC", "SUI", "WIF", "JUP", "xyz:GOLD"] and tb.lists(page) == [(0, "Open interest", 5)]
    gold = board(config=alone({"metric": "oi", "order": "highest", "type": "Commodities"}))
    assert tb.coins(gold) == ["xyz:GOLD"] and tb.conditions(gold) == ["Commodities"]


def test_figures_as_the_market_shows_them_no_space_before_percent():
    page = board(config=alone(columns.DEFAULT[3]))
    assert tb.cell(page, "WIF", "m-fd") == ("−18.4%", "") and not re.search(r"\d %", tb.words(tb.drawn(page)))
    #: SIGNED, NEVER AN ARROW (Vincent, 2026-11-14: « les variations signées partout (« −3.2% », « +3.2% »), plutôt que les flèches »)
    page = board(config=alone(columns.DEFAULT[1]))
    assert tb.cell(page, "WIF", "m-ex") == ("+82.5%", "") and tb.cell(page, "WIF", "m-vo") == ("$73.0M", "")
    #: NOT READ, « N/A »; NOTHING WHERE A MARKET HAS NO SPOT
    assert tb.cell(board(config=alone(columns.DEFAULT[0])), "JUP", "m-oc") == ("N/A", "")


def test_a_named_list_says_its_name_its_figure_and_every_condition():
    page = board(config=alone(SQUEEZE))
    assert tb.lists(page) == [(0, "Squeeze watch", 1)] and tb.coins(page) == ["WIF"]
    assert "Volume %" in tb.heads(page)
    #: THE FILTER ON ITS OWN FIGURE AMONG THEM, funding per year as every figure of the page
    assert tb.conditions(page) == ["Volume % above 50%", "Funding APR below 0%", "OI below $300M"]


def test_a_reading_given_a_level_keeps_it_and_its_conditions_and_is_no_longer_the_reading():
    """FRAMING 93, LOT 2C: a list given a level keeps its conditions and is no longer the reading. ITS NAME (framing 107):
    « Heavy volume » stays while its volume is as heavy; « Previous day » on another figure stays while it is that day's."""
    reading = columns.clean_columns({"columns": [columns._rc("Heavy volume")]})["columns"][0]
    oi = {"metric": "oi", "op": "at_least", "v": ["20M"]}
    for name in ("Previous day", "Heavy volume", "Near the day, heavy"):
        col = columns.clean_columns({"columns": [dict(reading, level="day", pct="0.5", name=name,
                                                      where=reading["where"] + [oi])]})["columns"][0]
        assert "reading" not in col and col["metric"] == "volume_x" and (col["level"], col["pct"]) == ("day", "0.5")
        assert col["where"] == reading["where"] + [oi] and col.get("name") == name
    #: NO LONGER HEAVY, NO LONGER THAT DAY: the product's name gives way
    light = [dict(reading["where"][0], v=["1"])]
    for name, level in (("Heavy volume", "day"), ("Previous day", "week")):
        col = columns.clean_columns({"columns": [dict(reading, level=level, pct="1", name=name, where=light)]})["columns"][0]
        assert col.get("name") != name


def test_fifty_rows_at_most_then_show_more():
    ctx = {f"C{i:03d}": [str(100 + i), "1", "1", "0.00001", "1000"] for i in range(60)}
    page = columns.board({"t_ms": 1, "ctx": ctx}, config=alone(columns.DEFAULT[0]))
    assert len(tb.coins(page)) == 50 and tb.lists(page) == [(0, "Open interest", 60)]
    assert '<button type="button" class="mmore" data-g="more">Show 10 more</button>' in page


def test_each_row_its_state_as_a_tag_its_trade_page_and_its_live_price():
    page = board(config=alone(columns.DEFAULT[0]), states={"SUI": "Limit", "WIF": "Short"}, hrefs={"SUI": "/trade/7-sui"})
    sui = tb.row(page, "SUI")
    assert '<a class="lk" href="/trade/7-sui">' in sui and '<span class="pill side">Limit</span>' in sui
    assert '<td class="m-px" data-px>$3.4475</td>' in sui
    assert '<span class="pill side short">Short</span>' in tb.row(page, "WIF")
    #: every other row opens its asset's page, its list the one it came from
    assert '<a class="lk" href="/asset/btc/?from=0">' in tb.row(page, "BTC")
    #: from « All », a view of the lists, none
    assert '<a class="lk" href="/asset/btc/">' in tb.row(board(), "BTC")


def test_the_page_carries_its_facts_and_configuration_for_its_script():
    page = columns.board(CAP, bases=BASES, extra=FACTS, states={"SUI": "Limit"})
    doc = json.loads(re.search(r'<script id="oidata" type="application/json">(.*?)</script>', page).group(1))
    #: no scope set: none written (global filters, lot L1), the page as validated before
    assert doc["config"] == columns.default() and doc["states"] == {"SUI": "Limit"}
    wif = doc["facts"]["WIF"]
    assert wif["v"]["volume_change|24h"] == pytest.approx(82.5) and wif["t"]["volume_change|24h"] == "+82.5%"
    assert wif["px"] == "$0.81500" and doc["facts"]["JUP"]["v"]["oi_change|24h"] is None


def test_nothing_captured_a_placeholder_and_no_row():
    page = columns.board(None)
    assert tb.coins(page) == [] and 'class="wait"' in tb.drawn(page) and "Data delayed" not in tb.drawn(page)
    #: UNKNOWN IS NEVER FLAT: no list counts « 0 »
    assert [c for _i, _n, c in tb.lists(page)] == [None] * 5


# -- the configuration, kept on the server ---------------------------------------------------------------------------

def test_a_configuration_is_cleaned_and_any_column_keeps_its_name():
    got = columns.clean({"columns": [dict(SQUEEZE), {"metric": "oi_change", "name": "Mine", "window": "2d"}],
                         "phone": 1})
    assert got["columns"][0]["name"] == "Squeeze watch" and got["columns"][0]["where"][1] == {
        "op": "below", "v": ["300M"], "metric": "oi"}
    #: ANY COLUMN NAMED (Vincent's test, 2026-11-03), combined or not
    assert got["columns"][1]["name"] == "Mine" and got["columns"][1]["window"] == "24h" and got["phone"] == 1


@pytest.mark.parametrize("bad", [{"columns": []}, {"columns": [{"metric": "macd"}]},
                                 {"columns": [{"metric": "oi", "filter": {"op": "near", "v": ["1"]}}]},
                                 {"columns": [{"metric": "oi", "filter": {"op": "above", "v": ["a lot"]}}]},
                                 {"columns": [{"metric": "oi"}] * 9}])
def test_anything_else_is_refused(bad):
    with pytest.raises(ValueError):
        columns.clean(bad)


def test_kept_in_the_profile_and_read_back_the_default_without(tmp_path):
    assert columns.load(tmp_path) == columns.default()
    columns.save(tmp_path, {"view": "movers", "custom": {"movers": {"columns": [SQUEEZE]}}}, at_ms=5)
    doc = json.loads((mine(tmp_path) / "profile.json").read_text())
    assert doc["markets"]["views_set_at_ms"] == 5
    assert columns.view_columns(columns.load(tmp_path))[0]["name"] == "Squeeze watch"
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"markets": {"views": "?"}}))
    assert columns.load(tmp_path) == columns.default()


def test_the_desk_keeps_the_columns_and_refuses_a_bad_one(tmp_path):
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": tmp_path})()
    desk.clock = lambda: 7
    assert desk.set_columns({"view": "trend", "custom": {"trend": {"columns": [SQUEEZE]}}})[0] == 200
    assert columns.view_columns(columns.load(tmp_path))[0]["metric"] == "volume_change"
    code, out = desk.set_columns({"view": "trend", "custom": {"trend": {"columns": [
        {"metric": "oi", "where": [{"metric": "oi", "op": "x", "v": ["1"]}]}]}}, "views_v": columns.load(tmp_path)["views_v"]})
    assert code == 400 and out["ok"] is False


def test_market_states_say_a_position_or_a_limit_never_a_preparation():
    """Vincent, 2026-11-03: « pourquoi c'est marqué Manual […] il n'y a aucune raison » — a preparation is not tagged;
    a position, a limit resting say what the market holds."""
    long_ = {"instrument": "SUI", "status": "open", "direction": "long", "approval": {"number": 7},
             "execution": {"state": "entered"}}
    words, _hrefs = ui.market_states([long_], held={"BTC": {"size": D("-0.5")}})
    assert words["BTC"] == "Short" and "WIF" not in words and "Manual" not in words.values()
    #: « ORDER » ONCE THE ORDER RESTS, never at Approve (§0septies.4): `limit_order` is the entry's kind only
    plan = {"instrument": "ENA", "status": "active", "direction": "long", "approval": {"number": 8},
            "execution": {"state": "not entered"}, "limit_order": {"kind": "limit", "price": "0.6"}}
    assert "ENA" not in ui.market_states([plan])[0]
    assert ui.market_states([dict(plan, prepared_state="resting")])[0]["ENA"] == "On the book"


def test_markets_is_one_wide_table_without_a_plan_a_scan_or_watching():
    files = ui.pages([], capture=CAP, now_ms=CAP["t_ms"], held={}, bases=BASES, extra=FACTS)
    home = files["markets/index.html"]
    assert '<div class="page wide">' in home and tb.drawn(home).count('<table class="mt ') == 1
    for gone in ("Last scan", "Next scan", "Watching", "RR "):
        assert gone not in home
    assert "screener.html" not in files and "index.html" not in files      # Markets at /markets/ (2026-11-18)


def test_the_capture_reads_hyperliquid_s_categories_and_none_unread():
    from openinterests.market import capture
    assert capture.categories(lambda body: [["xyz:GOLD", "commodities"], ["bad"]]) == {"xyz:GOLD": "commodities"}
    def down(body):
        raise OSError("down")
    assert capture.categories(down) == {}


def test_the_facts_pass_s_metrics_their_unit_their_tone():
    rsi = board(config=alone({"metric": "rsi", "order": "highest", "window": "4h"}, scope={"tf": "4h", "types": [], "where": []}))
    assert "RSI 4h" in tb.heads(rsi) and tb.cell(rsi, "BTC", "m-ex") == ("61.2", "") and tb.lists(rsi)[0][2] == 1
    cvd = board(config=alone({"metric": "spot_cvd", "order": "highest", "window": "24h"}))
    assert tb.cell(cvd, "SUI", "m-ex") == ("+$1.2M", "pos") and tb.cell(cvd, "WIF", "m-ex") == ("−$2.1M", "neg")
    assert tb.lists(cvd)[0][2] == 2



def test_a_list_s_source_is_kept_and_its_values_are_that_source_s():
    """§0quinquies.12: a source that gives the metric is chosen and kept; its values are the facts pass's read of it; a
    source that does not give the metric is refused."""
    spec = columns.clean({"columns": [{"metric": "funding", "source": "Binance", "window": "%/yr"}], "phone": 0})
    assert spec["columns"][0]["source"] == "Binance"
    assert "source" not in columns.clean({"columns": [{"metric": "funding", "source": "Hyperliquid"}]})["columns"][0]
    with pytest.raises(ValueError):
        columns.clean({"columns": [{"metric": "rsi", "source": "Coinbase"}]})
    t = columns.facts(CAP, BASES, FACTS)
    assert columns.value(t["WIF"], "funding", "%/yr", "Binance") == D("0.00003") * 8760 * 100
    assert columns.value(t["SUI"], "funding", "%/yr", "Binance") is None             # not read there: absent
    page = board(config=alone(dict(spec["columns"][0], order="highest")))
    assert tb.coins(page) == ["WIF", "BTC"] and tb.cell(page, "WIF", "m-fd") == ("26.3%", "")
