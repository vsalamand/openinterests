"""THE PAPER SIMULATOR'S GOLDEN SET — every expected number derived by hand.

Contract MVP 1, §3. The arithmetic of each case is written out in its
docstring; the engine must reproduce it to the last quantized digit. Fees
0.045 % per side (a recorded `userCrossRate`), funding 0.001 %/h.
"""
from __future__ import annotations

import hashlib
import json

from openinterests.research.paper import engine
from openinterests.research.paper.model import D, HOUR_S, LONG, SHORT

S = 1_789_120_800            # 2026-09-11T08:00:00Z, a full hour
H = HOUR_S
FEES = [{"rate": "0.00045", "address": "0xabc", "t_read": S - 60,
         "source": "userFees.userCrossRate"}]
FUNDING = {S + k * H: "0.00001" for k in range(1, 8)}


def bougie(o, h, l, c):
    return tuple(D(x) for x in (o, h, l, c))


def sim(side, candles, *, start=S, price="100000", exit_ts=None, opens=None,
        horizon=S + 3 * H, funding=FUNDING, fees=FEES, target_r=None):
    return engine.simulate(side=side, start_ts=start, start_price=price,
                           candles=candles, opens=opens or {},
                           exit_decision_ts=exit_ts, funding=funding,
                           fees=fees, horizon_ts=horizon, target_r=target_r)


def test_long_stop():
    """fill 100000 × 1.0004 = 100040.00 ; distance 2000.8 ; stop 98039.20 ;
    size 10 / 2000.8 = 0.004998… ↓ 0.00499 ; notional 499.1996.
    Candle 2 low 98000 ≤ stop → exit 98039.20 × 0.999 = 97941.16.
    gross (97941.16 − 100040) × 0.00499 = −10.4732 ; fees 0.00045 × (499.1996
    + 488.7264) = 0.4446 ; funding 2 h × 0.00001 × 499.1996 = 0.0100 ;
    net −10.9278 = −1.0928 R."""
    r = sim(LONG, {S: bougie(100000, 100500, 99500, 100200),
                   S + H: bougie(100200, 100300, 98000, 98500)})
    assert (r["status"], r["exit_kind"], r["exit_ts"]) == ("closed", "stop", S + 2 * H)
    assert (r["fill"], r["stop"], r["size"], r["notional"]) == (
        "100040.00", "98039.20", "0.00499", "499.1996")
    assert (r["exit"], r["gross"], r["fees"], r["funding"], r["net"], r["r"]) == (
        "97941.16", "-10.4732", "0.4446", "0.0100", "-10.9278", "-1.0928")
    assert (r["stop_loss_gross"], r["stop_loss_net"]) == ("9.9840", "-10.9178")


def test_short_stop():
    """fill 100000 × 0.9996 = 99960.00 ; stop 99960 + 1999.2 = 101959.20 ;
    size 10 / 1999.2 ↓ 0.00500 ; notional 499.8000. Candle 1 high 102000 ≥
    stop → exit × 1.001 = 102061.16 ; gross −(2101.16 × 0.005) = −10.5058 ;
    fees 0.4545 ; funding −1 × 0.00001 × 499.8 = −0.0050 (a short receives) ;
    net −10.9553 = −1.0955 R."""
    r = sim(SHORT, {S: bougie(100000, 102000, 99900, 101500)})
    assert (r["status"], r["exit_kind"], r["exit_ts"]) == ("closed", "stop", S + H)
    assert (r["fill"], r["stop"], r["size"], r["notional"]) == (
        "99960.00", "101959.20", "0.00500", "499.8000")
    assert (r["exit"], r["gross"], r["fees"], r["funding"], r["net"], r["r"]) == (
        "102061.16", "-10.5058", "0.4545", "-0.0050", "-10.9553", "-1.0955")


def test_rule_exit_at_the_next_open():
    """Opposite cross decided at S + 2h: exit at the open of the candle
    starting then, 101000 × 0.9996 = 100959.60 ; gross 919.60 × 0.00499 =
    4.5888 ; fees 0.4513 ; funding 0.0100 ; net 4.1275 = 0.4128 R."""
    candles = {S: bougie(100000, 100500, 99500, 100200),
               S + H: bougie(100200, 101200, 100100, 101000)}
    r = sim(LONG, candles, exit_ts=S + 2 * H, opens={S + 2 * H: D(101000)},
            horizon=S + 2 * H)
    assert (r["status"], r["exit_kind"], r["exit_ts"]) == ("closed", "exit rule", S + 2 * H)
    assert (r["exit"], r["gross"], r["fees"], r["funding"], r["net"], r["r"]) == (
        "100959.60", "4.5888", "0.4513", "0.0100", "4.1275", "0.4128")


def test_rule_exit_waits_for_the_open_it_needs():
    """Without the open of the exit candle, nothing is invented: the
    position stays open, marked as waiting for its exit price."""
    r = sim(LONG, {S: bougie(100000, 100500, 99500, 100200)}, exit_ts=S + H,
            horizon=S + H)
    assert (r["status"], r["exit_pending"], r["exit"]) == ("open", True, None)


def test_same_candle_the_stop_wins():
    """The decision candle both crosses and touches the stop: stop."""
    r = sim(LONG, {S: bougie(100000, 100100, 98000, 99000)}, exit_ts=S + H,
            opens={S + H: D(99000)}, horizon=S + H)
    assert (r["exit_kind"], r["exit"]) == ("stop", "97941.16")


def test_missing_candle_keeps_the_position_then_replays_in_order():
    """Candle 2 absent before the horizon: open, gap named, nothing invented.
    Once recorded, the evaluation resumes in order and the stop of candle 2
    is found — not the calmer candle 3."""
    c1 = bougie(100000, 100500, 99500, 100200)
    c3 = bougie(99000, 99500, 98800, 99100)
    trou = sim(LONG, {S: c1, S + 2 * H: c3})
    assert (trou["status"], trou["gap_at"], trou["exit"]) == ("open", S + H, None)
    assert trou["last_price"] == "100200"
    repris = sim(LONG, {S: c1, S + H: bougie(100200, 100300, 98000, 98500),
                        S + 2 * H: c3})
    assert (repris["status"], repris["exit_ts"], repris["gap_at"]) == (
        "closed", S + 2 * H, None)


def test_two_instants_on_one_path():
    """Reference from the signal (100000) and recorded trade from the mid at
    confirmation 4 min later (100300): same candles, same function, own
    entry, stop, size and costs. Recorded: fill 100340.12, stop 98333.32,
    size 0.00498, exit 98234.99, net −10.9385 = −1.0938 R."""
    candles = {S: bougie(100000, 100500, 99500, 100200),
               S + H: bougie(100200, 100300, 98000, 98500)}
    ref = sim(LONG, candles)
    rec = sim(LONG, candles, start=S + 240, price="100300")
    assert ref["r"] == "-1.0928"
    assert (rec["fill"], rec["stop"], rec["size"], rec["exit"], rec["net"], rec["r"]) == (
        "100340.12", "98333.32", "0.00498", "98234.99", "-10.9385", "-1.0938")
    assert rec["funding"] == ref["funding"] == "0.0100"


def test_funding_is_recorded_hourly_and_a_missing_hour_is_incomplete():
    candles = {S: bougie(100000, 100500, 99500, 100200),
               S + H: bougie(100200, 100300, 98000, 98500)}
    trou = dict(FUNDING)
    del trou[S + H]
    r = sim(LONG, candles, funding=trou)
    assert r["net"] is None and r["r"] is None
    assert any("funding" in raison for raison in r["incomplete"])


def test_fee_rate_absent_makes_the_simulation_incomplete_never_priced():
    candles = {S: bougie(100000, 100500, 99500, 100200),
               S + H: bougie(100200, 100300, 98000, 98500)}
    r = sim(LONG, candles, fees=[])
    assert (r["fees"], r["net"], r["r"]) == (None, None, None)
    assert r["incomplete"]


def test_a_rate_read_after_the_day_change_is_never_back_dated():
    lendemain = [{"rate": "0.0004", "address": "0xabc", "t_read": S + 86_400,
                  "source": "userFees.userCrossRate"}]
    assert engine.fee_for(lendemain, S) is None
    veille = [{"rate": "0.0004", "address": "0xabc", "t_read": S - 86_400,
               "source": "userFees.userCrossRate"}]
    assert engine.fee_for(veille, S) is None
    plus_tard = [{"rate": "0.0004", "address": "0xabc", "t_read": S + 3600,
                  "source": "userFees.userCrossRate"}]
    assert engine.fee_for(plus_tard, S)["rate"] == "0.0004"


def test_two_replays_one_hash():
    candles = {S + k * H: bougie(100000 + 10 * k, 100500 + 10 * k,
                                 99500 + 10 * k, 100100 + 10 * k)
               for k in range(6)}
    empreintes = {hashlib.sha256(json.dumps(sim(LONG, candles, horizon=S + 6 * H),
                                            sort_keys=True).encode()).hexdigest()
                  for _ in range(2)}
    assert len(empreintes) == 1


# ============================================================================
# THE TAKE PROFIT OF `driver-ema-v2` (ratified 2026-09-23)
# ============================================================================

def test_long_take_profit():
    """fill 100040.00 ; stop 98039.20 ; target 100040 + 2 × 2 % × 100040 =
    104041.60, a limit fill AT the level. gross 4001.60 × 0.00499 = 19.9680 ;
    fees 0.00045 × (499.1996 + 519.1676) = 0.4583 ; funding 0.0100 ;
    net 19.4997 = +1.9500 R — under the planned 2 R, which is the costs."""
    r = sim(LONG, {S: bougie(100000, 100500, 99500, 100200),
                   S + H: bougie(100200, 104500, 100100, 104300)}, target_r="2")
    assert (r["status"], r["exit_kind"], r["exit_ts"]) == ("closed", "take profit", S + 2 * H)
    assert (r["target"], r["target_r"], r["exit"]) == ("104041.60", "2", "104041.60")
    assert (r["target_gain_gross"], r["gross"], r["fees"], r["funding"]) == (
        "19.9680", "19.9680", "0.4583", "0.0100")
    assert (r["net"], r["r"]) == ("19.4997", "1.9500")


def test_short_take_profit():
    """The mirror: fill 99960.00, target 95961.60, net 19.5612 = +1.9561 R
    (a short receives the funding of these two hours)."""
    r = sim(SHORT, {S: bougie(100000, 100100, 99800, 99900),
                    S + H: bougie(99900, 100000, 95500, 95700)}, target_r="2")
    assert (r["exit_kind"], r["target"], r["exit"]) == ("take profit", "95961.60", "95961.60")
    assert (r["net"], r["r"]) == ("19.5612", "1.9561")


def test_the_stop_wins_over_the_target_in_the_same_candle():
    """Both touched inside one hour: nothing says which came first, so the
    losing one is taken — the stop, exactly as the ratified rule says."""
    r = sim(LONG, {S: bougie(100000, 104500, 98000, 100200)}, target_r="2")
    assert (r["exit_kind"], r["exit"]) == ("stop", "97941.16")


def test_the_target_wins_over_the_rule_exit_of_the_same_candle():
    """The target is reached INSIDE the hour; the opposite cross is only
    decided at that hour's close, and its exit would be the next open."""
    candles = {S: bougie(100000, 104500, 99900, 100100)}
    r = sim(LONG, candles, exit_ts=S + H, opens={S + H: D(100100)},
            horizon=S + H, target_r="2")
    assert (r["exit_kind"], r["exit"]) == ("take profit", "104041.60")
    sans_cible = sim(LONG, candles, exit_ts=S + H, opens={S + H: D(100100)},
                     horizon=S + H)
    assert sans_cible["exit_kind"] == "exit rule"


def test_a_version_without_a_target_is_never_given_one():
    """The same candles under `driver-ema-v1`: no target, no early close —
    its trades keep their rules and are not recomputed."""
    candles = {S: bougie(100000, 100500, 99500, 100200),
               S + H: bougie(100200, 104500, 100100, 104300)}
    r = sim(LONG, candles)
    assert (r["target"], r["target_r"], r["target_gain_gross"]) == (None, None, None)
    assert (r["status"], r["exit"]) == ("open", None)
