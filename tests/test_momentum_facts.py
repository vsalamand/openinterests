"""What a trader reads on a plan — Vincent, 2026-10-01.

The list compares the plans on the breakout volume, the 7-day
outperformance in points and Δ OI 24 h, from the scan's record; a value
missing reads « n/a ». The card states
every criterion of the Screener's Criteria section with the plan's real
values, in four groups. Every value is recorded; none is computed here.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from openinterests.research.momentum_breakout import facts as why

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())

CANDIDATE = {"coin": "COINB", "oi_now": "1061000", "oi_d1": "980000",
             "outperformance": ["0.09", "0.19"],
             "score": {"comparator": "ETH", "relative_volume_estimate": {"value": "2.1"}}}


def test_the_list_line_is_breakout_volume_7_day_outperformance_and_24_hour_oi():
    """Vincent, 2026-10-01: the breakout candle's volume over the 20 previous
    Daily candles, the 7-day outperformance in points against the comparator
    the score retained, the change of open interest over 24 hours."""
    assert why.deltas(CANDIDATE) == "breakout vol 2.1× · vs ETH +19 pts/7d · ΔOI 24h +8 %"


def test_a_missing_value_reads_not_available_never_made_up():
    assert why.deltas(dict(CANDIDATE, oi_d1=None)) == \
        "breakout vol 2.1× · vs ETH +19 pts/7d · ΔOI 24h n/a"
    assert why.deltas({}) == "breakout vol n/a · vs n/a n/a · ΔOI 24h n/a"


def test_a_falling_open_interest_keeps_its_sign():
    assert why.deltas(dict(CANDIDATE, oi_now="931000")).endswith("ΔOI 24h −5 %")


def test_the_card_states_every_criterion_in_four_groups():
    assert why.criteria(EXAMPLE) == [
        "Market: vol 24 h $41.2M · price 24 h +12 % · 7 d +31 %",
        "Breakout: close 3.52 > 20-day high 3.41 · volume 2.3× · body 75 % · upper wick 15 %",
        "Trend: close > EMA 50 (3.02) · RSI 66 · ADX 29 · beats BTC by +8.1 pts 24 h, +21.0 pts 7 d",
        "Perpetual: OI 72 h +6 % (filter: rising) · funding 0.004 %/h"]


def test_a_plan_without_recorded_gaps_says_only_whom_it_beats():
    f = copy.deepcopy(EXAMPLE)
    for r in f["filters"]:
        if r["name"] == "relative strength":
            r["value"] = "beats BTC"
    assert why.criteria(f)[2].endswith("· ADX 29 · beats BTC")


def test_the_card_names_the_72_hour_filter_the_list_the_24_hour_change():
    assert "OI 72 h" in why.criteria(EXAMPLE)[3] and "(filter: rising)" in why.criteria(EXAMPLE)[3]
    assert "ΔOI 24h" in why.deltas(CANDIDATE) and "72" not in why.deltas(CANDIDATE)
