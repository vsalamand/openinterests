"""THE TOP OF A RECOMMENDATION'S TRADE PAGE (Vincent, 2026-10-13, reviews 17-designer-review v3, the main view
validated): under the header, the SIGNAL line — the side's pill, the trigger in the engine's words, its values, its
timeframe and the signal candle's close; at the right the RR at the price shown and the distance to the stop, both
live; no amber until Vincent fixes its threshold —, the ALERTS only when there is one — a criterion failing now
(« ✗ name · now · rule », judged by the engine's own judge on the capture) or a datum stale (« Stale · name ·
as-of ») —, then the overview's four values: Spot CVD 24h and Book ±5 %, Perps OI · 24h and Funding; « — » when
absent, amber and dated when stale; no « Details », nothing folded."""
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
        "Pullback in an uptrend", "A 1.9641 · B 2.49 · C 1.9728", "4h", "4h", "13 Oct 14:00")


def test_a_sweep_reads_its_wick_beyond_its_level():
    f = recs.as_fiche(rec("RENDER", side="short", verdicts=[{"at_ms": CLOSE, "element": "level.condition", "label": "Level",
                     "value": "rejected 13 Oct 08:00 UTC: high 2.2299 above 2.2042 (swing high of 9 Oct 04:00 UTC), "
                              "close 2.1186 back under"}]), now_ms=NOW)
    s = signal.of(f, SWEEP)
    assert (s["words"], s["values"], s["timeframe"]) == ("Swing high swept", "2.2299 > 2.2042", "4h")


def test_the_signal_line_holds_the_live_rr_and_the_stop_distance_never_amber():
    html = market.signal_block(io(), signal.of(io(), TTTTT), price=D("0.16493"))
    text = re.sub(r"<[^>]+>", "|", html)
    assert [t for t in text.split("|") if t.strip()] == [
        "Short", "Bearish divergence", "RSI 67.7 → 64.1", " · Daily · 12 Oct 18:00", "RR 2.4", "stop −8.8 %"]
    assert 'data-kind="plan"' in html and 'data-side="short"' in html and "data-fig" in html and "data-stopd" in html
    assert market.AMBER_STOP_SHARE is None and "amb" not in html


def test_the_checklist_holds_the_conditions_only_and_alerts_say_what_fails_or_is_stale():
    f = zro()
    capture = {"t_ms": NOW, "ctx": {"ZRO": ["37000000", "2.0248", "2.03", "-0.000016", "43200000"]}}
    last = NOW // H4 * H4
    now_doc = {"close_ms": last, "recs": {f["plan_id"]: [
        {"element": "daily.close_vs_ema", "state": "pass", "value": "2.0248 vs 1.5"},
        {"element": "4h.structure_abc", "state": "fail", "value": None}]}}
    check = signal.checklist(f, MOMENTUM, capture=capture, now_doc=now_doc, oi_72h={"ZRO": D("38342693")},
                             detection_volume=D("42800000"), now_ms=NOW)
    #: the 24h volume floor is the universe's rule, not the strategy's: no row (Vincent, 2026-10-14)
    assert [(x["label"], x["rule"], x["detection"], x["now"], x["state"]) for x in check["rows"]] == [
        ("Trend", "D close > EMA 50", "—", "+35.0 %", "pass"),
        ("OI vs 72h", "rising", "+8.8 %", "−3.5 %", "fail"),
        ("Funding", "< 0.01 %/h", "—", "−0.0016 %/h", "pass")]                    # the A-B-C event is not a row
    assert signal.alerts_of(check) == [("fail", "✗ OI vs 72h · rising · −3.5 %")]
    capture["ctx"]["ZRO"][0] = "40000000"
    old = dict(now_doc, close_ms=last - H4)
    check = signal.checklist(f, MOMENTUM, capture=capture, now_doc=old, oi_72h={"ZRO": D("38342693")}, now_ms=NOW)
    assert [x["state"] for x in check["rows"]] == ["stale", "pass", "pass"]
    assert signal.alerts_of(check) == [("stale", "Stale · Trend · 13 Oct 10:00")]
    io_ = io()
    small = {"t_ms": NOW, "ctx": {"IO": ["6700000", "0.16493", "0.165", "0.000013", "2880000"]}}
    check = signal.checklist(io_, TTTTT, capture=small, now_ms=NOW)
    assert check["rows"] == [] and signal.alerts_of(check) == []        # a divergence alone: an event, no condition


def test_the_overview_four_identical_tiles_neutral_absent_is_a_dash_with_its_cause_stale_is_dated():
    spot = {"covered": True, "cvd": {"usd": "-2412345", "volume": "25700000", "close_ms": NOW // H4 * H4},
            "book": {"imbalance": "0.3712", "at_ms": NOW, "bids": "586200", "asks": "270400"}}
    perps = {"oi_usd": D("82297996"), "oi_24h_pct": D("-4.598"), "funding_h_pct": D("-0.0016"),
             "funding_yr_pct": D("-14.016")}
    html = market.overview(spot, perps, now_ms=NOW, perps_at_ms=NOW)
    text = [t.strip() for t in re.sub(r"<[^>]+>", "|", html).split("|") if t.strip()]
    assert text == ["CVD 24h · spot buys − sells", "−$2.4M", "of $25.7M", "Book ±5 % · bids − asks", "+37 %",
                    "$586.2K · $270.4K", "OI 24h", "$82.3M", "−4.6 %", "Funding · shorts pay", "−0.0016 %/h", "−14 %/yr"]
    assert html.count('class="tile"') == 4 and "pos" not in html and "neg" not in html       # no vote colour
    assert "Funding · longs pay" in market.overview(spot, dict(perps, funding_h_pct=D("0.0013"), funding_yr_pct=D("11.4")),
                                                    now_ms=NOW, perps_at_ms=NOW)
    none = market.overview({"covered": False, "cvd": None, "book": None}, None, now_ms=NOW, perps_at_ms=None)
    assert [t for t in re.sub(r"<[^>]+>", "|", none).split("|") if t.strip()] == [
        "CVD 24h · spot buys − sells", "—", "no spot venue", "Book ±5 % · bids − asks", "—", "no spot venue",
        "OI 24h", "—", "not captured", "Funding", "—", "not captured"]
    old = dict(spot, cvd=dict(spot["cvd"], close_ms=NOW // H4 * H4 - 3 * H4))
    stale = market.overview(old, perps, now_ms=NOW, perps_at_ms=NOW)
    assert 'class="tile stale"' in stale and "13 Oct 02:00" in stale


def test_the_checklist_block_one_line_per_rule_the_state_by_the_now_value():
    check = {"at_ms": NOW, "rows": [{"label": "Vol 24h", "rule": "> $5M", "detection": "$5.2M", "now": "$2.9M",
                                     "state": "fail"}]}
    import html as _h
    html = market.checklist_block(check, venues="Binance, Coinbase")
    text = [_h.unescape(t.strip()) for t in re.sub(r"<[^>]+>", "|", html).split("|") if t.strip()]
    assert text == ["Checklist", "Detection", "Now · 15:40", "Vol 24h · > $5M", "$5.2M", "$2.9M",
                    "Spot · Binance, Coinbase · Perps · Hyperliquid · 15:40"]
    assert 'class="n fail"' in html and "✓" not in html and market.CHECKLIST == "Checklist"
    assert "Checklist · entry" in market.checklist_block(check, entry=True)


def test_the_stop_distance_follows_the_live_price_in_the_browser():
    from openinterests.research.momentum_breakout import ui
    js = ui.LIVE_JS
    assert '[data-stopd]' in js and 'r.dataset.kind==="plan"' in js and '"stop −"' in js


def test_a_recommendation_s_page_has_the_new_top_and_no_market_bar(tmp_path):
    import json
    from openinterests.research.momentum_breakout import market as m
    (tmp_path / "strategies" / "ttttt").mkdir(parents=True)
    (tmp_path / "strategies" / "ttttt" / "v4.json").write_text(json.dumps(TTTTT))
    f = io()
    f["strategy"] = {"id": "ttttt", "name": "Ttttt", "version": 4}
    capture = {"t_ms": NOW, "ctx": {"IO": ["6700000", "0.16493", "0.165", "0.000013", "2880000"]},
               "prev_day": {"IO": "0.1749"}}

    def down(url):
        raise OSError("down")
    tops = signal.tops(tmp_path, [f], now_ms=NOW, capture=capture, get=down)
    assert tops[f["plan_id"]]["spot"] == {"covered": True, "cvd": None, "book": None}
    files = m.pages([f], root=tmp_path, capture=capture, marks={}, scan=None, now_ms=NOW, tops=tops)
    page = files["market/io/index.html"]
    assert 'class="sig"' in page and "Bearish divergence" in page and "Daily · 12 Oct 18:00" in page
    assert 'class="mstrip"' not in page and "Countdown" not in page and 'class="tiles"' in page
    assert "Vol 24h" not in page and "−5.7 %" in page              # the universe's floor is no condition
    #: Ttttt's rules are its divergence alone, an event: no condition, no block
    assert 'class="chk"' not in page and "Why this plan" not in page
    #: without the caller's `top` (a page rendered by the order path's own tests), the former top
    plain = m.pages([f], root=tmp_path, capture=capture, marks={}, scan=None, now_ms=NOW)["market/io/index.html"]
    assert 'class="mstrip"' in plain and 'class="sig"' not in plain


def test_the_perps_values_from_the_capture_and_the_shown_texts():
    values = ["40645000", "2.0248", "2.03", "-0.000016", "43200000"]
    got = market.perps(values, before=D("42604000"))
    assert (got["oi_usd"], got["oi_24h_pct"], got["funding_h_pct"], got["funding_yr_pct"]) == (
        D("82297996.0000"), D("-4.598"), D("-0.0016"), D("-14.016"))
    assert market.perps(values, before=None)["oi_24h_pct"] is None and market.perps(None, before=None) is None
    assert market.money_signed(D("-2412345")) == "−$2.4M" and market.money_signed(D("349700")) == "+$349.7K"
    assert market.pct_signed(D("0.3712")) == "+37 %" and market.pct_signed(D("-0.004")) == "0 %"


def test_the_styles_of_the_tiles_the_checklist_and_the_phone_s_chart_are_served():
    css = market.CSS
    assert ".tiles{" in css and ".tile b{" in css and ".chk .cr .n.fail{" in css
    assert "@media(max-width:899px){.chartbox{height:232px}}" in css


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