"""EVERY BROWSER TEST NAMED, FOR THE NIGHTLY LANE (Vincent, 2026-11-15: « J'autorise […] la voie nocturne des 428 tests
navigateur […] Aucun échec ne doit être masqué par une exclusion large »): a test is marked `browser` when its module or
one of its fixtures drives Playwright — the shared `browser` fixture or a Chromium launched by the test itself —, so the
nightly lane selects them all (`-m browser`) without a list to keep."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _selected(*args) -> set:
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *args],
                         cwd=ROOT, capture_output=True, text=True).stdout
    return {l.strip() for l in out.splitlines() if "::" in l}


def test_the_shared_fixture_a_self_launched_chromium_and_a_unit_test_are_told_apart():
    files = ["tests/test_ui_corrections_2026_11_15.py", "tests/test_price_live_ticks.py"]
    got = _selected(*files, "-m", "browser")
    assert "tests/test_ui_corrections_2026_11_15.py::test_a_phone_s_chart_legend_keeps_the_close_and_its_change" in got
    assert "tests/test_price_live_ticks.py::test_a_pointer_resting_on_an_asset_s_row_reads_its_page_ahead_once" in got
    #: a unit test of the same module, which opens no browser: never among them
    assert "tests/test_ui_corrections_2026_11_15.py::test_the_header_says_once_its_market_data_are_mainnet_s_on_testnet" not in got
    assert "tests/test_price_live_ticks.py::test_the_minute_s_render_yields_the_processor_the_trader_s_priority_unchanged" not in got


def test_a_render_test_launching_through_another_module_s_helper_is_one():
    """The audit of 2026-11-15 (every Chromium launch watched outside the mark): the one it found."""
    got = _selected("tests/test_min_rr_at_entry.py", "-m", "browser")
    assert "tests/test_min_rr_at_entry.py::test_the_page_shows_it_and_approve_is_off" in got
