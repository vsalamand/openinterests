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


def test_out_of_lexicon_acronym_warns_but_never_blocks(tmp_path):
    """2026-08-10, Vincent, after four consecutive generations (2 assets
    × 2 runs) died on «CPI» at ~$1 each: an unknown acronym is a FLAG
    for human review, never a gate failure. The blacklist (BAN register)
    stays the hard gate."""
    read = load_read(FIX / "2026-07-16-1228Z-read.json")
    brief = render_long_form(read)
    tampered = brief.replace(
        "The bear case:", "The bear case: the CPI print lands Tuesday;", 1)
    out = tmp_path / "cpi.md"
    out.write_text(tampered, encoding="utf-8")
    res = _run_lint(out, FIX / "2026-07-16-1228Z-state.json")
    assert res.returncode == 0, res.stdout + res.stderr      # publishes
    assert "WARN" in res.stdout and "CPI" in res.stdout      # but flagged
    # The WARN prefix is not the violation prefix — the gate's parser
    # (copywriter.run_lint collects "- " lines) can never pick it up.
    assert not any(ln.strip().startswith("- ") and "CPI" in ln
                   for ln in res.stdout.splitlines())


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


# --- B-01: an option cannot price an event it does not live to see -------
def _lint_with(tmp_path, body: str, state: dict):
    import importlib.util
    import json as _json
    spec = importlib.util.spec_from_file_location(
        "brief_lint", REPO / "scripts" / "brief_lint.py")
    bl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bl)
    md = tmp_path / "b.md"
    md.write_text(body, encoding="utf-8")
    errs, _warns, _ = bl.lint(str(md), _json.dumps(state))
    return [e for e in errs if e.startswith("[iv-expiry]")]


_IV_SENTENCE = ("Front implied volatility at 23.3% sits below the 30-day, "
                "so the payrolls report is not priced as a high-volatility "
                "event yet.\n")


def test_iv_claim_about_an_event_after_the_front_expiry_is_blocked(tmp_path):
    """Four rounds running: the brief argued the payrolls print was "not
    priced" from an option that settled 28 hours BEFORE it. Not a matter of
    degree — the instrument is dead by then."""
    state = {"options": {"front_expiry_date": "2026-08-06"},
             "macro": {"next_event_ts": 1786105800}}   # 2026-08-07 12:30 UTC
    assert _lint_with(tmp_path, _IV_SENTENCE, state)


def test_the_same_claim_passes_when_the_expiry_outlives_the_event(tmp_path):
    state = {"options": {"front_expiry_date": "2026-08-08"},
             "macro": {"next_event_ts": 1786105800}}
    assert not _lint_with(tmp_path, _IV_SENTENCE, state)


def test_an_iv_sentence_with_no_event_claim_is_left_alone(tmp_path):
    state = {"options": {"front_expiry_date": "2026-08-06"},
             "macro": {"next_event_ts": 1786105800}}
    assert not _lint_with(
        tmp_path, "Front implied volatility at 23.3% is near its 30-day.\n",
        state)
