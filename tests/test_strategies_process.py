"""THE EDITOR'S PROCESS (mandate §3, lot 5): the preview it serves — a draft against its
base, a version alone, one at a time, the reference capital dated — and the dashboard's
forwarding of /api/strategies to it, the decisions' API untouched."""
from __future__ import annotations

import functools
import http.client
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import momentum, store
from tests.test_strategies_preview import NOW, contexts, oi_at, read

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "machine"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PROCESS = _load("strategy_editor")


@pytest.fixture
def root(tmp_path):
    store.seed(tmp_path)
    (tmp_path / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": "2026-10-02T10:00:00.000Z"}))
    return tmp_path


def test_a_draft_is_previewed_against_its_base_and_a_version_alone(root, monkeypatch):
    run = PROCESS.previewer(root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at)
    ed.Editor(root).edit(momentum.ID, {"op": "set", "index": 1, "values": ["70", "75"]})   # RSI 70 to 75
    out = run({"id": momentum.ID, "coins": ["AVAX"], "draft": True})
    avax = out["instruments"][0]
    assert not avax["selected"] and avax["first"] == "RSI out of band" and avax["base"]["selected"]
    assert out["capital"] == {"base": "reference", "amount": "500", "at": "2026-10-02T10:00:00.000Z"}
    out = run({"id": momentum.ID, "coins": ["AVAX"], "version": 4})
    assert out["instruments"][0]["selected"] and out["instruments"][0]["base"] is None
    assert out["instruments"][0]["plan"]["size_ref"] == "13.81"
    with pytest.raises(ed.Refused, match="no version 9"):
        run({"id": momentum.ID, "coins": ["AVAX"], "version": 9})


def test_one_preview_at_a_time(root, monkeypatch):
    import threading as th
    real_lock = th.Lock
    held = real_lock()
    monkeypatch.setattr(PROCESS.threading, "Lock", lambda: held)
    run = PROCESS.previewer(root, clock=lambda: NOW / 1000, read=read, contexts=contexts)
    held.acquire()
    try:
        with pytest.raises(ed.Refused, match="already running"):
            run({"id": momentum.ID, "coins": ["AVAX"], "version": 4})
    finally:
        held.release()


class _Echo(BaseHTTPRequestHandler):
    name = ""

    def log_message(self, *a):
        return

    def do_GET(self):
        data = json.dumps({"from": self.name, "path": self.path}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def _serve(handler):
    s = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def test_the_dashboard_forwards_strategies_to_the_editor_and_decisions_to_the_desk(tmp_path):
    dash = _load("dashboard_server")
    desk = _serve(type("Desk", (_Echo,), {"name": "desk"}))
    editor = _serve(type("Editor", (_Echo,), {"name": "editor"}))
    dash.Handler.api_port, dash.Handler.strategies_port = desk.server_address[1], editor.server_address[1]
    front = _serve(functools.partial(dash.Handler, directory=str(tmp_path)))
    try:
        def get(path):
            c = http.client.HTTPConnection("127.0.0.1", front.server_address[1], timeout=5)
            c.request("GET", path)
            return json.loads(c.getresponse().read())["from"]
        assert get("/api/strategies") == "editor" and get(f"/api/strategies/{momentum.ID}/draft") == "editor"
        assert get("/api/state?plan=x") == "desk"
        dash.Handler.strategies_port = None                              # without the flag: as before
        assert get("/api/strategies") == "desk"
    finally:
        for s in (front, desk, editor):
            s.shutdown()
