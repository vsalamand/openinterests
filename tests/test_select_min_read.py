"""The pre-registered threshold read (docs/RESEARCH-INTEGRITY.md, A′).

The tests that matter here are the ones asserting the protocol REFUSES:
a read that always produces a threshold is not a measurement, it is a
generator of thresholds. The gate, the floors and the frontier N are what
make the answer capable of being "no".
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

import select_min_read as smr  # noqa: E402


def _rows(spec):
    """spec: {score: [r, ...]} -> the row shape `load_rows` produces."""
    return [{"family": "t3", "asset": "BTC", "score": s, "missing": 0,
             # Stamped at emission against each setup's own bar since
             # intraday-2.4 — a fixed score pair cannot express a band
             # whose position moves with the judgeable count.
             "frontier": s in (3, 4), "r": r}
            for s, rs in spec.items() for r in rs]


def _monotone(n=30):
    """A tape where expectancy genuinely rises with the score."""
    return _rows({2: [-1.0] * n, 3: [-0.5] * n, 4: [0.5] * n,
                  5: [1.0] * n})


def _flat(n=30):
    """A tape where the score orders nothing — alternating, same mean."""
    return _rows({s: [1.0, -1.0] * (n // 2) for s in (2, 3, 4, 5)})


def test_the_trend_test_finds_a_real_order():
    res = smr.trend_test(_monotone())
    assert res["testable"]
    assert res["p_value"] < 0.01, res


def test_the_trend_test_does_not_invent_one():
    res = smr.trend_test(_flat())
    assert res["p_value"] > 0.05, res


def test_a_flat_tape_indicts_the_layer_not_the_threshold():
    """Grok's pre-written null result: if no order exists, the finding is
    that six axes do not order outcomes — not that the cut is wrong."""
    res = smr.read(_flat(), days_elapsed=0)
    assert res["verdict"].startswith("NO MONOTONE TREND")
    assert "selection LAYER" in res["verdict"]
    assert res["winner"] is None


def test_the_gate_is_closed_hierarchical():
    """Gemini's amendment: when the single trend test fails, the
    per-threshold uplifts are not READ at all. Reporting them anyway
    would be exactly the fishing the one-hypothesis design refuses."""
    res = smr.read(_flat())
    assert "uplifts" not in res


def test_nothing_is_read_before_the_pre_registered_floors():
    res = smr.read(_monotone(n=3))
    assert res["ready"] is False
    assert res["verdict"].startswith("DESCRIPTIVE")
    assert res["winner"] is None


def test_the_frontier_floor_gates_and_not_the_pooled_one():
    """Fable's objection, enforced: a large pooled N built entirely of
    setups the thresholds AGREE about proves nothing about the
    thresholds. Here the pooled floor is cleared and the frontier one is
    not."""
    rows = _rows({2: [0.1] * 60, 5: [0.2] * 60})    # nothing on the frontier
    res = smr.read(rows)
    assert res["n_pooled"] >= smr.N_POOLED_MIN
    assert res["n_frontier"] == 0
    assert res["ready"] is False


def test_the_window_expiring_forces_a_read():
    """Without it the >=5 arm can leave the question open forever."""
    rows = _monotone(n=3)
    assert smr.read(rows, days_elapsed=smr.WINDOW_DAYS)["ready"] is True
    assert smr.read(rows, days_elapsed=0)["ready"] is False


def test_the_winner_is_the_largest_clearing_threshold_not_the_best():
    """The rule is fixed in advance precisely so the prettiest number
    cannot win. Here >=3 has the biggest sample and >=5 the biggest
    uplift; the rule takes the largest that clears zero."""
    res = smr.read(_monotone(n=40))
    assert res["winner"] is not None
    clearing = [u["threshold"] for u in res["uplifts"]
                if u["ci_low"] is not None and u["ci_low"] > 0]
    assert res["winner"]["threshold"] == max(clearing)


def test_the_read_is_deterministic():
    """A p-value that moves between runs on one journal is not a read."""
    rows = _monotone()
    assert (smr.trend_test(rows)["p_value"]
            == smr.trend_test(rows)["p_value"])
    assert smr.read(rows)["verdict"] == smr.read(rows)["verdict"]


def test_only_the_raw_arm_is_loaded(tmp_path):
    """The selected arm is a SUBSET of raw by construction: pooling both
    counts its setups twice, which is the stratification invariant's
    double-count rule."""
    path = tmp_path / "j.jsonl"
    lines = []
    for i, arm in enumerate(("raw", "selected", "null")):
        lines.append(json.dumps({
            "event": "emitted",
            "card": {"card_id": f"c{i}", "asset": "BTC",
                     "context": {"arm": arm, "family": "t3",
                                 "sel_score": 4, "sel_missing": 0,
                                 "sel_frontier": True}}}))
        lines.append(json.dumps({"event": "resolved", "card_id": f"c{i}",
                                 "r": 1.0}))
    path.write_text("\n".join(lines), encoding="utf-8")
    rows = smr.load_rows(path)
    assert len(rows) == 1 and rows[0]["score"] == 4


def test_a_card_without_a_score_is_skipped(tmp_path):
    """Cards emitted before chantier A′ carry no `sel_score`. They are
    not zeros — they are unmeasured, and folding them in as zeros would
    manufacture a population."""
    path = tmp_path / "j.jsonl"
    path.write_text("\n".join([
        json.dumps({"event": "emitted",
                    "card": {"card_id": "old", "asset": "BTC",
                             "context": {"arm": "raw", "family": "t3"}}}),
        json.dumps({"event": "resolved", "card_id": "old", "r": 1.0}),
    ]), encoding="utf-8")
    assert smr.load_rows(path) == []


def test_the_render_says_which_n_is_the_flattering_one():
    """The pooled number must never appear without the frontier one
    beside it, labelled."""
    text = smr.render(_monotone())
    assert "FRONTIER N" in text
    assert "FLATTERING" in text


def test_the_render_reports_the_missing_axis_counter():
    """The next suspect, made visible on every read rather than waiting
    for someone to ask."""
    text = smr.render(_monotone())
    assert "unjudgeable at signal time" in text


def test_the_empty_journal_says_so_rather_than_computing_nothing():
    assert "nothing to say" in smr.render([])


def test_the_read_cannot_pool_two_grid_versions(tmp_path):
    """intraday-2.3 changed the DENOMINATOR — structure veto, unjudgeable
    axes dropped, a judgeable floor. A 2.2 score and a 2.3 score are not
    the same measurement, and pooling them would be R-01 exactly. The
    stratification invariant refuses it without anyone remembering to."""
    path = tmp_path / "j.jsonl"
    lines = []
    for i, rs in enumerate(("intraday-2.2", "intraday-2.3")):
        lines.append(json.dumps({
            "event": "emitted",
            "card": {"card_id": f"c{i}", "asset": "BTC", "ruleset": rs,
                     "context": {"arm": "raw", "family": "t3",
                                 "sel_score": 4, "sel_missing": 0,
                                 "sel_frontier": True}}}))
        lines.append(json.dumps({"event": "resolved", "card_id": f"c{i}",
                                 "r": 1.0}))
    path.write_text("\n".join(lines), encoding="utf-8")
    rows = smr.load_rows(path)
    assert {r["ruleset"] for r in rows} == {"intraday-2.2", "intraday-2.3"}
    # An aggregate that omits the version is a violation, by the invariant.
    violations = smr.strata.check(rows, {"family": {"t3": 2}})
    assert any("'ruleset'" in v for v in violations), violations
