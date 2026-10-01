"""What a trader reads on a plan — Vincent, 2026-10-01.

The list compares the plans on Δ volume 24 h, Δ OI 24 h and RSI 14 daily,
from the scan's record; a capture missing reads « n/a ». The card states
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

CANDIDATE = {"coin": "COINA", "day_notional": "41200000", "day_notional_d1": "30500000",
             "oi_now": "1061000", "oi_d1": "980000", "daily": {"rsi_14": "66.4"}}


def test_the_list_line_compares_24_hour_deltas_and_the_daily_rsi():
    assert why.deltas(CANDIDATE) == "Δvol +35 % · ΔOI +8 % · RSI 66"


def test_a_missing_capture_reads_not_available_never_made_up():
    c = dict(CANDIDATE, oi_d1=None, day_notional_d1=None)
    assert why.deltas(c) == "Δvol n/a · ΔOI n/a · RSI 66"
    assert why.deltas({"daily": {}}) == "Δvol n/a · ΔOI n/a · RSI n/a"


def test_a_falling_open_interest_keeps_its_sign():
    assert why.deltas(dict(CANDIDATE, oi_now="931000")) == "Δvol +35 % · ΔOI −5 % · RSI 66"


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
    assert "ΔOI" in why.deltas(CANDIDATE) and "72" not in why.deltas(CANDIDATE)
