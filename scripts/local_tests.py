#!/usr/bin/env python3
"""TARGETED TESTS ON THIS MAC, NEVER THE WHOLE SUITE (Vincent, 2026-11-21: « Ne systématise pas les parcours complets sur
mon Mac avant chaque poussée : conserve les tests locaux ciblés, à un processus en priorité basse, et les parcours
complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac ou sur le VPS »).

    python3 scripts/local_tests.py [--base origin/main] [--journeys] [--repin | --references] [--dry] [-- <extra args>]

The tests a change concerns: the test files it changes, those that import a source module it changes
(`openinterests.a.b.c`, or `from openinterests.a.b import c`), and those importing it through the helpers of
`tests/` that are no test module, at any depth (`scripts/ci_select.py`'s import graph, read by Python 3.12: the Mac's
`python3` runs this script again under it). Supplement the selection with named tests when the change calls for them.
`--journeys` adds browser tests (`-m journey`, `-m render`); the command reports journeys left out.
`--repin` rewrites the pinned references with EVERY reference test (`references`,
`OI_UX_GOLDENS=write`), never only those a change concerns, and lists the pinned pages it rewrote: one re-pin shows
every page that changes — the step before `scripts/name_validation.py`. `--references` runs them all the same way, lists
the pinned pages that differ, then puts every fixture back as it was: THE COMMAND BEFORE ANY VALIDATION QUESTION
(skill `qualite`, « Avant de présenter à Vincent — la liste », `ecrans`; Vincent, 2026-11-25). One process,
`nice -n 19`; the complete Mainnet proof runs on demand. The test files the change itself changes run whole, their
journeys included. Green on the whole selection (no extra arguments), the tree run is stamped under `STAMPS`: the push
guard (`scripts/push_guard.py`) lets only a stamped tree be pushed. Exit: pytest's, 0 when nothing is concerned; with
`--references`, 1 when a pinned page differs."""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UV = Path.home() / "Library/Python/3.9/bin/uv"
#: THE TREES THAT PASSED, read by the push guard (`scripts/push_guard.py`)
STAMPS = Path.home() / ".cache" / "openinterests" / "local-green"
#: THE TESTS THAT READ THE PINNED REFERENCES (`tests/fixtures/**`): what a re-pin rewrites
REFERENCES = ("tests/test_asset_page_references.py", "tests/test_momentum_web_contract.py", "tests/test_parcours_common.py",
              "tests/test_strategies_ideas_references.py", "tests/test_trade_ideas_references.py",
              "tests/test_momentum_ux_contract.py", "tests/test_prepared_entry_ux_references.py",
              "tests/test_four_journeys_references.py", "tests/test_ux_coverage.py", "tests/test_asset_page_common.py",
              "tests/test_after_fill_references.py", "tests/test_roles_references.py")
#: A TEST THAT PINS A REFERENCE through a pin helper (`tests.test_parcours_common.pinned`, the Telegram texts' `pinned`)
PINS = re.compile(r"^from tests(?:\.test_\w+)? import [^\n]*\bpinned\w*\b", re.M)
#: A TEST THAT WRITES ITS OWN PINNED REFERENCE on a re-pin (`OI_UX_GOLDENS=write`), through a helper of its own
GOLDENS = re.compile(r"""environ\.get\(["']OI_UX_GOLDENS["']\)""")
#: WHERE THE PINNED REFERENCES LIVE
FIXTURES = ROOT / "tests" / "fixtures"
#: A TEST MODULE ANOTHER IMPORTS:`from tests import test_x`, `from tests.test_x import …`, `import tests.test_x`
HELPER = re.compile(r"^(?:from tests import ([\w, ]+)|from tests\.(test_\w+) import|import tests\.(test_\w+))", re.M)


def references(tests_dir: Path = ROOT / "tests") -> list:
    """EVERY TEST THAT READS A PINNED REFERENCE: `REFERENCES`, every `test_*reference*.py`, every test that imports a pin
    helper (`pinned`) or writes its own reference (`OI_UX_GOLDENS`) — the list cannot forget one (a red CI, 2026-11-25:
    two references outside it)."""
    found = set()
    for f in tests_dir.glob("test_*.py"):
        text = f.read_text(errors="replace")
        if "reference" in f.name or PINS.search(text) or GOLDENS.search(text):
            found.add(f"tests/{f.name}")
    return sorted(found | {f for f in REFERENCES if (tests_dir.parent / f).exists()})


def snapshot(root: Path = FIXTURES) -> dict:
    """Every file under `root`, its bytes."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def differing(before: dict, root: Path = FIXTURES) -> list:
    """The files under `root` changed, added or removed since `before`."""
    after = snapshot(root)
    return sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))


def restore(before: dict, root: Path = FIXTURES) -> None:
    """`root` put back as `before`: each file changed or removed written again, each one added removed."""
    for k in differing(before, root):
        p = root / k
        if k in before:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(before[k])
        else:
            p.unlink()


def pinned_pages(run, files: list, *, keep: bool, root: "Path | None" = None) -> tuple:
    """`(pytest's exit, the pinned pages that differ)`: every reference test run once with `OI_UX_GOLDENS=write`
    (`run(files, env)`), what it wrote read against the fixtures as they were. `keep` (a re-pin) leaves them written;
    otherwise (`--references`) every fixture is put back, whatever became of the run (interrupted included)."""
    root = root or FIXTURES
    before = snapshot(root)
    try:
        code = run(files, dict(os.environ, OI_UX_GOLDENS="write"))
        return code, differing(before, root)
    finally:
        if not keep:
            restore(before, root)


def _helpers(f: Path, tests_dir: Path) -> set:
    """The test modules `f` imports, at any depth (itself left out)."""
    seen, todo = set(), [f]
    while todo:
        for m in HELPER.finditer(todo.pop().read_text(errors="replace")):
            names = [n.strip().split(" as ")[0] for n in (m.group(1) or "").split(",")] + [m.group(2), m.group(3)]
            for n in names:
                p = tests_dir / f"{n}.py" if n and n.startswith("test_") else None
                if p is not None and p.exists() and p not in seen and p != f:
                    seen.add(p)
                    todo.append(p)
    return seen


def changed(base: str) -> list:
    """The paths the branch and the working tree change against `base`, new files included."""
    git = ("git", "-C", str(ROOT))
    commit = subprocess.run([*git, "rev-parse", "--verify", "--end-of-options", f"{base}^{{commit}}"],
                            check=True, capture_output=True, text=True).stdout.strip()
    diff = ("diff", "--no-renames", "--name-only", "-z")
    out = set()
    for args in ((*diff, f"{commit}...HEAD", "--"), (*diff, "--"), (*diff, "--cached", "--"),
                 ("ls-files", "--others", "--exclude-standard", "-z", "--")):
        got = subprocess.run([*git, *args], check=True, capture_output=True)
        out.update(os.fsdecode(path) for path in got.stdout.split(b"\0") if path)
    return sorted(out)


def graphed(paths: list, root: Path = ROOT) -> set:
    """THE TEST FILES IMPORTING A CHANGED FILE THROUGH THE HELPERS OF `tests/` THAT ARE NO TEST MODULE (scenes, doubles,
    ports), at any depth, read on `scripts/ci_select.py`'s import graph: a red proof, 2026-12-01 (#1612 at 58021c7a) —
    `tests/test_entry_choice_page.py` renders its pages through `tests/journey_scene.py`, which imports
    `openinterests.market.chart`; the direct rule never picked it. Not CI's whole selection (its package rule, its
    names read in the tests' text): 404 files and 33 minutes here for `chart.py`, where an ordinary change gets a first
    result in under ten (discovery 79). Review the local selection against the diff."""
    #: THE GRAPH IS READ AS CI READS IT: an older Python reads 3.12's syntax as unreadable files, their imports lost
    if sys.version_info < (3, 12):
        raise SystemExit("local tests: Python 3.12 reads the graph, as CI does — run `python3 scripts/local_tests.py`")
    import ci_select                                        # here, not above: ci_select imports this module

    def helper(f: str) -> bool:
        return f.startswith("tests/") and not ci_select.TEST_FILE.match(f)
    graph, picked = ci_select.Graph(root), set()
    for p in paths:
        picked |= {t for t in graph._upward({p}, helper) if ci_select.TEST_FILE.match(t) and (root / t).exists()}
    return picked


def concerned(paths: list, tests_dir: "Path | None" = None) -> list:
    """The test files these paths concern: those changed, and those importing a changed source module — a test that
    pins a reference (`references`) also through the test modules it imports, at any depth: a reference renders its
    page through another test's scene (a red CI, 2026-11-25). In this repository (`tests_dir` left out), at least what
    the test files reaching a changed file through the helpers of `tests/` (`graphed`)."""
    picked = set() if tests_dir else graphed(paths)
    tests_dir = tests_dir or ROOT / "tests"
    picked |= {p for p in paths if re.fullmatch(r"tests/test_[^/]+\.py", p) and (ROOT / p).exists()}
    #: A FILE OUTSIDE `src/` IS READ BY NAME, NOT IMPORTED (a red CI, 2026-11-30: a `docs/BRIQUES.md` row failed
    #: `test_briques_registry.py`, which the targeted run never picked): the tests naming its file in a string, and,
    #: for a script, those importing it by its module name
    named = []
    for p in paths:
        if p.startswith(("src/", "tests/")):
            continue
        name = Path(p).name
        named.append(re.compile(rf"""["']{re.escape(name)}["']"""))
        if p.startswith("scripts/") and name.endswith(".py"):
            stem = re.escape(name[:-3])
            named.append(re.compile(rf"^\s*(import {stem}\b|from {stem} import )", re.M))
    if named:
        for f in sorted(tests_dir.glob("test_*.py")):
            text = f.read_text(errors="replace")
            if any(r.search(text) for r in named):
                picked.add(f"tests/{f.name}")
    patterns = []
    for p in paths:
        m = re.fullmatch(r"src/(openinterests/.+)\.py", p)
        if not m:
            continue
        dotted = m.group(1).replace("/", ".").removesuffix(".__init__")
        package, _, name = dotted.rpartition(".")
        patterns.append(re.compile(rf"\b{re.escape(dotted)}\b|from {re.escape(package)} import [^\n]*\b{re.escape(name)}\b"))
    if patterns:
        for f in sorted(tests_dir.glob("test_*.py")):
            text = f.read_text(errors="replace")
            if any(r.search(text) for r in patterns):
                picked.add(f"tests/{f.name}")
        for ref in references(tests_dir):
            f = tests_dir / Path(ref).name
            if ref not in picked and f.exists() and any(
                    r.search(h.read_text(errors="replace")) for h in _helpers(f, tests_dir) for r in patterns):
                picked.add(ref)
    return sorted(picked)


#: A TEST FILE HOLDING BROWSER TESTS: a journey, or a render
BROWSER = re.compile(r"\bmark\.(?:journey|render)\b")


def omitted_browser_tests(files: list, paths: list) -> list:
    """Selected journey and render files omitted by default. Changed test files run whole."""
    return [f for f in files if f not in paths and (ROOT / f).is_file()
            and BROWSER.search((ROOT / f).read_text(errors="replace"))]


def command(files: list, *, journeys: bool, extra: list) -> list:
    marks = "not sdk_contract and not retired" + ("" if journeys else " and not render and not journey")
    return ["nice", "-n", "19", str(UV), "run", "--python", "3.12", "--with", "pytest", "--with", "pyyaml",
            "python", "-m", "pytest", *files, "-q", "-p", "no:cacheprovider", "-m", marks, *extra]


def tree(root: Path = ROOT) -> "str | None":
    """The git tree of the working tree as it stands — tracked changes and new files, ignored ones left out: the tree a
    commit of everything here would carry, the name of its stamp (`scripts/push_guard.py`)."""
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(d) / "index")}
        for args in (["read-tree", "HEAD"], ["add", "-A"]):
            if subprocess.run(["git", "-C", str(root), *args], env=env, capture_output=True).returncode:
                return None
        got = subprocess.run(["git", "-C", str(root), "write-tree"], env=env, capture_output=True, text=True)
        return got.stdout.strip() if got.returncode == 0 else None


def stamp(name: "str | None", stamps: Path = STAMPS) -> None:
    """The tree that passed, named for the push guard."""
    if name:
        stamps.mkdir(parents=True, exist_ok=True)
        (stamps / name).touch()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--journeys", action="store_true")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--repin", action="store_true")
    mode.add_argument("--references", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("extra", nargs="*")
    a = ap.parse_args(argv)
    pins = a.repin or a.references
    try:
        paths = [] if pins else changed(a.base)
    except (OSError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", None) or str(error)
        print(f"local tests: could not read changes against {a.base!r}: {os.fsdecode(detail).strip()}", file=sys.stderr)
        return 2
    files = references() if pins else concerned(paths)
    print(f"local tests: {len(files)} file(s) — {' '.join(files) or 'none concerned'}")
    if not pins and not a.journeys:
        left = omitted_browser_tests(files, paths)
        if left:
            print(f"local tests: browser tests omitted in {len(left)} selected file(s). "
                  "Use `--journeys` to run their journeys and render tests.")
    if a.dry:
        return 0
    before = None if pins or a.extra else tree()

    def run(files: list, env: dict, journeys: bool = a.journeys) -> int:
        return subprocess.run(command(files, journeys=journeys, extra=a.extra), cwd=ROOT, env=env).returncode
    if not pins:
        #: THE TEST FILES THE CHANGE ITSELF CHANGES RUN WHOLE, journeys included (Vincent, 2026-11-29: five CI rounds
        #: on #1568 found in a changed journey what a local run of it would have shown); the others without theirs
        own = [f for f in files if f in paths]
        rest = [f for f in files if f not in own]
        code = run(rest, dict(os.environ)) if rest else 0
        if own and code == 0:
            code = run(own, dict(os.environ), journeys=True)
        #: GREEN ON A WHOLE RUN, AND ON THE TREE IT STARTED FROM: the push guard's stamp
        if code == 0 and before and tree() == before:
            stamp(before)
            print(f"stamped: tree {before[:8]} passed — it may be pushed")
        return code
    code, pages = pinned_pages(run, files, keep=a.repin)
    said = "rewritten" if a.repin else "that differ (every fixture put back)"
    print(f"pinned pages {said}: {len(pages)}" + "".join(f"\n  tests/fixtures/{p}" for p in pages))
    return 1 if a.references and pages else code


def interpreter(argv: list) -> list:
    """This script again, under Python 3.12 — the Mac's `python3` is 3.9, and the graph is read as CI reads it."""
    return [str(UV), "run", "--no-project", "--python", "3.12", "python", str(Path(__file__).resolve()), *argv]


if __name__ == "__main__":
    if sys.version_info < (3, 12) and UV.exists():
        os.execv(str(UV), interpreter(sys.argv[1:]))
    sys.exit(main())
