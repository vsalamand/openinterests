"""A TEST OF A RETIRED SURFACE IS DESELECTED, NEVER SKIPPED (CI of #1625, run 46710420496: the journeys lane refuses any
SKIPPED journey — « un parcours non joué n'est pas une preuve » — and the tests of the surfaces lot H1 took out of the
interface were skipped). Such a test carries the `retired` marker (pyproject.toml, `81-trading-intelligence/
RETRAIT-SURFACES.md`: Library, Builder, Follow, the public profiles; their code kept), and every selection of every lane
— the two workflows, `scripts/local_tests.py` — excludes it: no lane plays it, none counts it skipped."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = (ROOT / ".github/workflows/tests.yml", ROOT / ".github/workflows/browser-nightly.yml")
#: A PYTEST SELECTION in a workflow's command: `-m <expr>`, never `python -m pytest` nor `python -m playwright`
SELECTION = re.compile(r'(?<![\w-])-m ("[^"]*"|[^\s"]+)')


def selections(text: str) -> list:
    """Every `-m` expression of a workflow; a `"$VAR"` read as each of its assignments that does not build on itself."""
    got = []
    commands = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    for raw in SELECTION.findall(commands):
        expr = raw.strip('"')
        if expr in ("pytest", "playwright"):
            continue
        var = re.fullmatch(r"\$(\w+)", expr)
        if var is None:
            got.append(expr)
            continue
        assigned = re.findall(rf'(?m)^\s*{var.group(1)}="([^"]*)"', text)
        assert assigned, f"{expr}: no assignment"
        got += [a for a in assigned if not a.startswith(expr)]
    return got


def test_every_selection_of_the_two_workflows_excludes_the_retired_tests():
    for flow in WORKFLOWS:
        found = selections(flow.read_text(encoding="utf-8"))
        assert found, flow
        assert [e for e in found if not re.search(r"\bnot retired\b", e)] == [], flow.name


def test_the_local_tests_exclude_the_retired_tests():
    sys.path.insert(0, str(ROOT / "scripts"))
    import local_tests as L
    for journeys in (True, False):
        cmd = L.command(["tests/test_x.py"], journeys=journeys, extra=[])
        marks = cmd[len(cmd) - 1 - cmd[::-1].index("-m") + 1]          # pytest's `-m`, never `python -m pytest`
        assert re.search(r"\bnot retired\b", marks), cmd


def test_the_retired_marker_is_declared_with_its_decision():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'"retired: [^"]*81-trading-intelligence/RETRAIT-SURFACES\.md', text)


def test_no_test_is_skipped_for_a_retired_surface():
    skipped = re.compile(r"skip\(\s*(?:reason=)?\s*\(?\s*\"retired with the Watchlist")
    me = Path(__file__).name
    assert [p.name for p in sorted((ROOT / "tests").glob("*.py"))
            if p.name != me and skipped.search(p.read_text(encoding="utf-8"))] == []


def test_the_guard_reads_a_selection_through_its_variable():
    text = ('MARKS="browser and not sdk_contract"\nMARKS="$MARKS and not journey"\npython -m pytest x -m "$MARKS" -m journey\n'
            "  # `-m sdk_contract` on the whole tree, a comment\n")
    assert selections(text) == ["browser and not sdk_contract", "journey"]


#: THE RETIRED BUILDER'S FIXTURES: every test that takes them is marked (CI of #1625, run 46734719370: one test of
#: test_min_rr_at_entry.py took the Builder's `page`, unmarked, and failed at its setup on the Home's redirect)
RETIRED_FIXTURES = {"tests.test_strategies_builder_v2": {"page", "confirmation_page"},
                    "tests.test_strategies_builder_v4": {"page"}}


def test_every_test_taking_a_retired_builder_fixture_is_marked():
    import ast
    unmarked = []
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        taken = set()
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and node.module in RETIRED_FIXTURES:
                taken |= {a.asname or a.name for a in node.names} & RETIRED_FIXTURES[node.module]
        if path.stem in {m.split(".")[1] for m in RETIRED_FIXTURES}:
            taken |= RETIRED_FIXTURES["tests." + path.stem]
        if not taken:
            continue
        whole = any(isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "pytestmark" for t in n.targets)
                    and "retired" in ast.unparse(n.value) for n in tree.body)
        for node in tree.body:
            if (isinstance(node, ast.FunctionDef) and node.name.startswith("test_") and not whole
                    and taken & {a.arg for a in node.args.args}
                    and not any("retired" in ast.unparse(d) for d in node.decorator_list)):
                unmarked.append(f"{path.name}::{node.name}")
    assert unmarked == []
