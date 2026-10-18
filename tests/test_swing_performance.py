"""WHAT HAS PAID, LOT 2 · PERFORMANCE (swing trader experience mandate §1, §2, §7.7): per strategy and version, the
mean R, the worst run (the most negative sum of consecutive R) and the motifs counted; « Execution » the two mean
measures, signed « positive = better for the trader », over the initial risk — on a long and a short."""
from __future__ import annotations

import copy
import re
from decimal import Decimal

from openinterests.research.momentum_breakout import trades
from tests.test_journal_performance_net import AAVE, I1, NETS, OTHER, SUMMARY

D = Decimal


def test_the_worst_run_is_the_most_negative_sum_of_consecutive_r():
    assert trades.worst_run([D("1"), D("-1"), D("-0.5"), D("2"), D("-1.2")]) == D("-1.5")
    assert trades.worst_run([D("2"), D("0.5")]) is None


def _priced(f, *, short, stop, limit, fill, signal=None):
    f = copy.deepcopy(f)
    f.update(direction="short" if short else "long", initial_stop=str(stop))
    if signal is not None:
        f["rec_signal"] = dict(f.get("rec_signal") or {}, signal_price=str(signal))
    return f, {(f["approval"] or {})["intention_id"]: {"limit": str(limit), "entry": {"avg": str(fill)}}}


def test_the_two_measures_are_signed_positive_better_on_a_long_and_a_short():
    #: the mandate's example: a long, signal 11.34, limit 11.41, fill 11.38, initial stop 10.39 — risk 0.99 a unit
    f, s = _priced(AAVE, short=False, stop="10.39", limit="11.41", fill="11.38", signal="11.34")
    got = trades.execution(f, s)
    assert round(got["since_signal"], 2) == D("-0.07") and round(got["limit_fill"], 2) == D("0.03")
    #: a short: signal 50, limit 49.80 (sold under the signal: worse), fill 49.85 (above the limit: better), stop 51
    f, s = _priced(OTHER, short=True, stop="51", limit="49.80", fill="49.85", signal="50")
    got = trades.execution(f, s)
    assert got["since_signal"] < 0 < got["limit_fill"]
    #: no signal price recorded (before lot 3): « since signal » unknown, never zero
    f, s = _priced(AAVE, short=False, stop="10.39", limit="11.41", fill="11.38")
    assert trades.execution(f, s)["since_signal"] is None


def test_execution_is_two_lines_each_its_label_and_its_value():
    f, s = _priced(AAVE, short=False, stop="10.39", limit="11.41", fill="11.38", signal="11.34")
    card = trades._execution_card([f], s)
    assert re.findall(r'<div class="xl"><i>([^<]+)</i><b>([^<]+)</b>', card) == [
        ("Since signal", "−0.07R"), ("Limit → fill", "+0.03R")]
    assert "1 fill" in card


def test_each_strategy_says_each_version_its_mean_its_worst_run_and_its_motifs():
    v1, v2 = copy.deepcopy(OTHER), copy.deepcopy(OTHER)
    v1["strategy"] = dict(v1["strategy"], version=1)
    v2["strategy"] = dict(v2["strategy"], version=2)
    taken = [(1, v1, D("-10"), D("-1.0")), (2, v1, D("5"), D("0.5")), (3, v2, D("8"), D("0.8"))]
    summary = {OTHER["approval"]["intention_id"]: {"closed": {"outcome": "stop"}}}
    rows = trades._version_rows("Ttttt", taken, summary)
    assert re.findall(r'<div class="name">([^<]+)</div><div class="sub">([^<]+)</div>', rows) == [
        ("v2", "avg +0.8R · Stop 1"), ("v1", "avg −0.3R · worst run −1.0R · Stop 2")]


def test_the_performance_page_carries_the_execution_card_and_the_version_lines():
    body = trades.performance_body([AAVE, OTHER], summary=SUMMARY, closes={I1: 2, "i2": 1}, positions=[], nets=NETS)
    assert '<i class="xt">Execution</i>' in body and 'class="row ledger vrow"' in body
