"""THE CONTROL BEFORE THE ORDER, LOT 5d (timeframe mandate §3.5, proof 3): a configuration invalidated after its
recommendation was issued — recorded once by the engine at its unit's close, on each recommendation still to decide
— is refused at Approve and at Confirm, in the existing control (« Not takeable · setup invalidated · … »): no new
step, no order. Sent or filled, a recommendation keeps its frozen rules; a version before is never refused for it.

- the engine, on the hand-derived scene of `test_strategies_arming` (AVAX's Daily A–B–C, its 1h breakout at 05:00,
  then a Daily close 8.95 under C 9.0);
- the circuit, on the strict Testnet double of `test_recommendations_trader`."""
from __future__ import annotations

import json

from openinterests.research import recommendations as recs
from openinterests.research.machine.l4 import registry
from openinterests.research.strategies import engine
from tests.test_recommendations_trader import RecTN, _refused_at_the_send
from tests.test_strategies_armed_markets import pass_at
from tests.test_strategies_arming import BREAK, CONF, b_doc
from tests.test_strategies_hourly_engine import put_in_service, root  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

DAY = engine.DAY
WHY = "Daily close 8.95 under C 9.0"


def _long_lived():
    d = b_doc()
    d["result"]["composition"]["validity"] = {"kind": "candles", "n": "30"}          # open past the next Daily close
    return d


def test_the_engine_records_it_once_on_the_recommendation_still_to_decide(root):
    put_in_service(root, d=_long_lived())
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    assert recs.setup_refusal(recs.as_plan(r)) is None
    pass_at(root, CONF + DAY, after=((11.0, 8.8, 8.95),))
    pass_at(root, CONF + DAY + 3_600_000, after=((11.0, 8.8, 8.95),))
    [r] = engine.recommendations(root)
    assert [(e["kind"], e.get("why")) for e in r["events"]] == [("issued", None), ("setup_invalidated", WHY)]
    assert recs.setup_refusal(recs.as_plan(r)) == f"setup invalidated · {WHY}"


def test_a_filled_one_keeps_its_frozen_rules(root):
    put_in_service(root, d=_long_lived())
    pass_at(root, CONF)
    pass_at(root, BREAK)
    [r] = engine.recommendations(root)
    recs.note(root, r["id"], {"kind": "filled", "intention_id": "i1", "at_ms": BREAK + 60_000})
    pass_at(root, CONF + DAY, after=((11.0, 8.8, 8.95),))
    assert [e["kind"] for e in engine.recommendations(root)[0]["events"]] == ["issued"]


def _invalidate(s):
    path = s.tn.sc.root / "recommendations" / f"{s.r['id']}.json"
    return lambda: path.write_text(json.dumps({**s.r, "events": s.r["events"] + [
        {"at": "2026-10-10T16:00:30.000Z", "kind": "setup_invalidated", "why": WHY, "close_ms": 0}]}))


def test_confirmed_then_invalidated_the_trader_sends_nothing(tmp_path, sdk_types):
    s = RecTN(tmp_path)
    _refused_at_the_send(s, _invalidate(s), f"setup invalidated · {WHY}")


def test_refused_at_approve_on_the_card_and_on_the_page(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout.web_decide import Desk, Sessions
    s = RecTN(tmp_path)
    _invalidate(s)()
    s.tap("o", s.proposal()["message_id"])
    card = registry.read(s.tn.sc.approval / "cartes.jsonl")["lines"][-1]["message_id"]
    out = s.tap("a", card)
    assert out["verdict"] != "confirmation_demandee" and f"setup invalidated · {WHY}" in out["reponse"]
    d = Desk(s.tn.sc.service, Sessions(tmp_path / "sessions.json", clock=lambda: s.tn.sc.t))
    assert f"setup invalidated · {WHY}" in (d.state(s.r["id"]).get("refusal") or "")
    assert d.press(s.r["id"], "approve")["ok"] is False


def test_a_version_before_is_never_refused_for_it(tmp_path, sdk_types):
    """§6: a recommendation without a recorded configuration — every version before — carries no such event; its
    order is sent as today."""
    s = RecTN(tmp_path)
    assert "setup_invalidated" not in recs.as_plan(s.r)
    s.confirm()
    s.tn.cycle(dt=2)
    assert len(s.tn.orders(buy=True)) == 1 and s.tn.log("no_trade") == []


def test_a_structural_exit_is_read_at_its_unit_s_close_alone(root):
    """§3.6, one hourly timer: a Daily « close < C » rule reads its Daily candles at the pass of 00:00 — not at the
    passes in between, unless the pass of its last close is missing."""
    rule = {"kind": "structural_exit", "timeframe": "Daily", "side": "below", "name": "C", "price": "9.0"}
    r = {"schema": engine.SCHEMA, "id": "x--AVAX-1", "instrument": "AVAX", "status": "open", "valid_until_ms": 0,
         "strategy": {"id": "x", "version": 1}, "issued_at": "2026-10-01T00:00:00.000Z", "events": [],
         "exit_rule": rule}
    (root / engine.DIR).mkdir(exist_ok=True)
    (root / engine.DIR / "x--AVAX-1.json").write_text(json.dumps(r))
    recs.note(root, r["id"], {"kind": "filled", "intention_id": "i1", "at_ms": CONF - 3_600_000})
    asked = []

    def read(coin, interval, start, end, pacer=None):
        asked.append((end // 3_600_000) % 24)
        return []
    for h in range(0, 26):                            # 00:00 to 01:00 the next day; its 00:00 missed
        if h == 24:
            continue
        engine.watch(root, now_ms=CONF + h * 3_600_000 + 120_000, read=read)
        engine._note_close(root, {"close_ms": CONF + h * 3_600_000, "status": "done"})
    assert asked == [0, 1]                            # 00:00, then 01:00 once the 00:00 pass is missing
