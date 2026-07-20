import json
from pathlib import Path

from openinterests.pointer_index import flatten_state
from openinterests.pointers import resolve_pointer

FIX = Path(__file__).resolve().parent / "fixtures"
STATE = json.loads((FIX / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8"))


def test_flatten_known_paths():
    idx = flatten_state(STATE)
    assert idx["structure.vp_week.poc"] == 64100
    assert idx["structure.last_4h_closes.0"] == 64200
    assert idx["levels.bull_trigger_usd"] == 65450


def test_every_flattened_path_resolves():
    idx = flatten_state(STATE)
    assert idx  # non-empty
    for path in idx:
        resolve_pointer(STATE, path)  # must not raise
