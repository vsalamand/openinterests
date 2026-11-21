"""TARGETED TESTS ON THIS MAC (Vincent, 2026-11-21): `scripts/local_tests.py` picks the test files a change concerns —
those it changes, those importing a source module it changes — and runs them on one process, `nice -n 19`."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import local_tests as L  # noqa: E402


def test_a_changed_module_picks_the_tests_importing_it_and_no_other(tmp_path):
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_dotted.py").write_text("from openinterests.app.web_decide import Desk\n")
    (t / "test_from.py").write_text("from openinterests.app import ui, web_decide\n")
    (t / "test_other.py").write_text("from openinterests.app import ui\n")
    got = L.concerned(["src/openinterests/app/web_decide.py", "docs/X.md"], tests_dir=t)
    assert {Path(p).name for p in got} == {"test_dotted.py", "test_from.py"}


def test_one_process_low_priority_journeys_left_to_ci_unless_asked():
    cmd = L.command(["tests/test_a.py"], journeys=False, extra=[])
    assert cmd[:3] == ["nice", "-n", "19"] and "-n" not in cmd[3:] and "not journey" in cmd[-1]
    assert "journey" not in L.command(["tests/test_a.py"], journeys=True, extra=[])[-1]


def test_a_repin_runs_the_reference_tests_alone():
    assert all(f.startswith("tests/test_") for f in L.REFERENCES) and "tests/test_momentum_web_contract.py" in L.REFERENCES
