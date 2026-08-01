from __future__ import annotations
import subprocess
import sys
from pathlib import Path

from openinterests.read import load_read
from openinterests.renderers.long_form import render_long_form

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


def test_rendered_golden_brief_passes_lint(tmp_path):
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    brief = render_long_form(read)
    out = tmp_path / "rendered.md"
    out.write_text(brief, encoding="utf-8")
    res = _run_lint(out, FIX / "2026-07-16-1228Z-state.json")
    assert res.returncode == 0, res.stdout + res.stderr
    assert "PASS" in res.stdout


def test_banned_term_inside_collapsed_bias_check_is_caught(tmp_path):
    # The scanned region now extends past the bias-check <details> body (it ends
    # at the sentinel), so a banned term hidden inside it must still be caught.
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    brief = render_long_form(read)
    assert "<!-- FULL-DATA-TABLE -->" in brief
    tampered = brief.replace("The bear case:", "The bear case: tradeable setup;", 1)
    out = tmp_path / "tampered.md"
    out.write_text(tampered, encoding="utf-8")
    res = _run_lint(out, FIX / "2026-07-16-1228Z-state.json")
    assert res.returncode == 1
    assert "tradeable" in res.stdout


def test_number_after_sentinel_is_excluded_from_reconciliation(tmp_path):
    # A number living only in the raw-data-table region (after the sentinel) is
    # not reconciled against state — the brief still passes.
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    brief = render_long_form(read)
    injected = brief.replace(
        "<!-- FULL-DATA-TABLE -->",
        "<!-- FULL-DATA-TABLE -->\n| Bogus | $918,273 | not-in-state |",
        1,
    )
    out = tmp_path / "injected.md"
    out.write_text(injected, encoding="utf-8")
    res = _run_lint(out, FIX / "2026-07-16-1228Z-state.json")
    assert res.returncode == 0, res.stdout + res.stderr


def test_track_record_line_is_lint_exempt(tmp_path):
    # The scorecard's numbers are journal outcomes (W/L, ±R), not state
    # facts — the state-diff check must skip the line entirely.
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    brief = render_long_form(
        read, track_record="Track record (last cards): target hit +1.20R · "
                           "invalidated -1.00R. Overall 2W/1L, avg +0.47R. 3 live.")
    out = tmp_path / "with-track-record.md"
    out.write_text(brief, encoding="utf-8")
    res = _run_lint(out, FIX / "2026-07-16-1228Z-state.json")
    assert res.returncode == 0, res.stdout + res.stderr
