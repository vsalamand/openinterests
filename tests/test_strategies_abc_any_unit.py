"""THE A–B–C ON ANY UNIT (timeframe mandate §6, proof 5 in part): the rule of `pivot4h.structure` — strict pivots
over two candles each side, B never closed above, C a higher low never closed under, the last close between C and
B at the confirmation — reads candles, never hours; the unit only dates the confirmation, two candles after C.

- the Daily and 1h cases below are derived by hand, before the code;
- on the 32 recorded rules-v3 detections, the structure of a version on its units' closes, on 4h, equals the 4h
  one of the rule before, long and short, verdict for verdict — and finds every recorded plan's A, B, C;
- a version before keeps the 4h structure alone: on Daily or 1h, still a signal to define."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import pivot4h
from openinterests.research.strategies import document, short_abc
from openinterests.research.strategies import evaluate as ev
from tests import test_strategies_equivalence as eq

H, H4, DAY = 3_600_000, ev.H4, ev.DAY
T0 = 1_788_220_800_000                                     # 2026-09-01 00:00 UTC
#: BY HAND: (high, low, close). A the low of candle 2 (8.0); B the high of candle 5 (12.0), no close above it
#: since; C the low of candle 8 (9.0), above A, no close under it since; the last close (11.1) between C and B.
#: C is a pivot once candle 10 has closed: confirmed at candle 10's close.
HAND = [(10.5, 9.5, 10), (10.4, 9.0, 9.5), (10.0, 8.0, 9.0), (10.6, 8.6, 10.2), (11.0, 9.2, 10.8),
        (12.0, 10.5, 11.0), (11.5, 10.0, 10.6), (11.2, 9.6, 9.9), (10.8, 9.0, 9.4), (11.0, 9.3, 10.4),
        (11.3, 9.8, 11.1)]
PAD = 45                                                    # flat candles before: no pivot among them


def series(step: int, rows=HAND, *, mirror: bool = False) -> list:
    rows = [(10.5, 9.5, 10)] * PAD + list(rows)
    if mirror:                                              # the short's mirror: 20 − price
        rows = [(20 - lo, 20 - hi, 20 - c) for hi, lo, c in rows]
    return [{"t": T0 + i * step, "o": D(str(c)), "h": D(str(hi)), "l": D(str(lo)), "c": D(str(c)), "v": D(1)}
            for i, (hi, lo, c) in enumerate(rows)]


@pytest.mark.parametrize("step", [DAY, H4, H])
def test_the_hand_derived_structure_on_each_unit(step):
    cs = series(step)
    s = pivot4h.structure(cs, step=step)
    i = lambda n: T0 + (PAD + n) * step                     # noqa: E731
    assert (s["origin"], s["entry"], s["low"]) == (D("8.0"), D("12.0"), D("9.0"))
    assert (s["origin_at"], s["entry_at"], s["low_at"], s["confirmed_at"]) == (i(2), i(5), i(8), i(10) + step)
    assert pivot4h.structure(cs[:-1], step=step) is None   # one candle before: C is not a pivot yet


@pytest.mark.parametrize("step", [DAY, H4, H])
def test_the_hand_derived_short_mirror_on_each_unit(step):
    s = short_abc.structure(series(step, mirror=True), step=step)
    assert (s["origin"], s["entry"], s["low"]) == (D("12.0"), D("8.0"), D("11.0"))
    assert s["confirmed_at"] == T0 + (PAD + 10) * step + step


def _doc(element, window, clock=document.LAST_CLOSED):
    return {"selection": {"universe": {"markets": "all", "notional_24h_floor": "0"},
                          "criteria": [{"element": element, "params": {"window": window}, "comparison": "confirmed",
                                        "values": []}]},
            "result": {"kind": "watch", "template": {}}, "risk": {}, "clock": clock}


def _reading(step, cs, instant):
    kw = {"daily": cs} if step == DAY else {"four_hours": cs} if step == H4 else {"candles": {"1h": cs}}
    return ev.Reading(coin="X", signal_candle_ms=instant // H4 * H4 - H4, at_ms=instant, closed_at_ms=instant,
                      ctx={"day_notional": "1", "funding": "0", "oi_now": "1", "mark": "1"}, **kw)


@pytest.mark.parametrize("step,window", [(DAY, "1D"), (H, "1h")])
def test_a_version_on_its_units_closes_judges_the_structure_on_daily_and_1h(step, window):
    cs = series(step)
    confirmed = T0 + (PAD + 10) * step + step
    v = ev.evaluate(_doc("m.structure_abc", window), _reading(step, cs, confirmed))["verdicts"][0]
    assert (v.state, v.value, v.at_ms) == (ev.PASS, "A 8.0 · B 12.0 · C 9.0", confirmed)
    before = ev.evaluate(_doc("m.structure_abc", window), _reading(step, cs, confirmed - step))["verdicts"][0]
    assert before.state == ev.FAIL and before.at_ms == confirmed - step
    short = ev.evaluate(_doc("m.structure_abc_short", window), _reading(step, series(step, mirror=True), confirmed))
    assert short["verdicts"][0].value == "A′ 12.0 · B′ 8.0 · C′ 11.0"


@pytest.mark.parametrize("window", ["1D", "1h"])
def test_a_version_before_keeps_the_4h_structure_alone(window):
    v = ev.evaluate(_doc("m.structure_abc", window, clock="4h-close"), _reading(DAY, series(DAY), T0 + 60 * DAY))
    assert v["verdicts"][0].state == ev.NOT_COMPUTED


def _recorded():
    for di in eq.INPUTS["detections"]:
        for coin, r in eq._readings(di, None):
            if isinstance(r.four_hours, str):
                continue
            close = di["signal_candle_ms"] + H4
            yield coin, r, ev.Reading(**dict(r.__dict__, closed_at_ms=close, comparators_closed=r.comparators))


def test_on_4h_it_equals_the_rule_before_on_every_recorded_detection():
    seen = 0
    for _coin, before, now in _recorded():
        for legacy, element in (("4h.structure_abc", "m.structure_abc"), ("m.structure_abc_short", "m.structure_abc_short")):
            old = ev.judge({"element": legacy, "params": {"window": "4h"} if legacy.startswith("m.") else {},
                            "comparison": "confirmed", "values": []}, before)
            new = ev.evaluate(_doc(element, "4h"), now)["verdicts"][0]
            assert (new.state, new.value, new.at_ms, new.reason) == (old.state, old.value, old.at_ms, old.reason)
            seen += 1
    assert seen > 1000


def test_on_4h_it_finds_every_recorded_plan_s_a_b_c():
    plans = {p["plan_id"]: p for p in json.loads(
        (Path(__file__).parent / "fixtures" / "momentum" / "abc_letters.json").read_text())}
    found = {}
    for coin, _before, now in _recorded():
        s, _at = ev.structure_on(ev._Facts(now, True), "4h")
        if isinstance(s, dict):
            found[pivot4h.identity(coin, s)] = s
    recorded = set(eq.EXPECTED["plans"]) & set(plans)
    assert len(recorded) == 24 and recorded <= set(found)
    for ident in recorded:
        s = found[ident]
        got = [(n, float(s[k]), s[k + "_at"] // 1000) for n, k in (("A", "origin"), ("B", "entry"), ("C", "low"))]
        assert got == [(m["name"], m["price"], m["time"]) for m in plans[ident]["abc"]]
