"""MARKETS' 24-HOUR BASE (Vincent, 2026-10-13; manual trade process mandate, revision 6): the capture closest to
24 hours before, admitted within ±10 minutes — the base of Open interest % and Volume % (`tests/test_markets_columns.py`
for the columns themselves)."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_momentum_ui import SUN_0601


def test_the_open_interests_24_hours_before_come_from_the_nearest_capture(tmp_path):
    from openinterests.research.momentum_breakout import capture
    for t, oi in ((SUN_0601 - 86_400_000 - 300_000, "10"), (SUN_0601 - 86_400_000 + 60_000, "11")):
        capture.append(tmp_path, {"t_ms": t, "ctx": {"ZRO": [oi, "2", "2", "0", "1"]}})
    assert capture.open_interests_at(tmp_path, SUN_0601 - 86_400_000) == {"ZRO": D("11")}
    assert capture.open_interests_at(tmp_path, SUN_0601) == {}                       # none within ten minutes
