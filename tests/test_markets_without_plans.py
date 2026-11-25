"""MARKETS ON A ROOT THAT HAS NEVER HELD A PLAN (Mainnet's first install, 2026-11-25): the minute's render wrote Markets,
Search, the style and the script only when a Momentum plan fiche existed — a fresh root has none, so
https://app.openinterests.trade/markets/ answered 401 (the dashboard's refusal of a file not in its public list) and
/oi.js 404, the four names otherwise served. The common pages are everybody's and depend on no plan."""
from __future__ import annotations

from openinterests.app import pages as mpages

NOW_MS = 1_795_600_000_000


def test_the_minute_s_render_writes_markets_on_a_root_without_any_plan(tmp_path, monkeypatch):
    from scripts.machine import paper
    root = tmp_path / "momentum-breakout"
    root.mkdir()
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(root))
    live = paper.momentum_live([], now_ms=NOW_MS)
    assert live is not None and live["fiches"] == [] and live["root"] == root
    files = mpages.render_live(live["root"], live["fiches"], rendered_ms=NOW_MS, marks=live["marks"])
    #: the common pages this render writes (Ideas and Library: the strategies' render, run by the same branch)
    for common in mpages.COMMON_FILES:
        if not common.startswith("watchlist/"):
            assert common in files, common


def test_without_a_momentum_root_nothing_live_is_rendered(tmp_path, monkeypatch):
    """The pilot's own pages never depend on Momentum: no root, no live render (as before)."""
    from scripts.machine import paper
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(tmp_path / "absent"))
    assert paper.momentum_live([], now_ms=NOW_MS) is None
