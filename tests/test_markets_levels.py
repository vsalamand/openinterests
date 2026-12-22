"""MARKETS' LEVELS THEME (framing 93-markets-levels, lot 2b; mock-ups v24 of bmad/design-direction-home-swing, Vincent
2026-12-14: « Go, c'est bon, tu peux lancer le dev »): a market within 1 % of one of its period's highs and lows (Vincent,
2026-12-14, validation-2c-5/DECISION-2C.md: « on passe à 1% », « oui »), from $20M of open interest, the largest open
interest move first, whatever its sign."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.app import columns, markets_filters
from tests import markets_table as tb

#: 2026-12-14 12:00 UTC: Q4 2026
T = 1_765_713_600_000 + 365 * 86_400_000 - 86_400_000 + 12 * 3_600_000


def market(mark, high, low, *, atr="10", oi="50000000", move="5", quarter=None, week=None):
    f = {"mark": D(mark), "oi": D(oi), "atr": {"1D": D(atr)} if atr else {}, "oi_change": {"24h": D(move)},
         "price_change": {"24h": D("-1.2")}, "volume_usd": {"24h": D("10000000")},
         "period_high": {"day": D(high), **({"quarter": D(quarter[0])} if quarter else {}),
                         **({"week": D(week[0])} if week else {})},
         "period_low": {"day": D(low), **({"quarter": D(quarter[1])} if quarter else {}),
                        **({"week": D(week[1])} if week else {})}, "type": "Crypto"}
    words = columns.period_words(T)
    f["lvl"] = {g: columns.near_level(f, g, words) for g in columns.LEVEL_GROUPS}
    return f


DAY = columns.PROPOSED["levels"][0]


def test_markets_opens_on_levels_its_four_periods_then_movers():
    assert [v for v, _ in columns.VIEWS] == ["levels", "movers", "trend", "positioning", "flows"]
    assert columns.default()["view"] == "levels"
    assert [c["name"] for c in columns.PROPOSED["levels"]] == ["Previous day", "Previous week", "Previous month",
                                                               "Quarter · Year"]
    #: EVERY COLUMN WITHIN 1 % (Vincent, 2026-12-14: « on passe à 1% »), the day's included; no share of the ATR left
    assert [c["pct"] for c in columns.PROPOSED["levels"]] == ["1"] * 4
    assert not any("atr" in c for c in columns.PROPOSED["levels"])
    assert [columns.rule_text(c) for c in columns.PROPOSED["levels"]][0].startswith("Previous day within 1%")


def test_a_profile_that_kept_overview_opens_movers_with_its_columns():
    mine = [dict(columns.PROPOSED["movers"][0], name="Mine")]
    got = columns.clean_views({"view": "overview", "custom": {"overview": {"columns": mine}}})
    assert got["view"] == "movers" and got["custom"]["movers"]["columns"][0]["name"] == "Mine"


def test_within_one_percent_of_the_week_s_low_in_beyond_out_whatever_its_atr():
    """Vincent's question on Mainnet (2026-12-14): xyz:NVDA first in Previous week at « 3.3% over Low », within half its
    ATR 1D (7.4 % of its price) — « on passe à 1% »: 0.9 % from the week's low is in, 1.1 % is not, whatever the ATR."""
    week = columns.PROPOSED["levels"][1]
    near = market("100.9", "200", "50", atr="0.01", week=("120", "100"))     # 0.9 % over the low, a tiny ATR
    far = market("101.1", "200", "50", atr="50", week=("120", "100"))        # 1.1 %, a huge ATR
    nvda = market("126.11", "200", "50", atr="9.40", week=("140", "122.04"))  # 3.3 % over, ½ ATR 1D would keep it
    assert columns.near_level(near, "week", {})["n"] == "0.9% over"
    assert columns.status(near, week) == "in"
    assert columns.status(far, week) == "failed" and columns.status(nvda, week) == "failed"
    assert columns.near_level(nvda, "week", {})["n"] == "3.3% over"


def test_within_one_percent_of_yesterday_s_high_in_two_out():
    near = market("101", "100", "80")     # 1.0 % over the high
    far = market("102", "100", "80")      # 2.0 %
    assert columns.status(near, DAY) == "in"
    assert columns.status(far, DAY) == "failed"


def test_under_20m_of_open_interest_never_in():
    assert columns.status(market("101", "100", "80", oi="19000000"), DAY) == "failed"


def test_an_unread_level_is_unknown_never_far_an_unread_atr_never_matters():
    f = market("101", "100", "80")
    f["lvl"]["day"] = None
    assert columns.status(f, DAY) == "unknown"
    assert columns.near_level({"mark": D(1)}, "day", {}) is None
    #: THE PERCENT NEEDS ONLY THE PRICE AND THE LEVEL: a market whose ATR is not read is judged as any
    assert columns.status(market("100.5", "100", "80", atr=None), DAY) == "in"


def test_the_largest_move_first_whatever_its_sign():
    table = {"A": market("101", "100", "80", move="8.5"), "B": market("99", "100", "80", move="-33.5"),
             "C": market("100.5", "100", "80", move="1")}
    rows, _ = columns.ranked(table, DAY, scope={"tf": "24h"})
    assert [c for c, _ in rows] == ["B", "A", "C"]
    rows, _ = columns.ranked(table, dict(DAY, order="smallest"), scope={"tf": "24h"})
    assert [c for c, _ in rows] == ["C", "A", "B"]


def test_the_row_says_the_level_and_its_distance_the_price_placed_in_its_period():
    f = market("98.2", "100", "80", move="-20.4")
    assert tb.words(columns.level_words(f["lvl"]["day"], "day", "All")) == "1.8% under Prev day High"
    #: UNDER ITS OWN LIST THE PERIOD IS SAID BY THE LIST; a quarter's or a year's, by the level itself
    assert tb.words(columns.level_words(f["lvl"]["day"], "day", "Prev day")) == "1.8% under High"
    assert tb.words(columns.level_words({"x": 0, "n": "0.0% over", "l": "Q4 High"}, "qy", "All")) == "At Q4 High"
    #: THE DRAWING: from 24 % at the low to 76 % at the high, the price between them, past them beyond (framing 107)
    place = lambda mark: float(columns.near_level(market(mark, "100", "80"), "day", {})["p"])
    assert abs(place("100") - .76) < .001 and abs(place("80") - .24) < .001 and abs(place("90") - .5) < .001
    assert .76 < place("100.5") < place("101") <= 1 and 0 <= place("79.2") < place("79.6") < .24
    #: FURTHER THAN 1 % OUT, the words alone say it
    assert columns.near_level(market("104", "100", "80"), "day", {})["p"] is None
    #: A BOUND NOT READ, NO DRAWING: never a place guessed
    one = market("98.2", "100", "80")
    one["period_low"] = {}
    got = columns.near_level(one, "day", {})
    assert got is None or (got.get("p") is None and columns.range_drawing(got) == "")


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


def test_the_asset_type_chip_says_all_markets():
    assert markets_filters.type_word([]) == "All markets"


def test_a_level_percent_kept_from_a_tenth_to_ten_a_former_atr_share_read_as_one_percent():
    clean = lambda **k: columns.clean_columns({"columns": [dict({x: y for x, y in DAY.items() if x != "pct"}, **k)]})[
        "columns"][0]
    got = clean(pct="0.5")
    assert got["level"] == "day" and got["pct"] == "0.5" and got["order"] == "largest"
    assert clean(pct="0.1")["pct"] == "0.1" and clean(pct="10")["pct"] == "10" and clean()["pct"] == "1"
    #: A COMMA TYPED ON A FRENCH PHONE (review of 5e3cd4fc): one value for the server and the script
    assert clean(pct="0,3")["pct"] == "0.3"
    #: A « % » TYPED IS NOT KEPT (review of 817a2ece: « within 1.5%% », and « 1% » no longer the theme's own column)
    assert clean(pct="1.5%")["pct"] == "1.5" and clean(pct="1 %")["pct"] == "1"
    #: A COLUMN SAVED WITH THE FORMER SHARE OF THE ATR: read as 1 %, the share dropped, never refused
    old = clean(atr="0.25")
    assert old["pct"] == "1" and "atr" not in old
    for wrong in ("-1", "0", "0.05", "11", "abc"):
        try:
            clean(pct=wrong)
        except ValueError:
            continue
        raise AssertionError(f"a percent {wrong!r} was kept")


def test_the_home_keeps_the_four_tiles_without_the_chart():
    from openinterests.app import home_page
    html = home_page.oi_block({"usd": {"Total": [1e10], "Crypto": [8e9], "TradFi": [2e9], "BTC": [4e9]}})
    assert 'id="hoic"' in html and "hoichart" not in html and 'data-menu="oi"' not in html and "hoid" not in html


def test_the_home_snapshot_opens_on_levels_its_card_says_the_level_and_the_move():
    from openinterests.app import home_page
    #: THE HOME'S CARD BY THE COLUMN'S OWN RULE, WITHIN 1 %: 0.8 % under the high in, 1.8 % out
    table = {"BTC": market("99.2", "100", "80", move="-20.4"), "ETH": market("98.2", "100", "80", move="-30")}
    html = home_page.cards(table, columns.default(), cats=True)
    assert html.index('data-view="levels"') < html.index('data-view="movers"') < html.index('data-view="trend"')
    assert '<span class="nw">0.8% under</span> <span class="sd">High</span>' in html and "1.8% under" not in html
    assert '<em class="lvo neg">OI −20.4%</em>' in html
