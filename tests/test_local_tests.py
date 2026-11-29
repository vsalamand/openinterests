"""TARGETED TESTS ON THIS MAC (Vincent, 2026-11-21): `scripts/local_tests.py` picks the test files a change concerns —
those it changes, those importing a source module it changes — and runs them on one process, `nice -n 19`."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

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


# -- every pinned reference run before a validation question (Vincent, 2026-11-25) ----------------------------------------

def test_the_references_are_every_reference_test_and_every_test_that_pins(tmp_path):
    """`--repin` and `--references` run EVERY test that reads a pinned reference — not only those a change concerns:
    a `*reference*` file, a test importing a pin helper, a test writing its own reference (`OI_UX_GOLDENS`)."""
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_trade_page_conditions_reference.py").write_text("def test_x():\n    pass\n")
    key = "OI_UX_" + "GOLDENS"                              # never this file itself read as a reference
    (t / "test_telegram.py").write_text(f'import os\nif os.environ.get("{key}") == "write":\n    pass\n')
    (t / "test_uses.py").write_text("from tests.test_parcours_common import pinned\n")
    (t / "test_plain.py").write_text("import os\n")
    assert {Path(p).name for p in L.references(t)} == {"test_trade_page_conditions_reference.py", "test_telegram.py",
                                                       "test_uses.py"}
    got = set(L.references())
    assert {"tests/test_recommendations_telegram.py", "tests/test_notifications_page.py"} <= got
    assert {f"tests/{f.name}" for f in (L.ROOT / "tests").glob("test_*reference*.py")} <= got


def _fixtures(tmp_path):
    root = tmp_path / "fixtures"
    (root / "web").mkdir(parents=True)
    (root / "web" / "a.html").write_text("A\n")
    (root / "web" / "b.html").write_text("B\n")
    return root


def test_references_lists_the_pinned_pages_that_differ_and_puts_every_fixture_back(tmp_path):
    root = _fixtures(tmp_path)

    def run(files, env):
        assert env["OI_UX_GOLDENS"] == "write" and files == ["tests/test_x_references.py"]
        (root / "web" / "a.html").write_text("A changed\n")
        (root / "web" / "new.html").write_text("N\n")
        (root / "web" / "b.html").unlink()
        return 1
    code, pages = L.pinned_pages(run, ["tests/test_x_references.py"], keep=False, root=root)
    assert pages == ["web/a.html", "web/b.html", "web/new.html"] and code == 1
    assert L.snapshot(root) == {"web/a.html": b"A\n", "web/b.html": b"B\n"}        # put back, nothing added


def test_references_puts_the_fixtures_back_even_when_the_run_is_interrupted(tmp_path):
    root = _fixtures(tmp_path)

    def run(files, env):
        (root / "web" / "a.html").write_text("half\n")
        raise KeyboardInterrupt
    try:
        L.pinned_pages(run, ["t"], keep=False, root=root)
    except KeyboardInterrupt:
        pass
    assert L.snapshot(root) == {"web/a.html": b"A\n", "web/b.html": b"B\n"}


def test_a_repin_keeps_what_it_wrote_and_names_every_page_it_changed(tmp_path):
    root = _fixtures(tmp_path)

    def run(files, env):
        (root / "web" / "b.html").write_text("B changed\n")
        return 0
    assert L.pinned_pages(run, ["t"], keep=True, root=root) == (0, ["web/b.html"])
    assert (root / "web" / "b.html").read_text() == "B changed\n"


@pytest.mark.parametrize("flag,code,kept", (("--references", 1, "A\n"), ("--repin", 0, "A changed\n")))
def test_the_command_runs_every_reference_and_names_the_pages(tmp_path, monkeypatch, capsys, flag, code, kept):
    """`--references`: exit 1 when a pinned page differs, every fixture put back; `--repin`: what it rewrote, kept."""
    root = _fixtures(tmp_path)
    monkeypatch.setattr(L, "FIXTURES", root)
    monkeypatch.setattr(L, "references", lambda: ["tests/test_x_references.py"])

    monkeypatch.setattr(L, "LOGS", tmp_path / "logs")

    def fake(cmd, cwd, env, **_out):
        assert env["OI_UX_GOLDENS"] == "write" and "tests/test_x_references.py" in cmd
        (root / "web" / "a.html").write_text("A changed\n")
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(L.subprocess, "run", fake)
    assert L.main([flag]) == code
    assert "1\n  tests/fixtures/web/a.html" in capsys.readouterr().out
    assert (root / "web" / "a.html").read_text() == kept


# -- named tests run alone, every output kept (2026-11-29: 284 files beside the 6 named; 53 failures' names lost) -------

def test_tests_named_run_alone_never_beside_what_the_branch_concerns(monkeypatch, capsys):
    monkeypatch.setattr(L, "changed", lambda base: pytest.fail("the branch's files are never read for tests named"))
    assert L.main(["tests/test_a.py", "tests/test_b.py::test_c", "--dry"]) == 0
    assert "local tests: 2 file(s) — tests/test_a.py tests/test_b.py::test_c" in capsys.readouterr().out
    assert L.named(["tests/test_a.py", "-x", "-k", "fast"]) == (["tests/test_a.py"], ["-x", "-k", "fast"])
    assert L.main(["--repin", "tests/test_a.py"]) == 2


def test_every_failure_is_listed_and_the_last_line_names_the_whole_output(tmp_path, monkeypatch, capsys):
    """pytest asked for every failure (`-rfE`); its whole output in a file; every FAILED and ERROR line, then the
    summary, then the log's path last — a `tail -1` still says where every name is."""
    assert "-rfE" in L.command(["tests/test_a.py"], journeys=False, extra=[])
    names = [f"FAILED tests/test_a.py::test_{i} - assert 0" for i in range(54)] + ["ERROR tests/test_b.py::test_x",
                                                                                   "ERROR: file or directory not found: t"]

    def fake(cmd, cwd, env, stdout, stderr):
        stdout.write("." * 80 + "\n" + "\n".join(names) + "\n55 failed, 4302 passed, 1 error in 741.00s\n")
        return subprocess.CompletedProcess(cmd, 1)
    monkeypatch.setattr(L.subprocess, "run", fake)
    assert L.logged(["pytest"], {}, logs=tmp_path) == 1
    out = capsys.readouterr().out.splitlines()
    (log,) = tmp_path.glob("*.log")
    assert out[:56] == names and out[56] == "55 failed, 4302 passed, 1 error in 741.00s"
    assert out[-1] == f"local tests: exit 1, 56 failed — the whole output: {log}"
    assert all(n in log.read_text() for n in names)
