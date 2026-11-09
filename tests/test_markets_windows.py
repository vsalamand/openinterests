"""MARKETS' WINDOWS, ONE DEFINITION (cadrage `openinterests-reviews/50-markets-global-filters`, D1 and D5 validated by
Vincent on 2026-11-09; lot L2, no interface): « 4h » is the last 4 hours — every change and every sum of Markets over
the last N closed hours (1h, 4h, 24h, 7d), from the 1h candles the pass already keeps (Hyperliquid's) and the 1h rows it
already reads (Binance's spot and USDⓈ-M), longer reads, no new request; the CVD Spot % a ratio (Σ delta ÷ Σ volume),
never a sum of hourly ratios; Volume Perps $ (Hyperliquid's 24h itself, else its 1h candles) and Volume Spot $ beside
it; an hour missing makes the value absent with its reason, never a shorter window. The strategies keep their own."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import columns
from openinterests.research.strategies import markets_facts as mf

from tests.test_markets_facts import NOW, Reader, perps_rows, series, spot_rows

H = 3_600_000
END = NOW // H * H


def read_all(tmp_path, *, spot=spot_rows, perps=perps_rows, read=None):
    read = read or Reader()
    r, p = mf.reading(tmp_path, "AVAX", now_ms=NOW, read=read, daily_read=read, spot_rows=spot, perps_rows=p_or(perps))
    return mf.facts_of(r, p), r


def p_or(perps):
    return perps


def last(rows, n):
    return rows[-n:]


@pytest.mark.parametrize("w,n", [("1h", 1), ("4h", 4), ("24h", 24), ("7d", 168)])
def test_a_change_is_over_the_last_n_closed_hours(tmp_path, w, n):
    (got, why), _r = read_all(tmp_path)
    c1 = series("1h", n=mf.KEEP, end=NOW)
    assert D(got["price_change"][w]) == (c1[-1]["c"] / c1[-1 - n]["c"] - 1) * 100
    vol = lambda ks: sum((k["v"] * k["c"] for k in ks), D(0))      # noqa: E731
    assert D(got["volume_change"][w]) == (vol(c1[-n:]) / vol(c1[-2 * n:-n]) - 1) * 100
    if w != "24h":                                                    # 24h is Hyperliquid's own, from the capture
        assert D(got["volume_usd"][w]) == vol(c1[-n:])


def test_the_strategies_keep_their_own_price_change(tmp_path):
    """« 4h » in Markets is the last 4 hours; the Builder's 4h stays its last closed 4h candle — two definitions on
    purpose (D5: the strategies keep theirs)."""
    (got, _why), r = read_all(tmp_path)
    from openinterests.research.strategies import evaluate as ev
    v = ev.judge({"element": "m.change", "comparison": "above", "values": ["-1e30"], "params": {"window": "4h"}}, r)
    c4 = series("4h", end=NOW)
    assert D(v.value) == c4[-1]["c"] / c4[-2]["c"] - 1                  # the Builder: unchanged


@pytest.mark.parametrize("w,n", [("1h", 1), ("4h", 4), ("24h", 24), ("7d", 168)])
def test_spot_and_perps_over_the_last_n_closed_hours(tmp_path, w, n):
    (got, _why), r = read_all(tmp_path)
    rows = r.spot["1h"]
    hours = [END - (i + 1) * H for i in range(n)]
    before = [END - (n + i + 1) * H for i in range(n)]
    qv = lambda ts: sum((rows[t][1] for t in ts), D(0))               # noqa: E731
    assert D(got["volume_spot"][w]) == qv(hours)
    assert D(got["spot_cvd"][w]) == sum(rows[t][2] for t in hours)
    assert D(got["spot_volume_change"][w]) == (qv(hours) / qv(before) - 1) * 100
    #: A RATIO, NEVER A SUM OF RATIOS (ChatGPT's review): Σ delta ÷ Σ volume of the same hours
    assert D(got["spot_cvd_pct"][w]) == sum(rows[t][2] for t in hours) / qv(hours) * 100
    assert D(got["cvd_perps"][w]) == 20 * n


def test_the_cvd_spot_share_is_not_a_sum_of_hourly_shares(tmp_path):
    """+100 $ of CVD on 100 $ of volume, then 0 on 900 $: 10 % over the two hours, not 100 %."""
    def two(coin, interval, start, end):
        rows = {t: (D(0), D(1000), D(0)) for t in range(start // H * H, end // H * H, H)}
        rows[END - 2 * H], rows[END - H] = (D(0), D(100), D(100)), (D(0), D(900), D(0))
        return rows
    (got, _why), _r = read_all(tmp_path, spot=two)
    #: the last hour alone: 0 %; the last 4: 100 ÷ (100 + 900 + 2 × 1000)
    assert D(got["spot_cvd_pct"]["1h"]) == 0
    assert D(got["spot_cvd_pct"]["4h"]) == D(100) / D(3000) * 100


def test_an_hour_missing_makes_the_value_absent_never_a_shorter_window(tmp_path):
    def holed(coin, interval, start, end):
        rows = spot_rows(coin, interval, start, end)
        rows.pop(END - 3 * H)
        return rows
    (got, why), _r = read_all(tmp_path, spot=holed)
    assert "1h" in got["volume_spot"] and "4h" not in got["volume_spot"] and why["volume_spot|4h"]
    assert "4h" not in got["spot_cvd_pct"] and "24h" not in got["spot_cvd"]


def test_longer_reads_no_new_request(tmp_path):
    """Spot volume % 7d compares two weeks: the spot 1h rows over 15 days (360 rows, one request); the USDⓈ-M 1h rows
    over 8 days (192, one request; the 4h read is gone); the 1h candles kept: 340, two weeks and some."""
    calls = []

    def spot(coin, interval, start, end):
        calls.append(("spot", interval, (end - start) // H))
        return spot_rows(coin, interval, start, end)

    def perps(coin, interval, start, end):
        calls.append(("perps", interval, (end - start) // H))
        return perps_rows(coin, interval, start, end)
    read_all(tmp_path, spot=spot, perps=perps)
    assert ("spot", "1h", 15 * 24) in calls and ("perps", "1h", 8 * 24) in calls
    assert [c for c in calls if c[0] == "perps"] == [("perps", "1h", 8 * 24)]
    assert mf.KEEP >= 2 * 168 + 1


def test_markets_offers_the_windows_and_the_two_volumes(tmp_path):
    for m in ("price_change", "volume_change", "spot_volume_change", "spot_cvd", "spot_cvd_pct", "cvd_perps",
              "volume_usd", "volume_spot", "oi_change"):
        assert {"1h", "4h", "24h", "7d"} <= set(columns.METRICS[m]["windows"]), m
    assert columns.METRICS["volume_usd"]["name"] == "Volume Perps $" and columns.METRICS["volume_usd"]["source"] == "Hyperliquid"
    assert columns.METRICS["volume_spot"]["name"] == "Volume Spot $" and columns.METRICS["volume_spot"]["source"] == "Binance"


def test_volume_perps_24h_is_hyperliquid_s_own_the_others_the_pass_s():
    from tests.test_markets_columns import BASES, CAP, FACTS
    facts = dict(FACTS, markets=dict(FACTS["markets"], BTC=dict(FACTS["markets"]["BTC"], volume_usd={"4h": "700000000"},
                                                                 volume_spot={"24h": "1100000000"})))
    t = columns.facts(CAP, BASES, facts)
    assert columns.value(t["BTC"], "volume_usd", "24h") == D("3000000000")     # the capture's dayNtlVlm
    assert columns.value(t["BTC"], "volume_usd", "4h") == D("700000000")
    assert columns.value(t["BTC"], "volume_spot", "24h") == D("1100000000")
    assert columns.value(t["SUI"], "volume_usd", "4h") is None                  # not read: absent, never 0
    assert columns.value_text("volume_usd", D("3000000000")) == "$3.0B" and columns.tone("volume_usd", D(1)) == ""


def test_open_interest_change_over_seven_days_from_the_capture_a_week_before():
    from tests.test_markets_columns import CAP
    week = {"BTC": ["20000", "90000", "90000", "0.00001", "1"]}
    t = columns.facts(CAP, {"7d": week})
    assert t["BTC"]["oi_change"]["7d"] == (D("30000") / D("20000") - 1) * 100
    assert columns.WINDOW_MS["7d"] == 7 * 24 * H
