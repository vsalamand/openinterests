"""DETECTION (Builder cadrage 42, § 1): the Confirmation optional — none, the trade proposed at the Setup's close; one rule
or more, all true at one close of its unit — the entry's kind following its rules, never chosen apart; and WATCHING, an
optional view of a Setup awaiting its Confirmation: no Approve, no authorisation, Dismiss alone — a Setup dismissed is
never entered and no longer watched. `SHOTS=<dir>` writes the 400 and 1 280 px captures."""
from __future__ import annotations

import json
import os

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.strategies import configuration as cf
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import store
from tests.test_strategies_builder_v2 import ID, saved
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def _contract_saved(root):
    from tests.test_strategies_configuration import route_b
    d = route_b()
    comp = d["result"]["composition"]
    comp["ends"] = cf.CONTRACT
    comp["entry"] = {"kind": "confirmation", "max_over": "0.005"}
    comp["after_fill"] = {"kind": "hold"}
    d["selection"]["criteria"] = [c for c in d["selection"]["criteria"] if c.get("role") != "entry"]
    return saved(root, d)


def _rule(element, **params):
    return {"element": element, "params": params, "comparison": "closes_above", "values": [], "role": "entry"}


def test_the_confirmation_s_rules_decide_the_entry_s_kind_one_rule_or_several_or_none(tmp_path):
    e = _contract_saved(tmp_path)
    comp = lambda: store.draft(tmp_path, ID)["result"]["composition"]                       # noqa: E731
    e.edit(ID, {"op": "add", "criterion": _rule("m.close_vs_ema", n="50", window="1h")})
    assert comp()["entry"] == {"kind": "trigger", "timeframe": "1h", "max_over": "0.005"}
    e.edit(ID, {"op": "add", "criterion": _rule("level.condition", kind="period", period="Weekly", level="prev_low",
                                                 candle="1H")})
    crit = store.draft(tmp_path, ID)["selection"]["criteria"]
    assert [c["element"] for c in crit if c.get("role") == "entry"] == ["m.close_vs_ema", "level.condition"]
    #: its unit moved for every rule at once
    e.edit(ID, {"op": "enter", "entry": {"kind": "trigger", "timeframe": "4h", "max_over": "0.005"}, "criterion": None})
    crit = store.draft(tmp_path, ID)["selection"]["criteria"]
    assert [(c["params"].get("window") or c["params"].get("candle")) for c in crit if c.get("role") == "entry"] == ["4h", "4H"]
    assert comp()["entry"]["timeframe"] == "4h"
    #: none left: the trade proposed at the Setup's close
    for _ in range(2):
        i = next(i for i, c in enumerate(store.draft(tmp_path, ID)["selection"]["criteria"]) if c.get("role") == "entry")
        e.edit(ID, {"op": "remove", "index": i})
    assert comp()["entry"] == {"kind": "confirmation", "max_over": "0.005"}


def test_a_contract_s_wait_is_watching_and_a_setup_dismissed_is_never_entered(tmp_path, monkeypatch):
    """The hourly scene in the contract's form: at the Setup's close a Watching record (no authorisation, no duration);
    dismissed, the Confirmation's close issues nothing and the market is no longer watched."""
    from openinterests.research.strategies import armed, engine
    from tests.test_strategies_arming import BREAK, CONF, b_doc
    from tests.test_strategies_hourly_engine import pass_at, put_in_service
    store.seed(tmp_path)
    from tests.test_strategies_hourly_engine import _allocated_at
    _allocated_at(tmp_path, "500", "2026-09-01T00:00:00.000Z")
    monkeypatch.setattr(store, "cadence", lambda v: None)
    d = b_doc()
    comp = d["result"]["composition"]
    comp.update(ends=cf.CONTRACT, after_fill={"kind": "hold"})
    comp["entry"].pop("wait")
    put_in_service(tmp_path, d=d)
    pass_at(tmp_path, CONF)
    [w] = recs.waiting(tmp_path)
    assert w["waiting"]["watch_only"] and recs.endless(w) and w["valid_until_ms"] == recs.NO_END_MS
    f = recs.as_fiche(w)
    assert f["wait"]["watch_only"] and f["no_end"]
    w["status"] = "ended"
    w["events"] += [{"kind": recs.DISMISSED}, {"kind": "ended", "why": "dismissed by you"}]
    recs.write_waiting(tmp_path, w)
    got = pass_at(tmp_path, BREAK)
    assert got["issued"] == 0 and engine.recommendations(tmp_path) == []
    assert armed.watching(tmp_path, [store.load(tmp_path, "pullback", 1)]) == []


def test_the_watching_page_offers_dismiss_alone(tmp_path, sdk_types):
    from tests.journey_scene import JourneyScene
    js = JourneyScene(tmp_path)
    rid = js.ids["B"]
    [w] = [x for x in recs.waiting(js.sc.root) if x["id"] == rid]
    w.update(ends={"contract": True, "fails": []}, valid_until_ms=recs.NO_END_MS, valid_until="2100-01-01T00:00:00.000Z")
    w["waiting"]["watch_only"] = True
    recs.write_waiting(js.sc.root, w)
    s = js.desk.state(rid)
    assert s["panel"] == "watching" and not s["dismissed"]
    assert js.desk.press(rid, "approve")["ok"] is False or js.desk.state(rid)["panel"] == "watching"
    got = js.desk.press(rid, "dismiss")
    assert got["ok"] and got["state"]["dismissed"]
    [w] = [x for x in recs.waiting(js.sc.root) if x["id"] == rid]
    assert w["status"] == "ended" and recs.dismissed(w)
    assert js.desk.press(rid, "dismiss")["ok"] is False                             # once
