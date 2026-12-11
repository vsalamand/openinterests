"""TARGETED TESTS ON THIS MAC (Vincent, 2026-11-21): `scripts/local_tests.py` picks the test files a change concerns —
those it changes, those importing a source module it changes — and runs them at low priority (`nice -n 19`), on four
processes at most (Vincent, 2026-12-06; one until then)."""
from __future__ import annotations

import json
import os
import time
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import local_tests as L  # noqa: E402

#: A FILE OF THE MAINNET LIST, never written here as a literal: this file would aim at it (`L.aimed_at` reads strings)
DELIVER = L.RISKY[-1]

#: THE REPOSITORY'S OWN GRAPH, READ ONCE FOR THIS FILE (lot C, measured on #1634's first pass: about twelve readings of
#: some 1 500 files, 2.5 s each): the repository does not change while its tests run. A test's own repository
#: (`L.ROOT` set to it) is read each time, as it changes under the test
_REPOSITORY, _graph_of, _READ = L.ROOT, L.graph_of, {}


@pytest.fixture(autouse=True)
def _the_repository_s_graph_is_read_once(monkeypatch):
    def graph_of(root=None):
        if (root or L.ROOT) != _REPOSITORY:
            return _graph_of(root)
        if "graph" not in _READ:
            _READ["graph"] = _graph_of(_REPOSITORY)
        return _READ["graph"]
    monkeypatch.setattr(L, "graph_of", graph_of)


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
    got = L.concerned(["docs/BRIQUES.md", DELIVER], tests_dir=t)
    assert {Path(p).name for p in got} == {"test_registry_doc.py", "test_script.py", "test_from_script.py"}


def test_a_file_is_also_selected_by_its_full_path_its_parts_its_dotted_name_and_outside_python_in_src(tmp_path):
    """#1641 (the point it left in this reserved file): `signer.js`, a file of `src/` that is no Python, was tied to no
    test, the name rule skipping all of `src/`; a full path in one string, a dotted module name, were never read
    (adversarial review of M2, §3 and detection 1: from the test's syntax tree, never its comments nor docstrings)."""
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_signer_page.py").write_text("U = '/signer.js'\nJS = 'signer.js'\n")
    (t / "test_full.py").write_text('P = "scripts/machine/tool_x.py"\n')
    (t / "test_dotted.py").write_text('M = "scripts.machine.tool_x"\n')
    (t / "test_parts.py").write_text('P = ROOT / "scripts" / "machine" / "tool_y.py"\n')
    (t / "test_said_only.py").write_text('"""Reads scripts/machine/tool_x.py."""\n# "scripts/machine/tool_x.py"\n')
    #: the package that serves it (`tests/test_orders_signer.py`: `from openinterests.orders import signer`)
    (t / "test_package.py").write_text("from openinterests.orders import signer as SG\n")
    got = L.concerned(["src/openinterests/orders/signer/signer.js", "scripts/machine/tool_x.py"], tests_dir=t)
    assert {Path(p).name for p in got} == {"test_signer_page.py", "test_full.py", "test_dotted.py", "test_package.py"}
    assert {Path(p).name for p in L.concerned(["scripts/machine/tool_y.py"], tests_dir=t)} == {"test_parts.py"}
    #: a source module of `src/` stays read by its imports, as before: never by a name in a string
    (t / "test_name_only.py").write_text('X = "app.py"\n')
    assert "tests/test_name_only.py" not in L.concerned(["src/openinterests/app.py"], tests_dir=t)


def test_a_data_file_of_src_concerns_the_tests_of_the_module_that_reads_it_not_its_whole_package(tmp_path):
    """Opus final review of #1640, m-a: « the package that serves it » tied `plan.schema.json` to 148 test files,
    `binance_usdm.json` to 141, the signer's `index.html` to 51 — every test importing anything of their package. A file
    of `src/` that is no Python concerns the tests importing the module of its folder that names it (`record.py` reads
    `plan.schema.json`); the package only when no module of its folder names it."""
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_reader.py").write_text("from openinterests.orders import record\n")
    (t / "test_reader_dotted.py").write_text("import openinterests.orders.record as R\n")
    (t / "test_sibling.py").write_text("from openinterests.orders import ticket\n")
    got = L.concerned(["src/openinterests/orders/plan.schema.json"], tests_dir=t)
    assert {Path(p).name for p in got} == {"test_reader.py", "test_reader_dotted.py"}


@pytest.mark.parametrize("data,reader", [("src/openinterests/orders/plan.schema.json", "src/openinterests/orders/record.py"),
                                         ("src/openinterests/market/binance_usdm.json",
                                          "src/openinterests/market/binance.py")])
def test_a_data_file_of_src_is_selected_as_the_module_that_reads_it(data, reader):
    """Opus review of 645f368e, 3: the reader's own rule (its importers, and the tests reaching it through the helpers of
    `tests/`), never less — a test reaching the data through another module of the package (`markets_sources`) is the
    complete proof's, as for a change of the reader itself."""
    assert set(L.concerned([reader])) <= set(L.concerned([data]))


#: THE DATA FILES OF `src/` THE PACKAGE RULE TIED TO MOST OF THEIR PACKAGE'S TESTS (m-a: 148 and 141 on 7742495f). The
#: signer's `index.html` (52) is tied by its name between quotes, which many tracked files bear: never narrowed here, a
#: test reaching `LANDING / "index.html"` names it no other way
DATA_FILES = [("src/openinterests/orders/plan.schema.json", 60), ("src/openinterests/market/binance_usdm.json", 40)]


@pytest.mark.parametrize("path,most", DATA_FILES)
def test_a_data_file_of_src_stays_targeted(path, most):
    got = L.concerned([path])
    assert 0 < len(got) <= most, len(got)


def test_a_source_file_a_script_names_by_a_computed_path_concerns_the_tests_reaching_that_script():
    """Run 48053423402 on 76e2abab (2026-12-08): `orders/sizing.py` changed, its local receipt green, the full proof red
    on the mutation anchors: `scripts/mutate_execution.py` names it `f"{ORD}/sizing.py"` (`ORD =
    "src/openinterests/orders"`), which no import and no whole path ties to `tests/test_execution_core.py` or
    `tests/test_mutation_frontier.py`, both reaching that script."""
    got = L.concerned(["src/openinterests/orders/sizing.py"])
    assert {"tests/test_execution_core.py", "tests/test_mutation_frontier.py"} <= set(got)


def test_a_module_a_function_imports_in_its_body_concerns_the_tests_calling_that_function():
    """Review of 50169177: `ui.assets()` imports `asset_page` in its body and concatenates its CSS; a change of
    `asset_page.py` never chose `tests/test_design_system.py`, which reads that CSS through `ui.assets()`."""
    assert "tests/test_design_system.py" in L.concerned(["src/openinterests/app/asset_page.py"])


def test_a_test_of_the_delivery_rules_stays_concerned_by_the_files_it_reads():
    """Opus final review of #1640, m-b, NOT applied (Opus review of 645f368e, 2): a test of the delivery rules names
    paths as data, but also reads files by their path — `tests/test_pr_says.py` reads `.claude/settings.json` (every
    hook script reserved), `tests/test_selector_links.py` checks each of its links exists. Read by its imports alone, a
    hook added without its reservation was stamped. `NAMES_FILES_AS_DATA` keeps it from aiming at a file (`aimed_at`),
    never from being concerned by one; the cost is a few more files in a selection."""
    assert "tests/test_pr_says.py" in L.concerned([".claude/settings.json"])
    assert "tests/test_selector_links.py" in L.concerned(["scripts/machine/testnet_trial.py"])


def test_a_unique_file_name_aims_at_its_file_never_a_shared_one_nor_a_test_of_the_rules(repo):
    """After #1641 the tests of the Mainnet list load their file by its quoted name (`_load("deliver.py")`): a name no
    other tracked file bears aims at its file. A name two files share aims at neither. The tests of the delivery rules
    (`NAMES_FILES_AS_DATA = True`: the selector's links, the guards) name paths as data, never test those files: they
    aim at nothing."""
    name, pins = Path(DELIVER).name, L.RISKY[0]
    repo.commit("files", {DELIVER: "X = 1\n", f"scripts/other/{Path(pins).name}": "a==1\n", pins: "a==1\n",
                          "tests/test_by_name.py": f'D = _load("{name}")\n',
                          "tests/test_shared.py": f'R = "{Path(pins).name}"\n',
                          "tests/test_links.py": f'{L.AS_DATA} = True\nLINKS = (("{DELIVER}", "x"),)\n'})
    assert L.aimed_at(DELIVER) == ["tests/test_by_name.py"]
    assert L.aimed_at(pins) == []


def test_each_file_of_the_mainnet_list_is_aimed_at_by_the_test_that_reads_it():
    """The state the third way of M2 starts from, after #1641: each of the six files has a test that reads it, never a
    test of the delivery rules (`test_selector_links.py`, `test_pr_says.py` say they name files as data)."""
    got = {p: L.aimed_at(p) for p in L.RISKY}
    assert all(got.values()), got
    rules = {"tests/test_selector_links.py", "tests/test_pr_says.py"}
    assert not {t for aimed in got.values() for t in aimed} & rules, got
    assert all(L.AS_DATA in L._names_of(L.ROOT / r)[2] for r in rules)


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


def test_one_process_low_priority_the_browser_tests_in_a_run_of_their_own():
    """Two runs, each test once: every concerned file without the tests that drive a browser themselves
    (`drives_browser`, journeys, render), then the browser tests of the plan — a red first run stops before the
    browser's minutes. The plan is read from a collection of the same marks."""
    cmd = L.command(["tests/test_a.py"], browser=False, extra=[])
    assert cmd[:3] == ["nice", "-n", "19"] and "-n" not in cmd[3:] and cmd[-1] == L.FIRST_MARKS
    assert cmd[-1].startswith("not drives_browser and not journey and not render")
    marks = L.command(["tests/test_a.py"], browser=True, extra=[])[-1]
    assert marks.startswith("(drives_browser or journey or render) and ") and "not retired" in marks and "not sdk_contract" in marks
    got = L.collection(["tests/test_a.py"])
    assert "--collect-only" in got and got[len(got) - got[::-1].index("-m")] == marks and got[:3] == ["nice", "-n", "19"]


# -- the first pass kept short (Vincent, 2026-12-06: « Non, réduis d'abord la première passe »): #1639's first version
# ran every browser test of every concerned file, 34 to 38 min on Assets (#1634) against 18 min 49 s before -------------

OLD = '''import pytest
from tests.test_scene import scene


def helper():
    return 1


def test_one():
    assert helper() == 1


@pytest.mark.parametrize("x", [1, 2])
def test_two(x):
    pass


class TestThree:
    def test_a(self):
        pass
'''


@pytest.mark.parametrize("new,said", [
    (OLD.replace("assert helper() == 1", "assert helper() == 1, 'said'"), {"test_one"}),
    (OLD.replace("    pass\n\n\nclass", "    assert x\n\n\nclass"), {"test_two"}),
    (OLD.replace("def test_a(self):\n        pass", "def test_a(self):\n        assert self"), {"TestThree"}),
    (OLD + "\n\ndef test_four():\n    pass\n", {"test_four"}),
    (OLD.replace("@pytest.mark.parametrize(\"x\", [1, 2])", "@pytest.mark.parametrize(\"x\", [1, 3])"), {"test_two"}),
    (OLD.replace("def helper():\n    return 1", "def helper():\n    return 2"), None),     # a helper: every test
    (OLD.replace("from tests.test_scene import scene", "from tests.test_scene import scene, other"), None),
    (OLD.replace("import pytest\n", "import pytest\nX = 1\n"), None),                     # the module itself
    (OLD.replace("def test_one():", "# a word\ndef test_one():"), set()),                  # a comment: no test
    ("def test_one(:\n", None),                                                             # unreadable: every test
])
def test_the_changed_tests_of_a_changed_test_file(new, said):
    """A TEST FILE THE BRANCH CHANGES: its tests whose definition changed (decorators included), or None — every test —
    when anything else changed (a helper, an import, a statement of the module) or a version cannot be read. A test that
    cannot be proven unchanged runs."""
    assert L.changed_tests(OLD, new) == said
    assert L.changed_tests(None, OLD) is None                                                # a new file: every test


IDS = {"tests/test_own.py": ["tests/test_own.py::test_one", "tests/test_own.py::test_two[1]",
                             "tests/test_own.py::test_two[2]", "tests/test_own.py::TestThree::test_a",
                             "tests/test_own.py::test_five"],
       "tests/test_new.py": ["tests/test_new.py::test_x", "tests/test_new.py::test_y"],
       "tests/test_other.py": [f"tests/test_other.py::test_{i}" for i in range(12)],
       "tests/test_single.py": ["tests/test_single.py::test_only"]}


def test_the_plan_runs_what_changed_whole_and_one_browser_test_of_each_other_file():
    """Changed tests whole, every test of a test file whose helpers changed or that is new, and one browser test of
    each other concerned file — the same for the same tree, chosen by a stable hash of the tree and the test's id."""
    changes = {"tests/test_own.py": {"test_two", "TestThree"}, "tests/test_new.py": None}
    got = L.browser_plan(IDS, changes, "tree1")
    assert got["tests/test_new.py"] == {"run": IDS["tests/test_new.py"], "changed": 2, "of": 2}
    own = got["tests/test_own.py"]
    assert own["changed"] == 3 and own["of"] == 5 and len(own["run"]) == 4
    assert {"tests/test_own.py::test_two[1]", "tests/test_own.py::test_two[2]",
            "tests/test_own.py::TestThree::test_a"} <= set(own["run"])
    assert got["tests/test_other.py"]["changed"] == 0 and len(got["tests/test_other.py"]["run"]) == 1
    assert got["tests/test_single.py"]["run"] == ["tests/test_single.py::test_only"]
    assert L.browser_plan(IDS, changes, "tree1") == got
    picks = {L.browser_plan(IDS, changes, f"tree{i}")["tests/test_other.py"]["run"][0] for i in range(40)}
    assert len(picks) > 3                                       # another tree, another test: every test in turn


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
    monkeypatch.setattr(L, "preflight", lambda: {})
    monkeypatch.setattr(L, "behind", lambda base: "")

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
    picks every test file importing a helper of `tests/` that imports it. The file picked, its `render` tests run here,
    without asking (lot C)."""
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
                                       ("src/openinterests/app/asset_page.py", 80), (DELIVER, 6)])
def test_the_local_selection_stays_targeted(path, most):
    """Discovery 79: an ordinary change gets a first result in under ten minutes. CI's whole selection here (its package
    rule, its names read in the tests' text) picked 404 files for `chart.py`, 33 minutes on this Mac; the helpers of
    `tests/` alone keep it near the direct rule — the rest plays in the PR. `deliver.py`: 6 since framing 89 (the hook
    refusing a hand dispatch names it as the path that runs the full proof). `asset_page.py`: 80 since the review of
    50169177 (34 files, + 15 naming it by a computed path, + 25 calling `ui.assets()` or another function importing it
    in its body: `tests/test_design_system.py` among them)."""
    got = L.concerned([path])
    assert len(got) <= most, len(got)


@pytest.mark.parametrize("path,most", [("scripts/merge_guard.py", 40), ("tests/test_pr_says.py", 20),
                                       ("tests/test_selector_links.py", 20)])
def test_naming_a_file_in_this_script_never_ties_it_to_every_test_that_imports_the_script(path, most):
    """The CI selection reads a file's names in the text of every file (`ci_select.Graph.named`): a path written in this
    script's docstring or a list of tests in its code tied that file to every test importing the script — a change of
    the merge guard selected 265 test files, of the PR guard's test 261 (19 and 12 on main 4b5b897c)."""
    got = _ci_select().select([path], said=lambda _p: None)
    assert got != "ALL" and len(got) <= most, len(got)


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


# -- lot C: the journeys a change concerns run without asking (adverse review of 2026-12-06, M3) --------------------------

def test_a_changed_app_module_runs_its_journeys_and_says_why():
    """M3: `local_tests.py` left out `journey` and `render` unless `--journeys` was typed, and CI no longer runs on a PR:
    a broken screen was found at the Mainnet proof, after the merge (about 80 billed minutes, a new PR, a new proof).
    A change to `src/openinterests/app/asset_page.py` now concerns the files whose browser tests the plan samples, each
    said with the changed path that concerns it."""
    path = "src/openinterests/app/asset_page.py"
    graph = L.graph_of()
    files = L.concerned([path], graph=graph)
    got = L.reasons(files, [path], graph)
    assert {"tests/test_asset_page.py", "tests/test_asset_ticket_direct_price.py"} <= set(got)
    assert set(got) == set(files) and all(why == [path] for why in got.values())


def test_the_plan_is_said_before_it_runs(monkeypatch, capsys):
    """Each file of the plan said before any test runs: how many of its browser tests run, which, and why."""
    monkeypatch.setattr(L, "changed", lambda base: ["src/openinterests/market/chart.py"])
    monkeypatch.setattr(L, "concerned", lambda paths, graph=None: ["tests/test_entry_choice_page.py",
                                                                    "tests/test_local_tests.py"])
    monkeypatch.setattr(L, "preflight", lambda: {})
    monkeypatch.setattr(L, "behind", lambda base: "")
    monkeypatch.setattr(L, "graph_of", lambda: None)
    monkeypatch.setattr(L, "reuse", lambda *a, **k: ([], "no receipt"))
    ids = [f"tests/test_entry_choice_page.py::test_{i}" for i in range(7)]
    monkeypatch.setattr(L, "pytest_collect", lambda cmd, env: (0, "\n".join(ids) + "\n\n7 tests collected in 1s\n"))
    assert L.main(["--dry"]) == 0
    out = capsys.readouterr().out
    assert "browser tests: 1 of 7 in 1 concerned file(s)" in out and "the complete proof plays them all" in out
    line = next(x for x in out.splitlines() if x.startswith("  tests/test_entry_choice_page.py — "))
    assert "1 of 7 by a stable hash" in line and "concerned by src/openinterests/market/chart.py" in line
    assert "test_local_tests.py —" not in out and "--journeys" not in out


def test_only_a_test_that_drives_the_browser_is_sampled_every_other_runs():
    """OPUS REVIEW OF f21b30a1: `tests/conftest.py` marks `browser` every test of a module whose text names Playwright,
    unit tests riding along (for the nightly lane). Sampled among them, `tests/test_asset_page.py` ran 1 of its 44 tests,
    its unit tests unrun yet stamped. The plan samples the tests that drive a browser themselves (`drives_browser`: by
    their code or a fixture, or `journey`, `render`); the first run plays every other — a real collection of the file."""
    f = "tests/test_asset_page.py"

    def collected(marks):
        """A real collection by the interpreter running this suite (the Mac's or the proof's Linux machine: never the
        Mac's own `UV`, which the proof has not; Opus review of e7a7de0b)."""
        got = subprocess.run([sys.executable, "-m", "pytest", f, "--collect-only", "-q", "-p", "no:cacheprovider",
                              "-m", marks], cwd=L.ROOT, capture_output=True, text=True)
        assert got.returncode == 0, got.stdout[-2000:] + got.stderr[-2000:]
        return [x.strip() for x in got.stdout.splitlines() if x.startswith(f + "::")]
    sampled, first = collected(L.BROWSER_MARKS), collected(L.FIRST_MARKS)
    every = collected("not sdk_contract and not retired")
    assert sampled and first and set(sampled) | set(first) == set(every) and not set(sampled) & set(first)
    unit = {f"{f}::test_any_market_of_the_capture_has_its_page_and_no_other", f"{f}::test_a_kept_file_without_volume_still_loads",
            f"{f}::test_a_market_order_is_placed_by_place_order_too"}
    assert unit <= set(first), unit - set(first)
    assert f"{f}::test_the_preparation_s_gestures_are_kept_and_the_page_says_them" in sampled      # a `browser` fixture


@pytest.mark.parametrize("code,stdout", [(1, "ERROR collecting\n"), (0, "no id here\n"), (4, "")])
def test_a_collection_that_cannot_be_read_runs_every_browser_test(monkeypatch, capsys, code, stdout):
    """What cannot be proven replays: an unreadable collection plays every browser test of the concerned files."""
    monkeypatch.setattr(L, "pytest_collect", lambda cmd, env: (code, stdout))
    got, why = L.plan_of(["tests/test_a.py"], {}, "tree")
    assert got is None and why


def test_no_browser_test_collected_is_an_empty_plan(monkeypatch):
    monkeypatch.setattr(L, "pytest_collect", lambda cmd, env: (5, "no tests collected (3 deselected)\n"))
    assert L.plan_of(["tests/test_a.py"], {}, "tree") == ({}, "")


@pytest.fixture
def selection_repo(tmp_path, monkeypatch):
    for k in L.HOOK_VARS:                                   # a run under git's hook: never its repository
        monkeypatch.delenv(k, raising=False)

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


# -- the receipt and the delta (audit of 2026-12-06: a naming commit replayed the branch's 18 min 49 s) -------------------

ENV = {"python": "3.12.14", "pytest": "9.0.0", "pyyaml": "6.0", "playwright": "1.62.0", "pillow": "12.0",
       "packages": "p", "vars": "v", "chromium": "/c"}
FILES = {"src/openinterests/__init__.py": "", "src/openinterests/a.py": "A = 1\n", "src/openinterests/b.py": "B = 1\n",
         "tests/__init__.py": "", "tests/test_a.py": "from openinterests import a\n",
         "tests/test_b.py": "from openinterests import b\n",
         #: A FILE HOLDING THREE JOURNEYS (the mark split here: this file holds none)
         "tests/test_b_page.py": "import pytest\nfrom openinterests import b\n" + "".join(
             f"\n\n@pytest.mark" f".journey\ndef test_the_page_{i}():\n    pass\n" for i in range(3)),
         "tests/test_page_references.py": "from openinterests import a\n",
         "tests/test_harness_rules.py": "RULES = 1\n",
         "tests/fixtures/web/VALIDATED.json": "{}\n", "tests/fixtures/web/page.html": "<p>page</p>\n",
         "docs/NOTE.md": "note\n", "scripts/local_tests.py": "# the push guard guards a repository holding it\n"}


class Repo:
    """A repository of its own: `main` at `base`, a branch `feature` on it; pytest doubled, its runs recorded."""

    def __init__(self, root: Path, stamps: Path):
        self.root, self.stamps, self.runs, self.env, self.code = root, stamps, [], dict(ENV), 0
        self.envs, self.codes = [], []                  # `codes`: pytest's exit for each run in turn, then `code`

    def git(self, *args) -> str:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}     # never the repository git hooks
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True, env=env).strip()

    def commit(self, message: str, files: dict) -> str:
        for name, text in files.items():
            p = self.root / name
            if text is None:
                p.unlink()
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text)
        self.git("add", "-A")
        self.git("-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                 "commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def pytest(self, cmd, env):
        self.envs.append(dict(env))
        start = next(i for i in range(len(cmd)) if cmd[i - 2:i] == ["-m", "pytest"])
        files = cmd[start:cmd.index("-q")]
        marks = cmd[len(cmd) - cmd[::-1].index("-m")]                   # the last `-m`: the marks, not `python -m`
        self.runs.append((sorted(files), "not drives_browser" not in marks))      # True: a run of browser tests
        return self.codes.pop(0) if self.codes else self.code

    def collect(self, cmd, env):
        """`--collect-only -q` of the browser tests: a test decorated with a journey or render mark is one."""
        start = next(i for i in range(len(cmd)) if cmd[i - 2:i] == ["-m", "pytest"])
        ids = [f"{f}::{name}" for f in cmd[start:cmd.index("-q")] if (self.root / f).is_file()
               for name in re.findall(r"@pytest\.mark\.(?:journey|render)\s*\ndef (test_\w+)",
                                      (self.root / f).read_text())]
        return (0, "\n".join(ids) + f"\n\n{len(ids)} tests collected\n") if ids else (5, "no tests collected\n")

    def ran(self) -> set:
        return {f.split("::")[0] for files, _ in self.runs for f in files}

    def main(self, *argv) -> int:
        self.runs = []
        return L.main(["--base", self.base, *argv])

    def stamped(self) -> list:
        return sorted(p.name for p in self.stamps.iterdir()) if self.stamps.exists() else []

    def receipt(self) -> dict:
        return json.loads((self.stamps / self.git("rev-parse", "HEAD^{tree}")).read_text())


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for k in L.HOOK_VARS:                                   # a run under git's hook: never its repository
        monkeypatch.delenv(k, raising=False)
    r = Repo(tmp_path / "repo", tmp_path / "stamps")
    r.root.mkdir()
    r.git("init", "-q", "-b", "main")
    r.base = r.commit("base", FILES)
    r.git("checkout", "-q", "-b", "feature")
    monkeypatch.setattr(L, "ROOT", r.root)
    monkeypatch.setattr(L, "STAMPS", r.stamps)
    monkeypatch.setattr(L, "preflight", lambda: dict(r.env))
    monkeypatch.setattr(L, "pytest_run", r.pytest)
    monkeypatch.setattr(L, "pytest_collect", r.collect)
    return r


def _first_green(repo) -> None:
    """The branch changes `a.py`; a complete run stamps it."""
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 0
    assert repo.ran() == {"tests/test_a.py", "tests/test_page_references.py"}


def test_a_branch_touching_only_a_pinned_reference_plays_every_reference_test(repo, capsys):
    """(a) THE AUDIT, 2026-12-06: `concerned(["tests/fixtures/manual/web/VALIDATED.json"])` rendered 0 file — a branch
    touching only references ran 0 test, exited 0 and was stamped. As CI does: every reference test and the harness."""
    assert set(L.concerned(["tests/fixtures/web/page.html"])) == {"tests/test_page_references.py",
                                                                    "tests/test_harness_rules.py"}
    repo.commit("re-pin", {"tests/fixtures/web/page.html": "<p>new</p>\n"})
    assert repo.main() == 0
    assert repo.ran() == {"tests/test_page_references.py", "tests/test_harness_rules.py"}
    assert "complete: no receipt" in capsys.readouterr().out


def test_the_real_registry_plays_every_reference_and_its_guards():
    got = set(L.concerned(["tests/fixtures/manual/web/VALIDATED.json"]))
    assert set(L.references()) | {g for g in L.REFERENCE_GUARDS if (L.ROOT / g).exists()} <= got
    assert "tests/test_name_validation.py" in got and "tests/test_harness_rules.py" in got


def test_the_stamp_is_a_receipt_saying_what_it_proves(repo):
    _first_green(repo)
    got = repo.receipt()
    assert got["version"] == 1 and got["tree"] == repo.git("rev-parse", "HEAD^{tree}") and got["base"] == repo.base
    assert got["files"] == ["tests/test_a.py", "tests/test_page_references.py"] and got["journeys"] is True
    assert got["whole"] == got["files"]
    assert {k: v for k, v in got["env"].items() if k != "vars"} == {k: v for k, v in ENV.items() if k != "vars"}
    assert set(got["selector"]) == set(L.SELECTOR) and got["since"] is None
    #: MEASURED (n12): when it started and ended, how long each part took, what it ran
    assert got["started"] <= got["ended"] and got["started"].endswith("Z") and got["ran"] == 2
    assert set(got["seconds"]) == {"preflight", "selection", "tests", "total"} and got["mode"].startswith("complete")


def test_a_naming_commit_plays_only_the_references_and_their_harness(repo, capsys):
    """(b) Registry alone: the commit naming Vincent's words changes `VALIDATED.json` only — the references and the
    harness run; the branch's other tests, green on the parent tree that differs only there, are reused."""
    _first_green(repo)
    parent = repo.git("rev-parse", "HEAD")
    repo.commit("name his words", {"tests/fixtures/web/VALIDATED.json": '{"ok": 1}\n'})
    capsys.readouterr()
    assert repo.main() == 0
    assert repo.ran() == {"tests/test_page_references.py", "tests/test_harness_rules.py"}
    assert f"delta since {parent[:8]}: 2 file(s) to run (1 reused)" in capsys.readouterr().out
    got = repo.receipt()
    assert got["since"] == parent and "tests/test_a.py" in got["files"]


def test_a_fixture_alone_plays_the_references_not_the_rest(repo):
    """Fixture alone: a re-pinned page, as the registry."""
    _first_green(repo)
    repo.commit("re-pin", {"tests/fixtures/web/page.html": "<p>re-pinned</p>\n"})
    assert repo.main() == 0
    assert repo.ran() == {"tests/test_page_references.py", "tests/test_harness_rules.py"}


def test_a_commit_changing_only_a_test_plays_it_whole_and_nothing_else(repo):
    """(c) Tests alone: the changed test file runs whole (it holds no journey: one run); the rest is reused."""
    _first_green(repo)
    repo.commit("test only", {"tests/test_a.py": "from openinterests import a\nX = 2\n"})
    assert repo.main() == 0
    assert repo.runs == [(["tests/test_a.py"], False)]
    assert "tests/test_a.py" in repo.receipt()["whole"]


def test_an_inventory_test_plays_whole_in_every_control_that_changes_more_than_documents(repo, capsys):
    """Framing 91, lot 3: the services' reach and the page's weight read the whole tree, no import ties a change to
    them, and the full proof found them red at its first try (7 of its 12 reds since 2026-12-06). Marked, they play in
    every control that changes more than documents, their browser tests whole, never sampled; a note plays none."""
    tree = "import pytest\nPLAYED_BY_EVERY_CONTROL = True\n" + "".join(
        f"\n\n@pytest.mark" f".render\ndef test_whole_{i}():\n    pass\n" for i in range(2))
    repo.base = repo.commit("an inventory test", {"tests/test_tree.py": tree})
    repo.commit("a note", {"docs/NOTE.md": "changed\n"})
    assert repo.main() == 0 and "tests/test_tree.py" not in repo.ran()
    repo.commit("a script", {"scripts/tool.py": "X = 1\n"})
    capsys.readouterr()
    assert repo.main() == 0
    assert repo.ran() == {"tests/test_tree.py"}
    assert [files for files, browser in repo.runs if browser] == [
        ["tests/test_tree.py::test_whole_0", "tests/test_tree.py::test_whole_1"]]
    assert "tests/test_tree.py — all 2; an inventory test, played by every control" in capsys.readouterr().out


@pytest.mark.parametrize("gone", ["scripts/machine/tool.py", "src/openinterests/b.py"])
def test_a_branch_that_only_deletes_code_plays_the_inventory_tests_a_deleted_note_none(repo, gone):
    """Review of 3c2146b3: a deleted path is `exempt` for the change's own tests, yet removing a module a service reaches
    is what the services' reach test reads. A deletion of code plays the inventory; a deleted note does not."""
    tree = "PLAYED_BY_EVERY_CONTROL = True\n\n\ndef test_reach():\n    pass\n"
    repo.base = repo.commit("an inventory test and a tool", {"tests/test_tree.py": tree,
                                                              "scripts/machine/tool.py": "X = 1\n"})
    repo.commit("a note deleted", {"docs/NOTE.md": None})
    assert repo.main() == 0 and "tests/test_tree.py" not in repo.ran()
    repo.commit("code deleted", {gone: None})
    repo.main()
    assert "tests/test_tree.py" in repo.ran()


def test_the_inventory_tests_the_full_proof_found_red_are_marked():
    """The four the red proofs named (runs 48001908763, 48086996113, 48345360376, 48357072833, 48419345860,
    48053423402, 48056365136), by their names without `tests/test_` (a path written here would tie this file to them)."""
    assert {f[len("tests/test_"):-len(".py")] for f in L.inventory()} >= {
        "service_modules", "asset_page_load_budget", "design_system", "execution_core"}


PAGE = [f"tests/test_b_page.py::test_the_page_{i}" for i in range(3)]


def test_a_concerned_file_runs_one_browser_test_by_a_stable_hash_and_says_why(repo, capsys):
    """`b.py` changes; `test_b_page.py`, not changed itself, runs one of its three journeys — after every concerned file
    green without its browser tests — said with the path that concerns it; the receipt says it was sampled."""
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    assert repo.main() == 0
    assert repo.runs[0] == (["tests/test_b.py", "tests/test_b_page.py"], False)
    assert len(repo.runs) == 2 and repo.runs[1][1] is True and len(repo.runs[1][0]) == 1 and repo.runs[1][0][0] in PAGE
    out = capsys.readouterr().out
    line = next(x for x in out.splitlines() if x.startswith("  tests/test_b_page.py — "))
    assert "1 of 3 by a stable hash" in line and "concerned by src/openinterests/b.py" in line
    assert "tests/test_b.py —" not in out
    got = repo.receipt()
    assert got["journeys"] is True and got["files"] == ["tests/test_b.py", "tests/test_b_page.py"]
    assert got["whole"] == ["tests/test_b.py"] and got["sampled"] == {"tests/test_b_page.py": repo.runs[1][0]}


def test_a_changed_test_runs_whole_its_file_sampled_for_the_rest(repo):
    """The branch changes one journey of `test_b_page.py` (its body only): that journey runs, and one of the others."""
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    text = (repo.root / "tests/test_b_page.py").read_text()
    repo.commit("one journey", {"tests/test_b_page.py": text.replace(
        "def test_the_page_1():\n    pass", "def test_the_page_1():\n    assert True")})
    assert repo.main() == 0
    ran = repo.runs[-1][0]
    assert repo.runs[-1][1] is True and len(ran) == 2 and PAGE[1] in ran
    assert repo.receipt()["sampled"] == {"tests/test_b_page.py": ran}


def test_a_changed_helper_of_a_test_file_runs_every_browser_test_of_it(repo):
    text = FILES["tests/test_b_page.py"]
    repo.commit("a helper", {"tests/test_b_page.py": text + "\n\ndef helper():\n    return 1\n"})
    assert repo.main() == 0
    assert repo.runs[-1] == (PAGE, True)
    assert "tests/test_b_page.py" in repo.receipt()["whole"] and repo.receipt()["sampled"] == {}


def test_a_sampled_file_green_on_identical_inputs_is_reused_not_run_again(repo, capsys):
    """A document changes after the green run: the sampled file, green on inputs the document cannot reach, is reused —
    a run on this tree would sample it the same way."""
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    assert repo.main() == 0
    green = repo.git("rev-parse", "HEAD")
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    capsys.readouterr()
    assert repo.main() == 0 and repo.runs == []
    assert f"delta since {green[:8]}: 0 file(s) to run (2 reused)" in capsys.readouterr().out


def test_a_file_green_without_its_browser_tests_is_never_reused_for_them(repo, capsys):
    """A receipt from before lot C proved `test_b_page.py` without its journeys (`journeys` false, neither whole nor
    sampled): the file runs again, a journey included; `test_b.py`, proven whole there, is reused."""
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    assert repo.main() == 0
    p = repo.stamps / repo.git("rev-parse", "HEAD^{tree}")
    old = json.loads(p.read_text())
    old.update(journeys=False, whole=["tests/test_b.py"])
    old.pop("sampled")
    p.write_text(json.dumps(old))
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    capsys.readouterr()
    assert repo.main() == 0
    assert repo.runs[0] == (["tests/test_b_page.py"], False) and repo.runs[1][1] is True
    assert "1 file(s) to run (1 reused)" in capsys.readouterr().out


def test_an_unreadable_collection_runs_every_browser_test_of_the_concerned_files(repo, monkeypatch, capsys):
    monkeypatch.setattr(L, "pytest_collect", lambda cmd, env: (2, "ERROR\n"))
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    assert repo.main() == 0
    assert repo.runs[1] == (["tests/test_b.py", "tests/test_b_page.py"], True)
    assert "every browser test runs" in capsys.readouterr().out
    assert repo.receipt()["whole"] == ["tests/test_b.py", "tests/test_b_page.py"]


@pytest.mark.parametrize("codes,exit,second,stamped", [
    ([5, 0], 0, True, True),        # every concerned test drives a browser: the first run collects none
    ([0, 5], 0, True, True),        # the second run collects none (a test skipped by a mark)
    ([5, 5], 5, True, False),       # nothing collected at all: nothing proven
    ([1], 1, False, False),         # red first: the browser's minutes are not spent
    ([0, 1], 1, True, False),       # a red journey
])
def test_the_two_runs_decide_together(repo, codes, exit, second, stamped):
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    repo.codes = list(codes)
    assert repo.main() == exit
    assert len(repo.runs) == (2 if second else 1)
    assert bool(repo.stamped()) is stamped


def test_journeys_is_no_option_any_more(repo, capsys):
    """The journeys a change concerns always run: `--journeys` is refused, said, nothing run."""
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    assert repo.main("--journeys") == 2 and repo.runs == []
    assert "refused, --journeys" in capsys.readouterr().err and not repo.stamped()


def test_a_moving_base_plays_what_the_new_base_requires_and_what_it_changed(repo, capsys):
    """(d) Moving base: `main` adds a test of `a.py` (which the branch changes) and changes `b.py`; the branch merges it.
    The new test runs (only the new base makes it required); `test_b.py` is not required; the rest is reused."""
    _first_green(repo)
    repo.commit("test only", {"tests/test_a.py": "from openinterests import a\nX = 2\n"})
    assert repo.main() == 0
    parent = repo.git("rev-parse", "HEAD")
    repo.git("checkout", "-q", "main")
    repo.base = repo.commit("main moves", {"tests/test_new.py": "from openinterests import a\n",
                                           "src/openinterests/b.py": "B = 2\n"})
    repo.git("checkout", "-q", "feature")
    repo.git("-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
             "merge", "-q", "--no-edit", "main")
    capsys.readouterr()
    assert repo.main() == 0
    assert repo.runs == [(["tests/test_new.py"], False)]
    assert f"delta since {parent[:8]}" in capsys.readouterr().out


def _unknown(repo, case):
    if case == "old receipt":
        (repo.stamps / repo.git("rev-parse", "HEAD^{tree}")).write_text("")
        repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
        return "old format"
    if case == "other selector":
        p = repo.stamps / repo.git("rev-parse", "HEAD^{tree}")
        got = json.loads(p.read_text())
        got["selector"]["tests/conftest.py"] = "0" * 40
        p.write_text(json.dumps(got))
        repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
        return "the selection changed"
    if case == "altered environment":
        repo.env["playwright"] = "1.63.0"
        repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
        return "the environment changed"
    changes, why = {
        "unplaced path": ({"data/rows.csv": "1\n"}, "no test is tied to data/rows.csv"),
        "conftest": ({"tests/conftest.py": "X = 1\n"}, "tests/conftest.py"),
        "test helper": ({"tests/scene.py": "X = 1\n"}, "tests/scene.py is a helper of the tests"),
        "removed module": ({"src/openinterests/b.py": None}, "src/openinterests/b.py removed"),
        "source data": ({"src/openinterests/page.html": "<p>\n"}, "is read at run time by the source"),
    }[case]
    repo.commit(case, changes)
    return why


@pytest.mark.parametrize("case", ["old receipt", "other selector", "altered environment", "unplaced path", "conftest",
                                  "test helper", "removed module", "source data"])
def test_any_unknown_plays_the_whole_selection_and_says_why(repo, capsys, case):
    """(e) Closed on the unknown: an old (empty) receipt, another selector, another environment, a path no test is tied
    to, a rule of every test, a helper of the tests, a removed module, a file the source reads at run time — the whole
    selection plays, its reason said."""
    _first_green(repo)
    why = _unknown(repo, case)
    capsys.readouterr()
    assert repo.main() == 0
    assert repo.ran() >= {"tests/test_a.py", "tests/test_page_references.py"}
    out = capsys.readouterr().out
    assert "local tests: complete: " in out and why in out


def test_the_push_guard_reads_the_new_stamp_as_it_read_the_old(repo):
    """(f) The push guard is unchanged: it reads that the stamp of the tree pushed exists."""
    import push_guard
    _first_green(repo)
    assert push_guard.refused("git push origin feature", str(repo.root), stamps=repo.stamps) is None
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    assert push_guard.refused("git push origin feature", str(repo.root), stamps=repo.stamps)


def test_a_stamp_folder_the_run_cannot_write_is_said_first_and_a_green_run_exits_1(repo, capsys):
    """Read on 2026-12-06: Codex's `workspace-write` sandbox refuses `~/.cache/openinterests/local-green`
    (« Operation not permitted »); the run crashed after its tests. Said before the tests; green, exit 1, no stamp."""
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    repo.stamps.mkdir()
    repo.stamps.chmod(0o500)
    try:
        assert repo.main() == 1
    finally:
        repo.stamps.chmod(0o700)
    err = capsys.readouterr().err
    assert "will not be stamped" in err and "green, NOT stamped" in err
    assert repo.ran() and not list(repo.stamps.iterdir())


def test_a_test_that_lists_a_directory_is_never_reused_across_a_change(repo):
    """A test that globs reads files no name ties to it: across any change it runs again."""
    repo.commit("lister", {"tests/test_lists.py": "from openinterests import a\nimport pathlib\n"
                                                  "N = list(pathlib.Path('.').glob('*'))\n",
                           "src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 0
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    assert repo.main() == 0
    assert repo.ran() == {"tests/test_lists.py"}


def test_a_listing_counts_in_the_test_or_its_scenes_never_in_a_test_module_imported_for_its_helpers(repo):
    """Measured on #1634: counting the listings of test modules imported for their helpers blocked 164 of 284 files —
    their own tests do not run in the importer. A scene of `tests/` that lists the repository still counts; a listing
    of `tmp_path` reads no file of the repository."""
    repo.commit("listers", {
        "tests/surfaces.py": "import pathlib\nALL = sorted(pathlib.Path('src').rglob('*.py'))\n",
        "tests/test_with_scene.py": "from tests import surfaces\nfrom openinterests import a\n",
        "tests/test_lister.py": "import pathlib\ndef test_x():\n    list(pathlib.Path('docs').glob('*'))\n",
        "tests/test_with_helper.py": "from tests.test_lister import test_x as _x\nfrom openinterests import a\n",
        "tests/test_tmp.py": "from openinterests import a\ndef test_t(tmp_path):\n    list(tmp_path.glob('*'))\n"})
    g = L.graph_of()
    assert L.lists_a_directory("tests/test_with_scene.py", g) and L.lists_a_directory("tests/test_lister.py", g)
    assert not L.lists_a_directory("tests/test_with_helper.py", g) and not L.lists_a_directory("tests/test_tmp.py", g)


# -- a dependency that cannot be proven replays (Opus review of #1635 at f6facaa2) ---------------------------------------

def test_a_data_file_read_by_a_computed_name_is_never_reused_after_it_changes(repo):
    """Review, finding 1 (reproduced: `KeyError: 'panel'`): a re-pin of `asset-position.part.json` reused
    `test_asset_ticket_direct_price.py`, which reads `FIXTURES / f"asset-{name}.part.json"` with
    `FIXTURES = …/"fixtures"/"manual"/"web"`. A changed data file invalidates every required test that names its
    folder as a path component, in its text or in what it reaches of `tests/` and `scripts/`."""
    repo.commit("own test", {"src/openinterests/a.py": "A = 2\n", "tests/test_ticket.py": (
        "import json\nfrom pathlib import Path\nfrom openinterests import a\n"
        "FIXTURES = Path(__file__).parent / 'fixtures' / 'manual' / 'web'\n"
        "def _fixture(name):\n    return json.loads((FIXTURES / f'asset-{name}.part.json').read_text())\n"),
        "tests/fixtures/manual/web/asset-position.part.json": "{}\n"})
    assert repo.main() == 0 and "tests/test_ticket.py" in repo.ran()
    repo.commit("re-pin", {"tests/fixtures/manual/web/asset-position.part.json": '{"panel": 1}\n'})
    assert repo.main() == 0
    assert "tests/test_ticket.py" in repo.ran() and "tests/test_a.py" not in repo.ran()


def test_a_data_file_read_by_a_script_the_test_imports_is_never_reused(repo):
    """The reader may be a script the test imports by its bare name (`sys.path` holds `scripts/`)."""
    repo.commit("script reader", {
        "src/openinterests/a.py": "A = 2\n",
        "scripts/reader.py": "from pathlib import Path\nDATA = Path('data') / 'rows'\n",
        "tests/test_reader.py": "import sys\nsys.path.insert(0, 'scripts')\nimport reader\nfrom openinterests import a\n",
        "data/rows/one.csv": "1\n", "tests/test_names_it.py": "X = 'data/rows/one.csv'\nfrom openinterests import a\n"})
    assert repo.main() == 0
    repo.commit("data", {"data/rows/one.csv": "2\n"})
    assert repo.main() == 0
    assert {"tests/test_reader.py", "tests/test_names_it.py"} <= repo.ran()


def test_a_test_module_imported_by_its_bare_name_carries_its_imports(repo):
    """Review, finding 2: `import test_probe_pilot` after `sys.path.insert(0, tests/)` is an edge `ci_select`'s graph
    cannot resolve — `test_machine_flat_proven.py` was reused after `probe_pilot.py` changed. Bare names of `tests/` and
    `scripts/` modules are edges too."""
    repo.commit("bare", {
        "src/openinterests/a.py": "A = 2\n", "src/openinterests/probe.py": "P = 1\n",
        "tests/test_probe.py": "from openinterests import probe\n",
        "tests/test_flat.py": ("import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).parent))\n"
                               "import test_probe\nfrom openinterests import a\n")})
    assert repo.main() == 0 and "tests/test_flat.py" in repo.ran()
    repo.commit("probe moves", {"src/openinterests/probe.py": "P = 2\n"})
    assert repo.main() == 0
    assert "tests/test_flat.py" in repo.ran()


def test_a_listing_done_by_a_script_the_test_imports_counts(repo):
    """Review, finding 3: a script the test calls may list a directory (`pr_says.py`: `fixtures.rglob(...)`)."""
    repo.commit("script lister", {
        "src/openinterests/a.py": "A = 2\n",
        "scripts/lister.py": "from pathlib import Path\nALL = sorted(Path('docs').rglob('*'))\n",
        "tests/test_uses_lister.py": "import sys\nsys.path.insert(0, 'scripts')\nimport lister\nfrom openinterests import a\n"})
    g = L.graph_of()
    assert L.lists_a_directory("tests/test_uses_lister.py", g)


def test_the_real_bare_imports_the_review_found_are_edges():
    """The pairs the review recorded from the real imports (2026-12-06): each test is invalidated by the module."""
    g = L.graph_of()
    for module, test in (("src/openinterests/execution/probe_pilot.py", "tests/test_machine_flat_proven.py"),
                         ("src/openinterests/execution/probe_pilot.py", "tests/test_replay_testnet_l3_20260921.py"),
                         ("src/openinterests/execution/identity_check.py", "tests/test_replay_testnet_l3_20260921.py"),
                         ("src/openinterests/execution/prelive.py", "tests/test_replay_testnet_l3_20260921.py"),
                         ("src/openinterests/execution/safety.py", "tests/test_replay_testnet_l3_20260921.py"),
                         ("src/openinterests/execution/wiring.py", "tests/test_replay_testnet_l3_20260921.py")):
        if (L.ROOT / module).exists() and (L.ROOT / test).exists():
            assert test in L.invalidated([module], g), (module, test)


def test_a_file_whose_import_closure_reaches_the_change_is_never_reused(repo):
    """Beyond `concerned`: a test importing a module that imports the changed one runs again."""
    repo.commit("chain", {"src/openinterests/c.py": "from openinterests import b\n",
                          "tests/test_c.py": "from openinterests import c\n",
                          "src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 0
    assert "tests/test_c.py" in repo.ran()
    repo.commit("b moves", {"src/openinterests/b.py": "B = 3\n"})
    assert repo.main() == 0
    assert repo.ran() == {"tests/test_b.py", "tests/test_b_page.py", "tests/test_c.py"}


# -- the slow path refused by the tooling (Vincent, 2026-12-06: « Il ne doit pas être possible de garder les process de
# livraison lents et longs ») ---------------------------------------------------------------------------------------------

def test_extra_arguments_are_refused_nothing_run(repo, capsys):
    """Extra arguments played the whole selection, unstamped: the slow path a caller could choose. Refused."""
    _first_green(repo)
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    capsys.readouterr()
    assert repo.main("--", "-k", "x") == 2 and repo.runs == []
    assert "refused, extra arguments" in capsys.readouterr().err
    assert not (repo.stamps / repo.git("rev-parse", "HEAD^{tree}")).exists()


@pytest.mark.parametrize("name", L.FORCING)
def test_a_variable_that_changes_the_run_unrecorded_is_refused(repo, monkeypatch, capsys, name):
    monkeypatch.setenv(name, "-k x")
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 2 and repo.runs == []
    assert f"refused, {name} set" in capsys.readouterr().err


def test_a_control_whose_inputs_did_not_change_is_refused_and_names_its_receipt(repo, capsys):
    """Nothing changed since the receipt of this tree: nothing runs again, the receipt is named and left as it was."""
    _first_green(repo)
    first = repo.receipt()
    capsys.readouterr()
    assert repo.main() == 0 and repo.runs == []
    err = capsys.readouterr().err
    assert "refused, nothing changed since the receipt" in err and str(repo.stamps / first["tree"]) in err
    assert repo.receipt() == first


def test_a_red_control_removes_the_green_receipt_of_its_own_tree(repo, monkeypatch, capsys):
    """Adversarial review of #1640, F2: green without journeys, then red with them (or under a new pytest, or a flaky
    test) on the same tree — the last word of this machine is red, so no receipt says green for these bytes. Since lot C
    (#1639) the journeys always run: a changed input (a variable the code reads) makes the same tree run again."""
    repo.commit("a reads", {"src/openinterests/a.py": "import os\nA = os.environ.get('OI_NETWORK_X')\n"})
    assert repo.main() == 0
    tree = repo.receipt()["tree"]
    repo.code = 1
    monkeypatch.setenv("OI_NETWORK_X", "testnet")
    capsys.readouterr()
    assert repo.main() == 1 and repo.runs
    assert L.receipt_of(tree, repo.stamps)[0] is None
    assert "removed" in capsys.readouterr().err


def test_a_replaced_commit_never_lends_its_tree(repo):
    """F1, on the tool's side: a `git replace` in the clone's common directory never makes a commit read as another's
    tree, for the push or the reuse of a receipt."""
    real_head = repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    real = repo.git("rev-parse", f"{real_head}^{{tree}}")
    repo.git("replace", real_head, repo.base)
    assert L._git("rev-parse", f"{real_head}^{{tree}}") == real


def test_since_cannot_force_the_whole_selection(repo, capsys):
    """`--since` a commit without a receipt only adds a candidate: HEAD's line still gives its receipt."""
    _first_green(repo)
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    capsys.readouterr()
    assert repo.main("--since", repo.base) == 0
    assert "delta since" in capsys.readouterr().out and repo.runs == []


def test_the_best_receipt_on_head_s_line_is_found_beyond_the_parent(repo, capsys):
    """Two commits since the last control: the receipt of HEAD~2 still serves."""
    _first_green(repo)
    green = repo.git("rev-parse", "HEAD")
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    repo.commit("test only", {"tests/test_a.py": "from openinterests import a\nX = 2\n"})
    capsys.readouterr()
    assert repo.main() == 0
    assert repo.runs == [(["tests/test_a.py"], False)] and f"delta since {green[:8]}" in capsys.readouterr().out


def test_only_a_variable_the_code_reads_is_an_input(repo, monkeypatch, capsys):
    """A variable no file reads cannot force the whole selection; one the code reads is an input of the run."""
    repo.commit("a reads", {"src/openinterests/a.py": "import os\nA = os.environ.get('OI_NETWORK_X')\n"})
    assert repo.main() == 0
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    monkeypatch.setenv("OI_NOBODY_READS_ME", "1")
    capsys.readouterr()
    assert repo.main() == 0 and "delta since" in capsys.readouterr().out
    repo.commit("doc", {"docs/NOTE.md": "note 3\n"})
    monkeypatch.setenv("OI_NETWORK_X", "testnet")
    assert repo.main() == 0 and "the environment changed" in capsys.readouterr().out


def test_a_variable_read_only_by_code_the_selection_never_reaches_is_no_input(repo, monkeypatch, capsys):
    """Coordinator, 2026-12-06 (Opus review of #1637, finding 6): `OI_VPS`, set under Claude Code only, made every
    receipt useless to another harness although no selected test reaches the code reading it. Only the variables read
    by the code the selection reaches (its tests, what they import, the scripts they name) are inputs."""
    repo.base = repo.commit("b reads", {"src/openinterests/b.py": "import os\nB = os.environ.get('OI_VPS_X')\n"})
    repo.git("update-ref", "refs/heads/main", repo.base)
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 0 and "tests/test_b.py" not in repo.ran()
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    monkeypatch.setenv("OI_VPS_X", "1")
    capsys.readouterr()
    assert repo.main() == 0 and "delta since" in capsys.readouterr().out and repo.runs == []
    #: WHAT THE SELECTION REACHES STAYS AN INPUT: a script a selected test names, read by its path
    repo.commit("a's test runs a script", {"tests/test_a.py": "from openinterests import a\nS = 'scripts/tool.py'\n",
                                           "scripts/tool.py": "import os\nT = os.environ.get('OI_TOOL_X')\n"})
    assert repo.main() == 0
    repo.commit("doc", {"docs/NOTE.md": "note 3\n"})
    monkeypatch.setenv("OI_TOOL_X", "1")
    assert repo.main() == 0 and repo.ran() == {"tests/test_a.py"}                  # the test reaching it runs again


# -- every control measured (n12) -----------------------------------------------------------------------------------------

def test_every_control_says_its_duration_against_the_target(repo, capsys):
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 0
    last = capsys.readouterr().err.splitlines()[-1]
    assert last.startswith("local tests: control took") and "within the 5 min target (complete: no receipt" in last


def test_over_the_target_the_control_says_why(repo, monkeypatch, capsys):
    """Over the target: the whole selection and its reason, the files run, those with journeys, each part's
    duration."""
    monkeypatch.setattr(L, "TARGET", -1)
    repo.commit("b and its test", {"src/openinterests/b.py": "B = 2\n",
                                   "tests/test_b.py": "from openinterests import b\nX = 2\n"})
    assert repo.main() == 0
    err = capsys.readouterr().err
    assert "OVER the" in err and "complete: no receipt" in err and "2 file(s) run, 1 of 3 browser test(s)" in err
    assert "preflight" in err and "selection" in err and "tests" in err and "browser" in err


def test_a_branch_that_does_not_contain_its_base_is_refused_before_any_test(repo, capsys):
    """Lot 2 of framing 90 (#1679, 2026-12-09): tested and reviewed on a branch without main, refused at the merge,
    everything played again. Refused here in seconds, nothing run, nothing stamped; merged with main, it runs."""
    repo.commit("b changes", {"src/openinterests/b.py": "B = 2\n"})
    repo.git("checkout", "-q", "main")
    moved = repo.commit("main moves", {"docs/NOTE.md": "moved\n"})
    repo.git("checkout", "-q", "feature")
    repo.base = moved
    assert repo.main() == 2
    err = capsys.readouterr().err
    assert "refused, nothing run: the branch does not contain" in err and "1 commit(s) missing" in err
    assert f"git merge {moved}" in err and repo.runs == [] and repo.stamped() == []
    repo.git("-c", "user.name=T", "-c", "user.email=t@example.com", "merge", "-q", "--no-edit", "main")
    assert repo.main() == 0 and repo.runs


def test_the_remote_main_is_fetched_before_it_is_compared(repo, tmp_path, capsys):
    """The default base is `origin/main`: a stale local copy would let a branch behind main through. It is fetched."""
    upstream = tmp_path / "upstream"
    subprocess.check_call(["git", "clone", "-q", "--bare", str(repo.root), str(upstream)])
    repo.git("remote", "add", "origin", str(upstream))
    repo.git("fetch", "-q", "origin")
    work = tmp_path / "work"
    subprocess.check_call(["git", "clone", "-q", "-b", "main", str(upstream), str(work)])
    (work / "docs" / "NOTE.md").write_text("moved upstream\n")
    for args in (["add", "-A"], ["-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                                 "commit", "-qm", "upstream moves"], ["push", "-q", "origin", "main"]):
        subprocess.check_call(["git", "-C", str(work), *args])
    assert L.behind("origin/main").startswith("the branch does not contain origin/main")
    assert repo.git("rev-parse", "origin/main") == subprocess.check_output(
        ["git", "-C", str(work), "rev-parse", "HEAD"], text=True).strip()
    #: `--base <sha>` of the branch's start, as a PR's base taken before main moved: origin/main still required
    assert repo.main() == 2
    err = capsys.readouterr().err
    assert "the branch does not contain origin/main" in err and repo.runs == [] and repo.stamped() == []
    #: main merged, the old `--base <sha>` kept: its receipt would be refused at the merge, so refused here
    repo.git("-c", "user.name=T", "-c", "user.email=t@example.com", "merge", "-q", "--no-edit", "origin/main")
    assert repo.main() == 2
    err = capsys.readouterr().err
    assert f"--base {repo.base} is not origin/main" in err and repo.runs == [] and repo.stamped() == []
    repo.base = "origin/main"
    assert repo.main() == 0 and "is not origin/main" not in capsys.readouterr().err


def test_a_refused_control_is_measured_too(repo, capsys):
    assert repo.main("--", "x") == 2
    assert "local tests: control took" in capsys.readouterr().err


# -- git's pre-push hook: the fast path, whatever drives git --------------------------------------------------------------

def _push(repo, monkeypatch, *shas) -> int:
    """As git calls the hook (githooks(5)): the remote's name and URL as arguments, the refs on stdin."""
    lines = "".join(f"refs/heads/feature {s} refs/heads/feature {'0' * 40}\n" for s in shas)
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(lines))
    repo.runs = []
    return L.main(["--pre-push", "--base", repo.base, "origin", "https://github.com/o/r.git"])


def test_a_run_past_its_deadline_is_stopped_with_its_processes(monkeypatch, tmp_path):
    """Coordinator, 2026-12-06 (Opus review of #1637, finding 6: a screens branch's selection took 18 min 49 s in a
    synchronous `git push`): past its deadline the run is stopped, the processes it started with it."""
    marker = tmp_path / "child"
    monkeypatch.setattr(L, "DEADLINE", time.time() + 1)
    started = time.time()
    code = L.pytest_run(["sh", "-c", f"(sleep 3; touch {marker}) & sleep 30"], dict(os.environ))
    assert code == L.TIMED_OUT and time.time() - started < 10
    time.sleep(3)
    assert not marker.exists()                                          # its child stopped with it


@pytest.mark.parametrize("error", [ProcessLookupError, PermissionError])
def test_a_run_past_its_deadline_is_stopped_when_its_group_is_already_ending(monkeypatch, error):
    """A red local gate, 2026-12-11 (read by the lot 4 agent): on macOS under load, `os.killpg` on a group whose members
    are already exiting raises PermissionError; the run is still reported stopped. Any other error is never hidden."""
    class Proc:
        pid, waits = 4242, 0

        def wait(self, timeout=None):
            Proc.waits += 1
            if Proc.waits == 1:
                raise subprocess.TimeoutExpired("pytest", timeout)
            return -15
    monkeypatch.setattr(L, "DEADLINE", time.time())
    monkeypatch.setattr(L.subprocess, "Popen", lambda *a, **k: Proc())
    killed = []

    def killpg(pid, sig):
        killed.append(sig)
        raise error(1, "the group is ending")
    monkeypatch.setattr(L.os, "killpg", killpg)
    assert L.pytest_run(["pytest"], {}) == L.TIMED_OUT
    assert killed == [L.signal.SIGTERM, L.signal.SIGKILL]
    Proc.waits = 0
    monkeypatch.setattr(L.os, "killpg", lambda pid, sig: (_ for _ in ()).throw(OSError(5, "another error")))
    with pytest.raises(OSError, match="another error"):
        L.pytest_run(["pytest"], {})


def test_the_hook_refuses_a_control_past_its_limit_and_says_why(repo, monkeypatch, capsys):
    """In git's hook the control has `HOOK_LIMIT`: past it, the push is refused with the reason and the command that
    proves the tree outside the push, whose receipt then makes the push instant."""
    seen = []
    monkeypatch.setattr(L, "pytest_run", lambda cmd, env: seen.append(L.DEADLINE) or L.TIMED_OUT)
    head = repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    capsys.readouterr()
    assert _push(repo, monkeypatch, head) != 0 and not repo.stamped()
    err = capsys.readouterr().err
    assert f"{L.HOOK_LIMIT // 60} min" in err and "python3 scripts/local_tests.py" in err
    assert seen and seen[0] is not None and seen[0] <= time.time() + L.HOOK_LIMIT
    assert L.DEADLINE is None                                           # outside the hook, no limit


def test_the_hook_takes_git_s_two_arguments_and_nothing_more(repo, monkeypatch, capsys):
    """A real `git push` through the hook, 2026-12-06: git passes the remote's name and URL, refused as extra
    arguments. The hook takes those two; a third is still refused."""
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(""))
    assert L.main(["--pre-push", "origin", "https://github.com/o/r.git"]) == 0
    assert L.main(["--pre-push", "origin", "https://github.com/o/r.git", "tests/test_a.py"]) == 2


def test_the_hook_lets_a_stamped_tree_go_without_running_anything(repo, monkeypatch, capsys):
    _first_green(repo)
    assert _push(repo, monkeypatch, repo.git("rev-parse", "HEAD")) == 0 and repo.runs == []
    assert "already stamped" in capsys.readouterr().err


def test_the_hook_controls_the_tree_checked_out_on_the_fast_path_then_lets_it_go(repo, monkeypatch):
    _first_green(repo)
    repo.commit("name his words", {"tests/fixtures/web/VALIDATED.json": '{"ok": 1}\n'})
    assert _push(repo, monkeypatch, repo.git("rev-parse", "HEAD")) == 0
    assert repo.ran() == {"tests/test_page_references.py", "tests/test_harness_rules.py"}
    assert (repo.stamps / repo.git("rev-parse", "HEAD^{tree}")).exists()


def test_the_hook_refuses_a_red_control(repo, monkeypatch, capsys):
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    repo.code = 1
    assert _push(repo, monkeypatch, repo.git("rev-parse", "HEAD")) == 1
    assert "push refused" in capsys.readouterr().err


def test_the_hook_refuses_an_unstamped_tree_that_is_not_checked_out(repo, monkeypatch, capsys):
    other = repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    repo.commit("more", {"src/openinterests/a.py": "A = 3\n"})
    assert _push(repo, monkeypatch, other) == 1 and repo.runs == []
    assert "is not the tree checked out here" in capsys.readouterr().err


def test_the_hook_refuses_a_working_tree_that_is_not_the_tree_pushed(repo, monkeypatch, capsys):
    head = repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    (repo.root / "src/openinterests/a.py").write_text("A = 9\n")              # uncommitted: the tests would see it
    assert _push(repo, monkeypatch, head) == 1 and repo.runs == []
    assert "is not the tree checked out here" in capsys.readouterr().err


def test_the_hook_never_hands_git_s_repository_to_what_it_runs(repo, monkeypatch, tmp_path):
    """A real `git push` through the hook, 2026-12-06: git exports `GIT_DIR` to its hooks; the tests the control ran
    create repositories of their own with `git -C`, and theirs followed `GIT_DIR` into the repository pushed — a branch
    moved, `core.bare` set on the clone. The hook drops git's variables before anything runs."""
    decoy = tmp_path / "decoy"
    decoy.mkdir()
    subprocess.run(["git", "init", "-q", str(decoy)], check=True,
                   env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    head = repo.git("rev-parse", "HEAD")
    monkeypatch.setenv("GIT_DIR", str(decoy / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(decoy / ".git" / "index"))
    assert _push(repo, monkeypatch, head) == 0
    assert repo.envs and not any(k in e for e in repo.envs for k in L.HOOK_VARS)
    assert "GIT_DIR" not in os.environ and not (decoy / ".git" / "index").exists()


def test_the_hook_lets_a_deletion_go(repo, monkeypatch):
    assert _push(repo, monkeypatch, "0" * 40) == 0 and repo.runs == []


def test_the_hook_reads_the_receipt_never_only_that_a_stamp_exists(repo, monkeypatch, capsys):
    """Review of #1635, finding 6: an old empty stamp, or any file under the tree's name, let the tree go. A stamp that
    proves nothing is no stamp: a tree not checked out is refused, the one checked out is controlled."""
    other = repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    (repo.stamps).mkdir(exist_ok=True)
    (repo.stamps / repo.git("rev-parse", f"{other}^{{tree}}")).write_text("")
    repo.commit("more", {"src/openinterests/a.py": "A = 3\n"})
    assert _push(repo, monkeypatch, other) == 1 and repo.runs == []
    assert "is not the tree checked out here" in capsys.readouterr().err
    head = repo.git("rev-parse", "HEAD")
    (repo.stamps / repo.git("rev-parse", "HEAD^{tree}")).write_text("{}")
    assert _push(repo, monkeypatch, head) == 0 and repo.ran() == {"tests/test_a.py", "tests/test_page_references.py"}
    assert repo.receipt()["version"] == 1


def test_git_s_own_list_of_its_repository_variables_is_dropped(repo, monkeypatch):
    """Opus review of #1635: `HOOK_VARS` was written by hand; `git rev-parse --local-env-vars` adds `GIT_CONFIG`,
    `GIT_CONFIG_PARAMETERS`, `GIT_CONFIG_COUNT`… — `GIT_CONFIG` exported would send the tests' `git config` to that
    file. The hook drops git's own list, and the variables `GIT_CONFIG_COUNT` numbers."""
    listed = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True,
                            env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")}).stdout.split()
    assert listed and set(listed) <= set(L.hook_vars()) and set(L.HOOK_VARS) <= set(L.hook_vars())
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    head = repo.git("rev-parse", "HEAD")
    for k, v in {"GIT_CONFIG": "/nonexistent/config", "GIT_CONFIG_PARAMETERS": "'core.bare'='true'",
                 "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.bare", "GIT_CONFIG_VALUE_0": "true"}.items():
        monkeypatch.setenv(k, v)
    assert _push(repo, monkeypatch, head) == 0
    assert repo.envs and not any(k.startswith("GIT_CONFIG") for e in repo.envs for k in e)


def test_a_moved_base_on_the_same_tree_is_a_changed_input_proven_without_running_again(repo, capsys):
    """The merge guard requires the receipt's base to be the reviewed base. The same tree controlled against a base
    that moved (origin/main fetched since) is no control « whose inputs did not change »: it records the new base,
    reusing every file this tree proved, and runs only what the new base newly requires."""
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    moved = repo.git("rev-parse", "HEAD")
    _first_green(repo)
    old = repo.receipt()
    repo.base = moved
    capsys.readouterr()
    assert repo.main() == 0 and repo.runs == []
    got = repo.receipt()
    assert got["base"] == moved and got["tree"] == old["tree"] and set(old["files"]) <= set(got["files"])
    assert "refused, nothing changed" not in capsys.readouterr().err
    capsys.readouterr()
    assert repo.main() == 0 and "refused, nothing changed" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["/elsewhere/src", "src:/elsewhere/src", "../other-clone/src",
                                   #: F10 (adversarial review of #1640): another worktree under this one, an ignored folder
                                   ".claude/worktrees/other/src", "data/site"])
def test_a_pythonpath_outside_the_repository_is_refused_nothing_run(repo, monkeypatch, capsys, value):
    """Opus review of #1635 (R1): `PYTHONPATH=<the visible clone>/src` made the tests import `openinterests` from the
    clone, not from the tree stamped. An entry outside the repository is refused; `src:.` (CLAUDE.md) goes."""
    monkeypatch.setenv("PYTHONPATH", value)
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 2 and repo.runs == []
    assert "PYTHONPATH" in capsys.readouterr().err and not repo.stamped()


def test_a_stamped_tree_is_pushed_whatever_pythonpath_says(repo, monkeypatch):
    """Opus review of #1640, m3: the refusal came before the hook's own work, so a tree already stamped, which runs no
    test, was refused at push while the Claude Code guard let it go. It applies where tests run."""
    _first_green(repo)
    monkeypatch.setenv("PYTHONPATH", "/elsewhere/src")
    assert _push(repo, monkeypatch, repo.git("rev-parse", "HEAD")) == 0 and repo.runs == []
    repo.commit("more", {"src/openinterests/a.py": "A = 3\n"})
    assert _push(repo, monkeypatch, repo.git("rev-parse", "HEAD")) == 2 and repo.runs == []


def test_a_pythonpath_inside_the_repository_goes(repo, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", f"src:.:{repo.root / 'scripts'}")
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 0 and repo.stamped()


def test_a_red_run_stamps_nothing(repo):
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    repo.code = 1
    assert repo.main() == 1
    assert not repo.stamped()


def test_a_changed_source_no_test_is_tied_to_is_never_stamped(repo, capsys):
    """An empty selection proves nothing: a source changed, no test tied to it — exit 1, no stamp."""
    repo.commit("orphan", {"src/openinterests/orphan.py": "X = 1\n"})
    assert repo.main() == 1
    assert "no test is tied to src/openinterests/orphan.py" in capsys.readouterr().err
    assert not repo.stamped()


def test_a_graft_never_empties_the_selection(repo):
    """Adversarial review of #1640 on 96b45ce7, R-A: a line `<base> <head>` in `.git/info/grafts` (the clone's common
    directory, any worktree) made the base a descendant of the head: `base...HEAD` read empty, a real receipt at 0
    test. Git is read without grafts."""
    head = repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    (repo.root / ".git" / "info").mkdir(exist_ok=True)
    (repo.root / ".git" / "info" / "grafts").write_text(f"{repo.base} {head}\n")
    assert "src/openinterests/a.py" in L.changed(repo.base)
    assert repo.main() == 0 and "tests/test_a.py" in repo.ran()


# -- WHAT A CHANGE REQUIRES, BY ITS CLASS (Vincent, 2026-12-06: the third way of the adversarial review of M2, #1640):
# a file that goes to Mainnet untested, a test aimed at it; `src/` and `tests/`, a test tied, as on main; the rest of
# the code, its syntax checked; documents, images, `tmp/`, witness files and deletions, nothing ------------------------

def test_the_mainnet_list_is_the_six_files_of_class_b():
    assert len(L.RISKY) == 6 and {Path(p).name for p in L.RISKY} == {
        "requirements" + ".txt", "desk-requirements" + ".txt", "openinterests-paper" + ".timer",
        "signer_server" + ".py", "heartbeat" + ".py", "deliver" + ".py"}


@pytest.mark.parametrize("path,exists,kind", [
    ("docs/PILOTAGE.md", True, "exempt"), ("README.md", True, "exempt"), ("web/landing/assets/share.png", True, "exempt"),
    ("web/landing/assets/mark.svg", True, "exempt"), ("tmp/fast.log", True, "exempt"), ("deploy/.trigger", True, "exempt"),
    (DELIVER, False, "exempt"), *[(p, True, "risky") for p in L.RISKY],
    ("src/openinterests/app.py", True, "tested"), ("tests/test_a.py", True, "tested"),
    ("scripts/orphan_tool.py", True, "syntax"), ("deploy/update.sh", True, "syntax"),
    (".github/workflows/envsync.yml", True, "syntax"), ("scripts/wallet/package.json", True, "syntax")])
def test_one_classification_says_what_each_change_requires(path, exists, kind):
    assert L.classify(path, exists) == kind


def test_a_script_no_test_is_tied_to_is_stamped_on_its_syntax(repo):
    """The rest of the code: no test required (the 5 refusals of 90 days were Testnet tools), its syntax checked."""
    repo.commit("tools", {"scripts/orphan_tool.py": "X = 1\n", "deploy/fix.sh": "set -e\necho ok\n",
                          "scripts/conf.json": '{"a": 1}\n'})
    assert repo.main() == 0 and repo.runs == []
    got = repo.receipt()
    assert got["files"] == [] and got["syntax"] == ["deploy/fix.sh", "scripts/conf.json", "scripts/orphan_tool.py"]


@pytest.mark.parametrize("path,text", [("scripts/orphan_tool.py", "X = (\n"), ("deploy/fix.sh", "if then fi\n"),
                                       ("scripts/conf.json", "{a: 1}\n")])
def test_a_syntax_error_is_never_stamped(repo, capsys, path, text):
    repo.commit("broken", {path: text})
    assert repo.main() == 1 and not repo.stamped()
    assert f"syntax of {path}" in capsys.readouterr().err


def test_a_file_that_goes_to_mainnet_requires_a_test_aimed_at_it_not_any_test(repo, capsys):
    """Adversarial review of M2: a test for the PR is no test of the file — touching any test, or naming the file in a
    comment or a docstring, satisfied it. A file of the Mainnet list requires a test whose code names it."""
    repo.commit("deliver and a test", {
        DELIVER: "X = 1\n", "tests/test_a.py": "from openinterests import a\n\n\ndef test_a():\n    pass\n",
        "tests/test_mentions.py": f'"""Covers {DELIVER}."""\n# "{DELIVER}"\n\n\ndef test_m():\n    pass\n'})
    assert repo.main() == 1 and not repo.stamped()
    assert f"no test aims at {DELIVER} itself" in capsys.readouterr().err


@pytest.mark.parametrize("text", [f'DELIVER = "{DELIVER}"\n', 'M = "scripts.' + 'deliver"\n',
                                  "import sys\nsys.path.insert(0, 'scripts')\nimport deliver  # noqa\n"])
def test_a_test_aimed_at_the_file_runs_and_is_recorded(repo, capsys, text):
    repo.commit("deliver", {DELIVER: "X = 1\n", "tests/test_deliver.py": text + "\n\ndef test_d():\n    pass\n"})
    repo.commit("deliver changes", {DELIVER: "X = 2\n"})
    assert repo.main() == 0 and "tests/test_deliver.py" in repo.ran()
    got = repo.receipt()
    assert got["targets"] == {DELIVER: ["tests/test_deliver.py"]} and "tests/test_deliver.py" in got["files"]
    #: WHAT AIMS AT IT, SAID (adversarial review of M2, detection 3): a reviewer sees a link that proves nothing
    assert f"aimed at {DELIVER}: tests/test_deliver.py" in capsys.readouterr().out


def test_a_deletion_requires_nothing_on_both_sides(repo):
    """Opus final review of #1640, M1, settled by the third way: a deleted file has nothing left to test or check — one
    classification on both sides, so no PR gets a receipt the merge guard then refuses."""
    repo.base = repo.commit("orphan", {"scripts/orphan_tool.py": "X = 1\n"})
    repo.git("update-ref", "refs/heads/main", repo.base)
    repo.commit("delete it", {"scripts/orphan_tool.py": None})
    assert repo.main() == 0 and repo.receipt()["files"] == [] and repo.receipt()["syntax"] == []


@pytest.mark.parametrize("renamed", [{}, {"scripts/deliver_v2.py": "X = 1\n"}])
def test_a_file_of_the_mainnet_list_leaves_the_tree_only_with_the_list_itself(repo, capsys, renamed):
    """Opus final review of #1640, m-c: `scripts/deliver.py` renamed `scripts/deliver_v2.py` read as a deletion (nothing
    required) and an addition (its syntax alone) — the new file went to Mainnet with no test aimed at it. A file of
    `RISKY` deleted while `RISKY` still names it is never stamped: the list changes with it, in this reserved script."""
    repo.base = repo.commit("deliver", {DELIVER: "X = 1\n",
                                        "tests/test_deliver.py": f'D = "{DELIVER}"\n\n\ndef test_d():\n    pass\n'})
    repo.git("update-ref", "refs/heads/main", repo.base)
    repo.commit("rename", {DELIVER: None, **renamed,
                           "tests/test_deliver.py":'D = "scripts/deliver_v2.py"\n\n\ndef test_d():\n    pass\n'})
    assert repo.main() == 1 and not repo.stamped()
    assert f"{DELIVER} goes to Mainnet" in capsys.readouterr().err


def test_a_source_no_test_is_tied_to_is_still_refused_as_on_main(repo, capsys):
    repo.commit("orphan source", {"src/openinterests/orphan.py": "X = 1\n"})
    assert repo.main() == 1 and not repo.stamped()
    assert "no test is tied to src/openinterests/orphan.py" in capsys.readouterr().err


def test_a_document_only_branch_is_still_stamped_without_tests(repo):
    repo.commit("doc", {"docs/NOTE.md": "note 2\n"})
    assert repo.main() == 0 and repo.runs == []
    assert repo.receipt()["files"] == []


# -- the preflight: the environment read before any test ------------------------------------------------------------------

def test_a_refused_preflight_runs_nothing_and_stamps_nothing(repo, monkeypatch, capsys):
    def refused():
        raise L.Preflight("Chromium: Error: Executable doesn't exist")
    monkeypatch.setattr(L, "preflight", refused)
    repo.commit("a changes", {"src/openinterests/a.py": "A = 2\n"})
    assert repo.main() == 2 and repo.runs == []
    assert "preflight refused, nothing run: Chromium" in capsys.readouterr().err
    assert not repo.stamped()


def test_the_run_installs_what_the_browser_tests_need_as_the_proof_does():
    """A fresh worktree's `.venv` held no Playwright (read on 2026-12-06): its browser tests skipped, green. The run's
    own environment installs Playwright and Pillow, as `browser-nightly.yml` does."""
    cmd = L.command(["tests/test_a.py"], browser=False, extra=[])
    for p in ("pytest", "pyyaml", "playwright", "pillow"):
        assert cmd[cmd.index(p) - 1] == "--with", p
    proof = (L.ROOT / ".github" / "workflows" / "browser-nightly.yml").read_text()
    assert "--with playwright --with pillow" in proof


def test_the_preflight_refuses_a_missing_uv(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "UV", tmp_path / "uv")
    with pytest.raises(L.Preflight, match="uv not found"):
        L.preflight()


@pytest.mark.parametrize("stdout,match", [
    ('{"env": {}, "problems": ["Chromium: Error: no browser"]}', "Chromium: Error: no browser"),
    ("Traceback", "did not answer")])
def test_the_preflight_refuses_what_the_environment_says_or_fails_to_say(monkeypatch, tmp_path, stdout, match):
    uv = tmp_path / "uv"
    uv.touch()
    monkeypatch.setattr(L, "UV", uv)
    monkeypatch.setattr(L.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout, ""))
    with pytest.raises(L.Preflight, match=match):
        L.preflight()


def test_the_preflight_returns_the_environment_it_read(monkeypatch, tmp_path):
    uv = tmp_path / "uv"
    uv.touch()
    monkeypatch.setattr(L, "UV", uv)
    seen = []

    def fake(cmd, **kw):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"env": ENV, "problems": []}) + "\n", "")
    monkeypatch.setattr(L.subprocess, "run", fake)
    assert L.preflight() == ENV
    assert "playwright" in seen[0] and "launch()" in seen[0][-1]


# -- at most four processes (Vincent, 2026-12-06: « Oui, mais au plus 4 »): one process at low priority (2026-11-21) left
# -- #1634's first pass at 10 min 58 s once its repeated costs were gone, against a target of five ------------------------

def _workers(cmd: list) -> "str | None":
    """pytest's own `-n`, never `nice -n 19`."""
    tail = cmd[3:]
    return tail[tail.index("-n") + 1] if "-n" in tail else None


def test_the_tests_run_on_four_processes_at_most_at_low_priority():
    """The ceiling is Vincent's (« au plus 4 »): whatever is asked, pytest is given four workers at most, under
    `nice -n 19` as before; one unit, one process, as before lot C."""
    assert L.PROCESSES == 4
    assert [L.processes(n) for n in (0, 1, 2, 3, 4, 5, 281)] == [1, 1, 2, 3, 4, 4, 4]
    for asked, got in ((1, None), (2, "2"), (4, "4"), (5, "4"), (99, "4")):
        for browser in (False, True):
            cmd = L.command(["tests/test_a.py"], browser=browser, extra=[], processes=asked)
            assert cmd[:3] == ["nice", "-n", "19"] and _workers(cmd) == got, cmd
    assert _workers(L.command(["tests/test_a.py"], browser=False, extra=[])) is None
    assert _workers(L.command(["tests/test_a.py"], browser=None, extra=[], processes=4)) is None     # a re-pin writes: one
    cmd = L.command(["tests/test_a.py"], browser=False, extra=[], processes=4)
    assert cmd[cmd.index("pytest-xdist") - 1] == "--with"
    proof = (L.ROOT / ".github" / "workflows" / "browser-nightly.yml").read_text()
    assert "--with pytest-xdist" in proof                   # the workers the proof itself runs its tests on


def test_a_control_gives_each_run_as_many_processes_as_it_has_units_four_at_most(repo, monkeypatch):
    """The files of the first run, the browser tests of the plan: each run on as many processes as it has of them, four at
    most — a run of one file starts none beside its own."""
    seen = []
    monkeypatch.setattr(L, "pytest_run", lambda cmd, env: seen.append(_workers(cmd)) or repo.pytest(cmd, env))
    more = {f"tests/test_a{i}.py": "from openinterests import a\n" for i in range(5)}
    more.update({f"tests/test_b{i}_page.py": FILES["tests/test_b_page.py"] for i in range(2)})
    repo.commit("a and b change, more tests", {**more, "src/openinterests/a.py": "A = 2\n", "src/openinterests/b.py": "B = 2\n"})
    assert repo.main() == 0
    first, browser = repo.runs
    assert len(first[0]) > 4 and not first[1] and browser[1] and seen[0] == "4"
    assert seen[1] == str(min(4, len(browser[0]))) and 2 <= len(browser[0])
    repo.commit("one test", {"tests/test_a.py": "from openinterests import a\nX = 3\n"})
    seen.clear()
    assert repo.main() == 0 and repo.runs == [(["tests/test_a.py"], False)] and seen == [None]


def test_a_real_run_never_has_more_than_four_processes_each_at_low_priority(tmp_path):
    """THE CEILING, OBSERVED: the script's own command, asked for far more, run for real on twelve tests that each write
    their process and its priority — four processes at most, every one at the lowest priority. The interpreter is this
    suite's (never the Mac's own `UV`, which the proof has not). This run is a subprocess of the test, as a browser or
    a git is of others: for its second (twelve tests of 30 ms) its four processes run beside the control's own (Opus
    review of eb417acc) — the ceiling is that of the workers a control starts."""
    pytest.importorskip("xdist")                            # the preflight refuses a run's environment without it
    seen = tmp_path / "seen"
    (tmp_path / "test_many.py").write_text(
        "import os, time\nimport pytest\n\n\n@pytest.mark.parametrize('i', range(12))\ndef test_one(i):\n"
        f"    with open({str(seen)!r}, 'a') as f:\n        f.write(f'{{os.getpid()}} {{os.getpriority(os.PRIO_PROCESS, 0)}}\\n')\n"
        "    time.sleep(0.03)\n")
    cmd = L.command(["test_many.py"], browser=False, extra=[], processes=99)
    real = [*cmd[:3], sys.executable, *cmd[cmd.index("python") + 1:]]
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PYTEST_"))}
    got = subprocess.run(real, cwd=tmp_path, env=env, capture_output=True, text=True)
    assert got.returncode == 0, got.stdout[-2000:] + got.stderr[-2000:]
    rows = [line.split() for line in seen.read_text().splitlines()]
    assert len(rows) == 12
    assert 2 <= len({pid for pid, _ in rows}) <= 4 == L.PROCESSES
    assert all(int(nice) >= 19 for _, nice in rows), rows


def test_the_preflight_asks_for_the_workers_plugin():
    """Without pytest-xdist, `-n` is an unknown option: said before any test, never after the selection's minutes."""
    assert "import xdist" in L.PROBE
