"""LOT C2 — THE SYSTEM'S RULES AND PARAMETERS, READ FROM A VERSIONED FILE (framing
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5, lot C2; 03 « Conventions »): RDT Swing's
version 1 transcribes the named default values of `03-specifications-des-moteurs.md`, each under its section; it
loads with its sha256; a released version is immutable — any changed value changes the hash and the rewritten file is
refused; a new value makes a new version, which runs only once pinned."""
from __future__ import annotations

import json
import shutil

import pytest

from openinterests.ideas import system_rules as rules

SECTIONS = {"conventions", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9"}


def test_rdt_swing_v1_loads_with_its_pinned_sha256_and_its_identity():
    v = rules.latest("rdt-swing")
    assert (v["id"], v["version"], v["setups"]) == ("rdt-swing", 1, ["compression", "breakout"])
    assert v["sha256"] == rules.PINNED["rdt-swing"][1] == rules.fingerprint(v)
    assert set(v["modes"]) == {"relative-strength", "absolute-trend"}
    assert v["modes"]["relative-strength"]["references"] == {"Crypto": "BTC", "Stocks": "xyz:SP500"}
    assert rules.versions("rdt-swing") == [1]


def test_every_parameter_is_a_value_under_its_section_of_03():
    p = rules.load("rdt-swing", 1)["parameters"]
    assert set(p) == SECTIONS
    for section, named in p.items():
        for name, entry in named.items():
            assert "value" in entry and set(entry) <= {"value", "origin", "note"}, (section, name)
            assert entry["value"] is not None or "note" in entry, f"{section}.{name}: a missing value says why"


def test_the_named_defaults_of_03_are_transcribed():
    p = {s: {k: e["value"] for k, e in named.items()} for s, named in rules.load("rdt-swing", 1)["parameters"].items()}
    assert (p["conventions"]["atr_daily_period"], p["conventions"]["atr_4h_period"]) == (14, 14)
    assert p["M1"]["background_sma_days"] == [50, 100, 200]
    assert (p["M1"]["turn_ema_fast"], p["M1"]["turn_ema_slow"], p["M1"]["min_aligned_score"]) == (3, 8, 3)
    assert (p["M1"]["countermove_atr_daily"], p["M1"]["start_point_lookback_days"], p["M1"]["window_4h_candles"]) \
        == (1, 10, 6)
    assert (p["M1"]["size_factor_full_from_aligned"], p["M1"]["size_factor_half"]) == (5, 0.5)
    assert (p["M2"]["liquidity_min_volume_24h_usd"], p["M2"]["history_min_daily_candles"]) == (5_000_000, 200)
    assert (p["M2"]["extension_max_atr_daily"], p["M2"]["volume_x_min"]) == (2, 1.2)
    assert (p["M2"]["compression_4h_candles"], p["M2"]["compression_range_atr_daily"]) == (12, 1)
    assert (p["M4"]["ready_max_per_universe"], p["M4"]["entries_per_day_per_universe"]) == (5, 2)
    assert (p["M5"]["entry_bound_atr_daily"], p["M5"]["target_fallback_atr_daily"], p["M5"]["min_reward_to_risk"]) \
        == (0.2, 2, 0.5)
    assert (p["M6"]["idea_life_4h_candles"], p["M7"]["max_open_positions_per_universe"]) == (6, 5)
    assert p["M9"]["fee_per_side_first_dex"] == 0.00045
    assert rules.load("rdt-swing", 1)["rules"]["M3"]["setup_priority"] == ["compression", "breakout"]


def _leaves(node, at=()):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _leaves(v, (*at, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _leaves(v, (*at, i))
    else:
        yield at


def _changed(value):
    return (not value) if isinstance(value, bool) else value + 1 if isinstance(value, (int, float)) \
        else f"{value}." if isinstance(value, str) else 0


@pytest.fixture
def copy(tmp_path):
    shutil.copytree(rules.DIR, tmp_path / "systems")
    return tmp_path / "systems"


def test_any_changed_value_changes_the_hash_and_the_rewritten_version_is_refused(copy):
    path = copy / "rdt-swing" / "v1.json"
    original = json.loads(path.read_text())
    leaves = [at for at in _leaves(original) if at != ("sha256",)]
    assert len(leaves) > 100
    for at in leaves:
        if at in (("id",), ("version",), ("schema",)):
            continue                                    # another system or version: refused as such, below
        doc = json.loads(json.dumps(original))
        node = doc
        for k in at[:-1]:
            node = node[k]
        node[at[-1]] = _changed(node[at[-1]])
        assert rules.fingerprint(doc) != original["sha256"], at
        path.write_text(json.dumps(doc))
        with pytest.raises(rules.RulesRefusal, match="rewritten"):
            rules.load("rdt-swing", 1, where=copy)
    #: the sha256 rewritten with the values: still refused, the pin is not the file's
    doc = json.loads(json.dumps(original))
    doc["parameters"]["M5"]["entry_bound_atr_daily"]["value"] = 0.3
    doc["sha256"] = rules.fingerprint(doc)
    path.write_text(json.dumps(doc))
    with pytest.raises(rules.RulesRefusal, match="rewritten"):
        rules.load("rdt-swing", 1, where=copy)


def test_a_new_value_is_a_new_version_which_runs_only_once_pinned(copy):
    doc = json.loads((copy / "rdt-swing" / "v1.json").read_text())
    doc["version"] = 2
    doc["parameters"]["M5"]["entry_bound_atr_daily"]["value"] = 0.3
    doc["sha256"] = rules.fingerprint(doc)
    (copy / "rdt-swing" / "v2.json").write_text(json.dumps(doc))
    assert rules.versions("rdt-swing", where=copy) == [1, 2]
    with pytest.raises(rules.RulesRefusal, match="not pinned"):
        rules.latest("rdt-swing", where=copy)
    assert rules.load("rdt-swing", 1, where=copy)["sha256"] == rules.PINNED["rdt-swing"][1]


def test_a_version_file_names_its_own_system_and_version(copy):
    shutil.copy(copy / "rdt-swing" / "v1.json", copy / "rdt-swing" / "v2.json")
    with pytest.raises(rules.RulesRefusal, match="is not rdt-swing version 2"):
        rules.load("rdt-swing", 2, where=copy)
    for bad in ("../rdt-swing", "RDT", "x"):
        with pytest.raises(rules.RulesRefusal, match="system id"):
            rules.load(bad, 1, where=copy)
    with pytest.raises(rules.RulesRefusal, match="no version 3"):
        rules.load("rdt-swing", 3, where=copy)


def test_every_version_file_in_the_product_is_pinned_and_every_pin_has_its_file():
    files = {(d.name, n) for d in rules.DIR.iterdir() if d.is_dir() for n in rules.versions(d.name)}
    pins = {(s, n) for s, vs in rules.PINNED.items() for n in vs}
    assert files == pins
    for s, n in files:
        assert rules.load(s, n)["sha256"] == rules.PINNED[s][n]


#: THE RELEASED VERSIONS' SHA256, WITNESSED HERE apart from the code's pin: a version rewritten together with its pin
#: still fails — a released version is never rewritten; a new value is a new version, added to both
RELEASED = {("rdt-swing", 1): "d061671f6d2817d955ce0709453b32b9e658102c2a4e06aa128e1941abd56858"}


def test_a_released_version_is_never_rewritten_even_with_its_pin():
    assert {(s, n) for s, vs in rules.PINNED.items() for n in vs} >= set(RELEASED)
    for (s, n), sha in RELEASED.items():
        assert rules.PINNED[s][n] == sha, f"{s} v{n} was rewritten: a new value makes a new version"
        assert rules.load(s, n)["sha256"] == sha
