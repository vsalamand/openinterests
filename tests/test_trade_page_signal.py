"""WHAT A RECOMMENDATION'S TRADE PAGE READS (Vincent, 2026-10-13, reviews 17-designer-review v6): the trigger EVENT
in the engine's words — its values, its timeframe and the signal candle's close —, and the CONDITIONS read again, one
row each (Detection, Now; failing, stale), the events never among them."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import market
from openinterests.research.strategies import trade_top as signal
from tests.test_recommendations_surfaces import rec

H4 = 4 * 3_600_000
CLOSE = 1791820800000                                     # 12 Oct 16:00 UTC, 18:00 Paris
NOW = 1791898800000                                       # 13 Oct 14:20 UTC

TTTTT = {"selection": {"universe": {"markets": "first", "notional_24h_floor": "5000000"}, "criteria": [
    {"comparison": "bearish", "element": "divergence", "params": {"indicator": "rsi", "pivot": "2", "timeframe": "Daily"},
     "values": []}]}}
MOMENTUM = {"selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"}, "criteria": [
    {"comparison": "closes_above", "element": "daily.close_vs_ema", "params": {"n": "50"}, "values": []},
    {"comparison": "confirmed", "element": "4h.structure_abc", "params": {}, "values": []},
    {"comparison": "rising", "element": "ctx.oi_vs_72h", "params": {}, "values": []},
    {"comparison": "below", "element": "ctx.funding", "params": {}, "values": ["0.0001"]}]}}
SWEEP = {"selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"}, "criteria": [
    {"element": "level.condition", "comparison": "swept_above", "values": [],
     "params": {"candle": "4H", "kind": "pivot", "side": "high", "strength": "2"}}]}}


def io():
    return recs.as_fiche(rec("IO", side="short", close="2026-10-12T16:00:00.000Z", stop="0.17951",
                             target={"price": "0.13022", "kind": "2 R"},
                             entry={"reference_price": "0.16472", "worst_entry": "0.16308", "how": "x"},
                             valid_until="2026-10-13T16:00:00.000Z", valid_until_ms=NOW + H4,
                             verdicts=[{"at_ms": CLOSE, "element": "divergence", "label": "Divergence",
                                        "value": "0.17964 → 0.1832 · RSI 67.7 → 64.1"}]), now_ms=NOW)


def zro(**over):
    return recs.as_fiche(rec("ZRO", close="2026-10-13T12:00:00.000Z", stop="1.9727",
                             target={"price": "2.575", "kind": "weekly swing high"}, valid_until_ms=NOW + H4,
                             verdicts=[{"at_ms": CLOSE, "element": "4h.structure_abc",
                                        "label": "Pullback in an uptrend (A–B–C)", "value": "A 1.9641 · B 2.49 · C 1.9728"},
                                       {"at_ms": CLOSE, "element": "ctx.oi_vs_72h", "label": "Open interest",
                                        "value": "41715820 vs 38342693"}], **over), now_ms=NOW)


def test_the_trigger_in_the_engine_s_words_its_values_its_timeframe_and_its_candle():
    s = signal.of(io(), TTTTT)
    assert (s["words"], s["values"], s["timeframe"], s["chart_tf"], s["when"]) == (
        "Bearish divergence", "RSI 67.7 → 64.1", "Daily", "1d", "12 Oct 18:00")
    s = signal.of(zro(), MOMENTUM)
    assert (s["words"], s["values"], s["timeframe"], s["chart_tf"], s["when"]) == (
        "A-B-C confirmed", "A 1.9641 · B 2.49 · C 1.9728", "4h", "4h", "13 Oct 14:00")


def test_a_sweep_reads_its_wick_beyond_its_level():
    f = recs.as_fiche(rec("RENDER", side="short", verdicts=[{"at_ms": CLOSE, "element": "level.condition", "label": "Level",
                     "value": "rejected 13 Oct 08:00 UTC: high 2.2299 above 2.2042 (swing high of 9 Oct 04:00 UTC), "
                              "close 2.1186 back under"}]), now_ms=NOW)
    s = signal.of(f, SWEEP)
    assert (s["words"], s["values"], s["timeframe"]) == ("Swing high swept", "2.2299 > 2.2042", "4h")


def test_the_conditions_hold_the_re_readable_rules_only_failing_or_stale():
    f = zro()
    capture = {"t_ms": NOW, "ctx": {"ZRO": ["37000000", "2.0248", "2.03", "-0.000016", "43200000"]}}
    last = NOW // H4 * H4
    now_doc = {"close_ms": last, "recs": {f["plan_id"]: [
        {"element": "daily.close_vs_ema", "state": "pass", "value": "2.0248 vs 1.5"},
        {"element": "4h.structure_abc", "state": "fail", "value": None}]}}
    check = signal.checklist(f, MOMENTUM, capture=capture, now_doc=now_doc, oi_72h={"ZRO": D("38342693")},
                             detection_volume=D("42800000"), now_ms=NOW)
    assert [(x["label"], x["rule"], x["detection"], x["now"], x["state"]) for x in check["rows"]] == [
        ("Trend", "D close > EMA 50", "—", "+35.0 %", "pass"),
        ("OI vs 72h", "rising", "+8.8 %", "−3.5 %", "fail"),
        ("Funding", "< 0.01 %/h", "—", "−0.0016 %/h", "pass")]                    # the A-B-C event is not a row
    capture["ctx"]["ZRO"][0] = "40000000"
    old = dict(now_doc, close_ms=last - H4)
    check = signal.checklist(f, MOMENTUM, capture=capture, now_doc=old, oi_72h={"ZRO": D("38342693")}, now_ms=NOW)
    assert [x["state"] for x in check["rows"]] == ["stale", "pass", "pass"]
    assert check["stale_close_ms"] == last - H4
    io_ = io()
    small = {"t_ms": NOW, "ctx": {"IO": ["6700000", "0.16493", "0.165", "0.000013", "2880000"]}}
    check = signal.checklist(io_, TTTTT, capture=small, now_ms=NOW)
    assert check["rows"] == []                       # a divergence alone: an event, no condition (2026-10-14)


def test_the_strength_reads_one_row_per_comparator_its_gap_in_points_coloured_by_its_sign():
    """Vincent, 2026-10-14: two rows, « Strength 7d · vs BTC » and « Strength 7d · vs ETH », each its gap in points
    (« +12.3 pts ») in Detection and Now, coloured by its sign; no row against the asset itself. The rule keeps its
    evaluation: it fails when both gaps are at or under zero, and both rows read failing."""
    doc = {"selection": {"universe": {"notional_24h_floor": "5000000"}, "criteria": [
        {"comparison": "outperforms", "element": "daily.relative_strength_7d", "params": {"vs": "BTC or ETH"}, "values": []}]}}
    f = zro()
    f["rec_signal"]["verdicts"] = [{"at_ms": CLOSE, "element": "daily.relative_strength_7d", "label": "Strength",
                                    "value": "BTC · ETH", "gaps": {"BTC": "+12.3", "ETH": "+8.1"}}]
    now_doc = {"close_ms": NOW // H4 * H4, "recs": {f["plan_id"]: [
        {"element": "daily.relative_strength_7d", "state": "fail", "value": "none", "gaps": {"BTC": "-1.0", "ETH": "0.0"}}]}}
    rows = signal.checklist(f, doc, capture=None, now_doc=now_doc, now_ms=NOW)["rows"]
    assert [(x["label"], x["rule"], x["state"]) for x in rows] == [("Strength 7d", "vs BTC", "fail"),
                                                                   ("Strength 7d", "vs ETH", "fail")]
    assert [x["detection"] for x in rows] == [[("+12.3 pts", "pos")], [("+8.1 pts", "pos")]]
    assert [x["now"] for x in rows] == [[("−1.0 pts", "neg")], [("0.0 pts", "")]]
    #: ETH's own page: no row against ETH (the engine compares it with BTC only)
    eth = zro()
    eth["instrument"] = "ETH"
    eth["rec_signal"]["verdicts"] = [{"at_ms": CLOSE, "element": "daily.relative_strength_7d", "label": "Strength",
                                      "value": "BTC", "gaps": {"BTC": "+2.0", "ETH": "0.0"}}]
    rows = signal.checklist(eth, doc, capture=None, now_doc=None, now_ms=NOW)["rows"]
    assert [x["rule"] for x in rows] == ["vs BTC"] and rows[0]["detection"] == [("+2.0 pts", "pos")]
    #: a record written before the gaps: one row, its names, as before
    old = zro()
    old["rec_signal"]["verdicts"] = [{"at_ms": CLOSE, "element": "daily.relative_strength_7d", "label": "Strength",
                                      "value": "ETH"}]
    [row] = signal.checklist(old, doc, capture=None, now_doc=None, now_ms=NOW)["rows"]
    assert row["rule"] == "> BTC or ETH" and row["detection"] == "ETH"