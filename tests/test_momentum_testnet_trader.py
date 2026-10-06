"""THE MOMENTUM TESTNET PATH, END TO END, ON A STRICT DOUBLE OF THE BOOK.

Vincent, 2026-10-02. The scene is the production path: the real notifier
proposes a Testnet order fiche into a real `intentions.jsonl`; Vincent's
presses go through the real approval service on the strict Telegram
double; the trader sends through the real `ApprovedOrderRunner` and
`Executor`, the real signed transport wrapping a strict SDK signer, on a
small Testnet book (`tests/momentum_testnet_double.py`). Mainnet — the
recommendation's own source — answers its mid price and 4-hour candles.

The plan is `tests/momentum_v3_example.py`: stop 3.180, maximum price
3.5333, Target 3.620, 1 % of the reference capital = $75 at risk: at the
maximum price, 75 / (3.5333 − 3.180) = 212.29 → 212 on a whole-unit step.
"""
from __future__ import annotations

import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest

from openinterests.research.machine.execution import Executor, Journal
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import service as S
from openinterests.research.machine.prelive import REFUSED_PERMISSION
from openinterests.research.machine.wiring import _CloidSigner, _SignedTransport
from openinterests.research.momentum_breakout import campaign, notify
from openinterests.research.momentum_breakout import record as rec
from openinterests.research.momentum_breakout import risk
from openinterests.research.momentum_breakout import telegram as tg
from openinterests.research.momentum_breakout import trader as T
from openinterests.research.paper.model import utc
from tests.momentum_testnet_double import ACCOUNT, AGENT, Book, Mainnet
from tests.momentum_v3_example import PID, v3_fiche
from tests.test_momentum_notify import CHAT, JETON, Scene
from tests.test_momentum_v3_flow import detection
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

D = Decimal
ROOT = Path(__file__).resolve().parents[1]
H4 = 4 * 3600 * 1000
CAMPAIGN = "momentum-testnet-1"


def _unblock():
    spec = importlib.util.spec_from_file_location(
        "probe_unblock", ROOT / "scripts" / "machine" / "probe_unblock.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.unblock


class Gate:
    def __init__(self, outcome=REFUSED_PERMISSION):
        self.outcome = outcome

    def withdrawal_is_refused(self):
        return {"outcome": self.outcome, "why": "agent wallet cannot withdraw"}


class Crash(BaseException):
    """A stop of the process — outside `Exception`, so no handler swallows it."""


class TN:
    """The whole path on one plan (or several), Testnet and Mainnet doubled."""

    def __init__(self, tmp_path, *plans, mark="3.45", main=None, go=True, gate=None,
                 szd=0, candles=None):
        plans = plans or (v3_fiche(),)
        for f in plans:
            f["follow"] = dict(f["follow"], observations=3, median_interval_s="1.0",
                               max_interval_s="1.5")
        self.sc = Scene(tmp_path, *plans)
        sc = self.sc
        (sc.root / "scans").mkdir(parents=True, exist_ok=True)
        for f in plans:
            (sc.root / "scans" / f"scan-{f['scan_id']}.json").write_text(
                json.dumps(dict(detection(f), plans=[p["plan_id"] for p in plans
                                                     if p["scan_id"] == f["scan_id"]],
                                plans_issued=len(plans))))
        self.book = Book(coins={"COINA": (szd, mark)}, now_ms=sc.t * 1000)
        self.main = Mainnet({"COINA": main or mark}, candles=candles)
        sc.service.fermer()
        sc.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT,
                                "repertoire": str(sc.approval), "momentum": str(sc.root)},
                               transport=sc.double, now=lambda: utc(sc.t),
                               testnet_info=self.book.http)
        self.sent, self.edits = [], []
        self.crash_next = False
        self.agent = AGENT
        self.p = T.paths(sc.root)
        self.p["dir"].mkdir(parents=True, exist_ok=True)
        Journal(self.p["journal"]).append({"event": "block", "candidate": tg.STRATEGY_ID,
                                           "why": "armed at install"})
        if go:
            self.write_go()
            _unblock()(journal_path=self.p["journal"], candidate=tg.STRATEGY_ID,
                       run=CAMPAIGN, why="GO Vincent (test)")
        self.gate = gate or Gate()
        self.trader = self.new_trader()
        self.opening = self.trader.open_campaign()
        self.trader.cycle()

    def write_go(self, **over):
        go = {"campaign": CAMPAIGN, "network": "testnet", "account": ACCOUNT,
              "modules_sha256": campaign.modules_digest(),
              "not_before": utc(self.sc.t - 60), "not_after": utc(self.sc.t + 7 * 86400)}
        go.update(over)
        self.p["go"].write_text(json.dumps(go))

    def _send(self, text):
        """The message's id is its place in `sent`; an edit rewrites it there."""
        if self.crash_next:
            self.crash_next = False
            raise Crash()
        self.sent.append(text)
        return len(self.sent) - 1

    def _edit(self, mid, text):
        if self.crash_next:
            self.crash_next = False
            raise Crash()
        self.sent[mid] = text
        self.edits.append((mid, text))

    def new_trader(self):
        tx = _SignedTransport("testnet", account_address=ACCOUNT,
                              signer=_CloidSigner(self.book.signer), http=self.book.http)
        ex = Executor(Journal(self.p["journal"]), tx, candidate=tg.STRATEGY_ID)
        return T.Trader(root=self.sc.root, approval_dir=self.sc.approval, executor=ex,
                        send=self._send, edit=self._edit, clock=lambda: self.sc.t, gate=self.gate,
                        mainnet_post=self.main, agent_address=lambda: self.agent)

    def restart(self):
        self.trader.close()
        self.trader = self.new_trader()
        self.trader.open_campaign()

    def notify(self):
        return notify.Notifier(root=self.sc.root, approval_dir=self.sc.approval,
                               transport=self.sc.double, jeton=JETON, chat=CHAT,
                               clock=lambda: self.sc.t, testnet_info=self.book.http).run()

    def confirm(self, pid=PID):
        assert self.sc.press("a", pid)["verdict"] == "confirmation_demandee"
        return self.sc.press("c", pid)

    def cycle(self, dt=11):
        self.sc.t += dt
        self.book.t = max(self.book.t, self.sc.t * 1000)
        return self.trader.cycle()

    def tick(self, mark, main=None):
        self.book.tick("COINA", mark)
        self.main.mids["COINA"] = str(main or mark)

    def orders(self, **match):
        return [c for c in self.book.calls if c["verb"] == "order"
                and all(c.get(k) == v for k, v in match.items())]

    def lines(self, name):
        return registry.read(self.sc.approval / name)["lines"]

    def log(self, event=None):
        return [l for l in registry.read(self.p["trades"])["lines"]
                if event is None or l["event"] == event]

    def stops(self):
        return {oid: o for oid, o in self.book.resting.items() if o["trigger"] is not None}

    def held(self):
        return self.book.positions.get("COINA", D(0))


def opened(tmp_path, **kw):
    tn = TN(tmp_path, **kw)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    return tn


# -- the order Confirm sends ---------------------------------------------------------------

def test_the_card_names_the_testnet_order_and_its_price(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    p = next(l for l in tn.lines("intentions.jsonl") if l.get("event") == "proposée")
    assert (p["network"], p["account"]) == ("testnet", ACCOUNT)
    #: THE FICHE SEALS CAPS (2026-10-04): the buy limit and the capital's worth at the stop
    assert (p["limit_px"], p["quantity"]) == (3.5333, 3144.0)
    tn.sc.open(PID)
    card = tn.sc.double.envoyes[tn.sc.card(PID)]
    assert "Price <b>3.4500</b>" in card["text"] and card["text"].count("Testnet") == 1
    #: the card's estimate reads the plan's size precision (2 decimals in this example)
    assert "Entry <b>≤ 3.5333</b>" in card["text"] and "Size <b>≈ 370.37 COINA</b>" in card["text"]
    assert card["reply_markup"] is not None                # Approve trade / Reject
    tn.sc.press("a", PID)
    screen = tn.sc.double.envoyes[tn.sc.card(PID)]["text"]
    assert "Order: buy <b>≈ 370.37 COINA</b> at ≤ <b>3.4500</b>" in screen
    assert "Stop loss <b>3.1800</b>" in screen and "Target <b>3.6200</b>" in screen
    assert "Risk <b>−$100.00</b> at 3.4500 (1 %)" in screen
    assert tn.book.calls == []                       # nothing before Confirm


@pytest.mark.parametrize("mark,why", [("3.54", "above the buy limit 3.5333"),
                                      ("3.625", "at or over the Target 3.620")],
                         ids=["above-max", "target"])
def test_approve_is_refused_at_the_press_outside_the_plan(tmp_path, sdk_types, mark, why):
    tn = TN(tmp_path, mark=mark)
    tn.notify()
    out = tn.sc.press("a", PID)
    assert out["condition"] == "entree" and why in out["reponse"]
    assert not tn.lines("decisions.jsonl")


def test_confirm_is_refused_if_the_price_reached_the_stop_after_approve(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.sc.press("a", PID)
    tn.book.marks["COINA"] = D("3.17")
    out = tn.sc.press("c", PID)
    #: Testnet's price under the plan's stop: Testnet refuses, the plan is not called over
    assert out["condition"] == "entree" and "at or under the plan's stop 3.180" in out["reponse"]
    assert not tn.lines("decisions.jsonl")


def test_confirm_sends_one_ioc_at_the_ask_sized_at_that_limit_then_protects_the_fill(
        tmp_path, sdk_types):
    """Vincent, 2026-10-04: the size is computed at the IOC limit really sent —
    the Testnet ask read when the order leaves — 1 % of the reference capital
    ($10,000 here) between it and the stop: 100 / (3.45 − 3.18) → 370."""
    tn = opened(tmp_path)
    entry = tn.orders(buy=True)
    assert len(entry) == 1
    assert entry[0]["type"] == {"limit": {"tif": "Ioc"}} and entry[0]["px"] == 3.45
    assert entry[0]["sz"] == 370.0 and entry[0]["reduce_only"] is False
    assert entry[0]["expires_after"] is not None
    assert tn.held() == 370
    [stop] = tn.stops().values()
    assert (stop["trigger"], stop["sz"], stop["reduce_only"]) == (D("3.18"), 370, True)
    [sale] = [o for o in tn.book.resting.values() if o["trigger"] is None]
    assert (sale["limit"], sale["sz"], sale["reduce_only"]) == (D("3.62"), 123, True)
    #: THE THREE PRICES KEPT APART in the trade log
    sent = tn.log("sent")
    assert len(sent) == 1, sent
    assert (sent[0]["ask"], sent[0]["limit_px"], sent[0]["quantity"]) == ("3.45", "3.45", "370")
    #: ONE MESSAGE, edited: sent once, then rewritten in place
    [message] = tn.sent
    assert message.startswith("<b>#1 COINA · Position open</b> · Testnet")
    assert "Size <b>370 COINA</b>" in message and "Entry <b>3.45</b>" in message
    assert "RR <b>0.6</b> · risk <b>−$99.90</b> (1.0 %)" in message
    assert "Stop loss <b>3.18</b> ✓" in message and "Target <b>3.62</b> · sell <b>123</b> ✓" in message
    assert [l["stage"] for l in tn.log("message") if l["state"] in ("sent", "edited")] \
        == ["sent", "filled", "protected", "target_sale"]
    d = tn.sc.store.load(PID)["execution"]["declared"]
    assert (d["venue"], d["entry_price"], d["size"]) == ("Hyperliquid Testnet", "3.45", "370")
    assert d["off_plan"] == []


def test_the_order_never_exceeds_one_percent_at_its_limit_nor_the_buy_limit(tmp_path,
                                                                            sdk_types):
    """The bound: size × (limit − stop) ≤ 1 % of the reference capital, the
    limit never above the buy limit the fiche seals."""
    tn = opened(tmp_path)
    [entry] = tn.orders(buy=True)
    assert D(str(entry["sz"])) * (D(str(entry["px"])) - D("3.18")) <= D(100)
    assert entry["px"] <= 3.5333


def test_an_ask_above_the_buy_limit_when_the_order_leaves_sends_nothing(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    tn.tick("3.54")                                    # above the buy limit after Confirm
    tn.cycle(dt=2)
    assert tn.orders(buy=True) == [] and tn.held() == 0
    assert any("no trade" in t and "the Testnet ask 3.54 is above the buy limit 3.5333" in t
               for t in tn.sent)


def test_a_partial_fill_is_protected_for_exactly_what_the_exchange_holds(tmp_path,
                                                                        sdk_types):
    tn = TN(tmp_path)
    tn.book.ioc_fraction = D("0.5")
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert tn.held() == 185
    [stop] = tn.stops().values()
    assert stop["sz"] == 185 == tn.held()
    [sale] = [o for o in tn.book.resting.values() if o["trigger"] is None]
    assert sale["sz"] == 61                            # a third of what was filled
    assert any("Size <b>185 COINA</b> of 370" in t
               for t in tn.sent)


def test_nothing_filled_within_the_limit_is_no_trade_and_frees_the_contract(tmp_path,
                                                                           sdk_types):
    tn = TN(tmp_path)
    tn.book.ioc_fraction = D(0)                        # nothing matches at the limit
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    tn.cycle()
    assert tn.held() == 0 and tn.stops() == {}
    assert any("Not executed" in t and "Nothing is held" in t for t in tn.sent)
    assert [l["outcome"] for l in tn.log("closed")] == ["not filled"]
    assert T.read_state(tn.sc.root, tn.sc.t * 1000)["busy"] == {}


# -- one active trade per contract and account ------------------------------------------

OTHER = "mbs-COINA-2026100100-2026100112"


def add_second_plan(tn):
    """A second plan on the same contract, detected later, proposed then."""
    f = v3_fiche(plan_id=OTHER, scan_id="h4-2026-10-02T04")
    f["follow"] = dict(f["follow"], observations=3, median_interval_s="1.0",
                       max_interval_s="1.5")
    tn.sc.store.save(f)
    (tn.sc.root / "scans" / f"scan-{f['scan_id']}.json").write_text(
        json.dumps(dict(detection(f), scan_id=f["scan_id"], plans=[OTHER])))
    tn.notify()


def test_a_second_approval_during_an_active_trade_creates_no_order(tmp_path, sdk_types):
    tn = opened(tmp_path)
    add_second_plan(tn)
    calls = len(tn.book.calls)
    other = OTHER
    out = tn.sc.press("a", other)
    assert out["condition"] == "entree"
    assert "a trade (#1) is active on COINA" in out["reponse"]
    #: EVEN A DECISION THAT REACHED THE REGISTRY sends nothing: the trader reads
    #: the account and the journal again before any order.
    from openinterests.research.machine.l4 import publication as P
    tn.sc.service.fermer()                             # the service holds the decisions' lock
    prop = next(l for l in tn.lines("intentions.jsonl") if l.get("event") == "proposée"
                and other in l["objective"])
    publisher = P.Publisher(tn.sc.approval / "decisions.jsonl", now=lambda: utc(tn.sc.t))
    try:
        line = publisher.decide({"event": "approuvée", "intention_id": prop["intention_id"],
                                 "nonce": prop["nonce"], "not_before": prop["not_before"],
                                 "not_after": prop["not_after"]})
        publisher.publish({"intention_id": prop["intention_id"], "sha": line["sha"]})
    finally:
        publisher.close()
    tn.cycle(dt=2)
    assert len(tn.book.calls) == calls
    assert tn.log("no_trade")[-1]["why"].startswith(
        "a position is already open on COINA")
    assert any("no trade" in t and "one trade at a time" in t for t in tn.sent)


def test_an_uncertain_order_outcome_blocks_the_contract(tmp_path, sdk_types):
    tn = TN(tmp_path)
    Journal(tn.p["journal"]).append({"event": "undetermined", "coin": "COINA",
                                     "why": "test: an outcome not read yet"})
    tn.trader.cycle()
    tn.notify()
    out = tn.sc.press("a", PID)
    assert "is not confirmed yet" in out["reponse"]
    assert tn.book.calls == []


def test_a_new_trade_is_possible_once_the_exit_and_its_orders_are_confirmed(tmp_path,
                                                                            sdk_types):
    tn = opened(tmp_path)
    tn.tick("3.17")                                    # the stop fills on Testnet
    tn.cycle()
    tn.cycle()
    assert tn.held() == 0 and tn.book.resting == {}
    exit_text = next(t for t in tn.sent if "Closed · Stop" in t)
    assert "Result <b>−$" in exit_text and "−1.0R" in exit_text
    assert [l["intention_id"] for l in tn.log("closed")]
    tn.tick("3.45")
    tn.cycle()
    assert T.read_state(tn.sc.root, tn.sc.t * 1000)["busy"] == {}
    add_second_plan(tn)
    assert tn.confirm(OTHER)["verdict"] == "approuvée"
    tn.cycle(dt=2)
    assert len(tn.orders(buy=True)) == 2 and tn.held() == 370


# -- the remaining quantity stays protected --------------------------------------------

def test_a_target_touched_without_a_fill_is_no_sale(tmp_path, sdk_types):
    tn = opened(tmp_path)
    [sale_oid] = [oid for oid, o in tn.book.resting.items() if o["trigger"] is None]
    tn.book.queued.add(sale_oid)
    tn.tick("3.63")
    tn.cycle()
    assert tn.held() == 370
    assert not any("a third sold" in t for t in tn.sent)
    assert tn.sc.store.load(PID)["execution"]["sales"] == []


def test_the_target_sale_fill_resizes_the_stop_of_the_rest(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.tick("3.62")
    tn.cycle()
    assert tn.held() == 247
    [stop] = tn.stops().values()
    assert (stop["sz"], stop["trigger"]) == (247, D("3.18"))
    #: said on the trade's one message, edited (one object per trade, 2026-10-06)
    assert any("a third sold" in t and "sold <b>123</b> at <b>3.62</b> ✓" in t for t in tn.sent)
    assert tn.sc.store.load(PID)["execution"]["sales"][0]["size"] == "123"


def candles_rising(end_ms, n=30, start=D("3.40"), step=D("0.015")):
    first = end_ms // H4 * H4 - n * H4
    return {first + i * H4: (start + i * step, start + i * step - D("0.02"))
            for i in range(n)}


def test_after_plus_2r_the_stop_trails_on_mainnet_candles_then_the_target_sale_resizes_it(
        tmp_path, sdk_types):
    plan = v3_fiche()
    plan["target"] = dict(plan["target"], price="4.20")
    tn = TN(tmp_path, plan)
    tn.main.candles["COINA"] = candles_rising(tn.sc.t * 1000)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    tn.tick("4.00")                                    # +2R from the fill 3.45: 3.99
    tn.cycle()
    tn.cycle()
    [stop] = tn.stops().values()
    level = tn.log("level")[-1]["level"]
    assert stop["trigger"] == D(level) > D("3.18") and stop["sz"] == 370
    assert "candleSnapshot" in tn.main.reads          # Mainnet's candles, not Testnet's
    assert not any("trailing" in t.lower() for t in tn.sent)    # no message per move
    tn.tick("4.20")
    tn.cycle()
    tn.cycle()
    [stop] = tn.stops().values()
    assert (stop["sz"], stop["trigger"]) == (247, D(level))


def test_a_triggered_stop_stays_uncertain_until_testnet_confirms_its_fill(tmp_path,
                                                                         sdk_types):
    tn = opened(tmp_path)
    tn.book.triggered_reads = 2
    tn.tick("3.17")
    tn.cycle()
    assert any("not confirmed by Testnet" in t for t in tn.sent)
    assert not any("exit ·" in t for t in tn.sent)
    for _ in range(3):
        tn.cycle()
    assert any("Closed · Stop" in t for t in tn.sent)


def test_a_stop_removed_at_the_exchange_is_placed_again(tmp_path, sdk_types):
    tn = opened(tmp_path)
    [stop_oid] = tn.stops()
    tn.book.cancel("COINA", tn.book.resting[stop_oid]["cloid"])
    tn.cycle()
    [stop] = tn.stops().values()
    assert stop["sz"] == 370 == tn.held()


def test_a_rejected_stop_raises_the_unprotected_alert(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    original = tn.book.order

    def refuse_triggers(name, is_buy, sz, px, order_type, reduce_only, cloid):
        if "trigger" in order_type:
            tn.book.calls.append({"verb": "order", "type": order_type})
            return {"status": "ok", "response": {"type": "order", "data": {
                "statuses": [{"error": "Invalid trigger price."}]}}}
        return original(name, is_buy, sz, px, order_type, reduce_only, cloid)

    tn.book.order = refuse_triggers
    tn.cycle(dt=2)
    assert any(t.startswith("⚠️") and "position NOT protected" in t for t in tn.sent)


# -- restarts and messages ---------------------------------------------------------------

def test_a_restart_repeats_no_message_and_keeps_the_protection(tmp_path, sdk_types):
    tn = opened(tmp_path)
    before, calls = list(tn.sent), len(tn.book.calls)
    tn.restart()
    tn.cycle()
    tn.cycle()
    assert tn.sent == before
    assert len(tn.book.calls) == calls and len(tn.stops()) == 1


def test_an_alert_cut_by_a_stop_is_sent_again_and_marked(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.book.triggered_reads = 9                        # the stop's outcome stays unread
    tn.tick("3.17")
    tn.crash_next = True
    with pytest.raises(Crash):
        tn.cycle()
    tn.restart()
    tn.cycle()
    [alert] = [t for t in tn.sent if "not confirmed by Testnet" in t]
    assert alert.startswith(T.REPEAT)


def test_a_cycle_message_cut_by_a_stop_is_recorded_unknown_not_repeated(tmp_path,
                                                                       sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()
    tn.crash_next = True
    with pytest.raises(Crash):
        tn.cycle(dt=2)                                 # the « order sent » message
    tn.restart()
    tn.cycle()
    #: THE ONE MESSAGE, cut while sent: its id is unknown, so the next stage
    #: sends it anew, whole — never the cut text repeated
    cut = [l for l in tn.log("message") if l["key"].endswith(":cycle") and l.get("stage") == "sent"]
    assert [l["state"] for l in cut] == ["sending"]
    assert len(tn.sent) == 1 and "Position open" in tn.sent[0]
    assert len(tn.stops()) == 1                        # the fill is still protected


def test_a_confirmation_made_while_the_trader_was_stopped_sends_nothing(tmp_path,
                                                                       sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.trader.close()
    tn.confirm()
    tn.trader = tn.new_trader()
    tn.trader.open_campaign()
    tn.trader.cycle()
    assert tn.book.calls == []
    assert any("no trade" in t and "confirm a new card" in t for t in tn.sent)


# -- two networks, one contract ------------------------------------------------------------

def test_testnet_and_mainnet_prices_apart_send_nothing(tmp_path, sdk_types):
    tn = TN(tmp_path, mark="3.45", main="3.40")      # 1.5 % apart
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert tn.book.calls == []
    assert "away from Mainnet's 3.40" in tn.log("no_trade")[-1]["why"]


def test_an_open_trade_drifting_from_mainnet_raises_one_alert(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.tick("3.45", main="3.30")
    tn.cycle()
    tn.cycle()
    assert sum("away from Mainnet's 3.30" in t for t in tn.sent) == 1


# -- the campaign, and the Mainnet risk -------------------------------------------------------

def test_without_the_go_the_card_is_a_recommendation_and_nothing_is_sent(tmp_path,
                                                                         sdk_types):
    tn = TN(tmp_path, go=False)
    assert tn.opening["open"] is False
    tn.notify()
    p = next(l for l in tn.lines("intentions.jsonl") if l.get("event") == "proposée")
    assert p["network"] == "paper"
    assert tn.book.calls == []


@pytest.mark.parametrize("go", [{"network": "mainnet"}, {"modules_sha256": {}},
                                {"account": "0x" + "d4" * 20}],
                         ids=["mainnet", "other-code", "other-account"])
def test_a_go_for_anything_else_opens_nothing(tmp_path, sdk_types, go):
    tn = TN(tmp_path)
    tn.write_go(**go)
    tn.restart()
    assert tn.trader.opened is False


def test_a_withdrawal_gate_not_refused_arms_the_breaker(tmp_path, sdk_types):
    tn = TN(tmp_path, gate=Gate("accepted"))
    assert tn.opening["open"] is False
    assert Journal(tn.p["journal"]).read()[-1]["event"] == "block"


def test_a_testnet_trade_adds_no_mainnet_risk(tmp_path, sdk_types):
    tn = opened(tmp_path)
    f = tn.sc.store.load(PID)
    assert risk.residual(f) == 0
    other = v3_fiche(plan_id="mbs-COINB-x", instrument="COINB")
    assert risk.exposure([f, other], other)["waiting_pct"] == D("0.75")


# -- the rest protected through restarts, on the state read from the exchange -------------

def test_through_restarts_the_rest_stays_protected_partial_sale_and_trailing(tmp_path,
                                                                           sdk_types):
    plan = v3_fiche()
    plan["target"] = dict(plan["target"], price="3.90")       # under +2R (3.99)
    tn = TN(tmp_path, plan)
    tn.main.candles["COINA"] = candles_rising(tn.sc.t * 1000)
    tn.book.ioc_fraction = D("0.5")
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert tn.held() == 185 and [o["sz"] for o in tn.stops().values()] == [185]
    tn.restart()
    tn.tick("3.90")                                    # the Target sale fills: 61
    tn.cycle()
    tn.restart()
    tn.cycle()
    assert tn.held() == 124 and [o["sz"] for o in tn.stops().values()] == [124]
    tn.tick("4.00")                                    # +2R: the rest trails
    tn.cycle()
    tn.restart()
    tn.cycle()
    [stop] = tn.stops().values()
    assert stop["sz"] == 124 == tn.held() and stop["trigger"] > D("3.18")
    sent = list(tn.sent)
    tn.restart()
    tn.cycle()
    assert tn.sent == sent                             # nothing said twice


def test_a_stop_between_the_new_stop_and_the_old_ones_cancel_keeps_one_stop(tmp_path,
                                                                          sdk_types):
    tn = opened(tmp_path)
    tn.tick("3.62")                                    # the sale fills: the stop is replaced
    real = tn.trader._cancel

    def crash(cloid):
        raise Crash()

    tn.trader._cancel = crash
    with pytest.raises(Crash):
        tn.cycle()
    assert len(tn.stops()) == 2                        # new one accepted, old one still there
    tn.trader._cancel = real
    tn.restart()
    tn.cycle()
    tn.cycle()
    [stop] = tn.stops().values()
    assert stop["sz"] == 247 == tn.held()


def test_a_triggered_stop_read_after_a_restart_ends_the_trade_once(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.book.triggered_reads = 1
    tn.tick("3.17")
    tn.restart()
    for _ in range(3):
        tn.cycle()
    assert tn.held() == 0
    assert sum("Closed · Stop" in t for t in tn.sent) == 1
    assert len(tn.log("closed")) == 1


# -- each reason to send nothing, alone ---------------------------------------------------

from openinterests.research.momentum_breakout import testnet as TNM  # noqa: E402

QUIET = dict(mark="3.45", positions=[], open_orders=[], undetermined=False, in_flight=[],
             listed=True, mainnet="3.45", divergence=D("0.01"))


@pytest.mark.parametrize("change,why", [
    ({}, None),
    ({"positions": [{"coin": "COINA", "net": 5.0}]}, "position is already open"),
    ({"open_orders": [{"coin": "COINA", "oid": 1, "qty": 1.0}]}, "an order is live"),
    ({"undetermined": True}, "not confirmed yet"),
    ({"in_flight": ["0xabc"]}, "not confirmed yet"),
    ({"listed": False}, "not listed on Testnet"),
    ({"mark": None}, "no price could be read"),
    ({"mark": "3.18"}, "at or under the stop"),
    ({"mark": "3.62"}, "is already reached"),
    ({"mainnet": None}, "no Mainnet price"),
    ({"mainnet": "3.40"}, "away from Mainnet's"),
    ({"positions": [{"coin": "COINB", "net": 5.0}]}, None),
], ids=["sent", "position", "live-order", "undetermined", "in-flight", "unlisted",
        "no-price", "stop", "target", "no-mainnet", "apart", "other-contract"])
def test_each_reason_to_send_nothing(change, why):
    got = TNM.why_no_trade(plan=v3_fiche(), **dict(QUIET, **change))
    assert (got is None) if why is None else (why in got), got


def test_the_size_at_the_buy_limit_is_the_smallest_the_rule_gives():
    """The plan is executable at any limit when it is at the buy limit:
    100 / (3.5333 − 3.18) → 283; the value cap binds only near the stop."""
    assert TNM.size_for(v3_fiche(), 0) == (D(283), "")
    assert TNM.size_for(v3_fiche(), 2) == (D("283.04"), "")
    assert TNM.size_at(v3_fiche(), D("3.45"), 0) == (D(370), "")
    #: a limit one tick over the stop: the reference capital's worth, not more
    assert TNM.size_at(v3_fiche(), D("3.1801"), 0) == (D(3144), "")


def test_a_go_window_that_ended_sends_nothing(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.write_go(not_after=utc(tn.sc.t + 1))
    tn.restart()
    tn.sc.t += 5
    tn.confirm()
    tn.cycle(dt=2)
    assert not tn.orders(buy=True)


def test_a_consumed_approval_that_reached_no_exchange_is_no_trade(tmp_path, sdk_types):
    """The runner proved nothing was sent (its window closed, or the breaker
    refused the order after the consumption): never announced as sent."""
    tn = TN(tmp_path)
    tn.notify()
    tn.confirm()

    class Runner:
        def envoyer(self, ident, *, boundary, within=None):
            return {"event": "issue", "nature": "locale", "issue": "non_envoyée",
                    "raison": "fenêtre close"}

        def close(self):
            pass

    tn.trader._runner_factory = Runner
    tn.cycle(dt=2)
    assert not any("order sent" in t for t in tn.sent)
    assert tn.log("no_trade")[-1]["why"] == "nothing reached Testnet (fenêtre close)"


# -- the process: Testnet only ---------------------------------------------------------------

def _script():
    spec = importlib.util.spec_from_file_location(
        "momentum_trader", ROOT / "scripts" / "machine" / "momentum_trader.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_process_builds_testnet_only_and_never_reads_a_network(tmp_path, sdk_types):
    script = _script()
    book = Book()
    env = {"OI_MOMENTUM_DIR": str(tmp_path / "m"), "OI_APPROVAL_DIR": str(tmp_path / "a"),
           "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1", "HL_ACCOUNT_ADDRESS": ACCOUNT,
           "OI_NETWORK": "mainnet"}
    trader = script.build(env, telegram=object(), signer=_CloidSigner(book.signer),
                          http=book.http)
    try:
        assert trader.tx.network == "testnet" and trader.account == ACCOUNT
        assert script.NETWORK == "testnet"            # a constant, not a setting
    finally:
        trader.close()


def test_the_process_refuses_to_start_without_its_account(tmp_path):
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_APPROVAL_DIR": str(tmp_path),
           "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1"}
    assert _script().main(env) == 2


def test_the_plan_page_shows_what_testnet_did_apart_from_the_mainnet_levels(tmp_path,
                                                                          sdk_types):
    from openinterests.research.momentum_breakout import pages, testnet
    tn = opened(tmp_path)
    tn.tick("3.17")
    tn.cycle()
    tn.cycle()
    done = testnet.summary(tn.log())
    f = dict(tn.sc.store.load(PID), testnet_trade=done[PID])
    page = pages.render_plan(f, rendered_ms=tn.sc.t * 1000)
    assert "Testnet trade" in page and "the levels above are computed on Mainnet" in page
    assert "370 at 3.45" in page and "Messages</" in page and "all delivered" in page


# -- the read budget shared with the detection never delays an order -----------------------

class NoSleep(BaseException):
    """A wait on the budget — outside `Exception`, so no handler swallows it."""


def test_a_confirmation_during_the_detection_s_priority_is_sent_without_waiting(
        tmp_path, sdk_types):
    """The 4h detection holds the shared read budget's priority (up to two
    minutes); the trader's few Mainnet reads are COUNTED in that budget but
    never wait on it: an order confirmed then leaves at once, and the open
    trades stay managed."""
    from openinterests.research.momentum_breakout import candles as cd

    def no_sleep(_s):
        raise NoSleep()

    detection = cd.pacer_for(tmp_path / "shared", "detect", priority=True)
    detection.hold()
    tn = TN(tmp_path)
    tn.trader._pacer = cd.pacer_for(tmp_path / "shared", "trader", sleep=no_sleep)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    assert len(tn.orders(buy=True)) == 1 and tn.held() == 370
    ledger = [json.loads(l) for p in (tmp_path / "shared" / "reads").glob("reads-*.jsonl")
              for l in p.read_text().splitlines()]
    assert any(l["who"] == "trader" and l["w"] == 2 for l in ledger)


# -- a reboot of the VPS: the key is gone from /run, the trader stays stopped -----------

from openinterests.research.momentum_breakout import watch as W  # noqa: E402


def look(tn, said):
    return W.run(tn.sc.root, read=tn.book.http, send=said.append,
                 now_ms=tn.sc.t * 1000)


def test_the_watch_is_silent_while_the_trader_never_ran_or_runs(tmp_path, sdk_types):
    said = []
    assert W.run(tmp_path / "nothing", read=None, send=said.append, now_ms=0) is None
    tn = opened(tmp_path)
    assert look(tn, said) is None and said == []


def test_after_a_reboot_the_stop_is_seen_on_testnet_the_operator_alerted_then_resumed(
        tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.trader.close()                                  # the VPS reboots: no key, no trader
    tn.sc.t += 180
    said = []
    look(tn, said)
    [alert] = said
    assert "Testnet trader stopped" in alert
    assert "COINA 370 held — protected: stop at 3.18 for 370 · Target sale at 3.62 for 123" \
        in alert
    assert "put the key back in /run, then start the trader" in alert
    tn.sc.t += 60
    look(tn, said)
    assert len(said) == 1                              # once per stop of the trader
    [stop_oid] = tn.stops()                            # the stop disappears meanwhile
    tn.book.cancel("COINA", tn.book.resting[stop_oid]["cloid"])
    tn.sc.t += 60
    look(tn, said)
    assert "⚠️ NOT protected: no stop resting" in said[-1]
    #: THE KEY PUT BACK, the trader started: the same GO, the operator's
    #: disarming still in the journal — it checks its agent, reconciles and
    #: protects again, and the watch says it runs.
    tn.trader = tn.new_trader()
    assert tn.trader.open_campaign()["open"] is True
    tn.cycle()
    [stop] = tn.stops().values()
    assert stop["sz"] == 370 == tn.held()
    look(tn, said)
    assert "Testnet trader running again" in said[-1]


def test_a_key_put_back_that_is_not_the_accounts_agent_opens_nothing(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.trader.close()
    tn.agent = "0x" + "b8" * 20
    tn.trader = tn.new_trader()
    opening = tn.trader.open_campaign()
    assert opening == {"open": False,
                       "why": "the key is not an agent of the Testnet account named by the GO"}


def test_the_watch_holds_no_key_and_refuses_one(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "watch_script", ROOT / "scripts" / "machine" / "momentum_trader_watch.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_TG_TOKEN_AGENT": "t", "OI_TG_CHAT_AGENT": "1",
           "HL_AGENT_KEY": "x"}
    assert module.main(["--dry-run"], env) == 2


def test_the_key_script_never_prints_a_value():
    script = (ROOT / "scripts" / "machine" / "momentum_testnet_key.sh").read_text()
    shell = script.split("<<'PY'")[0] + script.split("\nPY\n")[-1]
    assert "set -x" not in script and "echo $" not in shell
    assert 'print(f"{name}={value}")' in script        # into the ssh pipe only
    assert "| ssh -o BatchMode=yes" in script
    assert 'echo "written: 2 lines, mode' in script


# -- the card's picture (Vincent, 2026-10-04) -------------------------------------------------

def test_the_card_opens_as_its_4h_chart_and_its_screens_follow_in_its_caption(tmp_path,
                                                                            sdk_types):
    """With its picture drawn (`momentum_charts.py` after the detection), the
    card is a photo whose caption is the card; Approve, the confirmation and
    the decision rewrite that caption."""
    from openinterests.research.momentum_breakout import chart
    tn = TN(tmp_path)
    tn.notify()
    picture = chart.picture_path(tn.sc.root, PID)
    picture.parent.mkdir(parents=True, exist_ok=True)
    picture.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    tn.sc.open(PID)
    card = tn.sc.double.envoyes[tn.sc.card(PID)]
    assert card["photo"] == str(picture) and card["text"].startswith("<b>#1 COINA · LONG</b>")
    assert card["reply_markup"] is not None
    tn.sc.press("a", PID)
    assert tn.sc.double.envoyes[tn.sc.card(PID)]["text"].startswith("<b>Confirm #1 COINA?</b>")
    tn.sc.press("c", PID)
    assert "confirmed" in tn.sc.double.envoyes[tn.sc.card(PID)]["text"]


def test_without_its_picture_the_card_is_its_text(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.notify()
    tn.sc.open(PID)
    assert "photo" not in tn.sc.double.envoyes[tn.sc.card(PID)]


# -- a passing failure of Testnet is no alert (Vincent, 2026-10-04) -----------------------------

def test_a_single_502_raises_no_alert_a_lasting_failure_raises_one(tmp_path, sdk_types):
    import urllib.error
    tn = opened(tmp_path)
    real = tn.book.http
    failing = {"on": True}

    def flaky(body):
        if failing["on"]:                               # Testnet answers 502 to every read
            raise urllib.error.HTTPError("https://testnet", 502, "Bad Gateway", {}, None)
        return real(body)
    tn.book.http = flaky
    tn.restart()                                        # the trader reads through it
    tn.cycle()                                          # one failure: no alert
    assert not any("has not managed" in t for t in tn.sent)
    for _ in range(20):                                  # three minutes and more
        tn.cycle()
    assert sum("has not managed this trade" in t for t in tn.sent) == 1
    failing["on"] = False
    tn.cycle()
    assert tn.trader._failing == {}
