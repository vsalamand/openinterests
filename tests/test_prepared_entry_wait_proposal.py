"""THE PROPOSAL OF A WAIT (Mainnet readiness plan, M3, lot P3): what Approve and Confirm decide before the trigger.

- B — at once after the trigger: sealed `once · Ioc` with its CAPS (the price at most the trigger's level plus its
  share; the size at most the risk at that cap), and `send_after` naming the configuration and the entry's unit;
- C — a limit placed at the trigger close: sealed `limit · Gtc` at its EXACT price, the size at that price;
- written without Telegram (a wait is opened from Watching), under the next number, its recommendation's id read back;
- its quote is the sealed figures exactly (no book bound before the trigger), tagged with the sheet's `tif`."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import profile, quotes, testnet as tn
from tests.profile_scene import set_profile
from tests.test_strategies_arming import CONF, b_doc
from tests.test_strategies_hourly_engine import pass_at, put_in_service, root  # noqa: F401 - fixture
from tests.test_momentum_margin import WITHIN

ACCOUNT = "0x" + "c2" * 20


def _wait(root, tmp_path_factory, d=None):
    set_profile(root, "500")
    put_in_service(root, d=d)
    approval = tmp_path_factory.mktemp("approval")
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    return w, approval


def _propose(root, approval, w):
    return rt.propose_wait(root, approval, w, account=ACCOUNT, sz_decimals=2, now_ms=CONF + 600_000)


def test_b_is_sealed_at_once_with_its_caps_after_the_trigger(root, tmp_path_factory):
    w, approval = _wait(root, tmp_path_factory)
    line = _propose(root, approval, w)
    plan = profile.attach(root, recs.as_plan(w))
    cap = tn.max_price(plan, 2)
    assert (line["order"], line["tif"], line["limit_px"]) == ("once", "Ioc", cap) and cap == 11.155
    assert line["send_after"] == {"configuration": w["configuration"]["id"], "timeframe": "1h"}
    assert D(str(line["quantity"])) == tn.size_at(plan, cap, 2)[0]                  # the size at most the risk at the cap
    assert rt.rec_id_of(line) == w["id"] and "message_id" not in line
    assert registry.read(approval / "intentions.jsonl")["lines"][-1]["intention_id"] == line["intention_id"]


def test_c_is_sealed_a_limit_at_its_exact_price(root, tmp_path_factory):
    d = b_doc()
    d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "breakout_level"}
    w, approval = _wait(root, tmp_path_factory, d)
    line = _propose(root, approval, w)
    plan = profile.attach(root, recs.as_plan(w))
    assert (line["order"], line["tif"], line["limit_px"]) == ("limit", "Gtc", 11.1)    # the trigger's level, frozen
    assert w["order"]["rests_ms"] == 6 * 3_600_000                                     # the validity: 6 candles of 1h
    assert D(str(line["quantity"])) == tn.size_at(plan, 11.1, 2)[0]
    assert line["send_after"]["configuration"] == w["configuration"]["id"]


@pytest.mark.parametrize("tif", ["Ioc", "Gtc"])
def test_a_wait_s_quote_is_its_sealed_figures_no_book_bound_tagged_with_its_tif(root, tmp_path_factory, tif):
    w, approval = _wait(root, tmp_path_factory)
    line = _propose(root, approval, w)
    plan = profile.attach(root, recs.as_plan(w))
    q, why = quotes.quote(plan, book=D("99"), sz_decimals=2, limit_px=line["limit_px"], free=D("1000"),
                          bounds=WITHIN, max_leverage=10, sealed_qty=line["quantity"], prepared=tif)
    assert why == "" and q["tif"] == tif and D(q["limit_px"]) == D(str(line["limit_px"]))
    assert quotes.sendable(q, plan, book=D("99"), sz_decimals=2, free=D("1000"), bounds=WITHIN, max_leverage=10,
                           sealed_qty=line["quantity"]) == ""                         # far book: no bound


def test_the_circuit_reads_a_wait_s_plan_by_its_proposal(root, tmp_path_factory):
    from openinterests.research.momentum_breakout import record, trader
    w, approval = _wait(root, tmp_path_factory)
    line = _propose(root, approval, w)
    plan = trader.plan_of(root, record.Store(root), line, CONF + 600_000, at_send=True)
    assert plan["entry_window"]["max_price"] == w["entry"]["worst_entry"] and plan["initial_stop"] == w["stop"]
