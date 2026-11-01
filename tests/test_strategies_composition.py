"""A PLAN COMPOSED OF SEPARATE MODULES, IN THE DOCUMENT (Strategy Builder v3 mandate §1bis,
lot 6a): the versions saved before read as their composition, never rewritten; a composed
plan stores its own; the structure entry needs the 4h structure criterion of its side — a
short's the A′–B′–C′ (2026-10-12); « beyond C » needs the structure entry; no order path reads
a composition."""
from __future__ import annotations

import copy

import pytest

from openinterests.research.strategies import composition as cp, document as doc, editor as ed, momentum, store

STRUCT = {"element": "m.structure_abc", "comparison": "confirmed", "values": [], "params": {"window": "4h"}}


def composed(comp=None, criteria=()):
    v4 = momentum.version(4)
    d = {k: v for k, v in v4.items() if k != "sha256"}
    d["selection"] = dict(d["selection"], criteria=list(criteria))
    d["result"] = {"kind": "plan:composed", "template": {}, "composition": copy.deepcopy(comp or cp.DEFAULTS)}
    return d


def test_the_saved_versions_read_as_their_composition_never_rewritten():
    from tests.test_strategies_momentum import FINGERPRINTS
    v4 = momentum.version(4)
    assert cp.read(v4) == {"direction": "long", "entry": {"kind": "structure"}, "stop": {"kind": "c"},
                           "target": {"kind": "key_level"}, "validity": {"kind": "hours", "hours": "48"}}
    assert cp.read(momentum.version(1)) is None                       # the kept Daily breakout: not composed
    for v in (1, 2, 3, 4):
        d = momentum.version(v)
        assert "composition" not in d["result"] and doc.fingerprint(d).startswith(FINGERPRINTS[v])


def test_a_composed_plan_with_its_defaults_conforms():
    assert doc.validate(composed()) == []
    assert doc.validate(composed(dict(cp.DEFAULTS, direction="short"))) == []


@pytest.mark.parametrize("change,criteria,error", [
    ({"entry": {"kind": "structure"}, "stop": {"kind": "c"}, "validity": {"kind": "hours", "hours": "48"}}, (),
     "$.result.composition.entry: the structure entry needs the 4h structure criterion"),
    ({"direction": "short", "entry": {"kind": "structure"}, "stop": {"kind": "c"}, "validity": {"kind": "hours", "hours": "48"}},
     (STRUCT,), "$.result.composition.entry: the structure entry of a short needs the 4h A′–B′–C′ criterion"),
    ({"stop": {"kind": "c"}}, (), "$.result.composition.stop: « beyond C » needs the structure entry"),
    ({"stop": {"kind": "extreme_n", "n": "0"}}, (), "$.result.composition.stop.n: a whole number of candles, 1 to 299"),
    ({"target": {"kind": "r_multiple", "r": "0"}}, (), "$.result.composition.target.r: a multiple of the risk above 0"),
], ids=["structure-without-criterion", "short-structure", "c-without-structure", "n-zero", "r-zero"])
def test_what_a_composition_refuses(change, criteria, error):
    assert error in doc.validate(composed(dict(cp.DEFAULTS, **change), criteria))


def test_the_structure_entry_with_its_criterion_is_momentum_long_s_composition():
    momentum_long = {"direction": "long", "entry": {"kind": "structure"}, "stop": {"kind": "c"},
                     "target": {"kind": "key_level"}, "validity": {"kind": "hours", "hours": "48"}}
    assert doc.validate(composed(momentum_long, (STRUCT,))) == []
    assert "only a composed plan stores a composition" in doc.validate(
        dict(composed(), result=dict(composed()["result"], kind="watch")))[0]


def test_the_editor_composes_one_module_at_a_time(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.create("rr-plan", "RR")
    e.edit("rr-plan", {"op": "result", "kind": "plan:composed"})
    #: ON ITS UNITS' CLOSES (timeframe mandate §6): the configuration's defaults, its entry at the confirmation
    from openinterests.research.strategies import configuration
    #: IN THE CONTRACT'S FORM (Builder cadrage 42, § 4; R1): its ends with it
    assert store.draft(tmp_path, "rr-plan")["result"]["composition"] == dict(configuration.DEFAULTS,
                                                                              ends=configuration.CONTRACT)
    e.edit("rr-plan", {"op": "compose", "module": "target", "value": {"kind": "r_multiple", "r": "3"}})
    assert store.draft(tmp_path, "rr-plan")["result"]["composition"]["target"] == {"kind": "r_multiple", "r": "3"}
    with pytest.raises(ed.Refused, match="confirmation or trigger"):
        e.edit("rr-plan", {"op": "compose", "module": "entry", "value": {"kind": "structure"}})
    e.save("rr-plan")
    assert store.load(tmp_path, "rr-plan", 1)["result"]["composition"]["target"]["r"] == "3"
