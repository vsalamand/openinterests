from __future__ import annotations
import json
from pathlib import Path

import pytest

from openinterests.pointers import (
    resolve_pointer, tolerance, matches, num_key, prose_number_tokens, display_value,
)

FIX = Path(__file__).resolve().parent / "fixtures"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))


def test_resolve_nested_and_array():
    assert resolve_pointer(STATE, "structure.vp_week.poc") == 64100
    assert resolve_pointer(STATE, "structure.last_4h_closes.0") == 64200
    assert resolve_pointer(STATE, "structure.last_4h_closes.2") == 64121


def test_resolve_missing_raises():
    with pytest.raises((KeyError, IndexError, ValueError)):
        resolve_pointer(STATE, "structure.nope")


def test_resolve_overshoot_scalar_raises_keyerror():
    with pytest.raises((KeyError, IndexError, ValueError)):
        resolve_pointer(STATE, "structure.vp_week.poc.extra")


def test_tolerance_precision():
    assert tolerance("64,100") == 50.0        # trailing-zero hundreds -> half unit
    assert tolerance("0.0044") == pytest.approx(0.00005)
    assert tolerance("2.0") == pytest.approx(0.05)
    assert tolerance("27.5k") == 50.0


def test_matches_abs_and_tolerance():
    assert matches("27.5k", 27500, 27519) is True       # within half unit (50)
    assert matches("3.1", 3.1, -3.1) is True             # abs values
    assert matches("−0.07", 0.07, -0.072) is True        # unicode minus + tolerance
    assert matches("64,100", 64100, 64500) is False


def test_num_key_normalizes():
    assert num_key("64,100") == "64100"
    assert num_key("−1.1k") == "1.1k"
    assert num_key("+1,000") == "1000"
    assert num_key("±2.0%") == "2.0"


def test_display_value_parses_magnitude():
    assert display_value("64,100") == 64100.0
    assert display_value("27.5k") == 27500.0
    assert display_value("−1.1k") == 1100.0
    assert display_value("0.07") == 0.07


def test_prose_number_tokens_skips_times_and_durations():
    toks = prose_number_tokens("Funding 0.0044% per 8h at 12:30 UTC, OI down 3.1% in 24h; 64,100 POC.")
    keys = {num_key(t) for t in toks}
    assert "0.0044" in keys
    assert "3.1" in keys
    assert "64100" in keys
    assert "8" not in keys and "12" not in keys and "24" not in keys
