"""THE REPLAY OF HIS OWN ORDERS AND VINCENT'S METRIC (epic-pre-order-review PO-REQ-64, PO-REQ-65, « Measure »; coach
spine AD-59; technical design 2.2.0, AD-79; `coach.replay`, `coach.measure`): 15-minute candles, the stop first in one
candle, a Limit not filled within 24 hours, no target at the winners' median; a change's effect on the original's 1R,
a trade of a single entry only; never an event."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.coach import measure as M
from openinterests.coach import replay as R

T = 1_797_000_000_000
M15, H, DAY = R.M15, R.H, R.DAY


def k(i, lo, hi, c=None, o=None):
    """The i-th 15m candle after T."""
    lo, hi = D(str(lo)), D(str(hi))
    return {"t": T + i * M15, "o": o if o is not None else (lo + hi) / 2, "h": hi, "l": lo,
            "c": c if c is not None else (lo + hi) / 2}


def session(outcome="abandoned", side="long", type_="market", entry="100", stop="95", target="110", size="1",
            horizon="swing", shown=("I1",), cloid=None):
    ticket = {"side": side, "type": type_, "entry": entry, "stop": stop, "target": target, "size": size}
    return {"session": f"BTC@{T}", "outcome": outcome, "entry": {"cloid": cloid} if cloid else None,
            "original": {"kind": "drawn", "t_ms": T, "coin": "BTC", "ticket": ticket,
                         "horizon": {"value": horizon, "reason": "target_far"},
                         "shown": [{"id": f, "colour": "amber"} for f in shown]}}


def order(**kw):
    o = R.from_session(session(**kw))
    assert o is not None
    return o


# -- the rule --------------------------------------------------------------------------------------------------------

def test_the_first_of_stop_or_target_closes_it_both_in_one_candle_the_stop_first():
    got = R.replay(order(), [k(0, 99, 101), k(1, 94, 111)], hold_ms=DAY, taker=D(0))
    assert (got["status"], got["reason"], got["exit"], got["usd"], got["r"]) == (R.FILLED, R.STOP, D(95), D(-5), D(-1))
    got = R.replay(order(), [k(0, 99, 101), k(1, 99, 111)], hold_ms=DAY, taker=D(0))
    assert (got["reason"], got["usd"], got["r"]) == (R.TARGET, D(10), D(2))
    short = R.replay(order(side="short", stop="105", target="90"), [k(0, 89, 106)], hold_ms=DAY, taker=D(0))
    assert (short["reason"], short["r"]) == (R.STOP, D(-1))


def test_a_limit_fills_when_a_candle_trades_through_it_within_24_hours_else_not_filled_r_zero():
    o = order(type_="limit", entry="98", stop="95", target="110")
    day = [k(i, 99, 101) for i in range(96)]
    assert R.replay(o, day + [k(96, 97, 99)], hold_ms=DAY)["status"] == R.NOT_FILLED
    got = R.replay(o, day[:10] + [k(10, 97, 99)] + [k(11, 99, 111)], hold_ms=DAY, taker=D(0))
    assert (got["status"], got["fill_ms"], got["reason"], got["r"]) == (R.FILLED, T + 10 * M15, R.TARGET, D(4))
    assert R.replay(o, day[:20], hold_ms=DAY)["status"] == R.OPEN                  # 24 h not read yet: waits


def test_without_a_target_closed_at_the_winners_median_a_target_untouched_after_7_or_21_days():
    trades = [{"opened_ms": 0, "closed_ms": 4 * H, "net": "5"}] * 10 + [{"opened_ms": 0, "closed_ms": H, "net": "-1"}]
    assert R.winners_hold_ms(trades) == 4 * H and R.winners_hold_ms(trades[:9]) == 3 * DAY
    flat = [k(i, 99, 101, c=D(100) + D(i) / 100) for i in range(4 * 24 * 22)]
    got = R.replay(order(target=None), flat, hold_ms=4 * H, taker=D(0))
    assert (got["reason"], got["exit_ms"], got["exit"]) == (R.TIME, T + 4 * H, D("100.15"))
    assert R.replay(order(horizon="intraday"), flat, hold_ms=H)["exit_ms"] == T + 7 * DAY
    assert R.replay(order(horizon="swing"), flat, hold_ms=H)["exit_ms"] == T + 21 * DAY


def test_fees_on_both_legs_and_the_hourly_funding_on_the_notional_said_when_not_read():
    candles = [k(0, 99, 101), k(1, 99, 101), k(2, 99, 101), k(3, 99, 101), k(4, 99, 111)]
    got = R.replay(order(), candles, hold_ms=DAY)
    assert got["usd"] == D(10) - D("0.00045") * (D(100) + D(110)) and got["funding"] is False
    rates = {T // H * H + H: "0.0001"}
    paid = R.replay(order(), candles, hold_ms=DAY, rates=rates, taker=D(0))
    assert paid["usd"] == D(10) - D("0.01") and paid["funding"] is True


def test_a_limit_touched_is_not_filled_its_fill_candle_never_reaches_its_target_candles_after_its_instant_unread():
    o = order(type_="limit", entry="98", stop="95", target="99")
    day = [k(i, D("98"), 101) for i in range(97)]                           # touches 98, never through it
    assert R.replay(o, day, hold_ms=DAY)["status"] == R.NOT_FILLED
    got = R.replay(o, [k(0, 97, 100), k(1, 98, 100)], hold_ms=DAY, taker=D(0))
    assert (got["fill_ms"], got["reason"], got["exit_ms"]) == (T, R.TARGET, T + 2 * M15)    # not in the fill candle
    late = [k(i, 99, 101) for i in range(2, 30)]                             # the first candle 30 minutes after
    assert R.replay(order(), late, hold_ms=DAY)["status"] == R.UNREAD
    assert R.replay(order(), [], hold_ms=DAY)["status"] == R.UNREAD


def test_funding_by_the_rate_s_hour_its_milliseconds_dropped_none_held_zero_read():
    o = order()
    assert R._funding(o, T, T + M15, None) == D(0)                           # no hour crossed: nothing to read
    hour = (T // H + 1) * H
    assert R._funding(o, T, hour + 1, {hour + 7: "0.0001"}) == D("-0.01")
    assert R._funding(o, T, hour + 1, None) is None


def test_no_stop_no_r_dollars_only():
    got = R.replay(order(stop=None), [k(0, 90, 111)], hold_ms=DAY, taker=D(0))
    assert (got["reason"], got["usd"], got["r"]) == (R.TARGET, D(10), None)


def test_only_his_own_orders_never_an_event_a_sent_order_or_a_dict():
    with pytest.raises(TypeError):
        R.replay({"coin": "BTC", "side": "long", "entry": "100"}, [], hold_ms=DAY)
    assert R.from_session(session(outcome="sent")) is None
    assert R.from_session(session(outcome="open")) is None
    assert R.from_session(dict(session(), original={"kind": "event", "t_ms": T, "coin": "BTC"})) is None


# -- the measure -----------------------------------------------------------------------------------------------------

#: every hour's funding read, at zero
RATES = {T // H * H + n * H + 3: "0" for n in range(24 * 30)}


def _measured(s, *, candles, rows=(), taker=D(0), rates=RATES):
    o = R.from_session(s)
    return dict(s, replay=R.replay(o, candles, hold_ms=DAY, taker=taker, rates=rates), one_r=R.one_r(o))


def test_a_widened_stop_then_hit_costs_its_dollars_on_the_original_s_1r_never_two_r_subtracted():
    """Spine AD-59: an original of 1R $13.95, its stop widened to a 1R of $20 and hit: −$6.05, −0.43 R of the
    original, never 0 R (−1 R minus −1 R)."""
    s = _measured(session(outcome="changed", entry="100", stop="86.05", target="130", cloid="c1"),
                  candles=[k(0, 99, 101), k(1, 79, 101)])
    rows = [{"net": "-20", "r": "-1.00", "entries": 1, "reviews": [{"cloid": "c1"}]}]
    got = M.table([s], rows)
    assert got["all"]["changed"] == 1 and got["all"]["net_r"] == "-0.43" and got["all"]["said"] == M.COST
    assert got["I1"]["net_r"] == "-0.43" and got["I1"]["changed_r"] == "-0.43"
    assert (got["I1"]["r_missed"], got["I1"]["r_avoided"]) == ("0.00", "0.00")     # the abandoned tickets' only
    unread = _measured(session(outcome="changed", entry="100", stop="86.05", target="130", cloid="c1"),
                       candles=[k(0, 99, 101), k(1, 99, 101), k(2, 99, 101), k(3, 99, 101), k(4, 79, 101)], rates=None)
    assert M.table([unread], rows)["all"]["funding_unread"] == 1 and M.effect_samples([unread], rows) == []


def test_a_change_in_a_trade_of_several_entries_is_changed_then_added_with_no_r():
    s = _measured(session(outcome="changed", cloid="c1"), candles=[k(0, 94, 101)])
    rows = [{"net": "-20", "r": "-1.00", "entries": 2, "reviews": [{"cloid": "c1"}]}]
    got = M.table([s], rows)["all"]
    assert (got["changed_then_added"], got["changed"], got["r_count"], got["net_r"]) == (1, 0, 0, "0.00")


def test_abandoned_bad_trades_avoided_r_avoided_and_missed_sent_trades_their_realised_r_per_fact():
    lost = _measured(session(shown=("I1", "D7")), candles=[k(0, 94, 101)])
    won = _measured(dict(session(shown=("D7",)), session="BTC@2"), candles=[k(0, 99, 111)])
    sent = dict(session(outcome="sent", shown=("I1",), cloid="c9"), replay=None, one_r=D(5))
    rows = [{"net": "4", "r": "0.80", "entries": 1, "reviews": [{"cloid": "c9"}]}]
    got = M.table([lost, won, sent], rows)
    assert got["all"]["abandoned"] == 2 and got["all"]["bad_avoided"] == 1 and got["all"]["sent"] == 1
    assert (got["all"]["r_avoided"], got["all"]["r_missed"], got["all"]["net_r"]) == ("1.00", "2.00", "-1.00")
    assert (got["I1"]["bad_avoided"], got["I1"]["net_r"], got["I1"]["sent_r"], got["I1"]["sent_r_count"]) == (
        1, "1.00", "0.80", 1)
    assert got["D7"]["tickets"] == 2 and got["D7"]["said"] == M.COST
    pending = _measured(dict(session(), session="BTC@3"), candles=[k(0, 99, 101)])
    assert M.table([pending], [])["all"]["pending"] == 1


def test_the_sessions_ended_read_from_the_records_replayed_and_given_to_the_effects():
    s = session(outcome="changed", cloid="c1")
    lines = [dict(s["original"], session=s["session"]),
             {"kind": "outcome", "t_ms": T + H, "coin": "BTC", "session": s["session"], "outcome": "changed",
              "entry": {"cloid": "c1", "at": T + 60_000}},
             dict(s["original"], t_ms=T + 2 * H, session=f"BTC@{T + 2 * H}")]                  # still open
    got = M.ended(lines)
    assert [(x["session"], x["outcome"], x["entry"]["cloid"]) for x in got] == [(s["session"], "changed", "c1")]
    measured = M.replayed(got, lambda coin, t: [k(0, 94, 101)], hold_ms=DAY)
    assert measured[0]["replay"]["r"] < 0 and measured[0]["one_r"] == D(5)
    one = [{"net": "-5", "r": "-1", "entries": 1, "reviews": [{"cloid": "c1"}]}]
    assert M.effect_samples(measured, one)[0]["shown"] == ["I1"]
    assert M.effect_samples(measured, [dict(one[0], entries=2)]) == []          # an add: no replayed R in the effects
    assert M.replayed([dict(got[0], outcome="sent")], None, hold_ms=DAY)[0]["replay"] is None
