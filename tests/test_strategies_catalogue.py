"""THE BUILDER'S CATALOGUE (Strategy Builder v2 mandate §3, §5): every builder metric once,
in its family, each window with the registry's status; what has no data shown with its
reason, never offered; every preset a valid criterion; the trader's limits from its code;
an engine criterion of a kept version read as the builder criterion of the same definition
— the same verdicts on the recorded detections — and `replace` rewriting one whole."""
from __future__ import annotations

import pytest

from openinterests.research.strategies import catalogue as cat
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import limits, momentum, registry, store
from tests.test_strategies_registry import READINGS


def test_every_builder_metric_once_with_the_registry_s_statuses():
    p = cat.payload()
    seen = [m["id"] for f in p["families"] for m in f["metrics"]]
    #: Data's readings and measures enter the Builder with the simple strategy's four parts (Trade Ideas lot F)
    assert sorted(seen) == sorted(e for e in doc.CATALOGUE if (e.startswith("m.") and e not in doc.DATA_ELEMENTS)
                                  or e == "divergence")
    for f in p["families"]:
        for m in f["metrics"]:
            offered = [w for w in m["windows"] if w["status"] in (registry.COMPUTED, registry.CONFIGURABLE, registry.SIGNAL)]
            assert [w["window"] for w in offered] == list(doc.CATALOGUE[m["id"]][3][m["window_param"]])
    oi = next(m for f in p["families"] for m in f["metrics"] if m["id"] == "m.oi_change")
    assert [(w["window"], w["status"]) for w in oi["windows"]][-2:] == [("7d", "history"), ("30d", "history")]
    abc = next(m for f in p["families"] for m in f["metrics"] if m["id"] == "m.structure_abc")
    assert {w["window"]: w["status"] for w in abc["windows"]} == {"15m": "signal", "1h": "signal", "4h": "computed",
                                                                  "12h": "signal", "1D": "signal", "1W": "signal"}
    assert {u["name"] for u in p["unavailable"]} == {"Market cap", "Open interest / market cap", "Long / short ratio", "Liquidations"}
    assert p["limits"] == {k: [str(v), how, limits.KIND[k]] for k, (v, how) in limits.EXECUTION.items()}


def test_every_preset_is_a_criterion_the_document_takes():
    for e, presets in cat.PRESETS.items():
        for pr in presets:
            c = {"element": e, "comparison": pr["comparison"], "values": pr["values"],
                 "params": dict(cat.words.DEFAULTS[e][2], **pr["params"])}
            errors = []
            doc._criterion(c, "$", errors)
            assert errors == [], (e, pr["label"], errors)


def test_a_kept_version_s_criteria_read_as_builder_criteria_of_the_same_definition():
    kept, mapped = set(), 0
    for n in (1, 2, 3, 4):
        for c in momentum.version(n)["selection"]["criteria"]:
            b = cat.as_builder(c)
            if b is None:
                kept.add(c["element"])
                continue
            mapped += 1
            for r in READINGS[::7]:
                mine, theirs = ev.judge(b, r), ev.judge(c, r)
                assert (mine.state, mine.value, mine.at_ms, mine.reason) == (theirs.state, theirs.value, theirs.at_ms, theirs.reason), c
    assert mapped >= 25 and kept == {"daily.change_24h", "daily.change_7d", "daily.relative_strength_24h_7d",
                                     "retired.market_cap", "retired.breakout_volume"}
    ema200 = {"element": "daily.close_vs_ema", "comparison": "closes_below", "values": [], "params": {"n": "200"}}
    assert cat.as_builder(ema200) == {"element": "m.close_vs_ema", "comparison": "closes_below", "values": [],
                                      "params": {"window": "1D", "n": "200"}}
    level = {"element": "level.key", "comparison": "closes_below", "values": [], "params": {"timeframe": "Monthly", "element": "prev_high"}}
    assert cat.as_builder(level)["params"] == {"candle": "4H", "level": "prev_high", "period": "Monthly"}


def test_replace_rewrites_one_criterion_whole(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    rsi = momentum.version(4)["selection"]["criteria"][1]
    out = e.edit(momentum.ID, {"op": "replace", "index": 1, "criterion": cat.as_builder(rsi)})
    #: A DRAFT ON ITS UNITS' CLOSES (timeframe mandate §6): each criterion with its role
    assert out["draft"]["selection"]["criteria"][1] == {"element": "m.rsi", "comparison": "between", "values": ["55", "75"],
                                                        "params": {"window": "1D"}, "role": "context"}
    extra = dict(cat.as_builder(rsi), note="dropped")                    # only the four parts and the role are written
    assert set(e.edit(momentum.ID, {"op": "replace", "index": 1, "criterion": extra})["draft"]["selection"]["criteria"][1]) == {
        "element", "comparison", "values", "params", "role"}
    with pytest.raises(ed.Refused):
        e.edit(momentum.ID, {"op": "replace", "index": 1, "criterion": {"element": "m.rsi", "comparison": "between",
                                                                        "values": ["55"], "params": {"window": "1D"}}})
