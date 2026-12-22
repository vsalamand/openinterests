"""THE ONE RSI DIVERGENCE DETECTION (epic-pre-order-review, technical design 2.9.0, AD-123, AT-62; PRD 4.6 PO-REQ-114,
PO-REQ-119): `divergence.standing` on a unit's last 200 closed candles, its two pivots with their times, prices and RSI
values, ended at the first close beyond its second pivot, the hidden divergence of the same pivots recorded; and
`last_regular`, the facts pass's and the alerts' reader, its side while it has not ended.

Vincent, 2026-12-22: « Le rsi divergence est important. Et c'est quelque chose que je regarde pour confirmer un
trade »."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.ideas.strategies import divergence as dv

H = 3_600_000


def bars(closes, t0: int = 0) -> list:
    """Closed 1h candles whose high, low and close are the close (`test_market_data_tiles`' frozen candles)."""
    return [{"t": t0 + i * H, "o": x, "h": x, "l": x, "c": x}
            for i, x in ((i, D(f"{c:.6f}")) for i, c in enumerate(closes))]


def walk(points) -> list:
    """Closes joining `points` (index, price) by straight lines."""
    out = []
    for (i0, p0), (i1, p1) in zip(points, points[1:]):
        out += [p0 + (p1 - p0) * k / (i1 - i0) for k in range(i1 - i0)]
    return out + [points[-1][1]]


#: A STRONG CLIMB TO 120, A PULL BACK, A SLOW GRIND TO A MARGINALLY HIGHER 121, THEN A FALL: RSI lower on the second high
BEARISH = [(0, 100), (20, 120), (30, 110), (60, 121), (70, 112)]


def test_at62_a_higher_high_on_a_lower_rsi_high_is_bearish_with_both_pivots_and_their_rsi():
    got = dv.standing(bars(walk(BEARISH)))
    assert got["side"] == "bearish" and got["ended"] is False and got["ended_t"] is None
    assert (got["first"]["t"], got["first"]["price"]) == (20 * H, D("120"))
    assert (got["second"]["t"], got["second"]["price"], got["second"]["index"]) == (60 * H, D("121"), 60)
    assert got["second"]["rsi"] < got["first"]["rsi"]
    assert got["candles"] == 71
    assert dv.last_regular(bars(walk(BEARISH))) == "bearish"


def test_at62_a_close_above_the_second_pivot_ends_it_with_its_time_and_the_word_is_not_handed_on():
    """PO-REQ-114: from the first close beyond the second pivot's price the divergence has ended: recorded with its
    time, said nowhere (`last_regular` None), and never the other type's older divergence in its place."""
    closes = walk(BEARISH + [(80, 125)])
    cs = bars(closes)
    got = dv.standing(cs)
    first_above = next(i for i, c in enumerate(closes) if i > 60 and c > 121)
    assert got["side"] == "bearish" and got["ended"] is True and got["ended_t"] == first_above * H
    assert dv.last_regular(cs) is None
    #: ONE CANDLE BEFORE THAT CLOSE, it still stands
    before = dv.standing(cs[:first_above])
    assert before["side"] == "bearish" and before["ended"] is False
    assert dv.last_regular(cs[:first_above]) == "bearish"


def test_at62_a_higher_low_with_a_lower_rsi_low_is_a_hidden_bullish_recorded_and_no_regular_divergence():
    """PO-REQ-119: the hidden divergence of the same last two pivots, recorded only."""
    cs = bars(walk([(0, 100), (20, 120), (30, 110), (60, 119), (70, 112), (80, 118)]))
    got = dv.standing(cs)
    assert got["side"] is None and got["first"] is None and got["second"] is None and got["ended"] is False
    hidden = got["hidden"]
    assert hidden["side"] == "bullish"
    assert (hidden["first"]["price"], hidden["second"]["price"]) == (D("110"), D("112"))
    assert hidden["second"]["rsi"] < hidden["first"]["rsi"]
    assert dv.last_regular(cs) is None


def test_at62_260_candles_and_their_last_200_give_the_same_result():
    """Wilder's RSI depends on where its series starts: the detection reads the last `RSI_CANDLES` = 200 closed
    candles, so a caller holding 260 and one holding 200 agree at one close."""
    assert dv.RSI_CANDLES == 200
    noise = [100 + (i % 7) * 0.4 - (i % 3) * 0.5 for i in range(189)]
    closes = noise + walk([(0, 100), (20, 120), (30, 110), (60, 121), (70, 112)])
    cs = bars(closes)
    assert len(cs) == 260
    whole, last = dv.standing(cs), dv.standing(cs[-200:])
    assert whole == last and whole["side"] == "bearish" and whole["candles"] == 200
    assert dv.last_regular(cs) == dv.last_regular(cs[-200:]) == "bearish"


def test_at62_last_regular_is_standing_s_side_while_it_has_not_ended():
    for points in (BEARISH, BEARISH + [(80, 125)], [(0, 120), (20, 100), (30, 110), (60, 99), (70, 108)],
                   [(0, 120), (20, 100), (30, 110), (60, 99), (70, 108), (80, 95)],
                   [(0, 110), (15, 100), (30, 110), (40, 105), (55, 125), (65, 118)]):
        cs = bars(walk(points))
        got = dv.standing(cs)
        want = None if got is None or got["ended"] else got["side"]
        assert dv.last_regular(cs) == want, points


def test_too_few_candles_hold_no_divergence():
    assert dv.standing(bars([100 + i for i in range(11)])) is None
    assert dv.last_regular(bars([100 + i for i in range(11)])) is None
