"""ONE TRADE AT MOST PER MARKET, AND A NEW ONE ON THE SAME PLAN (Vincent,
2026-10-05, frozen UX D4b, PROPOSAL §8.5).

« Si le trade est clôturé, alors il doit être possible d'en trigger un autre
avec le même plan. » — « Après un stop, le plan est fini. » A trade closed by
hand while its plan is still valid moves to the plan's history (`trades` in
its fiche); the plan is proposed anew under a NEW number — a new intention, a
new order identifier — and decided by the same two presses. Its page says the
new risk before Approve: the plan's validity, the trades closed, and what a
stop on the new one would make with them. A stop, a trailing stop or a Target
ends the plan as before. A fiche written before this reads unchanged: its one
execution is the first trade of its list.
"""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import follow_service as fs
from openinterests.research.momentum_breakout import market, notify, record, testnet, trades
from openinterests.research.paper.model import signal_number
from tests.momentum_v3_example import PID
from tests.test_momentum_close_position import ask_close, closes, until_closed
from tests.test_momentum_testnet_trader import Crash, opened
from tests.test_momentum_web_decide import desk
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def proposals(tn):
    return [l for l in tn.lines("intentions.jsonl") if l.get("event") == "proposée"]


def closed_by_hand(tmp_path):
    tn = opened(tmp_path)
    ask_close(tn)
    until_closed(tn)
    assert [l["outcome"] for l in tn.log("closed")] == ["closed by you"]
    return tn


def log_lines(tn):
    return [l for l in tn.log()]


def test_a_trade_closed_by_hand_moves_to_history_and_the_plan_is_proposed_anew(tmp_path,
                                                                              sdk_types):
    tn = closed_by_hand(tmp_path)
    first = proposals(tn)[0]
    tn.notify()
    _, second = proposals(tn)
    assert signal_number(second["intention_id"]) == signal_number(first["intention_id"]) + 1
    assert second["cloid"] != first["cloid"] and second["message_id"] == first["message_id"]
    f = tn.sc.store.load(PID)
    [past] = f["trades"]
    assert (past["number"], past["intention_id"]) == (1, first["intention_id"])
    assert past["execution"]["state"] == "declared" and past["execution"]["declared"]["size"] == "370"
    assert f["execution"]["state"] == "not entered" and f["execution"]["declared"] is None
    assert f["trade_result"] is None
    assert (f["approval"]["number"], f["decision"]["choice"]) == (2, "pending")
    assert record.validate(f) == []
    #: decided like any other: two presses, one order under the new identifier
    d = desk(tn)
    assert d.state(PID)["panel"] == "to_decide"
    assert d.press(PID, "approve")["ok"] and d.press(PID, "confirm")["ok"]
    tn.cycle(dt=2)
    buys = tn.orders(buy=True)
    assert len(buys) == 2 and buys[1]["cloid"] != buys[0]["cloid"] and tn.held() > 0
    f = tn.sc.store.load(PID)
    assert f["execution"]["state"] == "declared" and len(f["trades"]) == 1


@pytest.mark.parametrize("ending", ["stop", "ended", "expired"])
def test_after_a_stop_or_once_the_plan_ended_nothing_is_proposed(tmp_path, sdk_types, ending):
    if ending == "stop":
        tn = opened(tmp_path)
        tn.tick("3.17")
        until_closed(tn)
    else:
        tn = closed_by_hand(tmp_path)
        f = tn.sc.store.load(PID)
        if ending == "ended":
            f["status"] = "closed"
        tn.sc.store.save(f)
        if ending == "expired":
            tn.cycle(dt=3 * 86400)                   # the trader still running, its state fresh
    tn.notify()
    assert len(proposals(tn)) == 1
    assert "trades" not in tn.sc.store.load(PID) or tn.sc.store.load(PID)["trades"] == []


def test_a_run_cut_after_the_proposal_adopts_it(tmp_path, sdk_types, monkeypatch):
    tn = closed_by_hand(tmp_path)
    original = notify.Notifier._reentered

    def cut(self, *a, **k):
        raise Crash()
    monkeypatch.setattr(notify.Notifier, "_reentered", cut)
    with pytest.raises(Crash):
        tn.notify()
    monkeypatch.setattr(notify.Notifier, "_reentered", original)
    tn.notify()
    tn.notify()
    assert len(proposals(tn)) == 2
    f = tn.sc.store.load(PID)
    assert f["approval"]["intention_id"] == proposals(tn)[1]["intention_id"] and len(f["trades"]) == 1


def test_the_journal_and_the_market_history_keep_each_trade(tmp_path, sdk_types):
    tn = closed_by_hand(tmp_path)
    tn.notify()
    tn.confirm()
    tn.cycle(dt=2)
    ask_close(tn)
    until_closed(tn)
    log = log_lines(tn)
    by = testnet.by_intention(log)
    assert [v["closed"]["outcome"] for v in by.values()] == ["closed by you", "closed by you"]
    fiches = [tn.sc.store.load(PID)]
    rows = market.history_rows(fiches, "COINA", summary=by, closes=market.closed_at(log),
                               now_ms=tn.sc.t * 1000)
    assert sorted(r["title"] for r in rows) == ["#1 · Close long", "#2 · Close long"]
    assert sorted(r["href"] for r in rows) == ["/momentum-breakout/coina/trade/1",
                                               "/momentum-breakout/coina/trade/2"]
    body = trades.journal_body(fiches, summary=by, closes=market.closed_at(log))
    assert body.count("Close long") == 2 and "2 trades" in body


def test_before_approve_the_page_says_the_new_risk_with_the_closed_trade(tmp_path, sdk_types):
    tn = closed_by_hand(tmp_path)
    tn.notify()
    log = log_lines(tn)
    by = testnet.by_intention(log)
    pnl = D(by[proposals(tn)[0]["intention_id"]]["closed"]["pnl_usd"])
    f = tn.sc.store.load(PID)
    page = market.plan_view(f, candles=[], capture=None, marks={"COINA": D("3.45")}, account=None,
                            now_ms=tn.sc.t * 1000, history=[], summary=by)
    from openinterests.research.momentum_breakout import telegram as tg
    n = tg.numbers(f, price=(D("3.45"), tn.sc.t * 1000))
    risk = (n["qty"] * (n["basis"] - n["stop"]))
    total = pnl - risk
    assert "Plan #1 is valid until" in page and "· 1 trade closed" in page
    page = page.replace("&#8288;", "")
    assert (f"A new trade is a new risk. With the closed trade ({market.money(pnl)}), a stop on this "
            f"one would make {market.money(total)} on plan #1") in page
    capital = D(f["reference_capital_usd"])
    assert f"{(abs(total) / capital * 100).quantize(D('0.1'))} % of the ${capital.normalize():f} capital" in page


def test_a_fiche_written_before_reads_unchanged(tmp_path):
    example = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                          "plan_example.json").read_text())
    assert "trades" not in example and record.validate(example) == []
    views = market.trade_views(example)
    assert views == [] or views[0]["approval"] == example["approval"]
    assert "trades" in json.loads(json.dumps(record.json_schema()))["properties"]
    assert "trades" not in record.json_schema()["required"]


def test_the_follow_drops_a_trade_archived_for_a_new_attempt(tmp_path):
    from tests.test_momentum_follow_service import E, S, service, stream
    svc, clock, store = service(tmp_path)
    t = stream(svc, clock, [3.512] * 5, start=E + S)
    pid = svc.tracked and next(iter(svc.tracked))

    def declare(f):
        f["execution"] = {"state": "declared", "suggested": f["execution"]["suggested"],
                          "declared": {"at": record.iso(E + 2 * S), "entry_price": "3.512",
                                       "size": "250.00", "confirmed_at": record.iso(t),
                                       "venue": "Hyperliquid Mainnet", "off_plan": []},
                          "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
        return f
    store.update(pid, declare)
    svc.reload(t)
    assert svc.tracked[pid].trade is not None
    t = stream(svc, clock, [3.6] * 3, start=t)
    archived = copy.deepcopy(store.load(pid)["execution"])

    def archive(f):
        f["trades"] = [{"number": 1, "intention_id": "x-1", "execution": f["execution"],
                        "trade_result": f["trade_result"], "closed_at": record.iso(t)}]
        f["execution"] = dict(f["execution"], state="not entered", declared=None, sales=[],
                              risk_taken_usd=None, risk_taken_pct=None)
        f["trade_result"] = None
        return f
    store.update(pid, archive)
    svc.last_reload = 10 ** 15                       # the reload has not seen it yet
    t = stream(svc, clock, [3.7] * 3, start=t)
    assert svc.tracked[pid].trade is not None
    svc.flush(t, force=True)
    f = store.load(pid)
    assert f["trade_result"] is None and f["execution"]["state"] == "not entered"
    svc.reload(t)
    assert svc.tracked[pid].trade is None
    assert f["trades"][0]["execution"] == archived
