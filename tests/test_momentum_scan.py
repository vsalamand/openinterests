"""The scan's verdicts and ranking — mandate §1 (filters) and §4 (score).

Written before the module. One synthetic instrument passes every filter;
each filter then fails alone and must give its named exclusion. The score
is derived by hand from Vincent's scales on the review's example
(relative volume 2.3×, body 71 %, wick 12 %, +10.8 / +24.1 points over BTC,
ADX 29, open interest +6.1 %, funding +0.004 %/h):

    volume        (2.3 − 1.8) / 1.2 × 25      = 10.41666…
    cleanliness   (0.71 − 0.6) / 0.4 × 10     =  2.75
                + (0.30 − 0.12) / 0.30 × 10   =  6
    outperform    capped 10 + capped 10       = 20
    ADX           (29 − 22) / 18 × 15         =  5.83333…
    open interest 0.061 / 0.20 × 10           =  3.05
    funding       (0.0001 − 0.00004) / 0.0001 × 10 = 6
    total                                       54.05
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import scan as sc


def passing(**over):
    """An instrument that passes every filter."""
    base = {
        "coin": "COINA",
        "day_notional": D("41200000"), "funding": D("0.00004"),
        "daily": {"close": D("3.49"), "change_24h": D("0.124"), "change_7d": D("0.279"),
                  "high_20": D("3.36"), "breakout": True, "body": D("0.71"),
                  "upper_wick": D("0.12"), "ema_50": D("2.9"), "rsi_14": D("66"),
                  "adx_14": D("29")},
        "daily_error": None,
        "comparators": {"BTC": (D("0.016"), D("0.038")), "ETH": (D("0.05"), D("0.30"))},
        "oi_now": D("1061"), "oi_d3": D("1000"),
        "volume": (D("2.2"), D("2.4")),
    }
    base.update(over)
    return base


def daily(**over):
    d = dict(passing()["daily"])
    d.update(over)
    return d


def test_the_passing_instrument_passes():
    assert sc.judge(passing()) is None


@pytest.mark.parametrize("over,reason", [
    ({"day_notional": D("5000000")}, "24 h volume ≤ $5 M"),
    ({"daily_error": "daily candle not served"}, "daily candle not served"),
    ({"daily": daily(change_24h=D("0.0799"))}, "24 h change out of band"),
    ({"daily": daily(change_24h=D("0.3001"))}, "24 h change out of band"),
    ({"daily": daily(change_7d=D("0.1499"))}, "7-day change out of band"),
    ({"daily": daily(change_7d=D("0.6001"))}, "7-day change out of band"),
    ({"daily": daily(breakout=False)}, "no breakout"),
    ({"daily": daily(body=D("0.59"))}, "breakout not clean"),
    ({"daily": daily(upper_wick=D("0.31"))}, "breakout not clean"),
    ({"daily": daily(body=None, upper_wick=None)}, "breakout not clean"),
    ({"daily": daily(ema_50=D("3.49"))}, "below the 50 EMA"),
    ({"daily": daily(rsi_14=D("54.9"))}, "RSI out of band"),
    ({"daily": daily(rsi_14=D("75.1"))}, "RSI out of band"),
    ({"daily": daily(adx_14=D("22"))}, "ADX ≤ 22"),
    ({"comparators": {"BTC": (D("0.2"), D("0.01")), "ETH": (D("0.01"), D("0.5"))}},
     "no outperformance"),
    ({"comparators": {}}, "comparator candle not served"),
    ({"oi_d3": None}, "Hyperliquid open-interest history missing"),
    ({"oi_now": D("1000")}, "open interest not rising"),
    ({"funding": D("0.0001")}, "funding above threshold"),
    ({"funding": D("0.000149")}, "funding above threshold"),
    ({"funding": D("0.00015")}, "funding extreme"),
    ({"funding": None}, "funding unknown"),
    ({"volume": (D("1.7"), D("1.79"))}, "volume below 1.8×"),
    ({"volume": (D("1.79"), D("1.81"))}, "quote volume undetermined"),
    ({"volume": None}, "quote volume undetermined"),
])
def test_each_filter_failing_alone_gives_its_named_exclusion(over, reason):
    assert sc.judge(passing(**over)) == reason


@pytest.mark.parametrize("over", [
    {"daily": daily(change_24h=D("0.08"))}, {"daily": daily(change_24h=D("0.30"))},
    {"daily": daily(change_7d=D("0.15"))}, {"daily": daily(change_7d=D("0.60"))},
    {"daily": daily(rsi_14=D("55"))}, {"daily": daily(rsi_14=D("75"))},
    {"daily": daily(body=D("0.60"), upper_wick=D("0.30"))},
    {"funding": D("0.0000999")}, {"volume": (D("1.8"), D("1.9"))},
])
def test_the_bands_include_their_bounds(over):
    assert sc.judge(passing(**over)) is None


def test_btc_is_compared_with_eth_only():
    btc = passing(coin="BTC", comparators={"ETH": (D("0.01"), D("0.01"))})
    assert sc.judge(btc) is None
    btc = passing(coin="BTC", comparators={"ETH": (D("0.5"), D("0.5"))})
    assert sc.judge(btc) == "no outperformance"


def test_the_score_on_the_reviews_example():
    s = sc.score(passing(volume=(D("2.2"), D("2.4"))))
    f = s["factors"]
    assert round(f["relative_volume"], 4) == D("10.4167")
    assert f["cleanliness"] == D("8.75")
    assert f["outperformance"] == D("20")
    assert round(f["adx"], 4) == D("5.8333")
    assert round(f["open_interest"], 4) == D("3.05")
    assert f["funding"] == D("6")
    assert round(s["total_unrounded"], 2) == D("54.05")
    assert s["comparator"] == "BTC"
    assert s["relative_volume_estimate"]["kind"] == "estimate"


@pytest.mark.parametrize("field,value,factor,points", [
    ("volume", (D("1.8"), D("1.8")), "relative_volume", D("0")),
    ("volume", (D("3.5"), D("3.7")), "relative_volume", D("25")),
    ("funding", D("-0.0003"), "funding", D("10")),
    ("oi_now", D("1300"), "open_interest", D("10")),
])
def test_each_scale_is_bounded(field, value, factor, points):
    assert sc.score(passing(**{field: value}))["factors"][factor] == points


def test_adx_scale_is_bounded_at_40():
    assert sc.score(passing(daily=daily(adx_14=D("55"))))["factors"]["adx"] == D("15")


def test_the_comparator_giving_the_better_sub_score_is_used():
    # beats BTC by +2 / +3 points and ETH by +5 / +1 points:
    # BTC → 2 + 1.5 = 3.5; ETH → 5 + 0.5 = 5.5 → ETH
    inst = passing(comparators={"BTC": (D("0.104"), D("0.249")), "ETH": (D("0.074"), D("0.269"))})
    s = sc.score(inst)
    assert s["comparator"] == "ETH" and s["factors"]["outperformance"] == D("5.5")


def test_ranking_orders_by_unrounded_score_then_volume_then_symbol_and_keeps_every_one():
    def cand(coin, total, vol):
        return {"coin": coin, "day_notional": D(vol), "score": {"total_unrounded": D(total)}}
    ranked = sc.rank([cand("E", "50", "1"), cand("B", "60", "1"), cand("A", "50", "2"),
                      cand("C", "50", "2"), cand("D", "40", "9"), cand("F", "30", "1"),
                      cand("G", "20", "1")])
    assert [c["coin"] for c in ranked] == ["B", "A", "C", "E", "D", "F", "G"]
    assert [c["state"] for c in ranked] == ["plan"] * 7                   # no cap since 2026-10-08



def test_rules_v2_no_market_cap_is_read_or_required():
    """Vincent, 2026-09-30: a missing, ambiguous, stale or small market cap
    excludes nothing; it is not in the score either."""
    for extra in ({}, {"market_cap": (None, "market cap stale")},
                  {"market_cap": (D("1"), None)}, {"identity": (None, "identity not established")}):
        assert sc.judge(passing(**extra)) is None
    assert set(sc.score(passing())["factors"]) == {"relative_volume", "cleanliness",
                                                   "outperformance", "adx",
                                                   "open_interest", "funding"}
