"""THE PRE-ORDER REVIEW'S MARKET MAP (epic-pre-order-review, S1.2; technical design 2.0.0, AD-64, AD-65, AD-70; contract
`market_map`): pure over the series as of its close, every notion the product's own (the key levels, `sweep.pivots`,
the history's state names, the Volatility tile's figure), each series with its state (AT-17)."""
from __future__ import annotations

import ast
import random
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.account import context
from openinterests.ideas import indicators
from openinterests.market import interpretation, readings
from openinterests.preorder import map as pm
from openinterests.preorder import rules

H, H4, DAY = pm.H, pm.H4, pm.DAY
#: MONDAY 2026-12-14, 10:00 UTC: the close every map here is built at
MONDAY = int(datetime(2026, 12, 14, tzinfo=timezone.utc).timestamp() * 1000)
CLOSE = MONDAY + 10 * H
SRC = Path(__file__).resolve().parents[1] / "src" / "openinterests" / "preorder"


def _c(t, o, h, l, c, v="1"):  # noqa: E741
    return {"t": t, "o": D(str(o)), "h": D(str(h)), "l": D(str(l)), "c": D(str(c)), "v": D(str(v))}


def walk(n: int, step: int, end: int, *, seed: int, start: str = "100") -> list:
    """`n` closed candles of `step` ending at `end` (the last closes at `end`), a seeded random walk."""
    rnd = random.Random(seed)
    px, out = D(start), []
    for i in range(n):
        t = end - (n - i) * step
        move = D(rnd.randint(-150, 150)) / 100
        o, c = px, max(D("1"), px + move)
        h = max(o, c) + D(rnd.randint(0, 80)) / 100
        lo = min(o, c) - D(rnd.randint(0, 80)) / 100
        out.append(_c(t, o, h, lo, c, rnd.randint(1, 50)))
        px = c
    return out


def series(**over) -> dict:
    s = {"1h": walk(721, H, CLOSE, seed=1), "4h": walk(340, H4, CLOSE // H4 * H4, seed=2),
         "1d": walk(800, DAY, CLOSE // DAY * DAY, seed=3), "events": [],
         "funding": {"paid": {CLOSE: D("0.0000125")}, "in_force": {CLOSE: D("0.000013")}},
         "btc": {"4h": walk(340, H4, CLOSE // H4 * H4, seed=4), "1d": walk(800, DAY, CLOSE // DAY * DAY, seed=5)},
         "sessions": False}
    s.update(over)
    return s


# -- the ATR's history -------------------------------------------------------------------------------------------------

def test_atr_series_ends_on_atr_last_over_the_same_candles():
    cs = walk(300, H, CLOSE, seed=7)
    got = indicators.atr_series(cs, 14)
    assert got[-1] == indicators.atr_last(cs, 14)
    assert got[0] == indicators.atr_last(cs[:15], 14) and len(got) == len(cs) - 14


def test_the_1h_atr_median_is_over_the_kept_hours_never_a_shorter_window():
    hours = walk(721, H, CLOSE, seed=8)
    import statistics
    assert pm.atr_median(hours) == statistics.median(indicators.atr_series(hours, 14))
    assert pm.atr_median(hours[1:]) is None


# -- the pivots (AD-64) ------------------------------------------------------------------------------------------------

def test_a_strict_pivot_low_is_under_two_closed_candles_each_side_and_unswept():
    t = CLOSE - 10 * H
    cs = [_c(t, 10, 11, 9, 10), _c(t + H, 10, 11, 8, 10), _c(t + 2 * H, 10, 11, 7, 10),   # 7: the pivot low
          _c(t + 3 * H, 10, 11, 8, 10), _c(t + 4 * H, 10, 11, 9, 10), _c(t + 5 * H, 10, 11, 9, 10)]
    got = [p for p in pm.pivots(cs, D("1")) if p["side"] == "low"]
    assert got == [{"side": "low", "price": "7", "open_ms": t + 2 * H, "equal_with": None}]
    #: AN EQUAL NEIGHBOUR IS NOT STRICT: the low of 7 beside another 7 is no pivot
    flat = [dict(k) for k in cs]
    flat[3]["l"] = D("7")
    assert [p for p in pm.pivots(flat, D("1")) if p["side"] == "low"] == []
    #: SWEPT: a later candle's low under it
    swept = cs + [_c(t + 6 * H, 10, 11, D("6.9"), 10)]
    assert [p for p in pm.pivots(swept, D("1")) if p["price"] == "7"] == []


def test_two_pivot_lows_within_a_tenth_of_the_1h_atr_are_equal_lows():
    t = CLOSE - 20 * H

    def dip(at, low):
        return [_c(at, 10, 11, 9, 10), _c(at + H, 10, 11, D("8.5"), 10), _c(at + 2 * H, 10, 11, low, 10),
                _c(at + 3 * H, 10, 11, D("8.5"), 10), _c(at + 4 * H, 10, 11, 9, 10)]
    cs = dip(t, D("7.00")) + dip(t + 5 * H, D("7.05"))
    lows = [p for p in pm.pivots(cs, D("1")) if p["side"] == "low"]
    assert [(p["price"], p["equal_with"]) for p in lows] == [("7.00", t + 7 * H), ("7.05", t + 2 * H)]
    #: AN ATR OF 0.4: the tolerance 0.04 does not reach 0.05
    assert [p["equal_with"] for p in pm.pivots(cs, D("0.4")) if p["side"] == "low"] == [None, None]
    assert rules.EQUAL_ATR_1H == D("0.1") and rules.PIVOT_STRENGTH == 2 and rules.PIVOT_BACK == 72


def test_pivots_are_looked_for_in_the_last_72_closed_candles_only():
    cs = walk(200, H, CLOSE, seed=9)
    assert {p["open_ms"] for p in pm.pivots(cs, D("1"))} <= {k["t"] for k in cs[-72:]}


def test_the_72_hours_extremes_are_the_candles_even_in_the_window_s_first_ones():
    """The « 3-day » high or low is read on the 72 candles the pivots are read in, never among the pivots: a high in
    the window's first candle is no pivot and still the extreme (review of 71b1a348)."""
    cs = walk(200, H, CLOSE, seed=9)
    cs[-72] = dict(cs[-72], h=D("1000"))
    cs[-73] = dict(cs[-73], h=D("2000"), l=D("0.5"))           # out of the window
    got = pm.extremes(cs)
    assert got == {"high": "1000", "low": str(min(k["l"] for k in cs[-72:]))}
    assert all(p["price"] != "1000" for p in pm.pivots(cs, D("1")))
    assert pm.extremes([]) is None
    assert pm.build("ETH", CLOSE, series())["extremes_72h"] == pm.extremes(
        [k for k in series()["1h"] if k["t"] + H <= CLOSE])


# -- the key levels (AD-65) --------------------------------------------------------------------------------------------

def _daily_for_levels():
    """Daily candles to Sunday 13: yesterday 90 to 110 (yesterday's and last week's extremes), the months before wider."""
    out = []
    for i in range(70, 0, -1):
        lo, hi = ("90", "110") if i == 1 else ("95", "105") if i <= 14 else ("70", "130")
        out.append(_c(MONDAY - i * DAY, 100, hi, lo, 100))
    return out


def test_levels_are_detects_swept_by_an_hour_of_their_period_and_reclaimed_by_its_event():
    daily = _daily_for_levels()
    hours = [_c(MONDAY + i * H, 100, 101, 99, 100) for i in range(10)]
    hours[3] = _c(MONDAY + 3 * H, 100, 101, D("89.5"), 100)        # a wick under PDL (90), closed back above
    got = {x["name"]: x for x in pm.levels(daily, hours, [], CLOSE)}
    assert got["PDL"] == {"name": "PDL", "price": "90", "swept": True, "reclaimed": False}
    assert got["PDH"]["swept"] is False and got["PDH"]["price"] == "110"
    reclaim = {"kind": "reclaim", "close_ms": MONDAY + 4 * H, "levels": [{"name": "PDL", "price": "90"}]}
    assert {x["name"]: x["reclaimed"] for x in pm.levels(daily, hours, [reclaim], CLOSE)}["PDL"] is True
    #: AN EVENT OF THE DAY BEFORE IS ANOTHER PERIOD'S
    old = dict(reclaim, close_ms=MONDAY - 2 * H)
    assert {x["name"]: x["reclaimed"] for x in pm.levels(daily, hours, [old], CLOSE)}["PDL"] is False
    #: NO EVENTS READ: reclaimed unknown, never False
    assert {x["name"]: x["reclaimed"] for x in pm.levels(daily, hours, "not read", CLOSE)}["PDL"] is None


def test_the_map_carries_detects_level_events_of_the_last_24_hours():
    evs = [{"kind": "break_hold", "close_ms": CLOSE - 3 * H, "levels": [{"name": "PDL", "price": "90"}]},
           {"kind": "reclaim", "close_ms": CLOSE - 25 * H, "levels": [{"name": "PWL", "price": "90"}]},
           {"kind": "funding_flip", "close_ms": CLOSE - H, "levels": []}]
    assert pm.recent_events(evs, CLOSE) == [{"kind": "break_hold", "level": "PDL", "price": "90",
                                             "close_ms": CLOSE - 3 * H}]


# -- the states, as the history names them -----------------------------------------------------------------------------

def _rows(cs):
    return {"rows": [[k["t"], str(k["o"]), str(k["h"]), str(k["l"]), str(k["c"]), str(k["v"])] for k in cs]}


@pytest.mark.parametrize("seed", [11, 12, 13])
def test_the_4h_and_daily_states_are_the_ones_the_history_names_at_that_instant(seed):
    s = series(**{"4h": walk(340, H4, CLOSE // H4 * H4, seed=seed), "1d": walk(800, DAY, CLOSE // DAY * DAY,
                                                                              seed=seed + 100)})
    m = pm.build("SOL", CLOSE, s)
    market = context._Market({"candles": {"SOL": {"1d": _rows(s["1d"]), "4h": _rows(s["4h"])}}}, "SOL")
    for side, key in (("Long", "long"), ("Short", "short")):
        names = context._state_names({"side": side, "coin": "SOL"}, market, False, CLOSE)
        assert names["daily"][0] == m["state"]["1d"][key]
        assert names["h4"][0] == m["state"]["4h"][key]
    day = interpretation.market_state("SOL", s["1d"], at_ms=CLOSE, sessions=False)
    assert m["state"]["1d"]["name"] == day["state"] and m["state"]["1d"]["adx"] == day["obs"]["adx"]


def test_btcs_state_is_its_own_series_read_the_same_way():
    s = series()
    m = pm.build("SOL", CLOSE, s)
    assert m["btc_state"] == pm.states("BTC", s["btc"]["1d"], s["btc"]["4h"], CLOSE, False)
    assert pm.build("BTC", CLOSE, s)["btc_state"] == pm.build("BTC", CLOSE, s)["state"]


def test_a_market_whose_type_is_not_read_has_no_state():
    m = pm.build("xyz:META", CLOSE, series(sessions=None))
    assert m["state"]["1d"]["name"] is None and m["state"]["1d"]["why"] == "market categories not read"


# -- the tile's figures (AD-70) ----------------------------------------------------------------------------------------

def test_the_volatility_figure_is_the_tiles_and_the_averages_datas():
    s = series()
    m = pm.build("SOL", CLOSE, s)
    assert D(m["volatility_x_90d"]) == interpretation.volatility_x("SOL", s["1d"], CLOSE)
    names = [a["name"] for a in m["averages"]]
    assert names == [n for n in readings.LEVELS if n in names] and "EMA 20 · 1D" in names and "VWAP 30D" in names


def test_atr_on_each_unit_and_the_week_from_the_days():
    s = series()
    m = pm.build("SOL", CLOSE, s)
    assert D(m["atr"]["1h"]) == indicators.atr_last(s["1h"][-indicators.WINDOW:], 14)
    assert D(m["atr"]["1d"]) == indicators.atr_last(s["1d"][-indicators.WINDOW:], 14)
    assert m["atr"]["4h"] is not None and m["atr"]["1w"] is not None


def test_a_split_market_is_read_from_the_candle_after_its_break_as_markets_reads_it():
    """Review of 38cf7abe: xyz:SNDK split by 8, its VWAP 30D and its ATR mixed two scales."""
    from openinterests.market.series_break import since_break

    def split(cs, at):
        return [dict(k, **{f: k[f] * 8 for f in "ohlc"}) if i < at else k for i, k in enumerate(cs)]
    s = series()
    broken = series(**{"1h": split(s["1h"], 600), "1d": split(s["1d"], 780), "4h": split(s["4h"], 320)})
    m = pm.build("xyz:SNDK", CLOSE, broken)
    hours = since_break("xyz:SNDK", broken["1h"])[0]
    assert len(hours) == 120
    assert D(m["atr"]["1h"]) == indicators.atr_last(hours, 14)
    assert D(m["atr"]["1d"]) == indicators.atr_last(since_break("xyz:SNDK", broken["1d"])[0], 14)
    #: NO AVERAGE OVER TWO SCALES: the VWAP 30D and the SMA 200 need more than the series since the break
    assert {a["name"] for a in m["averages"]} & {"VWAP 30D", "VWAP 7D", "SMA 200 · 1D"} == set()
    assert m["atr1h_median_30d"] is None and m["volatility_x_90d"] is None
    assert all(D(p["price"]) < 200 for p in m["pivots"]["1h"] + m["pivots"]["4h"])


def test_no_daily_candle_of_the_day_before_makes_the_levels_not_read_never_an_empty_list_read():
    """Review of 38cf7abe: `levels_at` None read as « no level in force »."""
    s = series()
    m = pm.build("SOL", CLOSE, series(**{"1d": [k for k in s["1d"] if k["t"] != CLOSE // DAY * DAY - DAY]}))
    assert m["levels"] == [] and m["inputs"][pm.LEVELS]["state"] == "not_read"


def test_a_level_whose_period_starts_before_the_hours_read_is_swept_unknown():
    """Review of 38cf7abe: the month's first hours out of the kept 721."""
    daily = _daily_for_levels()
    hours = [_c(MONDAY + i * H, 100, 101, 99, 100) for i in range(10)]
    got = {x["name"]: x["swept"] for x in pm.levels(daily, hours, [], CLOSE)}
    assert got["PDL"] is False and got["PWL"] is False and got["PML"] is None


# -- as of its close, and each series' state (AT-17) -------------------------------------------------------------------

def test_the_map_reads_nothing_closed_after_its_close():
    s = series()
    later = series(**{"1h": s["1h"] + walk(5, H, CLOSE + 5 * H, seed=99)})
    assert pm.build("SOL", CLOSE, later) == pm.build("SOL", CLOSE, s)


def test_at17_the_1h_candles_two_closes_old_are_not_read_one_close_old_still_read():
    s = series()
    one = pm.build("SOL", CLOSE, series(**{"1h": s["1h"][:-1]}))["inputs"][pm.CANDLES]
    assert one == {"state": "read", "age_s": 3600, "why": None}
    two = pm.build("SOL", CLOSE, series(**{"1h": s["1h"][:-2]}))["inputs"][pm.CANDLES]
    assert two["state"] == "not_read" and two["age_s"] == 7200
    unread = pm.build("SOL", CLOSE, series(**{"1h": "1h candles not read: refused"}))["inputs"][pm.CANDLES]
    assert unread == {"state": "not_read", "age_s": None, "why": "1h candles not read: refused"}


def test_every_series_has_its_state():
    m = pm.build("SOL", CLOSE, series(**S2))
    assert set(m["inputs"]) == {pm.CANDLES, pm.CANDLES_4H, pm.DAILY, pm.FUNDING, pm.LEVELS, pm.BTC, pm.FLOWS,
                                pm.OPEN_INTEREST, pm.PREMIUM, pm.FLOW_HOURS}
    #: S5'S « FLOW HOURS » (design 2.5.0, AD-95): not given here, its own test is `tests/test_preorder_d11.py`
    assert all(x["state"] == "read" for n, x in m["inputs"].items() if n != pm.FLOW_HOURS), m["inputs"]
    assert pm.build("SOL", CLOSE, series(events="Levels not judged"))["inputs"][pm.LEVELS]["state"] == "not_read"
    #: S2'S SERIES NOT GIVEN ARE NOT READ, each with why
    bare = pm.build("SOL", CLOSE, series())["inputs"]
    assert all(bare[n]["state"] == "not_read" and bare[n]["why"] for n in (pm.FLOWS, pm.OPEN_INTEREST, pm.PREMIUM))


# -- S2: flows and positioning (design 2.1.0, AD-72 to AD-75) -----------------------------------------------------------

FLOW_ROW = {"cvd_perps_pct": {"1h": D("-3.1"), "4h": D("1"), "24h": D("0.2"), "7d": D("9")},
            "cvd_perps_volume": {"1h": D("5000000")}, "spot_cvd_pct": {"1h": None},
            "volume_spot": {"1h": D("2000000")}, "spot_cvd_volume": {}, "spot_cvd_source": {"1h": "Binance spot"},
            "price_change": {"1h": D("1")}}
PREMIUMS = [str(D(i) / 100000) for i in range(168)]                        # 0 to 0.00167, one an hour
S2 = {"flow": {"row": FLOW_ROW, "t_ms": CLOSE + 2 * 60_000},
      "oi": {"source": "Hyperliquid", "t_ms": CLOSE - 60_000, "now": "1100", "mark": "150",
             "before": {"1h": "1000", "4h": "1100", "24h": "0"}},
      "premium": {"now": "0.0012", "t_ms": CLOSE - 60_000, "hours": PREMIUMS},
      "perps_market": True, "spot_market": True, "type": "Crypto"}


def test_moves_are_markets_price_change_and_volume_x_on_the_maps_hours():
    from openinterests.market import closed_hours
    hours = series()["1h"]
    got = pm.moves(hours, CLOSE)
    by = {int(k["t"]): k for k in hours}
    for w, n in (("1h", 1), ("4h", 4), ("24h", 24)):
        pct = closed_hours.price_change(by, CLOSE, n)[0]
        assert got[w]["pct"] == str(pct)
        assert got[w]["usd"] == str(by[CLOSE - H]["c"] - by[CLOSE - (n + 1) * H]["c"])
        assert got[w]["volume_x"] == str(closed_hours.volume_x_kept(hours, CLOSE, n)[0])
    #: AN HOUR MISSING DROPS THE WINDOWS IT IS IN, never a shorter one
    holed = [k for k in hours if int(k["t"]) != CLOSE - 3 * H]
    assert set(pm.moves(holed, CLOSE)) == {"1h"}


def test_the_flows_are_the_facts_pass_s_row_on_the_tiles_windows_stale_past_two_hours():
    got, state = pm.flow(S2["flow"], CLOSE, perps=True, spot=True)
    assert got["row"]["cvd_perps_pct"] == {"1h": "-3.1", "4h": "1", "24h": "0.2"} and "price_change" not in got["row"]
    assert got["row"]["spot_cvd_pct"] == {} and state["state"] == "read"
    assert pm.flow({"row": FLOW_ROW, "t_ms": CLOSE - H + 60_000}, CLOSE, perps=True, spot=True)[1]["state"] == "read"
    assert pm.flow({"row": FLOW_ROW, "t_ms": CLOSE - 2 * H}, CLOSE, perps=True, spot=True)[1]["state"] == "not_read"
    assert pm.flow("no row of the facts pass for the coin", CLOSE, perps=True, spot=True)[1]["why"] == \
        "no row of the facts pass for the coin"


def test_the_open_interest_changes_as_the_tile_computes_and_its_dollars_at_the_mark_now():
    got, state = pm.open_interest(S2["oi"], CLOSE)
    #: 1h: 1000 → 1100 is +10 %, $15,000 at 150; 4h unchanged; 24h's base of 0 is no change (`figures.change`)
    assert got["change"] == {"1h": "10.0", "4h": "0"} and got["usd"] == {"1h": "15000", "4h": "0"}
    assert state["state"] == "read" and got["source"] == "Hyperliquid"
    #: THE CAPTURE'S BOUND IS ITS 5 MINUTES: 10 minutes old is not read
    assert pm.open_interest(dict(S2["oi"], t_ms=CLOSE - 10 * 60_000), CLOSE)[1]["state"] == "not_read"


def test_binance_s_history_is_read_the_same_way_its_hour_bound_and_mark_its_dollars_over_contracts():
    rows = [{"t": CLOSE - H * i, "n": D(1000 - i), "usd": D(1000 - i) * 40} for i in range(30)]
    given = pm.binance_oi(rows + [{"t": CLOSE + H, "n": D(1), "usd": D(1)}], CLOSE, "MSTRUSDT")
    assert given["t_ms"] == CLOSE and given["now"] == "1000" and D(given["mark"]) == 40
    assert given["before"] == {"1h": "999", "4h": "996", "24h": "976"} and given["bound_ms"] == H
    got, state = pm.open_interest(given, CLOSE)
    assert got["source"] == "Binance MSTRUSDT" and got["usd"]["4h"] == "160" and state["state"] == "read"
    assert pm.open_interest(dict(given, t_ms=CLOSE - 2 * H), CLOSE)[1]["state"] == "not_read"
    assert "no hour by the close" in pm.binance_oi([], CLOSE, "MSTRUSDT")


def test_the_funding_s_24h_mean_needs_every_rate_paid_of_the_day():
    paid = {CLOSE - i * H: D("0.00001") * (i % 3) for i in range(24)}
    assert pm.funding_mean({"paid": paid}, CLOSE) == sum(paid.values()) / 24
    assert pm.funding_mean({"paid": dict(list(paid.items())[:23])}, CLOSE) is None
    assert pm.funding_mean({"paid": {**paid, CLOSE - 24 * H: D(1)}}, CLOSE) == sum(paid.values()) / 24
    #: THE CLOSE'S OWN RATE IS PAID JUST AFTER IT (review of a9416a64): the 24 up to the newest paid an hour before count
    late = {CLOSE - i * H: D("0.00001") for i in range(1, 25)}
    assert pm.funding_mean({"paid": late}, CLOSE) == D("0.00001")
    assert pm.funding_mean({"paid": {t: x for t, x in late.items() if t < CLOSE - H}}, CLOSE) is None


def test_the_premium_s_tenths_are_over_the_7_days_hours_with_nine_in_ten_of_them():
    import statistics
    got, state = pm.premium(S2["premium"], CLOSE)
    deciles = statistics.quantiles([D(x) for x in PREMIUMS], n=10, method="inclusive")
    assert (got["p90"], got["p10"], got["hours"], got["now"]) == (str(deciles[-1]), str(deciles[0]), 168, "0.0012")
    assert state["state"] == "read"
    #: FEWER THAN NINE IN TEN: no tenth, the fresh « now » kept for D6's floor (review of a9416a64)
    few, state = pm.premium(dict(S2["premium"], hours=PREMIUMS[:150]), CLOSE)
    assert (few["now"], few["p90"], few["p10"]) == ("0.0012", None, None) and "150 hours" in few["why"]
    assert state["state"] == "read"


def test_a_stock_perp_has_no_spot_flow_an_unknown_type_keeps_the_question():
    """`readings.has_pressure`, the Market data column's rule: no spot venue or a type other than Crypto, no spot."""
    assert pm.build("SOL", CLOSE, series(**S2))["spot_market"] is True
    assert pm.build("xyz:MSTR", CLOSE, series(**dict(S2, type="Equity")))["spot_market"] is False
    assert pm.build("SOL", CLOSE, series(**dict(S2, spot_market=False)))["spot_market"] is False
    assert pm.build("SOL", CLOSE, series(**dict(S2, type=None)))["spot_market"] is True


def test_the_funding_in_force_is_the_hours_rate_else_the_last_paid_and_stale_past_two_hours():
    m = pm.build("SOL", CLOSE, series())
    assert m["funding_in_force"] == {"rate": "0.000013", "hour_ms": CLOSE}
    paid = pm.build("SOL", CLOSE, series(funding={"paid": {CLOSE - H: D("0.00001")}, "in_force": {}}))
    assert paid["funding_in_force"] == {"rate": "0.00001", "hour_ms": CLOSE - H}
    assert paid["inputs"][pm.FUNDING]["state"] == "read"
    old = pm.build("SOL", CLOSE, series(funding={"paid": {CLOSE - 2 * H: D("0.00001")}, "in_force": {}}))
    assert old["inputs"][pm.FUNDING]["state"] == "not_read"


def test_the_days_range_is_its_closed_hours():
    hours = series()["1h"]
    today = [k for k in hours if k["t"] >= CLOSE // DAY * DAY]
    m = pm.build("SOL", CLOSE, series())
    assert m["day"] == {"open_ms": CLOSE // DAY * DAY,
                        "range": str(max(k["h"] for k in today) - min(k["l"] for k in today))}


# -- S8: the RSI divergence per unit, the states' DI (design 2.9.0, AD-123) --------------------------------------------

def _facts_pass(s: dict) -> tuple:
    """Markets' facts pass on the map's own candles, read 5 minutes after the close (`markets_facts.facts_of`)."""
    from openinterests.ideas.strategies import evaluate as ev
    from openinterests.market import markets_facts as mf
    at = CLOSE + 5 * 60_000
    r = ev.Reading(coin="ZZZ", signal_candle_ms=at // H4 * H4 - H4, at_ms=at, daily=s["1d"], four_hours=s["4h"],
                   candles={"1h": s["1h"]}, closed_at_ms=at // H * H)
    return mf.facts_of(r)


SIDE = {"bullish": 1, "bearish": -1}


def test_at63_the_facts_pass_s_rsi_div_on_1h_4h_and_1d_is_the_map_s_momentum_side_on_the_same_closed_candles():
    """PO-REQ-114 (AT-63): the alerts read the facts pass's `rsi_div`, the review the map's `momentum`; on the same
    closed candles (200 or more) both are the one detection's side, 0 for none or ended."""
    said = set()
    for seed in range(1, 13):
        s = series(**{"1h": walk(721, H, CLOSE, seed=seed), "4h": walk(340, H4, CLOSE // H4 * H4, seed=seed + 50),
                      "1d": walk(800, DAY, CLOSE // DAY * DAY, seed=seed + 100)})
        m = pm.build("ZZZ", CLOSE, s)
        got, _why = _facts_pass(s)
        for unit, word in (("1h", "1h"), ("4h", "4h"), ("1d", "1D")):
            st = m["momentum"][unit]
            want = 0 if st is None or st["side"] is None or st["ended"] else SIDE[st["side"]]
            assert D(got["rsi_div"][word]) == want, (seed, unit, st)
            said.add(want)
    #: THE FIXTURES HOLD STANDING DIVERGENCES, not only silence
    assert said - {0}


def test_at63_the_daily_not_read_has_its_reason_in_the_facts_pass_and_no_momentum_in_the_map():
    s = series(**{"1d": "candleSnapshot: down"})
    got, why = _facts_pass(s)
    assert "1D" not in got.get("rsi_div", {}) and why["rsi_div|1D"]
    m = pm.build("ZZZ", CLOSE, s)
    assert m["momentum"]["1d"] is None and m["inputs"]["Daily candles"]["state"] == pm.NOT_READ


def test_a_unit_with_under_50_closed_candles_is_not_applicable_never_not_read():
    m = pm.build("ZZZ", CLOSE, series(**{"1d": walk(30, DAY, CLOSE // DAY * DAY, seed=3)}))
    assert m["momentum"]["1d"] == pm.NOT_APPLICABLE == "not applicable"
    assert m["momentum"]["4h"] != pm.NOT_APPLICABLE


def test_one_young_unit_threshold_45_daily_candles_not_applicable_in_the_map_no_rsi_div_in_the_facts_pass():
    """Review of #1822 (PO-REQ-114 « same side »): the map's floor is the facts pass's own (`indicators.MIN_CANDLES`), so
    at 45 closed Daily candles the review says « not applicable » and the alerts' `rsi_div` has no value, its reason
    said — never a divergence on one side only."""
    assert pm.MOMENTUM_MIN_CANDLES is indicators.MIN_CANDLES
    s = series(**{"1d": walk(45, DAY, CLOSE // DAY * DAY, seed=3)})
    assert pm.build("ZZZ", CLOSE, s)["momentum"]["1d"] == pm.NOT_APPLICABLE
    got, why = _facts_pass(s)
    assert "1D" not in got.get("rsi_div", {}) and why["rsi_div|1D"]


def test_the_map_s_momentum_is_the_detection_on_its_last_200_closed_candles_and_its_cache_s_strings():
    from openinterests.ideas.strategies import divergence
    s = series()
    m = pm.build("ZZZ", CLOSE, s)
    four = [k for k in s["4h"] if k["t"] + H4 <= CLOSE]
    want = divergence.standing(four[-200:])
    assert m["momentum"]["4h"] == pm._plain(want)
    assert m["v"] == pm.VERSION == 8


def test_each_state_keeps_its_plus_and_minus_di_beside_its_adx():
    """AD-123: the strong-trend silence reads D7's own state's direction."""
    m = pm.build("SOL", CLOSE, series())
    for unit in ("4h", "1d"):
        st = m["state"][unit]
        if st["name"] is not None:
            assert len(st["di"]) == 2 and all(D(x) >= 0 for x in st["di"])
    assert pm.states("SOL", "down", "down", CLOSE, None)["4h"]["di"] is None


# -- isolation ---------------------------------------------------------------------------------------------------------

def _imports(path: Path) -> set:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names |= {node.module or ""} | {f"{node.module}.{a.name}" for a in node.names}
    return names


def test_the_map_is_pure_no_clock_file_nor_network():
    names = _imports(SRC / "map.py")
    for banned in ("time", "os", "socket", "urllib", "requests", "pathlib", "openinterests.market.hl_info",
                   "openinterests.market.candles", "openinterests.market.kept_candles", "openinterests.preorder.worker"):
        assert not any(n == banned or n.startswith(banned + ".") for n in names), banned
    assert "open(" not in (SRC / "map.py").read_text(encoding="utf-8")


def test_nothing_of_the_preorder_package_reaches_an_order_a_key_or_a_signature():
    for path in SRC.glob("*.py"):
        for n in _imports(path):
            assert not n.startswith(("openinterests.orders", "openinterests.execution", "openinterests.app.wallet",
                                     "openinterests.account.files", "openinterests.account.agent")), (path.name, n)


def test_nor_does_anything_it_loads_on_the_way():
    """THE WHOLE IMPORT CLOSURE of the map, the worker and every module the worker imports when it builds (adversarial
    review of 38cf7abe: a direct-imports scan missed `account.context` → `account.history` → `execution.network`): no
    module of the execution, the app or the account but the history's pure names (`profiles`); of the orders, only the
    fee formula and the plan fiche's format, which Markets' facts pass imports for every market reader."""
    import subprocess
    import sys
    code = ("import sys\n"
            "import openinterests.preorder.map, openinterests.preorder.worker\n"
            "from openinterests.market import candle_tails, capture, candles, daily_cache, interpretation, kept_candles, "
            "kept_series\n"
            "from openinterests.ideas.strategies import levels\n"
            "from openinterests.spotting import detect, store\n"
            "print('\\n'.join(sorted(sys.modules)))\n")
    loaded = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                            cwd=SRC.parents[2], env={"PYTHONPATH": str(SRC.parents[1])}).stdout.split()
    reached = [m for m in loaded if m.startswith(("openinterests.orders.", "openinterests.execution",
                                                  "openinterests.app", "openinterests.account."))]
    assert reached == ["openinterests.account.profiles", "openinterests.orders.fees", "openinterests.orders.record"]
