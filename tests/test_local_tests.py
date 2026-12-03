"""TARGETED TESTS ON THIS MAC (Vincent, 2026-11-21): `scripts/local_tests.py` picks the test files a change concerns —
those it changes, those importing a source module it changes — and runs them on one process, `nice -n 19`."""
from __future__ import annotations

import re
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


def test_a_changed_file_outside_src_picks_the_tests_that_read_it_by_name(tmp_path):
    """A RED CI, 2026-11-30 (#1596 at 4cbee9ef): a row of `docs/BRIQUES.md` named `registry.py` bare; the targeted run
    picked no test, since `tests/test_briques_registry.py` reads the file by its name (`ROOT / "docs" / "BRIQUES.md"`)
    and imports no source module. A changed file outside `src/` concerns the tests naming its file in a string, and,
    for a script, those importing it by its module name."""
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_registry_doc.py").write_text('REG = ROOT / "docs" / "BRIQUES.md"\n')
    (t / "test_script.py").write_text("import deliver as D\n")
    (t / "test_from_script.py").write_text("from deliver import main\n")
    (t / "test_unrelated.py").write_text('X = "PILOTAGE.md"  # BRIQUES is a word here, not a file\n')
    got = L.concerned(["docs/BRIQUES.md", "scripts/deliver.py"], tests_dir=t)
    assert {Path(p).name for p in got} == {"test_registry_doc.py", "test_script.py", "test_from_script.py"}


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


def test_one_process_low_priority_journeys_omitted_unless_asked():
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

    def fake(cmd, cwd, env):
        assert env["OI_UX_GOLDENS"] == "write" and "tests/test_x_references.py" in cmd
        (root / "web" / "a.html").write_text("A changed\n")
        return subprocess.CompletedProcess(cmd, 0)
    monkeypatch.setattr(L.subprocess, "run", fake)
    assert L.main([flag]) == code
    assert "1\n  tests/fixtures/web/a.html" in capsys.readouterr().out
    assert (root / "web" / "a.html").read_text() == kept


# -- at least what CI's selection picks (a red proof, 2026-12-01) ---------------------------------------------------------

def _ci_select():
    import ci_select
    return ci_select


def test_a_market_module_picks_every_test_rendering_through_a_scene_that_imports_it():
    """A RED PROOF, 2026-12-01 (#1612 at 58021c7a): `local_tests.py` green, the proof red on
    `tests/test_entry_choice_page.py`. It renders its pages through `tests/journey_scene.py`, a helper that is no
    `test_*` module and imports `openinterests.market.chart`: the direct rule picked neither. A change to the module
    picks every test file importing a helper of `tests/` that imports it. The file picked, its `render` tests run here
    with `--journeys`, otherwise reported as omitted."""
    got = set(L.concerned(["src/openinterests/market/chart.py"]))
    assert "tests/test_entry_choice_page.py" in got
    tests = L.ROOT / "tests"
    imports = re.compile(r"openinterests\.market\.chart\b|from openinterests\.market import [^\n]*\bchart\b")
    scenes = [f.stem for f in tests.glob("*.py") if not f.name.startswith(("test_", "conftest"))
              and imports.search(f.read_text(errors="replace"))]
    assert "journey_scene" in scenes
    users = {f"tests/{f.name}" for f in tests.glob("test_*.py") for s in scenes
             if re.search(rf"\btests\.{s}\b|from tests import [^\n]*\b{s}\b", f.read_text(errors="replace"))}
    assert users and users <= got, sorted(users - got)


@pytest.mark.parametrize("path,most", [("src/openinterests/market/chart.py", 100),
                                       ("src/openinterests/app/asset_page.py", 60), ("scripts/deliver.py", 5)])
def test_the_local_selection_stays_targeted(path, most):
    """Discovery 79: an ordinary change gets a first result in under ten minutes. CI's whole selection here (its package
    rule, its names read in the tests' text) picked 404 files for `chart.py`, 33 minutes on this Mac; the helpers of
    `tests/` alone keep it near the direct rule — the rest plays in the PR."""
    got = L.concerned([path])
    assert len(got) <= most, len(got)


def test_a_document_pays_no_graph_only_the_tests_that_name_it():
    """CI's documents lane plays no capital core for a document: here, the tests naming it, nothing more."""
    got = L.concerned(["docs/BRIQUES.md"])
    assert "tests/test_briques_registry.py" in got and not set(_ci_select().CORE) & set(got)


def test_the_macs_python_runs_it_again_under_the_python_that_reads_the_graph():
    """The Mac's `python3` is 3.9: 3.12's syntax read there leaves files unread, their imports lost (`chart.py` among
    them) — the script runs itself again under 3.12, as CI reads the graph."""
    cmd = L.interpreter(["--dry"])
    assert cmd[:6] == [str(L.UV), "run", "--no-project", "--python", "3.12", "python"]
    assert cmd[-2:] == [str(L.ROOT / "scripts" / "local_tests.py"), "--dry"]


def test_the_omitted_browser_tests_are_reported(monkeypatch, capsys):
    monkeypatch.setattr(L, "changed", lambda base: ["src/openinterests/market/chart.py"])
    monkeypatch.setattr(L, "concerned", lambda paths: ["tests/test_entry_choice_page.py", "tests/test_local_tests.py"])
    assert L.main(["--dry"]) == 0
    out = capsys.readouterr().out
    assert "browser tests omitted in 1 selected file(s)" in out and "--journeys" in out
    assert L.omitted_browser_tests(["tests/test_entry_choice_page.py"], ["tests/test_entry_choice_page.py"]) == []


@pytest.fixture
def selection_repo(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()

    git("init", "-q")
    (tmp_path / "old file.txt").write_text("baseline\n")
    git("add", "old file.txt")
    git("-c", "user.name=Test", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
        "commit", "-qm", "base")
    monkeypatch.setattr(L, "ROOT", tmp_path)
    return git


def test_selection_preserves_path_bytes_across_rename_and_untracked_files(selection_repo, tmp_path):
    base = selection_repo("rev-parse", "HEAD")
    selection_repo("mv", "old file.txt", "déjà vu.txt")
    (tmp_path / "untracked\nfile.txt").touch()
    assert set(L.changed(base)) == {"old file.txt", "déjà vu.txt", "untracked\nfile.txt"}


@pytest.mark.parametrize("bad_step", ["base", "cached-diff"])
def test_git_errors_stop_before_selection_or_stamping(selection_repo, monkeypatch, capsys, bad_step):
    if bad_step == "cached-diff":
        real_run = subprocess.run

        def broken_diff(args, **kwargs):
            if "--cached" in args:
                raise subprocess.CalledProcessError(128, args, stderr=b"unreadable index")
            return real_run(args, **kwargs)

        monkeypatch.setattr(L.subprocess, "run", broken_diff)
    base = "f" * 40 if bad_step == "base" else selection_repo("rev-parse", "HEAD")
    monkeypatch.setattr(L, "concerned", lambda *_: pytest.fail("failed Git read reached test selection"))
    monkeypatch.setattr(L, "tree", lambda *_: pytest.fail("failed Git read reached the push stamp"))
    monkeypatch.setattr(L, "stamp", lambda *_: pytest.fail("failed Git read wrote a push stamp"))
    assert L.main(["--base", base]) == 2
    out = capsys.readouterr()
    assert "could not read changes" in out.err and "stamped" not in out.out
