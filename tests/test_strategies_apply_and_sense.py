"""Vincent, 2026-10-12 (Ttttt): a version saved Short stayed out of service behind the Long one, the Builder
saying only « Active »; and a bearish divergence was saved with a Long plan. Now an active strategy with a newer
saved version reads « Not live » and « Update », and Apply puts it in service in one act; a plan whose side its
conditions contradict is neither saved nor activated."""
from __future__ import annotations

import json

import pytest

from openinterests.research.strategies import editor as edmod, store
from openinterests.app import strategy_pages as pages

NOW = "2026-10-12T08:00:00.000Z"


def _div(side="bearish"):
    """The strategy's Daily signal: its Setup (timeframe mandate)."""
    return {"element": "divergence", "comparison": side, "params": {"indicator": "rsi", "pivot": "2", "timeframe": "Daily"},
            "values": [], "role": "setup"}


def _strategy(root, direction="long", side="bullish"):
    store.seed(root)
    rules = json.loads(json.dumps(edmod.NEW_RULES))
    rules["selection"]["criteria"] = [_div(side)]
    rules["result"]["composition"]["direction"] = direction
    rules["result"]["composition"]["configuration"]["timeframe"] = "Daily"
    store.create(root, ident="tst", name="Tst", rules=rules, now=NOW)
    store.save(root, "tst", now=NOW)
    return rules


def test_a_side_its_conditions_contradict_is_not_saved(tmp_path):
    rules = _strategy(tmp_path)
    rules["selection"]["criteria"] = [_div("bearish")]
    store.edit(tmp_path, "tst", rules=rules, now=NOW)
    with pytest.raises(store.StoreRefusal, match="Divergence is Short, the plan Long"):
        store.save(tmp_path, "tst", now=NOW)
    rules["result"]["composition"]["direction"] = "short"
    store.edit(tmp_path, "tst", rules=rules, now=NOW)
    assert store.save(tmp_path, "tst", now=NOW)["version"] == 2
    off = dict(_div("bullish"), enabled=False)                              # a condition off reads nothing
    assert store.contradiction({**rules, "selection": {**rules["selection"], "criteria": [_div("bearish"), off]}}) is None


def test_a_contradicting_version_is_not_activated(tmp_path):
    _strategy(tmp_path)
    v = store.versions(tmp_path, "tst")[-1]
    bad = dict(v, selection=dict(v["selection"], criteria=[_div("bearish")]))
    (tmp_path / "strategies" / "tst" / "v1.json").write_text(json.dumps(bad))   # a version saved before the rule
    with pytest.raises(store.StoreRefusal, match="Divergence is Short, the plan Long"):
        store.activate(tmp_path, "tst", now=NOW)


def test_a_newer_version_reads_not_live_and_apply_puts_it_in_service(tmp_path):
    rules = _strategy(tmp_path)
    store.activate(tmp_path, "tst", now=NOW)
    ed = edmod.Editor(tmp_path)
    assert ed.draft("tst")["live"] is None
    with pytest.raises(edmod.Refused, match="the version in service is the latest saved"):
        ed.apply("tst")
    rules["selection"]["criteria"] = [_div("bearish")]
    rules["result"]["composition"]["direction"] = "short"
    store.edit(tmp_path, "tst", rules=rules, now=NOW)
    store.save(tmp_path, "tst", now=NOW)
    got = ed.draft("tst")
    assert (got["running"], got["latest"], got["live"]["version"]) == (1, 2, 1)
    listed = pages.catalogue(tmp_path)  # the former list (Trade Ideas §6: replaced, removed after UX-I2)
    #: NO « UPDATE » LABEL ON THE LIST (Builder lot A; Vincent, 2026-11-01): the Builder says « Not live » and offers Apply
    assert 'aria-checked="true"' in listed and "Update</span>" not in listed
    after = ed.apply("tst")
    assert (after["running"], after["live"]) == (2, None)
    assert store.register(tmp_path)[-1]["event"] == "activate" and store.register(tmp_path)[-1]["version"] == 2
    assert 'aria-checked="true"' in pages.catalogue(tmp_path)  # the former list (Trade Ideas §6: replaced, removed after UX-I2)


def test_apply_on_an_inactive_strategy_is_refused(tmp_path):
    _strategy(tmp_path)
    with pytest.raises(edmod.Refused, match="not active"):
        edmod.Editor(tmp_path).apply("tst")


def test_apply_is_served_behind_the_press_header(tmp_path):
    """The page presses Apply through the API (found on the real screens: the route did not know « apply »)."""
    import http.client
    import threading
    from http.server import ThreadingHTTPServer
    rules = _strategy(tmp_path)
    store.activate(tmp_path, "tst", now=NOW)
    rules["selection"]["criteria"] = [_div("bearish")]
    rules["result"]["composition"]["direction"] = "short"
    store.edit(tmp_path, "tst", rules=rules, now=NOW)
    store.save(tmp_path, "tst", now=NOW)
    server = ThreadingHTTPServer(("127.0.0.1", 0), edmod.handler(edmod.Editor(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(path, header=True):
        c = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
        c.request("POST", path, "{}", {"Content-Type": "application/json", **({"X-OI-Decide": "1"} if header else {})})
        r = c.getresponse()
        return r.status, json.loads(r.read())
    try:
        assert call("/api/strategies/tst/apply", header=False)[0] == 403
        code, out = call("/api/strategies/tst/apply")
        assert code == 200 and (out["running"], out["live"]) == (2, None)
        assert call("/api/strategies/tst/apply")[0] == 422                  # nothing newer to apply
    finally:
        server.shutdown()


def test_momentum_s_own_structure_reads_long():
    """Review of #889: Momentum's criterion is `4h.structure_abc`, not `m.structure_abc` — a Short plan on it is a
    contradiction too."""
    from openinterests.research.strategies import momentum
    v6 = momentum.version(6)
    assert store.contradiction(v6) is None
    short = json.loads(json.dumps(v6))
    short["result"] = {"kind": "plan:composed", "template": {}, "composition": dict(
        json.loads(json.dumps(edmod.NEW_RULES))["result"]["composition"], direction="short")}
    assert store.contradiction(short) == "Pullback in an uptrend (A–B–C) is Long, the plan Short"
