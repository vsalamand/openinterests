#!/usr/bin/env python3
"""TARGETED TESTS ON THIS MAC, NEVER THE WHOLE SUITE (Vincent, 2026-11-21: « Ne systématise pas les parcours complets sur
mon Mac avant chaque poussée : conserve les tests locaux ciblés, à un processus en priorité basse, et les parcours
complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac ou sur le VPS »).

    python3 scripts/local_tests.py [--base origin/main] [--journeys] [--repin | --references] [--dry] [-- <extra args>]
    python3 scripts/local_tests.py tests/test_a.py tests/test_b.py::test_c [--journeys]     # exactly these, named

The tests a change concerns: the test files it changes, and the test files that import a source module it changes
(`openinterests.a.b.c`, or `from openinterests.a.b import c`); `--journeys` adds their browser journeys (`-m journey`),
otherwise they are left to CI. `--repin` rewrites the pinned references with EVERY reference test (`references`,
`OI_UX_GOLDENS=write`), never only those a change concerns, and lists the pinned pages it rewrote: one re-pin shows
every page that changes — the step before `scripts/name_validation.py`. `--references` runs them all the same way, lists
the pinned pages that differ, then puts every fixture back as it was: THE COMMAND BEFORE ANY VALIDATION QUESTION
(skill `qualite`, « Avant de présenter à Vincent — la liste », `ecrans`; Vincent, 2026-11-25). One process,
`nice -n 19`; the whole suite and every journey run in CI. Exit: pytest's, 0 when nothing is concerned; with
`--references`, 1 when a pinned page differs.

NAMED TESTS ARE RUN ALONE (2026-11-29: named files passed as pytest's extra arguments ran beside the 284 the branch
concerned, 12 minutes on this Mac): a path under `tests/` or a node id given runs exactly those. THE WHOLE OUTPUT IN A
FILE (2026-11-29: a run piped to `tail` kept 2 failures' names of 55, the rest left to a red CI): pytest's output goes
to `~/.cache/openinterests/local-tests/<stamp>.log`, every failure is listed (`-rfE`) and its last line names the log,
so a `tail` of it still says where every name is."""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UV = Path.home() / "Library/Python/3.9/bin/uv"
#: EVERY RUN'S WHOLE OUTPUT, KEPT
LOGS = Path.home() / ".cache" / "openinterests" / "local-tests"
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
    out = set()
    for args in (["diff", "--name-only", f"{base}...HEAD"], ["diff", "--name-only"], ["diff", "--name-only", "--cached"],
                 ["ls-files", "--others", "--exclude-standard"]):
        got = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
        out |= {p for p in got.stdout.split() if p}
    return sorted(out)


def concerned(paths: list, tests_dir: Path = ROOT / "tests") -> list:
    """The test files these paths concern: those changed, and those importing a changed source module — a test that
    pins a reference (`references`) also through the test modules it imports, at any depth: a reference renders its
    page through another test's scene (a red CI, 2026-11-25)."""
    picked = {p for p in paths if re.fullmatch(r"tests/test_[^/]+\.py", p) and (ROOT / p).exists()}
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


def command(files: list, *, journeys: bool, extra: list) -> list:
    marks = "not sdk_contract" + ("" if journeys else " and not render and not journey")
    return ["nice", "-n", "19", str(UV), "run", "--python", "3.12", "--with", "pytest", "--with", "pyyaml",
            "python", "-m", "pytest", *files, "-q", "-rfE", "-p", "no:cacheprovider", "-m", marks, *extra]


def named(extra: list) -> "tuple[list, list]":
    """`(the tests named, pytest's other arguments)`: a path under `tests/` or a node id (`…::…`) is a test named."""
    tests = [x for x in extra if not x.startswith("-") and (x.startswith("tests/") or "::" in x)]
    return tests, [x for x in extra if x not in tests]


def logged(cmd: list, env: dict, logs: Path = LOGS) -> int:
    """pytest run with its whole output in a file of `logs`; then its summary, every failure and error, and last the
    log's path printed — `(exit)`."""
    logs.mkdir(parents=True, exist_ok=True)
    log = logs / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.log"
    with log.open("w") as out:
        code = subprocess.run(cmd, cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT).returncode
    lines = log.read_text(errors="replace").splitlines()
    failed = [x for x in lines if x.startswith(("FAILED ", "ERROR ", "ERROR:"))]
    summary = [x for x in lines if re.search(r"\b(passed|failed|error|no tests ran)\b", x) and " in " in x][-1:]
    print("\n".join(failed + summary))
    print(f"local tests: exit {code}, {len(failed)} failed — the whole output: {log}")
    return code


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
    tests, a.extra = named(a.extra)
    if tests and pins:
        print("local tests: --repin and --references run every reference test, never tests named")
        return 2
    files = tests or (references() if pins else concerned(changed(a.base)))
    print(f"local tests: {len(files)} file(s) — {' '.join(files) or 'none concerned'}")
    if not files or a.dry:
        return 0

    def run(files: list, env: dict) -> int:
        return logged(command(files, journeys=a.journeys, extra=a.extra), env)
    if not pins:
        return run(files, dict(os.environ))
    code, pages = pinned_pages(run, files, keep=a.repin)
    said = "rewritten" if a.repin else "that differ (every fixture put back)"
    print(f"pinned pages {said}: {len(pages)}" + "".join(f"\n  tests/fixtures/{p}" for p in pages))
    return 1 if a.references and pages else code


if __name__ == "__main__":
    sys.exit(main())
