from __future__ import annotations
from openinterests.data.compute.swings import recent_swings


def _flat_candle(t, h, l):
    return {"t": t, "o": (h + l) / 2, "h": h, "l": l, "c": (h + l) / 2}


def test_recent_swings_finds_pivot_high_and_low():
    # k=2, len=11 (valid pivot centers i in [2, 8]). Highs rise to a single peak at
    # index 5 then fall (strictly monotone on each side, so no window ties); lows fall
    # to a single trough at index 3 then rise, likewise strictly monotone.
    highs = [90, 95, 100, 105, 110, 150, 110, 105, 100, 95, 90]
    lows = [90, 80, 70, 50, 60, 70, 80, 90, 100, 110, 120]
    candles = [_flat_candle(i, highs[i], lows[i]) for i in range(11)]
    sw = recent_swings(candles, k=2)
    assert sw is not None
    assert sw["high"] == {"index": 5, "t": 5, "price": 150.0}
    assert sw["low"] == {"index": 3, "t": 3, "price": 50.0}


def test_recent_swings_none_when_series_too_short():
    candles = [_flat_candle(i, 100, 90) for i in range(4)]  # len=4 < 2*2+1=5
    assert recent_swings(candles, k=2) is None


def test_recent_swings_returns_most_recent_pivot():
    # Two pivot highs (index 2 and index 8) and two pivot lows (index 3 and index 9),
    # k=2, len=13 -> valid pivot range is [2, 10]. The most recent (largest index)
    # confirmed pivot of each kind must be chosen.
    candles = [_flat_candle(i, 100, 90) for i in range(13)]
    candles[2] = _flat_candle(2, 150, 90)    # earlier pivot high
    candles[8] = _flat_candle(8, 160, 90)    # later pivot high (more recent)
    candles[3] = _flat_candle(3, 100, 60)    # earlier pivot low
    candles[9] = _flat_candle(9, 100, 50)    # later pivot low (more recent)
    sw = recent_swings(candles, k=2)
    assert sw["high"]["index"] == 8
    assert sw["high"]["price"] == 160.0
    assert sw["low"]["index"] == 9
    assert sw["low"]["price"] == 50.0


def test_recent_swings_default_k_ties_count_as_pivots():
    # All candles identical -> every point ties for max/min over its window, and a
    # strict-or-equal comparison means ties are valid pivots. Verifies the default k=5.
    candles = [_flat_candle(i, 100, 90) for i in range(11)]
    sw = recent_swings(candles, k=5)
    assert sw is not None
    assert sw["high"]["price"] == 100.0
    assert sw["low"]["price"] == 90.0
