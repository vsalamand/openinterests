"""THE UNIVERSE (Strategy Builder v3 mandate §1, §4.3): every market, or only a list; a market
outside it fails the universe verdict with its reason; a document without the list judges as
before (its fingerprint unchanged); a name Hyperliquid does not serve is named at preview."""
from __future__ import annotations

from openinterests.ideas.strategies import (document as doc, editor as ed, evaluate as ev, momentum, preview, store,
                                            words)
from tests.test_strategies_preview import NOW, contexts, oi_at, read


def with_allow(allow):
    v4 = momentum.version(4)
    return dict(v4, selection=dict(v4["selection"], universe=dict(v4["selection"]["universe"], allow=allow)))


def test_a_market_outside_the_list_fails_the_universe_with_its_reason(tmp_path):
    out = preview.run(with_allow(["AVAX", "SOL"]), ["AVAX", "DOGE"], root=tmp_path, now_ms=NOW, read=read,
                      contexts=contexts, oi_at=oi_at)
    rows = {r["coin"]: r for r in out["instruments"]}
    assert rows["DOGE"]["first"] == "not in the strategy's list of markets" and not rows["DOGE"]["selected"]
    assert rows["AVAX"]["selected"]                                    # in the list: judged as before
    plain = preview.run(momentum.version(4), ["AVAX", "DOGE"], root=tmp_path, now_ms=NOW, read=read,
                        contexts=contexts, oi_at=oi_at)
    assert [r["first"] for r in plain["instruments"]][1] == "RSI out of band"   # without the list: as before


def test_the_list_is_optional_validated_and_said():
    assert doc.validate({k: v for k, v in with_allow(["AVAX", "xyz:AMD"]).items() if k != "sha256"}) == []
    for bad in ([], ["AVAX", "AVAX"], [" AVAX"], [""]):
        assert "$.selection.universe.allow: a non-empty list of distinct market names" in doc.validate(with_allow(bad)), bad
    assert words.universe(with_allow(["AVAX", "SOL"]))[2] == "over $5M · only 2 markets: AVAX, SOL"
    assert "allow" not in momentum.version(4)["selection"]["universe"]           # saved versions: no key, every market


def test_the_editor_sets_and_clears_the_list(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.edit(momentum.ID, {"op": "universe", "field": "allow", "value": ["avax", "xyz:AMD", "avax", " sol "]})
    assert store.draft(tmp_path, momentum.ID)["selection"]["universe"]["allow"] == ["AVAX", "xyz:AMD", "SOL"]
    e.edit(momentum.ID, {"op": "universe", "field": "allow", "value": None})
    assert "allow" not in store.draft(tmp_path, momentum.ID)["selection"]["universe"]


def test_a_name_hyperliquid_does_not_serve_is_named(tmp_path):
    out = preview.run(with_allow(["AVAX", "NOPE"]), ["AVAX", "NOPE"], root=tmp_path, now_ms=NOW, read=read,
                      contexts=contexts, oi_at=oi_at)
    nope = next(r for r in out["instruments"] if r["coin"] == "NOPE")
    assert nope["first"] == "NOPE is not a Hyperliquid market name" and not nope["selected"]
