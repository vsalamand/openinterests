"""LOT 4 OF THE EXECUTION MANDATE — THE TRADER CONSUMES A RECOMMENDATION, end to end on the strict
Testnet double (Momentum's scene): a recommendation proposed as a Testnet order, approved then
confirmed in Telegram, is sent ONCE by the common circuit, sized at the strategy's own risk on the base
RE-READ at the send and noted with it; its fill goes to the recommendation's events, never to a plan
store; no base, no order; the direction invariant closes the campaign while a short strategy is active
and refuses its activation while open; the circuit's research modules are in the GO's digest."""
from __future__ import annotations

from tests import momentum_register
from tests.in_service_scene import in_service
from tests.profile_scene import set_profile
import json
from decimal import Decimal as D

import pytest

from openinterests.research import activations
from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import campaign
from openinterests.research.paper.model import utc
from tests.test_momentum_notify import CHAT, JETON
from tests.test_momentum_testnet_trader import TN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam
from tests.profile_scene import allocated_at as _allocated_at
from tests.account_scene import mine


def a_rec(t_s, **over):
    r = {"schema": recs.SCHEMA, "id": "fade--COINA-1", "issued_at": "2026-10-10T12:00:30.000Z",
         "close": "2026-10-10T12:00:00.000Z",
         "strategy": {"id": "fade", "name": "Divergence fade", "version": 1, "sha256": "ab" * 32},
         "network": "mainnet", "instrument": "COINA", "direction": "long",
         "entry": {"reference_price": "3.45", "worst_entry": "3.5333", "how": "the signal close"},
         "stop": "3.180", "target": {"price": "3.620", "kind": "2 R"},
         "valid_until": "2099-01-01T00:00:00.000Z", "valid_until_ms": 4070908800000,
         "risk": {"base": "reference", "base_amount": "10000", "base_set_at": "2026-10-02T10:00:00.000Z",
                  "estimate": True, "per_plan": "0.005", "size": "180", "loss": "50.00"},
         "beyond_limits": [], "verdicts": [], "status": "open", "events": []}
    r.update(over)
    return r


class RecTN:
    def __init__(self, tmp_path, *, capital="10000", **kw):
        self.tn = TN(tmp_path, **kw)
        sc = self.tn.sc
        if capital:
            _allocated_at(sc.root, capital, "2026-09-01T08:00:00Z")
            set_profile(sc.root, capital)
        self.r = a_rec(sc.t)
        (sc.root / "recommendations").mkdir(parents=True, exist_ok=True)
        (sc.root / "recommendations" / f"{self.r['id']}.json").write_text(json.dumps(self.r))
        in_service(sc.root, self.r["strategy"], direction=self.r["direction"])
        rt.Notifier(root=sc.root, approval_dir=sc.approval, transport=sc.double, jeton=JETON, chat=CHAT,
                    now_ms=sc.t * 1000, testnet_info=self.tn.book.http).run()
        self.n = 0

    def proposal(self):
        return next(l for l in self.tn.lines("intentions.jsonl") if l.get("event") == "proposée" and rt.is_recommendation(l))

    def tap(self, gesture, message_id):
        self.n += 1
        p = self.proposal()
        appui = {"id": f"r{self.n}", "from": {"id": CHAT}, "message": {"message_id": message_id, "chat": {"id": CHAT}},
                 "data": f"{gesture}:{p['nonce']}"}
        return self.tn.sc.service.traiter({"update_id": 900 + self.n, "callback_query": appui})

    def confirm(self):
        self.tap("o", self.proposal()["message_id"])
        card = registry.read(self.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
        assert self.tap("a", card)["verdict"] == "confirmation_demandee"
        return self.tap("c", card)


def test_a_confirmed_recommendation_is_sent_once_at_the_strategy_s_risk_on_the_base_read_then(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    assert s.proposal()["network"] == "testnet"
    s.confirm()
    s.tn.cycle(dt=2)
    [order] = s.tn.orders(buy=True)
    #: 0.5 % of $10,000 between the IOC limit (3.45 × 1.002 = 3.4569) and the stop 3.18 → 180 (Momentum's 1 %: 361)
    assert D(str(order["sz"])) == 180 and D(str(order["px"])) <= D("3.5333")
    [sent] = s.tn.log("sent")
    assert sent["plan_id"] == s.r["id"] and sent["base"]["amount"] == "10000"
    for _ in range(4):
        s.tn.cycle(dt=11)
    assert len(s.tn.orders(buy=True)) == 1                                   # never sent twice
    filled = [e for e in recs.events_of(s.tn.sc.root, s.r["id"]) if e["kind"] == "filled"]
    assert len(filled) == 1 and D(filled[0]["size"]) == 180
    assert not list((s.tn.sc.root / "plans").glob("fade*"))                  # no plan store written


def test_without_a_base_no_order(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    s.confirm()
    (mine(s.tn.sc.root) / "profile.json").unlink(missing_ok=True)       # gone between Confirm and the send
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == []
    assert [l["why"] for l in s.tn.log("no_trade")] == ["Allocated capital not set"]


def test_the_admin_s_reference_capital_changes_nothing(tmp_path, sdk_types):
    """Mainnet readiness plan, M1b: the Profile's allocated capital is the one capital — an old `capital.json`, whatever
    its value, neither adds a base nor changes the size: the order is the Profile's."""
    s = RecTN(tmp_path)
    (s.tn.sc.root / "capital.json").write_text(json.dumps({"reference_usd": "1", "set_at": "2026-09-01T08:00:00Z"}))
    s.confirm()
    s.tn.cycle(dt=2)
    [entry] = s.tn.orders(buy=True)
    assert entry["sz"] == 180.0


def test_a_short_strategy_active_closes_the_campaign_and_cannot_be_activated_while_open(tmp_path, sdk_types, monkeypatch):
    #: A CIRCUIT THAT CONFIRMS LONGS ONLY (before lot 5, or a direction it does not declare)
    monkeypatch.setattr(activations, "DIRECTIONS", ("long",))
    from openinterests.research.strategies import document as doc
    from openinterests.research.strategies import editor as ed
    from openinterests.research.strategies import momentum, store
    s = RecTN(tmp_path)
    root = s.tn.sc.root
    store.seed(root)
    ed.Editor(root).create("shorty", "Shorty")
    rules = doc.rules(momentum.version(6))
    from openinterests.research.strategies import composition
    #: a coherent short: its conditions read Short (#884's rule refuses a short on Momentum's long structure)
    rules["selection"]["criteria"] = [{"element": "divergence", "comparison": "bearish", "values": [],
                                       "params": {"indicator": "rsi", "pivot": "2", "timeframe": "Daily"}}]
    rules["result"] = {"kind": "plan:composed", "template": {}, "composition": dict(composition.DEFAULTS, direction="short")}
    store.edit(root, "shorty", rules=rules, now="2026-10-10T12:00:00.000Z")
    store.save(root, "shorty", now="2026-10-10T12:00:00.000Z")
    with pytest.raises(store.StoreRefusal, match="confirms long orders only"):
        store.activate(root, "shorty", now=utc(s.tn.sc.t))          # the circuit is open
    #: written to the register directly (as if activated before the campaign opened): the campaign closes
    activations_path = root / activations.PATH
    with activations_path.open("a") as f:
        f.write(json.dumps({"strategy": "shorty", "version": 1, "event": "activate", "sha256": "x", "at": "t"}) + "\n")
    assert activations.undeclared(root) == [("shorty", "short")]
    s.confirm()
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and "goes short" in s.tn.trader.why_closed


def _register(root, *events, strategy="fade"):
    with (root / activations.PATH).open("a") as f:
        for ev, v in events:
            f.write(json.dumps({"strategy": strategy, "version": v, "event": ev, "by": "Vincent", "at": "t"}) + "\n")
            #: a version activated has its document, readable: the direction invariant keeps the campaign open
            doc = root / "strategies" / strategy / f"v{v}.json"
            doc.parent.mkdir(parents=True, exist_ok=True)
            doc.write_text(json.dumps({"id": strategy, "version": v, "result": {"composition": {"direction": "long"}}}))


def _refused_at_the_send(s, change, why):
    """Confirmed while in service, then `change` before the trader's send: the trader's own rule, behind the
    one Approve shows."""
    s.confirm()
    change()
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and s.tn.orders(buy=False) == []
    assert [l["why"] for l in s.tn.log("no_trade")] == [why]


@pytest.mark.parametrize("after", [[("deactivate", 1)], [("activate", 2)]], ids=["deactivated", "replaced by v2"])
def test_a_recommendation_of_a_version_out_of_service_is_never_sent(tmp_path, sdk_types, after):
    """2026-10-15: Ttttt v4 deactivated at 11:10:51 UTC with five Testnet proposals still in their window. A
    recommendation is an order only while its version is the one in service: deactivated, or replaced by another
    version — the trader sends nothing and says why."""
    s = RecTN(tmp_path)
    _refused_at_the_send(s, lambda: _register(s.tn.sc.root, *after), "Divergence fade v1 is not in service any more")


def _rewrite(s, strategy):
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    return lambda: path.write_text(json.dumps({**s.r, "strategy": strategy}))


def test_a_strategy_the_register_never_names_is_never_sent(tmp_path, sdk_types):
    """Vincent, 2026-10-15: no exception for a strategy absent from the register — its version is not in service."""
    s = RecTN(tmp_path)
    _refused_at_the_send(s, _rewrite(s, {**s.r["strategy"], "id": "ghost", "name": "Ghost"}),
                         "Ghost v1 is not in service any more")


@pytest.mark.parametrize("strategy", [{"id": "fade", "name": "Divergence fade"}, {"version": 1}, None],
                         ids=["no version", "no id", "no strategy"])
def test_a_version_that_cannot_be_established_is_never_sent(tmp_path, sdk_types, strategy):
    s = RecTN(tmp_path)
    _refused_at_the_send(s, _rewrite(s, strategy), "the strategy's version cannot be established")


def test_an_unreadable_register_establishes_nothing(tmp_path):
    (tmp_path / activations.PATH).parent.mkdir(parents=True)
    (tmp_path / activations.PATH).write_text("{not json\n")
    assert activations.not_in_service(tmp_path, {"id": "fade", "version": 1}) == (
        "the strategy's version cannot be established")
    #: an empty register puts nothing in service, Momentum's v6 included (timeframe mandate §5, lot 6)
    assert activations.not_in_service(tmp_path / "empty", {"id": "momentum-breakout-swing", "version": 6}) == (
        "momentum-breakout-swing v6 is not in service any more")
    momentum_register.in_service(tmp_path / "begun")
    assert activations.not_in_service(tmp_path / "begun", {"id": "momentum-breakout-swing", "version": 6}) is None
    assert activations.not_in_service(tmp_path / "begun", {"id": "momentum-breakout-swing", "version": 5}) == (
        "momentum-breakout-swing v5 is not in service any more")


def test_a_recommendation_of_the_version_in_service_is_sent(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    assert len(s.tn.orders(buy=True)) == 1 and s.tn.log("no_trade") == []


def test_the_rule_is_shown_before_confirm_on_the_card_and_on_the_page(tmp_path, sdk_types):
    """Vincent, 2026-10-15: the refusal is shown BEFORE Confirm, through the existing refusal path — the card
    refuses Approve, the page says why and refuses the press, both with the trader's reason."""
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    s = RecTN(tmp_path)
    _register(s.tn.sc.root, ("deactivate", 1))
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    out = s.tap("a", card)
    assert out["verdict"] != "confirmation_demandee"
    assert "Divergence fade v1 is not in service any more" in out["reponse"]
    d = Desk(s.tn.sc.service, Sessions(tmp_path / "sessions.json", clock=lambda: s.tn.sc.t))
    st = d.state(s.r["id"])
    assert "Divergence fade v1 is not in service any more" in (st.get("refusal") or "")
    assert d.press(s.r["id"], "approve")["ok"] is False
    assert not [l for l in registry.read(s.tn.sc.approval / "decisions.jsonl")["lines"]
                if l.get("event") == "approuvée"]


def test_the_register_alone_says_what_is_in_service_momentum_included(tmp_path):
    """Timeframe mandate §5, lot 6: no constant stands for what was in service before the register — an empty
    register puts nothing in service; Momentum's v6 is in service once its line is the register's first."""
    from openinterests.research.strategies import momentum, store
    assert not hasattr(activations, "IN_SERVICE_BEFORE_THE_REGISTER")
    assert not hasattr(store, "IN_SERVICE_BEFORE_THE_REGISTER")
    assert activations.running(tmp_path) == store.running(tmp_path) == {}
    momentum_register.in_service(tmp_path)
    assert activations.running(tmp_path) == store.running(tmp_path) == {momentum.ID: max(momentum.DATES)}


def test_the_circuit_s_research_modules_are_in_the_go_s_digest():
    d = campaign.modules_digest()
    for name in ("research/recommendations.py", "research/recommendations_telegram.py", "research/activations.py",
                 "research/strategies/engine.py", "research/strategies/composer.py", "research/strategies/evaluate.py"):
        assert name in d and len(d[name]) == 64


def test_the_trader_never_sends_a_direction_it_cannot_confirm(tmp_path, sdk_types, monkeypatch):
    monkeypatch.setattr(activations, "DIRECTIONS", ("long",))
    """Defence in depth: the proposal is never a Testnet order for a short; should the record read
    short at the send, the trader sends nothing and says why."""
    s = RecTN(tmp_path)
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    s.confirm()
    path.write_text(json.dumps({**s.r, "direction": "short"}))            # read short at the send
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and s.tn.orders(buy=False) == []
    assert [l["why"] for l in s.tn.log("no_trade")] == ["short orders are not delivered"]


# -- lot 4b: the attempts' rule, the upgrade ------------------------------------------------------

def press_again(s):
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    d = Desk(s.tn.sc.service, Sessions(s.tn.sc.root / "sessions.json", clock=lambda: s.tn.sc.t))
    return d, d.press(s.r["id"], "again")


def proposer_run(s):
    return rt.Notifier(root=s.tn.sc.root, approval_dir=s.tn.sc.approval, transport=s.tn.sc.double, jeton=JETON,
                       chat=CHAT, now_ms=s.tn.sc.t * 1000, testnet_info=s.tn.book.http).run()


def attempts(s):
    return [l for l in s.tn.lines("intentions.jsonl") if l.get("event") == "proposée" and rt.is_recommendation(l)]


def test_not_filled_then_decided_again_a_new_number_and_cloid_sent_once(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    s.confirm()
    s.tn.tick("3.60")                                      # after Confirm, the ask above the worst entry: nothing sent
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and s.tn.log("no_trade")
    s.tn.tick("3.45")
    d, out = press_again(s)
    assert out["ok"], out
    proposer_run(s)
    a = attempts(s)
    assert len(a) == 2 and a[1]["cloid"] != a[0]["cloid"] and a[1]["intention_id"] != a[0]["intention_id"]
    assert [e["kind"] for e in recs.events_of(s.tn.sc.root, s.r["id"])][-1] == "proposed again"


def test_never_again_after_a_fill_nor_while_the_outcome_is_unknown(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    s.confirm()
    #: confirmed, not yet sent: the outcome is unknown — refused
    d, out = press_again(s)
    assert not out["ok"] and "not rejected nor unexecuted" in out["say"]
    s.tn.cycle(dt=2)
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert rt.again_refusal(s.r, recs.events_of(s.tn.sc.root, s.r["id"]), decided="approuvée", trades=s.tn.log(),
                            now_ms=s.tn.sc.t * 1000, attempt=attempts(s)[0]["intention_id"]) == "a trade was taken on it"


def test_a_recommendation_proposed_while_closed_becomes_an_order_when_the_circuit_opens(tmp_path, sdk_types):
    s = RecTN(tmp_path, go=False)
    [first] = attempts(s)
    assert first["network"] == "paper"
    s.tn.write_go()
    from tests.test_momentum_testnet_trader import CAMPAIGN, _unblock
    from openinterests.research.momentum_breakout import telegram as tg
    _unblock()(journal_path=s.tn.p["journal"], candidate=tg.STRATEGY_ID, run=CAMPAIGN, why="GO (test)")
    s.tn.restart()
    s.tn.cycle(dt=2)
    out = proposer_run(s)
    a = attempts(s)
    assert out.get("upgraded") == [s.r["id"]] and a[-1]["network"] == "testnet" and len(a) == 2
    assert proposer_run(s).get("upgraded") is None                         # once


@pytest.mark.parametrize("decided, trades, events, now_add, why", [
    ("refusée", [], [], 0, None),
    ("approuvée", [{"event": "no_trade", "intention_id": "A"}], [], 0, None),
    ("approuvée", [{"event": "closed", "outcome": "not filled", "intention_id": "A"}], [], 0, None),
    ("approuvée", [], [], 0, "its approval is still being carried out"),                 # UNKNOWN is never FLAT
    ("approuvée", [{"event": "entry", "intention_id": "A"}, {"event": "closed", "outcome": "not filled",
                                                          "intention_id": "A"}], [], 0, "a trade was taken on it"),
    ("refusée", [], [{"kind": "filled"}], 0, "a trade was taken on it"),                  # at most one position
    ("refusée", [], [], 10**13, "the recommendation expired"),
    (None, [], [], 0, "it is still to decide"),
])
def test_the_attempts_rule(decided, trades, events, now_add, why):
    r = a_rec(0)
    assert rt.again_refusal(r, events, decided=decided, trades=trades, now_ms=1 + now_add, attempt="A") == why


# -- lot 5: shorts ----------------------------------------------------------------------------------

def a_short(t_s):
    return a_rec(t_s, id="fade--COINA-short", direction="short",
                 entry={"reference_price": "3.45", "worst_entry": "3.40", "how": "the signal close"},
                 stop="3.70", target={"price": "3.10", "kind": "2 R"},
                 risk={"base": "reference", "base_amount": "10000", "base_set_at": "2026-10-02T10:00:00.000Z",
                       "estimate": True, "per_plan": "0.01", "size": "389", "loss": "100.00"})


class ShortTN(RecTN):
    def __init__(self, tmp_path, **kw):
        self.tn = TN(tmp_path, **kw)
        sc = self.tn.sc
        _allocated_at(sc.root, "10000", "2026-09-01T08:00:00Z")
        set_profile(sc.root, "10000")
        self.r = a_short(sc.t)
        (sc.root / "recommendations").mkdir(parents=True, exist_ok=True)
        (sc.root / "recommendations" / f"{self.r['id']}.json").write_text(json.dumps(self.r))
        in_service(sc.root, self.r["strategy"], direction=self.r["direction"])
        rt.Notifier(root=sc.root, approval_dir=sc.approval, transport=sc.double, jeton=JETON, chat=CHAT,
                    now_ms=sc.t * 1000, testnet_info=self.tn.book.http).run()
        self.n = 0


def test_a_short_sells_at_the_bid_is_protected_above_and_bought_back_at_its_target(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    p = s.proposal()
    assert (p["network"], p["side"]) == ("testnet", "sell")
    s.confirm()
    s.tn.cycle(dt=2)
    [entry] = s.tn.orders(buy=False)
    #: 0.2 % under the bid 3.45 → 3.4431, at least the sell limit 3.40; 1 % of $10,000 / (3.70 − 3.4431) → 389
    assert D(str(entry["px"])) >= D("3.40") and D(str(entry["sz"])) == 389 and not entry["reduce_only"]
    s.tn.cycle(dt=11)
    assert s.tn.held() == -389
    stops = s.tn.stops()
    assert len(stops) == 1 and all(o["side"] == "B" and o["trigger"] <= D("3.70") for o in stops.values())
    targets = [o for o in s.tn.book.resting.values() if o["trigger"] is None]
    assert len(targets) == 1 and targets[0]["side"] == "B" and targets[0]["limit"] <= D("3.10")
    s.tn.tick("3.09")
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    [closed] = s.tn.log("closed")
    assert closed["outcome"] == "target" and D(closed["pnl_usd"]) > 0
    kinds = [e["kind"] for e in recs.events_of(s.tn.sc.root, s.r["id"])]
    assert kinds.count("filled") == 1 and kinds.count("exit") == 1


def test_a_short_stopped_out_above_loses_about_one_r(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    s.tn.tick("3.71")
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert s.tn.held() == 0
    [closed] = s.tn.log("closed")
    assert closed["outcome"] == "stop" and D("-1.2") < D(closed["r"]) < D("-0.9")


def test_a_short_is_refused_under_its_sell_limit_at_approve(tmp_path, sdk_types):
    s = ShortTN(tmp_path, mark="3.38")
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    out = s.tap("a", card)
    assert out["condition"] == "entree" and "under the sell limit 3.40" in out["reponse"]


def test_a_short_sells_from_the_bid_never_under_its_sell_limit(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.tn.book.spread = D("0.045")                          # bid 3.405, ask 3.45
    s.confirm()
    s.tn.cycle(dt=2)
    [entry] = s.tn.orders(buy=False)
    #: 0.2 % under the BID 3.405 is 3.3982 — under the sell limit: the limit is the sell limit itself
    assert D(str(entry["px"])) == D("3.40")


def test_a_short_is_not_sent_once_the_price_reached_its_stop(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.tick("3.75")
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=False) == [] and "at or over the stop 3.70" in s.tn.log("no_trade")[0]["why"]


def test_a_short_s_exit_is_written_at_its_buy_back(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    s.tn.tick("3.09")
    for _ in range(3):
        s.tn.cycle(dt=11)
    [exit_] = [e for e in recs.events_of(s.tn.sc.root, s.r["id"]) if e["kind"] == "exit"]
    assert D(exit_["price"]) <= D("3.10") and D(exit_["size"]) == 389              # the buy-back, not the entry


def test_a_short_s_buy_back_is_never_above_its_target():
    from openinterests.research.momentum_breakout import testnet as tn
    plan = recs.as_plan(a_rec(0, direction="short", stop="3.70", target={"price": "3.103745", "kind": "2 R"},
                              entry={"reference_price": "3.45", "worst_entry": "3.40", "how": ""}))
    assert tn.target_price(plan, 0) <= 3.103745 and tn.stop_price(3.703745, 0, short=True) <= 3.703745


def test_a_short_whose_stop_is_refused_and_crossed_is_closed_by_a_buy(tmp_path, sdk_types):
    s = ShortTN(tmp_path)
    s.confirm()
    original = s.tn.book.order

    def refuse_triggers(name, is_buy, sz, px, order_type, reduce_only, cloid):
        if "trigger" in order_type:
            s.tn.book.calls.append({"verb": "order", "type": order_type})
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Invalid trigger price."}]}}}
        return original(name, is_buy, sz, px, order_type, reduce_only, cloid)

    s.tn.book.order = refuse_triggers
    s.tn.cycle(dt=2)
    s.tn.cycle(dt=11)
    #: unprotected but UNDER its stop: the short is kept, nothing closed
    assert s.tn.held() == -389 and not s.tn.log("close")
    s.tn.tick("3.75")                                      # over the stop, no protection held
    for _ in range(3):
        s.tn.cycle(dt=11)
    assert any(l.get("why") == "stop crossed before protection" for l in s.tn.log("close"))
    assert s.tn.held() == 0


# -- review before the Testnet GO (2026-10-10) ------------------------------------------------------

def test_the_go_covers_the_order_path_s_whole_import_closure():
    names = campaign.order_path_closure()
    for decisive in ("research/strategies/template.py", "research/momentum_breakout/targets.py",
                     "research/strategies/composer.py", "research/strategies/evaluate.py",
                     "research/momentum_breakout/pivot4h.py", "research/momentum_breakout/levels.py",
                     "research/strategies/levels.py", "research/strategies/composition.py",
                     #: reached ONLY by an import inside a function (the trader's fill declaration)
                     "specialists/momentum_admin.py"):
        assert decisive in names, decisive
    assert set(names) <= set(campaign.modules_digest())


def test_a_change_of_target_invalidates_the_former_go(tmp_path):
    """A copy of the package: its digest, a GO naming it; one line changed in targets.py — the GO is
    refused for « another code than the one running »."""
    from openinterests.research.machine.execution import ExecutionRefusal
    from tests.test_go_digest_order_path import _repo_copy
    #: a whole repository, not the package alone: the order units are listed files, and an absent one is a
    #: refusal (beta Mainnet mandate rev. 3, §10.3 step 1)
    repo = _repo_copy(tmp_path)
    pkg = repo / "src" / "openinterests"
    campaign._CLOSURES.clear()
    before = campaign.closure_digest(pkg, repo)
    go = tmp_path / "go.json"
    go.write_text(json.dumps({"campaign": "c", "network": "testnet", "account": "0xA", "modules_sha256": before,
                              "not_before": "2026-01-01T00:00:00Z", "not_after": "2099-01-01T00:00:00Z"}))
    assert campaign.read_go(go, account="0xA", now_s=1.8e9, digest=before)["campaign"] == "c"
    t = pkg / "research" / "momentum_breakout" / "targets.py"
    t.write_text(t.read_text().replace("RR_FROM = {", "RR_FROM = {  # changed\n", 1))
    after = campaign.closure_digest(pkg, repo)
    assert after["research/momentum_breakout/targets.py"] != before["research/momentum_breakout/targets.py"]
    with pytest.raises(ExecutionRefusal, match="another code than the one running"):
        campaign.read_go(go, account="0xA", now_s=1.8e9, digest=after)


def test_an_absent_or_unreadable_momentum_document_closes_the_campaign_like_any(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    doc = s.tn.sc.root / "strategies" / "momentum-breakout-swing" / "v6.json"
    doc.unlink()
    assert activations.undeclared(s.tn.sc.root) == [
        ("momentum-breakout-swing", "unreadable")]
    s.confirm()
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and "unreadable" in s.tn.trader.why_closed


@pytest.mark.parametrize("set_at, why", [(None, "the allocated capital is undated"),
                                         ("yesterday", "the allocated capital is undated"),
                                         ("2099-01-01T00:00:00Z", "the allocated capital is dated in the future")])
def test_an_undated_base_or_one_dated_ahead_gives_no_order(tmp_path, sdk_types, set_at, why):
    s = RecTN(tmp_path)
    s.confirm()
    path = mine(s.tn.sc.root) / "profile.json"
    doc = {k: v for k, v in json.loads(path.read_text()).items() if k not in ("set_at", "allocated_at")}
    path.write_text(json.dumps({**doc, **({"allocated_at": set_at} if set_at else {})}))   # changed between Confirm and the send
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and [l["why"] for l in s.tn.log("no_trade")] == [why]


def test_a_max_risk_set_after_the_capital_never_re_dates_it(tmp_path, sdk_types):
    """PORTFOLIO MANDATE §1.5: each setting its own date — a max risk saved (here dated ahead) leaves the capital's
    date, the one the send checks, as it was: the order leaves."""
    from openinterests.research.momentum_breakout import profile
    s = RecTN(tmp_path)
    s.confirm()
    profile.write_risk(s.tn.sc.root, "pct", "100", at_ms=4070908800000)        # 2099
    s.tn.cycle(dt=2)
    assert len(s.tn.orders(buy=True)) == 1 and s.tn.log("no_trade") == []


# -- review before the Testnet GO, BLOCKER on 5beb1b33: entry points and versioned data ----------------

def _repo_copy(tmp_path):
    import shutil
    repo = tmp_path / "repo"
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(campaign._REPO / "src" / "openinterests", repo / "src" / "openinterests", ignore=ignore)
    shutil.copytree(campaign._REPO / "scripts", repo / "scripts", ignore=ignore)
    shutil.copytree(campaign._REPO / "deploy", repo / "deploy", ignore=ignore)
    return repo


def _go(tmp_path, digest):
    go = tmp_path / "go.json"
    go.write_text(json.dumps({"campaign": "c", "network": "testnet", "account": "0xA", "modules_sha256": digest,
                              "not_before": "2026-01-01T00:00:00Z", "not_after": "2099-01-01T00:00:00Z"}))
    return go


@pytest.mark.parametrize("path, old, new", [
    ("scripts/machine/momentum_trader.py", 'GATE_WITHDRAWAL_USDC = 1.0', 'GATE_WITHDRAWAL_USDC = 1.0  # changed'),
    ("scripts/machine/strategies_engine.py", "def warm_spot(", "def warm_spot_("),
    ("src/openinterests/research/strategies/binance_usdm.json", "{", "{ ", ),
], ids=["trader-entry", "engine-entry", "binance-table"])
def test_a_change_of_an_entry_point_or_of_the_binance_table_invalidates_the_former_go(tmp_path, path, old, new):
    from openinterests.research.machine.execution import ExecutionRefusal
    repo = _repo_copy(tmp_path)
    pkg = repo / "src" / "openinterests"
    before = campaign.closure_digest(pkg, repo)
    key = path.removeprefix("src/openinterests/")
    assert key in before, key
    go = _go(tmp_path, before)
    assert campaign.read_go(go, account="0xA", now_s=1.8e9, digest=before)["campaign"] == "c"
    f = repo / path
    text = f.read_text()
    assert text.count(old) >= 1
    f.write_text(text.replace(old, new, 1))
    campaign._CLOSURES.clear()
    after = campaign.closure_digest(pkg, repo)
    assert after[key] != before[key]
    with pytest.raises(ExecutionRefusal, match="another code than the one running"):
        campaign.read_go(go, account="0xA", now_s=1.8e9, digest=after)


def test_every_script_an_order_unit_runs_is_pinned_a_new_keyed_unit_s_too(tmp_path):
    """Narrowed on 2026-10-15 (Vincent, « l'exploitation minimale »): the scripts of the ORDER units are pinned,
    and those of the units writing data the order path reads — the capture's, whose open interest the detection
    filters on; a new unit is pinned when it is given the Testnet key (it can send). The notifier's script is the
    recommendations' since Momentum's was retired (timeframe mandate §5, lot 6)."""
    repo = _repo_copy(tmp_path)
    scripts = campaign.unit_scripts(repo)
    assert "scripts/machine/momentum_notify.py" not in scripts
    for s in ("scripts/machine/momentum_trader.py", "scripts/machine/strategies_engine.py",
              "scripts/machine/recommendations_notify.py", "scripts/machine/approval.py", "scripts/machine/momentum_capture.py"):
        assert s in scripts, s
    (repo / "scripts" / "machine" / "new_entry.py").write_text("print('x')\n")
    (repo / "deploy" / "openinterests-new.service").write_text(
        "[Service]\nEnvironmentFile=/run/openinterests-momentum/testnet.env\n"
        "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/new_entry.py\n")
    assert "scripts/machine/new_entry.py" in campaign.unit_scripts(repo)
    assert "scripts/machine/new_entry.py" in campaign.closure_digest(repo / "src" / "openinterests", repo)


def test_the_production_digest_pins_the_entry_points_and_the_binance_table():
    d = campaign.modules_digest()
    for k in ("scripts/machine/momentum_trader.py", "scripts/machine/strategies_engine.py",
              "research/strategies/binance_usdm.json", "research/strategies/binance.py",
              #: reached ONLY through the scripts own imports (the follow service, the paper pilot)
              "research/momentum_breakout/follow.py", "research/paper/pilot.py"):
        assert k in d, k



# -- review before the Testnet GO, BLOCKER on 5f88b8f4: units changed while the trader runs ----------------

@pytest.mark.parametrize("change", ["unit added", "execstart changed"])  # an order unit, or one given the key
def test_a_unit_changed_while_running_refuses_the_former_go_without_clearing_the_cache(tmp_path, change):
    """Same process, the closure's cache NOT cleared: the digest computed, a GO accepted; then a unit
    added, or an ExecStart pointed at another script — the former GO is refused."""
    from openinterests.research.machine.execution import ExecutionRefusal
    repo = _repo_copy(tmp_path)
    pkg = repo / "src" / "openinterests"
    before = campaign.closure_digest(pkg, repo)
    go = _go(tmp_path, before)
    assert campaign.read_go(go, account="0xA", now_s=1.8e9, digest=before)["campaign"] == "c"
    (repo / "scripts" / "machine" / "other_engine.py").write_text("print('another engine')\n")
    if change == "unit added":                                    # given the key: it can send (2026-10-15)
        (repo / "deploy" / "openinterests-other.service").write_text(
            "[Service]\nEnvironmentFile=/run/openinterests-momentum/testnet.env\n"
            "ExecStart=/root/openinterests/.venv/bin/python /root/openinterests/scripts/machine/other_engine.py\n")
    else:
        unit = repo / "deploy" / "openinterests-strategies-engine.service"
        unit.write_text(unit.read_text().replace("scripts/machine/strategies_engine.py", "scripts/machine/other_engine.py"))
    after = campaign.closure_digest(pkg, repo)                     # no _CLOSURES.clear()
    assert after != before and "scripts/machine/other_engine.py" in after
    with pytest.raises(ExecutionRefusal, match="another code than the one running"):
        campaign.read_go(go, account="0xA", now_s=1.8e9, digest=after)


def test_the_unit_files_themselves_are_in_the_digest():
    d = campaign.modules_digest()
    assert "deploy/openinterests-momentum-trader.service" in d and "deploy/openinterests-strategies-engine.service" in d


# -- SHOWN = SENT (Vincent, 2026-10-12, TIA #70: the block showed 154.1 TIA, the trader sent 146.4) ------------

def _quotes(s, event):
    from openinterests.research.momentum_breakout import quotes
    p = s.tn.sc.approval / quotes.FILE
    return [json.loads(l) for l in p.read_text().splitlines() if json.loads(l)["event"] == event] if p.exists() else []


def _order_line(text):
    import re
    m = re.search(r"Entry <b>≤ ([\d.]+)</b>\nSize <b>([\d.,]+) COINA</b>", text)
    assert m, text
    return D(m.group(2).replace(",", "")), D(m.group(1))


def test_confirm_sends_exactly_the_figures_approve_showed(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    s.tap("a", card)
    qty, limit = _order_line(s.tn.sc.double.envoyes[card]["text"])
    s.tn.book.tick("COINA", "3.4520")                                # the ask moves, under the limit shown
    assert s.tap("c", card)["verdict"] == "approuvée"
    s.tn.cycle(dt=2)
    [order] = s.tn.orders(buy=True)
    assert (D(str(order["sz"])), D(str(order["px"]))) == (qty, limit)


def test_a_price_moved_past_the_limit_at_confirm_shows_new_figures_and_asks_again(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    s.tap("a", card)
    first = _order_line(s.tn.sc.double.envoyes[card]["text"])
    s.tn.book.tick("COINA", "3.4700")                                # beyond the limit shown (3.4569)
    out = s.tap("c", card)
    assert out["condition"] == "cotation" and "confirm again" in out["reponse"]
    assert not [l for l in registry.read(s.tn.sc.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]
    second = _order_line(s.tn.sc.double.envoyes[card]["text"])
    assert second != first and second[1] > D("3.47")
    assert [b["text"] for b in s.tn.sc.double.envoyes[card]["reply_markup"]["inline_keyboard"][0]] == ["Place order", "Reject"]
    assert s.tap("c", card)["verdict"] == "approuvée"
    s.tn.cycle(dt=2)
    [order] = s.tn.orders(buy=True)
    assert (D(str(order["sz"])), D(str(order["px"]))) == second


def test_a_price_moved_between_confirm_and_the_send_sends_nothing(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    s.confirm()
    s.tn.book.tick("COINA", "3.4700")
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == []
    [why] = [l["why"] for l in s.tn.log("no_trade")]
    assert "above the confirmed limit" in why and why.endswith("confirm again")


def test_without_confirmed_figures_nothing_is_sent(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import quotes
    s = RecTN(tmp_path)
    s.confirm()
    (s.tn.sc.approval / quotes.FILE).unlink()
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and [l["why"] for l in s.tn.log("no_trade")] == ["no confirmed figures — confirm again"]


def test_approve_without_a_base_is_refused_with_its_reason(tmp_path, sdk_types):
    s = RecTN(tmp_path, capital=None)
    (mine(s.tn.sc.root) / "profile.json").unlink(missing_ok=True)
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    out = s.tap("a", card)
    assert out["verdict"] == "refusé" and out["reponse"] == "Allocated capital not set"
    assert _quotes(s, "shown") == []


def test_a_web_confirm_on_figures_the_page_no_longer_shows_shows_the_new_ones_first(tmp_path, sdk_types):
    """Review 2026-10-12: a requote on Telegram, then a Confirm on the page still showing the first figures —
    nothing is decided; the page shows the new figures; a Confirm on them decides and sends them."""
    s = RecTN(tmp_path)
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    s.tap("a", card)
    d = s.tn.sc.service.web
    first = d.state(s.r["id"])["quote"]
    s.tn.book.tick("COINA", "3.4700")
    assert s.tap("c", card)["condition"] == "cotation"                  # requoted on Telegram
    out = d.press(s.r["id"], "confirm", quote_at=first["id"])           # the page still showed the first
    assert not out["ok"] and out["state"]["panel"] == "confirming"
    assert not [l for l in registry.read(s.tn.sc.approval / "decisions.jsonl")["lines"] if l.get("event") == "approuvée"]
    second = out["state"]["quote"]
    assert second["id"] != first["id"]
    assert d.press(s.r["id"], "confirm", quote_at=second["id"])["ok"]
    s.tn.cycle(dt=2)
    [order] = s.tn.orders(buy=True)
    assert (D(str(order["sz"])), D(str(order["px"]))) == (D(second["qty"]), D(second["limit_px"]))


def test_approve_is_refused_when_the_plan_cannot_be_read_at_the_press(tmp_path, sdk_types):
    """Review 2026-10-12: a confirmation screen without the quoted figures is never shown."""
    s = RecTN(tmp_path)
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    s.tn.sc.service.repondeur._fenetre = lambda p: None                  # the plan file unreadable now
    s.tap("a", card)
    assert "Confirm" not in s.tn.sc.double.envoyes[card]["text"].splitlines()[1]
    assert not [l for l in registry.read(s.tn.sc.approval / "decisions.jsonl").get("lines", ()) if l.get("event") == "approuvée"]


def test_the_trade_page_follows_its_close_and_never_stops_reading():
    """Review 2026-10-12: no periodic reload any more — a position's page reads its close (one reload then, to
    its closed page), and the reads never stop after a count."""
    from openinterests.research.momentum_breakout import web
    js = web.DECIDE_JS
    closing = js[js.index("function closing"):js.index("function load")]
    assert "later(10000)" in closing and "once()" in closing
    assert "polls++ <" not in js[js.index("function later"):js.index("function once")]
    assert "quote_at: shownAt" in js


# -- THE PROFILE, ONE SOURCE OF THE ECONOMIC PARAMETERS (Mainnet readiness plan, M1b; review 2026-10-19) -----------

def test_a_profile_changed_after_confirm_never_silently_changes_the_confirmed_order(tmp_path, sdk_types):
    """Confirmed on $10,000 (180 COINA); the allocated capital halved before the send: the order is not sent with
    other figures — it is refused with its reason (confirm again), and nothing is sent."""
    s = RecTN(tmp_path)
    s.confirm()
    set_profile(s.tn.sc.root, "5000")
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == []
    [why] = [l["why"] for l in s.tn.log("no_trade")]
    assert why == "the size at the limit is now 90, not 180 — confirm again"


def test_the_next_order_takes_the_profile_as_it_is_set(tmp_path, sdk_types):
    """The allocated capital halved before Approve: the figures shown, confirmed and sent are the halved ones."""
    s = RecTN(tmp_path)
    set_profile(s.tn.sc.root, "5000")
    s.confirm()
    s.tn.cycle(dt=2)
    [entry] = s.tn.orders(buy=True)
    assert entry["sz"] == 90.0


def test_a_recorded_recommendation_keeps_its_figures_whatever_the_profile(tmp_path, sdk_types):
    """Historical figures stay: a recommendation's reference base is frozen at its issue; a Profile changed since
    changes the next order's size, never the record."""
    s = RecTN(tmp_path)
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    before = path.read_bytes()
    set_profile(s.tn.sc.root, "123")
    assert recs.as_plan(json.loads(path.read_text()))["reference_capital_usd"] == s.r["risk"]["base_amount"]
    assert path.read_bytes() == before
