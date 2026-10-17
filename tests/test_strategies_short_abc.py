"""THE SHORT A′–B′–C′ CRITERION (Vincent, 2026-10-12): the mirror of Momentum Long's A–B–C, as the
study defines it (reviews 13-strategy-builder-step0/short-abc-v2/README.md), with a minimum leg of
1 × ATR 14 on 4h. The goldens are the study's examples derived by hand, on Hyperliquid's real 4h and
Daily candles closed by each decision (tests/fixtures/strategies/short_abc.json.gz, read 2026-10-12):
BTC on 7 Oct 00:00 UTC kept, AVAX on 8 Oct 04:00 UTC rejected at the plan. The minimum leg is proven
on synthetic candles built so that B′→C′ equals one ATR 14 exactly."""
from __future__ import annotations

import copy
import gzip
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.strategies import catalogue, composer, composition as cp, document as doc
from openinterests.research.strategies import evaluate as ev, momentum, registry, short_abc, store, words

FIXTURE = json.loads(gzip.open(Path(__file__).parent / "fixtures" / "strategies" / "short_abc.json.gz").read())
SHORT = {"element": "m.structure_abc_short", "comparison": "confirmed", "values": [], "params": {"window": "4h"}}
LONG = {"element": "m.structure_abc", "comparison": "confirmed", "values": [], "params": {"window": "4h"}}
SHORT_PLAN = {"direction": "short", "entry": {"kind": "structure"}, "stop": {"kind": "c"},
              "target": {"kind": "key_level"}, "validity": {"kind": "hours", "hours": "48"}}


def _k(row):
    return {"t": row[0], "o": D(row[1]), "h": D(row[2]), "l": D(row[3]), "c": D(row[4]), "v": D(row[5])}


def market(coin):
    x = FIXTURE[coin]
    return [_k(r) for r in x["4h"]], [_k(r) for r in x["1d"]], x["decision_ms"], x["sz_decimals"]


def reading(coin):
    four, daily, decision, _sz = market(coin)
    return ev.Reading(coin=coin, signal_candle_ms=decision - ev.H4, at_ms=decision, daily=daily, four_hours=four,
                      ctx={"day_notional": "1000000000", "mark": str(four[-1]["c"]), "funding": "0", "oi_now": "1"})


def composed(comp=SHORT_PLAN, criteria=(SHORT,)):
    d = {k: v for k, v in momentum.version(6).items() if k != "sha256"}
    d["selection"] = dict(d["selection"], criteria=[copy.deepcopy(c) for c in criteria])
    d["result"] = {"kind": "plan:composed", "template": {}, "composition": copy.deepcopy(comp)}
    return d


# -- the goldens -------------------------------------------------------------------------------------

def test_btc_on_7_october_is_kept_as_the_study_derived_it_by_hand():
    four, daily, decision, sz = market("BTC")
    st = short_abc.structure(four)
    assert (st["origin"], st["entry"], st["low"], st["close"]) == (D("86687"), D("85112"), D("86670"), D("85547"))
    assert st["side"] == "short" and st["confirmed_at"] <= decision and st["leg_atr"] >= 1
    p = short_abc.plan(st, daily, decision_ms=decision, sz=sz)
    assert p["step"] == 1 and p["stop"] == 86671 and p["zone_bottom"] == 84985 and p["bounded_by"] is None
    assert (D(p["target"]["price"]), p["target"]["kind"]) == (D("82551"), "previous week low")
    assert p["target"]["level_at"].startswith("2026-09-28")
    assert p["min_sell"] == 85298 and p["rr_at_min"] == D("2.0")


def test_btc_s_composed_plan_short_above_c_key_level():
    _four, daily, _decision, sz = market("BTC")
    d = composed()
    assert doc.validate(d) == []
    got = composer.plan(d, reading("BTC"), sz=sz, capital_usd="500", daily_full=daily)
    assert got["direction"] == "short" and got["entry_tf"] == "4h"
    assert (D(got["reference_price"]), D(got["worst_entry"]), D(got["initial_stop"])) == (85547, 85298, 86671)
    assert (D(got["target"]["price"]), got["target"]["kind"], got["rr"]) == (82551, "previous week low", "2.0")
    assert D(got["size_ref"]) == (D(500) * D("0.01") / 1373).quantize(D("0.00001"), rounding="ROUND_DOWN")
    assert got["valid_until_ms"] == FIXTURE["BTC"]["decision_ms"] + 48 * 3_600_000
    assert (got["structure"]["origin"], got["structure"]["entry"], got["structure"]["low"]) == (86687, 85112, 86670)
    assert "this composition is not the one in service" in got["status"]["reasons"]


def test_avax_on_8_october_is_rejected_at_the_plan():
    four, daily, decision, sz = market("AVAX")
    st = short_abc.structure(four)
    assert (st["origin"], st["entry"], st["low"], st["close"]) == (D("11.74"), D("10.934"), D("11.41"), D("10.983"))
    said = short_abc.plan(st, daily, decision_ms=decision, sz=sz)
    assert said == "no plan: the close 10.983 is under the minimum sell price 10.988 — less than 2 R to the Target"
    p = short_abc.plan(dict(st, close=D("10.988")), daily, decision_ms=decision, sz=sz)   # the same plan, at its limit
    assert (p["stop"], D(p["target"]["price"]), p["target"]["kind"], p["min_sell"]) == (
        D("11.411"), D("10.143"), "previous week low", D("10.988"))
    assert composer.plan(composed(), reading("AVAX"), sz=sz, capital_usd="500", daily_full=daily) == said


def test_the_criterion_passes_on_both_and_reads_its_letters():
    for coin, value in (("BTC", "A′ 86687.0 · B′ 85112.0 · C′ 86670.0"), ("AVAX", "A′ 11.74 · B′ 10.934 · C′ 11.41")):
        v = ev.judge(SHORT, reading(coin))
        assert (v.state, v.value, v.at_ms) == (ev.PASS, value, FIXTURE[coin]["decision_ms"])
    assert ev.evaluate(composed(), reading("BTC"))["selected"]


# -- the minimum leg ---------------------------------------------------------------------------------

def _candle(t, h="100.5", l="99.5"):
    return {"t": t * ev.H4, "o": D(100), "h": D(h), "l": D(l), "c": D(100), "v": D(1)}


def synthetic(wide: str) -> list:
    """55 closed 4h candles closing at 100 (true range 1): A′ 110 at 40, B′ 90 at 45, C′ 101 at 50 (B′→C′ = 11),
    and the last two of range `wide` — the last 14 true ranges sum to 22 + 2 × wide."""
    cs = [_candle(i) for i in range(55)]
    cs[40], cs[45], cs[50] = _candle(40, h="110"), _candle(45, l="90"), _candle(50, h="101")
    half = D(wide) / 2
    for i in (53, 54):
        cs[i] = _candle(i, h=str(100 + half), l=str(100 - half))
    return cs


def test_a_leg_of_one_atr_passes_and_under_one_is_refused_with_its_reason():
    at_one = short_abc.structure(synthetic("66"))                           # ATR 14 = (22 + 132) / 14 = 11
    assert short_abc.atr(synthetic("66")) == 11 and at_one["leg_atr"] == 1
    assert (at_one["origin"], at_one["entry"], at_one["low"]) == (110, 90, 101)
    assert short_abc.structure(synthetic("67")) == "B′→C′ leg 0.99 × ATR 14, under 1 × ATR 14"
    r = ev.Reading(coin="X", signal_candle_ms=54 * ev.H4, at_ms=55 * ev.H4, four_hours=synthetic("67"))
    assert ev.judge(SHORT, r) == ev.Verdict("m.structure_abc_short", ev.FAIL, None, 55 * ev.H4,
                                            "B′→C′ leg 0.99 × ATR 14, under 1 × ATR 14")


def test_the_structure_s_other_refusals_are_said_in_words():
    cs = synthetic("10")
    assert isinstance(short_abc.structure(cs), dict)
    broken = cs[:53] + [dict(cs[53], c=D("89"))] + cs[54:]                  # a 4h close under B′
    assert short_abc.structure(broken) == "B′ broken: a 4h close under it since its confirmation"
    above = cs[:53] + [dict(cs[53], c=D("102"))] + cs[54:]                  # a 4h close above C′
    assert short_abc.structure(above) == "C′ broken: a 4h close above it since its confirmation"
    higher = cs[:50] + [_candle(50, h="111")] + cs[51:]                     # C′ above A′
    assert short_abc.structure(higher) == "C′ not under A′: no lower high"
    assert short_abc.structure(cs[:52]) == "no pivot high after B′ yet"     # C′ not confirmed yet
    short = ev.Reading(coin="X", signal_candle_ms=30 * ev.H4, at_ms=31 * ev.H4, four_hours=cs[:31])
    assert ev.judge(SHORT, short).state == ev.UNDECIDABLE                   # unknown is never a fail


# -- the catalogue, the words, the direction ---------------------------------------------------------

def test_the_catalogue_lists_it_short_beside_the_long_and_no_longer_as_pending():
    p = catalogue.payload()
    structure = next(f for f in p["families"] if f["name"] == "Structure")["metrics"]
    assert [m["id"] for m in structure] == ["m.structure_abc", "m.structure_abc_short"]
    m = structure[1]
    assert m["label"] == "Pullback in a downtrend (A′–B′–C′)"
    #: on any unit for a version on its units' closes (timeframe mandate §6); for a version before, 4h alone
    assert [(w["window"], w["status"]) for w in m["windows"]] == [
        ("1h", registry.SIGNAL), ("4h", registry.COMPUTED), ("1D", registry.SIGNAL)]
    assert "Pullback A-B-C · Short" not in {u["name"] for u in p["unavailable"]}
    assert words.criterion(SHORT) == ("Pullback in a downtrend (A′–B′–C′)", "4h", "B′→C′ ≥ 1 × ATR 14")


def test_its_side_is_short_a_long_plan_with_it_is_refused():
    long_plan = dict(SHORT_PLAN, direction="long", entry={"kind": "signal_candle", "timeframe": "4h", "max_over": "0.01"},
                     stop={"kind": "signal_extreme"})
    assert store.contradiction(composed(long_plan)) == "Pullback in a downtrend (A′–B′–C′) is Short, the plan Long"
    assert store.contradiction(composed()) is None
    assert store.contradiction(composed(SHORT_PLAN, (SHORT, LONG))) == "Pullback in an uptrend (A–B–C) is Long, the plan Short"


def test_the_structure_entry_reads_the_side_s_own_criterion():
    assert doc.validate(composed()) == []
    assert "$.result.composition.entry: the structure entry of a short needs the 4h A′–B′–C′ criterion" in \
        doc.validate(composed(SHORT_PLAN, (LONG,)))
    long_plan = dict(SHORT_PLAN, direction="long")
    assert "$.result.composition.entry: the structure entry needs the 4h structure criterion" in \
        doc.validate(composed(long_plan, (SHORT,)))
    assert cp.check(long_plan, has_structure=True) == []                 # the long's own check, unchanged


def test_its_sentence_says_a_short_above_c():
    assert words.summary(composed())[2]["text"] == ("Short · a limit sell at Confirm, at least the minimum sell price · "
                                                    "stop one step above C′ · Target the nearest credible level")


def test_save_and_activation_refuse_a_long_plan_with_it(tmp_path):
    from openinterests.research.strategies import editor as edmod
    store.seed(tmp_path)
    rules = json.loads(json.dumps(edmod.NEW_RULES))
    rules["selection"]["criteria"] = [SHORT]
    store.create(tmp_path, ident="tst", name="Tst", rules=rules, now="2026-10-12T08:00:00.000Z")
    with pytest.raises(store.StoreRefusal, match="Pullback in a downtrend .* is Short, the plan Long"):
        store.save(tmp_path, "tst", now="2026-10-12T08:00:00.000Z")
    rules["result"]["composition"]["direction"] = "short"
    store.edit(tmp_path, "tst", rules=rules, now="2026-10-12T08:00:00.000Z")
    v = store.save(tmp_path, "tst", now="2026-10-12T08:00:00.000Z")
    long_ = dict(v, result=dict(v["result"], composition=dict(v["result"]["composition"], direction="long")))
    (tmp_path / "strategies" / "tst" / "v1.json").write_text(json.dumps(long_))  # a version written before the rule
    with pytest.raises(store.StoreRefusal, match="is Short, the plan Long"):
        store.activate(tmp_path, "tst", now="2026-10-12T08:00:00.000Z")
