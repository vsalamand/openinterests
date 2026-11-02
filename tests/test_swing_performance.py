"""AN ENTRY'S TWO MEASURES (swing trader experience mandate §1): signed « positive = better for the trader », over the
initial risk — on a long and a short; read on the closed trade. The Performance page that summed them is removed
(manual trade process mandate, revision 6, §0quinquies.6)."""
from __future__ import annotations

import copy
from decimal import Decimal

from openinterests.research.momentum_breakout import trades
from tests.test_journal_performance_net import AAVE, OTHER

D = Decimal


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
