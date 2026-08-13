"""Stage 1 v0 — the anomaly harvest (docs/INTRADAY-CYCLE.md).

The tests that matter are the ones asserting the harvest REFUSES: that it
does not manufacture an anomaly from three trades, that it does not
capture the same anomaly twice under two ids, and that a capture date is
never invented. A harvester that always finds something is a generator of
ideas, not a reader of them.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

import harvest as hv  # noqa: E402
import r_attribution as ra  # noqa: E402


def _row(arm, r, *, family="t3", frontier=False, unjudgeable=None,
         ruleset="intraday-2.4", day="2026-08-12"):
    return {"arm": arm, "family": family, "asset": "BTC", "ruleset": ruleset,
            "day": day, "r": r, "sel_score": 3, "sel_frontier": frontier,
            "unjudgeable": unjudgeable}


def test_a_profitable_frontier_band_is_captured():
    """A1: the threshold refused setups that paid — the most direct
    explanation of a starved funnel, and the cheapest to act on."""
    rows = [_row("raw", 1.0, frontier=True) for _ in range(6)]
    found = hv.frontier_paid(rows)
    assert len(found) == 1
    assert found[0]["kind"] == "frontier_paid"
    assert found[0]["n"] == 6


def test_a_losing_frontier_band_is_not_an_anomaly():
    rows = [_row("raw", -1.0, frontier=True) for _ in range(6)]
    assert hv.frontier_paid(rows) == []


def test_three_trades_do_not_make_an_anomaly():
    """The floor is what stops this from being a story generator."""
    rows = [_row("raw", 2.0, frontier=True) for _ in range(3)]
    assert hv.frontier_paid(rows) == []


def test_the_floor_beating_the_detector_is_captured():
    """A2: the finding nobody wants and everybody should look for."""
    rows = ([_row("null", 0.5) for _ in range(6)]
            + [_row("raw", -0.5) for _ in range(6)])
    found = hv.null_beats_raw(ra.analyse(rows), "intraday-2.4")
    assert len(found) == 1
    assert "anti-prédictive" in found[0]["observation"]


def test_a_detector_beating_the_floor_is_not_an_anomaly():
    rows = ([_row("null", -0.5) for _ in range(6)]
            + [_row("raw", 0.5) for _ in range(6)])
    assert hv.null_beats_raw(ra.analyse(rows), "intraday-2.4") == []


def test_selection_that_subtracts_r_is_captured():
    rows = ([_row("raw", 0.5) for _ in range(6)]
            + [_row("selected", -0.5) for _ in range(6)])
    found = hv.selection_negative(ra.analyse(rows), "intraday-2.4")
    assert len(found) == 1
    assert found[0]["mean_r"] < 0


def test_an_axis_that_is_mostly_unjudgeable_is_a_data_gap():
    """A4: an axis returning None most of the time does not express
    disagreement, it caps every score it touches."""
    rows = ([_row("raw", 0.0, unjudgeable=["volume"]) for _ in range(6)]
            + [_row("raw", 0.0, unjudgeable=[]) for _ in range(2)])
    found = hv.unjudgeable_axes(rows)
    assert [f["scope"] for f in found] == ["volume"]


def test_an_occasionally_unjudgeable_axis_is_not_a_gap():
    rows = ([_row("raw", 0.0, unjudgeable=["volume"]) for _ in range(2)]
            + [_row("raw", 0.0, unjudgeable=[]) for _ in range(8)])
    assert hv.unjudgeable_axes(rows) == []


def test_the_same_anomaly_gets_the_same_id_across_runs():
    """One entry per source anomaly is enforced by identity, not memory:
    five ideas from one anomaly are one bet wearing five hats, and the
    shared denominator cannot see the difference."""
    assert (hv._anomaly_id("frontier_paid", "t3")
            == hv._anomaly_id("frontier_paid", "t3"))
    assert (hv._anomaly_id("frontier_paid", "t3")
            != hv._anomaly_id("frontier_paid", "t4"))


def test_an_already_captured_anomaly_is_not_written_twice(tmp_path):
    pool = tmp_path / "idea_pool.jsonl"
    item = {"id": "abc123", "kind": "frontier_paid", "scope": "t3",
            "observation": "x", "n": 6, "mean_r": 1.0}
    pool.write_text(json.dumps(hv.entry(item, "2026-08-12")) + "\n",
                    encoding="utf-8")
    assert hv.to_write([item], pool) == []
    other = {**item, "id": "def456"}
    assert hv.to_write([item, other], pool) == [other]


def test_the_capture_date_is_supplied_not_read_from_a_clock():
    """The temporal lock is the one guard that survives the
    simplification, so it must not drift to whichever day somebody
    re-ran the harvest."""
    row = hv.entry({"id": "x", "kind": "k", "scope": "s", "observation": "o",
                    "n": 5, "mean_r": 0.1}, "2026-08-12")
    assert row["captured"] == "2026-08-12"
    assert row["measured_after"] == "2026-08-12"
    assert row["status"] == "captée"


def test_an_empty_harvest_says_the_journal_is_small_not_healthy(tmp_path):
    text = hv.render([], tmp_path / "pool.jsonl")
    assert "trop petit" in text


def test_harvest_end_to_end_on_a_journal(tmp_path):
    journal = tmp_path / "filtered_cards.jsonl"
    lines = []
    for i in range(6):
        cid = f"c{i}"
        lines.append(json.dumps({
            "event": "emitted",
            "card": {"card_id": cid, "asset": "BTC",
                     "ruleset": "intraday-2.4",
                     "context": {"arm": "raw", "family": "t3",
                                 "sel_frontier": True, "sel_score": 3,
                                 "sel_unjudgeable": ["volume"]}}}))
        lines.append(json.dumps({"event": "resolved", "card_id": cid,
                                 "ts": "2026-08-12T13:00:00Z", "r": 1.0}))
    journal.write_text("\n".join(lines), encoding="utf-8")
    found = hv.harvest(journal)
    kinds = {f["kind"] for f in found}
    assert "frontier_paid" in kinds
    assert "unjudgeable_axis" in kinds
    # Every anomaly carries a stable id, which is what the pool dedupes on.
    assert all(f.get("id") for f in found)


def test_the_journal_harvest_clocks_its_own_capture_date(tmp_path,
                                                         monkeypatch, capsys):
    """The production defect (probe, 2026-08-13): `--write` demanded a
    capture date, a cron has no human to supply one, so stage 1 fired
    every morning, printed its harvest and wrote nothing.

    This source is LIVE — it mines our own journal at the instant it runs
    — so the clock is the true capture date. The lock stays where it
    protects something: the pasted path in harvest_x.py.
    """
    import sys as _sys
    journal = tmp_path / "j.jsonl"
    journal.write_text("", encoding="utf-8")
    pool = tmp_path / "pool.jsonl"
    monkeypatch.setattr(_sys, "argv",
                        ["harvest.py", "--journal", str(journal),
                         "--pool", str(pool), "--write"])
    assert hv.main() == 0
    assert "horodatée" in capsys.readouterr().out
