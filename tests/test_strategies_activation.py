"""LOT 1 OF THE ACTIVATION MANDATE (docs/machine/STRATEGY-ACTIVATION-MANDATE.md §2.1): an
append-only register of activations; « in service » read from it, never from a constant;
activation binds the latest saved version and its fingerprint; refused on a strategy never
saved, without a plan, archived, or needing a clock faster than the 4h close; Momentum is a
strategy like the others."""
from __future__ import annotations

import copy

import pytest

from openinterests.research.strategies import composition
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import momentum, store
from tests.momentum_register import in_service

NOW = "2026-10-09T15:00:00.000Z"


@pytest.fixture
def root(tmp_path):
    store.seed(tmp_path)
    #: Momentum's v6 in service, as production's register begins (timeframe mandate §5, lot 6)
    in_service(tmp_path)
    return tmp_path


def saved(root, ident, mutate=None, *, before=False):
    """A strategy's first version: on its units' closes, an RSI as Context and its 4H signal's Setup a breakout — or,
    `before`, a version written before the timeframe mandate (the 4h clock, its composition of then), as the store
    keeps them: the editor writes none any more."""
    e = ed.Editor(root)
    e.create(ident, ident.capitalize())
    rules = doc.rules(store.draft(root, ident))
    rules["selection"]["criteria"] = [{"element": "m.rsi", "params": {"window": "4h"}, "comparison": "above",
                                       "values": ["70"], **({} if before else {"role": "context"})}]
    if not before:
        rules["selection"]["criteria"].append({"element": "m.breakout_high", "params": {"window": "4h", "n": "20"},
                                               "comparison": "closes_above", "values": [], "role": "setup"})
    if before:
        rules["clock"] = "4h-close"
        rules["result"] = {"kind": "plan:composed", "template": {}, "composition": copy.deepcopy(composition.DEFAULTS)}
    if mutate:
        mutate(rules)
    store.edit(root, ident, rules=rules, now=NOW)
    return store.save(root, ident, now=NOW)


def test_an_empty_register_puts_nothing_in_service_and_momentum_v6_runs_from_its_line(tmp_path):
    """Timeframe mandate §5, lot 6: the register alone says what is in service — no constant stands for Momentum's
    v6 before any entry; its line, the register's first, puts it in service."""
    from openinterests.research import activations
    store.seed(tmp_path)
    assert not hasattr(activations, "IN_SERVICE_BEFORE_THE_REGISTER") and not hasattr(store, "IN_SERVICE_BEFORE_THE_REGISTER")
    assert store.running(tmp_path) == {} and store.register(tmp_path) == []
    in_service(tmp_path)
    assert store.running(tmp_path) == {momentum.ID: 6} and [e["via"] for e in store.register(tmp_path)] == [
        "in service before the register"]


def test_activation_binds_the_latest_saved_version_and_its_fingerprint(root):
    v1 = saved(root, "fade")
    store.activate(root, "fade", now=NOW)
    assert store.running(root) == {momentum.ID: 6, "fade": 1}
    entry = store.register(root)[-1]
    assert (entry["strategy"], entry["version"], entry["sha256"], entry["event"], entry["by"], entry["via"]) == (
        "fade", 1, doc.fingerprint(v1), "activate", "Vincent", "builder")
    #: an edit after activation is a draft, then a new version: the activated one keeps running
    rules = doc.rules(store.load(root, "fade", 1))
    rules["selection"]["criteria"][0]["values"] = ["75"]
    store.edit(root, "fade", rules=rules, now=NOW)
    store.save(root, "fade", now=NOW)
    assert store.running(root)["fade"] == 1
    store.activate(root, "fade", now=NOW)
    assert store.running(root)["fade"] == 2


def test_deactivation_and_momentum_like_any_strategy(root):
    store.deactivate(root, momentum.ID, now=NOW)
    assert momentum.ID not in store.running(root)
    store.archive(root, momentum.ID, now=NOW)                       # inactive: archivable
    store.restore(root, momentum.ID)
    store.activate(root, momentum.ID, now=NOW)
    assert store.running(root) == {momentum.ID: 6}
    with pytest.raises(store.StoreRefusal, match="active"):
        store.archive(root, momentum.ID, now=NOW)                   # active: deactivate first


@pytest.mark.parametrize("why, mutate", [
    ("a criterion on 1h", lambda r: r["selection"]["criteria"].append(
        {"element": "m.rsi", "params": {"window": "1h"}, "comparison": "above", "values": ["60"]})),
    ("a signal candle on 1h", lambda r: r["result"]["composition"]["entry"].update(timeframe="1h")),
    ("a level on the 1H candle", lambda r: r["selection"]["criteria"].append(
        {"element": "level.condition", "params": {"candle": "1H", "level": "prev_high", "period": "Daily"},
         "comparison": "closes_above", "values": []})),
])
def test_a_clock_faster_than_the_4h_close_is_refused(root, why, mutate):
    """A VERSION BEFORE keeps the 4h clock's guard; one on its units' closes is judged by the hourly engine."""
    saved(root, "fast", mutate, before=True)
    with pytest.raises(store.StoreRefusal, match="the 4h close"):
        store.activate(root, "fast", now=NOW)
    assert "fast" not in store.running(root)


def test_a_paused_fast_criterion_does_not_block(root):
    def mutate(r):
        r["selection"]["criteria"].append({"element": "m.rsi", "params": {"window": "1h"}, "comparison": "above",
                                           "values": ["60"], "enabled": False})
    saved(root, "paused", mutate, before=True)
    store.activate(root, "paused", now=NOW)
    assert "paused" in store.running(root)


def test_never_saved_without_a_plan_or_archived_is_refused(root):
    ed.Editor(root).create("unsaved", "Unsaved")
    with pytest.raises(store.StoreRefusal, match="Save first"):
        store.activate(root, "unsaved", now=NOW)
    saved(root, "watch", lambda r: r.update(result={"kind": "watch", "template": {}}))
    with pytest.raises(store.StoreRefusal, match="no plan"):
        store.activate(root, "watch", now=NOW)
    saved(root, "shelf")
    store.archive(root, "shelf", now=NOW)
    with pytest.raises(store.StoreRefusal, match="archived"):
        store.activate(root, "shelf", now=NOW)


def test_the_editor_api_activates_behind_the_press_header(root):
    import http.client
    import json
    import threading
    from http.server import ThreadingHTTPServer
    saved(root, "fade")
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def call(path, header=True):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("POST", path, "{}", {"Content-Type": "application/json", **({"X-OI-Decide": "1"} if header else {})})
        r = c.getresponse()
        return r.status, json.loads(r.read())
    try:
        assert call("/api/strategies/fade/activate", header=False)[0] == 403
        code, out = call("/api/strategies/fade/activate")
        assert code == 200 and out["running"] == 1
        code, out = call("/api/strategies/fade/deactivate")
        assert code == 200 and out["running"] is None
        assert call("/api/strategies/new-one/activate")[0] == 422
    finally:
        server.shutdown()
