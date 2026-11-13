"""DATA, ONE ROW PER TRADER QUESTION (framing 61, §2 and its rules table under mockup D1; direction ratified by Vincent on
2026-11-13: « interprétations repliées, valeurs dans le détail »): each question's interpretation is a pure function of a
market's facts and a period (`readings`), read by Data today and by Markets and the ideas tomorrow. Each rule at its
thresholds, the six contrasted cases of the framing on their kept facts (2026-11-13 ~08:50 UTC, `facts.json` and the
public mids of the review folder), « Not available » for every field missing, and Price that never contradicts itself."""
from __future__ import annotations

import itertools
import re
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import asset_page, readings as rd

#: THE SIX CONTRASTED CASES (framing 61, §2), the fields the rules read, as kept on 2026-11-13 (truncated to 6 decimals)
CASES = {
    "XMR": {"mark": "535.865", "levels": {"EMA 20 · 1D": "590.680840", "EMA 50 · 1D": "571.644719", "SMA 200 · 1D": "438.7389"}, "adx": {"1h": "34.770895", "4h": "42.038542", "1D": "27.124364", "1W": "44.455508"}, "rsi": {"1h": "46.500819", "4h": "33.606877", "1D": "39.359181", "1W": "71.489481"}, "volume_x": {"24h": "2.061"}, "cvd_perps_pct": {"24h": "-2.659128"}, "price_change": {"24h": "-3.224052"}, "volatility_x": {"90d": "1.097168"}},  # noqa: E501
    "ZEC": {"mark": "966.255", "levels": {"EMA 20 · 1D": "1174.142526", "EMA 50 · 1D": "1190.938307", "SMA 200 · 1D": "788.90125"}, "adx": {"1h": "20.329386", "4h": "58.464844", "1D": "15.787144", "1W": "37.650705"}, "rsi": {"1h": "48.570867", "4h": "25.413167", "1D": "33.400887", "1W": "60.904785"}, "volume_x": {"24h": "1.323"}, "spot_cvd_pct": {"24h": "2.000269"}, "cvd_perps_pct": {"24h": "-0.617164"}, "price_change": {"24h": "-4.081446"}, "volatility_x": {"90d": "1.440849"}},  # noqa: E501
    "xyz:SOXL": {"mark": "65.3925", "levels": {"EMA 20 · 1D": "70.519431", "EMA 50 · 1D": "92.900110"}, "adx": {"1h": "13.930788", "4h": "23.707580", "1D": "37.243769"}, "rsi": {"1h": "51.250610", "4h": "57.786138", "1D": "44.270998"}, "volume_x": {"24h": "0.921"}, "price_change": {"24h": "3.256872"}},  # noqa: E501
    "xyz:HOOD": {"mark": "80.081", "levels": {"EMA 20 · 1D": "86.303005", "EMA 50 · 1D": "94.788941", "SMA 200 · 1D": "97.643705"}, "adx": {"1h": "32.558857", "4h": "17.199560", "1D": "37.967603"}, "rsi": {"1h": "39.829341", "4h": "39.313629", "1D": "39.098781"}, "volume_x": {"24h": "0.810"}, "price_change": {"24h": "-3.497835"}, "volatility_x": {"90d": "1.128620"}},  # noqa: E501
    "IMX": {"mark": "0.10977", "levels": {"EMA 20 · 1D": "0.126666", "EMA 50 · 1D": "0.138118", "SMA 200 · 1D": "0.141671"}, "adx": {"1h": "43.719665", "4h": "26.680508", "1D": "38.423482", "1W": "16.384365"}, "rsi": {"1h": "36.309546", "4h": "37.349261", "1D": "31.867511", "1W": "41.485945"}, "volume_x": {"24h": "21.448"}, "spot_cvd_pct": {"24h": "5.729190"}, "cvd_perps_pct": {"24h": "-2.069342"}, "price_change": {"24h": "-3.737012"}, "volatility_x": {"90d": "1.134515"}},  # noqa: E501
    "xyz:OURA": {"mark": "48.4245", "levels": {"EMA 20 · 1D": "48.492634", "EMA 50 · 1D": "48.818296"}, "adx": {"1h": "43.603020", "4h": "33.750311", "1D": "35.455267"}, "rsi": {"1h": "69.357681", "4h": "48.485652", "1D": "48.945514"}, "volume_x": {"24h": "286.319"}, "price_change": {"24h": "0.401234"}},  # noqa: E501
}


def _row(coin: str) -> dict:
    """The market's row as `columns.facts` holds it: Decimals, its type."""
    x = CASES[coin]
    f = {m: ({k: D(v) for k, v in x[m].items()} if isinstance(x[m], dict) else D(x[m])) for m in x}
    f["type"] = "Crypto" if ":" not in coin else "Stocks"
    return f


def _f(**k) -> dict:
    return {"type": "Crypto", **k}


def _price(mark, e20, e50, adx=None, sma=None, rsi=None) -> dict:
    lv = {"EMA 20 · 1D": D(str(e20)), "EMA 50 · 1D": D(str(e50)), **({"SMA 200 · 1D": D(str(sma))} if sma else {})}
    return rd.price(_f(mark=D(str(mark)), levels=lv, adx={} if adx is None else {"1D": D(str(adx))},
                       rsi={u: D(str(v)) for u, v in (rsi or {}).items()}))


# -- the six contrasted cases ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("coin, price, line2, activity", [
    ("XMR", "Downtrend · 1D", "firm trend · still above its 200-day · weekly overbought", "Heavy volume · 2.1× the usual"),
    ("ZEC", "Below its 20 & 50-day averages", "no clear trend · still above its 200-day · 4h oversold", "Usual volume"),
    ("xyz:SOXL", "Downtrend · 1D", "firm trend", "Usual volume"),
    ("xyz:HOOD", "Downtrend · 1D", "firm trend", "Usual volume"),
    ("IMX", "Downtrend · 1D", "firm trend", "Heavy volume · 21× the usual"),
    ("xyz:OURA", "Downtrend · 1D", "firm trend", "Heavy volume · 286× the usual"),
])
def test_the_six_contrasted_cases_read_as_the_framing_says(coin, price, line2, activity):
    f = _row(coin)
    got = rd.price(f)
    assert (got["words"], got["line2"]) == (price, line2)
    assert got["tone"] == (rd.USUAL if coin == "ZEC" else rd.HOT)
    assert rd.activity(f, "24h")["words"] == activity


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
        assert rd.positioning(_row(c), "24h")["tone"] == rd.NA and rd.book(_row(c))["tone"] == rd.NA
    #: CRYPTO ONLY: a stock has no Spot / perps pressure question
    assert [q for q, *_ in rd.interpret(_row("xyz:HOOD"), "24h")] == ["price", "activity", "positioning", "volatility", "book"]
    assert [q for q, *_ in rd.interpret(_row("IMX"), "24h")] == [q for q, _n in rd.QUESTIONS]


# -- Price -------------------------------------------------------------------------------------------------------------

def test_price_says_a_trend_only_on_one_side_of_both_averages_with_adx_at_25():
    assert _price(90, 100, 110, adx=25)["words"] == "Downtrend · 1D"
    assert _price(90, 100, 110, adx="24.9") == rd.said("Below its 20 & 50-day averages", rd.USUAL, "no clear trend")
    assert _price(120, 100, 110, adx=30) == rd.said("Uptrend · 1D", rd.HOT, "firm trend")
    assert _price(120, 100, 110, adx=10)["words"] == "Above its 20 & 50-day averages"
    assert _price(105, 100, 110, adx=60) == rd.said("Between its 20 & 50-day averages", rd.USUAL, "very strong trend")
    assert _price(100, 100, 110, adx=60)["words"] == "Between its 20 & 50-day averages"      # on an average: between
    #: WILDER'S BANDS: < 25, 25–49, ≥ 50
    assert [_price(90, 100, 110, adx=a)["line2"] for a in (24, 25, "49.9", 50)] == [
        "no clear trend", "firm trend", "firm trend", "very strong trend"]
    #: ADX NOT READ: the position only, no trend claimed, no strength said
    assert _price(90, 100, 110) == rd.said("Below its 20 & 50-day averages", rd.USUAL)


def test_price_names_the_200_day_only_when_it_contradicts_the_position():
    assert _price(90, 100, 110, adx=30, sma=80)["line2"] == "firm trend · still above its 200-day"
    assert _price(90, 100, 110, adx=30, sma=95)["line2"] == "firm trend"
    assert _price(120, 100, 110, adx=30, sma=130)["line2"] == "firm trend · still below its 200-day"
    assert _price(120, 100, 110, adx=30, sma=90)["line2"] == "firm trend"
    assert _price(105, 100, 110, adx=30, sma=50)["line2"] == "firm trend"                     # between: no side


def test_price_says_the_rsi_extreme_of_the_longest_unit_that_crosses_one():
    assert _price(90, 100, 110, rsi={"1h": 75, "4h": 20, "1D": 50})["line2"] == "4h oversold"
    assert _price(90, 100, 110, rsi={"1h": 75, "1D": 70, "1W": 29})["line2"] == "weekly oversold"
    assert _price(90, 100, 110, rsi={"1h": 75})["line2"] == "1h overbought"
    assert _price(90, 100, 110, rsi={"1D": 30})["line2"] == "daily oversold"
    assert _price(90, 100, 110, rsi={"1D": "30.1", "1W": "69.9"})["line2"] == ""


def test_price_never_contradicts_itself():
    """THE PROPERTY (framing 61, « Raccords Data »): on a grid of marks, averages, ADX, SMA 200 and RSI — never
    « Downtrend » or « Uptrend » with « no clear trend », a trend only on one side of both averages, the 200-day said
    only against the position, at most one RSI word."""
    for mark, e20, e50, adx, sma, rsi in itertools.product(
            (80, 100, 105, 120), (100, 110), (100, 110), (None, 10, 25, 49, 50, 80), (None, 70, 130), (None, 20, 50, 80)):
        got = _price(mark, e20, e50, adx=adx, sma=sma, rsi=None if rsi is None else {"1D": rsi, "4h": rsi})
        w, l2 = got["words"], got["line2"]
        assert not ("trend ·" in w and "no clear trend" in l2), got
        assert ("Downtrend" in w) <= (mark < min(e20, e50) and adx is not None and adx >= 25), got
        assert ("Uptrend" in w) <= (mark > max(e20, e50) and adx is not None and adx >= 25), got
        assert ("still above its 200-day" in l2) <= (mark < min(e20, e50) and sma is not None and mark > sma), got
        assert ("still below its 200-day" in l2) <= (mark > max(e20, e50) and sma is not None and mark < sma), got
        assert len(re.findall(r"overbought|oversold", l2)) <= 1 and (got["tone"] == rd.HOT) == ("trend ·" in w)


# -- Activity, Positioning, Pressure, Volatility, Book & funding -----------------------------------------------------

def test_activity_says_heavy_or_thin_with_the_exact_multiple():
    act = lambda x: rd.activity(_f(volume_x={"4h": D(x)}), "4h")  # noqa: E731
    assert act("1.5") == rd.said("Heavy volume · 1.5× the usual", rd.HOT)
    assert act("1.49") == rd.said("Usual volume", rd.USUAL) and act("0.51")["words"] == "Usual volume"
    assert act("0.5") == rd.said("Thin volume · 0.5× the usual", rd.HOT)
    assert act("9.94")["words"] == "Heavy volume · 9.9× the usual"
    assert act("9.96")["words"] == "Heavy volume · 10× the usual"                          # never « 10.0× »
    assert act("0.04")["words"] == "Thin volume · <0.1× the usual"                         # never « 0.0× »
    assert rd.activity(_f(volume_x={"4h": D(3)}), "24h") == rd.said(rd.NOT_AVAILABLE, rd.NA)  # its period only
    assert [rd.times(x) for x in ("2.061", "21.448", "286.319", "10")] == ["2.1×", "21×", "286×", "10×"]


def test_positioning_says_opening_or_closing_into_the_price_s_move_never_who():
    pos = lambda oi, px=None: rd.positioning(_f(oi_change={"1h": D(oi)}, price_change={"1h": D(px)} if px else {}), "1h")  # noqa: E731
    assert pos("-3.5", "-3.2") == rd.said("Positions closing into the drop", rd.HOT)
    assert pos("2", "1")["words"] == "Positions opening into the rise"
    assert pos("-2", "1")["words"] == "Positions closing into the rise" and pos("2", "-1")["words"] == "Positions opening into the drop"
    assert pos("1.99", "-5") == rd.said("Positioning steady", rd.USUAL) and pos("-1.99")["words"] == "Positioning steady"
    assert pos("4")["words"] == "Positions opening"                                         # the price's move not read
    assert rd.positioning(_f(price_change={"1h": D(1)}), "1h")["words"] == rd.NOT_AVAILABLE
    every = {pos(o, p)["words"] for o in ("-5", "-1", "1", "5") for p in ("-1", "1", None)}
    assert not any(re.search(r"\b(longs?|shorts?)\b", w, re.I) for w in every)


def test_pressure_needs_both_shares_at_2_percent():
    pr = lambda s, p: rd.pressure(_f(spot_cvd_pct={"7d": D(s)}, cvd_perps_pct={"7d": D(p)}), "7d")  # noqa: E731
    assert pr("2", "-2") == rd.said("Spot buying, perps selling", rd.HOT)
    assert pr("-3", "4")["words"] == "Spot selling, perps buying"
    assert pr("5", "2")["words"] == "Buying on both" and pr("-2", "-9")["words"] == "Selling on both"
    assert pr("11.9", "-1.99") == rd.said("No clear pressure", rd.USUAL) and pr("1.9", "-8")["words"] == "No clear pressure"
    assert rd.pressure(_f(cvd_perps_pct={"7d": D(-3)}), "7d")["words"] == rd.NOT_AVAILABLE
    assert rd.pressure(_f(spot_cvd_pct={"7d": D(3)}), "7d")["words"] == rd.NOT_AVAILABLE
    #: THE BROWSER'S SPOT SHARE, read when the facts pass has none (the 24h live path)
    assert rd.pressure(_f(cvd_perps_pct={"24h": D(-3)}), "24h", spot=D(20))["words"] == "Spot buying, perps selling"


def test_volatility_against_its_90_days():
    vol = lambda x: rd.volatility(_f(volatility_x={"90d": D(x)}))  # noqa: E731
    assert vol("1.5") == rd.said("Volatility expanding", rd.HOT) and vol("0.7") == rd.said("Volatility compressed", rd.HOT)
    assert vol("1.49")["words"] == vol("0.71")["words"] == "Usual volatility"
    #: THE DAY'S VOLATILITY ALONE, without its history: not evaluated
    assert rd.volatility(_f(volatility={"1D": D(5)})) == rd.said(rd.NOT_AVAILABLE, rd.NA)


def test_book_and_funding_say_sides_in_words_never_against_a_baseline():
    assert rd.book(_f(funding=D("0.000012")), 38) == rd.said("More bids than asks · longs pay", rd.USUAL)
    assert rd.book(_f(funding=D("-0.0005")), -80) == rd.said("More asks than bids · shorts pay", rd.USUAL)
    assert rd.book(_f(funding=D("0.000012"))) == rd.said("Longs pay", rd.USUAL)              # the book not read yet
    assert rd.book(_f(), 5) == rd.said("More bids than asks", rd.USUAL)
    assert rd.book(_f()) == rd.said(rd.NOT_AVAILABLE, rd.NA)
    #: NEVER NOTABLE: an extreme funding or book is still grey until a tested threshold exists
    assert rd.book(_f(funding=D("0.01")), 99)["tone"] == rd.USUAL


# -- Data's rows -------------------------------------------------------------------------------------------------------

DIGITS_ALLOWED = re.compile(r"20 &amp; 50-day|200-day|· 1D|\b[14]h\b|\d+(?:\.\d)?× the usual|&lt;0\.1× the usual")


def test_data_s_collapsed_rows_say_words_only_and_each_detail_one_source():
    f = dict(_row("IMX"), funding=D("-0.00002"), oi=D("5e6"), oi_change={"24h": D("-3.5")},
             spot_cvd={"24h": D("2e6")}, cvd_perps={"24h": D("-3e6")}, volume_spot={"24h": D("3e7")},
             volatility={"1D": D("6.1")})
    html = asset_page.data_tab("IMX", f, oi_total=None, capture={}, cvd_pair="IMXUSDT",
                               books="binance-spot:IMXUSDT coinbase:IMX-USD")
    summaries = re.findall(r"<summary>(.*?)</summary>", html)
    assert len(summaries) == 6
    for s in summaries:
        words = re.sub(r"<svg.*?</svg>|<[^>]+>", " ", s)
        #: NO FIGURE, NO COLOUR, NO SOURCE collapsed
        assert not re.search(r"[\d%$]", DIGITS_ALLOWED.sub("", words)), words
        assert not re.search(r'class="[^"]*\b(pos|neg)\b', s) and "Source" not in s and "Binance" not in s
    #: ONE SOURCE LINE PER DETAIL, at its bottom; the CVD's says its scope
    details = re.findall(r'<div class="dm">(.*?)</div></details>', html)
    assert [d.count('class="msrc"') for d in details] == [1] * 6
    assert all(re.search(r'<div class="msrc">[^<]+</div>$', d) for d in details)
    srcs = re.findall(r'<div class="msrc">([^<]+)', html)
    assert srcs == ["Source · Hyperliquid", "Source · Hyperliquid", "Source · Hyperliquid",
                    "Source · Binance only (spot, USDⓈ-M perps)", "Source · Hyperliquid",
                    "Source · depth Binance spot, Coinbase · funding Hyperliquid"]
    #: THE PERIOD-BOUND QUESTIONS: one line per period, the band shows one
    act = html.split('data-q="activity"')[1].split("</summary>")[0]
    assert re.findall(r'data-p="(\w+)"', act) == ["1h", "4h", "24h", "7d"]
    assert '<span class="s hot" data-p="24h"><span class="w">Heavy volume · 21× the usual</span>' in act
    pos = html.split('data-q="positioning"')[1].split("</summary>")[0]
    assert '<span class="s hot" data-p="24h"><span class="w">Positions closing into the drop</span>' in pos
    assert '<span class="s na" data-p="1h"><span class="w">Not available</span>' in pos
    #: THE VALUES LIVE IN THE DETAIL, with their colours
    assert '<span class="mn">Open interest % · 24h</span><span class="mv"><b class="neg">−3.5%</b>' in html


def test_a_value_not_read_is_never_zero_and_the_browser_s_reads_wait_as_not_available():
    """Nothing kept but the type: every question not available, every rule's measure named « Not available », no 0; the
    spot CVD and the book the browser reads wait in their skeleton, their words ready for each outcome."""
    f = _f(cvd_perps_pct={"24h": D(-3)}, cvd_perps={"24h": D(-1e6)})
    html = asset_page.data_tab("AVAX", f, oi_total=None, capture={}, cvd_pair="AVAXUSDT", books="binance-spot:AVAXUSDT")
    shown = re.findall(r'<span class="s (\w+)"[^>]*><span class="w">([^<]+)', html)
    assert {t for t, _w in shown} == {"na"} and {w for _t, w in shown} == {"Not available"}
    assert not re.search(r">\$?0(\.0+)?%?<", html)
    assert 'data-sk="cvd" data-dq data-fail="Not available" data-pair="AVAXUSDT"' in html
    assert 'data-sk="book" data-fail="Not available"' in html
    live = html.split('data-q="pressure"')[1].split("</summary>")[0]
    assert ('data-iq="cvd" data-cut="2" data-up="Spot buying, perps selling" data-up-tone="hot" '
            'data-down="Selling on both" data-down-tone="hot" data-flat="No clear pressure" data-flat-tone="usual"') in live
    #: THE SAME RULE IN THE BROWSER: its cut is `readings.PRESSURE`, its words the server's
    from openinterests.research.momentum_breakout import ui
    assert "function oiIQ(kind,x)" in ui.LIVE_JS and 'oiIQ("cvd",sh)' in ui.LIVE_JS and 'oiIQ("book",p)' in ui.LIVE_JS
    assert asset_page.data_tab("AVAX", None, oi_total=None, capture={}, cvd_pair=None, books=None) == ""
