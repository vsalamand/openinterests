"""AN ASSET PAGE'S SERVER TIME BY PHASE, ON DEMAND (Vincent, 2026-11-15: « Poursuis uniquement le diagnostic ciblé du temps
serveur restant : lectures et décompression, appels Testnet, rendu et attente du verrou »): the profiler overstated a
phase (per_market) by about three times; wall times now, for a request asked `timing=1` only — the page the same."""
from __future__ import annotations

from openinterests.research.momentum_breakout import web_decide
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

PHASES = {"capture", "bases", "facts_file", "table", "closed", "ideas", "orders", "state", "candles", "render"}


def test_the_phases_are_timed_only_when_asked_and_the_page_is_the_same(tmp_path, sdk_types):
    s = scene(tmp_path)
    with web_decide.laps() as got:                               # the minute's first page: every phase run
        timed = s.desk.asset_page("avax", "0")
    assert timed == s.desk.asset_page("avax", "0")
    assert PHASES <= set(got) and all(v >= 0 for v in got.values())
    with web_decide.laps() as again:
        pass
    assert again == {}
    assert web_decide._LAPS.get() is None                        # nothing kept once the request is done
