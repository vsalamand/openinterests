"""INACTIVE CRITERIA (Strategy Builder v3 mandate §8.3 choice B, §4.6): unchecked, a criterion
keeps its settings in the draft, gives no verdict and blocks nothing, and reads « off »;
checked again it is the same criterion; only `enabled: false` is ever written, so a version
saved before keeps its fingerprint; rewriting an inactive one keeps it inactive."""
from __future__ import annotations

from openinterests.ideas.strategies import (document as doc, editor as ed, evaluate as ev, momentum, preview, store,
                                            words)
from tests.test_strategies_preview import NOW, contexts, oi_at, read


def test_an_inactive_criterion_is_kept_not_judged_and_blocks_nothing(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.edit(momentum.ID, {"op": "set", "index": 1, "values": ["90", "95"]})     # RSI 90–95: DOGE and AVAX fail it
    d = store.draft(tmp_path, momentum.ID)
    before = d["selection"]["criteria"][1]
    e.edit(momentum.ID, {"op": "toggle", "index": 1, "enabled": False})
    d = store.draft(tmp_path, momentum.ID)
    assert d["selection"]["criteria"][1] == dict(before, enabled=False)
    out = preview.run(d, ["AVAX"], root=tmp_path, now_ms=NOW, read=read, contexts=contexts, oi_at=oi_at)
    avax = out["instruments"][0]
    assert avax["selected"] and avax["verdicts"][2]["state"] == ev.OFF
    assert words.criterion(d["selection"]["criteria"][1])[2].endswith(" · off")
    e.edit(momentum.ID, {"op": "replace", "index": 1, "criterion": dict(before, values=["91", "95"])})
    assert store.draft(tmp_path, momentum.ID)["selection"]["criteria"][1]["enabled"] is False   # still off
    e.edit(momentum.ID, {"op": "toggle", "index": 1, "enabled": True})
    c = store.draft(tmp_path, momentum.ID)["selection"]["criteria"][1]
    assert "enabled" not in c and c["values"] == ["91", "95"]


def test_only_false_is_written_and_saved_versions_are_unchanged():
    v4 = momentum.version(4)
    bad = dict(v4, selection=dict(v4["selection"], criteria=[dict(v4["selection"]["criteria"][0], enabled=True)]
                                  + v4["selection"]["criteria"][1:]))
    assert "$.selection.criteria[0].enabled: only false is written; absent means on" in doc.validate(bad)
    assert not any("enabled" in c for v in (1, 2, 3, 4) for c in momentum.version(v)["selection"]["criteria"])
