"""Parity lock: the canonized M1-C1 signals reproduce EXACTLY the entry set
of the stage-E evaluation that exited on the frozen gate (394 trades under
the 1-position-per-coin book). Signal census only — no outcome is read.
Runs where the local exploration dataset exists; skipped elsewhere."""
import pytest

from openinterests.research.exp1 import data as D
from openinterests.research.exp1.m1candidate import HOLD_BARS, signal

pytestmark = pytest.mark.skipif(
    not (D.HL.parent / "binance" / "metrics").exists(),
    reason="dataset d'exploration absent")


def test_canonized_signals_reproduce_the_frozen_run():
    from openinterests.research.exp1.m1data import load_exploration
    from openinterests.research.exp1.m1run import Exploration, WINDOW
    ex = Exploration(load_exploration())
    entries = 0
    for coin, cs in ex.bars.items():
        open_until = -1
        for i in range(60, len(cs) - 1):
            t = cs[i]["t"]
            if not (WINDOW[0] <= t < WINDOW[1]):
                continue
            if ex.in_universe(coin, t) is None or i + 1 <= open_until:
                continue
            if signal(cs, i):
                entries += 1
                open_until = min(i + 1 + HOLD_BARS, len(cs) - 1)
    # 394 = the frozen stage-E run (docs/history/v5/M1-E-progress-T03.json)
    assert entries == 394, entries
