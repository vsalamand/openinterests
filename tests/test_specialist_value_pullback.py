"""The first family: its measurements, its setup, its plan, each silence.

The scene is a synthetic day built so that every condition is known by
construction: yesterday's value is [99 000, 101 000] (half the day at a
typical price of 99 000, half at 101 000, equal volumes); today climbs above
it candle after candle, then the setup candle pulls back to the day's
average with a negligible volume and closes back above it. Its mirror
around 200 000 is the same day seen from the short side: every level must
mirror exactly.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.specialists import families
from openinterests.specialists import value_pullback as VP
from openinterests.specialists.family import FIXED, RECOMPUTED, validate

H = 3600
JOUR = 1_790_035_200          # 2026-09-22T00:00:00Z, a UTC midnight
assert JOUR % 86400 == 0
DEFAUTS = {p.name: p.default for p in VP.PARAMS}


def _bougie(o, h, l, c):
    return tuple(D(str(x)) for x in (o, h, l, c))


def scene(pullback_low="102200", setup_close="102900", setup_high="103000"):
    """Yesterday, then five accepted candles, then the setup candle closing
    at 05:00 + 1 h: the decision instant is JOUR + 6 h."""
    bougies, volumes = {}, {}
    for k in range(24):
        c = 99000 if k < 12 else 101000
        t = JOUR - 86400 + k * H
        bougies[t] = _bougie(c, c + 500, c - 500, c)
        volumes[t] = D(10)
    for k in range(5):
        c = 102000 + 300 * k
        t = JOUR + k * H
        #: typical = close − 66.67: every close sits above its running VWAP,
        #: so the closes never cross it — the choppiness count is zero.
        bougies[t] = _bougie(c, c + 100, c - 300, c)
        volumes[t] = D(10)
    t = JOUR + 5 * H
    bougies[t] = _bougie("103000", setup_high, pullback_low, setup_close)
    volumes[t] = D("0.01")
    return bougies, volumes


DECISION = JOUR + 6 * H


def miroir(bougies, volumes, k=200000):
    return ({t: (k - o, k - l, k - h, k - c) for t, (o, h, l, c) in bougies.items()},
            dict(volumes))


def test_the_session_vwap_and_its_band_derived_by_hand():
    """Typicals 10, 20, 30 with volumes 1, 1, 2: VWAP 22.5, variance
    (156.25 + 6.25 + 2 × 56.25) / 4 = 68.75."""
    b = {0: _bougie(10, 10, 10, 10), H: _bougie(20, 20, 20, 20),
         2 * H: _bougie(30, 30, 30, 30)}
    v = {0: D(1), H: D(1), 2 * H: D(2)}
    vwap, bande = VP.session_vwap(b, v, 0, 3 * H)
    assert vwap == D("22.5")
    assert bande == D("68.75").sqrt()
    assert VP.session_vwap(b, v, 0, 2 * H) == (D(15), D(5))
    del v[H]
    assert VP.session_vwap(b, v, 0, 3 * H) is None


def test_yesterdays_value_and_a_long_setup_with_its_plan_in_levels():
    bougies, volumes = scene()
    verdict = VP.evaluate(bougies, volumes, DECISION, DEFAUTS)
    assert verdict["status"] == "setup" and verdict["side"] == VP.LONG
    f, plan = verdict["facts"], verdict["plan"]
    assert D(f["value_low"]) == D(99000) and D(f["value_high"]) == D(101000)
    assert f["accepted_candles"] == 6 and f["accepted_since"] == JOUR
    stop, close = D(plan["stop"]), D(plan["close_ref"])
    assert close == D(102900)
    assert D(plan["target"]) == close + 2 * (close - stop)
    assert D(plan["rule_exit_level"]) == D(101000)
    assert plan["time_stop_ts"] == DECISION + 24 * H
    assert plan["expires"] == DECISION + 15 * 60
    #: the zone: from the day's average up to the price paying 1.5 R
    assert D(plan["zone_low"]) == D(f["vwap"])
    haut = D(plan["zone_high"])
    assert ((D(plan["target"]) - haut) / (haut - stop)).quantize(D("0.0001")) == D("1.5")
    assert VP.in_zone(plan, close)
    #: the stop sits 0.1 ATR below the pullback low
    assert stop == (D(102200) - D("0.1") * VP.atr(bougies, DECISION)).quantize(D("0.00000001"))


def test_the_short_side_is_the_exact_mirror_of_the_long_side():
    bougies, volumes = scene()
    long_ = VP.evaluate(bougies, volumes, DECISION, DEFAUTS)
    short = VP.evaluate(*miroir(bougies, volumes), DECISION, DEFAUTS)
    assert short["status"] == "setup" and short["side"] == VP.SHORT
    k = D(200000)
    for champ in ("close_ref", "stop", "target", "rule_exit_level"):
        assert D(short["plan"][champ]) == k - D(long_["plan"][champ]), champ
    assert D(short["plan"]["zone_high"]) == k - D(long_["plan"]["zone_low"])
    assert D(short["plan"]["zone_low"]) == k - D(long_["plan"]["zone_high"])
    assert short["facts"]["accepted_candles"] == long_["facts"]["accepted_candles"]


@pytest.mark.parametrize("prix, raison", [
    ("102900", None),
    ("102000", "price below the day's average"),
    ("104000", "price left the entry zone"),
])
def test_the_entry_zone_names_why_a_price_left_it(prix, raison):
    plan = VP.evaluate(*scene(), DECISION, DEFAUTS)["plan"]
    assert VP.zone_exit_reason(plan, prix) == raison


def _silence(bougies, volumes, decision=DECISION, **reglages):
    return VP.evaluate(bougies, volumes, decision, {**DEFAUTS, **reglages})["why"]


def test_each_silence_is_named():
    assert _silence(*scene(), decision=JOUR + 3 * H) == VP.QUIET
    assert _silence(*scene(setup_close="100500")) == VP.INSIDE
    assert _silence(*scene(), accept_bars="7") == VP.ACCEPTANCE
    assert _silence(*scene(pullback_low="102800")) == VP.NO_TOUCH
    assert _silence(*scene(pullback_low="102000")) == VP.TOO_DEEP
    assert _silence(*scene(), stop_min_pct="1.5") == VP.STOP_RANGE
    bougies, volumes = scene()
    del bougies[JOUR - 86400 + 7 * H]
    assert _silence(bougies, volumes) == VP.MISSING


def test_a_close_that_crosses_the_days_average_counts_as_choppiness():
    bougies, volumes = scene()
    o, h, l, c = bougies[JOUR + 2 * H]
    bougies[JOUR + 2 * H] = (o, h, D(101500), D(101600))
    assert _silence(bougies, volumes, max_crosses="1") == VP.CHOPPY


def test_refused_parameters_give_no_verdict():
    with pytest.raises(ValueError, match="min_rr must be below target_r"):
        VP.evaluate(*scene(), DECISION, {**DEFAUTS, "min_rr": "2", "target_r": "2"})
    with pytest.raises(ValueError, match="outside"):
        VP.evaluate(*scene(), DECISION, {**DEFAUTS, "accept_bars": "40"})
    _lus, refus = validate(VP.PARAMS, {**DEFAUTS, "surprise": "1"})
    assert refus == ["surprise: not a parameter of this family"]
    with pytest.raises(ValueError, match="not a full hour"):
        VP.evaluate(*scene(), DECISION + 60, DEFAUTS)


def test_the_card_states_observed_facts_and_labels_the_reading():
    verdict = VP.evaluate(*scene(), DECISION, DEFAUTS)
    lignes = VP.describe(verdict["facts"], VP.LONG, price=lambda x: str(int(D(x))),
                         clock=lambda ts: f"t{ts - JOUR}")
    assert lignes[0] == "Yesterday's value: 99000 – 101000"
    assert lignes[1] == "Above it since t0 · 6 candles"
    assert lignes[2].startswith("Day's average: ") and "close 102900" in lignes[2]
    assert VP.reading(VP.LONG).startswith("Reading (not a fact):")


def test_only_a_family_with_fixed_exits_can_be_activated():
    assert families.activation_refusal(VP) is None
    assert set(VP.EXITS.values()) == {FIXED}

    class Suiveuse:
        FAMILY, EXITS = "trailing", {"stop": RECOMPUTED, "target": FIXED}
    assert "recomputed" in families.activation_refusal(Suiveuse)
    assert families.get("value-pullback") is VP
    with pytest.raises(KeyError):
        families.get("nothing")
