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


def test_one_paper_run_is_profiled_when_asked_and_the_flag_is_spent(tmp_path, capsys):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("paper", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "paper.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.profiled_once(tmp_path, lambda: 7) == 7 and "profile of this run" not in capsys.readouterr().out
    (tmp_path / m.PROFILE_NEXT).write_text("")
    assert m.profiled_once(tmp_path, lambda: sum(range(10_000))) == sum(range(10_000))
    assert "profile of this run" in capsys.readouterr().out and not (tmp_path / m.PROFILE_NEXT).exists()


def test_the_proposed_prices_are_profiled_when_asked(caplog):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("strategy_editor",
                                                  Path(__file__).resolve().parents[1] / "scripts" / "machine" / "strategy_editor.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    run = m.profiled(lambda body: {"stop": [], "coin": body["coin"]})
    with caplog.at_level(logging.INFO, logger="strategy-editor"):
        assert run({"coin": "LINK", "unit": "4h"}) == {"stop": [], "coin": "LINK"}
        assert not [r for r in caplog.records if "profile assisted" in r.getMessage()]
        assert run({"coin": "LINK", "unit": "4h", "profile": True}) == {"stop": [], "coin": "LINK"}
    assert [r for r in caplog.records if r.getMessage().startswith("profile assisted LINK: ")]
