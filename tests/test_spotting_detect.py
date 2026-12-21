"""SPOTTING'S ONE DEFINITION OF AN EVENT (epic-spotting-notifications, S1; technical design AD-2): the three events on
fixture candles, spent levels, two levels at one price, the funding flip with its first sign, cooldown and bridge, the
sign held through the cooldown (story 7.7), event life and spot agreement."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.spotting import detect as dt

H, DAY = dt.H, dt.DAY
#: MONDAY 2026-12-14: yesterday (Sunday 13) is the last day of the week before, so its low can be the week's low
MONDAY = int(datetime(2026, 12, 14, tzinfo=timezone.utc).timestamp() * 1000)


def _daily(days=70, *, until=MONDAY, low_day=D("90"), high_day=D("110")) -> list:
    """Closed Daily candles up to the day before `until`: each day of the last two weeks 95 to 105, yesterday 90 to 110,
    so that yesterday's low (90) is also last week's low and yesterday's high (110) last week's high; the months before
    70 to 130, out of every fixture's reach."""
    out = []
    for i in range(days, 0, -1):
        t = until - i * DAY
        lo, hi = (low_day, high_day) if i == 1 else (D("95"), D("105")) if i <= 14 else (D("70"), D("130"))
        out.append({"t": t, "o": D("100"), "h": hi, "l": lo, "c": D("100"), "v": D("1")})
    return out


def _c(t, o, h, l, c):  # noqa: E741
    return {"t": t, "o": D(o), "h": D(h), "l": D(l), "c": D(c), "v": D("1")}


def _kinds(events):
    return sorted((e["kind"], tuple(x["name"] for x in e["levels"])) for e in events)


def test_a_wick_above_pdh_closing_under_it_is_swept_then_reclaimed():
    daily = _daily(high_day=D("110"))
    c = [_c(MONDAY, "100", "100", "99", "100"), _c(MONDAY + H, "100", "112", "99", "108")]
    events, state = dt.detect({}, "SOL", c, daily, {}, MONDAY + 2 * H)
    #: PDH and PWH share 110: one event naming both, spending both
    assert _kinds(events) == [("reclaim", ("PDH", "PWH"))]
    e = events[0]
    assert e["close_ms"] == MONDAY + 2 * H and e["close"] == "108" and e["move"] == "down" and e["extreme"] == "112"
    assert e["id"] == dt.event_id("SOL", "reclaim", ["PDH", "PWH"], MONDAY + 2 * H) and len(e["id"]) == 16
    #: A SECOND SWEEP OF PDH THAT DAY: nothing, the level spent in its period
    c.append(_c(MONDAY + 2 * H, "108", "111", "107", "109"))
    again, _ = dt.detect(state, "SOL", c, daily, {}, MONDAY + 3 * H)
    assert again == []


def test_two_closes_under_pdl_are_broken_and_held_at_the_second_close_naming_pdl_and_pwl():
    daily = _daily()
    c = [_c(MONDAY, "100", "100", "88", "89")]
    first, state = dt.detect({}, "BTC", c, daily, {}, MONDAY + H)
    #: ONE CLOSE BEYOND, NOT HELD: nothing, the level left unspent
    assert first == [] and state.get("spent") == []
    c.append(_c(MONDAY + H, "89", "90", "87", "88"))
    events, state = dt.detect(state, "BTC", c, daily, {}, MONDAY + 2 * H)
    assert _kinds(events) == [("break_hold", ("PDL", "PWL"))]
    assert events[0]["move"] == "down" and events[0]["extreme"] == "100"  # the highest high of the two candles


def test_no_level_event_without_the_closed_day_before():
    daily = _daily()[:-1]
    c = [_c(MONDAY, "100", "112", "99", "108")]
    assert dt.detect({}, "SOL", c, daily, {}, MONDAY + H)[0] == []


def test_a_break_across_the_utc_day_change_judges_both_candles_on_the_second_day_s_levels():
    #: SUNDAY 23:00 closes above Saturday's high (105), Monday 00:00 too: against Monday's levels (Sunday's high, 110)
    #: neither close is beyond, so nothing; against Sunday's they would have been
    daily = _daily()
    c = [_c(MONDAY - H, "104", "107", "104", "106"), _c(MONDAY, "106", "107", "105", "106")]
    assert dt.detect({}, "ETH", c, daily, {}, MONDAY + H)[0] == []
    #: the same pair above 110 breaks and holds PDH and PWH at Monday's levels
    c = [_c(MONDAY - H, "104", "112", "104", "111"), _c(MONDAY, "111", "113", "110", "112")]
    assert _kinds(dt.detect({}, "ETH", c, daily, {}, MONDAY + H)[0]) == [("break_hold", ("PDH", "PWH"))]


def test_candles_unread_at_the_close_give_no_event():
    assert dt.detect({}, "SOL", [], _daily(), {}, MONDAY + H) == ([], {})


def _funding(close_ms, rate, *, hours=24, skip=()):
    return {"paid": {close_ms - i * H: D(rate) for i in range(hours) if i not in skip}, "in_force": {}}


def _bars(close_ms):
    return [_c(close_ms - H, "100", "100", "100", "100")]


def test_funding_first_exit_sets_the_sign_then_flips_once_then_cools_down_then_a_jump_flips():
    t = MONDAY
    events, state = dt.detect({}, "AVAX", _bars(t), [], _funding(t, "0.00001"), t)
    assert events == [] and state["sign"] == 1
    #: INSIDE THE DEAD ZONE: nothing, the sign kept
    events, state = dt.detect(state, "AVAX", _bars(t + H), [], _funding(t + H, "0.000002"), t + H)
    assert events == [] and state["sign"] == 1
    events, state = dt.detect(state, "AVAX", _bars(t + 2 * H), [], _funding(t + 2 * H, "-0.000012"), t + 2 * H)
    assert _kinds(events) == [("funding_flip", ())]
    assert D(events[0]["mean_rate"]) == D("-0.000012") and events[0]["bridged_hour_ms"] is None
    assert events[0]["close"] == "100" and events[0]["move"] is None and events[0]["levels"] == []
    #: A SECOND FLIP WITHIN 24 HOURS: nothing; the sign follows it, the last flip's sign kept (story 7.7)
    events, state = dt.detect(state, "AVAX", _bars(t + 5 * H), [], _funding(t + 5 * H, "0.00001"), t + 5 * H)
    assert events == [] and state["sign"] == 1 and state["flip_sign"] == -1
    #: HELD THROUGH THE COOLDOWN: one flip at its end
    t2 = t + 2 * H + DAY
    events, state = dt.detect(state, "AVAX", _bars(t2), [], _funding(t2, "0.00001"), t2)
    assert _kinds(events) == [("funding_flip", ())] and state["flip_sign"] == 1
    #: A MEAN JUMPING ACROSS THE WHOLE ZONE IN ONE HOUR, past the cooldown: one flip
    t3 = t2 + DAY
    events, state = dt.detect(state, "AVAX", _bars(t3 - H), [], _funding(t3 - H, "0.00001"), t3 - H)
    assert events == []
    events, state = dt.detect(state, "AVAX", _bars(t3), [], _funding(t3, "-0.00002"), t3)
    assert _kinds(events) == [("funding_flip", ())]


def test_the_newest_hour_bridged_by_its_rate_in_force_two_missing_unread():
    t = MONDAY
    _, state = dt.detect({}, "AVAX", _bars(t - H), [], _funding(t - H, "0.00001"), t - H)
    f = _funding(t, "-0.00002", skip=(0,))
    f["in_force"] = {t: D("-0.00002")}
    events, _ = dt.detect(state, "AVAX", _bars(t), [], f, t)
    assert events and events[0]["bridged_hour_ms"] == t
    #: TWO PAID RATES MISSING: no flip, the sign untouched
    events, kept = dt.detect(state, "AVAX", _bars(t), [], dict(_funding(t, "-0.00002", skip=(0, 1)), in_force={t: D("1")}), t)
    assert events == [] and kept["sign"] == 1
    #: ONE MISSING WITH NO RATE IN FORCE: unread too
    assert dt.detect(state, "AVAX", _bars(t), [], _funding(t, "-0.00002", skip=(0,)), t)[0] == []


#: STORY 7.7 (SP-REQ-06, SP-REQ-07; SP-OQ-9 settled by Vincent, 2026-12-16): AT THE COOLDOWN'S END THE MEAN IS COMPARED
#: WITH THE LAST FLIP RECORDED, NOT WITH THE LAST SIGN SEEN
T = MONDAY + 10 * H


def _hours(state, rate_at, first, last):
    """Detect at each close from `first` to `last`, the 24-hour mean at each one `rate_at(close)`: `(flips, state)`."""
    flips = []
    for c in range(first, last + 1, H):
        events, state = dt.detect(state, "AVAX", _bars(c), [], _funding(c, rate_at(c)), c)
        flips += [(e["close_ms"], dt._sign(D(e["mean_rate"]))) for e in events]
    return flips, state


def test_a_flip_that_turns_back_inside_the_cooldown_and_holds_is_recorded_at_its_end():
    """Positive at 10:00, negative from 13:00 and holding: one flip to negative at the next day's 10:00 close."""
    rate = lambda c: "-0.00001" if c < T or c >= T + 3 * H else "0.00001"  # noqa: E731
    flips, state = _hours({}, rate, T - H, T + 30 * H)
    assert flips == [(T, 1), (T + DAY, -1)]
    assert state["sign"] == -1 and state["flip_sign"] == -1 and state["cooldown_ms"] == T + 2 * DAY


def test_a_flip_whose_sign_turns_back_again_before_the_cooldown_ends_records_nothing():
    """Positive at 10:00, negative from 13:00, positive again from the next day's 06:00: no flip at its 10:00."""
    rate = lambda c: "-0.00001" if c < T or T + 3 * H <= c < T + 20 * H else "0.00001"  # noqa: E731
    flips, state = _hours({}, rate, T - H, T + 30 * H)
    assert flips == [(T, 1)] and state["flip_sign"] == 1 and state["cooldown_ms"] == T + DAY


def test_a_mean_crossing_back_and_forth_after_the_cooldown_flips_at_most_once_a_day():
    rate = lambda c: "-0.00001" if c < T or (c >= T + DAY and (c // H) % 2) else "0.00001"  # noqa: E731
    flips, _ = _hours({}, rate, T - H, T + 4 * DAY)
    assert len(flips) == 4 and flips[0] == (T, 1)
    assert all(b[0] - a[0] >= DAY for a, b in zip(flips, flips[1:]))


def test_a_state_written_before_7_7_takes_its_last_sign_as_the_last_flip_s():
    """A market's state written by S1 (7.1): `sign`, a cooldown ended, no `flip_sign`."""
    before = {"spent": [], "sign": -1, "cooldown_ms": T - 5 * H, "last_close_ms": T - H}
    events, state = dt.detect(before, "AVAX", _bars(T), [], _funding(T, "-0.00001"), T)
    assert events == [] and state["flip_sign"] == -1 and state["cooldown_ms"] == T - 5 * H
    #: IN THE DEAD ZONE OR UNREAD: the state as it was written
    assert dt.detect(before, "AVAX", _bars(T), [], _funding(T, "0.000001"), T) == ([], before)
    events, state = dt.detect(before, "AVAX", _bars(T), [], _funding(T, "0.00001"), T)
    assert _kinds(events) == [("funding_flip", ())] and state["flip_sign"] == 1


def test_a_market_s_first_sign_sets_both_signs_and_records_no_flip():
    events, state = dt.detect({}, "AVAX", _bars(T), [], _funding(T, "0.000001"), T)
    assert events == [] and "sign" not in state and "flip_sign" not in state
    events, state = dt.detect(state, "AVAX", _bars(T + H), [], _funding(T + H, "-0.00001"), T + H)
    assert events == [] and state["sign"] == -1 and state["flip_sign"] == -1 and "cooldown_ms" not in state


def test_event_life_ends_at_the_close_that_undoes_it_or_after_24_hours():
    daily = _daily()
    c = [_c(MONDAY, "100", "112", "99", "108")]
    e = dt.detect({}, "SOL", c, daily, {}, MONDAY + H)[0][0]
    assert dt.alive(e, [(MONDAY + 2 * H, D("109"))], [], MONDAY + 2 * H)
    #: A LATER CLOSE BEYOND THE LEVEL ENDS THE SWEEP AT THAT CLOSE
    closes = [(MONDAY + 2 * H, D("109")), (MONDAY + 3 * H, D("111"))]
    assert dt.alive(e, closes, [], MONDAY + 3 * H - 1)
    assert not dt.alive(e, closes, [], MONDAY + 3 * H)
    #: ANOTHER LEFT 25 HOURS: ended at 24
    assert dt.alive(e, [], [], MONDAY + H + DAY - 1)
    assert not dt.alive(e, [], [], MONDAY + H + 25 * H)
    #: BROKEN AND HELD ENDS AT THE FIRST LATER CLOSE BACK INSIDE THE LEVEL
    held = {"kind": dt.BREAK_HOLD, "close_ms": MONDAY + H, "levels": [{"name": "PDH", "price": "110"}]}
    assert dt.alive(held, [(MONDAY + 2 * H, D("111"))], [], MONDAY + 2 * H)
    assert not dt.alive(held, [(MONDAY + 2 * H, D("109"))], [], MONDAY + 2 * H)
    #: A FLIP ENDS AT THE FIRST LATER MEAN OF THE OTHER SIGN, NEVER AT ONE OF ITS OWN
    flip = {"kind": dt.FUNDING_FLIP, "close_ms": MONDAY + H, "mean_rate": "-0.00002"}
    assert dt.alive(flip, [], [(MONDAY + 2 * H, D("-0.00003"))], MONDAY + 2 * H)
    assert not dt.alive(flip, [], [(MONDAY + 2 * H, D("0.00002"))], MONDAY + 2 * H)


def test_spot_agrees_on_the_tile_s_rule_its_share_as_shown_and_its_floor():
    """Technical design AD-69: `readings.PRESSURE` on the share as the tile shows it, `readings.spot_floor()` on the
    tile's volume (`floor_volume_usd`); never for a funding flip, which has no move, nor without spot."""
    up = {"move": "up", "kind": "reclaim"}
    assert dt.agrees(up, {"volume_usd": "2000000", "delta_usd": "60000", "floor_volume_usd": "2000000"})
    #: 1.96 % IS SHOWN 2.0 %: THE TILE SAYS « Spot buying », SPOTTING AGREES
    assert dt.agrees(up, {"volume_usd": "2000000", "delta_usd": "39200", "floor_volume_usd": "2000000"})
    assert not dt.agrees(up, {"volume_usd": "2000000", "delta_usd": "38000", "floor_volume_usd": "2000000"})
    #: THE FLOOR ON THE TILE'S VOLUME, NOT ON THE VENUES SUMMED: under it, « too thin to read »
    assert not dt.agrees(up, {"volume_usd": "2000000", "delta_usd": "60000", "floor_volume_usd": "800000"})
    assert not dt.agrees(up, {"volume_usd": "2000000", "delta_usd": "60000", "floor_volume_usd": None})
    assert not dt.agrees(up, None)
    assert not dt.agrees({"move": None, "kind": "funding_flip"},
                         {"volume_usd": "9000000", "delta_usd": "900000", "floor_volume_usd": "9000000"})
    assert dt.agrees({"move": "down"}, {"volume_usd": "2000000", "delta_usd": "-40000", "floor_volume_usd": "2000000"})
    assert not dt.agrees({"move": "down"}, {"volume_usd": "2000000", "delta_usd": "40000", "floor_volume_usd": "2000000"})
