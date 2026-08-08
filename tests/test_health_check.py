"""The health check's own contract — it is the OPS line of the dashboard.

`deploy/health_check.py` asserts the system's state; this asserts the one
thing the SCRIPT owes its reader, which no other test could see: the line
the dashboard prints must be actionable.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "health_check", REPO / "deploy" / "health_check.py")
hc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hc)


def test_the_ops_line_names_what_is_wrong():
    """"0 failure(s), 1 warning(s)" told the reader something was wrong
    without saying what — on the one surface whose job is to make the
    system's state actionable (panel round 14, two voices)."""
    line = hc.summary([], ["full brief today -> shadow journal activity today"])
    assert "1 warning(s)" in line
    assert "shadow journal activity" in line
    both = hc.summary(["crontab: intraday weekday entry installed"], ["x"])
    assert "FAIL: crontab" in both and "WARN: x" in both


def test_a_green_run_stays_one_short_line():
    """The runner takes the LAST line of this output as the OPS line, and
    the dashboard prints it verbatim: a multi-line summary would ship half
    a sentence."""
    line = hc.summary([], [])
    assert line == "health: 0 failure(s), 0 warning(s)"
    assert "\n" not in hc.summary(["a", "b"], ["c", "d"])
