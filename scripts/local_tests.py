#!/usr/bin/env python3
"""TARGETED TESTS ON THIS MAC, NEVER THE WHOLE SUITE (Vincent, 2026-11-21: « Ne systématise pas les parcours complets sur
mon Mac avant chaque poussée : conserve les tests locaux ciblés, à un processus en priorité basse, et les parcours
complets en CI » ; « Ne reporte pas la consommation sur des suites complètes systématiques sur mon Mac ou sur le VPS »).

    python3 scripts/local_tests.py [--base origin/main] [--journeys] [--repin] [--dry] [-- <extra pytest args>]

The tests a change concerns: the test files it changes, and the test files that import a source module it changes
(`openinterests.a.b.c`, or `from openinterests.a.b import c`); `--journeys` adds their browser journeys (`-m journey`),
otherwise they are left to CI. `--repin` rewrites the pinned references with the reference tests alone
(`OI_UX_GOLDENS=write`), the step before `scripts/name_validation.py`. One process, `nice -n 19`; the whole suite and
every journey run in CI. Exit: pytest's, 0 when nothing is concerned."""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UV = Path.home() / "Library/Python/3.9/bin/uv"
#: THE TESTS THAT READ THE PINNED REFERENCES (`tests/fixtures/**`): what a re-pin rewrites
REFERENCES = ("tests/test_asset_page_references.py", "tests/test_momentum_web_contract.py", "tests/test_parcours_common.py",
              "tests/test_strategies_ideas_references.py", "tests/test_trade_ideas_references.py",
              "tests/test_momentum_ux_contract.py", "tests/test_prepared_entry_ux_references.py",
              "tests/test_four_journeys_references.py", "tests/test_ux_coverage.py", "tests/test_asset_page_common.py")


def changed(base: str) -> list:
    """The paths the branch and the working tree change against `base`, new files included."""
    out = set()
    for args in (["diff", "--name-only", f"{base}...HEAD"], ["diff", "--name-only"], ["diff", "--name-only", "--cached"],
                 ["ls-files", "--others", "--exclude-standard"]):
        got = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
        out |= {p for p in got.stdout.split() if p}
    return sorted(out)


def concerned(paths: list, tests_dir: Path = ROOT / "tests") -> list:
    """The test files these paths concern: those changed, and those importing a changed source module."""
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
    return sorted(picked)


def command(files: list, *, journeys: bool, extra: list) -> list:
    marks = "not sdk_contract" + ("" if journeys else " and not render and not journey")
    return ["nice", "-n", "19", str(UV), "run", "--python", "3.12", "--with", "pytest", "--with", "pyyaml",
            "python", "-m", "pytest", *files, "-q", "-p", "no:cacheprovider", "-m", marks, *extra]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="origin/main")
    ap.add_argument("--journeys", action="store_true")
    ap.add_argument("--repin", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("extra", nargs="*")
    a = ap.parse_args(argv)
    if a.repin:
        files = [f for f in REFERENCES if (ROOT / f).exists()]
        env = dict(os.environ, OI_UX_GOLDENS="write")
    else:
        files, env = concerned(changed(a.base)), dict(os.environ)
    print(f"local tests: {len(files)} file(s) — {' '.join(files) or 'none concerned'}")
    if not files or a.dry:
        return 0
    return subprocess.run(command(files, journeys=a.journeys, extra=a.extra), cwd=ROOT, env=env).returncode


if __name__ == "__main__":
    sys.exit(main())
