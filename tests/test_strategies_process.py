"""THE EDITOR'S PROCESS (mandate §3, lot 5): the preview it serves — a draft against its
base, a version alone, one at a time, the reference capital dated — and the dashboard's
forwarding of /api/strategies to it, the decisions' API untouched."""
from __future__ import annotations

import functools
import http.client
import importlib.util
import json
import threading
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import momentum, store
from tests.test_strategies_preview import NOW, contexts, oi_at, read
from tests.profile_scene import allocated_at as _allocated_at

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
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    return tmp_path


def test_a_draft_is_previewed_against_its_base_and_a_version_alone(root, monkeypatch):
    run = PROCESS.previewer(root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at)
    ed.Editor(root).edit(momentum.ID, {"op": "set", "index": 1, "values": ["70", "75"]})   # RSI 70 to 75
    out = run({"id": momentum.ID, "coins": ["AVAX"], "draft": True})
    avax = out["instruments"][0]
    assert not avax["selected"] and avax["first"] == "RSI out of band" and avax["base"]["selected"]
    assert out["capital"] == {"reference": {"amount": "500", "at": "2026-10-02T10:00:00.000Z"}, "account": None}
    assert out["of"] == {"name": momentum.NAME, "version": 7, "draft": True, "from_version": 6, "base_version": 6}
    out = run({"id": momentum.ID, "coins": ["AVAX"], "version": 4})
    assert out["instruments"][0]["selected"] and out["instruments"][0]["base"] is None
    assert out["instruments"][0]["plan"]["size_ref"] == "13.81"
    assert out["of"] == {"name": momentum.NAME, "version": 4, "draft": False, "from_version": 3, "base_version": None}
    with pytest.raises(ed.Refused, match="no version 9"):
        run({"id": momentum.ID, "coins": ["AVAX"], "version": 9})
    out = run({"id": momentum.ID, "coins": ["AVAX", "DOGE"], "version": 4, "base": 3})      # the same instant, two versions
    assert out["of"]["base_version"] == 3 and [r["base"]["selected"] for r in out["instruments"]] == [True, False]
    with pytest.raises(ed.Refused, match="no version 7"):
        run({"id": momentum.ID, "coins": ["AVAX"], "version": 4, "base": 7})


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


def avax(coin, interval, start, end, pacer=None):
    from tests.test_strategies_levels import DAILY, FOUR
    return [c for c in (DAILY if interval == "1d" else FOUR) if start <= c["t"] <= end]


def test_the_level_picker_reads_the_mandate_s_avax_table_at_noon(root):
    from tests.test_strategies_levels import NOON, TABLE
    from openinterests.research.strategies import levels as lv
    run = PROCESS.matrix(root, clock=lambda: NOON / 1000, read=avax)
    out = run({"coin": "AVAX"})
    assert (out["coin"], out["at_ms"], out["names"]) == ("AVAX", NOON, lv.NAMES)
    for tf, row in TABLE.items():
        assert tuple(D(out["matrix"][tf][e]["value"]) for e in lv.ELEMENTS) == tuple(D(x) for x in row), tf
        assert all(isinstance(out["matrix"][tf][e]["value"], str) for e in lv.ELEMENTS)        # never a float
    weekly_high = out["matrix"]["Weekly"]["cur_high"]
    assert weekly_high["state"] == "evolving" and weekly_high["origin_ms"] == 1791244800000   # 6 Oct 2026
    assert out["matrix"]["Monthly"]["prev_low"]["period"] == list(lv.matrix(*(avax("AVAX", i, 0, NOON) for i in ("1d", "4h")),
                                                                            at_ms=NOON)["Monthly"]["prev_low"]["period"])
    assert out["history_from_ms"] == avax("AVAX", "1d", NOON - PROCESS.pv.DAILY_DAYS * PROCESS.pv.DAY, NOON)[0]["t"]
    json.dumps(out)                                                    # the wire carries it as is


def test_the_level_picker_names_what_it_cannot_decide_and_refuses_without_a_contract(root):
    from tests.test_strategies_levels import NOON

    def young(coin, interval, start, end, pacer=None):                   # listed ten days before noon
        return [c for c in avax(coin, interval, start, end) if c["t"] >= NOON - 10 * 86_400_000]
    out = PROCESS.matrix(root, clock=lambda: NOON / 1000, read=young)({"coin": "AVAX"})
    cell = out["matrix"]["Monthly"]["prev_high"]
    assert cell["state"] == "undecidable" and cell["reason"] and set(cell) == {"state", "reason"}
    with pytest.raises(ed.Refused, match="which contract"):
        PROCESS.matrix(root, read=avax)({})

    def gone(*a, **k):
        raise PROCESS.cd.Unavailable("no candles")
    with pytest.raises(ed.Refused, match="XYZ: candles not served"):
        PROCESS.matrix(root, read=gone)({"coin": "XYZ"})


def test_the_levels_route_answers_behind_the_press_header_only(root):
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root), levels=lambda body: {"coin": body["coin"]}))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        def post(headers):
            c = http.client.HTTPConnection("127.0.0.1", server.server_address[1])
            c.request("POST", "/api/strategies/levels", body=json.dumps({"coin": "AVAX"}),
                      headers={"Content-Type": "application/json", **headers})
            r = c.getresponse()
            return r.status, json.loads(r.read())
        assert post({}) == (403, {"say": "Refused."})
        assert post({ed.HEADER: "1"}) == (200, {"coin": "AVAX"})
    finally:
        server.shutdown()


def test_the_account_is_read_by_its_public_address_dated_or_not_at_all(root):
    from openinterests.research.momentum_breakout import trader
    asked, spent = [], []

    class Pacer:
        def spend(self, w):
            spent.append(w)

    def post(body):
        asked.append(body)
        return {"marginSummary": {"accountValue": "90.6"}, "withdrawable": "90.60"}
    assert PROCESS.account(root, post=post) is None and asked == []                 # no trader state: no read
    state = trader.paths(root)["state"]
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"account": "0xabc"}))
    got = PROCESS.account(root, post=post, pacer=Pacer(), clock=lambda: NOW / 1000)
    assert got == {"value": "90.6", "withdrawable": "90.60", "at_ms": NOW, "network": "Testnet"}
    assert asked == [{"type": "clearinghouseState", "user": "0xabc"}] and spent == [2]

    def down(body):
        raise OSError("unreachable")
    assert PROCESS.account(root, post=down) is None
    assert PROCESS.account(root, post=lambda b: {"marginSummary": {}}) is None
    state.write_text(json.dumps({"account": None}))
    assert PROCESS.account(root, post=post) is None and len(asked) == 1           # no address: no read


def test_a_plan_preview_reads_the_account_and_a_watch_does_not(root):
    reads = []
    acct = lambda: reads.append(1) or {"value": "90.60", "withdrawable": "90.60", "at_ms": NOW, "network": "Testnet"}  # noqa: E731
    run = PROCESS.previewer(root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at, acct=acct)
    out = run({"id": momentum.ID, "coins": ["AVAX"], "version": 4})
    assert reads == [1] and out["capital"]["account"]["value"] == "90.60"
    assert ["On the account", "$0.91"] == next(r for r in out["instruments"][0]["plan_rows"] if r[0] == "On the account")[:2]
    ed.Editor(root).edit(momentum.ID, {"op": "result", "kind": "watch", "template": {}})
    out = run({"id": momentum.ID, "coins": ["AVAX"], "draft": True})
    assert reads == [1] and out["capital"]["account"] is None and "plan_rows" not in out["instruments"][0]


def test_every_page_is_revalidated_never_shown_from_an_old_copy(tmp_path):
    """Vincent, 2026-10-10: the Strategies list showed states of an older copy — the server sent
    Last-Modified and no Cache-Control, so a browser could reuse its copy without asking."""
    dash = _load("dashboard_server")
    #: A PAGE OF PORTFOLIO (the Playbook, sent on to Library since the Strategies › Ideas mandate §4, was this one)
    (tmp_path / "portfolio" / "journal").mkdir(parents=True)
    (tmp_path / "portfolio" / "journal" / "index.html").write_text("<p>list</p>")
    front = _serve(functools.partial(dash.Handler, directory=str(tmp_path)))
    try:
        c = http.client.HTTPConnection("127.0.0.1", front.server_address[1], timeout=5)
        c.request("GET", "/portfolio/journal/")
        r = c.getresponse()
        r.read()
        assert r.status == 200 and r.getheader("Cache-Control") == "no-cache"
    finally:
        front.shutdown()
