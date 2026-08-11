"""Chantier A's end criterion: the build goes RED on a simulated regression.

The other tests drive the invariant on hand-made rows. This one drives the
whole path the product actually runs — cards emitted, resolved against
candles by the real resolver, aggregated by the real cohort report — and
then simulates the exact regression that killed T1: a field the producer
sets, absent from the aggregate. If this file goes green after such a
regression, chantier A did not ship.
"""
import json

import pytest

from openinterests.cards import journal as journal_mod
from openinterests.cards.resolver import resolve_card
from openinterests.cards.schema import SetupCard
from openinterests.research import golden, strata

T0 = 1785542400          # 2026-08-01T00:00:00Z
HOUR = 3600
SOURCE = {"brief_id": "e2e", "brief_hash": "0" * 64,
          "lexicon_version": "v0.6", "model_id": "e2e"}


def _iso(epoch):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(epoch, timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def _card(i, grade):
    """A card carrying a `grade` in its context — the same annotation
    `detect_sweep_reclaim` sets and `veto22` used to drop."""
    return json.loads(SetupCard(
        card_id=f"e2e-{i}", created_at=_iso(T0), source=SOURCE, asset="BTC",
        timeframe="swing", direction="long",
        entry_zone={"min": 100000.0, "max": 100500.0}, invalidation=99500.0,
        targets=[102500.0], horizon_expiry=_iso(T0 + 72 * HOUR),
        confidence="mod", context={"grade": grade, "regime": "ranging"},
    ).model_dump_json())


#: The two populations, moving in opposite directions — the T1 shape.
WIN = [{"t": T0, "o": 100200, "h": 100600, "l": 100200, "c": 100500},
       {"t": T0 + HOUR, "o": 100500, "h": 102600, "l": 101000, "c": 102500}]
LOSS = [{"t": T0, "o": 100200, "h": 100600, "l": 100200, "c": 100400},
        {"t": T0 + HOUR, "o": 100400, "h": 100300, "l": 99400, "c": 99500}]


def _pipeline(tmp_path):
    """cards -> resolution -> the rows an aggregate is computed from."""
    path = tmp_path / "cards.jsonl"
    rows = []
    for i in range(20):
        grade = "B" if i < 8 else "C"
        card = _card(i, grade)
        journal_mod.emit_raw(card, _iso(T0), path=path)
        events = resolve_card(card, WIN if grade == "B" else LOSS,
                              T0 + 72 * HOUR)
        for ev in events:
            journal_mod.append_event(ev, path=path)
    state = journal_mod.cards_state(journal_mod.load_events(path))
    for st in state.values():
        rows.append({"grade": (st["card"].get("context") or {}).get("grade"),
                     "regime": (st["card"].get("context") or {}).get("regime"),
                     "status": st["status"], "r": st["r"]})
    return rows


def test_the_pipeline_produces_the_two_populations(tmp_path):
    """Guard the guard: if the fixture stopped producing a split, every
    assertion below would pass vacuously."""
    rows = _pipeline(tmp_path)
    assert len(rows) == 20
    b = [r["r"] for r in rows if r["grade"] == "B"]
    c = [r["r"] for r in rows if r["grade"] == "C"]
    assert len(b) == 8 and len(c) == 12
    assert all(x == 2.0 for x in b), b
    assert all(x == -1.0 for x in c), c


def test_a_pooled_aggregate_fails_the_build(tmp_path):
    """THE END CRITERION. The aggregate reports the population size and
    the mean and never mentions `grade` — the R-01 shape exactly. It must
    raise, not warn."""
    rows = _pipeline(tmp_path)
    pooled = {"status": strata.breakdown(rows, "status"),
              "regime": strata.breakdown(rows, "regime")}
    with pytest.raises(strata.StratificationError, match="grade"):
        strata.assert_stratified(rows, pooled, what="cohort aggregate")


def test_the_stratified_aggregate_passes(tmp_path):
    rows = _pipeline(tmp_path)
    honest = {axis: strata.breakdown(rows, axis)
              for axis in strata.categorical_axes(rows)}
    assert strata.check(rows, honest) == []


def test_dropping_rows_from_the_aggregate_fails_the_build(tmp_path):
    """The second half of the invariant: the axis is present, the counts
    do not reconcile. Twelve losers quietly excluded is how an aggregate
    turns -0.2R into +2.0R without anyone editing a number."""
    rows = _pipeline(tmp_path)
    winners_only = {"grade": {"B": 8}}
    violations = strata.check(rows, winners_only, axes=["grade"])
    assert any("'C'" in v and "missing" in v for v in violations), violations
    assert any("sum to 8" in v and "12 row(s) dropped" in v
               for v in violations), violations


def test_the_golden_deck_runs_in_the_same_suite():
    """P1 and chantier A ship together on purpose: the invariant proves an
    aggregate accounts for its rows, the deck proves the rows themselves
    were produced by an instrument that still works. Either alone leaves
    the other's failure mode open."""
    assert golden.replay() == []
