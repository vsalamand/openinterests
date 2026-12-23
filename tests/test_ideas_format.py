"""TRADE IDEAS, LOT A (`docs/machine/IDEAS-MANDATE.md` §2, §3, §8): the standard readings in one table, read by Markets'
columns and by a strategy's condition; Data's readings and measures as conditions; the simple strategy's four parts;
the three starting strategies."""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.app import columns
from openinterests.market import readings
from openinterests.ideas.strategies import catalogue, configuration as cf, document as doc
from openinterests.ideas.strategies import evaluate as ev
from openinterests.ideas.strategies import starting, store

NOW = "2026-11-12T12:00:00.000Z"


def _sign(m, op):
    return {"metric": m, "op": op, "v": ["0"]}


FLOOR = {"metric": "volume_spot", "op": "at_least", "v": ["1M"]}
#: MARKETS' ANSWER COLUMNS, written out (lot 2, fourth review: the same synthesis as Data's): Data's words their names,
#: each question's own thresholds their conditions
def _rc(n, m, o, where):
    return {"metric": m, "order": o, "where": where, "name": n, "reading": n}


def _c(m, op, v):
    return {"metric": m, "op": op, "v": [v]}


FROZEN = {
    "pxoi": [_rc(n, "oi_change", o, [_c("oi_change", op, v), _sign("price_change", p)])
             for n, o, op, v, p in (("OI rising as price rises", "highest", "at_least", "2", "above"),
                                    ("OI rising as price falls", "highest", "at_least", "2", "below"),
                                    ("OI falling as price rises", "lowest", "at_most", "-2", "above"),
                                    ("OI falling as price falls", "lowest", "at_most", "-2", "below"))],
    "flows": [{"metric": "spot_cvd_pct", "order": "highest", "where": [FLOOR]}, {"metric": "cvd_perps", "order": "highest"},
              _rc("Spot buying, perps selling", "spot_cvd_pct", "highest",
                  [_c("spot_cvd_pct", "at_least", "2"), _c("cvd_perps_pct", "at_most", "-2"), FLOOR]),
              _rc("Spot selling, perps buying", "spot_cvd_pct", "lowest",
                  [_c("spot_cvd_pct", "at_most", "-2"), _c("cvd_perps_pct", "at_least", "2"), FLOOR])],
}


def test_markets_reading_columns_are_unchanged_by_the_shared_table():
    #: EVERY ANSWER'S COLUMN AS WRITTEN OUT — the editor's « Readings » (M2: Explore and Price × open interest retired)
    for cols in FROZEN.values():
        for c in cols:
            if c.get("reading"):
                assert columns._rc(c["reading"]) == c
    #: POSITIONING OPENS ON THE TWO WHERE OPEN INTEREST RISES (M2)
    assert [dict(c) for c in columns._PROPOSED["positioning"][:2]] == FROZEN["pxoi"][:2]


def _row(**k):
    return {m: {"24h": D(str(v))} for m, v in k.items()}


@pytest.mark.parametrize("name,row,want", [
    ("Short build-up", _row(price_change=-2, oi_change=3), "in"),
    ("Short build-up", _row(price_change=-2, oi_change=-1), "failed"),
    ("Short build-up", _row(price_change=-2), "unknown"),               # open interest not read: never a pass
    ("Short build-up", _row(price_change=0, oi_change=3), "failed"),   # strict: a flat price is no fall
    ("Spot bid", _row(spot_cvd_pct=3.9, cvd_perps=-8.8e6, volume_spot=27.1e6), "in"),
    ("Spot bid", _row(spot_cvd_pct=3.9, cvd_perps=-8.8e6, volume_spot=0.9e6), "failed"),   # under the $1M floor
    ("Volume spike", _row(volume_x=2), "in"),
    ("Volume spike", _row(volume_x=1.99), "failed"),
])
def test_a_reading_is_judged_by_its_column_s_own_conditions(name, row, want):
    assert readings.judge(row, name, "24h") == want


def test_every_reading_is_read_at_its_period_only():
    row = {"price_change": {"7d": D(-5), "24h": D(1)}, "oi_change": {"7d": D(2), "24h": D(2)}}
    assert readings.judge(row, "Short build-up", "7d") == "in"
    assert readings.judge(row, "Short build-up", "24h") == "failed"


def _reading(markets, c):
    return ev.judge(c, ev.Reading(coin="X", signal_candle_ms=0, at_ms=1, markets=markets))


def test_data_conditions_pass_fail_and_never_pass_unread():
    reading = starting.STARTING[1][2]["selection"]["criteria"][0]          # Short build-up · 24h
    assert _reading(_row(price_change=-2, oi_change=3), reading).state == ev.PASS
    assert _reading(_row(price_change=2, oi_change=3), reading).state == ev.FAIL
    assert _reading(_row(price_change=-2), reading).state == ev.UNDECIDABLE
    assert _reading(None, reading).state == ev.UNDECIDABLE
    setup = starting.STARTING[1][2]["selection"]["criteria"][1]            # Price % · 7d < 0
    assert _reading({"price_change": {"7d": D("-0.4")}}, setup).state == ev.PASS
    assert _reading({"price_change": {"7d": D("0")}}, setup).state == ev.FAIL
    assert _reading({"price_change": {"24h": D("-3")}}, setup).state == ev.UNDECIDABLE   # another period is not this one


def _full(ident, name, rules):
    return dict(copy.deepcopy(rules), schema=doc.SCHEMA, id=ident, name=name, version=1, from_version=None,
                created_at=NOW, rules_text="")


def test_the_three_starting_strategies_are_simple_and_conform():
    assert [n for _, n, _ in starting.STARTING] == ["Spot bid · Breakout", "Short build-up · Breakdown",
                                                    "Volume spike · Breakout"]
    for ident, name, rules in starting.STARTING:
        d = _full(ident, name, rules)
        assert doc.validate(d, editable=True) == []
        assert "risk" not in d and cf.is_simple(d["result"]["composition"])
        assert cf.incomplete(d) is None
        assert cf.read(d)["invalidates"] is False                          # an idea ends at its stop, never earlier


def test_the_starting_strategies_are_installed_once_and_never_written_back(tmp_path):
    assert starting.install(tmp_path, now=NOW) == [i for i, _, _ in starting.STARTING]
    for ident, name, rules in starting.STARTING:
        v = store.versions(tmp_path, ident)
        assert [x["version"] for x in v] == [1] and v[0]["sha256"] == doc.fingerprint(_full(ident, name, rules))
    store.rename(tmp_path, "spot-bid-breakout", "Mine")
    assert starting.install(tmp_path, now=NOW) == []
    assert store.name(tmp_path, "spot-bid-breakout") == "Mine"


def _simple(**comp):
    d = _full(*starting.STARTING[0])
    d["result"]["composition"].update(comp)
    return d


@pytest.mark.parametrize("change,why", [
    (lambda d: d["result"]["composition"].update(direction="short"), "one trigger"),
    (lambda d: d["result"]["composition"].update(ends="contract"), "simple strategy's plan"),
    (lambda d: d["result"]["composition"].update(stop={"kind": "c"}), "beyond the trigger candle"),
    (lambda d: d["result"]["composition"].update(stop={"kind": "extreme_n", "n": "0"}), "the extreme of N candles"),
    (lambda d: d["result"]["composition"].update(target={"kind": "key_level"}), "a multiple of R or a key level"),
    (lambda d: d["result"]["composition"]["configuration"].update(timeframe="1h"), "4h or Daily"),
    (lambda d: d["selection"]["criteria"][2]["params"].update(window="1D"), "one trigger"),
    (lambda d: d["selection"]["criteria"].pop(2), "one trigger"),
    (lambda d: d["selection"]["criteria"][0].update(role="abstain"), "role"),
    (lambda d: d.update(risk=copy.deepcopy(_risk())), "size the Profile's"),
    (lambda d: d.update(clock="4h-close"), "units' closes"),
])
def test_a_simple_strategy_refuses_what_its_four_parts_do_not_say(change, why):
    d = _full(*starting.STARTING[0])
    change(d)
    errors = doc.validate(d, editable=True)
    assert errors and any(why in e for e in errors), errors


def _risk():
    cfg = json.loads(next(Path("docs/strategies/configs").glob("*.json")).read_text())
    return cfg["risk"]


def test_every_kept_version_keeps_its_fingerprint_and_still_needs_its_risk():
    for p in sorted(Path("docs/strategies/configs").glob("*.json")):
        cfg = json.loads(p.read_text())
        assert doc.fingerprint(cfg) == doc.fingerprint(dict(cfg))
        rules = {k: cfg[k] for k in ("selection", "result", "risk", "clock")}
        canon = json.dumps(rules, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        assert doc.fingerprint(cfg) == __import__("hashlib").sha256(canon.encode()).hexdigest()
        without = {k: v for k, v in cfg.items() if k != "risk"}
        assert "$.risk: missing" in doc.validate(without)


def test_data_conditions_stay_out_of_the_builder_until_its_four_parts():
    listed = {m["id"] for f in catalogue.payload()["families"] for m in f["metrics"]}
    assert not listed & set(doc.DATA_ELEMENTS)
    assert not set(doc.EDITABLE_ELEMENTS) & set(doc.DATA_ELEMENTS)


def test_context_and_setup_read_every_family_measure_and_level_of_data():
    """Vincent's GO (UX-I2): « Context et Setup doivent reprendre les familles, mesures et lectures de Data » — every
    measure Data shows by family, read in its own unit (RSI and ADX on the period's candles, Funding per hour, the day's
    volatility), the price against a level of Data in %, a card switched off kept but never read."""
    from decimal import Decimal as D
    from openinterests.market import metrics, readings
    from openinterests.market.figures import HELD
    from openinterests.ideas.strategies import evaluate as ev, starting
    shown = {m for f in metrics.FAMILIES for m in f["metrics"]} - {"ob_depth", *HELD}
    #: neither the book, the browser's live, nor the sides the groups hold (framing 110): Markets' and the asset page's alone
    assert set(doc.DATA_METRICS) == shown and set(readings.MEASURES) == {f["id"] for f in metrics.FAMILIES}
    row = {"rsi": {"1D": D("72")}, "funding": D("0.0001"), "volatility": {"1D": D("3.1")}, "mark": D("110"),
           "levels": {"EMA 200 · 1W": D("100")}, "volume": D("9e6")}
    assert readings.measure(row, "rsi", "24h") == D("72") and readings.measure(row, "funding", "7d") == D("0.01")
    assert readings.measure(row, "volatility", "1h") == D("3.1") and readings.level_gap(row, "EMA 200 · 1W") == D("10.00")
    rules = starting.simple_rules({"direction": "long", "unit": "4h", "n": "20",
                                   "context": [{"reading": "Spot bid", "window": "24h", "on": False},
                                               {"level": "EMA 200 · 1W", "op": "above", "value": "0"}],
                                   "setup": [{"metric": "rsi", "window": "24h", "op": "above", "value": "70"}]})
    crit = rules["selection"]["criteria"]
    assert crit[0]["enabled"] is False and crit[1]["element"] == "m.level"
    r = ev.Reading(coin="X", signal_candle_ms=0, at_ms=1, four_hours=[], candles={}, closed_at_ms=0, markets=row)
    assert ev.judge(crit[1], r).state == ev.PASS and ev.judge(crit[2], r).state == ev.PASS
    with pytest.raises(ValueError, match="at least one Condition"):
        starting.simple_rules({"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h",
                                                                                "on": False}]})


@pytest.mark.parametrize("stop,target,want_stop,want_target", [
    ({"kind": "extreme_n", "n": "10"}, {"kind": "r_multiple", "r": "2.5"}, {"kind": "extreme_n", "n": "10"},
     {"kind": "r_multiple", "r": "2.5"}),
    ({"kind": "share", "share": "3"}, {"kind": "level", "level": "prev_high", "period": "Weekly"},
     {"kind": "share", "share": "0.03"}, {"kind": "level", "level": "prev_high", "period": "Weekly"}),
    ({"kind": "level", "level": "prev_low", "period": "Daily"}, {"kind": "r_multiple", "r": "20"},
     {"kind": "level", "level": "prev_low", "period": "Daily"}, {"kind": "r_multiple", "r": "20"}),
])
def test_the_builder_s_stop_and_target_are_the_plan_of_section_6_4(stop, target, want_stop, want_target):
    """§6.4: the Stop beyond the trigger candle, N candles' extreme, a key level or a share; the Target in R or at a key
    level — written plainly (« 10 », never « 1E+1 ») and valid as rules."""
    from openinterests.ideas.strategies import starting
    rules = starting.simple_rules({"direction": "long", "unit": "4h", "n": "20", "stop": stop, "target": target,
                                   "context": [{"reading": "Spot bid", "window": "24h"}]})
    comp = rules["result"]["composition"]
    assert (comp["stop"], comp["target"]) == (want_stop, want_target)
    assert doc.validate(dict(rules, schema=doc.SCHEMA, id="x", name="X", version=1, from_version=None, created_at=NOW,
                             rules_text="")) == []


def test_a_stop_in_percent_names_the_trigger_close_it_is_computed_from():
    """GPT review of UX-I2: the % stop is a share of the trigger's close (`composer.stop_of`, its reference) — close 100,
    entry bound 101, stop 3 % → 97 —, so the fiche, the Builder's summary and its sheet name the trigger close, never
    the entry."""
    from decimal import Decimal as D
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.ideas.strategies import builder_simple
    from openinterests.app import playbook
    p = ideas.plan_of(True, "100", {"l": "98", "h": "100.5"}, max_over="0.01", sz=2, stop={"kind": "share", "share": "0.03"},
                      target={"kind": "r_multiple", "r": "2"})
    assert (D(p["entry"]), D(p["stop"])) == (D("101"), D("97"))
    assert playbook.stop_words({"kind": "share", "share": "0.03"}, True) == "3 % below the trigger close"
    assert playbook.stop_words({"kind": "share", "share": "0.03"}, False) == "3 % above the trigger close"
    assert "the entry" not in builder_simple.SCRIPT and "% from the trigger close" in builder_simple.SCRIPT
    assert '" % "+(lo()?"below":"above")+" the trigger close"' in builder_simple.SCRIPT
