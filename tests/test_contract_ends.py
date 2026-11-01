"""THE CONTRACT'S ENDS (Builder cadrage 42, § 2; R1 ratified by Vincent 2026-11-01): a proposal, or the quantity of an
order not filled, of a version in the new form (`ends: contract`) ends on its Setup's or its Confirmation's failure, or
on the Target or the stop reached first; what filled keeps its stop and its Target. A version saved before keeps its own
ends (§ 4) and its « Cancelled if » says them. Engine on the hourly scene; desk and trader on the four journeys' scene."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.strategies import configuration as cf
from openinterests.research.strategies import engine
from tests.test_strategies_arming import BREAK, CONF, H, b_doc
from tests.test_strategies_hourly_engine import pass_at, put_in_service, root  # noqa: F401 - fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture


def contract(d=None):
    d = d or b_doc()
    d["result"]["composition"]["ends"] = cf.CONTRACT
    d["result"]["composition"]["after_fill"] = {"kind": "hold"}                    # no time exit in the form (R2)
    return d


def test_the_new_form_is_a_hidden_setting_and_nothing_else_is_accepted():
    assert cf.check(contract()["result"]["composition"], contract()["selection"]["criteria"]) == []
    bad = contract()
    bad["result"]["composition"]["ends"] = "validity"
    assert "$.result.composition.ends: « contract » or absent" in cf.check(bad["result"]["composition"],
                                                                          bad["selection"]["criteria"])


def test_a_new_form_recommendation_carries_its_confirmation_failure_a_version_before_none(root):
    put_in_service(root, d=contract())
    pass_at(root, CONF)
    assert pass_at(root, BREAK)["issued"] == 1
    [r] = engine.recommendations(root)
    #: THE 6-CANDLE HIGH THE ENTRY CLOSE BROKE (11.1, the scene's flat 1H high), read at the close before it
    assert r["ends"]["contract"] and r["ends"]["fails"] == [
        {"what": "Confirmation", "unit": "1h", "level": "11.1", "words": "1H close < 11.1"}]
    assert rt.cancelled_if(r) == "1H close < 11.100 · Target or stop first"


def test_a_version_before_records_no_contract(root):
    put_in_service(root)
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    assert "ends" not in r
    assert rt.cancelled_if(r).startswith("not filled by ")


def test_a_divergence_setup_fails_beyond_its_second_pivot():
    from openinterests.research.strategies import evaluate as ev
    rec = {"direction": "long", "trigger": {"pivots_timeframe": "Daily",
                                            "pivots": [{"price": "3.1"}, {"price": "3.05"}]}}
    d = contract()
    d["result"]["composition"]["entry"] = {"kind": "confirmation", "max_over": "0.01"}
    got = engine.contract_ends(d, ev.Reading(coin="X", signal_candle_ms=0, at_ms=0), {}, rec)
    assert got["fails"] == [{"what": "Setup", "unit": "Daily", "level": "3.05", "words": "Daily close < 3.05"}]
    short = engine.contract_ends(d, ev.Reading(coin="X", signal_candle_ms=0, at_ms=0), {}, dict(rec, direction="short"))
    assert short["fails"][0]["words"] == "Daily close > 3.05"
    weekly = dict(rec, trigger=dict(rec["trigger"], pivots_timeframe="Weekly"))
    got = engine.contract_ends(d, ev.Reading(coin="X", signal_candle_ms=0, at_ms=0), {}, weekly)
    assert got["fails"] == [] and got["unjudged"] == ["the Setup's failure on Weekly closes is not judged"]


def _record(root, **over):
    r = {"schema": recs.SCHEMA, "id": "s--X-1", "instrument": "X", "direction": "long", "status": "open",
         "close": "2026-10-01T10:00:00.000Z", "events": [{"kind": "issued"}], "issued_at": "2026-10-01T10:00:00.000Z",
         "valid_until_ms": 1_790_848_800_000 + 86_400_000, "valid_until": "2026-10-02T10:00:00.000Z",
         "entry": {"reference_price": "3.4", "worst_entry": "3.43", "how": ""}, "stop": "3.1",
         "target": {"price": "3.9", "kind": "level"}, "strategy": {"id": "s"},
         "risk": {"base_amount": "500", "per_plan": "0.01", "size": "1", "loss": "1"},
         "ends": {"contract": True, "fails": [{"what": "Confirmation", "unit": "1h", "level": "3.3",
                                               "words": "1H close < 3.3"}]}}
    r.update(over)
    (root / engine.DIR).mkdir(parents=True, exist_ok=True)
    (root / engine.DIR / f"{r['id']}.json").write_text(json.dumps(r))
    return r


ISSUED = 1_790_848_800_000          # 2026-10-01 10:00 UTC


def _hours(*closes):
    return [{"t": ISSUED + i * H, "o": "3.4", "h": "3.5", "l": "3.2", "c": c} for i, c in enumerate(closes)]


def test_the_first_close_back_past_the_level_after_the_issue_writes_the_failure_once(tmp_path):
    _record(tmp_path)
    read = lambda coin, iv, a, b, pacer=None: _hours("3.31", "3.29", "3.2")     # noqa: E731
    out = engine.fails(tmp_path, now_ms=ISSUED + 3 * H + 60_000, read=read)
    assert out == {"s--X-1": "Confirmation failed · 1H close 3.29 < 3.3"}
    [r] = engine.recommendations(tmp_path)
    [e] = [x for x in r["events"] if x["kind"] == recs.FAILED]
    assert e["close_ms"] == ISSUED + 2 * H
    assert recs.setup_refusal(recs.as_plan(r)) == "Confirmation failed · 1H close 3.29 < 3.3"
    assert engine.fails(tmp_path, now_ms=ISSUED + 4 * H, read=read) == {}                    # once


def test_a_close_on_the_level_or_a_candle_not_closed_ends_nothing(tmp_path):
    _record(tmp_path)
    read = lambda coin, iv, a, b, pacer=None: _hours("3.3", "3.35", "3.0")     # noqa: E731
    #: the third candle, at 3.0, is still forming at the instant
    assert engine.fails(tmp_path, now_ms=ISSUED + 2 * H + 60_000, read=read) == {}


def test_a_filled_recommendation_or_an_unread_unit_ends_nothing_and_says_why(tmp_path):
    _record(tmp_path)
    recs.note(tmp_path, "s--X-1", {"kind": "filled", "entry_price": "3.35", "size": "1", "at_ms": ISSUED})
    read = lambda coin, iv, a, b, pacer=None: _hours("3.31", "3.0")            # noqa: E731
    assert engine.fails(tmp_path, now_ms=ISSUED + 3 * H, read=read) == {}
    _record(tmp_path, id="s--X-2")

    def broken(*a, **k):
        raise OSError("down")
    assert engine.fails(tmp_path, now_ms=ISSUED + 3 * H, read=broken) == {"s--X-2": "1h candles not read: OSError"}


# -- the desk, the sheet, the trader (four journeys' scene) ---------------------------------------------------------

@pytest.fixture
def js(tmp_path, sdk_types):
    from tests.journey_scene import JourneyScene
    from tests.test_entry_choice_desk import OPTIONS
    js = JourneyScene(tmp_path)
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["entry_options"] = {"at_ms": js.sc.t * 1000, "options": OPTIONS}
    r["ends"] = {"contract": True, "fails": [{"what": "Confirmation", "unit": "1h", "level": "3.3",
                                              "words": "1H close < 3.3"}]}
    path.write_text(json.dumps(r))
    return js


def _rested(js):
    rid = js.ids["immediate"]
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    s = js.desk.state(rid)
    assert s["card"]["ends"] == "1H close < 3.3000 · Target or stop first"
    js.desk.press(rid, "approve")
    p = js.s.proposal(rid)
    assert "or 1H close < 3.3000 · Target or stop first" in p["order_type"]
    assert js.desk.press(rid, "confirm", quote_at=js.desk.state(rid)["quote"]["id"])["ok"]
    js.cycle(2)
    assert js.s.tn.log("sent") and not js.s.tn.log("entry_cancel")
    return rid


def _cancels(js):
    return [l["why"] for l in js.s.tn.log("entry_cancel")]


def test_the_target_reached_before_the_fill_cancels_the_order_resting(js):
    _rested(js)
    js.s.tn.book.marks["COIND"] = D("3.62")                     # the Target, a level at 3.62
    js.cycle()
    assert _cancels(js) == ["the Target was reached before the fill"]


def test_the_stop_reached_before_the_fill_cancels_the_order_resting(js):
    _rested(js)
    js.s.tn.book.marks["COIND"] = D("3.18")
    js.cycle()
    assert _cancels(js) == ["the stop was reached before the fill"]


def test_the_confirmation_failed_cancels_the_order_resting(js):
    rid = _rested(js)
    r = json.loads(recs.path_of(js.sc.root, rid).read_text())
    r["events"].append({"kind": recs.FAILED, "why": "Confirmation failed · 1H close 3.29 < 3.3"})
    recs.path_of(js.sc.root, rid).write_text(json.dumps(r))
    js.cycle()
    assert _cancels(js) == ["Confirmation failed · 1H close 3.29 < 3.3"]


def test_a_version_before_keeps_its_ends_the_target_reached_cancels_nothing(js):
    rid = js.ids["immediate"]
    path = recs.path_of(js.sc.root, rid)
    r = json.loads(path.read_text())
    del r["ends"]
    path.write_text(json.dumps(r))
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    assert js.desk.state(rid)["card"]["ends"].startswith("not filled by ")
    js.desk.press(rid, "approve")
    assert "Target or stop first" not in js.s.proposal(rid)["order_type"]
    js.desk.press(rid, "confirm", quote_at=js.desk.state(rid)["quote"]["id"])
    js.cycle(2)
    js.s.tn.book.marks["COIND"] = D("3.62")
    js.cycle()
    assert _cancels(js) == []


def test_market_has_no_cancelled_if(js):
    assert js.desk.state(js.ids["immediate"])["card"]["ends"] == ""


def test_a_proposal_whose_price_passed_its_stop_or_its_target_is_withdrawn_at_the_next_pass(tmp_path):
    """Builder cadrage 42, § 2 (B8's self-review, IMPORTANT): without a validity, a proposal past its stop or its Target
    stayed listed until the next gesture. The first closed 1H candle after its issue whose low reaches the stop (whose
    high reaches the Target) withdraws it, once, with its reason — Approve and Confirm refuse it, the trader cancels an
    order resting; a version before keeps its own ends."""
    _record(tmp_path, ends={"contract": True, "fails": []})
    hours = [{"t": ISSUED + i * H, "o": "3.4", "h": h, "l": lo, "c": "3.4"}
             for i, (h, lo) in enumerate((("3.5", "3.2"), ("3.5", "3.05"), ("3.95", "3.3")))]
    read = lambda coin, iv, a, b, pacer=None: hours                              # noqa: E731
    #: the second hour's low 3.05 reaches the stop 3.1 first; its candle closed at ISSUED + 2 H
    assert engine.fails(tmp_path, now_ms=ISSUED + 3 * H + 60_000, read=read) == {
        "s--X-1": "the stop was reached before the entry · 1H low 3.0500 ≤ 3.1000"}
    assert engine.fails(tmp_path, now_ms=ISSUED + 3 * H + 60_000, read=read) == {}                  # once
    _record(tmp_path, id="s--X-2", ends={"contract": True, "fails": []})
    up = [dict(k, l="3.3") for k in hours]
    assert engine.fails(tmp_path, now_ms=ISSUED + 3 * H + 60_000, read=lambda *a, **k: up) == {
        "s--X-2": "the Target was reached before the entry · 1H high 3.9500 ≥ 3.9000"}
    _record(tmp_path, id="s--X-3", ends=None)                                       # a version before: its own ends
    assert engine.fails(tmp_path, now_ms=ISSUED + 3 * H + 60_000, read=read) == {}
    #: a candle still forming says nothing
    _record(tmp_path, id="s--X-4", ends={"contract": True, "fails": []})
    assert engine.fails(tmp_path, now_ms=ISSUED + 2 * H - 60_000, read=read) == {}


def test_a_short_is_withdrawn_in_the_mirror(tmp_path):
    """A Short (stop 3.9 above, Target 3.1 below): a 1H high at or over the stop, or a low at or under the Target."""
    short = {"direction": "short", "stop": "3.9", "target": {"price": "3.1", "kind": "level"},
             "ends": {"contract": True, "fails": []}}
    _record(tmp_path, **short)
    up = [{"t": ISSUED + i * H, "o": "3.4", "h": h, "l": "3.3", "c": "3.4"} for i, h in enumerate(("3.5", "3.95"))]
    assert engine.fails(tmp_path, now_ms=ISSUED + 2 * H + 60_000, read=lambda *a, **k: up) == {
        "s--X-1": "the stop was reached before the entry · 1H high 3.9500 ≥ 3.9000"}
    _record(tmp_path, id="s--X-2", **short)
    down = [{"t": ISSUED + i * H, "o": "3.4", "h": "3.5", "l": lo, "c": "3.4"} for i, lo in enumerate(("3.3", "3.05"))]
    assert engine.fails(tmp_path, now_ms=ISSUED + 2 * H + 60_000, read=lambda *a, **k: down) == {
        "s--X-2": "the Target was reached before the entry · 1H low 3.0500 ≤ 3.1000"}


def _withdrawn(js, why="the stop was reached before the entry · 1H low 3.1700 ≤ 3.1800"):
    rid = js.ids["immediate"]
    path = recs.path_of(js.sc.root, rid)
    r = json.loads(path.read_text())
    r["events"].append({"kind": recs.FAILED, "why": why})
    path.write_text(json.dumps(r))
    return rid, why


def test_a_proposal_withdrawn_says_its_reason_alone_and_offers_no_entry_to_choose(js):
    """The last pass on the Builder (b9-withdrawn): the engine's words alone under Approve — never « Testnet refuses this
    order now: » before them —, no Market buy · Limit buy, an entry chosen refused in the same words as Approve."""
    rid, why = _withdrawn(js)
    s = js.desk.state(rid)
    assert s["panel"] == "to_decide" and s["refusal"] == why and s["block"] == why
    assert "entry" not in s and "refuses this order now" not in json.dumps(s, ensure_ascii=False)
    got = js.desk.press(rid, "entry_choose", value="Fib 50 %")
    assert not got["ok"] and got["say"] == "The stop was reached before the entry · 1H low 3.1700 ≤ 3.1800."
    assert not js.desk.press(rid, "approve")["ok"]


def test_a_proposal_withdrawn_leaves_the_markets_list(js):
    """Markets lists the trades to decide, tradable now (ui.py): a proposal withdrawn by the engine is not one of them."""
    from openinterests.research.momentum_breakout import ui
    rid, why = _withdrawn(js)
    r = json.loads(recs.path_of(js.sc.root, rid).read_text())
    now = js.sc.t * 1000
    f = recs.as_fiche(r, events=recs.events_of(js.sc.root, rid), now_ms=now)
    assert f["failed"] == why and not ui.is_candidate(f, now)
    r["events"] = [e for e in r["events"] if e.get("kind") != recs.FAILED]
    assert ui.is_candidate(recs.as_fiche(r, events=recs.events_of(js.sc.root, rid), now_ms=now), now)


def test_the_engine_withdrawal_past_the_stop_cancels_the_order_resting_in_its_words(js):
    """#1131 through to the order (independent review of the closure): the engine's pass writes the withdrawal, the
    trader then cancels the limit still resting, in the engine's words, and a new Approve is refused."""
    from openinterests.research.momentum_breakout.record import ms
    rid = _rested(js)
    issued = ms(json.loads(recs.path_of(js.sc.root, rid).read_text())["close"])
    hours = [{"t": issued + i * H, "o": "3.4", "h": "3.5", "l": lo, "c": "3.4"} for i, lo in enumerate(("3.3", "3.17"))]
    why = "the stop was reached before the entry · 1H low 3.1700 ≤ 3.1800"
    assert engine.fails(js.sc.root, now_ms=issued + 2 * H + 60_000, read=lambda *a, **k: hours) == {rid: why}
    js.cycle()
    assert _cancels(js) == [why]
    assert recs.setup_refusal(recs.as_plan(json.loads(recs.path_of(js.sc.root, rid).read_text()))) == why


def test_a_withdrawal_between_confirm_and_the_send_sends_nothing(js):
    """Confirmed, then withdrawn by the engine before the trader's pass: the trader sends nothing, for that reason."""
    rid = js.ids["immediate"]
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    js.desk.press(rid, "approve")
    assert js.desk.press(rid, "confirm", quote_at=js.desk.state(rid)["quote"]["id"])["ok"]
    rid, why = _withdrawn(js)
    js.cycle(2)
    assert not js.s.tn.log("sent")
    assert [l["why"] for l in js.s.tn.log("no_trade")] == [why]
