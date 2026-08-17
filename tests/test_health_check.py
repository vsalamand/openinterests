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


def test_a_real_traceback_is_caught_by_its_own_exact_shape():
    """La forme exacte trouvée dans cron.log le 2026-08-17 :
    `gate_failures.py` levait `ValueError` sur chaque ligne depuis le
    14/08, avalée par `|| true`, invisible trois jours faute de revue
    hebdo. Ce test rejoue le log VERBATIM, pas un fac-similé."""
    log = (
        '--- gate KPI 06:34Z ---\n'
        'Traceback (most recent call last):\n'
        '  File "/home/deploy/openinterests/analysis/gate_failures.py",'
        ' line 166, in <module>\n'
        '    raise SystemExit(main())\n'
        '                     ^^^^^^\n'
        '  File "/home/deploy/openinterests/analysis/gate_failures.py",'
        ' line 67, in from_metrics\n'
        '    if int(r.get("ts") or 0) < since_ts:\n'
        '       ^^^^^^^^^^^^^^^^^^^^^\n'
        "ValueError: invalid literal for int() with base 10:"
        " '2026-07-23T09:35Z'\n"
        'hlflow aggregate: 0 bucket(s)\n')
    tbs = hc.unread_tracebacks(log)
    assert len(tbs) == 1
    assert tbs[0].startswith("ValueError: invalid literal")


def test_two_tracebacks_in_the_window_are_both_counted():
    log = ("Traceback (most recent call last):\n"
           "  File \"x.py\", line 1, in <module>\n"
           "    raise ValueError\n"
           "ValueError\n"
           "some ordinary log line\n"
           "Traceback (most recent call last):\n"
           "  File \"y.py\", line 2, in <module>\n"
           "    raise KeyError('x')\n"
           "KeyError: 'x'\n")
    assert len(hc.unread_tracebacks(log)) == 2


def test_a_clean_log_has_no_tracebacks():
    log = "--- stage 1 harvest 06:20Z ---\nharvested 4 idea(s)\n"
    assert hc.unread_tracebacks(log) == []


def test_indented_file_and_caret_lines_never_match_as_the_exception():
    """Une ligne `File "...", line N` ou un caret `^^^` sont indentés —
    seule la ligne finale en colonne 0 doit être extraite, jamais une
    ligne intermédiaire de la trace."""
    log = ('Traceback (most recent call last):\n'
           '  File "a.py", line 1, in <module>\n'
           '    x = 1 / 0\n'
           '        ^^^^^\n'
           'ZeroDivisionError: division by zero\n')
    tbs = hc.unread_tracebacks(log)
    assert tbs == ["ZeroDivisionError: division by zero"]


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
