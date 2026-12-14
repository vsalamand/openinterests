"""MARKETS' LEVELS THEME (framing 93-markets-levels, lot 2b; mock-ups v24 of bmad/design-direction-home-swing, Vincent
2026-12-14: « Go, c'est bon, tu peux lancer le dev »): a market within its share of the Daily ATR of one of its period's
highs and lows, from $20M of open interest, the largest open interest move first, whatever its sign."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.app import columns, markets_filters

#: 2026-12-14 12:00 UTC: Q4 2026
T = 1_765_713_600_000 + 365 * 86_400_000 - 86_400_000 + 12 * 3_600_000


def market(mark, high, low, *, atr="10", oi="50000000", move="5", quarter=None):
    f = {"mark": D(mark), "oi": D(oi), "atr": {"1D": D(atr)}, "oi_change": {"24h": D(move)},
         "price_change": {"24h": D("-1.2")}, "volume_usd": {"24h": D("10000000")},
         "period_high": {"day": D(high), **({"quarter": D(quarter[0])} if quarter else {})},
         "period_low": {"day": D(low), **({"quarter": D(quarter[1])} if quarter else {})}, "type": "Crypto"}
    words = columns.period_words(T)
    f["lvl"] = {g: columns.near_level(f, g, words) for g in columns.LEVEL_GROUPS}
    return f


DAY = columns.PROPOSED["levels"][0]


def test_markets_opens_on_levels_its_four_periods_then_movers():
    assert [v for v, _ in columns.VIEWS] == ["levels", "movers", "trend", "positioning", "flows"]
    assert columns.default()["view"] == "levels"
    assert [c["name"] for c in columns.PROPOSED["levels"]] == ["Previous day", "Previous week", "Previous month",
                                                               "Quarter · Year"]
    assert [c["atr"] for c in columns.PROPOSED["levels"]] == ["0.25", "0.5", "0.5", "0.5"]


def test_a_profile_that_kept_overview_opens_movers_with_its_columns():
    mine = [dict(columns.PROPOSED["movers"][0], name="Mine")]
    got = columns.clean_views({"view": "overview", "custom": {"overview": {"columns": mine}}})
    assert got["view"] == "movers" and got["custom"]["movers"]["columns"][0]["name"] == "Mine"


def test_within_a_quarter_atr_of_yesterday_in_a_third_out():
    near = market("102", "100", "80")     # 2 from the high, ATR 10: 0.2 ATR
    far = market("103", "100", "80")      # 0.3 ATR
    assert columns.status(near, DAY) == "in"
    assert columns.status(far, DAY) == "failed"


def test_under_20m_of_open_interest_never_in():
    assert columns.status(market("102", "100", "80", oi="19000000"), DAY) == "failed"


def test_an_unread_level_or_atr_is_unknown_never_far():
    f = market("102", "100", "80")
    f["lvl"]["day"] = None
    assert columns.status(f, DAY) == "unknown"
    assert columns.near_level({"mark": D(1), "atr": {}}, "day", {}) is None


def test_the_largest_move_first_whatever_its_sign():
    table = {"A": market("101", "100", "80", move="8.5"), "B": market("99", "100", "80", move="-33.5"),
             "C": market("100.5", "100", "80", move="1")}
    rows, _ = columns.ranked(table, DAY, scope={"tf": "24h"})
    assert [c for c, _ in rows] == ["B", "A", "C"]
    rows, _ = columns.ranked(table, dict(DAY, order="smallest"), scope={"tf": "24h"})
    assert [c for c, _ in rows] == ["C", "A", "B"]


def test_the_row_says_the_level_its_distance_and_the_move_under_it():
    f = market("98.2", "100", "80", move="-20.4")
    html = columns.row("BTC", f, spec=columns.effective(DAY, {"tf": "24h"}), href="/asset/btc/")
    assert '<span class="nw">1.8% under</span> <span class="sd">High</span>' in html
    assert '<div class="sub lvo neg">OI −20.4%</div>' in html
    assert '<span class="pmv neg">−1.2%</span>' in html


def test_a_period_the_pass_could_not_read_leaves_its_group_unknown():
    """Review of 5e3cd4fc: this quarter's high near, last quarter's far, this year's not read (its last candle late, a
    split inside it) — the group unknown, never « far » on the levels read; a period before the market's listing has
    no level and the others judge."""
    f = market("150", "100", "80", quarter=("152", "60"))
    words = columns.period_words(T)
    assert columns.near_level(f, "qy", words, ("year",)) is None
    assert columns.near_level(f, "qy", words, ())["l"] == "Q4 High"
    assert columns.near_level(f, "day", words, ("year",))["l"] == "High"


def test_levels_read_only_on_the_day_the_pass_counted_them():
    """Review of 5e3cd4fc: at 00:10 UTC the capture is a new day, the pass of 23:20 counted « previous day » from the
    one before — not read until the pass of 00:20, never the wrong day's high."""
    from tests import home_scene as S
    cap, bases, extra = S.real()
    near = lambda doc: sum(1 for f in columns.facts(cap, bases=bases, extra=doc, now_ms=cap["t_ms"] + 60_000).values()
                           if (f.get("lvl") or {}).get("day"))
    assert near(extra) > 10
    import copy
    late = copy.deepcopy(extra)
    for got in late["markets"].values():
        if "period_of" in got:
            got["period_of"] = {"": str(int(got["period_of"][""]) - 86_400_000)}
    assert near(late) == 0


def test_a_level_the_quarter_and_the_year_share_is_named_by_the_year():
    """Product review of 7c42d97a: xyz:EUR's Q4 low is its 2026 low — « 2026 Low », as the mock-ups said."""
    f = market("1.0880", "2", "1", quarter=("2", "1.0888"))
    f["period_low"].update(year=D("1.0888"), year_prev=D("0.9"), quarter_prev=D("0.95"))
    f["period_high"].update(year=D("2"), year_prev=D("2"), quarter_prev=D("2"))
    f["atr"] = {"1D": D("0.01")}
    assert columns.near_level(f, "qy", columns.period_words(T))["l"] == "2026 Low"


def test_quarter_and_year_name_their_period():
    f = market("150", "100", "80", quarter=("152", "60"))
    got = columns.near_level(f, "qy", columns.period_words(T))
    assert got["l"] == "Q4 High" and got["n"] == "1.3% under"


def test_the_column_says_its_measure_and_period_its_editor_lit_its_order():
    html = columns.column({"A": market("101", "100", "80")}, DAY, states={}, hrefs={}, scope={"tf": "4h"})
    assert '<div class="cdsc">Open interest % · 4h</div>' in html
    assert 'class="cbtn on" data-act="edit" aria-label="Edit column"' in html and 'aria-label="Largest move first"' in html


def test_the_asset_type_chip_says_all_markets():
    assert markets_filters.type_word([]) == "All markets"
    assert 'return !t.length?"All markets"' in markets_filters.SCRIPT


def test_a_level_share_kept_and_a_wrong_one_refused():
    got = columns.clean_columns({"columns": [dict(DAY, atr="0.4")]})["columns"][0]
    assert got["level"] == "day" and got["atr"] == "0.4" and got["order"] == "largest"
    #: A COMMA TYPED ON A FRENCH PHONE (review of 5e3cd4fc): one share for the server and the script, never 3 ATRs
    assert columns.clean_columns({"columns": [dict(DAY, atr="0,3")]})["columns"][0]["atr"] == "0.3"
    assert 'la=ca?ca.value.trim().replace(",","."):""' in columns.SCRIPT
    try:
        columns.clean_columns({"columns": [dict(DAY, atr="-1")]})
    except ValueError:
        return
    raise AssertionError("a negative share was kept")


def test_the_home_keeps_the_four_tiles_without_the_chart():
    from openinterests.app import home_page
    html = home_page.oi_block({"usd": {"Total": [1e10], "Crypto": [8e9], "TradFi": [2e9], "BTC": [4e9]}})
    assert 'id="hoic"' in html and "hoichart" not in html and 'data-menu="oi"' not in html and "hoid" not in html


def test_the_home_snapshot_opens_on_levels_its_card_says_the_level_and_the_move():
    from openinterests.app import home_page
    table = {"BTC": market("98.2", "100", "80", move="-20.4")}
    html = home_page.cards(table, columns.default(), cats=True)
    assert html.index('data-view="levels"') < html.index('data-view="movers"') < html.index('data-view="trend"')
    assert '<span class="nw">1.8% under</span> <span class="sd">High</span>' in html
    assert '<em class="lvo neg">OI −20.4%</em>' in html
