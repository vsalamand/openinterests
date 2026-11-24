"""THE EDITOR (mandate §1.3–§1.5): small operations on a strategy's one draft, validated as
an editor's, saved as the next version or discarded; and its JSON API, every write behind
the dashboard's press header."""
from __future__ import annotations

import http.client
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.ideas.strategies import document as doc
from openinterests.ideas.strategies import editor as ed
from openinterests.ideas.strategies import momentum, store
from tests.momentum_register import in_service

T0 = 1791400000.0
LEVEL = {"element": "level.key", "params": {"timeframe": "Monthly", "element": "prev_high"},
         "comparison": "closes_below", "values": []}


@pytest.fixture
def editor(tmp_path):
    store.seed(tmp_path)
    in_service(tmp_path)                                    # Momentum's v6, as production's register begins
    return ed.Editor(tmp_path, clock=lambda: T0)


def test_the_mock_up_s_draft_rsi_band_changed_and_a_level_added_then_saved_as_v7(editor):
    d = editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["50", "75"]})["draft"]
    assert (d["version"], d["from_version"]) == (7, 6)              # from the version in service, v6
    d = editor.edit(momentum.ID, {"op": "add", "criterion": LEVEL})["draft"]
    assert d["selection"]["criteria"][1]["values"] == ["50", "75"]          # built on the draft
    assert d["selection"]["criteria"][-1]["element"] == "level.key"
    v = editor.save(momentum.ID)["version"]
    assert v["version"] == 7 and len(v["selection"]["criteria"]) == 10
    assert editor.draft(momentum.ID)["draft"] is None and store.running(editor.root)[momentum.ID] == 6


def test_every_operation_is_judged_as_an_editor_s_nothing_outside_is_written(editor):
    with pytest.raises(ed.Refused, match="Risk per plan"):
        editor.edit(momentum.ID, {"op": "risk", "field": "risk_per_plan", "value": "-0.05"})
    with pytest.raises(ed.Refused, match="not in the catalogue"):
        editor.edit(momentum.ID, {"op": "add", "criterion": dict(LEVEL, element="daily.vwap")})
    #: THE STRUCTURE TAKEN OUT of a draft on its units' closes (timeframe mandate): said before, the setup incomplete
    got = editor.edit(momentum.ID, {"op": "remove", "index": 4, "dry": True})
    assert got["dry"] and "A-B-C no longer in the setup" in got["changed"]
    assert got["incomplete"] == "a signal needs at least one Setup criterion"
    with pytest.raises(ed.Refused, match="malformed"):
        editor.edit(momentum.ID, {"op": "set", "index": 99, "values": []})
    with pytest.raises(ed.Refused, match="'leverage' is not a risk rule"):
        editor.edit(momentum.ID, {"op": "risk", "field": "leverage", "value": "10"})
    with pytest.raises(ed.Refused, match="unknown operation"):
        editor.edit(momentum.ID, {"op": "activate"})
    assert editor.draft(momentum.ID)["draft"] is None                        # nothing written


def test_a_watch_needs_no_structure_and_moves_keep_the_order(editor):
    editor.edit(momentum.ID, {"op": "result", "kind": "watch", "template": {}})
    d = editor.edit(momentum.ID, {"op": "remove", "index": 4})["draft"]
    assert d["result"]["kind"] == "watch" and all(c["element"] != "4h.structure_abc" for c in d["selection"]["criteria"])
    d = editor.edit(momentum.ID, {"op": "move", "index": 0, "to": 2})["draft"]
    assert [c["element"] for c in d["selection"]["criteria"]][:3] == ["daily.rsi", "daily.adx", "daily.close_vs_ema"]
    assert editor.discard(momentum.ID) == {"discarded": True} and editor.draft(momentum.ID)["draft"] is None


def test_a_new_strategy_starts_as_a_composed_plan_draft(editor):
    """Builder v3 §8.7: every new strategy aims at a trade plan — composed, from the
    exploration defaults; never a Watchlist. On its units' closes (timeframe mandate §6)."""
    from openinterests.ideas.strategies import configuration
    d = editor.create("rsi-cvd-divergence", "RSI · CVD divergence 4h")["draft"]
    assert (d["version"], d["result"]["kind"], d["selection"]["criteria"]) == (1, "plan:composed", [])
    assert d["result"]["composition"] == configuration.DEFAULTS and doc.last_closed(d)
    assert {s["id"]: s["draft"] for s in editor.catalogue()["strategies"]} == {
        momentum.ID: False, "rsi-cvd-divergence": True}


def _call(port, method, path, body=None, header=True, extra=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    data = json.dumps(body).encode() if body is not None else None
    c.request(method, path, body=data, headers={"Content-Type": "application/json",
                                                **({ed.HEADER: "1"} if header else {}), **(extra or {})})
    r = c.getresponse()
    return r.status, json.loads(r.read())


def test_the_api_reads_openly_and_writes_only_behind_the_press_header(editor):
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(editor))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        assert _call(port, "GET", "/api/strategies")[1]["strategies"][0]["running"] == 6
        assert _call(port, "POST", f"/api/strategies/{momentum.ID}/edit",
                     {"op": "set", "index": 1, "values": ["50", "75"]}, header=False)[0] == 403
        assert editor.draft(momentum.ID)["draft"] is None
        code, out = _call(port, "POST", f"/api/strategies/{momentum.ID}/edit", {"op": "set", "index": 1, "values": ["50", "75"]})
        assert code == 200 and out["draft"]["version"] == 7
        assert _call(port, "POST", f"/api/strategies/{momentum.ID}/edit", {"op": "risk", "field": "stop_max", "value": "1.5"})[0] == 422
        assert _call(port, "POST", f"/api/strategies/{momentum.ID}/launch", {})[0] == 404    # activation: test_strategies_activation
        assert _call(port, "POST", f"/api/strategies/{momentum.ID}/save", {})[1]["version"]["version"] == 7
    finally:
        server.shutdown()


def test_a_refusal_names_the_criterion_never_the_document_s_structure(editor):
    """UX review 2026-10-09 (and ChatGPT's): « Not saved: $.selection.criteria[1].values: a list of
    decimal strings » named the document, not what to fix."""
    with pytest.raises(ed.Refused) as got:
        editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["fifty", "75"]})
    assert str(got.value) == "RSI 14: enter a number"
    with pytest.raises(ed.Refused) as got:
        editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["75", "55"]})
    assert str(got.value) == "RSI 14: the lower bound first"
    with pytest.raises(ed.Refused) as got:
        editor.edit(momentum.ID, {"op": "risk", "field": "risk_per_plan", "value": "-0.05"})
    assert "$" not in str(got.value) and str(got.value).startswith("Risk per plan: ")


def test_a_manual_trade_s_assisted_prices_are_the_editor_s_route_behind_the_press_header(editor):
    """Manual trade process, lot 2b: the asset page asks the editor's process, never the order path, for its assisted
    prices (`manual_assist`) — read only, behind the same header as every POST."""
    asked = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(editor, assisted=lambda b: asked.append(b) or {"entry": []}))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        assert _call(port, "POST", "/api/strategies/assisted", {"coin": "AVAX", "unit": "4h"}, header=False)[0] == 403
        assert _call(port, "POST", "/api/strategies/assisted", {"coin": "AVAX", "unit": "4h"}) == (200, {"entry": []})
        assert asked == [{"coin": "AVAX", "unit": "4h"}]
    finally:
        server.shutdown()


def test_the_assisted_prices_profiler_answers_the_machine_itself_only(editor):
    """THE PROFILER, AN OPERATOR'S SWITCH (amendment 3.7: the route is open to anyone, no password in front of the app):
    `profile` in the body from the public door (Caddy sets X-Forwarded-For, the dashboard passes it on) never reaches
    the profiled service — the prices answered as ever; from the machine itself (the tunnel, a check), it does."""
    asked = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(editor, assisted=lambda b: asked.append(b) or {"entry": []}))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    try:
        for forwarded in ("203.0.113.7", "198.51.100.2, 203.0.113.7"):
            assert _call(port, "POST", "/api/strategies/assisted", {"coin": "AVAX", "unit": "4h", "profile": True},
                         extra={"X-Forwarded-For": forwarded}) == (200, {"entry": []})
        assert _call(port, "POST", "/api/strategies/assisted", {"coin": "AVAX", "unit": "4h", "profile": True}) \
            == (200, {"entry": []})
        assert asked == [{"coin": "AVAX", "unit": "4h"}] * 2 + [{"coin": "AVAX", "unit": "4h", "profile": True}]
    finally:
        server.shutdown()
