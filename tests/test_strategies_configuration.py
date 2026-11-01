"""CONFIGURATION → ENTRY, THE DOCUMENT (timeframe mandate §1, §3.3, §6; proof 5 in part).

- the two boards' versions are valid documents: a Daily breakout entered at the confirmation (route A), an A–B–C
  Daily entered on a 1H trigger within 10 Daily candles (route B); every way to depart from the model is refused;
- THE COMPATIBILITY READER reads the eleven initial configurations and Momentum v1–v6 as their entry of then, at
  the confirmation, without invalidation — their documents and fingerprints untouched, still valid;
- `upgrade` gives each of them a valid version on its units' closes, its Trigger read as Setup;
- until the hourly engine (lot 5), no version on its units' closes is activated, applied or observed."""
from __future__ import annotations

import copy

import pytest

from openinterests.research.strategies import configuration as cf
from openinterests.research.strategies import document as doc
from openinterests.research.strategies import momentum, store, words
from tests.test_strategies_initial_configurations import configs


def crit(element, window, role, comparison="confirmed", **params):
    key = "candle" if element == "level.condition" else "window"
    return {"element": element, "params": {key: window, **params}, "comparison": comparison, "values": [], "role": role}


def version(criteria, comp) -> dict:
    return {"schema": doc.SCHEMA, "id": "x", "name": "X", "version": 1, "from_version": None,
            "created_at": "2026-10-17T00:00:00.000Z", "rules_text": "",
            "selection": {"universe": {"markets": "all", "notional_24h_floor": "5000000"}, "criteria": criteria},
            "result": {"kind": "plan:composed", "template": {}, "composition": comp},
            "risk": {"capital_base": "reference", "risk_per_plan": "0.01", "stop_max": "0.10", "r_at_limit": "2",
                     "validity_hours": 48, "exposure": {"per_instrument": "0.015", "book": "0.03", "mode": "alert"}},
            "clock": doc.LAST_CLOSED}


def route_a() -> dict:
    """SUI · Breakout after consolidation · Long · Daily alone (board BuilderDaily)."""
    return version([crit("m.breakout_high", "1D", "setup", "closes_above", n="20"),
                    {"element": "m.adx", "params": {"window": "1D"}, "comparison": "above", "values": ["20"], "role": "context"}],
                   {"direction": "long", "configuration": {"kind": "signal", "timeframe": "Daily"},
                    "entry": {"kind": "confirmation", "max_over": "0.01"}, "stop": {"kind": "extreme_n", "n": "5"},
                    "target": {"kind": "r_multiple", "r": "2"}, "validity": {"kind": "candles", "n": "2"},
                    "after_fill": {"kind": "structural_exit", "level": "broken"}})


def route_b() -> dict:
    """AVAX · Pullback in a trend · Long · A–B–C Daily → 1H (board Main)."""
    return version([crit("m.structure_abc", "1D", "setup"), crit("m.breakout_high", "1h", "entry", "closes_above", n="6")],
                   {"direction": "long",
                    "configuration": {"kind": "structure", "timeframe": "Daily", "invalidation": []},
                    "entry": {"kind": "trigger", "timeframe": "1h", "wait": "10", "max_over": "0.005"},
                    "stop": {"kind": "c"}, "target": {"kind": "level", "level": "prev_high", "period": "Monthly"},
                    "validity": {"kind": "candles", "n": "6"}, "after_fill": {"kind": "time_exit", "n": "12"}})


def test_the_two_routes_are_valid_versions():
    assert doc.validate(route_a(), editable=True) == []
    assert doc.validate(route_b(), editable=True) == []


def _refused(d, part):
    errors = doc.validate(d, editable=True)
    assert any(part in e for e in errors), errors


def test_every_departure_is_refused():
    d = route_b()
    d["result"]["composition"]["entry"]["timeframe"] = "Daily"
    d["selection"]["criteria"][1]["params"]["window"] = "1D"
    assert doc.validate(d) == []                                # a Daily trigger on a Daily structure: equal is allowed
    for change, part in (
            (lambda d: d["result"]["composition"]["configuration"].update(timeframe="4h"), "on the configuration's unit"),
            (lambda d: d["selection"]["criteria"][1]["params"].update(window="4h"), "on the entry's unit"),
            (lambda d: d["result"]["composition"]["entry"].pop("wait"), "a trigger on 1h, 4h or Daily"),
            (lambda d: d["result"]["composition"]["entry"].update(wait="0"), "written, never implied"),
            (lambda d: d["result"]["composition"]["configuration"].update(invalidation=[{"close": "up", "of": "b"}]),
             "a close above or below"),
            (lambda d: d["result"]["composition"]["entry"].update(kind="confirmation"), "needs the trigger entry")):
        d = route_b()
        change(d)
        _refused(d, part)
    d = route_a()
    d["result"]["composition"]["configuration"]["invalidation"] = [{"close": "below", "of": "b"}]
    _refused(d, "« B » needs a structure configuration")
    d = route_a()
    d["result"]["composition"]["stop"] = {"kind": "c"}
    _refused(d, "« beyond C » needs a structure configuration")
    d = route_b()
    d["result"]["composition"]["entry"]["timeframe"] = "Daily"
    d["result"]["composition"]["configuration"]["timeframe"] = "4h"
    d["selection"]["criteria"] = [crit("m.structure_abc", "4h", "setup"), crit("m.breakout_high", "1D", "entry", "closes_above")]
    _refused(d, "equal to or shorter")


def test_a_draft_may_lack_its_setup_or_entry_an_activation_may_not():
    for change, part in ((lambda d: d["selection"]["criteria"].pop(), "a trigger needs at least one Entry criterion"),
                         (lambda d: d["selection"]["criteria"].pop(0), "needs the A–B–C criterion as Setup on Daily")):
        d = route_b()
        change(d)
        assert doc.validate(d) == [] and part in store.cadence(d)
    d = route_a()
    d["selection"]["criteria"] = d["selection"]["criteria"][1:]
    d["result"]["composition"]["after_fill"] = {"kind": "hold"}             # its exit read the breakout's high
    assert doc.validate(d) == [] and store.cadence(d) == "a signal needs at least one Setup criterion"
    assert cf.incomplete(route_b()) is None


def test_a_configuration_is_the_plan_of_a_version_on_its_units_closes_only():
    d = route_b()
    d["clock"] = "4h-close"
    _refused(d, "only of one")
    legacy = configs()["1-long-breakout-after-consolidation"]
    _refused(dict(legacy, clock=doc.LAST_CLOSED), "only of one")


def test_the_board_s_exit_at_c_beside_a_stop_beyond_c_stays_refused():
    """The board writes « Exit rule · Daily close < C » beside « Stop · Under C »: the rule after the fill refuses it
    (revision 2) — the stop lies one price step beyond C, no close can come between them. Its values are
    illustrative; the rule in service stands."""
    d = route_b()
    d["result"]["composition"]["after_fill"] = {"kind": "structural_exit", "level": "c"}
    _refused(d, "no price between them")


def test_explicit_invalidations_are_written_on_the_configuration():
    d = route_b()
    d["result"]["composition"]["configuration"]["invalidation"] = [
        {"close": "above", "of": "b"}, {"close": "below", "of": "ema", "n": "50"},
        {"close": "below", "of": "level", "level": "prev_low", "period": "Weekly"}]
    assert doc.validate(d) == []


def kept() -> list:
    return list(configs().values()) + momentum.versions()


def test_the_reader_reads_every_version_before_as_its_entry_of_then_without_invalidation():
    for d in kept():
        before, sha = copy.deepcopy(d), doc.fingerprint(d)
        seen = cf.read(d)
        assert doc.fingerprint(d) == sha and d == before        # never written back
        if seen is None:
            continue
        assert seen["invalidates"] is False and seen["configuration"]["invalidation"] == []
        assert seen["entry"]["kind"] == "confirmation"
        e = (d["result"].get("composition") or {}).get("entry") or {"kind": "structure"}
        assert seen["configuration"] == ({"kind": "structure", "timeframe": "4h", "invalidation": []}
                                         if e["kind"] == "structure" else
                                         {"kind": "signal", "timeframe": e["timeframe"], "invalidation": []})
    assert cf.read(route_b())["invalidates"] is True and cf.read(route_b())["entry"]["timeframe"] == "1h"
    assert cf.read(route_a())["entry"] == {"kind": "confirmation", "max_over": "0.01", "timeframe": "Daily"}


def test_every_version_before_stays_valid_under_its_own_rule():
    for d in kept():
        assert doc.validate(d) == [], d.get("id")


@pytest.mark.parametrize("d", kept(), ids=lambda d: f"{d['id']}-v{d['version']}")
def test_upgrade_gives_a_valid_version_on_its_units_closes(d):
    if cf.read(d) is None:
        return
    rules = cf.upgrade(doc.rules(d))
    up = dict(d, **rules)
    assert up["clock"] == doc.LAST_CLOSED and doc.validate(up) == []
    assert all(c.get("role") != "trigger" for c in up["selection"]["criteria"])
    assert cf.upgrade(rules) == rules                          # already in this form: as it is
    assert "entered at the confirmation" in words.sentence(up)


def test_a_version_on_its_units_closes_is_activated_once_complete():
    """The hourly engine delivered (lot 5e): a complete version on its units' closes is activated; an incomplete one is
    refused with what it lacks; the versions before keep the 4h guard."""
    assert store.cadence(route_b()) is None and store.cadence(route_a()) is None
    lacking = route_b()
    lacking["selection"]["criteria"] = lacking["selection"]["criteria"][1:]
    assert store.cadence(lacking) == "a structure needs the A–B–C criterion as Setup on Daily"
    assert all(store.cadence(d) is None for d in configs().values())


def test_a_wait_and_a_validity_read_as_durations():
    assert (cf.span("10", "Daily"), cf.span("6", "1h"), cf.span("1", "Daily"), cf.span("3", "4h")) == (
        "10 days", "6 h", "1 day", "12 h")
    assert "1H trigger within 10 Daily candles (10 days)" in words.sentence(route_b())


def test_a_version_before_s_conversion_says_what_it_changes_in_its_behaviour(tmp_path):
    """Playbook v15 review: the conversion at a version before's first edit is never silent — its behaviour's changes,
    said by the dry run of that edit, and by the draft Save adopts; a version in the new form converts nothing."""
    from openinterests.research.strategies import editor as ed
    store.seed(tmp_path)
    v6 = store.load(tmp_path, momentum.ID, 6)
    assert cf.upgrade_effects(v6) == [
        "invalidated by a 4H close under C", "its A–B–C read on 4H by the Builder's rule",
        "its events judged at the setup's close, its conditions at their last close", cf.R1_WORDS]
    assert cf.upgrade_effects(cf.upgrade(v6)) == []
    e = ed.Editor(tmp_path)
    got = e.edit(momentum.ID, {"op": "enter", "entry": {"kind": "confirmation", "max_over": "0.01"}, "dry": True})
    assert got["converts"] == cf.upgrade_effects(v6) and store.draft(tmp_path, momentum.ID) is None
    e.edit(momentum.ID, {"op": "enter", "entry": {"kind": "confirmation", "max_over": "0.01"}})
    assert e.draft(momentum.ID)["converts"] == cf.upgrade_effects(v6)


def test_a_dry_run_refuses_what_its_edit_would_refuse(tmp_path):
    from openinterests.research.strategies import editor as ed
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    i = [c["element"] for c in store.load(tmp_path, momentum.ID, 6)["selection"]["criteria"]].index("daily.rsi")
    bad = dict(store.load(tmp_path, momentum.ID, 6)["selection"]["criteria"][i], values=["fifty", "70"])
    with pytest.raises(ed.Refused):
        e.edit(momentum.ID, {"op": "replace", "index": i, "criterion": bad, "dry": True})
    assert store.draft(tmp_path, momentum.ID) is None


def test_every_version_saved_from_now_on_is_in_the_contract_s_form_said_before_save(tmp_path):
    """Builder cadrage 42, § 4 (R1 ratified 2026-11-01; lot B4's review: R1 applied to no version, the Builder never wrote
    the marker). A version on its units' closes saved before R1 converts at its first edit: its plan gains « ends:
    contract », said before Save; the version itself is never rewritten, and a version already in the form converts
    nothing."""
    from openinterests.research.strategies import composition as cp
    from openinterests.research.strategies import editor as ed
    b = route_b()
    assert "ends" not in cp.read(b) and cf.upgrade_effects(b) == [cf.R1_WORDS, cf.NO_WAIT_WORDS, cf.NO_TIME_EXIT_WORDS]
    up = dict(b, **cf.upgrade(doc.rules(b)))
    assert cp.read(up)["ends"] == cf.CONTRACT and doc.validate(up) == [] and cf.upgrade_effects(up) == []
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    e.edit(momentum.ID, {"op": "enter", "entry": {"kind": "confirmation", "max_over": "0.01"}})
    assert cp.read(store.draft(tmp_path, momentum.ID))["ends"] == cf.CONTRACT
    assert "ends" not in cp.read(store.load(tmp_path, momentum.ID, 6))
