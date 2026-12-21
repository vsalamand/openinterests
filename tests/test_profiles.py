"""THE SERVER'S PROFILES EQUAL THE CHART'S (epic-pre-order-review, technical design 2.8.0, S6, AT-51 to AT-53;
PRD 4.5, PO-REQ-35): the chart's own functions (`chart_indicators.IND_JS`) run in node beside `market.profiles` on the
same candles, every field equal; the review's day and week sessions; the review's own nodes and naked POC."""
from __future__ import annotations

import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from openinterests.market import chart_indicators as ci
from openinterests.market import profiles as pf
from tests.test_compact_money_boundary import _fn

FUNCTIONS = ("oiFine", "oiPoc", "oiValueArea", "oiProfile", "oiTpo", "oiPerStart", "oiSessions", "oiTick",
             "oiAutoTicks")
FIXTURE = Path(__file__).parent / "fixtures" / "profiles" / "sessions-2026-12-20.json"


def js(calls: dict) -> dict:
    """Each expression of `calls` evaluated by the chart's own code in node, as JSON."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on this machine")
    head = ci.IND_JS[:ci.IND_JS.index("function ")]
    src = head + ";".join(_fn(ci.IND_JS, f) for f in FUNCTIONS)
    body = "var out = {};" + "".join(f"out[{json.dumps(k)}] = {v};" for k, v in calls.items())
    #: THE PROGRAM ON NODE'S STANDARD INPUT, never its arguments: Linux refuses one argument over 128 KiB (the full proof
    #: of 29909e2f, run 50702186917: « Argument list too long »), a Mac does not
    out = subprocess.run([node], input=src + ";" + body + "console.log(JSON.stringify(out))", capture_output=True,
                         text=True, check=True).stdout
    return json.loads(out)


def same(py, expr: str, data) -> tuple:
    """`(python's, node's)` as JSON values, `data` given to node as `D`."""
    return json.loads(json.dumps(py)), expr, data


def run_all(cases: list) -> None:
    """Every case `(python value, js expression over D_i, data_i)` equal."""
    calls = {}
    for i, (_py, expr, data) in enumerate(cases):
        calls[str(i)] = f"(function (D) {{ return {expr}; }})({json.dumps(data)})"
    got = js(calls)
    for i, (py, expr, _data) in enumerate(cases):
        assert got[str(i)] == py, (i, expr)


def candles(rng, n, *, start=1_797_638_400, unit=60, price=100.0, flat=0.0, zero=0.0, gap=0.0):
    out, t, p = [], start, price
    for _ in range(n):
        if rng.random() < gap:
            t += unit
            continue
        o = p
        c = round(o * (1 + rng.uniform(-0.004, 0.004)), 2)
        if rng.random() < flat:
            h = l = c = o
        else:
            h = round(max(o, c) * (1 + rng.uniform(0, 0.003)), 2)
            l = round(min(o, c) * (1 - rng.uniform(0, 0.003)), 2)
        v = 0.0 if rng.random() < zero else round(rng.uniform(0.1, 500), 4)
        out.append({"t": t, "o": o, "h": h, "l": l, "c": c, "v": v})
        p, t = c, t + unit
    return out


def profile_case(cs, rows, step):
    return same(pf.profile(cs, rows, step), f"oiProfile(D, {rows}, {json.dumps(step)})", cs)


def test_the_volume_profile_the_poc_and_the_value_area_equal_the_chart_s_on_random_sessions():
    rng = random.Random(20261220)
    cases = []
    for n in (1, 2, 7, 60, 400):
        for kw in ({}, {"flat": 0.3}, {"zero": 0.3}, {"gap": 0.2}):
            cs = candles(rng, n, **kw)
            cases += [profile_case(cs, 0, 0), profile_case(cs, 24, 0), profile_case(cs, 0, 0.05),
                      profile_case(cs, 0, 0.01), profile_case(cs, 0, 0.0001)]
    #: A POC TIE (the nearer the middle) AND A VALUE AREA TIE (the upper side)
    tie = [{"t": 0, "o": 1.0, "h": 2.0, "l": 1.0, "c": 2.0, "v": 10.0},
           {"t": 60, "o": 3.0, "h": 4.0, "l": 3.0, "c": 4.0, "v": 10.0}]
    cases += [profile_case(tie, 4, 0), profile_case(tie, 0, 1.0)]
    run_all(cases)


def test_the_tpo_and_its_initial_balance_equal_the_chart_s():
    rng = random.Random(7)
    cases = []
    for unit, block in ((3600, 3600), (14400, 14400), (1800, 1800), (900, 1800)):
        for n in (1, 5, 30, 200):
            cs = candles(rng, n, unit=unit, start=1_797_638_400)
            for row in (0.05, 0.25, 1.0):
                cases.append(same(pf.tpo(cs, 1_797_638_400, row, block, unit),
                                  f"oiTpo(D, 1797638400, {row}, {block}, {unit})", cs))
    run_all(cases)


def test_the_sessions_the_fine_unit_the_tick_and_row_size_auto_equal_the_chart_s():
    rng = random.Random(3)
    cases = []
    for t in (0, 86_399, 86_400, 1_797_638_400, 1_797_811_199, 1_797_811_200, 1_798_070_399):
        for per in (86_400, 604_800):
            cases.append(same(pf.per_start(t, per), f"oiPerStart(D, {per})", t))
    cs = candles(rng, 3000, unit=300, start=1_797_200_000, gap=0.05)
    for per in (86_400, 604_800):
        got = [{"start": x["start"], "n": len(x["cs"])} for x in pf.sessions(cs, 300, per)]
        cases.append(same(got, f"oiSessions(D, 300, {per}).map(function (x) {{ return {{start: x.start, "
                               f"n: x.cs.length}}; }})", cs))
    for span in (3_600, 86_400, 172_800, 300_000, 604_800, 1_209_600, 4_000_000, 90_000_000):
        for unit in (3_600, 14_400, 86_400):
            cases.append(same(list(pf.fine(1_000_000, 1_000_000 + span, unit)), f"oiFine(1000000, {1_000_000 + span}, "
                                                                                 f"{unit})", None))
    for dec in range(7):
        cases.append(same(pf.tick(dec), f"oiTick({{oiP: {{dec: {dec}}}, oiSeries: {{data: function () {{ return []; }}}}}})",
                          None))
        bars = [{"low": k["l"], "high": k["h"], "close": k["c"]} for k in cs[-400:]]
        cases.append(same(pf.auto_ticks([{"l": b["low"], "h": b["high"]} for b in bars], pf.tick(dec)),
                          f"oiAutoTicks({{oiP: {{dec: {dec}}}, oiSeries: {{data: function () {{ return D; }}}}}})",
                          bars))
    run_all(cases)


def _floats(rows):
    return [{"t": k["t"] // 1000, "o": float(k["o"]), "h": float(k["h"]), "l": float(k["l"]), "c": float(k["c"]),
             "v": float(k["v"])} for k in rows]


def test_two_real_sessions_frozen_from_hyperliquid_give_the_chart_s_poc_vah_and_val():
    doc = json.loads(FIXTURE.read_text())
    close_s = doc["close_ms"] // 1000
    cases = []
    for coin, iv, per in (("ETH", "1m", 86_400), ("ETH", "5m", 604_800), ("xyz:MSTR", "1m", 86_400)):
        cs = _floats(doc[coin][iv])
        unit = 3_600 if per == 86_400 else 14_400
        bars = _floats(doc[coin]["1h" if unit == 3_600 else "4h"])
        dec = 2
        step = pf.auto_ticks(bars, pf.tick(dec)) * pf.tick(dec)
        start = pf.per_start(close_s - 1, per) - per
        fsec = pf.fine(start, close_s, unit)[1]
        assert fsec == {"1m": 60, "5m": 300}[iv]
        xs = [k for k in cs if k["t"] >= start]
        got = [{"start": x["start"], "p": pf.profile(x["cs"], 0, step)} for x in pf.sessions(xs, fsec, per)]
        assert got and all(g["p"] for g in got)
        cases.append(same(got, f"oiSessions(D, {fsec}, {per}).map(function (x) {{ return {{start: x.start, "
                               f"p: oiProfile(x.cs, 0, {json.dumps(step)})}}; }})", xs))
        ks = [k for k in bars if k["t"] >= start]
        got_t = [{"start": x["start"], "p": pf.tpo(x["cs"], x["start"], step, unit, unit)}
                 for x in pf.sessions(ks, unit, per)]
        cases.append(same(got_t, f"oiSessions(D, {unit}, {per}).map(function (x) {{ return {{start: x.start, "
                                 f"p: oiTpo(x.cs, x.start, {json.dumps(step)}, {unit}, {unit})}}; }})", ks))
    run_all(cases)


def test_the_review_s_day_and_week_are_the_chart_at_1h_and_at_4h_its_forming_candle_left_out():
    doc = json.loads(FIXTURE.read_text())
    close_s = doc["close_ms"] // 1000
    five, quarter = _floats(doc["ETH"]["5m"]), _floats(doc["ETH"]["15m"])
    hours, fours = _floats(doc["ETH"]["1h"]), _floats(doc["ETH"]["4h"])
    #: THE CHART'S OPENING FRAME PICKS THE FINE UNIT (AD-111): the day at 1h on 5m; at Sunday 22:00 the 4h frame's
    #: first candle (15 days back) lies in a week opened 20.9 days back: 15m
    from openinterests.market import chart
    assert pf.OPENING == {u: chart.FRAMES[u] for u in pf.OPENING}
    assert pf.fine_unit(86_400, 3_600, close_s) == 300 and pf.fine_unit(604_800, 14_400, close_s) == 900
    assert pf.fine_unit(604_800, 14_400, pf.per_start(close_s, 604_800) + 86_400) == 300   # a Tuesday: 16 days back
    day = pf.review_session(five, hours, hours, per=86_400, unit_s=3_600, close_s=close_s, dec=2, heavy_x=1.5,
                            thin_x=0.5)
    week = pf.review_session(quarter, fours, hours, per=604_800, unit_s=14_400, close_s=close_s, dec=2, heavy_x=1.5,
                             thin_x=0.5)
    assert day["start_s"] == close_s // 86_400 * 86_400 and day["fine_s"] == 300
    assert week["start_s"] == pf.per_start(close_s, 604_800) and week["fine_s"] == 900
    for s in (day, week):
        v, t = s["current"]["volume"], s["current"]["tpo"]
        assert v["val"] <= v["poc"] <= v["vah"] and t["val"] <= t["vah"] and s["previous"]["volume"]["poc"]
    #: ROW SIZE AUTO ON THE CHART'S LAST 300 BARS AT THE CLOSE, THE ONE FORMING FLAT: the 299 closed before it
    assert day["step"] == pf.auto_ticks(hours[-299:], 0.01) * 0.01
    #: AT 4H THE CANDLE FORMING AT 22:00 HOLDS ITS TWO CLOSED HOURS, 20:00 AND 21:00 (review of 2.8.0, pass 2)
    two = [k for k in hours if close_s - 7_200 <= k["t"] < close_s]
    bar = {"l": min(k["l"] for k in two), "h": max(k["h"] for k in two)}
    assert pf.forming(hours, 14_400, close_s) == [bar] and pf.forming(hours, 3_600, close_s) == []
    closed4 = [k for k in fours if k["t"] + 14_400 <= close_s]
    assert week["step"] == pf.auto_ticks(closed4[-299:] + [bar], 0.01) * 0.01
    #: A CANDLE NOT CLOSED BY THE CLOSE CHANGES NOTHING
    late = five + [{"t": close_s, "o": 1.0, "h": 99_999.0, "l": 1.0, "c": 2.0, "v": 1e9}]
    assert pf.review_session(late, hours, hours, per=86_400, unit_s=3_600, close_s=close_s, dec=2, heavy_x=1.5,
                             thin_x=0.5) == day
    #: THE SESSION'S FIRST HOUR, NO FINE CANDLE OF IT CLOSED: no current profile, yesterday's whole (finding 5)
    midnight = close_s // 86_400 * 86_400
    first = pf.review_session(five, hours, hours, per=86_400, unit_s=3_600, close_s=midnight, dec=2, heavy_x=1.5,
                              thin_x=0.5)
    assert first["start_s"] == midnight and first["current"] is None and first["previous"]["volume"]["poc"]


def test_a_heavy_node_is_a_run_at_1_5_times_the_mean_row_a_thin_one_lies_between_two_heavy_ones():
    tot = [1, 1, 6, 6, 1, 0, 1, 5, 1, 1]          # mean 2.3: heavy at 3.45 or more, thin at 1.15 or less
    got = pf.nodes(tot, 100.0, 1.0, 1.5, 0.5)
    assert got["heavy"] == [[102.0, 104.0, 102.5], [107.0, 108.0, 107.5]]
    assert got["thin"] == [[104.0, 107.0]]
    edge = pf.nodes([3, 3, 3, 3], 0.0, 1.0, 1.5, 0.5)
    assert edge == {"heavy": [], "thin": []}
    assert pf.nodes([10, 3.45 / 1.5 * 1.0, 0], 0.0, 1.0, 1.5, 0.5)["heavy"] == [[0.0, 1.0, 0.5]]


def test_a_previous_poc_is_naked_until_a_closed_hour_trades_through_it():
    assert pf.naked(100.0, [{"l": 101.0, "h": 103.0}, {"l": 98.0, "h": 99.9}])
    assert not pf.naked(100.0, [{"l": 101.0, "h": 103.0}, {"l": 99.0, "h": 100.0}])
