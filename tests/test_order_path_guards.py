"""THE ORDER PATH'S GUARDS NO SCENE PINNED (Mainnet readiness plan, M2 — the survivors of the order path's mutations).

Each test closes a mutation that survived every carried scene: the guard existed, nothing proved it.
- Without a Profile there is no allocated capital — never an old reference amount (`profile.allocated`).
- A confirmed limit beyond the plan's is never sent (`Trader._send_confirmed`).
- A stop resting where it protects LESS than the level is replaced (`Trader._protect`).
- A margin close that never fills is tried `MAX_CLOSE_ATTEMPTS` times, then said, never once more.
"""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.research.momentum_breakout import profile
from openinterests.research.momentum_breakout import quotes
from openinterests.research.momentum_breakout import trader as T
from tests.momentum_testnet_double import NO_MATCH, _error
from tests.test_momentum_testnet_trader import TN, opened
from tests.test_recommendations_trader import RecTN
from tests.test_swing_move_stop import stops
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_without_a_profile_there_is_no_allocated_capital_never_an_old_amount(tmp_path):
    (tmp_path / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": "2026-09-01T00:00:00.000Z"}))
    assert profile.allocated(tmp_path) is None
    profile.write_profile(tmp_path, "250", at_ms=1791000000000)
    assert profile.allocated(tmp_path)["amount"] == "250"


def test_a_confirmed_limit_beyond_the_plan_s_is_never_sent(tmp_path, sdk_types, monkeypatch):
    s = RecTN(tmp_path)
    s.confirm()
    path = s.tn.sc.approval / quotes.FILE
    lines = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
    plan_limit = D(str(next(l for l in s.tn.lines("intentions.jsonl") if l.get("event") == "proposée")["limit_px"]))
    lines[-1]["limit_px"] = str(plan_limit * D("1.01"))           # a confirmed quote above the plan's buy limit
    path.write_text("".join(json.dumps(x) + "\n" for x in lines))
    monkeypatch.setattr(quotes, "sendable", lambda *a, **k: "")     # every other check passes
    s.tn.cycle(dt=2)
    assert s.tn.orders(buy=True) == []
    assert "is beyond the plan's" in s.tn.log("no_trade")[-1]["why"]


def test_a_stop_resting_where_it_protects_less_than_the_level_is_replaced(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    assert stops(tn) == [D("3.18")]
    journal = tn.trader.ex.journal
    [stop] = [l for l in journal.read() if l.get("event") == "stop"]
    #: the journal now says the resting stop sits LOWER than the level: for a long, it protects less
    journal.append({"event": "stop", "cloid": stop["cloid"], "coin": stop["coin"], "trigger_px": 3.10,
                    "candidate": stop["candidate"]})
    protects = lambda: [l for l in journal.read() if l.get("event") == "target" and l.get("intent") == "protect"]  # noqa: E731
    before = len(protects())
    tn.cycle()
    assert len(protects()) == before + 1                            # a new stop at the level, the old one cancelled


def test_a_margin_close_that_never_fills_is_tried_the_bound_then_said(tmp_path, sdk_types):
    tn = TN(tmp_path)
    tn.book.liq_px = "3.20"                                         # liquidation inside the stop: closed for its margin
    real = tn.book.order

    def never(name, is_buy, sz, px, order_type, reduce_only, cloid):
        if reduce_only and "limit" in order_type:
            tn.book.calls.append({"verb": "order", "coin": name, "reduce_only": True, "close": True})
            return _error(NO_MATCH)
        return real(name, is_buy, sz, px, order_type, reduce_only, cloid)
    tn.book.order = never
    tn.notify()
    tn.confirm()
    for _ in range(T.MAX_CLOSE_ATTEMPTS + 4):
        tn.cycle()
    tries = [c for c in tn.book.calls if c.get("close")]
    assert len(tries) == T.MAX_CLOSE_ATTEMPTS
    assert any(f"the margin close is not complete after {T.MAX_CLOSE_ATTEMPTS} attempts" in m for m in tn.sent)


def test_an_rr_under_the_strategy_s_minimum_at_the_limit_is_refused_at_it_or_above_never():
    """The strategy's minimum RR at entry, at the quote's exact limit (Vincent, 2026-10-16): long 100 → Target 110,
    stop 95 is RR 2; under a minimum of 2.5 it is refused, at a minimum of 2 it passes."""
    from openinterests.research.momentum_breakout import entry_rr
    plan = {"initial_stop": "95", "target": {"price": "110"}, "min_rr_at_entry": "2.5"}
    assert entry_rr.rr_refusal(plan, "100") == "RR 2.00 under this strategy's minimum 2.5"
    assert entry_rr.rr_refusal(dict(plan, min_rr_at_entry="2"), "100") is None
