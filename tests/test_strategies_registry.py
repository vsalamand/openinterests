"""WHAT THE PRODUCT COMPUTES (Strategy Builder v2 mandate §2.4, §3, §7.1–7.3): a builder
criterion marked computed judges exactly as the engine element whose definition it has,
on the 32 recorded rules-v3 detections; one not computed gives no verdict and its
instrument is never selected; the A–B–C structure off 4h is a signal to define; what has
no data is shown, never offered; the engine's documents keep their fingerprints."""
from __future__ import annotations

import itertools

from openinterests.research.strategies import document as doc
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import momentum, registry, words
from tests.test_strategies_equivalence import EXPECTED, INPUTS, _readings

#: Two detections in ten, every liquid instrument of each — a few hundred readings.
READINGS = [r for di, de in itertools.islice(zip(INPUTS["detections"], EXPECTED["detections"]), 0, None, 5)
            for _, r in _readings(di, de)]


#: Written by hand from the engine's definitions — never read from the registry under test.
ENGINE = {("m.rsi", "1D"): ("daily.rsi", {"n": "14"}), ("m.adx", "1D"): ("daily.adx", {"n": "14"}),
          ("m.close_vs_ema", "1D"): ("daily.close_vs_ema", {"n": "200"}),
          ("m.breakout_high", "1D"): ("daily.close_above_20d_high", {}), ("m.body", "1D"): ("daily.body", {}),
          ("m.upper_wick", "1D"): ("daily.upper_wick", {}), ("m.structure_abc", "4h"): ("4h.structure_abc", {}),
          ("m.relative_strength", "7d"): ("daily.relative_strength_7d", {"vs": "BTC or ETH"}),
          ("m.funding", "now"): ("ctx.funding", {}), ("m.oi_change", "24h"): ("ctx.oi_vs_24h", {}),
          ("m.oi_change", "72h"): ("ctx.oi_vs_72h", {}),
          ("level.condition", "4H"): ("level.key", {"timeframe": "Quarterly", "element": "prev_low"})}
#: The builder's params for the hand-written ones above (EMA 200, the previous quarter's low).
MINE = {("m.close_vs_ema", "1D"): {"n": "200"}, ("level.condition", "4H"): {"level": "prev_low", "period": "Quarterly"}}


def _values(e, cmp):
    n = doc.ARITY.get(cmp, 0)
    d = list(words.DEFAULTS[e][1])
    return [] if n == 0 else ["1"] if cmp == "within_pct" else (d + ["0.5"])[:1] if n == 1 else (d if len(d) == 2 else ["40", "60"])


def _criterion(e, w, cmp):
    params = dict(words.DEFAULTS[e][2], **MINE.get((e, w), {}))
    params[registry.WINDOW.get(e, "window")] = w
    return {"element": e, "comparison": cmp, "values": _values(e, cmp), "params": params}


def test_every_computed_builder_criterion_judges_as_its_engine_element():
    assert len(READINGS) > 100
    checked = 0
    assert set(ENGINE) == set(registry.ALIASES)
    #: a comparison the engine element does not have is the builder's own judge (lot 11: underperforms)
    own = {(e, cmp) for (e, w), (engine, _p) in ENGINE.items() for cmp in doc.CATALOGUE[e][2]
           if cmp not in doc.CATALOGUE[engine][2]}
    #: and the sweeps of a key level, the swing failure's block (`sweep`, 2026-10-12)
    assert own == {("m.relative_strength", "underperforms"), ("level.condition", "swept_above"),
                   ("level.condition", "swept_below")}
    for (e, w), (engine, params) in ENGINE.items():
        for cmp in (x for x in doc.CATALOGUE[e][2] if (e, x) not in own):
            mine = _criterion(e, w, cmp)
            theirs = {"element": engine, "comparison": cmp, "values": mine["values"], "params": params}
            assert not doc.validate({**momentum.version(4), "result": {"kind": "watch", "template": {}}, "selection": {
                "universe": momentum.version(4)["selection"]["universe"], "criteria": [mine, theirs]}}), (e, w, cmp)
            for r in READINGS:
                a, b = ev.judge(mine, r), ev.judge(theirs, r)
                assert (a.state, a.value, a.at_ms, a.reason) == (b.state, b.value, b.at_ms, b.reason), (e, w, cmp, r.coin)
                checked += 1
    assert checked > 5000


def test_the_changes_and_the_volume_read_the_engine_s_own_values():
    for r in READINGS[:60]:
        for w, engine in (("24h", "4h.change_24h"), ("7d", "4h.change_7d")):
            mine = ev.judge(_criterion("m.change", w, "at_most"), r)
            theirs = ev.judge({"element": engine, "comparison": "at_most", "values": ["0.30"], "params": {}}, r)
            assert (mine.state, mine.value, mine.at_ms) == (theirs.state, theirs.value, theirs.at_ms)
        uni = ev.evaluate({**momentum.version(4)}, r)["universe"]
        vol = ev.judge({"element": "m.volume", "comparison": "above", "values": ["5000000"], "params": {"window": "24h"}}, r)
        assert (vol.state, vol.value) == (uni.state, uni.value)
        low = ev.judge({"element": "m.volume", "comparison": "below", "values": ["5000000"], "params": {"window": "24h"}}, r)
        assert low.state == ("fail" if uni.state == "pass" else uni.state) and low.reason in (None, "24 h volume out of band")


def test_a_criterion_not_computed_gives_no_verdict_and_never_selects(monkeypatch):
    #: a pair taken out of the computed ones, as before its computation was delivered
    monkeypatch.setattr(registry, "DIRECT", registry.DIRECT - {("m.oi_change", "1h")})
    r = READINGS[0]
    oi1h = _criterion("m.oi_change", "1h", "rising")
    abc1d = _criterion("m.structure_abc", "1D", "confirmed")
    assert ev.judge(oi1h, r) == ev.Verdict("m.oi_change", ev.NOT_COMPUTED, None, None, "not computed yet")
    assert ev.judge(abc1d, r).reason == "a signal to define"
    d = {**momentum.version(4), "selection": {"universe": {"markets": "all", "notional_24h_floor": "0"}, "criteria": [oi1h]}}
    out = ev.evaluate(d, r)
    assert not out["selected"] and out["first"].state == ev.NOT_COMPUTED


def test_the_registry_covers_the_catalogue_and_offers_nothing_unavailable():
    for e, (_g, _w, _c, params) in doc.CATALOGUE.items():
        if not registry.generic(e):
            continue
        for w in params[registry.WINDOW.get(e, "window")]:
            st = registry.status(_criterion(e, w, doc.CATALOGUE[e][2][0]))
            assert st in (registry.COMPUTED, registry.CONFIGURABLE, registry.SIGNAL)
            assert (st == registry.SIGNAL) == (e in ("m.structure_abc", "m.structure_abc_short") and w != "4h")
            #: on its units' closes, the A–B–C and the A′–B′–C′ on 1h, 4h and Daily (timeframe mandate §6)
            if e in ("m.structure_abc", "m.structure_abc_short"):
                assert (registry.status(_criterion(e, w, "confirmed"), last=True) == registry.COMPUTED) == (
                    w in registry.STRUCTURE_UNITS)
    for (e, w) in list(registry.ALIASES) + list(registry.DIRECT):
        assert w in doc.CATALOGUE[e][3][registry.WINDOW.get(e, "window")], (e, w)
    assert set(registry.UNAVAILABLE["m.oi_change"]).isdisjoint(doc.CATALOGUE["m.oi_change"][3]["window"])
    assert not any(k in doc.CATALOGUE for k in ("market_cap", "long_short", "liquidations"))
    #: the Short A′–B′–C′ left the pending signals on 2026-10-12 (Vincent): it is a criterion
    assert {v[0] for w in registry.UNAVAILABLE.values() for v in w.values()} == {"history", "brick", "source"}


def test_the_builder_criteria_read_in_the_product_s_words():
    assert words.criterion(_criterion("m.rsi", "4h", "between")) == ("RSI 14", "4h", "55 to 75")
    assert words.criterion(_criterion("level.condition", "4H", "closes_above")) == ("Level", "4H close", "above Quarterly · Previous Low")
    assert words.criterion(_criterion("m.oi_change", "1h", "rising")) == ("Open interest", "1h", "higher than 1h before")
    assert words.criterion(_criterion("m.relative_strength", "4h", "outperforms"))[2] == "4h change beats BTC or ETH"
    assert set(words.HELP) >= {e for e in doc.CATALOGUE if registry.generic(e)} <= set(words.DEFAULTS)


def test_a_plan_accepts_the_builder_s_4h_structure_and_nothing_else_off_4h():
    v4 = momentum.version(4)
    crit = [c for c in v4["selection"]["criteria"] if c["element"] != "4h.structure_abc"]
    for w, ok in (("4h", True), ("1D", False)):
        d = {**v4, "selection": dict(v4["selection"], criteria=crit + [_criterion("m.structure_abc", w, "confirmed")])}
        assert (not doc.validate(d)) is ok, w


def test_the_engine_s_documents_keep_their_fingerprints():
    assert {n: doc.fingerprint(momentum.version(n))[:12] for n in (1, 2, 3, 4)} == {
        1: "93d95990edff", 2: "054e3ecac83d", 3: "cc25bb3c1cce", 4: "55fc55ebb718"}


def test_swing_failure_is_a_strategy_never_listed_among_the_criteria():
    """Vincent, 2026-10-09: « Swing failure n'est pas un critère, c'est une stratégie »."""
    from openinterests.research.strategies import catalogue
    assert not [u for u in catalogue.payload()["unavailable"] if "swing" in u["name"].lower()]
    assert "swing_failure" not in doc.CATALOGUE and "swing_failure" not in registry.UNAVAILABLE
