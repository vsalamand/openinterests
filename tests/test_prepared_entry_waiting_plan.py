"""THE PLAN OF A CONFIGURATION THAT WAITS (Mainnet readiness plan, M3, lot P3), on the arming scene (A–B–C Daily, B 12.0,
C 9.0; 1h flat, high 11.1; Entry: a 1h close above the 6-candle high).

- the trigger's level, read now from the entry unit's closed candles: the 6-candle high, 11.1 — what the next close
  must pass; a version without a trigger, or a trigger without a level, says why;
- the waiting plan: its reference the level, B's cap the level plus the version's share (rounded down: never above),
  the stop one step under C, the Target at the cap, the size at the cap, valid until the wait ends — what a Confirm
  before the trigger seals; the plan at the entry is unchanged."""
from __future__ import annotations

from decimal import ROUND_DOWN, Decimal as D

from openinterests.research.momentum_breakout import plans
from openinterests.research.strategies import arming, composer
from tests.test_strategies_arming import BREAK, CONF, DAY, H, b_doc, daily, hourly, reading
from tests.test_strategies_configuration import route_a


def test_the_trigger_s_level_is_the_high_the_next_close_must_pass():
    got = arming.trigger_level(b_doc(), reading(CONF + 2 * H))
    assert (got["level"], got["element"]) == (D("11.1"), "m.breakout_high")
    h = hourly(CONF + 2 * H)
    h[-2] = dict(h[-2], h=D("11.2"))                                                # the last CLOSED one, higher
    assert arming.trigger_level(b_doc(), reading(CONF + 2 * H, h=h))["level"] == D("11.2")
    assert "trigger" in arming.trigger_level(route_a(), reading(CONF + 2 * H))
    d = b_doc()
    d["selection"]["criteria"][1]["element"] = "m.rsi"
    assert "names no level" in arming.trigger_level(d, reading(CONF + 2 * H))


def test_the_waiting_plan_seals_b_s_caps_at_the_trigger_s_level():
    r = reading(CONF + 2 * H)
    a = arming.state(b_doc(), r)
    assert a["state"] == arming.WAITING
    p = composer.plan(b_doc(), r, sz=2, capital_usd=D(500), daily_full=[], armed=a, waiting_level=D("11.1"))
    cap = (D("11.1") * D("1.005")).quantize(plans.price_step(D("11.1"), 2), rounding=ROUND_DOWN)
    assert p["reference_price"] == "11.1" and D(p["worst_entry"]) == cap == D("11.155")
    assert D(p["initial_stop"]) == D("8.9999") and p["reference_how"] == "the trigger's level"
    assert D(p["target"]["price"]) == (cap + 2 * (cap - D("8.9999"))).quantize(plans.price_step(D("11.1"), 2))
    assert p["valid_until_ms"] == CONF + 10 * DAY                                  # the wait's end


def test_only_a_configuration_that_waits_has_a_waiting_plan_and_the_entry_s_plan_is_unchanged():
    r = reading(BREAK, daily((11.4, 10.9, 11.2)))
    a = arming.state(b_doc(), r)
    assert a["state"] == arming.ENTRY
    assert composer.plan(b_doc(), r, sz=2, capital_usd=D(500), daily_full=[], armed=a,
                         waiting_level=D("11.1")).startswith("no plan:")
    p = composer.plan(b_doc(), r, sz=2, capital_usd=D(500), daily_full=[])
    assert p["reference_price"] == "11.3" and p["valid_until_ms"] == BREAK + 6 * H
