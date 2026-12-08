"""VOLUME × AND THE PERPS CVD'S SHARE (metrics mandate, revision 3, §1.3 and §1.2), on series written by hand.

Volume × in 1h, 4h and 24h: each closed hour of the window against the median of the same UTC hour on the days of the
same kind AS THAT HOUR (Monday to Friday, or Saturday and Sunday), among the 13 days before; the sum of the hours over
the sum of their usuals. In 7d: the last 168 closed hours over the median of the 12 closed 7-day blocks before (Daily
candles). Absent when an hour is missing, when an hour has fewer than 3 comparables, when the usuals sum to zero, under
6 blocks. The CVD Perps' share: Σ delta ÷ Σ volume of the same Binance USDⓈ-M hours."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.market import binance
from openinterests.ideas.strategies import evaluate as ev
from openinterests.market import markets_facts as mf

H, DAY = 3_600_000, 86_400_000
#: A MONDAY 00:00 UTC (1970-01-05 was one): the weeks below start there
MONDAY = (1_793_000_000_000 // (7 * DAY)) * 7 * DAY + 4 * DAY


def weekend(t):
    return (t // DAY + 3) % 7 >= 5


def hourly(end, n=mf.KEEP, *, weekday=100, weekend_=10, bump=None):
    """The last `n` closed 1h candles before `end`: close 1, volume 100 on a weekday hour and 10 on a weekend hour —
    a constant rhythm —; `bump`: {open time: factor}."""
    last = end // H * H - H
    out = []
    for i in range(n):
        t = last - (n - 1 - i) * H
        v = D(weekend_ if weekend(t) else weekday) * D(str((bump or {}).get(t, 1)))
        out.append({"t": t, "o": D(1), "h": D(1), "l": D(1), "c": D(1), "v": v})
    return out


def daily(end, n=120):
    """Closed Daily candles before `end` with the same rhythm: 2 400 a weekday, 240 a weekend day."""
    last = end // DAY * DAY - DAY
    return [{"t": last - (n - 1 - i) * DAY, "o": D(1), "h": D(1), "l": D(1), "c": D(1),
             "v": D(240 if weekend(last - (n - 1 - i) * DAY) else 2400)} for i in range(n)]


def reading(end, c1, d=None):
    return ev.Reading(coin="AVAX", signal_candle_ms=end // (4 * H) * 4 * H - 4 * H, at_ms=end, daily=d or "not read",
                      four_hours="not read", candles={"1h": c1, "12h": "not read"}, spot={"1h": "not read"},
                      closed_at_ms=end // H * H)


def test_a_constant_rhythm_is_one_at_every_hour_of_a_week_weekend_changes_included():
    """THE MANDATE'S TEST (§3): 100 a weekday hour, 10 a weekend hour → 1.0× at every hour of a whole week, Friday to
    Saturday and Sunday to Monday included, in 1h, 4h and 24h — the former definition gave 13× early on a Saturday."""
    for k in range(7 * 24 + 1):
        end = MONDAY + 7 * DAY + k * H + 30 * 60_000
        got, why = mf.facts_of(reading(end, hourly(end)))
        for w in ("1h", "4h", "24h"):
            assert D(got["volume_x"][w]) == 1, (k, w, why.get(f"volume_x|{w}"))


def test_c13_the_spot_volume_against_its_usual_the_same_rule_on_binance_spot_s_hours():
    """Framing 88, C13 (Vincent, 2026-12-08): Vol Spot says its volume against its usual, as Vol Perps — `volume_x` on
    Binance spot's 1h quote volume, in 1h, 4h and 24h (the 15 days of spot hours kept); in 7d, `volume_x_week` on the
    spot's Daily quote volume, which Markets' reading reads from the same source and pair as its hours."""
    end = MONDAY + 9 * DAY + 15 * H + 30 * 60_000                 # a Wednesday, 15:30 UTC
    last = end // H * H - H
    rows = {k["t"]: (D(0), k["v"] * (3 if k["t"] == last else 1), D(0)) for k in hourly(end, n=mf.SPOT_DAYS * 24)}
    days = {k["t"]: (D(0), k["v"], D(0)) for k in daily(end)}
    asked = []

    def spot_rows(coin, iv, start, stop):
        asked.append((iv, (stop - start) // DAY))
        return {"1h": rows, "1d": days}[iv]
    r = ev.Reading(coin="AVAX", signal_candle_ms=end // (4 * H) * 4 * H - 4 * H, at_ms=end, daily="not read",
                   four_hours="not read", candles={"1h": hourly(end), "12h": "not read"}, spot={"1h": rows},
                   closed_at_ms=end // H * H)
    seen = mf.markets_reading(r, "AVAX", spot_rows, now_ms=end)
    assert asked == [("1d", mf.SPOT_WEEKS_DAYS)] and r.spot == {"1h": rows}      # the ideas' reading never holds it
    got, why = mf.facts_of(seen)
    assert D(got["spot_volume_x"]["1h"]) == 3 and D(got["spot_volume_x"]["4h"]) == D(600) / D(400)
    #: 7D: the last 168 hours (one hour three times its usual) over the median of the 12 weeks of Daily before
    week = D(5 * 2400 + 2 * 240)
    assert D(got["spot_volume_x"]["7d"]) == ((week + 200) / week).quantize(D("0.001"))
    #: NO SPOT DAILY: no 7d, its reason said
    got, why = mf.facts_of(r)
    assert "7d" not in got["spot_volume_x"] and why["spot_volume_x|7d"]
    #: NO SPOT HOURS: absent, with its reason
    got, why = mf.facts_of(reading(end, hourly(end)))
    assert "spot_volume_x" not in got and why["spot_volume_x|1h"]


def test_the_spot_s_daily_candles_are_read_once_a_utc_day_per_market(tmp_path):
    """The review of 9661b0df: one Binance request more per market (1.1 s measured) at every hourly pass, already at 54
    of its 59 minutes — the Daily candles read at a market's first pass of the day, kept until the next; a read that
    fails kept never; the hours read at every pass."""
    end = MONDAY + 9 * DAY + 15 * H + 30 * 60_000
    asked = []

    def rows(coin, iv, start, stop):
        asked.append((coin, iv, stop // DAY))
        if coin == "BAD":
            raise binance.Unavailable("Binance spot BADUSDT klines not served (OSError)")
        return {stop // DAY * DAY - DAY: (D(0), D("12.5"), D(0))}
    read = mf.spot_daily_kept(tmp_path, rows)
    for t in (end, end + H, end + 2 * H):
        assert read("AVAX", "1d", t - 92 * DAY, t) == {end // DAY * DAY - DAY: (D(0), D("12.5"), D(0))}
        read("AVAX", "1h", t - 15 * DAY, t)
    assert [a for a in asked if a[1] == "1d"] == [("AVAX", "1d", end // DAY)]
    assert len([a for a in asked if a[1] == "1h"]) == 3
    #: THE NEXT UTC DAY, READ AGAIN
    read("AVAX", "1d", end + DAY - 92 * DAY, end + DAY)
    assert asked[-1] == ("AVAX", "1d", end // DAY + 1)
    #: A FAILED READ, NEVER KEPT
    for _ in range(2):
        with pytest.raises(binance.Unavailable):
            read("BAD", "1d", end - 92 * DAY, end)
    assert [a[0] for a in asked].count("BAD") == 2


def test_an_hour_twice_as_busy_as_its_usual_is_two_and_its_window_weighs_it():
    end = MONDAY + 9 * DAY + 15 * H + 30 * 60_000                 # a Wednesday, 15:30 UTC
    last = end // H * H - H
    got, _ = mf.facts_of(reading(end, hourly(end, bump={last: 2})))
    assert D(got["volume_x"]["1h"]) == 2
    assert D(got["volume_x"]["4h"]) == D(500) / D(400)            # one hour of four doubled
    #: ITS USUAL IS THE OTHER DAYS', never its own: the bumped hour sits in no comparable set of this window


def test_the_usual_is_the_median_of_the_same_hour_on_days_of_the_same_kind():
    """A Saturday hour against the weekend days of the 13 before (three comparables), never the weekdays."""
    end = MONDAY + 12 * DAY + 10 * H + 30 * 60_000                # a Saturday, 10:30 UTC
    last = end // H * H - H
    same = [last - d * DAY for d in range(1, 14) if weekend(last - d * DAY)]
    assert len(same) == 3
    bump = dict(zip(same, (1, 2, 50)))                            # its usual: median of 10, 20, 500 → 20
    got, _ = mf.facts_of(reading(end, hourly(end, bump=bump)))
    assert D(got["volume_x"]["1h"]) == D(10) / D(20)
    #: KEPT WITH THREE DECIMALS: 10 / 30 is 0.333
    bump = dict(zip(same, (1, 3, 50)))
    got, _ = mf.facts_of(reading(end, hourly(end, bump=bump)))
    assert got["volume_x"]["1h"] == "0.333"


@pytest.mark.parametrize("case", ["hour missing", "two comparables", "no usual"])
def test_volume_x_absent_with_its_reason(case):
    end = MONDAY + 12 * DAY + 10 * H + 30 * 60_000                # a Saturday: three comparables at best
    c1 = hourly(end)
    if case == "hour missing":
        c1 = [k for k in c1 if k["t"] != end // H * H - 3 * H]
    elif case == "two comparables":
        c1 = hourly(end, n=24 + 5 * 24)                           # five days back: a Saturday hour has one
    else:
        c1 = hourly(end, weekend_=0)
    got, why = mf.facts_of(reading(end, c1))
    w = "4h" if case == "hour missing" else "1h"
    assert w not in got.get("volume_x", {}) and why[f"volume_x|{w}"]
    if case == "hour missing":
        assert "1h" in got["volume_x"]                            # the last hour itself is read


def test_volume_x_over_7d_is_the_last_week_against_the_median_of_twelve_weeks_before():
    end = MONDAY + 30 * DAY + 13 * H + 30 * 60_000
    got, why = mf.facts_of(reading(end, hourly(end), daily(end)))
    assert D(got["volume_x"]["7d"]) == 1, why
    #: TWICE THE USUAL WEEK: every hour of the last 168 doubled
    last = end // H * H - H
    twice = {last - i * H: 2 for i in range(168)}
    got, _ = mf.facts_of(reading(end, hourly(end, bump=twice), daily(end)))
    assert D(got["volume_x"]["7d"]) == 2
    #: UNDER SIX WEEKS BEFORE, absent; Daily not read, absent with its reason
    got, why = mf.facts_of(reading(end, hourly(end), daily(end, n=7 * 5 + 8)))
    assert "7d" not in got.get("volume_x", {}) and why["volume_x|7d"]
    got, why = mf.facts_of(reading(end, hourly(end)))
    assert "7d" not in got.get("volume_x", {}) and why["volume_x|7d"] == "not read"


def test_the_perps_cvd_share_is_a_ratio_of_sums_never_a_mean_of_shares():
    end = MONDAY + 9 * DAY + 15 * H + 30 * 60_000
    last = end // H * H - H
    #: hour by hour: −10 on 100, then +30 on 1 000 → the 2h share is 20 / 1 100, not the mean of −10 % and +3 %
    rows = {last - i * H: (D(1), D(1000)) for i in range(200)}
    rows[last] = (D(-10), D(100))
    rows[last - H] = (D(30), D(1000))
    got, why = mf.facts_of(reading(end, hourly(end)), {"1h": rows})
    assert D(got["cvd_perps"]["1h"]) == -10 and D(got["cvd_perps_pct"]["1h"]) == D(-10)
    four = [last - i * H for i in range(4)]
    assert D(got["cvd_perps_pct"]["4h"]) == sum(rows[t][0] for t in four) / sum(rows[t][1] for t in four) * 100
    #: THE CVD WITHOUT ITS VOLUME (a former reader): the CVD read, its share absent, said
    got, why = mf.facts_of(reading(end, hourly(end)), {"1h": {t: v[0] for t, v in rows.items()}})
    assert "cvd_perps_pct" not in got and why["cvd_perps_pct|24h"]


def test_the_usdm_read_gives_delta_and_volume_from_one_request():
    """`r[7]` is the quote volume, `r[10]` the taker buy quote volume: the delta 2 × taker buy − volume, as before."""
    calls = []

    def get(url):
        calls.append(url)
        t = MONDAY
        return [[t, "1", "1", "1", "1", "5", t + H - 1, "1000", 9, "3", "600", "0"],
                [t + H, "1", "1", "1", "1", "5", t + 2 * H - 1, "200", 9, "1", "50", "0"]]
    got = mf.usdm_rows("BTC", "1h", MONDAY - 8 * DAY, MONDAY + 2 * H, get=get)
    assert got == {MONDAY: (D(200), D(1000)), MONDAY + H: (D(-100), D(200))}
    assert len(calls) == 1 and "fapi/v1/klines" in calls[0]
    assert {t: v[0] for t, v in got.items()} == binance.deltas_usd("BTC", "1h", MONDAY - 8 * DAY, MONDAY + 2 * H,
                                                                     get=get)
    with pytest.raises(binance.Unavailable):
        mf.usdm_rows("NOPEXYZ", "1h", 0, H, get=get)
