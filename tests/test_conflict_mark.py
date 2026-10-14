"""THE CONFLICT MARK — the swing product mandate, revision 4, lot 4 and §0bis.5 (« la marque commence par le même
marché »).

Written before the change. Two open recommendations on the same market, whatever their strategies, carry the mark;
a single one does not. The mark names the other strategy and its side, and the rule that decides — one trade per
market —, never a priority between strategies. The real case of 2026-10-12: RSR Long by Momentum Breakout Swing and
RSR Short by Ttttt, both open.
"""
from __future__ import annotations

from openinterests.research.momentum_breakout import conflict

NOW = 1_791_850_000_000


def rec(plan_id, coin, side, strategy, *, number=None, open_=True):
    return {"plan_id": plan_id, "instrument": coin, "direction": side, "status": "active", "target": {"price": "1"},
            "entry_window": {"state": "waiting" if open_ else "invalidated"},
            "execution": {"state": "not entered"}, "decision": {"choice": "pending"},
            "signal_expires_at": "2026-12-01T00:00:00.000Z", "strategy": {"name": strategy},
            "approval": {"number": number} if number else None}


RSR_LONG = rec("mbs-RSR", "RSR", "long", "Momentum Breakout Swing", number=72)
RSR_SHORT = rec("ttttt--RSR", "RSR", "short", "Ttttt", number=75)


def test_two_open_recommendations_on_one_market_each_carry_the_mark_naming_the_other():
    got = conflict.conflicts([RSR_LONG, RSR_SHORT, rec("ttttt--ALGO", "ALGO", "long", "Ttttt")], now_ms=NOW)
    assert got == {"mbs-RSR": [{"strategy": "Ttttt", "side": "Short", "number": 75}],
                   "ttttt--RSR": [{"strategy": "Momentum Breakout Swing", "side": "Long", "number": 72}]}


def test_a_single_open_recommendation_carries_no_mark():
    assert conflict.conflicts([RSR_LONG, rec("ttttt--ALGO", "ALGO", "long", "Ttttt")], now_ms=NOW) == {}


def test_the_same_strategy_twice_on_one_market_is_a_conflict_too():
    got = conflict.conflicts([RSR_SHORT, rec("ttttt--RSR-2", "RSR", "short", "Ttttt")], now_ms=NOW)
    assert set(got) == {"ttttt--RSR", "ttttt--RSR-2"}


def test_a_recommendation_no_longer_open_is_no_conflict():
    assert conflict.conflicts([RSR_LONG, rec("ttttt--RSR", "RSR", "short", "Ttttt", open_=False)], now_ms=NOW) == {}


def test_the_words_name_the_other_strategy_its_side_and_the_rule_never_a_priority():
    text = conflict.words([{"strategy": "Ttttt", "side": "Short", "number": 75}])
    assert text == "Conflict · Ttttt Short · one trade per market"
    assert not any(w in text.lower() for w in ("priority", "wins", "better", "prefer"))
    assert conflict.words([{"strategy": "Ttttt", "side": "Short", "number": 75},
                           {"strategy": "Ttttt", "side": "Long", "number": 80}]) \
        == "Conflict · Ttttt Short, Ttttt Long · one trade per market"
