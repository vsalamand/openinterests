"""DATA, ONE ROW PER TRADER QUESTION (framing 61, §2 and « Règles de lecture tranchées après recherche »; direction
ratified by Vincent on 2026-11-13: « interprétations repliées, valeurs dans le détail »): each question's interpretation
is a pure function of a market's facts and a period (`readings`), read by Data today and by Markets and the ideas
tomorrow. Each rule at its thresholds; the six contrasted cases of the framing on their kept facts (2026-11-13 ~08:50
UTC, `facts.json` and the public mids of the review folder) — their trend inputs (each unit's close, +DI, −DI, ATR 14,
EMA 20 and 50 · 4H) re-derived by the facts pass's own `trend_of` from Hyperliquid's public candles cut at each market's
instant, its ADX equal to the kept one to the last digit; « Not available » for every field missing."""
from __future__ import annotations

import itertools
import re
from decimal import Decimal as D

import pytest

from openinterests.app import asset_page
from openinterests.market import readings as rd

#: THE SIX CONTRASTED CASES (framing 61, §2), the fields the rules read, as kept on 2026-11-13 (truncated to 6 digits)
CASES = {
    "XMR": {"mark": "535.865", "levels": {"EMA 20 · 1D": "590.680840", "EMA 50 · 1D": "571.644719", "SMA 200 · 1D": "438.7389"}, "adx": {"1h": "34.770895", "4h": "42.038542", "1D": "27.124364", "1W": "44.455508"}, "rsi": {"1h": "46.500819", "4h": "33.606877", "1D": "39.359181", "1W": "71.489481"}, "volume_x": {"24h": "2.061"}, "cvd_perps_pct": {"24h": "-2.659128"}, "price_change": {"24h": "-3.224052"}, "volatility_x": {"90d": "1.097168"}},  # noqa: E501
    "ZEC": {"mark": "966.255", "levels": {"EMA 20 · 1D": "1174.142526", "EMA 50 · 1D": "1190.938307", "SMA 200 · 1D": "788.90125"}, "adx": {"1h": "20.329386", "4h": "58.464844", "1D": "15.787144", "1W": "37.650705"}, "rsi": {"1h": "48.570867", "4h": "25.413167", "1D": "33.400887", "1W": "60.904785"}, "volume_x": {"24h": "1.323"}, "spot_cvd_pct": {"24h": "2.000269"}, "volume_spot": {"24h": "239995916.946790"}, "cvd_perps_pct": {"24h": "-0.617164"}, "price_change": {"24h": "-4.081446"}, "volatility_x": {"90d": "1.440849"}},  # noqa: E501
    "xyz:SOXL": {"mark": "65.3925", "levels": {"EMA 20 · 1D": "70.519431", "EMA 50 · 1D": "92.900110"}, "adx": {"1h": "13.930788", "4h": "23.707580", "1D": "37.243769"}, "rsi": {"1h": "51.250610", "4h": "57.786138", "1D": "44.270998"}, "volume_x": {"24h": "0.921"}, "price_change": {"24h": "3.256872"}},  # noqa: E501
    "xyz:HOOD": {"mark": "80.081", "levels": {"EMA 20 · 1D": "86.303005", "EMA 50 · 1D": "94.788941", "SMA 200 · 1D": "97.643705"}, "adx": {"1h": "32.558857", "4h": "17.199560", "1D": "37.967603"}, "rsi": {"1h": "39.829341", "4h": "39.313629", "1D": "39.098781"}, "volume_x": {"24h": "0.810"}, "price_change": {"24h": "-3.497835"}, "volatility_x": {"90d": "1.128620"}},  # noqa: E501
    "IMX": {"mark": "0.10977", "levels": {"EMA 20 · 1D": "0.126666", "EMA 50 · 1D": "0.138118", "SMA 200 · 1D": "0.141671"}, "adx": {"1h": "43.719665", "4h": "26.680508", "1D": "38.423482", "1W": "16.384365"}, "rsi": {"1h": "36.309546", "4h": "37.349261", "1D": "31.867511", "1W": "41.485945"}, "volume_x": {"24h": "21.448"}, "spot_cvd_pct": {"24h": "5.729190"}, "volume_spot": {"24h": "4036896.318934"}, "cvd_perps_pct": {"24h": "-2.069342"}, "price_change": {"24h": "-3.737012"}, "volatility_x": {"90d": "1.134515"}},  # noqa: E501
    "xyz:OURA": {"mark": "48.4245", "levels": {"EMA 20 · 1D": "48.492634", "EMA 50 · 1D": "48.818296"}, "adx": {"1h": "43.603020", "4h": "33.750311", "1D": "35.455267"}, "rsi": {"1h": "69.357681", "4h": "48.485652", "1D": "48.945514"}, "volume_x": {"24h": "286.319"}, "price_change": {"24h": "0.401234"}},  # noqa: E501
}
#: THEIR TREND INPUTS, RE-DERIVED (`markets_facts.trend_of` on Hyperliquid's candles closed by each market's instant)
TREND = {"XMR": {"close": {"1D": "547.46", "4h": "528.17"}, "di_plus": {"1D": "16.9092", "4h": "8.53017"}, "di_minus": {"1D": "25.6751", "4h": "41.4879"}, "atr": {"1D": "33.3784", "4h": "16.7532"}, "levels4h": {"EMA 20 · 4H": "559.523", "EMA 50 · 4H": "580.087"}}, "ZEC": {"close": {"1D": "957.04", "4h": "938.78"}, "di_plus": {"1D": "13.6420", "4h": "4.05482"}, "di_minus": {"1D": "25.3622", "4h": "33.6932"}, "atr": {"1D": "119.789", "4h": "47.3436"}, "levels4h": {"EMA 20 · 4H": "1017.19", "EMA 50 · 4H": "1113.06"}}, "xyz:SOXL": {"close": {"1D": "67.837", "4h": "64.469"}, "di_plus": {"1D": "20.2525", "4h": "23.4141"}, "di_minus": {"1D": "30.4357", "4h": "15.8751"}, "atr": {"1D": "11.3190", "4h": "4.29305"}, "levels4h": {"EMA 20 · 4H": "61.5696", "EMA 50 · 4H": "60.2262"}}, "xyz:HOOD": {"close": {"1D": "82.109", "4h": "79.611"}, "di_plus": {"1D": "15.0989", "4h": "16.6410"}, "di_minus": {"1D": "24.2071", "4h": "30.3494"}, "atr": {"1D": "4.64545", "4h": "1.81247"}, "levels4h": {"EMA 20 · 4H": "82.1975", "EMA 50 · 4H": "82.7308"}}, "IMX": {"close": {"1D": "0.11541", "4h": "0.11097"}, "di_plus": {"1D": "10.0235", "4h": "43.7783"}, "di_minus": {"1D": "31.0633", "4h": "11.7225"}, "atr": {"1D": "0.00910211", "4h": "0.00573524"}, "levels4h": {"EMA 20 · 4H": "0.115437", "EMA 50 · 4H": "0.118376"}}, "xyz:OURA": {"close": {"1D": "48.559", "4h": "48.478"}, "di_plus": {"1D": "15.8007", "4h": "66.7895"}, "di_minus": {"1D": "11.1923", "4h": "9.36829"}, "atr": {"1D": "0.821101", "4h": "0.277119"}, "levels4h": {"EMA 20 · 4H": "48.5324", "EMA 50 · 4H": "48.4686"}}}  # noqa: E501


def _row(coin: str) -> dict:
    """The market's row as `columns.facts` holds it: Decimals, its type, its trend inputs."""
    x, t = CASES[coin], TREND[coin]
    f = {m: ({k: D(v) for k, v in x[m].items()} if isinstance(x[m], dict) else D(x[m])) for m in x}
    f["levels"].update({k: D(v) for k, v in t["levels4h"].items()})
    f.update({m: {u: D(v) for u, v in t[m].items()} for m in ("close", "di_plus", "di_minus", "atr")})
    f["type"] = "Crypto" if ":" not in coin else "Stocks"
    return f


def _f(**k) -> dict:
    return {"type": "Crypto", **k}


UP = dict(c=110, e20=100, e50=90, plus=30, minus=10, adx=30, atr=10)          # half an ATR above EMA 20: 105
DOWN = dict(c=90, e20=100, e50=110, plus=10, minus=30, adx=30, atr=10)        # half an ATR below: 95
NONE = dict(c=101, e20=100, e50=90, plus=30, minus=10, adx=30, atr=10)        # under the half ATR


def _put(f: dict, unit: str, *, c, e20, e50, plus, minus, adx, atr) -> dict:
    tag = "1D" if unit == "1D" else "4H"
    f.setdefault("levels", {}).update({f"EMA 20 · {tag}": D(str(e20)), f"EMA 50 · {tag}": D(str(e50))})
    for m, x in (("close", c), ("di_plus", plus), ("di_minus", minus), ("adx", adx), ("atr", atr)):
        if x is not None:
            f.setdefault(m, {})[unit] = D(str(x))
    return f


def _two(day=None, four=None, **k) -> dict:
    f = _f(**k)
    if day:
        _put(f, "1D", **day)
    if four:
        _put(f, "4h", **four)
    return f


# -- the six contrasted cases ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("coin, price, line2, activity", [
    ("XMR", "No confirmed trend 1D · 4H downtrend", "", "Heavy volume · 2.1× the usual"),
    ("ZEC", "No confirmed trend 1D · 4H downtrend", "4H oversold", "Usual volume"),
    ("xyz:SOXL", "No confirmed trend 1D · 4H uptrend", "", "Usual volume"),
    ("xyz:HOOD", "Downtrend 1D · no confirmed 4H trend", "", "Usual volume"),
    ("IMX", "Downtrend 1D · no confirmed 4H trend", "", "Heavy volume · 21.4× the usual"),
    ("xyz:OURA", "No confirmed trend · 1D and 4H", "", "Heavy volume · 286× the usual"),
])
def test_the_six_contrasted_cases_read_as_the_rules_decided(coin, price, line2, activity):
    """XMR's Daily: price under both averages, but EMA 20 above EMA 50 — the stack does not hold, no trend on 1D; its 4H
    falls. SOXL (+37 % in 7 days) never reads « Downtrend »: its close stays above EMA 20 − ½ ATR. OURA, 0.14 % under
    its EMA 20, is within half an ATR: no confirmed trend. XMR's weekly RSI (71.5) is no longer said: the line speaks of
    1D and 4H (second review)."""
    f = _row(coin)
    got = rd.price(f)
    assert (got["words"], got["line2"]) == (price, line2)
    assert got["tone"] == (rd.USUAL if "No confirmed trend ·" in price else rd.HOT)
    assert rd.activity(f, "24h")["words"] == activity
    assert rd.trend(_row("xyz:SOXL"), "1D") == "none" and rd.trend(_row("xyz:OURA"), "1D") == "none"


def test_the_contrasted_cases_other_questions():
    """IMX: spot +5.7 %, perps −2.1 % of their volumes; ZEC: spot +2.0 %, perps −0.6 % — the perps under 2 %: no clear
    pressure. XMR's spot CVD is not kept: not available, never « usual ». Volatility against 90 days, SOXL and OURA
    without one; their Positioning and Book & funding, with neither open interest nor funding kept, not available."""
    assert rd.pressure(_row("IMX"), "24h")["words"] == "Spot buying, perps selling"
    assert rd.pressure(_row("ZEC"), "24h") == rd.said("No clear pressure", rd.USUAL)
    assert rd.pressure(_row("XMR"), "24h") == rd.said(rd.NOT_AVAILABLE, rd.NA)
    assert [rd.volatility(_row(c))["words"] for c in CASES] == [
        "Usual volatility", "Usual volatility", "Not available", "Usual volatility", "Usual volatility", "Not available"]
    for c in CASES:
        assert rd.positioning(_row(c), "24h")["tone"] == rd.NA and rd.book(_row(c), coin=c)["tone"] == rd.NA
    #: CRYPTO ONLY: a stock has no Spot / perps pressure question
    assert [q for q, *_ in rd.interpret(_row("xyz:HOOD"), "24h")] == ["price", "activity", "positioning", "volatility", "book"]
    assert [q for q, *_ in rd.interpret(_row("IMX"), "24h")] == [q for q, _n in rd.QUESTIONS]


# -- Price ---------------------------------------------------------------------------------------------------------------

def test_a_unit_trends_only_when_all_four_conditions_hold():
    """THE RULE ON ONE UNIT: close > EMA 20 > EMA 50, +DI > −DI, ADX 14 ≥ 20 (Wilder's floor), the close ½ ATR 14 beyond the EMA 20."""
    one = lambda **k: rd.trend(_put(_f(), "4h", **{**UP, **k}), "4h")  # noqa: E731
    assert one() == "up" and one(c=105) == "up" and one(adx=25) == "up"
    assert one(c="104.9") == "none"                                        # under the half ATR
    assert one(e50=101) == "none" and one(c=99) == "none"                 # the stack broken
    assert one(plus=10, minus=30) == "none" and one(adx="19.9") == "none"
    down = lambda **k: rd.trend(_put(_f(), "1D", **{**DOWN, **k}), "1D")  # noqa: E731
    assert down() == "down" and down(c=95) == "down" and down(c="95.1") == "none"
    assert down(plus=30, minus=10) == "none" and down(adx="19.9") == "none" and down(adx=20) == "down" and down(e50=99) == "none"
    #: AN INPUT NOT READ: no verdict on that unit, never a guess
    for k in ("c", "e20", "plus", "minus", "adx", "atr"):
        f = _put(_f(), "1D", **{**UP, k: None}) if k != "e20" else _f(levels={"EMA 50 · 1D": D(90)}, close={"1D": D(110)})
        assert rd.trend(f, "1D") is None, k


@pytest.mark.parametrize("day, four, words", [
    (UP, UP, "Uptrend · 1D and 4H"), (DOWN, DOWN, "Downtrend · 1D and 4H"),
    (UP, DOWN, "Uptrend 1D · 4H downtrend"), (DOWN, UP, "Downtrend 1D · 4H uptrend"),
    (UP, NONE, "Uptrend 1D · no confirmed 4H trend"), (DOWN, NONE, "Downtrend 1D · no confirmed 4H trend"),
    (NONE, UP, "No confirmed trend 1D · 4H uptrend"), (NONE, DOWN, "No confirmed trend 1D · 4H downtrend"),
    (NONE, NONE, "No confirmed trend · 1D and 4H"),
    (DOWN, None, "Downtrend 1D · 4H not available"), (NONE, None, "No confirmed trend 1D · 4H not available"),
    (None, UP, "1D not available · 4H uptrend"), (None, None, "Not available"),
])
def test_price_says_the_daily_s_direction_then_4h_s_move(day, four, words):
    got = rd.price(_two(day, four))
    assert got["words"] == words
    trends = {rd.trend(_two(day, four), u) for u in ("1D", "4h")}
    assert got["tone"] == (rd.NA if words == "Not available" else rd.HOT if trends & {"up", "down"} else rd.USUAL)
    #: THE STRENGTH WORDS ARE GONE (not sourced): never « firm » nor « very strong »
    assert "firm trend" not in got["words"] + got["line2"] and "strong" not in got["words"] + got["line2"]


def test_price_names_the_200_day_only_against_the_daily_s_direction():
    assert rd.price(_two(DOWN, DOWN, mark=D(90), levels={"SMA 200 · 1D": D(80)}))["line2"] == "still above its 200-day"
    assert rd.price(_two(DOWN, DOWN, mark=D(90), levels={"SMA 200 · 1D": D(95)}))["line2"] == ""
    assert rd.price(_two(UP, UP, mark=D(110), levels={"SMA 200 · 1D": D(130)}))["line2"] == "still below its 200-day"
    assert rd.price(_two(NONE, DOWN, mark=D(90), levels={"SMA 200 · 1D": D(50)}))["line2"] == ""   # no direction


def test_price_says_the_rsi_extreme_of_the_longest_unit_that_crosses_one():
    rsi = lambda **r: rd.price(_two(NONE, NONE, rsi={u: D(str(v)) for u, v in r.items()}))["line2"]  # noqa: E731
    #: ONE SPELLING OF THE UNITS IN DATA (fourth review): « 4H », « 1D »
    assert rsi(**{"1h": 75, "4h": 20, "1D": 50}) == "4H oversold"
    assert rsi(**{"1h": 75, "1D": 70, "1W": 29}) == "1D overbought"
    #: ONLY THE UNITS THE LINE SPEAKS OF (second review): 1W and 1h stay in the detail
    assert rsi(**{"1h": 75, "1W": 80}) == "" and rsi(**{"1D": 30}) == "1D oversold"
    assert rsi(**{"1D": "30.1", "1W": "69.9"}) == ""


def test_price_never_contradicts_itself():
    """THE PROPERTY, on a grid of both units' inputs: the words say each unit's verdict as `trend` gives it — never a
    trend a unit does not hold, never two directions on one unit; notable iff a unit trends."""
    grid = [dict(UP, c=c, plus=p, adx=a) for c, p, a in itertools.product((90, 101, 105, 110), (5, 30), (20, 30))]
    for day, four in itertools.product(grid + [DOWN, None], grid + [DOWN, None]):
        f = _two(day, four)
        d, h = rd.trend(f, "1D"), rd.trend(f, "4h")
        w = rd.price(f)["words"]
        assert ("Uptrend" in w) == (d == "up") and ("Downtrend" in w) == (d == "down"), (d, h, w)
        #: A TREND'S WORDS, NEVER A MOVE'S (third review): « 4H uptrend / downtrend », « no confirmed 4H trend »
        assert ("4H uptrend" in w) == (h == "up" and d != h) and ("4H downtrend" in w) == (h == "down" and d != h)
        assert ("no confirmed 4H trend" in w) == (h == "none" and d != h), (d, h, w)
        assert not re.search(r"rising|falling|pulling|rebounding", w)
        assert ("1D and 4H" in w) == (d == h and d is not None), (d, h, w)
        assert (rd.price(f)["tone"] == rd.HOT) == bool({d, h} & {"up", "down"})


# -- Activity, Positioning, Pressure, Volatility, Book & funding -----------------------------------------------------

def test_activity_is_notable_from_twice_the_usual_and_when_thin():
    act = lambda x: rd.activity(_f(volume_x={"4h": D(x)}), "4h")  # noqa: E731
    assert act("2") == rd.said("Heavy volume · 2.0× the usual", rd.HOT)
    #: JUDGED AS SHOWN (fifth review): 1.96 reads « 2.0× », heavy; 1.94 reads « 1.9× »; 0.54 reads « 0.5× », thin
    assert act("1.96") == rd.said("Heavy volume · 2.0× the usual", rd.HOT)
    assert act("1.94") == rd.said("Usual volume", rd.USUAL) and act("1.5")["words"] == "Usual volume"
    assert act("0.54") == rd.said("Thin volume · 0.5× the usual", rd.HOT) and act("0.56")["words"] == "Usual volume"
    #: UNUSUAL BY DEFINITION (fourth review): notable
    assert act("0.5") == rd.said("Thin volume · 0.5× the usual", rd.HOT)
    assert act("9.94")["words"] == "Heavy volume · 9.9× the usual"
    assert act("9.96")["words"] == "Heavy volume · 10.0× the usual"                        # as Markets says it
    assert act("0.04")["words"] == "Thin volume · <0.1× the usual"                         # never « 0.0× »
    assert rd.activity(_f(volume_x={"4h": D(3)}), "24h") == rd.said(rd.NOT_AVAILABLE, rd.NA)  # its period only
    from openinterests.app import columns
    #: ONE OBJECT, ONE FIGURE: the multiple exactly as Markets and the detail say it
    assert [rd.times(x) for x in ("2.061", "21.448", "286.319", "10")] == ["2.1×", "21.4×", "286×", "10.0×"]
    assert all(rd.times(x) == columns.value_text("volume_x", D(x)) for x in ("2.061", "21.448", "286.319", "10"))


def test_positioning_says_opening_or_closing_into_the_price_s_move_never_who():
    pos = lambda oi, px=None: rd.positioning(_f(oi_change={"1h": D(oi)}, price_change={"1h": D(px)} if px else {}), "1h")  # noqa: E731
    assert pos("-3.5", "-3.2") == rd.said("OI falling as price falls", rd.HOT)
    assert pos("2", "1")["words"] == "OI rising as price rises"
    assert pos("-2", "1")["words"] == "OI falling as price rises" and pos("2", "-1")["words"] == "OI rising as price falls"
    #: JUDGED AS SHOWN: 1.96 reads « +2.0% » and fires, 1.94 reads « +1.9% »
    assert pos("1.96", "-5")["words"] == "OI rising as price falls" and pos("-1.96")["words"] == "OI falling"
    assert pos("1.94", "-5") == rd.said("Positioning steady", rd.USUAL) and pos("-1.94")["words"] == "Positioning steady"
    assert pos("4")["words"] == "OI rising"                                         # the price's move not read
    assert rd.positioning(_f(price_change={"1h": D(1)}), "1h")["words"] == rd.NOT_AVAILABLE
    every = {pos(o, p)["words"] for o in ("-5", "-1", "1", "5") for p in ("-1", "1", None)}
    assert not any(re.search(r"\b(longs?|shorts?)\b", w, re.I) for w in every)


def test_pressure_needs_both_shares_at_2_percent():
    pr = lambda s, p: rd.pressure(_f(spot_cvd_pct={"7d": D(s)}, cvd_perps_pct={"7d": D(p)},  # noqa: E731
                                     volume_spot={"7d": D("2e6")}), "7d")
    assert pr("2", "-2") == rd.said("Spot buying, perps selling", rd.HOT)
    assert pr("-3", "4")["words"] == "Spot selling, perps buying"
    assert pr("5", "2")["words"] == "Buying on both" and pr("-2", "-9")["words"] == "Selling on both"
    assert pr("11.9", "-1.94") == rd.said("No clear pressure", rd.USUAL) and pr("1.9", "-8")["words"] == "No clear pressure"
    #: JUDGED AS SHOWN: a share of 1.96 % reads « 2.0% » and counts
    assert pr("1.96", "-1.96")["words"] == "Spot buying, perps selling"
    assert rd.pressure(_f(cvd_perps_pct={"7d": D(-3)}), "7d")["words"] == rd.NOT_AVAILABLE
    assert rd.pressure(_f(spot_cvd_pct={"7d": D(3)}), "7d")["words"] == rd.NOT_AVAILABLE
    #: THE BROWSER'S SPOT SHARE AND VOLUME, read when the facts pass has none (the 24h live path)
    assert rd.pressure(_f(cvd_perps_pct={"24h": D(-3)}), "24h", spot=D(20),
                       spot_volume=D("6e6"))["words"] == "Spot buying, perps selling"


def test_pressure_under_the_spot_floor_is_not_evaluated():
    """REVIEW 2, IMPORTANT 4: Markets' own floor (`readings.SPOT_FLOOR`, metrics mandate §0quater.5 — $1M of spot volume
    on the period): a share of a smaller volume reads nothing — « Not available », never « Spot buying » nor « usual »;
    the spot volume not read, the same."""
    f = lambda vs: _f(spot_cvd_pct={"24h": D(9)}, cvd_perps_pct={"24h": D(-5)},  # noqa: E731
                      **({"volume_spot": {"24h": D(vs)}} if vs else {}))
    #: UNDER THE FLOOR: read, usual, said (third review) — « Not available » only for a read not made
    #: A READING NOT MADE (fourth review): grey, not read — it keeps « Nothing unusual » away
    assert rd.pressure(f("999949"), "24h") == rd.said("Spot volume too thin to read", rd.USUAL, read=False)  # $999.9K
    assert rd.pressure(f("999950"), "24h")["words"] == "Spot buying, perps selling"     # reads $1,000.0K: the floor
    assert rd.pressure(f(None), "24h") == rd.said(rd.NOT_AVAILABLE, rd.NA)
    assert rd.pressure(f("1000000"), "24h")["words"] == "Spot buying, perps selling"
    assert rd.spot_floor() == 1_000_000
    #: READ WITHOUT THE PAGE'S MODULES, HELD EQUAL TO THEIR PARSER (pre-order review design 2.1.0, AD-72)
    from openinterests.app import columns
    assert str(rd.spot_floor()) == str(columns.number(rd.SPOT_FLOOR["v"][0])) == "1000000"
    assert rd.pressure(_f(cvd_perps_pct={"24h": D(-5)}), "24h", spot=D(9), spot_volume=D(5e5))["words"] == \
        "Spot volume too thin to read"


def test_volatility_against_its_90_days():
    vol = lambda x: rd.volatility(_f(volatility_x={"90d": D(x)}))  # noqa: E731
    assert vol("1.5") == rd.said("Volatility expanding", rd.HOT) and vol("0.7") == rd.said("Volatility compressed", rd.HOT)
    assert vol("1.44")["words"] == vol("0.76")["words"] == "Usual volatility"
    assert vol("1.46")["words"] == "Volatility expanding" and vol("0.74")["words"] == "Volatility compressed"  # as shown
    #: THE DAY'S VOLATILITY ALONE, without its history: not evaluated
    assert rd.volatility(_f(volatility={"1D": D(5)})) == rd.said(rd.NOT_AVAILABLE, rd.NA)


def test_book_and_funding_say_who_pays_and_its_rate_as_the_header_says_it():
    """Third and fourth reviews: one rule for every market, main perps and HIP-3 — who pays and its APR written exactly
    as the header and the detail write it (`columns.pct`), no cap; notable when the hourly rate is at least 0.00375 %/h,
    the source's « above 0.03% per 8h » (32.85 % APR); the book's side in words, never notable."""
    from openinterests.app import columns
    book = lambda fr, im=None, coin="XMR": rd.book(_f(funding=D(fr)), im, coin=coin)  # noqa: E731
    assert book("0.000012", 38) == rd.said("More bids than asks · longs pay · 10.5% APR", rd.USUAL)  # XMR
    assert book("-0.000125") == rd.said("Shorts pay · 109.5% APR", rd.HOT)                # −0.0125 %/h
    assert book("0.0005", coin="xyz:SOXL") == rd.said("Longs pay · 438.0% APR", rd.HOT)  # HIP-3, +0.05 %/h
    assert book("0.0000376") == rd.said("Longs pay · 32.9% APR", rd.HOT)                 # over the threshold
    assert book("0.0000374") == rd.said("Longs pay · 32.8% APR", rd.USUAL)               # under it
    assert book("0.0000375")["tone"] == rd.HOT                                            # at it: 0.03 %/8h
    #: NO CAP: the header's own figure, always
    assert book("0.002")["words"] == "Longs pay · " + columns.pct(D("0.002") * 24 * 365 * 100) + " APR" \
        == "Longs pay · 1752.0% APR"
    assert rd.book(_f(), 5) == rd.said("More bids than asks", rd.USUAL, read=False)        # the book alone: not read whole
    assert rd.book(_f()) == rd.said(rd.NOT_AVAILABLE, rd.NA)
    assert rd.book(_f(funding=D(0)), coin="XMR")["words"] == "Neither side pays"
    assert not any("base rate" in book(x)["words"] for x in ("0.0000125", "-0.0000125", "0.0001"))


def _all_read(**k):
    """A crypto market where every question is read and none fires: Price without a confirmed trend on both units."""
    f = _two(NONE, NONE, mark=D(100), volume_x={"24h": D("1.2"), "1h": D(3)}, volatility_x={"90d": D(1)},
             oi_change={"24h": D(1)}, price_change={"24h": D(1)}, spot_cvd_pct={"24h": D(1)},
             cvd_perps_pct={"24h": D(-1)}, volume_spot={"24h": D(5e6)}, funding=D("0.0000125"),
             rsi={"1D": D(50), "4h": D(50)})                  # both RSI read: Price read whole (Codex on a053415b)
    f.update(k)
    return f

# -- Data's rows -------------------------------------------------------------------------------------------------------

DIGITS_ALLOWED = re.compile(r"20 &amp; 50-day|200-day|\b1D\b|\b4H\b|\b[14]h\b|\d+(?:\.\d)?× the usual"
                            r"|(?:over )?[\d,.]+% APR"
                            r"|&lt;0\.1× the usual")

H = 3_600_000
PASS_MS = 1_790_899_200_000 + 25 * 60_000            # an hourly pass at 12:25 UTC: its windows end at 12:00



def test_the_header_says_the_funding_per_hour_as_the_detail():
    """REVIEW 2, MINOR 8: one unit, the rate per hour, its APR beside it. Framing 106 (validated 2026-12-21): the
    header's strip says the rate alone, as Hyperliquid's; Market data's Funding row says the rate and its APR."""
    from openinterests.app import market_data
    f = {"mark": D(535), "volume": D(1), "oi": D(1), "funding": D("0.000012")}
    head = asset_page.head("XMR", f)
    assert "<b>0.0012%/h</b>" in head and "APR" not in head
    assert "<b>0.0012%/h</b><em>10.5% APR</em>" in market_data.figures(f, "fund", "24h")

def test_the_hourly_pass_gives_the_trend_s_inputs_on_both_units():
    """`markets_facts.trend_of`: each unit's last close, +DI and −DI (Wilder's, on the ADX's own candles — `adx_last` is
    `dmi_last`'s ADX), ATR 14, and the 4H EMA 20 and 50 among Data's levels; a unit not read says why, nothing guessed."""
    from openinterests.app import columns
    from openinterests.ideas import indicators
    from openinterests.ideas.strategies import evaluate as ev
    from openinterests.market import markets_facts as mf
    day_ms, h4 = 86_400_000, 4 * 3_600_000
    now = 400 * day_ms + 9 * 3_600_000

    def series(step, n, end):
        return [{"t": end - (n - i) * step, "o": D(100 + i), "h": D(102 + i + i % 3), "l": D(99 + i - i % 2),
                 "c": D(101 + i), "v": D(10)} for i in range(n)]
    r = ev.Reading(coin="AVAX", signal_candle_ms=now // h4 * h4 - h4, at_ms=now,
                   daily=series(day_ms, 120, now // day_ms * day_ms), four_hours=series(h4, 200, now // h4 * h4),
                   candles={"1h": "x", "12h": "x"}, spot={}, closed_at_ms=now // 3_600_000 * 3_600_000)
    got, why = mf.trend_of(r)
    assert set(got) == {"close", "di_plus", "di_minus", "atr", "levels"} and not why
    assert set(got["close"]) == {"1D", "4h"} and set(got["levels"]) == {"EMA 20 · 4H", "EMA 50 · 4H"}
    f = ev._Facts(r, last=True)
    for w in ("1D", "4h"):
        cs = f.candles(w)[0]
        adx, plus, minus = indicators.dmi_last(cs, 14)
        assert (D(got["di_plus"][w]), D(got["di_minus"][w])) == (plus, minus) and indicators.adx_last(cs, 14) == adx
        assert D(got["atr"][w]) == indicators.atr_last(cs, 14) and D(got["close"][w]) == cs[-1]["c"]
    assert {"close", "di_plus", "di_minus", "atr"} <= set(columns.FROM_FACTS)
    #: A UNIT NOT READ: its reason, no value
    got, why = mf.trend_of(ev.Reading(coin="AVAX", signal_candle_ms=r.signal_candle_ms, at_ms=now, daily="not read",
                                      four_hours="not read", closed_at_ms=r.closed_at_ms))
    assert not got.get("close") and why["close|1D"] and why["levels|EMA 20 · 4H"]


def test_soxl_reads_a_downtrend_once_its_daily_crosses_the_half_atr():
    """SOXL (second review): its Daily has −DI above +DI and EMA 20 under EMA 50 — today its close (67.84) stays above
    EMA 20 − ½ ATR (64.86): « No confirmed trend ». Its close under that, a Downtrend on 1D; 4H's ADX at 20 or more
    (Wilder's floor, Vincent on BTC 2026-11-13), « 4H uptrend »."""
    f = _row("xyz:SOXL")
    assert rd.price(f)["words"] == "No confirmed trend 1D · 4H uptrend"           # its 4H rebound, ADX 23.7 ≥ 20
    f["close"]["1D"] = D("64.5")
    assert rd.price(f)["words"] == "Downtrend 1D · 4H uptrend"                          # 4H's ADX 23.7 ≥ 20
    f["adx"]["4h"] = D("19.9")
    assert rd.price(f)["words"] == "Downtrend 1D · no confirmed 4H trend"

def test_markets_menus_offer_every_figure_once_in_groups():
    """Framing 107: the menus of a list and of « + Filter » offer every figure Markets reads, each once, by its name."""
    from openinterests.app import columns, markets_filters
    offered = [m for _title, ms in markets_filters.GROUPS for m in ms]
    assert sorted(offered) == sorted(columns.METRICS) and all(columns.FIGURES[m] for m in offered)


def test_the_flows_view_is_named_as_data_s_question_and_a_saved_view_still_opens():
    """Third review, then M2 (validated by Vincent on 2026-12-01): the theme is « Flows », its question in its columns;
    its id unchanged, so a profile that saved it opens it."""
    from openinterests.app import columns
    assert dict(columns.VIEWS)["flows"] == "Flows"
    assert columns.clean_views({"view": "flows"}).get("view", "flows") == "flows"


def test_markets_answer_columns_hold_exactly_the_markets_data_says_the_answer_for():
    """Fourth review (« la même synthèse dans Markets, Data et les idées »): a market is in an answer's column of
    Markets iff Data's question says those words of it — on a grid of open interest, price, both CVD shares and the
    spot volume, at each period."""
    from openinterests.app import columns
    say = {"positioning": rd.positioning, "pressure": rd.pressure, "activity": rd.activity}
    grid = itertools.product((-5, -2, -1.96, -1.94, 0, 1.94, 1.96, 2, 5), (-1, -0.04, 0, 0.04, 1))
    rows = [_f(oi_change={"24h": D(str(o))}, price_change={"24h": D(str(p))}) for o, p in grid]
    rows += [_f(spot_cvd_pct={"24h": D(str(s))}, cvd_perps_pct={"24h": D(str(c))}, volume_spot={"24h": D(str(v))})
             for s, c, v in itertools.product((-3, -1.96, -1.94, 0, 1.94, 1.96, 3), (-3, -1.96, -1.94, 0, 1.96, 3), (999_949, 999_950, 1_000_000))]
    rows += [_f(volume_x={"24h": D(str(x))}) for x in ("0.5", "0.54", "0.56", "1.94", "1.96", "2", "7")]
    for words, (q, *_x) in rd.ANSWERS.items():
        spec = dict(rd.answer_column(words), window="24h")
        for f in rows:
            held = columns.status(f, columns.effective(spec, {"tf": "24h"})) == "in"
            assert held == (say[q](f, "24h")["words"].startswith(words)), (words, f)


def test_a_saved_column_of_a_named_setup_opens_as_data_s_answer():
    """Fourth and fifth reviews: Markets' views saved with the former named setups open, each column as the answer that
    says it — its title the answer's only when the setup's name was kept, a name of the user's own stays; a column
    changed since is a plain column, the setup's name giving way to its rule."""
    from openinterests.app import columns
    old = [dict(rd.column(n), name=n, reading=n) for n in rd.FORMER]
    got = columns.clean_columns({"columns": old[:columns.MAX_COLUMNS]})["columns"]
    assert [c["reading"] for c in got] == [rd.FORMER[n] for n in list(rd.FORMER)[:columns.MAX_COLUMNS]]
    assert all(c["name"] == c["reading"] and columns.rule_text(c) == rd.ANSWER_FACTS[c["reading"]] for c in got)
    mine = columns.clean_columns({"columns": [dict(rd.column("Spot bid"), name="My spot", reading="Spot bid")]})
    assert mine["columns"][0]["name"] == "My spot" and mine["columns"][0]["reading"] == "Spot buying, perps selling"
    changed = dict(rd.column("Short build-up"), name="Short build-up", reading="Short build-up")
    changed["where"] = changed["where"][:1]
    kept = columns.clean_columns({"columns": [changed]})["columns"][0]
    assert "reading" not in kept and kept.get("name", "") != "Short build-up" and kept.get("name") in (None, columns.rule_text(kept))
    long = dict(rd.column("Spot bid"), name="Spot bid", reading="Spot bid", type="Crypto")
    kept = columns.clean_columns({"columns": [long]})["columns"][0]
    assert "reading" not in kept and "name" not in kept                                   # its rule too long a title
    own = dict(rd.column("Spot bid"), name="My spot", reading="Spot bid", type="Crypto")
    assert columns.clean_columns({"columns": [own]})["columns"][0]["name"] == "My spot"


def test_markets_answer_columns_judge_as_shown_and_say_the_markets_not_read():
    """Fifth review: Markets' membership follows the value as shown, as Data's words do (1.96 → « 2.0× »); an answer's
    column says the markets it could not read — a crypto whose 24h spot CVD only the asset page's browser reads is
    counted « not read », never silently absent; a market the question does not apply to is not counted."""
    from openinterests.app import columns
    t = {"AVAX": _f(volume_x={"24h": D("1.96")}, cvd_perps_pct={"24h": D(-3)}, price_change={"24h": D(1)}),
         "BTC": _f(volume_x={"24h": D("1.94")}, spot_cvd_pct={"24h": D("1.96")}, cvd_perps_pct={"24h": D("-1.96")},
                   volume_spot={"24h": D("999950")}),
         "xyz:GOLD": {"type": "Stocks", "volume_x": {"24h": D(3)}}}
    for f in t.values():
        f.setdefault("mark", D(1))
    heavy = dict(columns.clean_columns({"columns": [columns._rc("Heavy volume")]})["columns"][0])
    assert heavy["reading"] == "Heavy volume"
    assert [c for c, _f2 in columns.ranked(t, heavy)[0]] == ["xyz:GOLD", "AVAX"]           # AVAX at 1.96: « 2.0× »
    spot = dict(columns.clean_columns({"columns": [columns._rc("Spot buying, perps selling")]})["columns"][0])
    rows, unknown = columns.ranked(t, spot)
    assert [c for c, _f2 in rows] == ["BTC"] and unknown == ["AVAX", "xyz:GOLD"]
    #: M2: A FLOW'S MARKETS NOT READ ARE SAID ONCE FOR THE THEME (`columns.coverage`), never counted neutral
    per = columns.per_market(t)
    cover = columns.coverage(per, list(per), {"tf": "24h"})
    assert cover["spot_cvd_pct"] == {"none": 2, "flat": 0, "thin": 0} and cover["cvd_perps_pct"]["none"] == 1
    #: THE SCRIPT THE SAME (`tests/test_markets_table_browser.py` compares the two): thresholds on the shown values
    assert "function sv(f,k)" in columns.SCRIPT


def test_a_spot_volume_not_read_is_never_said_too_thin():
    """Unknown is never zero: a CVD read without its volume is not « too thin », under the floor it is."""
    from openinterests.app import columns
    t = {c: _f(mark=D(1), spot_cvd_pct={"24h": D(5)}, volume_spot={"24h": v}) for c, v in (("A", None), ("B", D(10)), ("C", D(9_000_000)))}
    per = columns.per_market(t)
    assert columns.coverage(per, list(per), {"tf": "24h"})["spot_cvd_pct"] == {"none": 0, "flat": 0, "thin": 1}


def test_a_page_s_daily_rsi_never_hides_a_list_s_4h_one():
    from openinterests.app import columns, markets_filters as mf
    page = {"tf": "24h", "types": [], "where": [{"metric": "rsi", "op": "at_least", "v": ["75"]}]}
    over = [columns.PROPOSED["trend"][2]]                                                   # RSI 4h from 70
    said = lambda scope, fixed: [w for _i, w, _c in mf.conditions(over, 0, scope, view="trend", fixed=fixed)]   # noqa: E731
    assert said(page, True) == ["RSI 4h from 70", "RSI 1d from 75"]
    #: ON THE PAGE'S PERIOD BOTH READ THE SAME CANDLES: said once
    assert said(page, False) == ["RSI 1d from 75"]


def test_the_filter_bar_says_volume_x_as_a_multiple():
    from openinterests.app import markets_filters
    assert markets_filters.amount("volume_x", "2") == "2×" and markets_filters.amount("oi_change", "2") == "2%"
    assert 'm==="volume_x"?"×":"%"' in markets_filters.SCRIPT


def test_a_strategy_s_named_setup_is_said_as_its_thesis_not_data_s_answer():
    from openinterests.ideas.strategies import words
    src = (__import__("pathlib").Path(words.__file__)).read_text()
    assert "A named setup of the strategy, its own conditions on Data's measures" in src
    assert "its one definition, Markets' column's" not in src

def test_funding_per_hour_is_judged_and_shown_at_four_decimals_in_markets_as_in_data():
    """Sixth review, a regression: « Funding %/h ≥ 0.00375 » rejected a market Data calls notable (0.0050 %/h, 43.8 %
    APR) — the rate per hour is shown and judged at four decimals, as Data's detail writes it; never « 0.0% »."""
    from openinterests.app import columns
    f = lambda fr: {"type": "Crypto", "mark": D(1), "funding": D(fr)}  # noqa: E731
    scope = {"tf": "24h", "types": [], "where": [{"metric": "funding", "unit": "%/h", "op": "at_least", "v": ["0.00375"]}]}
    assert columns.admit(f("0.00005"), scope) == "in" and columns.admit(f("0.00003"), scope) == "failed"
    assert columns.value_text("funding", D("0.0050"), "%/h") == "0.0050%" and columns.value_text("funding", D("-0.0030"), "%/h") == "−0.0030%"
    assert columns.value_text("funding", D("43.8"), "%/yr") == "43.8%"
    assert rd.book(f("0.00005"), coin="XMR") == rd.said("Longs pay · 43.8% APR", rd.HOT)
    assert rd.book(f("0.00003"), coin="XMR")["tone"] == rd.USUAL
    per = columns.per_market({"XMR": {**f("0.00005"), "oi": D(1), "volume": D(1), "oi_change": {}, "src": {}}})["XMR"]
    assert per["t"]["funding|%/h"] == "0.0050%" and per["v"]["funding|%/h"] == 0.005


def test_a_change_rounded_to_nothing_has_no_direction_anywhere():
    """Sixth review: a price change under 0.005 % reads « 0.00% » in Markets — no arrow —, Data says « OI rising »
    without a direction, and « Price % > 0 » does not hold: one rule, judged and shown as displayed."""
    from openinterests.app import columns
    f = _f(mark=D(1), oi_change={"24h": D(3)}, price_change={"24h": D("0.004")})
    assert columns.value_text("price_change", D("0.004")) == "0.00%"
    assert rd.positioning(f, "24h")["words"] == "OI rising"
    assert columns.status(f, {"metric": "oi_change", "window": "24h",
                              "where": [{"metric": "price_change", "window": "24h", "op": "above", "v": ["0"]}]}) == "failed"
    rising = dict(rd.answer_column("OI rising as price rises"), window="24h")
    assert columns.status(f, columns.effective(rising, {"tf": "24h"})) == "failed"


def test_an_answer_column_sorted_stays_the_answer_and_changed_takes_its_rule():
    """Sixth review: sorting « Heavy volume » keeps it that answer — title, rule, « not read »; set to ≥ 3×, it is no
    longer Data's « Heavy volume » (from 2×): no reading of Data's any more."""
    from openinterests.app import columns
    heavy = dict(columns.clean_columns({"columns": [columns._rc("Heavy volume")]})["columns"][0])
    sorted_ = columns.clean_columns({"columns": [dict(heavy, order="lowest")]})["columns"][0]
    assert sorted_["reading"] == "Heavy volume" and sorted_["name"] == "Heavy volume" and sorted_["order"] == "lowest"
    assert columns.rule_text(sorted_) == rd.ANSWER_FACTS["Heavy volume"]
    t = {"AVAX": _f(mark=D(1), volume_x={"24h": D(3)}), "BTC": _f(mark=D(1))}
    assert columns.ranked(t, sorted_)[1] == ["BTC"]                                          # its multiple unread
    three = dict(heavy, where=[dict(heavy["where"][0], v=["3"])])
    got = columns.clean_columns({"columns": [three]})["columns"][0]
    #: ITS NAME STAYS TRUE (from 3× is a heavy volume): kept, its limit said beside the list (framing 107)
    assert "reading" not in got and got["name"] == "Heavy volume" and columns.rule_text(got) == "Rel. volume from 3×"

def test_a_funding_condition_says_its_unit_and_is_judged_in_it_in_a_column_of_ideas():
    """Seventh review: a column's condition keeps Funding's unit as « window », a scope's criterion as « unit » — both
    judged in it (a « Funding %/h ≥ 0.01 » was judged in APR) and both said with it."""
    from openinterests.app import columns
    cond = {"metric": "funding", "window": "%/h", "op": "at_least", "v": ["0.01"]}
    assert columns.crit_window(cond) == "%/h" and columns.crit_window({"metric": "funding", "unit": "%/8h"}) == "%/8h"
    assert columns.crit_window({"metric": "funding"}) == "%/yr"
    #: IN WORDS (Markets M2: never « ≥ » before a figure)
    assert columns.cond_text(cond) == "Funding rate %/h from 0.01%"
    f = {"type": "Crypto", "mark": D(1), "funding": D("0.00005")}                          # 0.0050 %/h, 43.8 % APR
    held = lambda c: columns.as_shown("funding", columns.value(f, "funding", columns.crit_window(c)),  # noqa: E731
                                      columns.crit_window(c))
    assert columns.holds(held(cond), "at_least", ["0.01"]) is False                        # 0.0050 %/h < 0.01 %/h
    assert columns.holds(held(dict(cond, window="%/yr")), "at_least", ["0.01"]) is True
    assert '(c.unit||c.window||"%/yr")' in columns.SCRIPT


def test_price_is_not_read_whole_without_its_rsi_on_both_units():
    """CODEX ON a053415b: both trends read but an RSI missing — Price said read, « Nothing unusual » possible without the
    overbought/oversold check. UNKNOWN is never FLAT."""
    both = {"1D": D("50"), "4h": D("50")}
    assert rd.price(_two(NONE, NONE, rsi=both))["read"] is True
    assert rd.price(_two(NONE, NONE, rsi={"1D": D("50")}))["read"] is False           # the 4H RSI missing
    assert rd.price(_two(NONE, NONE, rsi={"4h": D("50")}))["read"] is False           # the 1D RSI missing


def test_btc_down_nine_percent_reads_a_downtrend_stretched_and_oversold():
    """VINCENT ON BTC, 2026-11-13: « no confirmed trend en daily alors qu'on vient de se taper −9 % en 7 jours », then
    « on est limite en fin de downtrend ». The Daily: close 7 % under its EMA 20, EMA 20 under EMA 50, −DI 27.8 over
    +DI 11.1, ADX 23.4 — a downtrend (Wilder: no trend only under 20); the close more than two ATR under its EMA 20
    (Keltner's outer band) and the RSI under 30 on 1D and 4H — stretched and oversold, the data's honest word for a move
    late in its course; never « forming », never an end the data cannot show."""
    from decimal import Decimal as D
    btc = {"close": {"1D": D("71462"), "4h": D("68900")},
           "di_plus": {"1D": D("11.1"), "4h": D("9.3")}, "di_minus": {"1D": D("27.8"), "4h": D("36.7")},
           "adx": {"1D": D("23.4"), "4h": D("53.7")}, "atr": {"1D": D("2400"), "4h": D("900")},
           "levels": {"EMA 20 · 1D": D("76841"), "EMA 50 · 1D": D("78587"), "EMA 20 · 4H": D("72008"),
                      "EMA 50 · 4H": D("74070"), "SMA 200 · 1D": D("73112")},
           "rsi": {"1D": D("29.5"), "4h": D("23.4")}}
    got = rd.price(btc)
    assert got["words"] == "Downtrend · 1D and 4H" and got["tone"] == rd.HOT
    assert got["line2"] == "1D and 4H oversold · stretched below its 20-day average"
    assert rd.price(dict(btc, adx={"1D": D("19.9"), "4h": D("53.7")}))["words"] == "No confirmed trend 1D · 4H downtrend"
    calm = dict(btc, atr={"1D": D("4000"), "4h": D("900")})                       # 1.3 ATR away: not stretched
    assert "stretched" not in rd.price(calm)["line2"]
