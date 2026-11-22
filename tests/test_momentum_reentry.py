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

from openinterests.ideas import follow_service as fs
from openinterests.app import market_page as market, trades
from openinterests.notify import momentum as notify
from openinterests.orders import record
from openinterests.execution import testnet
from openinterests.simulation.model import signal_number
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
