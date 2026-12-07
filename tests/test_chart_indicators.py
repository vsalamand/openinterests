"""THE CHART'S INDICATORS OF FRAMING 88, LOT 3, COMPUTED ON FIXED CANDLES (`market/chart_indicators.py`): the volume
profile and the TPO to TradingView's standard, the unit a profile reads, Key levels from the key-level matrix and their
confluence, and « Not available » when the candles are not there. The page's own functions run in node, as the browser
runs them; no browser here."""
from __future__ import annotations

import json
import shutil
import subprocess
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


def test_a_profile_reads_the_finest_unit_whose_candles_since_the_range_start_stay_under_5000():
    day = 86400
    #: five days on a 1h chart: 5-minute candles, 1,440 (framing 88, §4); a year on a 1D chart: 2h, 4,380
    assert run("[oiFine(0, 5 * %d, 3600), oiFine(0, 365 * %d, 86400), oiFine(0, 3 * %d, 60)]" % (day, day, day)) == \
        [["5m", 300], ["2h", 7200], ["1m", 60]]


def test_key_levels_three_on_each_side_of_the_mark_two_within_0_3_percent_one_level():
    src = [{"name": n, "price": p} for n, p in (("PDH", 10.5), ("POC 5D", 10.52), ("VAH 5D", 10.8), ("PWH", 11),
                                                ("X", 11.5), ("VAL 5D", 9.8), ("PDL", 9.5), ("PWL", 9))]
    got = run("oiKeyLevels(%s, 10, %s, 3)" % (json.dumps(src), ci.CONFLUENCE))
    assert [(x["names"], round(x["price"], 6), x["conf"]) for x in got["above"]] == \
        [(["PDH", "POC 5D"], 10.51, True), (["VAH 5D"], 10.8, False), (["PWH"], 11, False)]
    assert [x["names"] for x in got["below"]] == [["VAL 5D"], ["PDL"], ["PWL"]]
    #: 0.3 % of the Mark apart and more: two levels
    far = run("oiKeyLevels(%s, 10, %s, 3)" % (json.dumps(src[:1] + [{"name": "Y", "price": 10.531}]), ci.CONFLUENCE))
    assert len(far["above"]) == 2


#: the market's read: AVAX listed
LISTED = [{"universe": [{"name": "AVAX", "szDecimals": 2}]}, [{"midPx": "10.5"}]]


def test_key_levels_take_the_previous_day_and_week_from_the_key_level_matrix(tmp_path, sdk_types):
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
        return bars(iv, 60, {"4h": 14_400_000, "1d": 86_400_000}[iv])
    got = manual_assist.assisted(s.root, post=info, clock=lambda: now / 1000)({"coin": "AVAX", "key_levels": 1})

    def rows(iv, step):
        return [dict(t=x["t"], o=D(x["o"]), h=D(x["h"]), l=D(x["l"]), c=D(x["c"])) for x in bars(iv, 60, step)
                if x["t"] >= (now - (20 if iv == "1d" else 60) * step) // step * step]
    m = levels.matrix(rows("1d", 86_400_000), rows("4h", 14_400_000), at_ms=now)
    want = {"PDH": m["Daily"]["prev_high"], "PDL": m["Daily"]["prev_low"], "PWH": m["Weekly"]["prev_high"],
            "PWL": m["Weekly"]["prev_low"]}
    assert {x["name"]: D(x["price"]) for x in got["key_levels"]} == {n: c["value"] for n, c in want.items()}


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
