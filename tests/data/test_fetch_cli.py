from __future__ import annotations
import json
from pathlib import Path

from openinterests.__main__ import main

FIX = Path(__file__).resolve().parent / "fixtures"
MAP = {"/candles?": "candles_1h.json", "/oi?": "oi_1d.json", "/stats?": "stats_8h.json"}


def _getter(url, headers=None, timeout=25):
    for needle, path in MAP.items():
        if needle in url:
            return json.loads((FIX / path).read_text())
    raise AssertionError(url)


def test_fetch_writes_state(tmp_path):
    out = tmp_path / "state.json"
    rc = main(["fetch", "--asset", "BTC", "--out", str(out), "--now", "1721043200"],
              getter=_getter)
    assert rc == 0
    state = json.loads(out.read_text())
    assert state["ts"].startswith("20")
    assert "structure" in state and "levels" in state
