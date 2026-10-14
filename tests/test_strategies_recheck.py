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


def test_the_strength_s_gaps_to_btc_and_eth_are_recorded_beside_its_verdict_which_does_not_change(root):
    """Vincent, 2026-10-14: the Conditions show the 7-day performance gaps to BTC and ETH in points; read from what
    the evaluator computes, written beside the verdict at issue and at each close — the verdict itself unchanged."""
    from decimal import Decimal as D
    from openinterests.research.strategies import evaluate as ev
    copy_of_momentum(root)
    run(root)
    [r] = engine.recommendations(root)
    [v] = [x for x in r["verdicts"] if x["element"] == "daily.relative_strength_7d"]
    #: the names the verdict says it beats are exactly those whose gap is above zero
    assert set(v["gaps"]) == {"BTC", "ETH"} and set(v["value"].split(" · ")) == {n for n, g in v["gaps"].items() if D(g) > 0}
    [n] = [x for x in _now(root)["recs"][r["id"]] if x["element"] == "daily.relative_strength_7d"]
    assert set(n["gaps"]) == {"BTC", "ETH"} and n["state"] == "pass"
    #: the gap is the 7-day change's difference in points, mine − theirs
    rd = ev.Reading(coin="X", signal_candle_ms=0, at_ms=0, daily="no", comparators={"BTC": (D("0.01"), D("0.05"))})
    assert ev.relative_gaps(rd, {"element": "daily.relative_strength_7d"}) is None      # no Daily candles: none
