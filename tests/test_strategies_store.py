"""THE STRATEGY STORE (mandate §4, §8.6): immutable versions with their sha256, one draft
per strategy resumed after closing, no version on an unchanged save, Momentum exported
once, and the running version the engine's, never the store's."""
from __future__ import annotations

import copy

import pytest

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum, store

NOW = "2026-10-08T09:00:00.000Z"


def seeded(tmp_path):
    assert store.seed(tmp_path) == [1, 2, 3, 4]
    return tmp_path


def test_momentum_is_exported_once_with_its_fingerprints(tmp_path):
    root = seeded(tmp_path)
    assert store.seed(root) == []                                   # nothing rewritten
    vs = store.versions(root, momentum.ID)
    assert [v["version"] for v in vs] == [1, 2, 3, 4]
    assert all(v["sha256"] == doc.fingerprint(v) for v in vs)
    assert store.strategies(root) == [{"id": momentum.ID, "name": momentum.NAME,
                                       "created_at": momentum.DATES[1]}]


def test_editing_v4_gives_a_draft_resumed_after_closing_then_v5_never_a_rewrite(tmp_path):
    root = seeded(tmp_path)
    before = {p.name: p.read_bytes() for p in (root / "strategies" / momentum.ID).glob("v*.json")}
    rules = doc.rules(store.load(root, momentum.ID, 4))
    rules["selection"]["criteria"][1]["values"] = ["55", "70"]      # the RSI band
    store.edit(root, momentum.ID, rules=rules, now=NOW)
    resumed = store.draft(root, momentum.ID)                        # read back from its file
    assert resumed["version"] == 5 and resumed["from_version"] == 4
    v5 = store.save(root, momentum.ID, now=NOW)
    assert (v5["version"], v5["from_version"], v5["sha256"]) == (5, 4, doc.fingerprint(v5))
    assert store.draft(root, momentum.ID) is None
    assert {p.name: p.read_bytes() for p in (root / "strategies" / momentum.ID).glob("v*.json")
            if p.name != "v5.json"} == before
    assert store.RUNNING == {momentum.ID: 4}                        # saving never runs it


def test_an_unchanged_save_writes_no_version(tmp_path):
    root = seeded(tmp_path)
    store.edit(root, momentum.ID, rules=doc.rules(store.load(root, momentum.ID, 4)), now=NOW)
    assert store.save(root, momentum.ID, now=NOW)["version"] == 4
    assert len(store.versions(root, momentum.ID)) == 4 and store.draft(root, momentum.ID) is None


def test_an_editor_never_writes_a_retired_element(tmp_path):
    root = seeded(tmp_path)
    with pytest.raises(store.StoreRefusal, match="retired"):
        store.edit(root, momentum.ID, rules=doc.rules(store.load(root, momentum.ID, 2)), now=NOW)
    assert store.draft(root, momentum.ID) is None


def test_a_new_watch_strategy_is_a_draft_until_its_first_save(tmp_path):
    root = seeded(tmp_path)
    rules = copy.deepcopy(doc.rules(store.load(root, momentum.ID, 4)))
    rules["result"] = {"kind": "watch", "template": {}}
    rules["selection"]["criteria"] = rules["selection"]["criteria"][:3]
    store.create(root, ident="rsi-watch", name="RSI watch", rules=rules, now=NOW)
    assert store.versions(root, "rsi-watch") == [] and store.draft(root, "rsi-watch")["version"] == 1
    v1 = store.save(root, "rsi-watch", now=NOW)
    assert (v1["version"], v1["from_version"], v1["result"]["kind"]) == (1, None, "watch")
    with pytest.raises(store.StoreRefusal, match="already exists"):
        store.create(root, ident="rsi-watch", name="Again", rules=rules, now=NOW)


def test_a_version_is_never_rewritten_and_ids_are_checked(tmp_path):
    root = seeded(tmp_path)
    with pytest.raises(store.StoreRefusal, match="never rewritten"):
        store._write(root / "strategies" / momentum.ID / "v4.json", {}, new=True)
    for bad in ("X", "a", "with space", "-lead"):
        with pytest.raises(store.StoreRefusal, match="strategy id"):
            store.versions(root, bad)


def test_an_id_that_names_a_page_or_a_route_is_refused(tmp_path):
    rules = {"selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"}, "criteria": []},
             "result": {"kind": "watch", "template": {}}, "risk": momentum.version(4)["risk"], "clock": "4h-close"}
    for ident in ("edit", "new", "preview", "levels"):
        with pytest.raises(store.StoreRefusal, match="reserved"):
            store.create(tmp_path, ident=ident, name="Taken", rules=rules, now=NOW)
    assert not (tmp_path / store.ROOT_NAME).exists()
