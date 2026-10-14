"""LOT 6B, THE ENGINE'S PART (swing product mandate, revision 4, §0bis.8): the module « after the fill » of a
composition — `hold`, `time_exit`, `structural_exit` — frozen in the version's fingerprint, resolved to figures on
the recommendation at issue; « thesis invalid » written on the recommendation at the first CLOSE beyond the level
after the fill, never on a wick; a version without the module records no rule and its fingerprint does not move;
the engine sends nothing (its guard tests, unchanged, in `test_strategies_engine` and `test_strategies_guard`)."""
from __future__ import annotations

import copy
import json

import pytest

from openinterests.research import exit_rules as xr
from openinterests.research import recommendations as recs
from openinterests.research.strategies import after_fill, composition, document as doc, engine, momentum, store
from tests.test_strategies_engine import T, copy_of_momentum, run

H4 = engine.H4
V6_FINGERPRINT = "5347708599bade8cf3ceff5204b71999ae2a888cc229d973684a7aaf5ea3edef"


@pytest.fixture
def root(tmp_path):
    store.seed(tmp_path)
    (tmp_path / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": "2026-10-02T10:00:00.000Z"}))
    store.deactivate(tmp_path, momentum.ID, now=T)
    return tmp_path


def composed(module=None, **over):
    comp = copy.deepcopy(composition.DEFAULTS)
    comp.update(over)
    if module is not None:
        comp["after_fill"] = module
    return lambda r: r.update(result={"kind": "plan:composed", "template": {}, "composition": comp})


def test_a_version_without_the_module_records_no_rule_and_keeps_its_fingerprint(root):
    assert doc.fingerprint(momentum.version(6)) == V6_FINGERPRINT
    copy_of_momentum(root, "plain", composed())
    run(root)
    [r] = engine.recommendations(root)
    assert "exit_rule" not in r and xr.kind(r.get("exit_rule")) == xr.HOLD


def test_the_rule_is_frozen_in_the_fingerprint():
    rules = doc.rules(momentum.version(6))
    prints = set()
    for module in (None, {"kind": "hold"}, {"kind": "time_exit", "n": "12"}, {"kind": "time_exit", "n": "6"}):
        r = copy.deepcopy(rules)
        composed(module)(r)
        prints.add(doc.fingerprint(r))
    assert len(prints) == 4


@pytest.mark.parametrize("module, over, why", [
    ({"kind": "trailing"}, {}, "kind"),
    ({"kind": "hold", "n": "3"}, {}, "takes no parameter"),
    ({"kind": "time_exit", "n": "0"}, {}, "1 to 500"),
    ({"kind": "time_exit", "n": "2.5"}, {}, "1 to 500"),
    ({"kind": "structural_exit", "level": "c"}, {}, "needs the structure entry"),
    ({"kind": "structural_exit", "level": "swept"}, {}, "needs a sweep criterion"),
    ({"kind": "structural_exit", "level": "broken"}, {}, "breakout criterion"),
    ({"kind": "structural_exit", "level": "matrix", "name": "prev_low", "period": "Hourly"}, {}, "level of the matrix"),
    ({"kind": "structural_exit", "level": "wick"}, {}, "level: one of"),
    #: revision 2 (Vincent, 2026-10-14): a level one price step from the stop by construction
    ({"kind": "structural_exit", "level": "c"}, {"entry": {"kind": "structure"}, "stop": {"kind": "c"},
                                                 "validity": {"kind": "hours", "hours": "8"}},
     "« C » is one price step from the stop beyond C — no price between them"),
    ({"kind": "structural_exit", "level": "signal_candle"}, {},
     "« the signal candle » is one price step from the stop beyond it — no price between them"),
    ({"kind": "structural_exit", "level": "matrix", "name": "prev_low", "period": "Weekly"},
     {"stop": {"kind": "level", "level": "prev_low", "period": "Weekly"}},
     "the stop's own level, one price step beyond it — no price between them"),
    #: revision 2: the engine runs at 4h closes — an exit on candles reads 4h or Daily ones only
    ({"kind": "time_exit", "n": "12"}, {"entry": {"kind": "signal_candle", "timeframe": "1h", "max_over": "0.01"}},
     "an exit on candles reads 4h or Daily closes only — the engine runs at 4h closes, this entry is 1h"),
    ({"kind": "structural_exit", "level": "matrix", "name": "open", "period": "Daily"},
     {"entry": {"kind": "signal_candle", "timeframe": "1h", "max_over": "0.01"}},
     "an exit on candles reads 4h or Daily closes only — the engine runs at 4h closes, this entry is 1h"),
])
def test_a_module_outside_its_options_is_refused(module, over, why):
    r = doc.rules(momentum.version(6))
    composed(module, **over)(r)
    errors = doc.validate(dict(momentum.version(6), **r))
    assert any(why in e for e in errors), errors


def test_time_exit_and_structural_levels_are_resolved_on_the_recommendation(root):
    copy_of_momentum(root, "timed", composed({"kind": "time_exit", "n": "12"}))
    five = {"kind": "share", "share": "0.05"}
    copy_of_momentum(root, "lowx", composed({"kind": "structural_exit", "level": "signal_candle"}, stop=five))
    #: the Weekly Previous Low 10.143 lies under the stop beyond the signal candle (10.954): BEYOND it, not issued
    weekly = copy_of_momentum(root, "weekly", composed({"kind": "structural_exit", "level": "matrix", "name": "prev_low",
                                                        "period": "Weekly"}))
    #: Momentum's own entry, its stop 5 % away: « C » names the structure's C
    copy_of_momentum(root, "cexit", composed({"kind": "structural_exit", "level": "c"}, entry={"kind": "structure"},
                                          stop=five, target={"kind": "key_level"},
                                          validity={"kind": "hours", "hours": "8"}))
    out = run(root)
    got = {r["strategy"]["id"]: r for r in engine.recommendations(root)}
    assert got["timed"]["exit_rule"] == {"kind": "time_exit", "n": 12, "timeframe": "4h"}
    assert got["lowx"]["exit_rule"] == {"kind": "structural_exit", "timeframe": "4h", "level": "signal_candle",
                                        "name": "signal candle low", "price": "10.955", "side": "below"}
    assert "weekly" not in got and weekly
    assert out["not_issued"]["weekly"]["AVAX"] == ("the exit rule's level Weekly Previous Low 10.143 is beyond the stop "
                                                   "10.954")
    c = got["cexit"]["exit_rule"]
    assert (c["name"], c["side"]) == ("C", "below") and float(c["price"]) < float(got["cexit"]["entry"]["worst_entry"])


def test_a_level_not_read_issues_nothing_never_a_silent_hold():
    comp = dict(composition.DEFAULTS, after_fill={"kind": "structural_exit", "level": "swept"})
    assert after_fill.resolve(comp, {"entry_tf": "4h", "direction": "long"}) == \
        "the exit rule's level (the swept level) is not read"


# -- the close, watched ---------------------------------------------------------------------

FILL = 1_791_000_000_000 // H4 * H4 + 1_000_000          # inside a 4h candle


def _k(t, low, close):
    return {"t": t, "o": "10.5", "h": "11", "l": low, "c": close, "v": "1"}


def record(root, rule, *, fill=True):
    r = {"schema": engine.SCHEMA, "id": "s--AVAX-1", "instrument": "AVAX", "status": "open", "valid_until_ms": FILL,
         "events": [{"at": "x", "kind": "issued"}], **({"exit_rule": rule} if rule else {})}
    (root / engine.DIR).mkdir(exist_ok=True)
    (root / engine.DIR / "s--AVAX-1.json").write_text(json.dumps(r))
    if fill:
        recs.note(root, r["id"], {"kind": "filled", "intention_id": "rec-1", "at_ms": FILL})
    return r


RULE = {"kind": "structural_exit", "timeframe": "4h", "level": "c", "name": "C", "price": "10", "side": "below"}
START = FILL // H4 * H4


def watch(root, candles, now):
    return engine.watch(root, now_ms=now, read=lambda *a, **k: candles)


def invalid(root):
    return [e for e in engine.recommendations(root)[0]["events"] if e["kind"] == "thesis_invalid"]


def test_thesis_invalid_on_the_first_close_beyond_never_on_a_wick(root):
    record(root, RULE)
    wick = [_k(START, "9.5", "10.2"), _k(START + H4, "9.0", "10.0")]           # wicks under 10, closes not under
    assert watch(root, wick, START + 2 * H4) == {} and invalid(root) == []
    closes = wick + [_k(START + 2 * H4, "9.8", "9.99"), _k(START + 3 * H4, "9.1", "9.5")]
    assert watch(root, closes, START + 4 * H4) == {"s--AVAX-1": "thesis invalid"}
    [e] = invalid(root)
    assert (e["close_ms"], e["close"], e["level"], e["intention_id"]) == (START + 3 * H4, "9.99", "10", "rec-1")
    watch(root, closes, START + 5 * H4)
    assert len(invalid(root)) == 1                                               # written once


def test_a_close_before_the_fill_or_not_yet_closed_is_not_read(root):
    record(root, RULE)
    before = [_k(START - H4, "9", "9.5")]                                         # closed before the fill
    open_ = [_k(START + H4, "9", "9.5")]                                          # not closed at now
    assert watch(root, before + open_, START + H4 + 1) == {} and invalid(root) == []


@pytest.mark.parametrize("rule", [None, {"kind": "hold"}, {"kind": "time_exit", "n": 1, "timeframe": "4h"}])
def test_hold_and_time_exit_are_never_watched(root, rule):
    record(root, rule)
    assert watch(root, [_k(START, "1", "1")], START + 10 * H4) == {} and invalid(root) == []


def test_without_a_fill_nothing_and_an_unread_close_is_named_never_held(root):
    record(root, RULE, fill=False)
    assert watch(root, [_k(START, "1", "1")], START + 2 * H4) == {}

    def fails(*a, **k):
        raise TimeoutError
    recs.note(root, "s--AVAX-1", {"kind": "filled", "intention_id": "rec-1", "at_ms": FILL})
    assert engine.watch(root, now_ms=START + 2 * H4, read=fails) == {"s--AVAX-1": "4h candles not read: TimeoutError"}
    assert invalid(root) == []


def test_the_engine_writes_the_event_on_the_record_and_nothing_else(root):
    record(root, RULE)
    before = sorted(p.name for p in root.rglob("*"))
    watch(root, [_k(START, "9", "9.5")], START + H4)
    assert sorted(p.name for p in root.rglob("*")) == before                      # no new file: no intention, no order
    assert invalid(root)[0]["close"] == "9.5"


def test_the_close_s_pass_watches_and_names_it(root):
    """At each 4h close the engine's own pass reads the thesis and names it in the close's record."""
    record(root, RULE)
    out = engine.pass_close(root, now_ms=START + H4, read=lambda *a, **k: [_k(START, "9", "9.5")],
                            contexts=lambda **k: {"t_ms": START, "ctx": {}, "sizes": {}})
    assert out["exit_rules"] == {"s--AVAX-1": "thesis invalid"} and invalid(root)[0]["close_ms"] == START + H4


# -- revision 2 (Vincent, 2026-10-14) -----------------------------------------------------------

LONG = {"direction": "long", "entry_tf": "4h", "structure": {"low": "1.9728"}}
C_COMP = dict(composition.DEFAULTS, entry={"kind": "structure"}, stop={"kind": "share", "share": "0.05"},
              after_fill={"kind": "structural_exit", "level": "c"})


@pytest.mark.parametrize("stop, why", [
    ("1.9728", "the exit rule's level C 1.9728 is at the stop 1.9728"),
    ("1.9730", "the exit rule's level C 1.9728 is beyond the stop 1.973"),
    ("1.9727", "the exit rule's level C 1.9728 leaves no price between it and the stop 1.9727"),
    ("1.9726", None),                                      # 1.9727 lies between: issued
])
def test_a_level_at_beyond_or_one_tick_from_the_stop_is_not_issued(stop, why):
    got = after_fill.resolve(C_COMP, dict(LONG, initial_stop=stop), sz=1)
    assert got == why if why else got["price"] == "1.9728"


def test_a_short_s_level_is_judged_above_its_entry_under_its_stop():
    comp = dict(C_COMP, direction="short")
    plan = {"direction": "short", "entry_tf": "4h", "structure": {"low": "2.0400"}}
    assert after_fill.resolve(comp, dict(plan, initial_stop="2.0401"), sz=1) == \
        "the exit rule's level C′ 2.04 leaves no price between it and the stop 2.0401"
    assert after_fill.resolve(comp, dict(plan, initial_stop="2.0300"), sz=1) == \
        "the exit rule's level C′ 2.04 is beyond the stop 2.03"
    assert after_fill.resolve(comp, dict(plan, initial_stop="2.0500"), sz=1)["side"] == "above"


def test_candle_1_is_the_first_close_after_the_fill():
    rule = {"kind": "time_exit", "n": 1, "timeframe": "4h"}
    assert xr.time_due_ms(rule, START + 3_420_000) == START + H4          # 12:57 → the 16:00 close
    assert xr.time_due_ms(rule, START) == START + H4                      # at 12:00:00.000 → 16:00
    assert xr.time_due_ms(rule, START + H4) == START + 2 * H4             # at 16:00:00.000 exactly → 20:00
    assert xr.time_due_ms(dict(rule, n=18), START + 3_420_000) == START + 18 * H4
    assert xr.remaining(dict(rule, n=18), START + 3_420_000, START + 3_420_000) == 18


def test_activation_refuses_an_exit_on_1h_candles():
    d = {"result": {"composition": dict(composition.DEFAULTS, entry={"kind": "signal_candle", "timeframe": "1h",
                                                                     "max_over": "0.01"},
                                        after_fill={"kind": "time_exit", "n": "12"})}}
    assert after_fill.at_activation(d) == ("the exit rule reads 1h closes; the engine runs at 4h closes: an exit on "
                                           "candles is 4h or Daily only")
    d["result"]["composition"]["after_fill"] = {"kind": "hold"}
    assert after_fill.at_activation(d) is None
