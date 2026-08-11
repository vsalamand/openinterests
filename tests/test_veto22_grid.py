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


def test_grid_veto_cell_below_n_min_never_clears(monkeypatch):
    # A positive mean at n < VETO_N_MIN must not count as cleared — the
    # veto line requires BOTH the mean bar and the sample-size floor.
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1,)})
    thin = [0.9] * (veto22.VETO_N_MIN - 1)
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params, filter_fn=None: thin)
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["cells"][0]["cleared"] is False
    assert g["verdict"] == "VETOED"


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
