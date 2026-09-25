"""Range Reclaim, derived by hand on a synthetic week.

Yesterday's range is [99 000, 102 000]; every other 1h candle trades
99 500 – 100 500 around 100 000. The setup 4h candle (04:00 → 08:00 UTC)
dips to 98 500 and closes back at 99 500: a first sweep of the low,
reclaimed. Its mirror around 200 000 is the short at yesterday's high.
"""
from __future__ import annotations

from decimal import Decimal as D

import pytest

from openinterests.research.paper import derive as dv
from openinterests.research.paper import engine
from openinterests.research.paper.model import agent_identity
from openinterests.specialists import range_reclaim as RR
from openinterests.specialists.family import exit_text

H = 3600
JOUR = 1_790_035_200                 # a UTC midnight
DECISION = JOUR + 8 * H              # the 4h candle 04:00 → 08:00 closes
DEFAUTS = {p.name: p.default for p in RR.PARAMS}


def _b(o, h, l, c):
    return tuple(D(str(x)) for x in (o, h, l, c))


def scene(setup=None, today=None, yesterday_low=99000, yesterday_high=102000):
    bougies, volumes = {}, {}
    for t in range(JOUR - 3 * 86400, JOUR + 4 * H, H):
        bougies[t] = _b(100000, 100500, 99500, 100000)
    bougies[JOUR - 86400 + 5 * H] = _b(100000, 100500, yesterday_low, 100000)
    bougies[JOUR - 86400 + 15 * H] = _b(100000, yesterday_high, 99500, 100000)
    for k, bougie in enumerate(setup or [(100000, 100200, 98500, 99200), (99200, 99400, 99100, 99300),
                                         (99300, 99500, 99200, 99400), (99400, 99600, 99300, 99500)]):
        bougies[JOUR + (4 + k) * H] = _b(*bougie)
    for t, bougie in (today or {}).items():
        bougies[t] = _b(*bougie)
    for t in bougies:
        volumes[t] = D(10)
    return bougies, volumes


def miroir(bougies, volumes, k=200000):
    return {t: (k - o, k - l, k - h, k - c) for t, (o, h, l, c) in bougies.items()}, dict(volumes)


def test_a_reclaimed_sweep_of_yesterdays_low_and_its_plan():
    b, v = scene()
    r = RR.evaluate(b, v, DECISION, DEFAUTS)
    assert r["status"] == "setup" and r["side"] == RR.LONG
    p, atr = r["plan"], RR.atr4(b, v, DECISION)
    entree = (D(99500) * D("1.0004")).quantize(D("0.01"))
    stop = D(98500) - D("0.1") * atr
    assert D(p["close_ref"]) == 99500 and D(r["facts"]["estimated_entry"]) == entree
    assert D(p["stop"]) == stop.quantize(D("0.00000001"))
    assert D(p["target"]) == 102000 and D(p["rule_exit_level"]) == 99000
    assert p["time_stop_ts"] == DECISION + 48 * H and p["expires"] == DECISION + 15 * 60
    assert D(r["facts"]["ratio"]) == ((102000 - entree) / (entree - stop)).quantize(D("0.01"))
    assert D(p["zone_low"]) == 99000
    haut = D(p["zone_high"]) * D("1.0004")
    assert ((102000 - haut) / (haut - stop)).quantize(D("0.0001")) == D("1.5")


def test_the_short_is_the_exact_mirror():
    b, v = scene()
    long_, short = RR.evaluate(b, v, DECISION, DEFAUTS), RR.evaluate(*miroir(b, v), DECISION, DEFAUTS)
    assert short["status"] == "setup" and short["side"] == RR.SHORT
    for champ in ("close_ref", "stop", "target", "rule_exit_level"):
        assert D(short["plan"][champ]) == 200000 - D(long_["plan"][champ]), champ
    assert short["facts"]["ratio"] == long_["facts"]["ratio"]


def _pourquoi(**kw):
    reglages = kw.pop("reglages", {})
    b, v = scene(**kw)
    return RR.evaluate(b, v, DECISION, {**DEFAUTS, **reglages})["why"]


def test_each_silence_is_named():
    assert _pourquoi(setup=[(100000, 100200, 99100, 99500)] * 4) == RR.NO_SWEEP
    assert _pourquoi(setup=[(100000, 102500, 98500, 99500)] + [(99500, 99600, 99400, 99500)] * 3) == RR.BOTH
    assert _pourquoi(setup=[(100000, 100200, 98500, 98900)] * 4) == RR.BREAKOUT
    assert _pourquoi(today={JOUR + 2 * H: (100000, 100100, 98950, 98950)}) == RR.ALREADY_BEYOND
    assert _pourquoi(today={JOUR + 2 * H: (100000, 100100, 98900, 99500)}) == RR.NOT_FIRST
    assert _pourquoi(reglages={"max_depth_atr": "0.1"}) == RR.TOO_DEEP
    assert _pourquoi(reglages={"stop_min_pct": "3"}) == RR.STOP_RANGE
    assert _pourquoi(reglages={"min_ratio": "3"}) == RR.RATIO
    b, v = scene()
    del b[JOUR - 86400 + 7 * H]
    assert RR.evaluate(b, v, DECISION, DEFAUTS)["why"] == RR.MISSING


def test_an_hourly_close_beyond_the_level_inside_the_setup_candle_is_part_of_the_sweep():
    """The mandate's scenario (18 Jun 2026) has such a close: it is a setup."""
    b, v = scene(setup=[(100000, 100200, 98500, 98800), (98800, 99400, 98700, 99300),
                        (99300, 99500, 99200, 99400), (99400, 99600, 99300, 99500)])
    assert RR.evaluate(b, v, DECISION, DEFAUTS)["status"] == "setup"


def test_it_decides_only_at_4_hour_boundaries():
    b, v = scene()
    with pytest.raises(ValueError, match="4-hour boundary"):
        RR.evaluate(b, v, DECISION + H, DEFAUTS)
    st = dv.State()
    st.driver = {**agent_identity({"kind": "agent", "strategy": "rr", "version": 1,
                                   "display": "RR", "family": RR.FAMILY,
                                   "family_version": RR.VERSION, "universe": ["BTC"],
                                   "params": DEFAUTS, "version_sha": "x",
                                   "status": "active"})}
    st.candles, st.volumes = b, v
    for t in (DECISION + H, DECISION):
        dv.apply(st, {"event": "tick", "t": t, "at": t + 60})
    assert [x["status"] for x in st.ticks] == ["no decision hour", "ok"]
    assert len(st.signals) == 1 and st.signals[0]["t_signal"] == DECISION


@pytest.mark.parametrize("sens", [RR.LONG, RR.SHORT])
def test_the_rule_exit_fires_on_an_hourly_close_back_beyond_the_level(sens):
    b, v = scene()
    if sens == RR.SHORT:
        b, v = miroir(b, v)
    plan = RR.evaluate(b, v, DECISION, DEFAUTS)["plan"]
    k = 200000 if sens == RR.SHORT else 0
    s = (lambda x: k - x) if sens == RR.SHORT else (lambda x: x)
    #: 08:00 stays inside; 09:00 closes beyond yesterday's low (high)
    b[DECISION] = (D(s(99500)), D(max(s(99700), s(99400))), D(min(s(99700), s(99400))), D(s(99600)))
    b[DECISION + H] = (D(s(99600)), D(max(s(99650), s(98950))), D(min(s(99650), s(98950))), D(s(98950)))
    b[DECISION + 2 * H] = (D(s(98950)), D(max(s(99000), s(98900))), D(min(s(99000), s(98900))), D(s(98950)))
    frais = [{"rate": "0.00045", "address": "d", "t_read": JOUR, "source": "declared"}]
    sim = engine.simulate(side=sens, start_ts=DECISION, start_price=plan["close_ref"],
                          candles=b, opens={}, exit_decision_ts=None, funding={},
                          fees=frais, horizon_ts=DECISION + 3 * H, plan=plan)
    assert (sim["exit_kind"], sim["exit_ts"]) == ("exit rule", DECISION + 2 * H)
    attendu = "Back below yesterday's low" if sens == RR.LONG else "Back above yesterday's high"
    assert exit_text(RR, "exit rule", sens) == attendu


def test_why_now_states_the_fact_the_thesis_and_the_invalidation():
    b, v = scene()
    r = RR.evaluate(b, v, DECISION, DEFAUTS)
    fait, these, invalidation = RR.describe(r["facts"], RR.LONG, price=lambda x: str(int(D(x))),
                                            clock=str)
    assert "below yesterday's low (99000)" in fait and "closed back above it at 99500" in fait
    assert these.endswith("yesterday's high, 102000.")
    assert invalidation == "Invalidated after entry by an hourly close back below 99000."
    assert not any("specialist" in x.lower() for x in (fait, these, invalidation))
    assert RR.reading(RR.LONG) == ""
    assert any("yesterday's high" in x for x in RR.rule_text(DEFAUTS))
