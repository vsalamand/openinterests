"""THE RULES OF EVERY LIVE RECOMMENDATION, READ AGAIN AT EACH CLOSE (Vincent, 2026-10-13, the trade page's
Checklist): the engine judges the version's criteria again on the close's reads — or one bounded read of a market
the close did not read — and writes `recommendations/now.json`; the page shows the conditions among them, the
events never. Nothing here changes a recommendation."""
from __future__ import annotations

import json

from openinterests.research.strategies import engine, store
from tests.test_strategies_engine import H4, NOW, T, copy_of_momentum, root, run  # noqa: F401


def _now(root):
    return json.loads((root / engine.DIR / engine.NOW_FILE).read_text())


def test_a_live_recommendation_s_rules_are_judged_again_at_the_close(root):
    copy_of_momentum(root)
    run(root)
    [r] = engine.recommendations(root)
    before = (root / engine.DIR / f"{r['id']}.json").read_text()
    got = _now(root)
    assert got["close_ms"] == NOW // H4 * H4
    rows = got["recs"][r["id"]]
    assert rows[0]["element"] == "universe" and {x["element"] for x in rows} >= {"daily.rsi", "ctx.oi_vs_72h"}
    assert all(x["state"] in ("pass", "fail", "undecidable") for x in rows)
    run(root, NOW + H4)
    assert _now(root)["close_ms"] == NOW // H4 * H4 + H4
    assert (root / engine.DIR / f"{r['id']}.json").read_text() == before          # the record untouched


def test_a_market_the_close_did_not_read_is_read_once_for_its_rules(root):
    copy_of_momentum(root)
    run(root)
    [r] = engine.recommendations(root)
    store.deactivate(root, "copy", now=T)                                          # no strategy reads AVAX now
    run(root, NOW + H4)
    assert r["id"] in _now(root)["recs"]
