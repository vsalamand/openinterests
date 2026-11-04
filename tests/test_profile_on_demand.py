"""AN ASSET'S VIEW PROFILED ON DEMAND (Vincent, 2026-11-04: measure on the VPS without installing anything): the view
asked `profile=1` answers as usual and writes its costliest functions to the service's journal; asked without it,
nothing is profiled."""
from __future__ import annotations

import logging

from openinterests.research.momentum_breakout import web_decide


def test_a_profiled_call_answers_as_usual_and_says_its_costliest_functions(caplog):
    with caplog.at_level(logging.INFO, logger=web_decide.log.name):
        got = web_decide._profiled("asset view BTC", lambda: sorted(range(1000), key=lambda x: -x)[:3])
    assert got == [999, 998, 997]
    [rec] = [r for r in caplog.records if r.getMessage().startswith("profile asset view BTC: ")]
    assert "cumulative" in rec.getMessage() or "cumtime" in rec.getMessage()
