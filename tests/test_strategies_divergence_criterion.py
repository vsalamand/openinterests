"""THE DIVERGENCE CRITERION (mandate §7, §8.5): in the closed catalogue with the CVD's
source named in its rule, judged in three states on a reading — passing while its alert
lives — on the golden cases: TAO at 2026-10-07 12:00 UTC, AVAX when its alert fired, SUI
after its extension; an unmapped contract, an unread source and a missing kline are
undecidable, said why; a forming candle is never read."""
from __future__ import annotations

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import words
from tests.test_strategies_divergence import NOON, at, candles, deltas

H4 = 4 * 3_600_000


def crit(side="bearish", indicator="rsi", timeframe="4h", pivot="2"):
    return {"element": "divergence", "comparison": side, "values": [],
            "params": {"timeframe": timeframe, "indicator": indicator, "pivot": pivot}}


def judge(coin, c, when=NOON, *, source=True, holed=None):
    d = deltas(coin) if source is True else source
    if holed is not None:
        d = {k: v for k, v in d.items() if k not in holed}
    r = ev.Reading(coin=coin, signal_candle_ms=when - H4, at_ms=when, four_hours=candles(coin), deltas={"4h": d})
    return ev.judge(c, r)


def test_the_criterion_is_in_the_closed_catalogue_and_names_its_source():
    rules = {"element": "divergence", "comparison": "bearish", "values": [],
             "params": {"timeframe": "4h", "indicator": "both", "pivot": "2"}}
    errors = []
    doc._criterion(rules, "$", errors)
    assert errors == [] and "divergence" in doc.EDITABLE_ELEMENTS
    doc._criterion(dict(rules, params=dict(rules["params"], pivot="6")), "$", errors)
    doc._criterion(dict(rules, comparison="above", values=["1"]), "$", errors)
    assert len(errors) == 2
    assert words.criterion(crit(indicator="both")) == ("Momentum fading", "4h", "bearish: the last two confirmed highs — price higher, RSI 14 and Binance USDⓈ-M CVD lower; a pivot is confirmed 2 candles later")
    assert words.criterion(crit("bullish", "cvd", "Daily", "3")) == ("Momentum fading", "Daily", "bullish: the last two confirmed lows — price lower, Binance USDⓈ-M CVD higher; a pivot is confirmed 3 candles later")
    assert "Binance USDⓈ-M" in words.HELP["divergence"][0] and words.DEFAULTS["divergence"][0] == "bearish"


def test_tao_passes_at_noon_under_every_combination_its_source_named():
    want = {"rsi": "309.44 → 309.99 · RSI 50.3 → 41.0",
            "cvd": "309.44 → 309.99 · Binance USDⓈ-M TAOUSDT −10619",
            "both": "309.44 → 309.99 · RSI 50.3 → 41.0 · Binance USDⓈ-M TAOUSDT −10619",
            "either": "309.44 → 309.99 · RSI 50.3 → 41.0 · Binance USDⓈ-M TAOUSDT −10619"}
    for how, value in want.items():
        assert judge("TAO", crit(indicator=how)) == ev.Verdict("divergence", ev.PASS, value, NOON, None), how
    assert judge("TAO", crit("bullish")).reason == "no live bullish divergence"


def test_avax_fires_under_rsi_not_under_rsi_and_cvd():
    fired = at(1, 12)
    assert judge("AVAX", crit("bullish"), fired).state == ev.PASS
    assert judge("AVAX", crit("bullish"), fired).value == "10.804 → 10.779 · RSI 50.5 → 53.6"
    assert judge("AVAX", crit("bullish", "both"), fired) == ev.Verdict(
        "divergence", ev.FAIL, None, fired, "no live bullish divergence")
    assert judge("AVAX", crit("bullish"), at(1, 8)).state == ev.FAIL          # not yet confirmed
    assert judge("AVAX", crit("bullish"), NOON).state == ev.FAIL              # ended 2 Oct 20:00


def test_sui_after_its_extension_reads_the_latest_divergence():
    assert judge("SUI", crit(), at(28, 8)).value == "1.2888 → 1.294 · RSI 71.9 → 71.2"
    assert judge("SUI", crit(), at(28, 4)).value == "1.2187 → 1.2888 · RSI 75.3 → 71.9"
    assert judge("SUI", crit(), at(30, 8)).state == ev.FAIL                   # 12 candles after


def test_no_source_an_unread_source_and_a_missing_kline_are_undecidable():
    v = judge("TAO", crit(indicator="both"), source=None)
    assert (v.state, v.reason, v.value) == (ev.UNDECIDABLE, "no Binance USDⓈ-M equivalent",
                                            "309.44 → 309.99 · RSI 50.3 → 41.0 · Binance USDⓈ-M TAOUSDT unknown")
    assert judge("TAO", crit(indicator="either"), source=None).state == ev.PASS
    v = judge("TAO", crit(indicator="cvd"), source="Binance USDⓈ-M TAOUSDT klines not served (OSError)")
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "Binance USDⓈ-M TAOUSDT klines not served (OSError)")
    v = judge("TAO", crit(indicator="cvd"), holed={at(6, 20)})
    assert (v.state, v.value) == (ev.PASS, "308.58 → 309.52 · Binance USDⓈ-M TAOUSDT −9964")    # the 6 Oct alert lives
    v = judge("TAO", crit(indicator="cvd"), holed={at(5, 12), at(6, 20)})
    assert (v.state, v.reason) == (ev.UNDECIDABLE, "Binance USDⓈ-M TAOUSDT kline missing for the candle of 6 Oct 20:00 UTC")
    r = ev.Reading(coin="TAO", signal_candle_ms=NOON - H4, at_ms=NOON, four_hours="4h candles not served")
    assert ev.judge(crit(), r).reason == "4h candles not served"
    assert ev.judge(crit(timeframe="Daily"), r).reason == "Daily candles not read"


def test_a_forming_candle_is_never_read():
    full = judge("TAO", crit(), at(7, 8))                                    # the 08:00 candle still forms
    r = ev.Reading(coin="TAO", signal_candle_ms=at(7, 4), at_ms=at(7, 8),
                   four_hours=[k for k in candles("TAO") if k["t"] <= at(7, 4)], deltas={"4h": deltas("TAO")})
    assert full == ev.judge(crit(), r) and full.value == "308.58 → 309.52 · RSI 54.1 → 53.3"


def test_pivots_of_three_wait_a_candle_longer():
    """TAO's 7 Oct 00:00 high is confirmed at 12:00 with pivots of 2; with pivots of 3 it is
    not yet, and no bearish divergence lives at noon."""
    assert judge("TAO", crit(pivot="3")) == ev.Verdict("divergence", ev.FAIL, None, NOON, "no live bearish divergence")
