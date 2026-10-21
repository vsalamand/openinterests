"""THE ENGINE'S WAITING RECORDS (Mainnet readiness plan, M3, lot P3), on the hourly scene (A–B–C Daily confirmed at
CONF; 1h flat, high 11.1; the first close above the 6-candle high at BREAK).

- a configuration that waits for its trigger has ONE waiting record, apart (`recommendations/waiting/`), read by no
  existing reader: its figures — the trigger's level, B's cap — follow the market while nothing is authorised;
- not authorised, its trigger is today's path: the recommendation issued, the wait ended;
- AUTHORISED (proposed, then approved), its figures never move; at the trigger close the engine issues nothing more
  — the wait is marked `triggered` at that close, once: one execution, the trader's; unknown is never authorised."""
from __future__ import annotations

import json

from openinterests.research import recommendations as recs
from openinterests.research.machine.l4 import registry
from openinterests.research.strategies import engine
from tests.test_strategies_arming import BREAK, CONF, H
from tests.test_strategies_hourly_engine import pass_at, put_in_service, root  # noqa: F401 - fixture


def _approve(approval, rid, n=1):
    for name, body in (("intentions.jsonl", {"event": "proposée", "intention_id": f"w{n}", "strategy_id": "rec:pullback",
                                             "objective": f"recommendation {rid} · Pullback v1 abc"}),
                       ("decisions.jsonl", {"event": "approuvée", "intention_id": f"w{n}"})):
        w = registry.Writer(approval / name)
        try:
            w.append(body)
        finally:
            w.close()


def test_a_configuration_that_waits_has_one_waiting_record_apart_its_figures_following_the_market(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root)
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    assert w["id"].endswith("-w") and w["status"] == "waiting" and w["configuration"]["confirmed_ms"] == CONF
    assert (w["waiting"]["level"], w["entry"]["reference_price"], w["entry"]["how"]) == ("11.1", "11.1", "the trigger's level")
    assert engine.recommendations(root) == []                                 # apart: no reader sees it as a record
    pass_at(root, CONF + 2 * H, approval=approval)
    assert [x["id"] for x in recs.waiting(root)] == [w["id"]]                 # one per configuration
    out = pass_at(root, BREAK, approval=approval)
    assert out["issued"] == 1                                                 # not authorised: today's path
    [ended] = recs.waiting(root)
    assert ended["status"] == "ended"


def test_an_authorised_wait_never_moves_and_is_triggered_once_never_issued_again(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root)
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    _approve(approval, w["id"])
    path = root / recs.DIR / recs.WAITING / f"{w['id']}.json"
    sealed = path.read_text()
    pass_at(root, CONF + 2 * H, approval=approval)
    assert path.read_text() == sealed                                         # authorised: frozen
    out = pass_at(root, BREAK, approval=approval)
    assert out["issued"] == 0 and engine.recommendations(root) == []          # no second record
    assert "authorised before the trigger" in out["not_issued"]["pullback"]["AVAX"]
    pass_at(root, BREAK + 2 * H, (BREAK - H, BREAK + H), approval=approval)    # a second trigger close
    [w] = recs.waiting(root)
    assert [e["close_ms"] for e in w["events"] if e["kind"] == "triggered"] == [BREAK]


def test_unread_registers_are_never_an_authorisation(root):
    put_in_service(root)
    pass_at(root, CONF)                                                       # no approval folder: unknown
    out = pass_at(root, BREAK)
    assert out["issued"] == 1 and recs.waiting(root)[0]["status"] == "ended"


def test_a_wait_proposed_but_not_approved_is_not_an_authorisation(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root)
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    for name, body in (("intentions.jsonl", {"event": "proposée", "intention_id": "w1", "strategy_id": "rec:pullback",
                                             "objective": f"recommendation {w['id']} · Pullback v1 abc"}),
                       ("decisions.jsonl", {"event": "refusée", "intention_id": "another"})):   # read, intact
        w_ = registry.Writer(approval / name)
        try:
            w_.append(body)
        finally:
            w_.close()
    assert recs.authorised(root, approval, w) is None
    assert pass_at(root, BREAK, approval=approval)["issued"] == 1                # today's path


# -- an identifiable level (M3, revision 4): sealed at Confirm, the value confirmed is the one that triggers ------------

def b_level_doc():
    from tests.test_strategies_arming import b_doc
    d = b_doc()
    d["selection"]["criteria"][1] = {"element": "level.condition", "params": {"candle": "1H", "kind": "b"},
                                     "comparison": "closes_above", "values": [], "role": "entry"}
    return d


def test_a_wait_on_b_records_its_level_its_origin_and_its_seal(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root, d=b_level_doc())
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    s = w["waiting"]
    assert (s["level"], s["kind"], s["name"], s["index"], s["sealed"]) == ("12", "b", "B", 1, True)
    assert s["origin_ms"] == int(w["configuration"]["structure"]["entry_at"])


def _authorised_b(root, approval, sealed=None):
    put_in_service(root, d=b_level_doc())
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    if sealed is not None:                     # a value confirmed other than the definition's now
        w["waiting"]["level"] = sealed
        (root / recs.DIR / recs.WAITING / f"{w['id']}.json").write_text(json.dumps(w))
    _approve(approval, w["id"])
    return pass_at(root, BREAK, approval=approval)


def test_an_authorised_fixed_level_is_triggered_by_its_sealed_value(root, tmp_path_factory):
    #: the value confirmed, 11.2, under the 11.3 close — B itself, 12.0, is not passed: only the seal triggers it
    out = _authorised_b(root, tmp_path_factory.mktemp("approval"), sealed="11.2")
    assert out["issued"] == 0 and "authorised before the trigger" in out["not_issued"]["pullback"]["AVAX"]
    assert [e["close_ms"] for e in recs.waiting(root)[0]["events"] if e["kind"] == "triggered"] == [BREAK]


def test_an_authorised_fixed_level_is_not_triggered_by_a_close_short_of_its_sealed_value(root, tmp_path_factory):
    out = _authorised_b(root, tmp_path_factory.mktemp("approval"))
    assert out["issued"] == 0 and not [e for e in recs.waiting(root)[0]["events"] if e["kind"] == "triggered"]


def test_a_wait_on_b_says_its_level_by_its_name(root, tmp_path_factory):
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root, d=b_level_doc())
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    assert w["waiting"]["words"] == "1H close > B"
