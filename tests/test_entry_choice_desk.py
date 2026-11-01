"""THE ENTRY CHOSEN AT THE TRADE, ON THE REAL DESK (Builder cadrage 42, § 1 and § 2): an entry at once offers Market and
the limits its engine priced; each limit is judged now by its own ends; the one chosen is written beside the
recommendation, and Approve then proposes the order it gives — a limit Gtc at its price, its Target the one it was judged
with. Over the four journeys' scene (`tests/journey_scene.py`): Testnet doubles, no network, no key."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from tests.journey_scene import JourneyScene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 - fixture

#: THE SCENE'S ENTRY AT ONCE (COIND): the price 3.45, its stop and Target read from its record
OPTIONS = [{"name": "Fib 50 %", "price": "3.3", "words": "Fib 50 % · 3 → 3.6"},
           {"name": "Fib 61.8 %", "price": "2.0", "words": "Fib 61.8 % · 3 → 3.6"},
           {"name": "EMA 20", "price": "3.5", "words": "EMA 20 · Daily"}]


@pytest.fixture
def js(tmp_path, sdk_types):
    js = JourneyScene(tmp_path)
    path = recs.path_of(js.sc.root, js.ids["immediate"])
    r = json.loads(path.read_text())
    r["entry_options"] = {"at_ms": js.sc.t * 1000, "options": OPTIONS}
    path.write_text(json.dumps(r))
    return js


def in_r(js, extra=()):
    """The record's Target « 2 R », its options on the grid as the engine prices them (`entry_options._on_the_grid`)."""
    from openinterests.research.strategies import entry_options as eo
    r = rec(js)
    r["target"] = {"price": "3.7", "kind": "2 R"}
    r["entry_options"]["options"] = [eo._on_the_grid(o, r, 0) for o in OPTIONS + list(extra)]
    recs.path_of(js.sc.root, js.ids["immediate"]).write_text(json.dumps(r))


def rec(js):
    return json.loads(recs.path_of(js.sc.root, js.ids["immediate"]).read_text())


def options(state):
    return {o["name"]: o for o in state["entry"]["options"]}


def test_market_first_and_each_limit_judged_now_by_its_own_ends(js):
    """Stop 3.18, Target a level at 3.62 (« weekly swing high »), Testnet's price 3.45: Fib 50 % at 3.30 lives, RR
    (3.62 − 3.30) / (3.30 − 3.18) = 2.67; 2.00 is under the stop; 3.50 is above the price — Market's."""
    s = js.desk.state(js.ids["immediate"])
    assert s["entry"]["chosen"] == "Market" and s["panel"] == "to_decide"
    got = options(s)
    assert (got["Fib 50 %"]["text"], got["Fib 50 %"]["rr"], got["Fib 50 %"]["why"]) == ("$3.3000", "2.7", None)
    assert got["Fib 61.8 %"]["why"] == "under the stop" and got["EMA 20"]["why"] == "above the price"
    #: MARKET'S RR AT ITS MAX, the price it may fill at: (3.62 − 3.4569) / (3.4569 − 3.18) = 0.59
    assert (s["card"]["entry"], s["card"]["rr"], s["lev"]) == ("≤ $3.4569", "0.6", 7)


def test_a_limit_chosen_is_written_at_its_price_and_its_figures_follow(js):
    rid = js.ids["immediate"]
    out = js.desk.press(rid, "entry_choose", value="Fib 50 %")
    assert out["ok"], out
    [e] = [x for x in recs.events_of(js.sc.root, rid) if x["kind"] == recs.ENTRY_CHOICE]
    assert (e["name"], D(e["price"]), D(e["target"])) == ("Fib 50 %", D("3.3"), D("3.62"))
    s = out["state"]
    assert s["entry"]["chosen"] == "Fib 50 %" and s["panel"] == "to_decide"
    #: 10× ISOLATED AT 3.30: liquidation 3.30 × 0.9 / 0.95 = 3.126, under the stop 3.18 (the contract's max 10)
    assert (s["card"]["rr"], s["card"]["target"], s["lev"]) == ("2.7", "$3.6200", 10)
    assert s["card"]["size"].startswith("833 COIND")          # $99.96 at risk / 0.12, floored
    assert s["plan_entry"] == "3.3"


def test_approve_proposes_the_limit_gtc_and_confirm_rests_it(js):
    rid = js.ids["immediate"]
    before = js.s.proposal(rid)
    assert before.get("tif") is None                           # the entry at once Telegram proposed
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    out = js.desk.press(rid, "approve")
    assert out["ok"], out
    p = js.s.proposal(rid)
    assert p["intention_id"] != before["intention_id"]
    assert (p["tif"], p["limit_px"], p["order"]) == ("Gtc", 3.3, "limit")
    assert "on the Fib 50 %" in p["order_type"]
    s = out["state"]
    assert s["panel"] == "confirming" and "entry" not in s     # the entry is the one approved
    out = js.desk.press(rid, "confirm", quote_at=s["quote"]["id"])
    assert out["ok"], out
    js.cycle()
    [sent] = js.s.tn.log("sent")
    assert (sent["tif"], D(sent["limit_px"])) == ("Gtc", D("3.3"))


def test_the_trader_reads_the_target_the_choice_was_judged_with(js):
    rid = js.ids["immediate"]
    in_r(js)
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    #: 2 R FROM THE LIMIT: 3.30 + 2 × 0.12 = 3.54 — never the 3.70 measured from the price at the signal
    plan = recs.as_plan(rec(js), None, recs.events_of(js.sc.root, rid))
    assert D(plan["target"]["price"]) == D("3.54")
    assert js.desk.state(rid)["card"]["target"] == "$3.5400"


def test_a_target_in_r_already_passed_from_a_limit_greys_it(js):
    rid = js.ids["immediate"]
    in_r(js, [{"name": "EMA 50", "price": "3.2", "words": "EMA 50 · Daily"}])
    #: 3.20 + 2 × 0.02 = 3.24, under the price 3.45: the order would end as soon as it rests
    assert options(js.desk.state(rid))["EMA 50"]["why"] == "Target already passed"
    out = js.desk.press(rid, "entry_choose", value="EMA 50")
    assert not out["ok"] and out["say"] == "EMA 50: Target already passed."
    assert not [x for x in recs.events_of(js.sc.root, rid) if x["kind"] == recs.ENTRY_CHOICE]


def test_a_limit_that_cannot_live_is_refused_and_nothing_is_written(js):
    rid = js.ids["immediate"]
    for name, why in (("Fib 61.8 %", "under the stop"), ("EMA 20", "above the price")):
        out = js.desk.press(rid, "entry_choose", value=name)
        assert not out["ok"] and out["say"] == f"{name}: {why}."
    assert not js.desk.press(rid, "entry_choose", value="At B")["ok"]       # never a limit it did not price
    assert not [x for x in recs.events_of(js.sc.root, rid) if x["kind"] == recs.ENTRY_CHOICE]


def test_back_to_market_approves_the_entry_at_once(js):
    rid = js.ids["immediate"]
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    assert js.desk.press(rid, "entry_choose", value="Market")["ok"]
    out = js.desk.press(rid, "approve")
    assert out["ok"], out
    p = js.s.proposal(rid)
    assert p.get("tif") is None and p["limit_px"] == 3.5333
    assert out["state"]["panel"] == "confirming"


def test_the_entry_cannot_change_once_approved(js):
    rid = js.ids["immediate"]
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    js.desk.press(rid, "approve")
    out = js.desk.press(rid, "entry_choose", value="Market")
    assert not out["ok"] and out["say"] == "This trade's entry is decided."
    assert [x["name"] for x in recs.events_of(js.sc.root, rid) if x["kind"] == recs.ENTRY_CHOICE] == ["Fib 50 %"]


def test_no_price_is_typed_on_a_trade_with_entries_to_choose(js):
    rid = js.ids["immediate"]
    js.desk.press(rid, "entry_choose", value="Fib 50 %")
    assert not js.desk.press(rid, "entry_use", value="3.31")["ok"]
    assert not js.desk.state(rid).get("entry_editable")


def test_a_strategy_own_limit_keeps_its_path(js):
    """A — a limit from Confirm, the strategy's — offers no choice: its record carries no options."""
    s = js.desk.state(js.ids["A"])
    assert "entry" not in s and s.get("entry_editable")
    assert not js.desk.press(js.ids["A"], "entry_choose", value="Market")["ok"]
