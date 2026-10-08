"""Daily indicators of Momentum Breakout Swing — mandate §1 and §3bis.

Written before the module. Every expected number is derived by hand in the
comments; the Wilder cases use n = 2 so that each step can be checked on
paper, and the module is then called with the mandate's 14.
"""
from __future__ import annotations

from decimal import Decimal
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import indicators as ind

DAY_MS = 86_400_000


def candle(i, o, h, l, c, v="1"):
    return {"t": i * DAY_MS, "o": D(str(o)), "h": D(str(h)), "l": D(str(l)),
            "c": D(str(c)), "v": D(str(v))}


# Changes, close to close.

def test_changes_are_close_to_close_over_one_and_seven_candles():
    closes = [100, 101, 102, 103, 104, 105, 106, 110, 121]
    cs = [candle(i, c, c, c, c) for i, c in enumerate(closes)]
    # 24 h: 121 / 110 − 1 = +10 %; 7 days: 121 / 101 − 1 = 19.80198…%
    assert ind.change(cs, 1) == D("0.1")
    assert round(ind.change(cs, 7), 6) == D("0.198020")


# The breakout and its candle.

def test_the_twenty_day_high_excludes_the_breakout_candle():
    cs = [candle(i, 10, 10 + (i % 5), 9, 10) for i in range(25)]   # highs 10..14
    cs[3]["h"] = D("15")          # outside the 20 previous candles (index 5..24)
    cs.append(candle(25, 14, 20, 13, 19))
    assert ind.high_before(cs, 20) == D("14")


@pytest.mark.parametrize("close,passes", [("14.01", True), ("14", False)])
def test_a_breakout_closes_strictly_above_that_high(close, passes):
    cs = [candle(i, 10, 14, 9, 10) for i in range(20)] + [candle(20, 13, 15, 12, close)]
    assert ind.breakout(cs) is passes


def test_cleanliness_is_body_and_upper_wick_over_the_range():
    # o 10, h 20, l 8, c 18: range 12, body 8 → 66.67 %, upper wick 2 → 16.67 %
    body, wick = ind.cleanliness(candle(0, 10, 20, 8, 18))
    assert round(body, 4) == D("0.6667") and round(wick, 4) == D("0.1667")


def test_a_candle_without_range_has_no_cleanliness():
    assert ind.cleanliness(candle(0, 5, 5, 5, 5)) is None


# EMA 50, RSI 14, ADX 14 — Wilder, seeded by the first period's mean.

def test_the_ema_is_the_existing_one_seeded_by_its_sma():
    cs = [candle(i, 7, 7, 7, 7) for i in range(60)]
    assert ind.ema_last(cs, 50) == D("7")


def test_rsi_by_hand_with_n_2():
    # closes 10, 11, 10.5, 12, 11 → changes +1, −0.5, +1.5, −1
    # seed: gain (1 + 0)/2 = 0.5, loss (0 + 0.5)/2 = 0.25
    # +1.5: gain (0.5 + 1.5)/2 = 1, loss 0.25/2 = 0.125
    # −1:   gain 1/2 = 0.5, loss (0.125 + 1)/2 = 0.5625 → RS 8/9 → RSI 800/17
    cs = [candle(i, c, c, c, c) for i, c in enumerate([10, 11, 10.5, 12, 11])]
    assert round(ind.rsi_last(cs, 2), 6) == round(D(800) / D(17), 6)


def test_rsi_without_losses_is_100():
    cs = [candle(i, c, c, c, c) for i, c in enumerate(range(10, 30))]
    assert ind.rsi_last(cs, 14) == D(100)


def test_adx_by_hand_with_n_2():
    # (h, l, c): (10,8,9) (11,9,10.5) (12,10,11.5) (11.5,9.5,10) (13,10.5,12.5)
    # TR 2, 2, 2, 3; +DM 1, 1, 0, 1.5; −DM 0, 0, 0.5, 0
    # Wilder sums: TR 4 → 4 → 5; +DM 2 → 1 → 2; −DM 0 → 0.5 → 0.25
    # DX: 100, 100/3, 700/9 → ADX seed (100 + 100/3)/2 = 200/3,
    # then (200/3 + 700/9)/2 = 650/9
    hlc = [(10, 8, 9), (11, 9, 10.5), (12, 10, 11.5), (11.5, 9.5, 10), (13, 10.5, 12.5)]
    cs = [candle(i, c, h, l, c) for i, (h, l, c) in enumerate(hlc)]
    assert round(ind.adx_last(cs, 2), 6) == round(D(650) / D(9), 6)


def test_too_short_a_history_is_refused_not_guessed():
    cs = [candle(i, 7, 8, 6, 7) for i in range(20)]
    with pytest.raises(ind.TooShort):
        ind.adx_last(cs, 14)                    # needs 2 × 14 + 1 = 29
    with pytest.raises(ind.TooShort):
        ind.rsi_last(cs, 14 + 10)


# Relative strength against the same asset, BTC or ETH.

def test_the_comparator_is_btc_or_eth_and_never_the_asset_itself():
    assert ind.comparators("SOL") == ("BTC", "ETH")
    assert ind.comparators("BTC") == ("ETH",)
    assert ind.comparators("ETH") == ("BTC",)


@pytest.mark.parametrize("gaps,beats", [
    ((D("0.05"), D("0.10")), True),
    ((D("0.05"), D("0")), False),              # not strictly over seven days
    ((D("-0.01"), D("0.30")), False),
])
def test_it_must_beat_the_same_asset_over_both_horizons(gaps, beats):
    # instrument +10 % / +20 %, comparator chosen so that the gaps are `gaps`
    inst = (D("0.10"), D("0.20"))
    comp = (D("0.10") - gaps[0], D("0.20") - gaps[1])
    assert ind.beats(inst, comp) is beats


# Facts of one instrument, as the scan reads them.

def test_daily_facts_need_fifty_closed_candles():
    cs = [candle(i, 7, 8, 6, 7) for i in range(49)]
    with pytest.raises(ind.TooShort):
        ind.daily_facts(cs)


def test_daily_facts_name_every_value_the_filters_read():
    cs = [candle(i, 10 + i * D("0.1"), 11 + i * D("0.1"), 9 + i * D("0.1"), 10 + i * D("0.1"))
          for i in range(80)]
    facts = ind.daily_facts(cs)
    assert set(facts) == {"breakout_day_ms", "open", "high", "low", "close", "change_24h", "change_7d", "high_20", "breakout",
                          "body", "upper_wick", "ema_50", "rsi_14", "adx_14"}
    assert facts["close"] == cs[-1]["c"]


# -- the RSI after fourteen moves one way (Vincent, 2026-10-08) -----------------------------
#: Fourteen rises (or falls) first left the average loss (or gain) an int 0 divided into a
#: float 0.0; the next move against it added a Decimal to that float and raised TypeError.
#: Hand-derived: 14 moves of 1 one way, then 1 the other way — the averages 13/14 and 1/14.

def _closes(values):
    return [{"c": Decimal(str(v))} for v in values]


def test_the_rsi_after_fourteen_rises_then_a_fall():
    got = ind.rsi_last(_closes(list(range(100, 115)) + [113]), 14)
    assert got == Decimal(100) - Decimal(100) / (1 + (Decimal(13) / 14) / (Decimal(1) / 14))
    assert abs(got - Decimal("92.857142857142857")) < Decimal("1e-12")


def test_the_rsi_after_fourteen_falls_then_a_rise():
    got = ind.rsi_last(_closes(list(range(114, 99, -1)) + [101]), 14)
    assert got == Decimal(100) - Decimal(100) / (1 + (Decimal(1) / 14) / (Decimal(13) / 14))
    assert abs(got - Decimal("7.142857142857143")) < Decimal("1e-12")


def _rsi_before_2026_10_08(candles, n=14):
    """The RSI as it was until 2026-10-08, verbatim but for its name: the reference the fix
    must reproduce wherever it did not raise."""
    closes = [k["c"] for k in candles]
    moves = [b - a for a, b in zip(closes, closes[1:])]
    gain = sum(max(m, 0) for m in moves[:n]) / n
    loss = sum(max(-m, 0) for m in moves[:n]) / n
    for m in moves[n:]:
        gain = (gain * (n - 1) + max(m, 0)) / n
        loss = (loss * (n - 1) + max(-m, 0)) / n
    if loss == 0:
        return ind.HUNDRED
    return ind.HUNDRED - ind.HUNDRED / (1 + gain / loss)


def test_every_other_rsi_is_unchanged_on_the_recorded_candles():
    """Every window of up to 300 closed candles ending at each candle of every recorded series
    (BTC, AVAX, TAO on 15m, 1h, 4h, 12h and 1d, read from Hyperliquid): the same RSI to the last
    digit — 4 674 windows, none of them on the defect; the thresholds and the flat-price rule
    (no loss: 100) untouched."""
    import gzip
    import json
    from pathlib import Path
    fx = Path(__file__).parent / "fixtures"
    series = [[{"c": D(r[4])} for r in rows]
              for coin in json.loads(gzip.open(fx / "strategies" / "timeframes.json.gz").read())["raw"].values()
              for rows in coin.values()]
    compared = 0
    for s in series:
        for end in range(15, len(s) + 1):
            window = s[max(0, end - 300):end]
            try:
                before = _rsi_before_2026_10_08(window)
            except TypeError:
                continue                                    # the defect itself: no result to keep
            assert ind.rsi_last(window, 14) == before
            compared += 1
    assert compared == 4674
    assert ind.rsi_last(_closes([100] * 16), 14) == ind.HUNDRED      # flat prices: no loss, 100
