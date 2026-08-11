"""The stratification invariant (docs/RESEARCH-INTEGRITY.md, chantier A).

The end criterion of the chantier is one specific test in this file:
`test_the_t1_regression_now_fails_the_build` replays the actual R-01 bug —
23 flow-confirmed setups at +0.38R pooled with 62 unconfirmed at -0.36R —
and asserts the invariant refuses it. Everything else here guards the
edges of that guard.
"""
import pytest

from openinterests.research import strata


def _t1_population():
    """The real R-01 population: `detect_sweep_reclaim` tags every setup
    grade B (CVD-confirmed) or C (unconfirmed), and the two behave in
    opposite directions."""
    return ([{"family": "t1_sweep", "arm": "raw", "grade": "B", "net_r": 0.38}] * 23
            + [{"family": "t1_sweep", "arm": "raw", "grade": "C", "net_r": -0.36}] * 62)


def test_the_t1_regression_now_fails_the_build():
    rows = _t1_population()
    # What veto22 reported for two passes: one pooled number, no grade axis.
    pooled = {"family": {"t1_sweep": 85}, "arm": {"raw": 85}}
    violations = strata.check(rows, pooled)
    assert any("'grade'" in v and "absent from the aggregate" in v
               for v in violations), violations
    with pytest.raises(strata.StratificationError, match="grade"):
        strata.assert_stratified(rows, pooled, what="veto22 verdict")


def test_the_split_aggregate_passes():
    rows = _t1_population()
    honest = {"family": {"t1_sweep": 85}, "arm": {"raw": 85},
              "grade": {"B": 23, "C": 62}}
    assert strata.check(rows, honest) == []


def test_a_half_reported_axis_is_a_violation():
    """A breakdown carrying B and silently dropping C reads complete —
    worse than no breakdown at all, because it invites trust."""
    rows = _t1_population()
    half = {"family": {"t1_sweep": 85}, "arm": {"raw": 85},
            "grade": {"B": 23}}
    violations = strata.check(rows, half)
    assert any("'C'" in v and "missing" in v for v in violations), violations
    assert any("sum to 23" in v and "dropped" in v for v in violations), violations


def test_a_miscounted_value_is_a_violation():
    rows = _t1_population()
    wrong = {"family": {"t1_sweep": 85}, "arm": {"raw": 85},
             "grade": {"B": 20, "C": 62}}
    violations = strata.check(rows, wrong)
    assert any("counted 20 in the aggregate, 23 in the population" in v
               for v in violations), violations


def test_double_counting_is_named_as_such():
    rows = _t1_population()
    doubled = {"grade": {"B": 23, "C": 62, "B_retry": 5}}
    violations = strata.check(rows, doubled, axes=["grade"])
    assert any("double-counted" in v for v in violations), violations
    assert any("'B_retry'" in v and "not in the population" in v
               for v in violations), violations


def test_a_none_value_lands_in_an_explicit_unknown_bucket():
    """Rows whose axis is missing must be COUNTED, not dropped: an
    aggregate quietly smaller than its population is how a whole
    sub-population disappears."""
    rows = [{"grade": "B"}, {"grade": None}, {}]
    assert strata.breakdown(rows, "grade") == {"B": 1, strata.UNKNOWN: 2}


def test_a_new_axis_is_discovered_without_being_declared():
    """The reason discovery beats a registry: nobody had registered
    `grade` either. An axis a detector STARTS emitting is covered the day
    it appears, with no edit to the invariant."""
    rows = [{"family": "t1", "session": "ny"}] * 5 + [
        {"family": "t1", "session": "asia"}] * 5
    assert "session" in strata.categorical_axes(rows)
    violations = strata.check(rows, {"family": {"t1": 10}})
    assert any("'session'" in v for v in violations), violations


def test_booleans_count_as_an_axis():
    """`confirmed: true/false` is the same split as grade B/C wearing
    another type."""
    rows = [{"confirmed": True}] * 3 + [{"confirmed": False}] * 4
    assert strata.categorical_axes(rows) == ["confirmed"]


def test_identifiers_and_measurements_are_not_axes():
    """`card_id` and `net_r` must not be demanded of every aggregate —
    an invariant that cries wolf gets switched off."""
    rows = [{"card_id": f"id-{i}", "net_r": i / 10, "grade": "B"}
            for i in range(20)]
    assert strata.categorical_axes(rows) == ["grade"]


def test_a_sparse_annotation_is_not_an_axis():
    """A field present on a handful of rows is an annotation, not a
    stratum the aggregate owes a breakdown for."""
    rows = [{"grade": "B"} for _ in range(20)]
    rows[0]["note"] = "manual"
    assert strata.categorical_axes(rows) == ["grade"]


def test_an_axis_that_is_usually_unlabeled_is_still_an_axis():
    """Coverage is measured on KEY PRESENCE, not on non-None values. A
    regime the producer sets on every row and leaves None most of the
    time is exactly what an aggregate must report — scoring it on values
    would drop it for being too often unknown, which is this module's own
    failure mode turned inward."""
    rows = [{"regime": None} for _ in range(18)] + [
        {"regime": "ranging"}, {"regime": "trending"}]
    assert "regime" in strata.categorical_axes(rows)
    violations = strata.check(rows, {})
    assert any("'regime'" in v for v in violations), violations
    assert strata.breakdown(rows, "regime") == {
        strata.UNKNOWN: 18, "ranging": 1, "trending": 1}


def test_narrowing_the_axes_cannot_launder_a_failing_aggregate():
    """`axes=` narrows what is CHECKED. The guard is social, not
    mechanical — so it is asserted here that narrowing is visible: the
    default discovers the axis the caller tried to skip."""
    rows = _t1_population()
    pooled = {"family": {"t1_sweep": 85}, "arm": {"raw": 85}}
    assert strata.check(rows, pooled, axes=["family", "arm"]) == []
    assert strata.check(rows, pooled) != []


def test_an_empty_population_has_no_violations():
    assert strata.check([], {}) == []
    assert strata.categorical_axes([]) == []


def test_every_violation_is_reported_not_just_the_first():
    """Two axes lost must be learned in one run — the T1 diagnosis needed
    the grade split AND the per-regime detail to be legible at once."""
    rows = [{"grade": "B", "regime": "ranging"}] * 10 + [
        {"grade": "C", "regime": "trending"}] * 10
    with pytest.raises(strata.StratificationError) as exc:
        strata.assert_stratified(rows, {})
    assert "grade" in str(exc.value) and "regime" in str(exc.value)
