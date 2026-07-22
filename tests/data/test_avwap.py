from __future__ import annotations
from openinterests.data.compute.avwap import avwap_from


def _candle(t, h, l, c, v):
    return {"t": t, "o": c, "h": h, "l": l, "c": c, "v": v}


def test_avwap_none_before_anchor_and_equals_tp_at_anchor():
    candles = [
        _candle(0, 110, 90, 100, 10),
        _candle(1, 120, 100, 110, 20),
        _candle(2, 130, 110, 120, 30),
    ]
    out = avwap_from(candles, anchor_index=1)
    assert len(out) == len(candles)
    assert out[0] is None
    tp1 = (120 + 100 + 110) / 3
    assert round(out[1], 6) == round(tp1, 6)


def test_avwap_running_value_matches_hand_computed_vwap():
    candles = [
        _candle(0, 110, 90, 100, 10),
        _candle(1, 120, 100, 110, 20),
        _candle(2, 130, 110, 120, 30),
    ]
    out = avwap_from(candles, anchor_index=0)
    tp0 = (110 + 90 + 100) / 3
    tp1 = (120 + 100 + 110) / 3
    tp2 = (130 + 110 + 120) / 3
    expected2 = (tp0 * 10 + tp1 * 20 + tp2 * 30) / (10 + 20 + 30)
    assert round(out[0], 6) == round(tp0, 6)
    assert round(out[2], 6) == round(expected2, 6)


def test_avwap_guards_zero_volume():
    candles = [
        _candle(0, 110, 90, 100, 0),
        _candle(1, 120, 100, 110, 0),
    ]
    out = avwap_from(candles, anchor_index=0)
    assert out == [None, None]


def test_avwap_same_length_as_input():
    candles = [_candle(i, 110, 90, 100, 1) for i in range(7)]
    out = avwap_from(candles, anchor_index=4)
    assert len(out) == len(candles)
    assert out[:4] == [None, None, None, None]
    assert all(v is not None for v in out[4:])
