from __future__ import annotations
from datetime import datetime, timezone

import pytest

from openinterests.data.compute import context as C

# Fixed clock for the events filter: 2026-07-21 12:00:00 UTC
NOW = int(datetime(2026, 7, 21, 12, 0, tzinfo=timezone.utc).timestamp())


# ---------------- ported math ----------------
def test_rets_windowing_last_n_plus_one():
    # rets(closes, n) uses the last n+1 closes -> n returns
    assert C.rets([1, 2, 4, 8], 2) == [1.0, 1.0]        # from [2,4,8]
    assert C.rets([100, 110, 104.5, 125.4], 30) == pytest.approx([0.1, -0.05, 0.2])


def test_pearson_known_values():
    assert C.pearson([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)
    assert C.pearson([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    # cov=4.0, va=vb=sqrt(5) -> 4/5 = 0.8 exactly
    assert C.pearson([1, 2, 3, 4], [1, 3, 2, 4]) == pytest.approx(0.8)


def test_pearson_zero_std_is_nan():
    import math
    assert math.isnan(C.pearson([1, 1, 1], [1, 2, 3]))


# ---------------- build_macro correlations ----------------
def test_build_macro_correlations_exact():
    btc = [100, 110, 104.5, 125.4]              # returns [0.1, -0.05, 0.2]
    nq = [20000, 22000, 20900, 25080]           # same returns -> corr +1.00
    dxy = [100, 90, 94.5, 75.6]                 # negated returns -> corr -1.00
    out = C.build_macro(btc, nq, dxy, [], NOW)
    assert out["corr_nq"] == 1.0
    assert out["corr_dxy"] == -1.0
    assert out["events"] is None


def test_build_macro_corr_none_on_constant_series():
    btc = [100, 110, 104.5, 125.4]
    flat = [50, 50, 50, 50]                     # zero-variance returns -> nan -> None
    out = C.build_macro(btc, flat, [], [], NOW)
    assert out["corr_nq"] is None
    assert out["corr_dxy"] is None              # empty dxy series -> None, no crash


# ---------------- build_macro events ----------------
def _events():
    return [
        {"title": "Retail Sales m/m", "country": "USD",
         "date": "2026-07-22T14:00:00-04:00", "impact": "Medium",
         "forecast": "0.5%", "previous": ""},                 # kept -> 18:00 UTC, cons only
        {"title": "Unemployment Claims", "country": "USD",
         "date": "2026-07-23T08:30:00-04:00", "impact": "High",
         "forecast": "211K", "previous": "208K"},             # kept -> 12:30 UTC, cons+prior
        {"title": "ECB Rate", "country": "EUR",
         "date": "2026-07-22T08:00:00-04:00", "impact": "High",
         "forecast": "", "previous": ""},                     # non-USD -> dropped
        {"title": "Fed Speak Minor", "country": "USD",
         "date": "2026-07-22T10:00:00-04:00", "impact": "Low",
         "forecast": "", "previous": ""},                     # Low impact -> dropped
        {"title": "Old CPI", "country": "USD",
         "date": "2026-07-20T08:30:00-04:00", "impact": "High",
         "forecast": "", "previous": ""},                     # past -> dropped
        {"title": "Far NFP", "country": "USD",
         "date": "2026-07-26T12:00:00-04:00", "impact": "High",
         "forecast": "", "previous": ""},                     # > now+72h -> dropped
        {"title": "Broken Date", "country": "USD",
         "date": "garbage", "impact": "High",
         "forecast": "", "previous": ""},                     # unparseable -> skipped, no crash
    ]


def test_build_macro_events_filter_and_format():
    out = C.build_macro([1, 2], [1, 2], [1, 2], _events(), NOW)
    assert out["events"] == (
        "Jul 22 18:00 UTC Retail Sales m/m (cons 0.5%); "
        "Jul 23 12:30 UTC Unemployment Claims (cons 211K, prior 208K)"
    )


def test_build_macro_events_none_when_all_filtered():
    only_dropped = [_events()[2], _events()[3], _events()[4]]   # EUR / Low / past
    out = C.build_macro([1, 2], [1, 2], [1, 2], only_dropped, NOW)
    assert out["events"] is None


def test_build_macro_naive_datetime_excluded_determinism():
    # Naive (offset-less) datetime should be excluded to avoid non-deterministic .astimezone()
    events = [
        {"title": "Naive Event", "country": "USD",
         "date": "2026-07-23T08:30:00", "impact": "High",
         "forecast": "211K", "previous": "208K"},             # naive -> skipped
        {"title": "Valid Event", "country": "USD",
         "date": "2026-07-23T08:30:00-04:00", "impact": "High",
         "forecast": "211K", "previous": "208K"},             # valid -> kept
    ]
    out = C.build_macro([1, 2], [1, 2], [1, 2], events, NOW)
    # Should only include the valid event
    assert "Valid Event" in out["events"]
    assert "Naive Event" not in out["events"]


# ---------------- build_stablecoins ----------------
def _hist():
    rows = [{"totalCirculating": {"peggedUSD": 150e9}} for _ in range(31)]
    rows[0]["totalCirculating"]["peggedUSD"] = 100e9     # history[-31] = d30
    rows[23]["totalCirculating"]["peggedUSD"] = 200e9    # history[-8]  = d7
    rows[30]["totalCirculating"]["peggedUSD"] = 250e9    # history[-1]  = cur
    return rows


def test_build_stablecoins_exact():
    out = C.build_stablecoins(_hist())
    assert out == {
        "total_usd": 250000000000,
        "change_7d_pct": 25.0,     # 100*(250/200-1)
        "change_30d_pct": 150.0,   # 100*(250/100-1)
    }


def test_build_stablecoins_short_history_none():
    assert C.build_stablecoins([{"totalCirculating": {"peggedUSD": 1e9}}] * 30) is None
    assert C.build_stablecoins([]) is None
