"""The reference follow, pure — mandate §3 and §3bis. Written before the module.

Every number is derived by hand from the review's Coin A: entry 3.500 at
2026-10-02 00:00:31 UTC, initial stop 3.180 (1 R = 0.32 per unit), size
234.37, 1 R $75.00, +2 R at 3.500 + 0.64 = 4.140, 14-day limit.

Trailing, hand-computed on 4-hour candles (EMA 10 seeded by the SMA of its
first 10 closes, α = 2/11): ten closes at 4.0, then 4.5, 4.6, 4.7 with lows
4.4, 4.5, 4.6 →
    EMA = 4.0 + 2/11 × 0.5                  = 4.0909090…
        + 2/11 × (4.6 − 4.0909090…)          = 4.1834710…
        + 2/11 × (4.7 − 4.1834710…)          = 4.2773854…
    three-candle low = 4.4 > EMA → level 4.4, the more protective.
A next candle closing 4.3 with low 4.2 gives EMA 4.2814972… and a
three-candle low 4.2: the computed 4.2815 is lower, the level stays 4.4.
"""
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal as D

import pytest

from openinterests.research.momentum_breakout import follow as fw

S, MIN, H, H4, DAY = 1_000, 60_000, 3_600_000, 14_400_000, 86_400_000
E = 1_790_899_231_000                     # 2026-10-02 00:00:31.000 UTC, the entry
B0 = 1_790_899_200_000                    # 2026-10-02 00:00 UTC, a 4-hour boundary
LIMIT = E + 14 * DAY


def leg(**over):
    kw = dict(entry_price=D("3.500"), entry_ms=E, stop=D("3.180"), size=D("234.37"),
              risk_usd=D("75.00"), activation=D("4.140"), time_limit_ms=LIMIT)
    kw.update(over)
    return fw.Leg(**kw)


def candle(o, h, l, c):
    return {"o": D(str(o)), "h": D(str(h)), "l": D(str(l)), "c": D(str(c))}


def history(*rows, last_open=B0 - H4):
    """4-hour candles by opening, the last one opening at `last_open`."""
    n = len(rows)
    return {last_open - (n - 1 - i) * H4: candle(*r) for i, r in enumerate(rows)}


TEN_FLAT = [(4.0, 4.0, 3.9, 4.0)] * 10
RISING = TEN_FLAT + [(4.4, 4.5, 4.4, 4.5), (4.5, 4.6, 4.5, 4.6), (4.6, 4.7, 4.6, 4.7)]


def feed(lg, rows, candles=None):
    events = []
    for t, mark in rows:
        events += lg.observe(t, D(str(mark)), D(str(mark)), candles or {})
    return events


def kinds(events):
    return [e["kind"] for e in events]


# The initial stop, and "the first observable price".

def test_the_initial_stop_exits_at_the_first_mark_at_or_below_it():
    lg = leg()
    feed(lg, [(E + S, 3.40), (E + 2 * S, 3.25)])
    assert lg.exit is None
    ev = feed(lg, [(E + 3 * S, 3.17)])
    assert lg.exit == {"reason": "initial stop", "at_ms": E + 3 * S, "price": D("3.17")}
    assert "exit" in kinds(ev)


def test_a_mark_exactly_at_the_stop_exits():
    lg = leg()
    feed(lg, [(E + S, 3.18)])
    assert lg.exit["price"] == D("3.18")


def test_observations_after_the_exit_change_nothing():
    lg = leg()
    feed(lg, [(E + S, 3.10), (E + 2 * S, 5.00)])
    assert lg.exit["price"] == D("3.10") and not lg.trailing_active


# +2 R: an activation, not an exit.

def test_plus_2r_activates_the_trailing_stop_on_the_whole_position():
    lg = leg()
    ev = feed(lg, [(B0 + 10 * MIN, 4.14)], history(*RISING))
    # (the silence since the entry is an interruption too; the path goes on)
    assert [k for k in kinds(ev) if k in ("plus_2r", "trailing_update", "exit")] == [
        "plus_2r", "trailing_update"]
    assert lg.exit is None and lg.trailing_active
    assert lg.level == D("4.4")


def test_the_trailing_level_is_the_ema_when_it_is_the_more_protective():
    lg = leg()
    feed(lg, [(B0 + 10 * MIN, 4.20)], history(*TEN_FLAT, (4.0, 4.1, 3.95, 4.0)))
    # EMA of eleven closes at 4.0 is 4.0; the three-candle low is 3.9.
    assert lg.level == D("4.0")


def test_the_trailing_level_never_goes_down():
    lg = leg()
    cs = history(*RISING)
    feed(lg, [(B0 + 10 * MIN, 4.5)], cs)
    cs[B0] = candle(4.3, 4.35, 4.2, 4.3)             # closes at B0 + 4 h
    feed(lg, [(B0 + H4 + MIN, 4.5)], cs)
    assert lg.level == D("4.4")


def test_the_trailing_level_rises_with_a_higher_candle_and_can_exit_the_trade():
    lg = leg()
    cs = history(*RISING)
    feed(lg, [(B0 + 10 * MIN, 4.8)], cs)
    cs[B0] = candle(4.7, 4.9, 4.7, 4.9)              # lows 4.5, 4.6, 4.7 → 4.5
    ev = feed(lg, [(B0 + H4 + MIN, 4.52), (B0 + H4 + MIN + 5 * S, 4.49)], cs)
    assert lg.level == D("4.5")
    assert lg.exit == {"reason": "trailing stop", "at_ms": B0 + H4 + MIN + 5 * S,
                       "price": D("4.49")}
    assert "trailing_update" in kinds(ev)


def test_the_trailing_level_is_never_below_the_initial_stop():
    lg = leg(stop=D("4.10"), activation=D("4.14"), entry_price=D("4.12"))
    feed(lg, [(B0 + 10 * MIN, 4.20)], history(*TEN_FLAT, (4.0, 4.1, 3.95, 4.0)))
    assert lg.level == D("4.10")


# The 14-day limit, and the stop winning.

def test_the_14_day_limit_exits_at_the_first_mark_at_or_after_it():
    lg = leg()
    feed(lg, [(LIMIT - S, 3.6)])
    assert lg.exit is None
    feed(lg, [(LIMIT, 3.61)])
    assert lg.exit == {"reason": "14-day limit", "at_ms": LIMIT, "price": D("3.61")}


def test_the_stop_wins_over_the_14_day_limit():
    lg = leg(time_limit_ms=E + 5 * S)
    feed(lg, [(E + 5 * S, 3.1)])
    assert lg.exit["reason"] == "initial stop"


# Interruptions.

def test_ten_seconds_exactly_is_a_normal_interval():
    lg = leg()
    feed(lg, [(E + 10 * S, 3.5), (E + 20 * S, 3.5)])
    assert lg.interruptions == [] and lg.incomplete is None


def test_more_than_ten_seconds_is_an_interruption():
    lg = leg()
    feed(lg, [(E + 10 * S, 3.5), (E + 20 * S + 1, 3.6)])
    assert lg.interruptions == [{"from_ms": E + 10 * S, "to_ms": E + 20 * S + 1,
                                 "effect": "incomplete"}]
    assert lg.incomplete == {"from_ms": E + 10 * S,
                             "reason": "interruption 2026-10-02T00:00:41.000Z → "
                                       "2026-10-02T00:00:51.001Z, order of events unknown"}


def test_the_entry_counts_as_the_first_observation():
    lg = leg()
    feed(lg, [(E + 11 * S, 3.5)])
    assert lg.incomplete["from_ms"] == E


def test_a_mark_below_the_stop_after_an_interruption_proves_the_exit():
    lg = leg()
    ev = feed(lg, [(E + S, 3.5), (E + 60 * S, 3.10)])
    assert lg.exit == {"reason": "stop crossed during interruption", "at_ms": E + 60 * S,
                       "price": D("3.10")}
    assert lg.interruptions[0]["effect"] == "exit at first observable price"
    assert lg.incomplete is None and "exit" in kinds(ev)


def test_a_dropped_connection_is_an_interruption_even_after_a_short_silence():
    lg = leg()
    feed(lg, [(E + S, 3.5)])
    lg.drop(E + 2 * S)
    feed(lg, [(E + 3 * S, 3.5)])
    assert lg.interruptions[0]["from_ms"] == E + S and lg.incomplete is not None


def test_an_incomplete_outcome_keeps_its_path_but_never_becomes_final():
    lg = leg()
    feed(lg, [(E + 30 * S, 3.6), (E + 31 * S, 3.1)])
    assert lg.exit["reason"] == "initial stop"
    r = lg.result({})
    assert r["state"] == "incomplete" and r["final_r_net"] is None
    assert r["incomplete_from"] == "2026-10-02T00:00:31.000Z"


def test_observation_statistics():
    lg = leg()
    feed(lg, [(E + S, 3.5), (E + 3 * S, 3.5), (E + 4 * S, 3.5)])
    assert lg.observations == 3
    assert lg.median_interval_s() == D("1") and lg.max_interval_s() == D("2")


# A 4-hour candle served late is waited for, then replayed.

def script():
    return [(B0 + 10 * MIN, 4.8), (B0 + H4 + 5, 4.52), (B0 + H4 + S, 4.49),
            (B0 + H4 + 2 * S, 4.40)]


def test_a_late_candle_gives_the_same_outcome_as_an_on_time_one():
    on_time = history(*RISING)
    on_time[B0] = candle(4.7, 4.9, 4.7, 4.9)
    a = leg()
    feed(a, script(), on_time)

    late = history(*RISING)
    b = leg()
    feed(b, script(), late)
    assert b.exit is None and b.waiting_for == B0          # candle opening B0 not served
    late[B0] = candle(4.7, 4.9, 4.7, 4.9)
    b.resume(late)
    assert b.exit == a.exit == {"reason": "trailing stop", "at_ms": B0 + H4 + S,
                                "price": D("4.49")}


# The result: gross R, fees, funding, provisional, final.

def q(x, unit="0.000001"):
    return D(x).quantize(D(unit), rounding=ROUND_HALF_EVEN)


H1 = B0 + H                               # 01:00 and 02:00 UTC funding instants
H2 = B0 + 2 * H


def walk(lg, until_ms, *, oracle=D("3.7"), mark=D("3.7"), last_mark=D("4.02"), start=E):
    """Marks every 10 s from `start` to `until_ms`, the last one at `last_mark`."""
    t = start
    while t < until_ms:
        t = min(t + 10 * S, until_ms)
        lg.observe(t, last_mark if t == until_ms else mark, oracle, {})


def test_gross_r_fees_and_funding_by_hand():
    lg = leg(time_limit_ms=H2 + 20 * S)
    walk(lg, H1 - 8 * S, last_mark=D("3.7"))
    lg.observe(H1 + 2 * S, D("3.7"), D("3.6"), {})          # nearest 01:00: oracle 3.6
    walk(lg, H2 - 9 * S, start=H1 + 2 * S, oracle=D("3.9"), last_mark=D("3.7"))
    lg.observe(H2 + S, D("3.7"), D("3.8"), {})              # nearest 02:00: oracle 3.8
    walk(lg, H2 + 20 * S, start=H2 + S, oracle=D("3.9"))
    assert lg.exit == {"reason": "14-day limit", "at_ms": H2 + 20 * S, "price": D("4.02")}
    r = lg.result({H1: D("0.0000125"), H2: D("-0.00001")})
    # gross 0.52 × 234.37 = 121.8724; fees 0.00045 × 234.37 × (3.5 + 4.02) = 0.79310808
    # funding 234.37 × 3.6 × 0.0000125 + 234.37 × 3.8 × −0.00001 = 0.00164059
    # net 121.07765133 → 1.6143686844 R; gross R 0.52 / 0.32 = 1.625
    assert r["state"] == "final" and r["missing"] == []
    assert D(r["gross_r"]) == q("1.625", "0.0001")
    assert D(r["fees_usd"]) == q("0.79310808")
    assert D(r["funding_usd"]) == q("0.00164059")
    assert D(r["net_usd"]) == q("121.07765133")
    assert D(r["final_r_net"]) == q("1.6143686844", "0.0001")
    assert r["exit"] == {"reason": "14-day limit", "at": "2026-10-02T02:00:20.000Z",
                         "price": "4.02"}


def test_a_funding_rate_not_read_yet_leaves_the_result_provisional_with_its_hour():
    lg = leg(time_limit_ms=H2 + 20 * S)
    walk(lg, H2 + 20 * S)
    r = lg.result({H1: D("0.0000125")})
    assert r["state"] == "provisional"
    assert r["missing"] == ["funding rate 2026-10-02T02:00:00.000Z"]
    assert r["final_r_net"] is not None and r["funding_usd"] is None
    assert lg.result({H1: D("0.0000125"), H2: D("0")})["state"] == "final"   # a late read


def test_an_hour_without_an_oracle_read_is_missing_never_estimated():
    # An interruption over 01:00 whose first mark after is below the stop: the exit
    # is proven, but no oracle price was read within 10 s of 01:00.
    lg = leg()
    walk(lg, H1 - 20 * S, last_mark=D("3.7"))
    lg.observe(H1 + 30 * S, D("3.10"), D("3.10"), {})
    assert lg.exit["reason"] == "stop crossed during interruption"
    r = lg.result({H1: D("0.0000125")})
    assert r["state"] == "provisional"
    assert r["missing"] == ["oracle price 2026-10-02T01:00:00.000Z"]


def test_the_trade_leg_is_measured_on_the_risk_actually_taken():
    # declared 3.512 × 250.00 → 1 R = 0.332 × 250 = $83.00; +2 R at 4.176
    lg = fw.Leg(entry_price=D("3.512"), entry_ms=E + 2 * MIN, stop=D("3.180"),
                size=D("250.00"), risk_usd=D("83.00"),
                activation=fw.plus_2r(D("3.512"), D("3.180")), time_limit_ms=E + 2 * MIN + 30 * S)
    assert lg.activation == D("4.176")
    for i in range(1, 4):
        lg.observe(E + 2 * MIN + 10 * S * i, D("4.02"), D("4.02"), {})
    r = lg.result({})
    # gross 0.508 × 250 = 127; fees 0.00045 × 250 × 7.532 = 0.84735; no funding hour
    assert D(r["gross_r"]) == q(D("0.508") / D("0.332"), "0.0001")
    assert D(r["net_usd"]) == q("126.15265")
    assert D(r["final_r_net"]) == q(D("126.15265") / D("83.00"), "0.0001")
    assert r["state"] == "final"


def test_an_open_leg_has_no_result_yet():
    r = leg().result({})
    assert r["state"] == "open" and r["exit"] is None and r["net_usd"] is None


def test_a_trade_declared_in_the_plans_own_minute_starts_at_the_plans_entry():
    """Found by the end-to-end demonstration (2026-09-29): the declaration
    reads the minute (18:03:00) while the plan's entry, its first observation,
    was 18:03:14. Nothing can be observed before the plan exists; starting
    the trade at 18:03:00 made a 14-second silence and an incomplete trade."""
    import copy
    import json
    from pathlib import Path
    from openinterests.research.momentum_breakout import follow as fo, record as rec
    f = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                    "plan_example.json").read_text())
    f["execution"] = {"state": "declared", "suggested": f["execution"]["suggested"],
                      "declared": {"at": "2026-10-02T00:00:00.000Z", "entry_price": "3.512",
                                   "size": "250", "confirmed_at": "2026-10-02T00:01:00.000Z", "venue": "Hyperliquid Mainnet"},
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
    trade = fo.trade_leg(copy.deepcopy(f))
    assert trade.entry_ms == rec.ms(f["entry"]["at"])          # 00:00:31, not 00:00:00
    assert trade.entry_price == D("3.512")
    # its 14-day limit still counts from the declared time
    assert trade.limit_ms == rec.ms("2026-10-02T00:00:00.000Z") + 14 * 86_400_000


def test_a_trade_declared_after_the_plans_entry_starts_at_its_declared_time():
    import copy
    import json
    from pathlib import Path
    from openinterests.research.momentum_breakout import follow as fo, record as rec
    f = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                    "plan_example.json").read_text())
    f["execution"] = {"state": "declared", "suggested": f["execution"]["suggested"],
                      "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                   "size": "250", "confirmed_at": "2026-10-02T00:31:00.000Z", "venue": "Hyperliquid Mainnet"},
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
    assert fo.trade_leg(copy.deepcopy(f)).entry_ms == rec.ms("2026-10-02T00:09:00.000Z")


# -- rules v3 (Vincent, 2026-10-01) -------------------------------------------------

def test_rules_v3_have_no_forced_exit_after_14_days():
    lg = leg(time_limit_ms=None)
    events = feed(lg, [(E + i * 10 * S, 3.5) for i in range(1, 4)]
                  + [(LIMIT + 10 * S * i, 3.6) for i in range(0, 2)])
    assert "exit" not in kinds(events) and lg.exit is None
    assert kinds(feed(lg, [(LIMIT + 30 * S, 3.18)])) == ["interruption", "exit"]


from tests.momentum_v3_example import v3_fiche  # noqa: E402


def entry(**over):
    return fw.ConditionalEntry(v3_fiche(**over))


def test_the_reference_enters_at_the_first_mark_under_the_buy_limit():
    """Aligned on the order at Confirm (Vincent, 2026-10-02/03): no crossing of
    the pivot is required — the reference buys at the first mark at or under
    the buy limit, as a limit order sent then would."""
    e = entry()
    assert e.observe(E + 6 * S, D("3.60")) == []          # above the buy limit: no entry
    [ev] = e.observe(E + 9 * S, D("3.45"))                # under the pivot 3.500: enters
    assert ev["kind"] == "triggered" and e.triggered == (E + 9 * S, D("3.45"))
    assert e.above == E + 6 * S and e.state == "triggered"


def test_the_stop_reached_before_any_entry_invalidates_the_plan_for_good():
    e = entry()
    [ev] = e.observe(E + 5 * S, D("3.18"))
    assert ev["kind"] == "invalidated" and e.state == "invalidated"
    assert e.observe(E + 9 * S, D("3.52")) == []          # a later cross reopens nothing


def test_the_target_reached_once_closes_the_occasion_even_if_the_price_comes_back():
    e = entry()
    e.observe(E + 5 * S, D("3.52"))                       # triggered
    [ev] = e.observe(E + 9 * S, D("3.63"))
    assert ev["kind"] == "entry_closed" and e.state == "target reached"
    assert e.observe(E + 15 * S, D("3.51")) == [] and e.state == "target reached"


def test_no_entry_before_the_signal_expires_closes_the_plan():
    e = entry()
    expiry = fw.record.ms("2026-10-04T00:00:31.000Z")
    [ev] = e.observe(expiry, D("3.45"))
    assert ev["kind"] == "expired_before_entry"


def test_marks_before_the_plan_was_sent_count_for_nothing():
    assert entry().observe(E - 10 * S, D("3.0")) == []


def test_a_running_position_shows_how_long_it_is_held_and_its_funding_so_far():
    lg = leg(time_limit_ms=None)
    first_hour = B0 + H
    feed(lg, [(t, 3.6) for t in range(E + 10 * S, first_hour + 2 * H + 1, 10 * S)])
    run = lg.running({first_hour: D("0.0001")})
    assert run["held_s"] == (lg.last_ms - E) // 1000
    #: two hours passed: one read (234.37 × 3.6 × 0.0001), the other missing, never estimated.
    assert (run["funding_usd"], run["funding_hours"], run["missing_hours"]) == \
        ("0.084373", 1, 1)
    feed(lg, [(lg.last_ms + 5 * S, 3.0)])
    assert lg.running({}) is None


# -- the Target's third (rules v3, Vincent 2026-10-02) ---------------------------------

def test_a_third_is_sold_at_the_first_mark_at_or_above_the_target_the_rest_runs():
    lg = leg(time_limit_ms=None, target=D("3.70"))
    events = feed(lg, [(E + 5 * S, 3.6), (E + 10 * S, 3.71), (E + 15 * S, 3.75)])
    assert kinds(events) == ["target_reached"] and lg.sale == (E + 10 * S, D("3.71"))
    assert lg.exit is None                                  # the rest goes on
    feed(lg, [(E + 20 * S, 3.18)])
    r = lg.result({})
    #: per unit: (3.71 − 3.5) / 3 + (3.18 − 3.5) × 2 / 3 = −0.143333… → −0.4479 R
    assert r["gross_r"] == "-0.4479"
    assert r["target_sale"] == {"at": fw.record.iso(E + 10 * S), "price": "3.71",
                                "share": "0.3333"}
    fees = D("0.00045") * D("234.37") * (D("3.5") + D("3.71") / 3 + D("3.18") * 2 / 3)
    assert r["fees_usd"] == str(fees.quantize(D("0.000001"), rounding=ROUND_HALF_EVEN))


def test_the_stop_wins_over_the_target_on_the_same_mark():
    lg = leg(time_limit_ms=None, target=D("3.70"))
    feed(lg, [(E + 5 * S, 3.0)])
    assert lg.sale is None and lg.exit["reason"] == "initial stop"


def test_after_the_target_two_thirds_pay_the_funding():
    lg = leg(time_limit_ms=None, target=D("3.55"))
    feed(lg, [(t, 3.6) for t in range(E + 10 * S, B0 + 2 * H + 1, 10 * S)])
    run = lg.running({B0 + H: D("0.0001")})
    #: sold at 00:00:41, before the 01:00 hour: 234.37 × 2/3 × 3.6 × 0.0001
    assert run["funding_usd"] == str((D("234.37") * (1 - fw.TARGET_SHARE) * D("3.6")
                                      * D("0.0001")).quantize(D("0.000001"),
                                                              rounding=ROUND_HALF_EVEN))


def test_without_a_target_nothing_is_sold_before_the_stop():
    lg = leg(time_limit_ms=None)
    feed(lg, [(E + 5 * S, 9.0), (E + 10 * S, 3.0)])
    assert lg.sale is None and lg.result({})["target_sale"] is None


def test_the_reference_s_risk_and_plus_2r_come_from_its_own_entry_never_from_b():
    """Vincent, 2026-10-03: B recognises the structure only; the R is measured
    on the real entry. Entered at 3.45 with the stop 3.180: risk = size ×
    0.27, +2R at 3.45 + 2 × 0.27 = 3.99."""
    f = v3_fiche()
    leg = fw.reference_leg_at(f, E, "3.45")
    assert leg.activation == D("3.99")
    assert leg.risk_usd == D(f["size_ref"]) * D("0.27")
