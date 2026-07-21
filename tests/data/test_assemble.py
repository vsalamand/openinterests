from __future__ import annotations
import json
from pathlib import Path

from openinterests.data.assemble import assemble_state
from openinterests.data.http import HttpError

FIX = Path(__file__).resolve().parent / "fixtures"


def _dispatch(mapping, fail=()):
    def getter(url, headers=None, timeout=25):
        for needle, path in mapping.items():
            if needle in url:
                if needle in fail:
                    raise HttpError(f"boom {needle}")
                return json.loads((FIX / path).read_text())
        raise AssertionError(f"unexpected url {url}")
    return getter


MAP = {"/candles?": "candles_1h.json", "/oi?": "oi_1d.json", "/stats?": "stats_8h.json"}


def test_assemble_produces_core_blocks_and_ts():
    st = assemble_state(now_ts=1721043200, getter=_dispatch(MAP))
    assert st["ts"].startswith("20")
    for block in ("structure", "perps", "spot", "levels", "derived", "referentiels"):
        assert block in st
    assert st["structure"]["spot_usd"]  # non-empty
    assert "_gaps" not in st or st["_gaps"] == []


def test_honest_gap_when_a_source_fails():
    # stats fails -> perps liq/funding gap recorded, no crash, other blocks present
    st = assemble_state(now_ts=1721043200, getter=_dispatch(MAP, fail=("/stats?",)))
    assert "structure" in st
    assert "spot" in st and "levels" in st   # independent blocks survive the stats failure
    assert "perps" not in st                  # only the stats-dependent block is dropped
    assert st.get("_gaps"), "a failing source must record a gap"
    assert any("stats" in g or "perps" in g for g in st["_gaps"])
