"""A PAGE READS EACH REGISTRY ONCE (Vincent, 2026-11-04; profiled on the VPS: SOL's view read the approval and trade
registries 17 times, 0.52 s of its 1.35 s, each time verifying the whole chain). Within a display's scope a registry
unchanged since it was read serves again; a line appended reads it afresh; outside the scope — a press — every read is
a full one."""
from __future__ import annotations

import collections

from openinterests.research.machine.l4 import registry
from tests.test_asset_page import _confirmed, scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _counting(monkeypatch):
    seen = collections.Counter()
    fresh = registry._read_fresh
    def counted(path):
        seen[str(registry.physical(path))] += 1
        return fresh(path)
    monkeypatch.setattr(registry, "_read_fresh", counted)
    return seen


def test_within_a_display_an_unchanged_registry_is_read_once(tmp_path, monkeypatch):
    path = tmp_path / "log.jsonl"
    w = registry.Writer(path)
    w.append({"event": "a"})
    seen = _counting(monkeypatch)
    key = str(registry.physical(path))
    with registry.shared_reads():
        first, again = registry.read(path), registry.read(path)
        assert first["lines"] == again["lines"] and seen[key] == 1
        w.append({"event": "b"})                                          # changed: read afresh
        assert len(registry.read(path)["lines"]) == 2 and seen[key] == 2
    registry.read(path)
    registry.read(path)
    assert seen[key] == 4                                                  # outside a display, every read is full


def test_a_position_s_view_reads_each_registry_once(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    seen = _counting(monkeypatch)
    s.desk.asset_view("AVAX")
    assert seen and max(seen.values()) == 1, dict(seen)


def test_a_press_reads_its_registries_in_full(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    s.desk.asset_view("AVAX")
    seen = _counting(monkeypatch)
    assert s.desk.approve_asset("AVAX")["ok"]
    assert sum(seen.values()) > 0                                          # never the page's copies
