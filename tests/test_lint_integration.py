from __future__ import annotations
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"
LINT = REPO / "scripts" / "brief_lint.py"


def _run_lint(brief_path: Path, state_path: Path):
    return subprocess.run(
        [sys.executable, str(LINT), str(brief_path), "--state", str(state_path)],
        capture_output=True, text=True,
    )


def test_vendored_lint_passes_original_brief():
    res = _run_lint(
        FIX / "2026-07-16-1228Z-original-brief.md",
        FIX / "2026-07-16-1228Z-state.json",
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "PASS" in res.stdout
