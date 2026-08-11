from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

import veto22  # noqa: E402


def test_grid_cells_is_the_cartesian_product():
    grid = {"a": (1, 2), "b": (10, 20, 30)}
    cells = veto22._grid_cells(grid)
    assert len(cells) == 6
    assert {"a": 1, "b": 10} in cells
    assert {"a": 2, "b": 30} in cells


def test_grid_veto_verdict_alive_when_most_cells_clear(monkeypatch):
    # 3 cells registered for a fake family; 3/3 clear -> 100% >= 70%.
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1, 2, 3)})
    good = [0.5] * veto22.VETO_N_MIN   # mean well above the veto line

    def fake_replay(days, states, family, params, filter_fn=None):
        return good
    monkeypatch.setattr(veto22, "_replay_cell", fake_replay)
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["n_cells"] == 3 and g["n_cleared"] == 3
    assert g["share"] == 1.0
    assert g["verdict"] == "ALIVE"


def test_grid_veto_verdict_vetoed_when_most_cells_fail(monkeypatch):
    # 3 cells, only 1/3 clears -> 33% < 70%.
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1, 2, 3)})
    good = [0.5] * veto22.VETO_N_MIN
    bad = [-1.0] * veto22.VETO_N_MIN

    calls = {"n": 0}

    def fake_replay(days, states, family, params, filter_fn=None):
        calls["n"] += 1
        return good if calls["n"] == 1 else bad
    monkeypatch.setattr(veto22, "_replay_cell", fake_replay)
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["n_cleared"] == 1 and g["n_cells"] == 3
    assert g["verdict"] == "VETOED"


def test_grid_veto_cell_below_n_min_is_unreadable_not_a_failure(monkeypatch):
    # A positive mean at n < VETO_N_MIN carries no verdict: it does not
    # CLEAR (the floor is real) but it must not be scored as a loss
    # either. 2026-08-11: counting thin cells as failures was 2.2's
    # "unjudgeable counts UNFAVORABLE" rule imported where it inverts the
    # safety direction — it makes a KILL more likely on missing evidence.
    # A family with nothing readable dies of DEBIT, which is honest, and
    # the verdict says so instead of pretending to judge expectancy.
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1,)})
    thin = [0.9] * (veto22.VETO_N_MIN - 1)
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params, filter_fn=None: thin)
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["cells"][0]["cleared"] is False
    assert g["cells"][0]["readable"] is False
    assert g["n_readable"] == 0
    assert g["verdict"].startswith("UNREADABLE")


def test_grid_veto_thin_cells_leave_the_denominator(monkeypatch):
    # Three cells, one thin: the share is 2/2 readable, not 2/3 — a cell
    # nobody can read must not dilute a family's verdict.
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1, 2, 3)})
    good = [0.5] * veto22.VETO_N_MIN
    thin = [0.5] * (veto22.VETO_N_MIN - 1)
    calls = {"n": 0}

    def fake_replay(days, states, family, params, filter_fn=None):
        calls["n"] += 1
        return thin if calls["n"] == 3 else good

    monkeypatch.setattr(veto22, "_replay_cell", fake_replay)
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["n_cells"] == 3 and g["n_readable"] == 2
    assert g["n_cleared"] == 2 and g["share"] == 1.0
    assert g["verdict"] == "ALIVE"


def test_grid_veto_empty_cell_reports_n_zero_not_a_crash(monkeypatch):
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1,)})
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params, filter_fn=None: [])
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["cells"][0]["n"] == 0 and g["cells"][0]["mean"] is None
    assert g["cells"][0]["cleared"] is False


def test_grid_veto_filter_fn_restricts_which_setups_count(monkeypatch):
    # 2026-08-11: T1's own detector already tags "grade" (CVD confirmed
    # B / unconfirmed C, 2.0's exact product/witness split) but every
    # 2.2 pass pooled both together. filter_fn must let a cell restrict
    # to one grade without touching the unfiltered path.
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1,)})

    def fake_detector(candles, state, params):
        return [{"grade": "B", "entry": 100.0, "stop": 99.0,
                 "expiry_ts": 0}] * 25 + [{"grade": "C", "entry": 100.0,
                 "stop": 99.0, "expiry_ts": 0}] * 25

    monkeypatch.setitem(veto22.DETECTORS, "fake_fam", fake_detector)
    monkeypatch.setattr(veto22, "walk",
                        lambda s, tape, exp, mgmt: {"r_gross": 1.0})
    days = {0: []}
    states = {0: {"day": 0}}

    g_all = veto22.grid_veto(days, states, "fake_fam")
    g_b = veto22.grid_veto(days, states, "fake_fam",
                           filter_fn=lambda s: s.get("grade") == "B")
    assert g_all["cells"][0]["n"] == 50
    assert g_b["cells"][0]["n"] == 25


def test_population_diagnostic_surfaces_regime_and_grade_splits(monkeypatch):
    # 2026-08-11: the exact question that stayed unasked through T1's
    # death #7 AND this same day's first grid re-test — does this
    # population hide a regime or grade split? Now automatic, always
    # computed before any verdict, not opt-in.
    def fake_detector(candles, state, params=None):
        return [{"grade": "B"}, {"grade": "C"}, {"grade": "C"}]

    monkeypatch.setitem(veto22.DETECTORS, "fake_fam", fake_detector)
    days = {0: [], 1: []}
    states = {0: {"regime_prior": "trending"}, 1: {"regime_prior": "ranging"}}
    diag = veto22.population_diagnostic(days, states, "fake_fam")
    assert diag["n_total"] == 6           # 3 setups x 2 days
    assert diag["regime"]["trending"] == 3 and diag["regime"]["ranging"] == 3
    assert diag["fields"]["grade"] == ["B", "C"]


def test_population_diagnostic_silent_when_nothing_varies(monkeypatch):
    def fake_detector(candles, state, params=None):
        return [{"grade": "B"}, {"grade": "B"}]

    monkeypatch.setitem(veto22.DETECTORS, "fake_fam", fake_detector)
    days = {0: []}
    states = {0: {"regime_prior": "trending"}}
    diag = veto22.population_diagnostic(days, states, "fake_fam")
    assert diag["fields"] == {}


# --- calibrate: docs/RESEARCH-INTEGRITY.md P1, "an instrument may not be
# trusted until it reproduces a known prior result". Fixture-driven: these
# never touch the real cache, they pin the COMPARISON logic — the thing
# that was missing entirely when T1's death #7 shipped.

def _stub_cache(monkeypatch, tmp_path):
    # calibrate() only needs the cache to EXIST — load_days/build_states21
    # are stubbed so these tests pin the comparison logic, not the replay.
    cache = tmp_path / "binance_5m.jsonl"
    cache.write_text("{}\n")
    monkeypatch.setattr(veto22, "load_days", lambda p: {})
    monkeypatch.setattr(veto22, "build_states21", lambda days: {})
    return cache


def test_calibrate_passes_when_reference_reproduced(monkeypatch, tmp_path):
    # setattr, not setitem: the real CALIBRATION already carries t1_sweep,
    # and a passing test must not depend on production numbers.
    monkeypatch.setattr(veto22, "CALIBRATION",
                        {"fake_fam": {"B": {"n": 2, "mean_net_min": 0.0}}})
    cache = _stub_cache(monkeypatch, tmp_path)
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params, filter_fn=None: [0.1, 0.3])
    assert veto22.calibrate(cache=cache) == 0


def test_calibrate_fails_when_populations_are_pooled_together(monkeypatch, tmp_path):
    # The exact bug class: filter_fn stops restricting the population, so
    # B and C both see the full n=85 pool instead of 23/62 — the count
    # drift a pooled instrument produces (docs/RESEARCH-FINDINGS.md R-01).
    monkeypatch.setattr(veto22, "CALIBRATION",
                        {"t1_sweep": {"B": {"n": 23, "mean_net_min": 0.0},
                                     "C": {"n": 62, "mean_net_max": -0.15}}})
    cache = _stub_cache(monkeypatch, tmp_path)
    pooled = [0.01] * 85   # both grades see the whole, unsplit population
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params, filter_fn=None: pooled)
    assert veto22.calibrate(cache=cache) == 1


def test_calibrate_fails_when_a_population_count_drifts(monkeypatch, tmp_path):
    # Mean stays plausible (>= the min bar) but n moved — strict on counts
    # is the whole point, a passing mean must not paper over it.
    monkeypatch.setattr(veto22, "CALIBRATION",
                        {"fake_fam": {"B": {"n": 23, "mean_net_min": 0.0}}})
    cache = _stub_cache(monkeypatch, tmp_path)
    drifted = [0.4] * 17   # 23 -> 17, mean still clears the min bar
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params, filter_fn=None: drifted)
    assert veto22.calibrate(cache=cache) == 1


def test_calibrate_fails_when_the_mean_crosses_its_bound(monkeypatch, tmp_path):
    monkeypatch.setattr(veto22, "CALIBRATION",
                        {"fake_fam": {"C": {"n": 5, "mean_net_max": -0.15}}})
    cache = _stub_cache(monkeypatch, tmp_path)
    right_n_bad_mean = [0.02] * 5   # right n, mean no longer clears -0.15R
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params, filter_fn=None: right_n_bad_mean)
    assert veto22.calibrate(cache=cache) == 1


def test_calibrate_degrades_gracefully_without_a_cache(tmp_path, capsys):
    # This dev container is geo-blocked from Binance — never fetch here,
    # and never crash: print why and exit clean, the real run is on the VPS.
    missing = tmp_path / "no_such_cache.jsonl"
    assert veto22.calibrate(cache=missing) == 0
    assert "geo-blocked" in capsys.readouterr().out


def test_every_verdict_states_it_measures_the_raw_arm_only(monkeypatch, capsys):
    # docs/RESEARCH-FINDINGS.md R-03: the replay's states carry no live
    # flow, so confluence() can never score a setup as SELECTED here —
    # a veto kills the TRIGGER, never the family's selection thesis.
    # 2.2's whole thesis is that the edge lives in selection, so a
    # verdict read as "the family is dead" is the same false-negative
    # class as the T1 pooling bug. The disclaimer must ride EVERY
    # verdict, or the misreading is one careless skim away.
    monkeypatch.setattr(veto22, "fetch_binance_5m", lambda days, cache: 0)
    monkeypatch.setattr(veto22, "load_days", lambda cache: {})
    monkeypatch.setattr(veto22, "build_states21",
                        lambda days: {0: {}, 86400: {}})
    monkeypatch.setattr(veto22, "population_diagnostic",
                        lambda d, s, f: {"n_total": 0, "regime": {},
                                         "fields": {}})
    monkeypatch.setattr(veto22, "grid_veto",
                        lambda d, s, f, filter_fn=None: {
                            "cells": [], "n_cleared": 0, "n_cells": 0,
                            "n_readable": 0, "share": 0.0,
                            "verdict": "VETOED"})
    monkeypatch.setattr(veto22, "replay22", lambda d, s, fams: [])

    for argv in (["veto22", "--grid", "--families", "t1_sweep"],
                 ["veto22", "--families", "t1_sweep"]):
        monkeypatch.setattr(veto22.sys, "argv", argv)
        veto22.main()
        assert "raw arm only" in capsys.readouterr().out.lower(), argv


def test_the_veto_line_is_derived_from_its_assumptions(monkeypatch):
    # docs/RESEARCH-FINDINGS.md R-04: the line must remain COMPUTED from
    # the two declared constants, never re-hardcoded. mean_raw =
    # f*mean_sel + (1-f)*mean_rejected, and losses are bounded by the
    # stop, so a positive selected subset is arithmetically impossible
    # only at or below (1-f)*WORST_NET_R. Pinning the identity means a
    # future retention measurement moves the line by construction.
    assert veto22.VETO_NET_R == round(
        (1 - veto22.SELECTION_RETENTION) * veto22.WORST_NET_R, 3)
    # And it must stay far below the old flat -0.15R, which T1 disproved
    # empirically (pooled -0.166R, confirmed subset +0.109R).
    assert veto22.VETO_NET_R < -0.5


def test_every_verdict_carries_the_multiple_comparison_denominator():
    # 2026-08-11: the swing side already closed its mechanical search on
    # a multiple-comparison argument ("three protocols already ran on
    # this data"); the intraday side tested family after family with
    # nothing tracking how many bets had been placed. A "positive" read
    # means less the longer the ledger gets, and the note says by how
    # much instead of leaving it to be remembered.
    note = veto22.multiple_comparison_note(n=len(veto22.HYPOTHESES_TESTED))
    assert str(len(veto22.HYPOTHESES_TESTED)) in note
    assert "DENOMINATOR" in note
    # 1 - 0.95^n, and it must GROW with the ledger — a denominator that
    # ignored new hypotheses would be worse than none.
    assert "40%" in veto22.multiple_comparison_note(n=10)
    assert veto22.multiple_comparison_note(n=20) != \
        veto22.multiple_comparison_note(n=10)


def test_the_hypothesis_ledger_carries_both_t1_populations():
    # The pooled T1 and the CVD-confirmed T1 are DIFFERENT bets on the
    # same tape and both must count: re-entering a family on a narrower
    # population is another test, not a free do-over.
    joined = " ".join(veto22.HYPOTHESES_TESTED)
    assert "pooled" in joined and "CVD-confirmed" in joined


def test_replay22_carries_every_categorical_annotation(monkeypatch):
    """The R-01 bug lived in this loop: `detect_sweep_reclaim` set
    `grade`, `replay22` built its rows without it, and the pooled verdict
    that followed killed a live family. The fix is generic on purpose —
    a field a detector STARTS emitting tomorrow is carried too, with no
    edit here."""
    setup = {"family": "fake_fam", "entry": 100.0, "stop": 99.0,
             "expiry_ts": 10, "grade": "B", "arm": "raw",
             "direction": "long", "confirmed": True}
    monkeypatch.setitem(veto22.DETECTORS, "fake_fam", lambda c, st: [setup])
    monkeypatch.setattr(veto22, "null_setup", lambda *a, **k: None)
    monkeypatch.setattr(veto22, "walk",
                        lambda s, tape, exp, mgmt: {"r_gross": 1.0,
                                                    "exit_kind": "target"})
    rows = veto22.replay22({0: []}, {0: {"regime_prior": "ranging"}},
                           ["fake_fam"])
    assert len(rows) == 1
    row = rows[0]
    assert row["grade"] == "B" and row["arm"] == "raw"
    assert row["direction"] == "long" and row["confirmed"] is True
    # Measurements stay out — a row is not a place to smuggle floats.
    assert "entry" not in row and "stop" not in row


def test_verdict_rows_prints_every_axis_with_its_mean():
    """A pooled mean sitting next to '+0.38R at n=23 / -0.36R at n=62'
    cannot be read as a family verdict the way the bare -0.166R was."""
    rows = ([{"family": "t1", "grade": "B", "net": 0.38}] * 23
            + [{"family": "t1", "grade": "C", "net": -0.36}] * 62)
    lines, violations = veto22.verdict_rows(rows)
    assert violations == []
    grade_line = next(ln for ln in lines if "by grade" in ln)
    assert "B: n=23 mean +0.380R" in grade_line
    assert "C: n=62 mean -0.360R" in grade_line


def test_verdict_rows_reports_a_violation_rather_than_hiding_it():
    """The block checks ITSELF: if it ever drifts into reporting a
    subset, the caller exits non-zero instead of printing a verdict."""
    rows = [{"family": "t1", "grade": "B", "net": 0.4}] * 10
    lines, violations = veto22.verdict_rows(rows)
    assert violations == []
    bad = dict(veto22.strata.breakdown(rows, "grade"))
    bad["B"] = 3
    assert veto22.strata.check(rows, {"grade": bad}, axes=["grade"])


def test_verdict_rows_keeps_the_regime_breakdown_it_replaced():
    """R-02 is the class where a rewrite silently loses a guarantee. The
    generic axis loop replaced an explicit per-regime block; this asserts
    the regime detail survived the replacement — including the rows whose
    regime is unlabeled, which the old block also showed."""
    rows = ([{"family": "t1", "regime": "ranging", "net": 0.2}] * 5
            + [{"family": "t1", "regime": None, "net": -0.1}] * 3)
    lines, violations = veto22.verdict_rows(rows)
    assert violations == []
    regime_line = next(ln for ln in lines if "by regime" in ln)
    assert "ranging: n=5" in regime_line
    assert f"{veto22.strata.UNKNOWN}: n=3" in regime_line
