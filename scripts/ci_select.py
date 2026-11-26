#!/usr/bin/env python3
"""THE TESTS A PULL REQUEST PAYS FOR, IN CI AS ON THE MAC (Vincent, 2026-11-26: « optimiser la CI pour optimiser les
minutes et rester dans le quota » ; « que ce soit contrôlé automatiquement tout ça pour pas que ça se perde avec le
temps »). November 2026 billed 18 336 Actions minutes for 3 000 included: every PR paid the whole suite and every
journey, about 40 minutes, a one-line change as much as a rewrite. A PR now pays the tests its change concerns; the
whole suite and every journey run each night on main (browser-nightly.yml) and before any Mainnet installation.

    python3 scripts/ci_select.py --base <sha>            the test files, one line, space-separated — or ALL
    python3 scripts/ci_select.py --base <sha> --journeys the same, for the journeys job (pages touched, else NONE)

WHAT IS SELECTED — `local_tests.concerned` (the test files changed, those importing a changed source module, a
reference through the test modules it imports), plus:
- a changed file outside `src/` (a script, a unit, a page asset, a test helper) concerns every test that names it —
  its path or, for a Python file, its stem (`state_backup`): tests load scripts by path;
- a changed pinned reference (`tests/fixtures/`) concerns every reference test (`local_tests.references`);
- THE CAPITAL CORE, on every PR whatever it touches: the CI's own shape (`test_ci_*`), the execution key never the
  master key, Mainnet's explicit consent, the opening GO (`CORE`). The SDK form contract runs on every PR in its own
  step of tests.yml.
ALL — the whole suite — when the change touches what rules every test (conftest, pyproject, the workflows, this
selection itself). Python 3.9 (the Mac) and 3.12 (CI)."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import local_tests  # noqa: E402

#: WHAT RULES EVERY TEST: a change here pays the whole suite
EVERY = re.compile(r"^(tests/conftest\.py|pyproject\.toml|\.github/workflows/|scripts/ci_select\.py|scripts/local_tests\.py"
                   r"|deploy/probe-requirements\.txt)")
DOCS = re.compile(r"^(docs/|memory/|[^/]+\.md$)")
#: THE CAPITAL CORE, ON EVERY PR — the guarantees no selection may forget
CORE = ("tests/test_ci_budget.py", "tests/test_ci_gating.py", "tests/test_ci_heavy_lane.py", "tests/test_ci_runners.py",
        "tests/test_ci_triggers.py", "tests/test_identity_check.py", "tests/test_hl_transport.py",
        "tests/test_mainnet_go.py", "tests/test_mainnet_go_relay.py", "tests/test_mainnet_go_restart.py",
        "tests/test_l4_canary_porte.py")
#: ORDERS, ACCOUNTS, EXECUTION: a change here pays every test that imports the package, not only the changed module
#: (Codex framing review, 2026-11-26: a conservative net where the guarantees are orders, authorisation, isolation)
GUARDED = re.compile(r"^src/openinterests/(orders|account|execution)/")
GUARDED_IMPORT = re.compile(r"openinterests\.(orders|account|execution)\b|from openinterests import [^\n]*\b(orders|account|execution)\b")
#: A JOURNEY TEST: marked `journey` (pytest's marker, set in the file)
JOURNEY = re.compile(r"\bjourney\b")


def changed(base: str) -> list:
    got = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", f"{base}...HEAD"], capture_output=True,
                         text=True)
    if got.returncode != 0:
        raise SystemExit(f"ci_select: cannot diff against {base}: {got.stderr.strip()}")
    return sorted(p for p in got.stdout.split() if p)


def named_by(paths: list, tests_dir: Path) -> set:
    """The test files that name a changed file outside src/ — its path, or a Python file's stem."""
    needles = []
    for p in paths:
        if p.startswith(("src/", "tests/test_", "tests/fixtures/")) or DOCS.match(p):
            continue
        needles.append(p)
        if p.endswith(".py"):
            needles.append(Path(p).stem)
    if not needles:
        return set()
    out = set()
    for f in sorted(tests_dir.glob("test_*.py")):
        text = f.read_text(errors="replace")
        if any(n in text for n in needles):
            out.add(f"tests/{f.name}")
    return out


def through_helpers(paths: list, tests_dir: Path) -> set:
    """EVERY TEST REACHING A CHANGED MODULE THROUGH THE TEST MODULES IT IMPORTS, at any depth — in CI for every test, not
    only the references as on the Mac (Codex framing review, 2026-11-26: a journey reaching orders/relay.py through a
    shared scene was missed; locally the targeted run stays small, tests/test_local_tests.py)."""
    patterns = []
    for p in paths:
        m = re.fullmatch(r"src/(openinterests/.+)\.py", p)
        if m:
            dotted = m.group(1).replace("/", ".").removesuffix(".__init__")
            package, _, name = dotted.rpartition(".")
            patterns.append(re.compile(rf"\b{re.escape(dotted)}\b|from {re.escape(package)} import [^\n]*\b{re.escape(name)}\b"))
    if not patterns:
        return set()
    out = set()
    for f in sorted(tests_dir.glob("test_*.py")):
        if any(r.search(h.read_text(errors="replace")) for h in local_tests._helpers(f, tests_dir) for r in patterns):
            out.add(f"tests/{f.name}")
    return out


def select(paths: list, tests_dir: Path = ROOT / "tests") -> "list | str":
    """`ALL`, or the sorted test files these paths concern, the capital core always among them."""
    if any(EVERY.match(p) for p in paths):
        return "ALL"
    picked = set(local_tests.concerned(paths, tests_dir)) | named_by(paths, tests_dir) | through_helpers(paths, tests_dir)
    if any(p.startswith("tests/fixtures/") for p in paths):
        picked |= set(local_tests.references(tests_dir))
    if any(GUARDED.match(p) for p in paths):
        for f in sorted(tests_dir.glob("test_*.py")):
            if GUARDED_IMPORT.search(f.read_text(errors="replace")):
                picked.add(f"tests/{f.name}")
    picked |= {c for c in CORE if (tests_dir.parent / c).exists()}
    return sorted(picked)


def journeys(paths: list, tests_dir: Path = ROOT / "tests") -> "list | str":
    """What the journeys job runs: ALL as above; else the selected files that hold a journey — a changed journey test
    included, whatever else changed (Codex framing review, 2026-11-26); NONE when the selection holds none."""
    got = select(paths, tests_dir)
    if got == "ALL":
        return "ALL"
    return [f for f in got if f not in CORE
            and JOURNEY.search((tests_dir.parent / f).read_text(errors="replace"))] or "NONE"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--journeys", action="store_true")
    a = ap.parse_args(argv)
    paths = changed(a.base)
    got = journeys(paths) if a.journeys else select(paths)
    print(got if isinstance(got, str) else " ".join(got))
    return 0


if __name__ == "__main__":
    sys.exit(main())
