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

    def fake_replay(days, states, family, params):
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

    def fake_replay(days, states, family, params):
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
                        lambda days, states, family, params: thin)
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["cells"][0]["cleared"] is False
    assert g["verdict"] == "VETOED"


def test_grid_veto_empty_cell_reports_n_zero_not_a_crash(monkeypatch):
    monkeypatch.setitem(veto22.GRIDS, "fake_fam", {"x": (1,)})
    monkeypatch.setattr(veto22, "_replay_cell",
                        lambda days, states, family, params: [])
    g = veto22.grid_veto({}, {}, "fake_fam")
    assert g["cells"][0]["n"] == 0 and g["cells"][0]["mean"] is None
    assert g["cells"][0]["cleared"] is False
