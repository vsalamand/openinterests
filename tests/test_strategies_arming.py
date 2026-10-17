"""THE ARMED CONFIGURATION (timeframe mandate §3.2–§3.4, proof 1 in part), on a scene derived by hand: the Daily
A–B–C of `test_strategies_abc_any_unit` (A 8.0, B 12.0, C 9.0, confirmed at the close of its candle 10) and 1h
candles after it, flat at 11.0 until one closes 11.3 above the high of the six before.

- confirmed at 00:00: armed, nothing to enter — the 1h closing with the Daily is not eligible;
- every 1h close after it is judged; the first above the 6-candle high is the entry, its identity the structure
  and that close; a forming 1h candle is never read;
- a Daily close under C invalidates; a Daily close above B does not, unless the version writes it;
- the tenth Daily close without entry: expired. At the confirmation only (route A): the confirmation's close is
  the entry, the same identity on every pass until the next Daily close;
- the plan: the entry candle's close, its share above, the stop one step under C, the validity from the entry."""
from __future__ import annotations

import copy
from decimal import Decimal as D

from openinterests.research.momentum_breakout import plans
from openinterests.research.strategies import arming, composer, preview
from openinterests.research.strategies import evaluate as ev
from tests.test_strategies_abc_any_unit import HAND, PAD, T0, series
from tests.test_strategies_configuration import crit, route_a, route_b

H, DAY = 3_600_000, ev.DAY
CONF = T0 + (PAD + 10) * DAY + DAY                         # the close of the hand's candle 10: C confirmed
BREAK = CONF + 5 * H                                       # the 1h candle opened at CONF + 4h closes at 11.3


def _k(t, h, lo, c, o=None):
    return {"t": t, "o": D(str(o if o is not None else c)), "h": D(str(h)), "l": D(str(lo)), "c": D(str(c)), "v": D(1)}


def daily(*after) -> list:
    """The hand's Daily candles, then `after` — (high, low, close) each, from CONF on — and a forming one."""
    flat = [_k(T0 - i * DAY, 10.5, 9.5, 10) for i in range(60, 0, -1)]    # history enough to look back the wait
    out = flat + series(DAY) + [_k(CONF + i * DAY, *x) for i, x in enumerate(after)]
    return out + [_k(out[-1]["t"] + DAY, 99, 1, 50)]


def hourly(until: int, *, breakout=True) -> list:
    out = []
    for t in range(CONF - 300 * H, until + H, H):          # the last one opens at `until`: forming
        up = breakout and t == BREAK - H
        out.append(_k(t, 11.35 if up else 11.1, 10.9, 11.3 if up else 11.0, 11.0))
    out[-1] = _k(until, 99, 10, 98)                       # forming, far above: never read
    return out


def reading(T, d=None, h=None) -> ev.Reading:
    return ev.Reading(coin="AVAX", signal_candle_ms=T // ev.H4 * ev.H4 - ev.H4, at_ms=T + 60_000, closed_at_ms=T,
                      daily=d or daily(), four_hours="4h candles not read", candles={"1h": h or hourly(T)},
                      ctx={"day_notional": "1e9", "funding": "0", "oi_now": "1", "mark": "11"})


def b_doc(**over) -> dict:
    d = route_b()
    d["result"]["composition"]["target"] = {"kind": "r_multiple", "r": "2"}
    d["result"]["composition"]["configuration"].update(over)
    return d


def test_confirmed_at_midnight_armed_with_nothing_to_enter():
    a = arming.state(b_doc(), reading(CONF))
    assert a["state"] == arming.WAITING and a["configuration"]["confirmed_ms"] == CONF and a["candles_left"] == 10
    assert a["reasons"] == ["no entry close after the confirmation yet"]
    s = a["configuration"]["structure"]
    assert (s["origin"], s["entry"], s["low"]) == (D("8.0"), D("12.0"), D("9.0"))


def test_each_1h_close_after_it_is_judged_the_first_above_the_high_is_the_entry():
    for T in range(CONF + H, BREAK, H):
        a = arming.state(b_doc(), reading(T))
        assert a["state"] == arming.WAITING and a["entry_ms"] == T, T
    a = arming.state(b_doc(), reading(BREAK, daily((11.4, 10.9, 11.2))))
    assert a["state"] == arming.ENTRY and a["entry_ms"] == BREAK
    assert arming.identity("AVAX", a).endswith(f"-e{BREAK}") and "mbs-AVAX-" in arming.identity("AVAX", a)


def test_a_forming_1h_candle_is_never_read():
    a = arming.state(b_doc(), reading(CONF + 2 * H, h=hourly(CONF + 2 * H, breakout=False)))
    assert a["state"] == arming.WAITING                     # the forming 98 close above everything: not read


def test_a_daily_close_under_c_invalidates():
    T = CONF + DAY + 3 * H
    a = arming.state(b_doc(), reading(T, daily((11.0, 8.8, 8.95)), hourly(T)))
    assert a["state"] == arming.INVALIDATED and a["reasons"] == ["Daily close 8.95 under C 9.0"]


def test_a_daily_close_above_b_does_not_unless_written():
    T = CONF + DAY + 3 * H
    d = daily((12.6, 11.0, 12.4))
    assert arming.state(b_doc(), reading(T, d, hourly(T)))["state"] in (arming.WAITING, arming.ENTRY)
    written = b_doc(invalidation=[{"close": "above", "of": "b"}])
    a = arming.state(written, reading(T, d, hourly(T)))
    assert a["state"] == arming.INVALIDATED and a["reasons"] == ["Daily close 12.4 above B 12.0"]


def test_the_tenth_daily_close_without_entry_expires_the_wait():
    calm = [(11.4, 10.9, 11.1)] * 10
    T = CONF + 9 * DAY + 2 * H
    a = arming.state(b_doc(), reading(T, daily(*calm[:9]), hourly(T, breakout=False)))
    assert a["state"] == arming.WAITING and a["candles_left"] == 1
    T = CONF + 10 * DAY + 2 * H
    assert arming.state(b_doc(), reading(T, daily(*calm), hourly(T, breakout=False)))["state"] == arming.NONE


def test_at_the_confirmation_only_the_confirmation_close_is_the_entry():
    d = route_a()
    d["selection"]["criteria"] = [crit("m.structure_abc", "1D", "setup")]
    d["result"]["composition"].update(configuration={"kind": "structure", "timeframe": "Daily"}, stop={"kind": "c"},
                                      after_fill={"kind": "hold"})
    seen = {arming.identity("AVAX", arming.state(d, reading(T))) for T in (CONF, CONF + H, CONF + 14 * H)}
    assert len(seen) == 1 and arming.state(d, reading(CONF))["state"] == arming.ENTRY
    T = CONF + DAY + H
    assert arming.state(d, reading(T, daily((11.4, 10.9, 11.2)), hourly(T)))["state"] == arming.NONE


def test_the_stop_one_step_under_c_keeps_its_own_price_grid():
    """C 9.0 and the reference 11.3 lie either side of 10: the stop's grid is 0.0001, the reference's 0.001. Rounded
    to the reference's grid, « one step under C » fell back on C itself."""
    p = composer.plan(b_doc(), reading(BREAK, daily((11.4, 10.9, 11.2))), sz=2, capital_usd=D(500), daily_full=[])
    assert D(p["initial_stop"]) == D("8.9999")


def test_the_plan_at_the_entry():
    r = reading(BREAK, daily((11.4, 10.9, 11.2)))
    p = composer.plan(b_doc(), r, sz=2, capital_usd=D(500), daily_full=[])
    step = plans.price_step(D("9.0"), 2)
    assert p["reference_price"] == "11.3" and D(p["worst_entry"]) == (D("11.3") * D("1.005")).quantize(
        plans.price_step(D("11.3"), 2), rounding="ROUND_DOWN")
    assert D(p["initial_stop"]) == D("9.0") - step and p["valid_until_ms"] == BREAK + 6 * H
    assert p["entry_tf"] == "1h" and p["signal_close_ms"] == BREAK and p["configuration"]["confirmed_ms"] == CONF
    assert composer.plan(b_doc(), reading(CONF + H), sz=2, capital_usd=D(500), daily_full=[]).startswith("no plan:")


def test_the_preview_says_entry_waiting_or_none_by_market():
    r = {"AVAX": reading(BREAK, daily((11.4, 10.9, 11.2))), "SOL": reading(CONF + 3 * H),
         "BTC": reading(CONF + 3 * H, d=[_k(CONF - i * DAY, 10.5, 9.5, 10) for i in range(120, 0, -1)])}
    rows = {c: preview._armed_row(b_doc(), c, x, ctx={"sizes": {"AVAX": 2}}, capital={}, read=None, now_ms=BREAK,
                                  pacer=None, chart=None) for c, x in r.items()}
    assert [rows[c]["armed"]["state"] for c in ("AVAX", "SOL", "BTC")] == ["entry", "waiting", "none"]
    assert rows["SOL"]["armed"]["candles_left"] == 10 and rows["SOL"]["armed"]["configuration"]["structure"]["low"] == "9.0"
    assert [v["state"] for v in rows["SOL"]["verdicts"][1:]] == ["pass", "fail"]
    assert rows["BTC"]["first"] == "no setup confirmed · Daily"


def test_a_candle_the_judgment_needs_not_served_is_named_never_a_none():
    """§3.1: each unit's last closed candle at the judged instant — the Daily of 00:00 missing at 03:00, the 1h of
    05:00 missing at 05:00: undecidable, named; nothing else is read into it."""
    a = arming.state(b_doc(), reading(CONF + 3 * H, d=daily()[:-4]))
    assert (a["state"], a["reasons"]) == (arming.UNDECIDABLE, ["Daily candle closed 00:00 not served"])
    assert a["missing"]["unit"] == "Daily" and a["missing"]["close_ms"] == CONF
    late = [k for k in hourly(BREAK) if k["t"] != BREAK - H]
    a = arming.state(b_doc(), reading(BREAK, daily((11.4, 10.9, 11.2)), late))
    assert (a["state"], a["reasons"], a["missing"]["close_ms"]) == (
        arming.UNDECIDABLE, ["1H candle closed 05:00 not served"], BREAK)


def test_a_version_before_is_never_armed():
    from tests.test_strategies_initial_configurations import configs
    d = copy.deepcopy(configs()["3-long-pullback-in-a-trend"])
    assert d["clock"] == "4h-close"                        # judged by the evaluator as before: nothing here reads it


def test_a_version_on_its_units_closes_is_judged_by_the_trader_s_limits_alone():
    """No « not the one in service » for a version written to be executed: its plan is executable when within the
    trader's limits, as the trade page will judge it."""
    p = composer.plan(b_doc(), reading(BREAK, daily((11.4, 10.9, 11.2))), sz=2, capital_usd=D(500), daily_full=[])
    assert "this composition is not the one in service" not in p["status"]["reasons"]
