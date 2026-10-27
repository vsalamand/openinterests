"""A PREVIEW ATTACHED TO WHAT IT SIMULATED (Strategy Builder v2 mandate §2.3, §7.4): the last
preview is kept with the document's fingerprint, its sample and its instants; an edit
leaves it shown and outdated, said why; a Save of other rules leaves it outdated — never presented
as that version's result —, a Save of the very rules it ran keeps it fresh (consolidated review of
the Playbook v15); a new run replaces it. An instrument with a criterion configured
but not computed is incomplete, never selected."""
from __future__ import annotations

import http.client
import json
import threading
from http.server import ThreadingHTTPServer

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import momentum, registry, store
from tests.test_strategies_preview import NOW, contexts, oi_at, read
from tests.test_strategies_process import PROCESS


def run(root, **body):
    return PROCESS.previewer(root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at,
                             acct=lambda: None)({"id": momentum.ID, "coins": ["AVAX", "DOGE"], **body})


def test_an_edit_and_a_save_leave_the_preview_outdated_until_a_new_run(tmp_path):
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    assert store.preview_state(tmp_path, momentum.ID) == {"preview": None, "fresh": False, "stale": None}
    e.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})
    run(tmp_path, draft=True)
    st = store.preview_state(tmp_path, momentum.ID)
    snap = st["preview"]
    assert st["fresh"] and snap["on"] == "draft" and snap["coins"] == ["AVAX", "DOGE"]
    assert snap["fingerprint"] == doc.fingerprint(store.draft(tmp_path, momentum.ID)) and snap["at_ms"] == NOW
    assert [r["coin"] for r in snap["result"]["instruments"]] == ["AVAX", "DOGE"]
    e.edit(momentum.ID, {"op": "set", "index": 1, "values": ["60", "75"]})
    st = store.preview_state(tmp_path, momentum.ID)
    assert (st["fresh"], st["stale"], st["preview"]) == (False, "the settings changed after this simulation", snap)
    e.save(momentum.ID)
    assert store.preview_state(tmp_path, momentum.ID)["stale"] == (
        "the draft was saved or discarded after it; v7 was never simulated as such")
    run(tmp_path, version=7)
    st = store.preview_state(tmp_path, momentum.ID)
    assert st["fresh"] and st["preview"]["on"] == "v7"
    e.edit(momentum.ID, {"op": "set", "index": 1, "values": ["65", "75"]})
    assert store.preview_state(tmp_path, momentum.ID)["stale"] == "the draft changed after this simulation of v7"
    e.discard(momentum.ID)
    assert store.preview_state(tmp_path, momentum.ID)["fresh"]


def test_an_instrument_with_a_criterion_not_computed_is_incomplete(tmp_path, monkeypatch):
    store.seed(tmp_path)
    monkeypatch.setattr(registry, "DIRECT", registry.DIRECT - {("m.oi_change", "1h")})
    ed.Editor(tmp_path).edit(momentum.ID, {"op": "add", "criterion": {
        "element": "m.oi_change", "comparison": "rising", "values": [], "params": {"window": "1h"}}})
    out = run(tmp_path, draft=True)
    assert all(r["incomplete"] and not r["selected"] for r in out["instruments"])
    out = run(tmp_path, version=6)
    assert not any(r["incomplete"] for r in out["instruments"])


def test_the_api_reads_the_last_preview_openly(tmp_path):
    store.seed(tmp_path)
    run(tmp_path, version=6)
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1])
        c.request("GET", f"/api/strategies/{momentum.ID}/preview")
        r = c.getresponse()
        body = json.loads(r.read())
        assert r.status == 200 and body["fresh"] and body["preview"]["on"] == "v6"
    finally:
        server.shutdown()


def test_a_version_s_preview_is_outdated_once_a_newer_version_is_saved(tmp_path):
    store.seed(tmp_path)
    run(tmp_path, version=6)
    e = ed.Editor(tmp_path)
    e.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})
    e.save(momentum.ID)
    assert store.preview_state(tmp_path, momentum.ID)["stale"] == "v7 was saved after it"


def test_a_draft_s_preview_saved_as_it_ran_stays_fresh(tmp_path):
    """Consolidated review of the Playbook v15: « outdated » right after Save, nothing changed since the run."""
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})
    run(tmp_path, draft=True)
    e.save(momentum.ID)
    st = store.preview_state(tmp_path, momentum.ID)
    assert st["fresh"] and st["stale"] is None and st["preview"]["on"] == "draft"
