"""THE CI STAYS WITHIN ITS QUOTA, AND NOTHING LETS IT DRIFT BACK (Vincent, 2026-11-26: « optimiser la CI pour optimiser
les minutes et rester dans le quota » ; « que ce soit contrôlé automatiquement tout ça pour pas que ça se perde avec le
temps »). November 2026: 18 336 billed minutes for 3 000 included — every PR paid the whole suite (65 %) and every
journey (31 %), red runs to their end (22 %). Each guard below is a test
that fails if the workflow goes back: a PR pays the tests its change concerns and stops at its first failure; journeys
only after green tests and only those a change concerns; the whole suite each night; the
month's budget said and checked."""
from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / ".github" / "workflows" / "tests.yml"
NIGHTLY = ROOT / ".github" / "workflows" / "browser-nightly.yml"
sys.path.insert(0, str(ROOT / "scripts"))
import ci_select  # noqa: E402


def _flow(p):
    f = yaml.safe_load(p.read_text())
    return f, f.get("on", f.get(True))


def _run(job: dict, name: str) -> str:
    return next(s["run"] for s in job["steps"] if s.get("name") == name)


def test_a_pr_pays_only_the_tests_its_change_concerns_and_stops_at_its_first_failure():
    f, _ = _flow(TESTS)
    job = f["jobs"]["tests"]
    lane = _run(job, "Decide the lane from the paths the change touches")
    assert "scripts/ci_select.py --base" in lane and 'echo "files=$SELECT_FILES"' in lane
    run = _run(job, "Run the fast suite")
    assert 'TARGET="$FILES"; STOP="-x"' in run and "python -m pytest $TARGET" in run and "$STOP" in run
    #: never the whole tree unconditionally on a PR
    assert "python -m pytest tests -q" not in run


def test_journeys_run_after_green_tests_and_only_those_a_change_concerns():
    f, _ = _flow(TESTS)
    job = f["jobs"]["journeys"]
    assert job["needs"] == "tests"
    lane = _run(job, "Decide the lane from the paths the change touches")
    assert "scripts/ci_select.py --base \"$BASE\" --journeys" in lane and "LANE=none" in lane
    run = _run(job, "Run the journeys in a browser")
    assert "python -m pytest $TARGET" in run and '"$RC" -ne 5' in run
    for s in job["steps"]:
        if s.get("name") in ("Install uv and Chromium", "Run the journeys in a browser"):
            assert s["if"] == "steps.lane.outputs.lane == 'fast'"


def test_the_whole_suite_runs_each_night_on_main():
    f, on = _flow(NIGHTLY)
    assert on["schedule"] and "workflow_dispatch" in on
    run = _run(f["jobs"]["fast"], "Run the whole fast suite")
    assert "python -m pytest tests" in run and "-x" not in run.split("pytest tests", 1)[1].split("\n")[0]


@pytest.mark.parametrize("path", ["tests/conftest.py", "pyproject.toml", ".github/workflows/tests.yml",
                                  "scripts/ci_select.py", "scripts/local_tests.py"])
def test_what_rules_every_test_pays_the_whole_suite(path):
    assert ci_select.select([path]) == "ALL"


def test_a_source_change_pays_its_tests_and_the_capital_core_a_small_share_of_the_suite():
    got = ci_select.select(["src/openinterests/market/candles.py"])
    assert isinstance(got, list) and set(ci_select.CORE) <= set(got)
    assert len(got) < 0.25 * len(list((ROOT / "tests").glob("test_*.py")))
    assert any("candles" in f for f in got)


def test_a_script_is_concerned_by_the_tests_that_name_it():
    got = ci_select.select(["scripts/machine/state_backup.py"])
    assert "tests/test_state_backup.py" in got


def test_a_pinned_reference_changed_pays_every_reference_test():
    got = ci_select.select(["tests/fixtures/ux/registry.json"])
    assert set(ci_select.local_tests.references()) <= set(got)


def test_the_capital_core_names_files_that_exist():
    for f in ci_select.CORE:
        assert (ROOT / f).exists(), f


def test_journeys_are_none_when_nothing_a_user_sees_changes():
    assert ci_select.journeys(["scripts/machine/state_backup.py"]) == "NONE"
    got = ci_select.journeys(["src/openinterests/app/ui.py"])
    assert got == "ALL" or (isinstance(got, list) and got)


def _minutes():
    spec = importlib.util.spec_from_file_location("actions_minutes", ROOT / "scripts" / "actions_minutes.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_the_month_s_budget_is_said_day_by_day_and_over_is_flagged():
    m = _minutes()
    runs = {"1": {"created_at": "2026-12-10T10:00:00Z", "jobs": [{"min": 900}]},
            "2": {"created_at": "2026-12-11T10:00:00Z", "jobs": [{"min": 40}]}}
    s = m.summary(runs, today=dt.date(2026, 12, 11))
    assert round(s["daily"]) == 97 and round(s["prorata"]) == round(3000 * 11 / 31) and s["today"] == 40
    assert s["over"] is False and "within" in m.line(s)
    s = m.summary({"1": {"created_at": "2026-12-02T10:00:00Z", "jobs": [{"min": 400}]}}, today=dt.date(2026, 12, 2))
    assert s["over"] is True and "OVER BUDGET" in m.line(s)


def test_each_merge_says_the_budget_and_flags_a_costly_pr():
    text = (ROOT / "scripts" / "merge_when_green.sh").read_text()
    assert "COST DRIFT" in text and "actions_minutes.py\" budget" in text
