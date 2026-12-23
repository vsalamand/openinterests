"""THE CHART'S INDICATORS OF FRAMING 88, LOT 3, COMPUTED ON FIXED CANDLES (`market/chart_indicators.py`): the volume
profile and the TPO to TradingView's standard, the unit a profile reads, Key levels from the key-level matrix and their
confluence, and « Not available » when the candles are not there. The page's own functions run in node, as the browser
runs them; no browser here."""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from openinterests.ideas.strategies import levels, manual_assist
from openinterests.market import chart_indicators as ci
from tests.test_asset_page import scene
from tests.test_compact_money_boundary import _fn
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

FUNCTIONS = ("oiFine", "oiPoc", "oiValueArea", "oiProfile", "oiTpo", "oiKeyLevels", "oiFrom")


def run(expr: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on this machine")
    head = ci.IND_JS[:ci.IND_JS.index("function ")]
    src = head + ";".join(_fn(ci.IND_JS, f) for f in FUNCTIONS)
    out = subprocess.run([node, "-e", src + ";console.log(JSON.stringify(" + expr + "))"], capture_output=True, text=True,
                         check=True).stdout
    return json.loads(out)


def k(t, o, h, l, c, v):
    return {"t": t, "o": o, "h": h, "l": l, "c": c, "v": v}


def test_the_volume_profile_spreads_each_candle_between_its_low_and_high_its_value_area_holding_70_percent():
    cs = [k(0, 0, 4, 0, 4, 40),        # Up, 10 in each of the four rows
          k(60, 3, 3, 2, 2.2, 30),     # Down, all in the third row
          k(120, 1, 1.5, 1, 1.5, 10)]  # Up, all in the second row
    p = run("oiProfile(%s, 4)" % json.dumps(cs))
    assert p["up"] == [10, 20, 10, 10] and p["dn"] == [0, 0, 30, 0]
    assert (p["pi"], p["poc"]) == (2, 2.5)
    #: from the POC, the fuller neighbour first (20 below against 10 above): 60 of 80, the first count over 70 %
    assert (p["ai"], p["zi"], p["val"], p["vah"]) == (1, 2, 1, 3)


def test_the_value_area_on_24_rows_holds_70_percent_and_not_one_row_more_than_it_needs():
    cs = [k(i * 60, 10 + (i % 7) * .1, 10.6 + (i % 5) * .1, 9.9 + (i % 3) * .05, 10.2 + (i % 4) * .1, 100 + (i * 37) % 90)
          for i in range(200)]
    p = run("oiProfile(%s)" % json.dumps(cs))
    tot, a, z = p["tot"], p["ai"], p["zi"]
    assert len(tot) == ci.ROWS and a <= p["pi"] <= z
    inside = sum(tot[a:z + 1])
    assert inside >= .7 * sum(tot)
    assert min(inside - tot[a], inside - tot[z]) < .7 * sum(tot)   # one row less on either end falls under 70 %


def test_the_tpo_counts_the_30_minute_periods_that_traded_at_each_row():
    cs = [k(0, 2, 3, 1, 2, 1), k(900, 2, 2.5, 2, 2, 1),     # period A: rows 1 to 3
          k(1800, 2, 2.5, 2, 2, 1),                         # period B: row 2
          k(3600, 2, 4, 2, 4, 1)]                           # period C: rows 2 to 4
    t = run("oiTpo(%s, 0, 1)" % json.dumps(cs))
    assert t["r0"] == 1 and t["p"] == [[0], [0, 1, 2], [0, 2], [2]]
    assert (t["poc"], t["val"], t["vah"]) == (2.5, 2, 4)
    assert t["ib"] == [1, 3]                               # the Initial Balance: its first 60 minutes, A and B
    #: THE INITIAL BALANCE 60 MINUTES WHATEVER THE BLOCK (the review of 9661b0df): blocks of 1h, its first candle; of
    #: 4h, none — a candle longer than the first hour never stands for it
    h1 = [k(0, 2, 3, 1, 2, 1), k(3600, 2, 5, 2, 4, 1)]
    assert run("oiTpo(%s, 0, 1, 3600, 3600)" % json.dumps(h1))["ib"] == [1, 3]
    h4 = [k(0, 2, 3, 1, 2, 1), k(14400, 2, 5, 2, 4, 1)]
    assert run("oiTpo(%s, 0, 1, 14400, 14400)" % json.dumps(h4))["ib"] is None


def test_a_profile_reads_the_finest_unit_whose_candles_since_the_range_start_stay_under_5000():
    day = 86400
    #: five days on a 1h chart: 5-minute candles, 1,440 (framing 88, §4); a year on a 1D chart: 2h, 4,380
    assert run("[oiFine(0, 5 * %d, 3600), oiFine(0, 365 * %d, 86400), oiFine(0, 3 * %d, 60)]" % (day, day, day)) == \
        [["5m", 300], ["2h", 7200], ["1m", 60]]


def test_key_levels_three_on_each_side_of_the_mark_two_within_0_3_percent_one_level():
    src = [{"name": n, "price": p} for n, p in (("PDH", 10.5), ("Q", 10.52), ("R", 10.8), ("PWH", 11),
                                                ("X", 11.5), ("S", 9.8), ("PDL", 9.5), ("PWL", 9))]
    got = run("oiKeyLevels(%s, 10, %s, 3)" % (json.dumps(src), ci.CONFLUENCE))
    assert [(x["names"], x["price"], x["conf"]) for x in got["above"]] == \
        [(["PDH", "Q"], 10.5, True), (["R"], 10.8, False), (["PWH"], 11, False)]
    assert [x["names"] for x in got["below"]] == [["S"], ["PDL"], ["PWL"]]
    #: 0.3 % of the Mark apart and more: two levels
    far = run("oiKeyLevels(%s, 10, %s, 3)" % (json.dumps(src[:1] + [{"name": "Y", "price": 10.531}]), ci.CONFLUENCE))
    assert len(far["above"]) == 2


def test_c23_key_levels_are_the_previous_day_s_week_s_and_month_s_highs_and_lows_always_shown_however_far():
    """Framing 88, C10 then C23 (Vincent, 2026-12-08: PDH, PDL, PWH, PWL, PMH and PML only, no POC, VAH nor VAL): the
    six always, as TradingView's indicator, however far from the Mark."""
    src = [{"name": n, "price": p} for n, p in (("PDH", 10.2), ("PWH", 10.8), ("PMH", 14), ("PDL", 9.6), ("PWL", 9.2),
                                                ("PML", 6))]
    got = run("oiKeyLevels(%s, 10, %s, 3)" % (json.dumps(src), ci.CONFLUENCE))
    assert [x["names"] for x in got["above"]] == [["PDH"], ["PWH"], ["PMH"]]
    assert [x["names"] for x in got["below"]] == [["PDL"], ["PWL"], ["PML"]]
    assert [n for n, *_ in levels.KEY_LEVELS] == ["PDH", "PDL", "PWH", "PWL", "PMH", "PML"]
    #: NO PROFILE LEVEL AMONG THEM (C23): the chart reads only the served six
    assert "POC 5D" not in ci.IND_JS and "VAH 5D" not in ci.IND_JS and "VAL 5D" not in ci.IND_JS


#: the market's read: AVAX listed
LISTED = [{"universe": [{"name": "AVAX", "szDecimals": 2}]}, [{"midPx": "10.5"}]]


def test_a_merged_level_keeps_its_source_nearest_the_mark_and_the_mark_on_it_keeps_it_shown():
    #: the Mark on PDH, S 0.2 % under it: one level, at the Mark, never the mean; Q 0.4 % from the group's
    #: first price, its own level though 0.2 % from PDH; three 0.2 % apart: two groups, never one chain
    src = [{"name": "PDH", "price": 10}, {"name": "Q", "price": 10.02}, {"name": "S", "price": 9.98}]
    got = run("oiKeyLevels(%s, 10, %s, 3)" % (json.dumps(src), ci.CONFLUENCE))
    assert [(x["names"], x["price"]) for x in got["above"]] == [(["S", "PDH"], 10), (["Q"], 10.02)]
    assert [(x["names"], x["price"]) for x in got["below"]] == []
    chain = [{"name": n, "price": p} for n, p in (("A", 11), ("B", 11.02), ("C", 11.04))]
    assert len(run("oiKeyLevels(%s, 10, %s, 3)" % (json.dumps(chain), ci.CONFLUENCE))["above"]) == 2


def test_at_01_00_utc_the_previous_day_is_yesterday_and_on_monday_the_previous_week_last_week():
    day = 86_400_000
    monday = 1_796_601_600_000                             # 2026-12-07 00:00 UTC, a Monday
    assert datetime.fromtimestamp(monday / 1000, timezone.utc).strftime("%a %H:%M") == "Mon 00:00"
    at = monday + day + 3_600_000                          # Tuesday 2026-12-08, 01:00 UTC
    daily = [dict(t=monday - (14 - i) * day, o=D(10), h=D(20 + i), l=D(10 - i / D(10)), c=D(10)) for i in range(16)]
    got = {x["name"]: D(x["price"]) for x in levels.key_levels(daily, [], at_ms=at)}
    #: yesterday, Monday 7 (i = 14): never Sunday 6 as the matrix's last closed 4h candle gives until 04:00
    assert (got["PDH"], got["PDL"]) == (D(34), D("8.6"))
    #: last week, Monday 30 Nov to Sunday 6 Dec (i = 7 to 13)
    assert (got["PWH"], got["PWL"]) == (D(33), D("8.7"))
    at = monday + 3_600_000                                # Monday 01:00: last week is closed, yesterday Sunday
    got = {x["name"]: D(x["price"]) for x in levels.key_levels(daily, [], at_ms=at)}
    assert (got["PDH"], got["PWH"], got["PWL"]) == (D(33), D(33), D("8.7"))


def test_the_key_levels_request_answers_the_previous_utc_day_s_week_s_and_month_s_highs_and_lows_only(tmp_path, sdk_types):
    """Framing 88, C23 (Vincent, 2026-12-08): Key levels are PDH, PDL, PWH, PWL, PMH and PML, nothing else."""
    s = scene(tmp_path)
    now = s.now_ms()

    def bars(interval, n, step):
        return [{"t": now // step * step - (n - i) * step, "T": now // step * step - (n - i - 1) * step - 1,
                 "o": "10", "h": str(10.5 + (i % 9) / 10), "l": str(9.5 - (i % 4) / 10), "c": "10.1", "v": "1", "n": 1,
                 "s": "AVAX", "i": interval} for i in range(n)]

    def info(body):
        if body["type"] == "metaAndAssetCtxs":
            return LISTED
        iv = body["req"]["interval"]
        return bars(iv, 70, {"4h": 14_400_000, "1d": 86_400_000}[iv])
    got = manual_assist.assisted(s.root, post=info, clock=lambda: now / 1000)({"coin": "AVAX", "key_levels": 1})

    def rows(iv, step):
        return [dict(t=x["t"], o=D(x["o"]), h=D(x["h"]), l=D(x["l"]), c=D(x["c"])) for x in bars(iv, 70, step)
                if x["t"] >= (now - (manual_assist.KEY_DAYS if iv == "1d" else 60) * step) // step * step]
    yesterday = [x for x in rows("1d", 86_400_000) if x["t"] == now // 86_400_000 * 86_400_000 - 86_400_000]
    got = {x["name"]: D(x["price"]) for x in got["key_levels"]}
    assert set(got) == {"PDH", "PDL", "PWH", "PWL", "PMH", "PML"}
    assert (got["PDH"], got["PDL"]) == (yesterday[0]["h"], yesterday[0]["l"])
    start = levels.period_start("Monthly", now)
    month = [x for x in rows("1d", 86_400_000) if levels.period_start("Monthly", start - 1) <= x["t"] < start]
    assert (got["PMH"], got["PML"]) == (max(x["h"] for x in month), min(x["l"] for x in month))


def test_a_builder_s_market_is_listed_on_its_own_dex_its_key_levels_and_its_ticket_s_prices_read(tmp_path, sdk_types):
    """Vincent, 2026-12-09, on xyz:MSTR on Mainnet: « Les kill levels ne s'affichent quasiment jamais ». Read: the
    listing was asked of Hyperliquid's own dex only (`metaAndAssetCtxs` without `dex`), whose universe holds no
    `xyz:` market — every builder's market answered « not listed », its Key levels and its ticket's proposed prices
    alike. Its listing is asked of its own dex."""
    s = scene(tmp_path)
    now = s.now_ms()
    asked = []

    def info(body):
        asked.append(dict(body))
        if body["type"] == "perpDexs":
            return [None, {"name": "xyz"}, {"name": "km"}]
        if body["type"] == "metaAndAssetCtxs":
            if str(body.get("dex")).startswith("nodex"):
                raise AssertionError(f"{body['dex']}'s market read")
            if body.get("dex") == "xyz":
                return [{"universe": [{"name": "xyz:MSTR", "szDecimals": 3}]}, [{"midPx": "69.7"}]]
            return LISTED
        iv = body["req"]["interval"]
        step = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}[iv]
        return [{"t": now // step * step - (70 - i) * step, "T": now // step * step - (69 - i) * step - 1, "o": "69",
                 "h": str(70 + i % 5), "l": str(68 - i % 3), "c": "69.5", "v": "1", "n": 1, "s": body["req"]["coin"],
                 "i": iv} for i in range(70)]
    ask = manual_assist.assisted(s.root, post=info, clock=lambda: now / 1000)
    got = ask({"coin": "xyz:MSTR", "key_levels": 1})
    assert {x["name"] for x in got["key_levels"]} == {"PDH", "PDL", "PWH", "PWL", "PMH", "PML"}, got
    assert {"type": "metaAndAssetCtxs", "dex": "xyz"} in asked
    prices = ask({"coin": "xyz:MSTR", "unit": "1h"})
    assert "not listed" not in json.dumps(prices.get("unknown") or {}), prices
    #: Hyperliquid's own markets still asked of its own dex, the two listings never mixed
    assert {x["name"] for x in ask({"coin": "AVAX", "key_levels": 1})["key_levels"]} >= {"PDH", "PDL"}
    assert ask({"coin": "xyz:AVAX", "key_levels": 1}) == {"key_levels": [], "unknown": "not listed"}
    #: A DEX HYPERLIQUID DOES NOT LIST, its market never read, nor kept (security review of daaf6d09: the route open to
    #: visitors); the dexes read once for both
    assert ask({"coin": "nodex:BTC", "key_levels": 1}) == {"key_levels": [], "unknown": "not listed"}
    assert ask({"coin": "nodex2:BTC", "key_levels": 1}) == {"key_levels": [], "unknown": "not listed"}
    assert [x for x in asked if x["type"] == "perpDexs"] == [{"type": "perpDexs"}]


def test_key_levels_of_a_coin_the_market_does_not_list_read_no_candle(tmp_path, sdk_types):
    s = scene(tmp_path)
    asked = []

    def info(body):
        asked.append(body["type"])
        return LISTED
    ask = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    for coin in ("NOPE", "", "A" * 40):
        assert ask({"coin": coin, "key_levels": 1}) == {"key_levels": [], "unknown": "not listed"}
    assert asked == ["metaAndAssetCtxs"]                   # the market once, never a series


def test_no_candle_is_not_available_and_a_read_short_of_the_range_says_where_it_starts():
    assert run("[oiFrom([], 0, 300), oiFrom(%s, 0, 300), oiFrom(%s, 0, 300), oiProfile([])]"
               % (json.dumps([k(100, 1, 2, 1, 2, 5)]), json.dumps([k(900, 1, 2, 1, 2, 5)]))) == [None, 0, 900, None]


# -- framing 106, lot 3: the averages, the bands, MACD, ATR and VWAP on fixed values; the store; the dialog's search ----

def _whole(expr: str, items: "dict | None" = None, setup: str = ""):
    """The chart's own scripts whole, in node, over an empty document: what a function alone cannot show."""
    from openinterests.market import chart
    from tests.test_asset_page_106_chart import _browser
    from tests.test_compact_money_boundary import _node
    doc = ("var document = {addEventListener: function () {}, querySelector: function () { return null; }, querySelectorAll: "
           "function () { return []; }, getElementById: function () { return null; }, documentElement: {classList: {add: "
           "function () {}, remove: function () {}}}}; var OI_EMAS = %s; window.oiCharts = [];"
           % json.dumps([[n, c] for n, c in chart.EMA_COLOURS.items()]))
    js = (_browser(items or {}) + doc + _fn(chart.SWITCH_JS, "oiIndShown") + _fn(chart.SWITCH_JS, "oiEma")
          + ci.IND_JS + ci.SET_JS + ci.LV_JS + setup)
    return json.loads(_node(js, expr))


def dialog(payload: dict) -> list:
    """The kinds the Indicators dialog offers on a market of this payload."""
    return _whole("oiIlRows('', {oiP: %s}, []).reduce(function (a, s) { return a.concat(s[1].map(function (r) { return r[0]; "
                  "})); }, [])" % json.dumps(payload))


def test_the_averages_bands_macd_atr_and_vwap_are_tradingview_s():
    xs = [1, 2, 3, 4, 10]
    assert _whole("oiMean(%s, 3)" % xs) == pytest.approx([2, 3, 17 / 3])
    #: the population's deviation, as `ta.stdev`
    assert _whole("oiDev(%s, 3)" % xs) == pytest.approx([(2 / 3) ** .5, (2 / 3) ** .5, (86 / 9) ** .5])
    d = [{"time": i * 3600, "open": 0, "high": h, "low": l, "close": c}
         for i, (h, l, c) in enumerate([(10, 8, 9), (12, 9, 11), (11, 7, 8), (20, 18, 19)])]
    #: true ranges 2, 3, 4, 12 (the gap from 8 to 20): the mean of the first two, then Wilder's
    assert _whole("oiAtr(%s, 2)" % json.dumps(d)) == pytest.approx([2.5, 3.25, 7.625])
    m = _whole("oiMacd([1, 2, 3, 4, 5, 6, 7, 8], 2, 4, 3)")
    #: on a line of slope 1 each average lags by (n - 1) / 2: the gap is 1.5 - 0.5, its signal the same
    assert m["at"] == 3 and m["m"] == pytest.approx([1] * 5) and m["gat"] == 5 and m["g"] == pytest.approx([1] * 3)
    v = [dict(k, time=86400 - 7200 + i * 3600) for i, k in enumerate(d)]
    vol = {str(k["time"]): q for k, q in zip(v, (1, 3, 2, 2))}
    #: SUMMED AGAIN FROM 00:00 UTC: (9 + 33) / 4, then the third candle alone, then (16 + 38) / 4
    assert _whole("oiVwap(%s, [9, 11, 8, 19], %s, 'd')" % (json.dumps(v), json.dumps(vol))) == pytest.approx([9, 10.5, 8, 13.5])


def test_the_averages_kept_by_the_versions_before_are_carried_into_the_new_store():
    assert _whole("oiInds().map(function (x) { return x.id; })", {"oi.ind": "[20,200]"}) == ["ema20", "ema200"]
    assert _whole("oiInds().map(function (x) { return x.id; })", {"oi.ind": "[]"}) == []
    #: ONE ADDED: the ones carried are kept with it, in their order
    got = _whole("(oiAdd('ema', 100), oiAdd('sma'), oiInds().map(function (x) { return [x.id, x.i.n]; }))", {"oi.ind": "[20,200]"})
    assert got == [["ema20", 20], ["ema200", 200], ["ema100", 100], ["sma20", 20]]


def test_the_dialog_s_search_reads_a_length_an_initial_and_a_full_name():
    rows = "oiIlRows(%s, {oiP: {panes: {spot: 'A', perp: 'A', series: 's'}}}, []).map(function (s) { return s[1]; })"
    assert _whole(rows % '"ema 200"')[0][0] == ["ema", 200]
    assert _whole(rows % '"oi"') == [[["oi", 0]]]
    assert [["atr", 0]] in _whole(rows % '"average true"') and _whole(rows % '"zzz"') == []


def test_macd_and_atr_are_written_with_one_decimal_more_than_the_price():
    """Seen served on 2026-12-23: MACD « $193.80367 » on BTC at $47,512."""
    from openinterests.market import chart
    price = _fn(chart.DRAW_JS, "oiPrice")
    assert _whole("[oiGapDec(47512), oiGapDec(10.25), oiGapDec(0.10495)]", setup=price) == [1, 4, 6]


def test_a_wall_says_who_holds_it_and_its_tag_leaves_the_last_price_and_his_own_alone():
    """Framing 106, lot 7: the share said under 90 % one side; a market's price on the axis moves 9 px at the most, else
    is not written."""
    assert _whole("[{longs:.35},{longs:.99},{longs:.76}].map(oiLvWho)") == ["Shorts 65%", "Longs", "Longs 76%"]
    assert _whole("[128527572, 68511058, 942600, 999960].map(oiLvM)") == ["$128.5M", "$68.5M", "$942.6K", "$1.0M"]
    #: free; 12 px from the last price, pushed clear; on it, left out; two together, apart; out of the frame, none
    assert _whole("oiLvPlace([50, 212, 203, 300, 304, -5], [[190, 210]], 600)") == [50, 220, None, 300, None, None]
