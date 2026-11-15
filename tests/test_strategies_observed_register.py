"""LOT 3 OF THE SWING PRODUCT MANDATE (docs/machine/SWING-PRODUCT-MANDATE.md, « État observé »): a third
state of the activation register, `observed`, set and removed by Vincent in the Builder. The register
replays exactly active / observed / inactive; an observed version is never in service (`running`), so no
reader of the order path ever sees it as active."""
from __future__ import annotations

import pytest

from openinterests.research import activations
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum, store
from tests.test_strategies_activation import NOW, root, saved  # noqa: F401 — the activation fixtures

LATER = "2026-10-09T19:00:00.000Z"


def test_the_register_replays_exactly_active_observed_inactive(root):
    saved(root, "fade")
    saved(root, "slow")
    store.observe(root, "fade", now=NOW)
    store.activate(root, "slow", now=NOW)
    assert store.states(root) == {momentum.ID: "active", "fade": "observed", "slow": "active"}
    assert store.running(root) == {momentum.ID: 6, "slow": 1} and store.observed(root) == {"fade": 1}
    #: the states are exclusive: activating an observed strategy ends its observation
    store.activate(root, "fade", now=LATER)
    assert store.states(root) == {momentum.ID: "active", "fade": "active", "slow": "active"} and store.observed(root) == {}
    store.deactivate(root, "slow", now=LATER)
    store.observe(root, "slow", now=LATER)
    assert store.states(root) == {momentum.ID: "active", "fade": "active", "slow": "observed"}
    store.unobserve(root, "slow", now=LATER)
    assert store.states(root) == {momentum.ID: "active", "fade": "active"}
    assert [e["event"] for e in store.register(root)][1:] == [
        "observe", "activate", "activate", "deactivate", "observe", "unobserve"]


def test_observation_binds_the_latest_saved_version_its_fingerprint_and_its_start(root):
    v1 = saved(root, "fade")
    entry = store.observe(root, "fade", now=NOW)
    assert (entry["strategy"], entry["version"], entry["sha256"], entry["event"], entry["by"], entry["via"]) == (
        "fade", 1, doc.fingerprint(v1), "observe", "Vincent", "builder")
    assert activations.observation(root, "fade") == {"version": 1, "since": NOW}
    assert activations.observation(root, momentum.ID) is None


def test_an_observe_entry_never_puts_a_version_in_service_for_a_reader_of_the_order_path(root):
    """`activations.running` is what the order path reads: an observed strategy is never in it."""
    saved(root, "fade")
    store.observe(root, "fade", now=NOW)
    assert activations.running(root) == {momentum.ID: 6}
    assert activations.undeclared(root) == []


def test_refusals_before_anything_is_written(root):
    saved(root, "fade")
    store.activate(root, "fade", now=NOW)
    with pytest.raises(store.StoreRefusal, match="active"):
        store.observe(root, "fade", now=NOW)
    saved(root, "slow")
    store.observe(root, "slow", now=NOW)
    with pytest.raises(store.StoreRefusal, match="observed"):
        store.observe(root, "slow", now=NOW)
    #: ARCHIVE TAKES AN OBSERVED STRATEGY OUT OF SERVICE ITSELF since Strategies' lot 4 (framing 61 §4), no longer a
    #: refusal: tests/test_strategies_library.py
    with pytest.raises(store.StoreRefusal, match="not observed"):
        store.unobserve(root, "fade", now=NOW)
    saved(root, "watch", lambda r: r.update(result={"kind": "watch", "template": {}}))
    with pytest.raises(store.StoreRefusal, match="no plan"):
        store.observe(root, "watch", now=NOW)
    saved(root, "fast", lambda r: r["selection"]["criteria"].append(
        {"element": "m.rsi", "params": {"window": "1h"}, "comparison": "above", "values": ["60"]}), before=True)
    with pytest.raises(store.StoreRefusal, match="the 4h close"):
        store.observe(root, "fast", now=NOW)
    saved(root, "shelf")
    store.archive(root, "shelf", now=NOW)
    with pytest.raises(store.StoreRefusal, match="archived"):
        store.observe(root, "shelf", now=NOW)
    n = len(store.register(root))
    assert [e["strategy"] for e in store.register(root)][n - 2:] == ["fade", "slow"]


def test_the_editor_api_observes_behind_the_press_header(root):
    import http.client
    import json
    import threading
    from http.server import ThreadingHTTPServer
    from openinterests.research.strategies import editor as ed
    saved(root, "fade")
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root, clock=lambda: 1791950400.0)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def call(path, header=True, method="POST"):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request(method, path, "{}", {"Content-Type": "application/json", **({"X-OI-Decide": "1"} if header else {})})
        r = c.getresponse()
        return r.status, json.loads(r.read())
    try:
        assert call("/api/strategies/fade/observe", header=False)[0] == 403
        code, out = call("/api/strategies/fade/observe")
        assert code == 200 and out["running"] is None and out["observed"] == {"version": 1, "since": "2026-10-14T04:00:00.000Z"}
        assert call("/api/strategies/fade/activate")[0] == 200 and call("/api/strategies/fade/deactivate")[0] == 200
        assert call("/api/strategies/fade/observe")[0] == 200
        listed = {s["id"]: s for s in call("/api/strategies", method="GET")[1]["strategies"]}
        assert listed["fade"]["observed"] == 1 and listed[momentum.ID]["observed"] is None
        code, out = call("/api/strategies/fade/unobserve")
        assert code == 200 and out["observed"] is None
        code, out = call("/api/strategies/fade/unobserve")
        assert code == 422 and out["say"] == "this strategy is not observed"
    finally:
        server.shutdown()
