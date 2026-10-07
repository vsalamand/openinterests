"""THE DIVERGENCE PREVIEW (mandate §7, §8.5, §8.7): the golden cases told — TAO's alert live
with the message it would carry (shown, never sent), AVAX raising nothing under RSI and CVD,
SUI's alert extended once and expired — in the preview, its Binance USDⓈ-M source named
in every rendering with the list's coverage, one klines request per contract."""
from __future__ import annotations

import copy

from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum, preview, story
from tests.test_strategies_divergence import NOON, at, candles, deltas
from tests.test_strategies_divergence_criterion import crit

H4, DAY = 4 * 3_600_000, 86_400_000


def reading(coin, when):
    return ev.Reading(coin=coin, signal_candle_ms=when - H4, at_ms=when, four_hours=candles(coin),
                      deltas={"4h": deltas(coin)})


def test_tao_s_alert_lives_with_the_message_it_would_carry():
    t = story.tell(reading("TAO", NOON), crit(indicator="both"), NOON)
    assert (t["state"], t["why"]) == ("Alert", "fired 6 Oct 10:00 · extended 1×")
    assert t["rows"] == [
        ["Price pivot highs", "309.44 → 309.99", "6 Oct 14:00 → 7 Oct 02:00 Paris · higher high · confirmed 7 Oct 14:00"],
        ["RSI 14 at the pivots", "50.3 → 41.0", "lower high: diverges"],
        ["CVD at the pivots", "−903k → −914k",
         "Binance USDⓈ-M TAOUSDT · net −10.6k between the pivots · lower high: diverges · cumulated over 30 days"],
        ["Alert lives until", "a 4h close above 309.99 or 9 Oct 14:00 Paris", "fired 6 Oct 10:00 · extended 1×"]]
    assert t["message"] == (
        "TAO · bearish divergence 4h\nPrice 309.44 → 309.99 (6 Oct 14:00 → 7 Oct 02:00), RSI 50.3 → 41.0, CVD lower "
        "(Binance USDⓈ-M). Confirmed at the 14:00 close. Valid until a 4h close above 309.99, at the latest 9 Oct 14:00. "
        "Not a plan.")


def test_avax_raises_nothing_under_rsi_and_cvd_and_sui_s_alert_expires_once_extended():
    t = story.tell(reading("AVAX", at(1, 12)), crit("bullish", "both"), at(1, 12))
    assert (t["state"], t["why"], t["message"]) == ("No alert", "RSI and the CVD do not both diverge", None)
    assert t["rows"][1][2] == "higher low: diverges" and t["rows"][2][2].endswith("higher low: does not diverge · cumulated over 30 days")
    t = story.tell(reading("AVAX", at(1, 12)), crit("bullish"), at(1, 12))
    assert t["rows"][-1] == ["Alert lives until", "a 4h close below 10.779 or 3 Oct 14:00 Paris", "fired 1 Oct 14:00"]
    t = story.tell(reading("SUI", at(30, 8)), crit(), at(30, 8))
    assert (t["state"], t["why"]) == ("Expired", "one alert, extended 1×, ended after 12 candles")
    assert t["rows"][-1] == ["Alert ended", "30 Sep 10:00", "fired 27 Sep 22:00 · extended 1× · 12 candles"]
    assert story.tell(reading("SUI", at(28, 8)), crit(), at(28, 8))["message"].startswith(
        "SUI · bearish divergence 4h\nPrice 1.2888 → 1.294 (27 Sep 10:00 → 27 Sep 22:00), RSI 71.9 → 71.2. Confirmed")


def test_a_missing_kline_and_no_equivalent_are_told_undecidable():
    r = reading("TAO", NOON)
    r.deltas = {"4h": {k: v for k, v in deltas("TAO").items() if k not in (at(5, 12), at(6, 20))}}
    t = story.tell(r, crit(indicator="cvd"), NOON)
    assert (t["state"], t["why"]) == ("No alert", "the CVD cannot be judged")
    assert t["rows"][-1] == ["CVD at the pivots", "unknown",
                             "Binance USDⓈ-M TAOUSDT · kline missing for the candle of 6 Oct 22:00 Paris · undecidable"]
    r.deltas = {"4h": "no Binance USDⓈ-M equivalent"}
    assert story.tell(r, crit(indicator="cvd"), NOON)["rows"][-1][2] == "Binance USDⓈ-M TAOUSDT · no Binance USDⓈ-M equivalent · undecidable"


def test_the_preview_reads_one_klines_request_per_contract_and_names_its_source(tmp_path):
    doc = copy.deepcopy(momentum.version(4))
    doc["result"] = {"kind": "watch", "template": {}}
    doc["selection"]["criteria"] = [crit(indicator="both")]
    asked = []

    def read(coin, interval, start, end, pacer=None):
        return [k for k in candles(coin) if start <= k["t"] <= end] if interval == "4h" and coin == "TAO" else []

    def contexts(pacer=None, sizes=False):
        return {"t_ms": NOON + 9_000, "ctx": {c: ("1", "1", "1", "0", "90000000") for c in ("TAO", "xyz:TSLA")}, "sizes": {}}

    def klines(coin, interval, start, end):
        asked.append((coin, interval, start, end))
        if coin == "xyz:TSLA":
            raise preview.binance.Unavailable("no Binance USDⓈ-M equivalent")
        return {k: v for k, v in deltas(coin).items() if start <= k < end}
    out = preview.run(doc, ["TAO", "xyz:TSLA"], root=tmp_path, now_ms=NOON + 9_000, read=read, contexts=contexts,
                      klines=klines)
    assert asked == [("TAO", "4h", NOON + 9_000 - 40 * DAY, NOON), ("xyz:TSLA", "4h", NOON + 9_000 - 40 * DAY, NOON)]
    assert out["cvd"].startswith("Binance USDⓈ-M list v1 of 2026-10-07: 173 Hyperliquid contracts")
    tao, tsla = (row["verdicts"][1] for row in out["instruments"])
    assert tao["state"] == "pass" and "Binance USDⓈ-M TAOUSDT" in tao["shown"] and tao["story"]["state"] == "Alert"
    assert (tsla["state"], tsla["reason"], tsla["story"]["state"]) == ("undecidable", "no closed candle", "No alert")
    rsi_only = copy.deepcopy(doc)
    rsi_only["selection"]["criteria"] = [crit()]
    asked.clear()
    assert preview.run(rsi_only, ["TAO"], root=tmp_path, now_ms=NOON + 9_000, read=read, contexts=contexts,
                       klines=klines)["cvd"] is None and asked == []


def test_a_live_alert_is_told_over_a_later_divergence_that_raised_nothing():
    """AVAX on 16 Sep 04:00 UTC: the bullish alert of 14 Sep still lives while a later pair
    of lows does not diverge; the story tells the alert, as the verdict reads it."""
    when = 1789531200000                                               # 2026-09-16 04:00 UTC
    r = reading("AVAX", when)
    t, v = story.tell(r, crit("bullish"), when), ev.judge(crit("bullish"), r)
    assert (t["state"], t["why"], t["rows"][0][1]) == ("Alert", "fired 14 Sep 14:00", "7.2735 → 7.2563")
    assert v.value.startswith("7.2735 → 7.2563") and v.state == "pass"
