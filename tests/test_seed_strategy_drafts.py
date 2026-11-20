"""THE ELEVEN CONFIGURATIONS AS INACTIVE DRAFTS IN THE STRATEGIES LIST (Vincent, 2026-10-15): a one-shot, idempotent
script creates each configuration of docs/strategies/configs/ as a DRAFT through `store.create` — only when no
strategy holds its id or its name; never a « -2 » duplicate, never an existing draft or version overwritten, no
version written, nothing observed or activated. Vincent opens, edits and saves each himself."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from openinterests.research.strategies import momentum, store
from openinterests.app import strategy_pages as pages
from openinterests.research.strategies import document as doc
from tests.test_strategies_initial_configurations import CONFIGS, EXPECTED

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "machine" / "seed_strategy_drafts.py"
NOW = "2026-10-15T12:00:00.000Z"


def _mod():
    spec = importlib.util.spec_from_file_location("seed_strategy_drafts", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


FILES = {p.stem: json.loads(p.read_text()) for p in CONFIGS.glob("*.json")}
IDS = sorted(f["id"] for f in FILES.values())


def _created(out):
    return sorted(i for i, what in out if what == "created")


def _quiet(root, ident):
    assert store.versions(root, ident) == []
    assert ident not in store.running(root) and ident not in store.observed(root)


def test_eleven_drafts_on_an_empty_store_inactive_unobserved_with_the_file_s_rules(tmp_path):
    out = _mod().seed(tmp_path, now=NOW)
    assert _created(out) == IDS and len(FILES) == len(EXPECTED) == 11
    for f in FILES.values():
        d = store.draft(tmp_path, f["id"])
        assert doc.rules(d) == doc.rules(f) and d["name"] == f["name"] and d["version"] == 1
        _quiet(tmp_path, f["id"])
    assert not store._register_path(tmp_path).exists()                 # no activation, no observation recorded
    #: MOMENTUM IS NEVER EXPORTED by the script (timeframe mandate §5, lot 6): production's store holds its versions
    #: already — an empty store gets the eleven drafts alone, nothing in service
    assert sorted(s["id"] for s in store.strategies(tmp_path)) == IDS and store.versions(tmp_path, momentum.ID) == []
    assert store.running(tmp_path) == {}
    html = pages.catalogue(tmp_path)
    assert all(f["name"] in html for f in FILES.values()) and "Momentum Breakout Swing" not in html


def test_a_second_run_creates_nothing(tmp_path):
    m = _mod()
    m.seed(tmp_path, now=NOW)
    before = {i: store.draft(tmp_path, i) for i in IDS}
    out = m.seed(tmp_path, now="2026-10-16T00:00:00.000Z")
    assert _created(out) == [] and sorted(i for i, _ in out) == IDS
    assert {i: store.draft(tmp_path, i) for i in IDS} == before
    assert len(store.strategies(tmp_path)) == 11                        # the eleven, no « -2 »


def test_an_existing_draft_or_version_is_left_untouched_and_not_duplicated(tmp_path):
    store.seed(tmp_path)
    one = FILES["1-long-breakout-after-consolidation"]
    four = FILES["4-long-rejected-breakout"]
    # Vincent's own edited draft of 1 Long, and a saved version of 4 Long under another name
    store.create(tmp_path, ident=one["id"], name=one["name"], rules=dict(one, clock="session-openings"), now=NOW)
    mine = store.draft(tmp_path, one["id"])
    store.create(tmp_path, ident=four["id"], name="My rejected breakout", rules=four, now=NOW)
    v = store.save(tmp_path, four["id"], now=NOW)
    # a strategy under another id holding a configuration's name is that configuration too
    six = FILES["6b-short-deleveraging-sweep"]
    store.create(tmp_path, ident="my-sweep", name=six["name"], rules=six, now=NOW)
    out = dict(_mod().seed(tmp_path, now=NOW))
    assert out[one["id"]].startswith("skipped") and out[four["id"]].startswith("skipped")
    assert out[six["id"]].startswith("skipped")
    assert store.draft(tmp_path, one["id"]) == mine                     # never overwritten
    assert store.versions(tmp_path, four["id"]) == [v] and store.draft(tmp_path, four["id"]) is None
    assert not any(s["id"].endswith("-2") for s in store.strategies(tmp_path))
    assert len(_created(out.items())) == 8


def test_the_command_line_prints_what_it_did(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(tmp_path))
    m = _mod()
    assert m.main([]) == 0
    first = capsys.readouterr().out
    assert first.count("created") == 11 and "pullback-trend-long" in first
    assert m.main([]) == 0
    assert capsys.readouterr().out.count("skipped") == 11
