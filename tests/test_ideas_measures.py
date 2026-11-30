"""The shared measures of trading system no. 1 — lot C1 (openinterests-reviews, 77-trade-like-a-machine/v2,
18-passage-opus-mesures.md).

Written before the module. Every expected number is derived by hand in the comments, on candles written here; the
Wilder and EMA cases use a small n so that each step can be checked on paper. What already existed
(`indicators.ema_last`, `atr_last`, the swing pivots of `strategies/sweep.py`) is read through `measures`, the one
module the engines import: these tests pin the seeds and the timing they must keep.
"""
from __future__ import annotations

import ast
import os
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import indicators
from openinterests.ideas import measures as ms

DAY_MS = 86_400_000
FOUR_HOURS_MS = 14_400_000
MODULE = Path(ms.__file__)


def candle(i, o, h, l, c, v="1", step=DAY_MS):
    return {"t": i * step, "o": D(str(o)), "h": D(str(h)), "l": D(str(l)), "c": D(str(c)), "v": D(str(v))}


def flat(i, price, step=DAY_MS):
    return candle(i, price, price, price, price, step=step)


# -- the closed-candles guard: the reference instant is an argument, never the clock ------------------------------

def test_a_candle_is_closed_only_once_its_last_millisecond_has_passed():
    # a 4h candle opening at 0 covers 0 … 14 399 999 ms: closed iff 0 + 14 400 000 − 1 < instant
    cs = [flat(0, 10, FOUR_HOURS_MS)]
    with pytest.raises(ms.NotClosed):
        ms.require_closed(cs, FOUR_HOURS_MS, 14_399_999)
    assert ms.require_closed(cs, FOUR_HOURS_MS, 14_400_000) is cs


def test_a_series_whose_last_candle_is_still_open_is_refused_whole():
    # three Daily candles opening at days 0, 1, 2; at the instant 2 days + 12 h the third is still open
    cs = [flat(i, 10) for i in range(3)]
    with pytest.raises(ms.NotClosed):
        ms.require_closed(cs, DAY_MS, 2 * DAY_MS + DAY_MS // 2)
    assert ms.require_closed(cs, DAY_MS, 3 * DAY_MS) is cs


def test_a_gap_in_the_series_is_refused_never_bridged():
    # days 0, 1, 3: day 2 is missing — a measure across it would read a close two days old as the previous one
    cs = [flat(0, 10), flat(1, 10), flat(3, 10)]
    with pytest.raises(ms.Gap):
        ms.require_closed(cs, DAY_MS, 10 * DAY_MS)


@pytest.mark.parametrize("instant", [5 * DAY_MS, 5 * DAY_MS + 1])
def test_a_series_missing_its_last_closed_candle_is_refused(instant):
    # days 0 … 3 served; day 4 closes at 5 days − 1 ms < instant: it is the last closed candle and it is missing —
    # day 3 is not « the last closed candle », a hole at the end is a hole
    cs = [flat(i, 10) for i in range(4)]
    with pytest.raises(ms.Gap):
        ms.require_closed(cs, DAY_MS, instant)


def test_a_series_ending_on_the_last_closed_candle_passes():
    # day 4 still open at 5 days − 1 ms (4 days + 1 day − 1 is not < it): day 3 is the last closed candle
    cs = [flat(i, 10) for i in range(4)]
    assert ms.require_closed(cs, DAY_MS, 5 * DAY_MS - 1) is cs


@pytest.mark.parametrize("days", [(0, 2, 1), (0, 1, 1)])
def test_a_series_out_of_order_or_with_a_repeated_candle_is_refused(days):
    with pytest.raises(ms.Gap):
        ms.require_closed([flat(d, 10) for d in days], DAY_MS, 10 * DAY_MS)


def test_an_empty_series_has_nothing_to_refuse():
    assert ms.require_closed([], DAY_MS, 0) == []


def test_the_guard_failures_are_not_evaluable_never_a_value():
    assert issubclass(ms.NotClosed, ms.NotEvaluable) and issubclass(ms.Gap, ms.NotEvaluable)


# -- the true range: one function, the one the Wilder ATR and the ADX already compute with -------------------------

@pytest.mark.parametrize("prev_close,h,l,expected", [
    (10, 12, 9, 3),      # inside: max(12 − 9 = 3, |12 − 10| = 2, |9 − 10| = 1) = 3
    (10, 15, 13, 5),     # gap up: max(2, |15 − 10| = 5, |13 − 10| = 3) = 5
    (10, 8, 7, 3),       # gap down: max(1, |8 − 10| = 2, |7 − 10| = 3) = 3
    (10, 11, 11, 1),     # candle without range: max(0, |11 − 10| = 1, 1) = 1
    (10, 10, 10, 0),     # without range, at the previous close: 0
])
def test_the_true_range_by_hand(prev_close, h, l, expected):
    assert ms.true_range(flat(0, prev_close), candle(1, l, h, l, l)) == D(expected)


def test_the_true_range_is_the_one_of_the_indicators_not_a_copy():
    assert ms.true_range is indicators.true_range


# -- the seeds: EMA by the SMA of its first n closes, Wilder by the mean of its first period ------------------------

def test_the_ema_is_seeded_by_the_sma_of_its_first_n_closes():
    # closes 10, 11, 12, 14, 13, n = 3, α = 2 / 4 = 0.5
    # seed: (10 + 11 + 12) / 3 = 11; then 0.5 × 14 + 0.5 × 11 = 12.5; then 0.5 × 13 + 0.5 × 12.5 = 12.75
    # (seeded by the first close instead, as the admin prototype did: 10, 10.5, 11.25, 12.625, 12.8125)
    cs = [flat(i, c) for i, c in enumerate([10, 11, 12, 14, 13])]
    assert ms.ema_last(cs, 3) == D("12.75")


def test_the_wilder_atr_is_seeded_by_the_mean_of_its_first_period():
    # true ranges from the second candle: 3, 2, 2, 6 (by hand below), n = 3
    #   c1 h 12 l 9 after 10: max(3, 2, 1) = 3;  c2 h 13 l 11 after 11: max(2, 2, 0) = 2
    #   c3 h 12 l 10 after 12: max(2, 0, 2) = 2; c4 h 16 l 10 after 10: max(6, 6, 0) = 6
    # seed (3 + 2 + 2) / 3 = 7/3; then (7/3 × 2 + 6) / 3 = 32/9
    # (seeded by the first range instead: 3, 8/3, 22/9, 98/27)
    cs = [flat(0, 10), candle(1, 10, 12, 9, 11), candle(2, 11, 13, 11, 12), candle(3, 12, 12, 10, 10),
          candle(4, 10, 16, 10, 15)]
    assert round(ms.atr_last(cs, 3), 20) == round(D(32) / D(9), 20)


def test_the_ema_and_the_atr_are_the_indicators_not_copies():
    assert ms.ema_last is indicators.ema_last and ms.atr_last is indicators.atr_last


@pytest.mark.parametrize("call", [lambda cs: ms.ema_last(cs, 3), lambda cs: ms.atr_last(cs, 3),
                                  lambda cs: ms.sma_last(cs, 4)])
def test_too_short_a_history_raises_never_a_value(call):
    # EMA 3 needs 3 closes, ATR 3 needs 4 candles (3 ranges), SMA 4 needs 4 closes: 2 candles give none
    with pytest.raises(ms.TooShort):
        call([flat(0, 10), flat(1, 11)])


def test_flat_candles_have_no_true_range():
    assert ms.atr_last([flat(i, 7) for i in range(5)], 3) == D(0)


# -- the simple moving average ---------------------------------------------------------------------------------------

def test_the_sma_is_the_mean_of_the_last_n_closes():
    cs = [flat(i, c) for i, c in enumerate([10, 11, 12, 14, 13])]
    assert ms.sma_last(cs, 3) == D(13)          # (12 + 14 + 13) / 3 = 39 / 3
    assert ms.sma_last(cs, 5) == D(12)          # 60 / 5


def test_the_sma_edge_cases():
    assert ms.sma_last([flat(0, "10.5")], 1) == D("10.5")        # a single candle: its own close
    assert ms.sma_last([flat(i, 7) for i in range(4)], 4) == D(7)  # equal closes
    with pytest.raises(ms.TooShort):
        ms.sma_last([], 1)


# -- the lowest low of the N candles before the last --------------------------------------------------------------

def test_the_lowest_low_reads_the_n_candles_before_the_last():
    # lows by index: 9, 8, 10, 7, 11 and the last 6; n = 3 reads indexes 2, 3, 4 → min(10, 7, 11) = 7
    # (neither the last candle's 6 nor index 1's 8)
    lows = [9, 8, 10, 7, 11, 6]
    cs = [candle(i, low + 1, low + 2, low, low + 1) for i, low in enumerate(lows)]
    assert ms.low_before(cs, 3) == D(7)
    assert ms.low_before(cs, 5) == D(7)
    with pytest.raises(ms.TooShort):
        ms.low_before(cs, 6)                    # 6 candles before the last: 7 needed
    with pytest.raises(ms.TooShort):
        ms.low_before(cs[:1], 1)                # a single candle has none before it
    with pytest.raises(ms.TooShort):
        ms.low_before([], 1)


# -- Heikin-Ashi ------------------------------------------------------------------------------------------------------

def test_heikin_ashi_by_hand_seeded_by_the_first_candles_open_and_close():
    # c0 o 10 h 12 l 9 c 11: close (10 + 12 + 9 + 11) / 4 = 10.5; open, the seed, (10 + 11) / 2 = 10.5;
    #    high max(12, 10.5, 10.5) = 12; low min(9, 10.5, 10.5) = 9
    # c1 o 11 h 14 l 11 c 13: close 49 / 4 = 12.25; open (10.5 + 10.5) / 2 = 10.5; high 14; low min(11, 10.5) = 10.5
    # c2 o 13 h 15 l 12 c 12.5: close 52.5 / 4 = 13.125; open (10.5 + 12.25) / 2 = 11.375; high 15;
    #    low min(12, 11.375, 13.125) = 11.375
    # (seeded by the first open instead: c0 open 10, c1 open 10.25)
    cs = [candle(0, 10, 12, 9, 11, v=5), candle(1, 11, 14, 11, 13), candle(2, 13, 15, 12, "12.5")]
    ha = ms.heikin_ashi(cs)
    assert [(k["o"], k["h"], k["l"], k["c"]) for k in ha] == [
        (D("10.5"), D(12), D(9), D("10.5")),
        (D("10.5"), D(14), D("10.5"), D("12.25")),
        (D("11.375"), D(15), D("11.375"), D("13.125")),
    ]
    assert [(k["t"], k["v"]) for k in ha] == [(k["t"], k["v"]) for k in cs]   # time and volume carried
    assert cs[0]["o"] == D(10)                                                 # the real candles untouched


def test_heikin_ashi_edge_cases():
    assert ms.heikin_ashi([flat(0, 5)]) == [flat(0, 5)]       # one candle without range: all at 5
    flat_ha = ms.heikin_ashi([flat(i, 7) for i in range(3)])  # equal values stay equal
    assert {(k["o"], k["h"], k["l"], k["c"]) for k in flat_ha} == {(D(7),) * 4}
    with pytest.raises(ms.TooShort):
        ms.heikin_ashi([])


# -- the mean overlap of N candles -----------------------------------------------------------------------------------

def _ranges(pairs):
    return [candle(i, low, high, low, low) for i, (low, high) in enumerate(pairs)]


def test_the_mean_overlap_by_hand():
    # each candle's range shared with the previous candle's, over its own range:
    #   c1 [11, 13] on c0 [10, 12]: shared [11, 12] = 1, over 2 → 0.5
    #   c2 [13, 15] on [11, 13]: shared [13, 13] = 0 → 0
    #   c3 [12, 16] on [13, 15]: shared [13, 15] = 2, over 4 → 0.5
    #   c4 [14, 14] on [12, 16]: no range, its price inside the previous range → 1
    #   c5 [20, 22] on [14, 14]: nothing shared → 0
    cs = _ranges([(10, 12), (11, 13), (13, 15), (12, 16), (14, 14), (20, 22)])
    assert ms.overlap_mean(cs[:4], 3) == D(1) / D(3)        # (0.5 + 0 + 0.5) / 3
    assert ms.overlap_mean(cs, 5) == D("0.4")               # (0.5 + 0 + 0.5 + 1 + 0) / 5
    assert ms.overlap_mean(cs, 2) == D("0.5")               # (1 + 0) / 2


def test_the_mean_overlap_edge_cases():
    assert ms.overlap_mean(_ranges([(10, 12)] * 4), 3) == D(1)          # equal candles overlap whole
    assert ms.overlap_mean(_ranges([(10, 10), (11, 11)]), 1) == D(0)    # two points apart share nothing
    assert ms.overlap_mean(_ranges([(10, 12), (12, 12)]), 1) == D(1)    # a point on the previous high is inside
    with pytest.raises(ms.TooShort):
        ms.overlap_mean(_ranges([(10, 12)] * 3), 3)                    # 3 overlaps need 4 candles
    with pytest.raises(ms.TooShort):
        ms.overlap_mean(_ranges([(10, 12)]), 1)                        # a single candle has no previous one
    with pytest.raises(ms.TooShort):
        ms.overlap_mean([], 1)


# -- the relative strength over a window, in ATR (M2) ----------------------------------------------------------------

def _asset():
    # true ranges (n = 2): a1 max(3, 2, 1) = 3; a2 h 13 l 11 after 11: max(2, 2, 0) = 2 → ATR at a2 (3 + 2) / 2 = 2.5
    return [flat(0, 10), candle(1, 10, 12, 9, 11), candle(2, 11, 13, 11, 12), candle(3, 12, 15, 12, 14),
            candle(4, 14, 16, 13, 15)]


def _reference():
    # true ranges (n = 2): r1 max(4, 4, 0) = 4; r2 h 104 l 100 after 102: max(4, 2, 2) = 4 → ATR at r2 = 4
    return [flat(0, 100), candle(1, 100, 104, 100, 102), candle(2, 102, 104, 100, 101), candle(3, 101, 103, 99, 100),
            candle(4, 100, 104, 100, 103)]


def test_the_relative_strength_by_hand_with_the_atr_known_at_the_start():
    # window from a2 (excluded) to a4 (included): ΔA = 15 − 12 = 3, over 2.5 → 1.2; ΔR = 103 − 101 = 2, over 4 → 0.5
    # FR = 1.2 − 0.5 = 0.7 (the asset's ATR at a4 would be 2.875: it is not the one read)
    assert ms.relative_strength(_asset(), _reference(), 2 * DAY_MS, 4 * DAY_MS, n=2) == D("0.7")


def test_the_relative_strength_never_reads_a_candle_after_the_window():
    a, r = _asset(), _reference()
    a.append(candle(5, 15, 90, 1, 80))          # a later candle, wild: nothing in the window changes
    r.append(candle(5, 103, 500, 50, 60))
    assert ms.relative_strength(a, r, 2 * DAY_MS, 4 * DAY_MS, n=2) == D("0.7")


def test_the_relative_strength_needs_the_atr_history_at_the_start():
    # ATR 2 at a1 needs 3 candles up to it; only a0 and a1 exist → too short, never a value
    with pytest.raises(ms.TooShort):
        ms.relative_strength(_asset(), _reference(), 1 * DAY_MS, 4 * DAY_MS, n=2)


def test_the_relative_strength_needs_both_ends_of_the_window():
    with pytest.raises(ms.TooShort):                          # the window's end is not served yet
        ms.relative_strength(_asset(), _reference(), 2 * DAY_MS, 5 * DAY_MS, n=2)
    with pytest.raises(ms.TooShort):                          # the reference lacks the window's end
        ms.relative_strength(_asset(), _reference()[:4], 2 * DAY_MS, 4 * DAY_MS, n=2)
    with pytest.raises(ValueError):                           # an empty window is no window
        ms.relative_strength(_asset(), _reference(), 4 * DAY_MS, 4 * DAY_MS, n=2)


def test_a_reference_without_range_makes_the_relative_strength_not_evaluable():
    # equal values: the reference's ATR is 0, its move over its ATR has no value
    with pytest.raises(ms.NotEvaluable):
        ms.relative_strength(_asset(), [flat(i, 100) for i in range(5)], 2 * DAY_MS, 4 * DAY_MS, n=2)


# -- the pivots: the existing swing pivots, never known before their N-th candle after -----------------------------

#: highs and lows by index; with N = 2 the pivot highs are index 2 (15) and index 7 (18), the pivot low index 4 (9)
HIGHS = [10, 11, 15, 12, 11, 13, 12, 18, 11, 10]
LOWS = [9, "9.5", 12, 10, 9, 11, "10.5", 14, 8, 9]
SERIES = [candle(i, LOWS[i], h, LOWS[i], h) for i, h in enumerate(HIGHS)]


def test_the_pivots_are_the_sweep_ones_not_a_fourth_copy():
    from openinterests.ideas.strategies import sweep
    assert ms.pivots is sweep.pivots and ms.last_pivot is sweep.last_pivot


def test_a_pivot_appears_only_with_its_nth_candle_after():
    # index 2's high (15) beats indexes 0, 1, 3, 4: known once index 4 has closed, i.e. on the 5 first candles
    assert ms.pivots(SERIES[:4], 2, "high") == []
    assert ms.pivots(SERIES[:5], 2, "high") == [(2, D(15))]
    assert ms.pivots(SERIES, 2, "high") == [(2, D(15)), (7, D(18))]
    assert ms.pivots(SERIES, 2, "low") == [(4, D(9))]   # index 8's 8 waits for an index 10


@pytest.mark.parametrize("side", ["high", "low"])
@pytest.mark.parametrize("n", [1, 2, 3])
def test_no_pivot_is_ever_returned_before_n_candles_after_it(side, n):
    full = ms.pivots(SERIES, n, side)
    for length in range(len(SERIES) + 1):
        seen = ms.pivots(SERIES[:length], n, side)
        assert all(p + n <= length - 1 for p, _ in seen)        # its n candles after are all in the prefix
        assert set(seen) <= set(full)                           # and a pivot once known is never withdrawn


def test_the_last_pivot_known_when_a_candle_opens():
    # index 2 is confirmed by index 4's close: known when index 5 opens, never at index 4's opening
    assert ms.last_pivot(SERIES, 2, "high", 4) is None
    assert ms.last_pivot(SERIES, 2, "high", 5) == (D(15), 2 * DAY_MS)
    # index 7 is confirmed by index 9's close: at index 9's opening the last known one is still index 2
    assert ms.last_pivot(SERIES, 2, "high", 9) == (D(15), 2 * DAY_MS)
    assert ms.last_pivot(SERIES, 2, "high", 10) == (D(18), 7 * DAY_MS)


# -- purity: no order, no account, no network, no clock, no file -----------------------------------------------------

FORBIDDEN_PACKAGES = ("openinterests.orders", "openinterests.account", "openinterests.execution")
FORBIDDEN_MODULES = ("urllib.request", "http.client", "socket", "requests", "httpx")


def test_importing_the_measures_loads_no_order_account_or_network_module():
    code = "import sys, openinterests.ideas.measures; print('\\n'.join(sorted(sys.modules)))"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True).stdout
    loaded = set(out.split())
    assert "openinterests.ideas.measures" in loaded
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN_PACKAGES) or m in FORBIDDEN_MODULES) == []


def test_the_measures_module_imports_no_clock_and_no_file():
    names = set()
    for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.add((node.module or "").split(".")[0])
        elif isinstance(node, ast.Call) and getattr(node.func, "id", None) == "open":
            names.add("open()")
    assert names & {"time", "datetime", "os", "pathlib", "io", "random", "open()"} == set()
