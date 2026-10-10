"""LOT 4 OF THE EXECUTION MANDATE — THE TRADER CONSUMES A RECOMMENDATION, end to end on the strict
Testnet double (Momentum's scene): a recommendation proposed as a Testnet order, approved then
confirmed in Telegram, is sent ONCE by the common circuit, sized at the strategy's own risk on the base
RE-READ at the send and noted with it; its fill goes to the recommendation's events, never to a plan
store; no base, no order; the direction invariant closes the campaign while a short strategy is active
and refuses its activation while open; the circuit's research modules are in the GO's digest."""
from __future__ import annotations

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
            (sc.root / "capital.json").write_text(json.dumps({"reference_usd": capital, "set_at": "2026-10-09T08:00:00Z"}))
        self.r = a_rec(sc.t)
        (sc.root / "recommendations").mkdir(parents=True, exist_ok=True)
        (sc.root / "recommendations" / f"{self.r['id']}.json").write_text(json.dumps(self.r))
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
    s = RecTN(tmp_path, capital=None)
    (s.tn.sc.root / "capital.json").unlink(missing_ok=True)
    s.confirm()
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == []
    assert [l["why"] for l in s.tn.log("no_trade")] == ["the reference amount is not entered"]


def test_a_short_strategy_active_closes_the_campaign_and_cannot_be_activated_while_open(tmp_path, sdk_types):
    from openinterests.research.strategies import document as doc
    from openinterests.research.strategies import editor as ed
    from openinterests.research.strategies import momentum, store
    s = RecTN(tmp_path)
    root = s.tn.sc.root
    store.seed(root)
    ed.Editor(root).create("shorty", "Shorty")
    rules = doc.rules(momentum.version(6))
    from openinterests.research.strategies import composition
    rules["result"] = {"kind": "plan:composed", "template": {}, "composition": dict(composition.DEFAULTS, direction="short")}
    store.edit(root, "shorty", rules=rules, now="2026-10-10T12:00:00.000Z")
    store.save(root, "shorty", now="2026-10-10T12:00:00.000Z")
    with pytest.raises(store.StoreRefusal, match="confirms long orders only"):
        store.activate(root, "shorty", now=utc(s.tn.sc.t))          # the circuit is open
    #: written to the register directly (as if activated before the campaign opened): the campaign closes
    activations_path = root / activations.PATH
    with activations_path.open("a") as f:
        f.write(json.dumps({"strategy": "shorty", "version": 1, "event": "activate", "sha256": "x", "at": "t"}) + "\n")
    assert activations.undeclared(root, before={"momentum-breakout-swing": 6}) == [("shorty", "short")]
    s.confirm()
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == [] and "goes short" in s.tn.trader.why_closed


def test_the_circuit_s_research_modules_are_in_the_go_s_digest():
    d = campaign.modules_digest()
    for name in campaign.RESEARCH_MODULES:
        assert name in d and len(d[name]) == 64


def test_the_trader_never_sends_a_direction_it_cannot_confirm(tmp_path, sdk_types):
    """Defence in depth: the proposal is never a Testnet order for a short; should the record read
    short at the send, the trader sends nothing and says why."""
    s = RecTN(tmp_path)
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    path.write_text(json.dumps({**s.r, "direction": "short"}))
    s.confirm()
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
