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


def test_a_reference_reaching_a_changed_module_through_a_test_helper_is_picked(tmp_path):
    """A RED CI, 2026-11-25: `test_after_fill_references.py` and `test_roles_references.py` render the trade page through
    other test modules only (`tests.test_trade_page_conditions_reference`, …) — a change to a module they render picked
    neither. A test that pins a reference is concerned when a test module it imports, at any depth, imports the changed
    module; a test that pins nothing keeps the direct rule (the targeted run stays targeted)."""
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_scene.py").write_text("from openinterests.app import trade_view\n")
    (t / "test_middle.py").write_text("from tests import test_scene as s\n")
    (t / "test_parcours_common.py").write_text("def pinned(name, text, folder):\n    pass\n")
    (t / "test_x_references.py").write_text("from tests.test_middle import s\nfrom tests.test_parcours_common import pinned\n")
    (t / "test_plain.py").write_text("from tests.test_middle import s\n")
    got = L.concerned(["src/openinterests/app/trade_view.py"], tests_dir=t)
    assert {Path(p).name for p in got} == {"test_scene.py", "test_x_references.py"}


def test_the_references_include_those_that_pin_through_a_helper_alone():
    """`--repin` rewrites every pinned reference: the two that cost the red CI among them, and any test importing a pin
    helper (`pinned`) — never a list that forgets a new one."""
    got = L.references()
    assert {"tests/test_after_fill_references.py", "tests/test_roles_references.py"} <= set(got)
    assert set(L.REFERENCES) <= set(got)


def test_one_process_low_priority_journeys_left_to_ci_unless_asked():
    cmd = L.command(["tests/test_a.py"], journeys=False, extra=[])
    assert cmd[:3] == ["nice", "-n", "19"] and "-n" not in cmd[3:] and "not journey" in cmd[-1]
    assert "journey" not in L.command(["tests/test_a.py"], journeys=True, extra=[])[-1]


def test_a_repin_runs_the_reference_tests_alone():
    assert all(f.startswith("tests/test_") for f in L.REFERENCES) and "tests/test_momentum_web_contract.py" in L.REFERENCES
