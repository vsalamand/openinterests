"""THE CONVENTIONS WITHOUT A FIELD (Builder cadrage 42, § 3 and § 7; R2 ratified 2026-11-01), for a version in the
contract's form: no wait counted in candles — its Setup is watched until its own failure, a newer Setup, its
invalidation or Dismiss, from the engine's per-market state (`armed.update`); no time exit (R2); the invalidation
optional — None by default, the definition's (beyond C, beyond the signal candle) one choice, its sense the direction's.
A version saved before keeps its wait, its exit and its definition's invalidation (§ 4)."""
from __future__ import annotations

import copy

from openinterests.research.strategies import arming
from openinterests.research.strategies import configuration as cf
from tests.test_strategies_arming import CONF, DAY, H, b_doc, daily, hourly, reading


def contract(**over) -> dict:
    d = b_doc(**over)
    comp = d["result"]["composition"]
    comp["ends"] = cf.CONTRACT
    comp["entry"].pop("wait")
    comp["after_fill"] = {"kind": "hold"}                                         # R2
    return d


CALM = [(11.4, 10.9, 11.1)] * 30


def test_without_a_wait_the_setup_is_watched_past_what_a_wait_would_count_until_it_fails():
    """b_doc's wait is 10 Daily candles: its tenth calm close expires it. In the contract's form, the same A–B–C is still
    watched 20 Daily closes later, its candles left none — until a Daily close under C ends the structure."""
    T = CONF + 20 * DAY + 2 * H
    assert arming.state(b_doc(), reading(T, daily(*CALM[:20]), hourly(T, breakout=False)))["state"] == arming.NONE
    a = arming.state(contract(), reading(T, daily(*CALM[:20]), hourly(T, breakout=False)))
    assert a["state"] == arming.WAITING and a["candles_left"] is None
    assert a["configuration"]["confirmed_ms"] == CONF
    #: the A–B–C no longer shown at the last close (a close under C): no Setup watched — never a wait counted
    broken = CALM[:19] + [(11.0, 8.5, 8.6)]
    assert arming.state(contract(), reading(T, daily(*broken), hourly(T, breakout=False)))["state"] == arming.NONE


def test_the_confirmation_kept_by_the_engine_is_the_one_used():
    T = CONF + 3 * DAY + 2 * H
    first = arming.state(contract(), reading(T, daily(*CALM[:3]), hourly(T, breakout=False)))
    kept = {"id": first["configuration"]["id"], "confirmed_ms": CONF - DAY}         # as the engine wrote it
    again = arming.state(contract(), reading(T, daily(*CALM[:3]), hourly(T, breakout=False)), kept=kept)
    assert again["configuration"]["confirmed_ms"] == CONF - DAY
    other = arming.state(contract(), reading(T, daily(*CALM[:3]), hourly(T, breakout=False)),
                         kept={"id": "another setup", "confirmed_ms": CONF - DAY})
    assert other["configuration"]["confirmed_ms"] == CONF                          # a newer Setup: its own


def test_no_invalidation_unless_chosen_the_definition_one_choice_its_sense_the_direction_s():
    T = CONF + DAY + 3 * H
    under_c = daily((11.0, 8.8, 8.95))
    #: the version before: its definition always — under C invalidates
    assert arming.state(b_doc(), reading(T, under_c, hourly(T)))["state"] == arming.INVALIDATED
    #: the contract's form, none chosen: no invalidation (the A–B–C itself is no longer shown: none watched)
    assert cf.read(contract())["invalidates"] is False
    assert arming.state(contract(), reading(T, under_c, hourly(T)))["state"] != arming.INVALIDATED
    none = arming.state(contract(), reading(T, under_c, hourly(T)), kept={"id": "x", "confirmed_ms": CONF})
    assert none["state"] == arming.NONE
    chosen = contract(invalidation=[{"close": "below", "of": "definition"}])
    assert cf.read(chosen)["invalidates"] is True
    watched = arming.state(chosen, reading(CONF + 3 * H, daily(), hourly(CONF + 3 * H, breakout=False)))["configuration"]
    kept = {"id": watched["id"], "confirmed_ms": watched["confirmed_ms"]}           # the engine's state
    a = arming.state(chosen, reading(T, under_c, hourly(T)), kept=kept)
    assert a["state"] == arming.INVALIDATED and a["reasons"] == ["Daily close 8.95 under C 9.0"]
    assert cf.check(chosen["result"]["composition"], chosen["selection"]["criteria"]) == []


def test_a_version_converted_keeps_its_definition_drops_its_wait_and_its_time_exit_said_before_save():
    d = b_doc()
    d["result"]["composition"]["after_fill"] = {"kind": "time_exit", "n": "12"}
    assert cf.upgrade_effects(d) == [cf.R1_WORDS, cf.NO_WAIT_WORDS, cf.NO_TIME_EXIT_WORDS]
    up = cf.upgrade(copy.deepcopy({k: d[k] for k in ("selection", "risk", "result") if k in d} | {"clock": d.get("clock")}))
    comp = up["result"]["composition"]
    assert comp["ends"] == cf.CONTRACT and "wait" not in comp["entry"] and comp["after_fill"] == {"kind": "hold"}
    assert comp["configuration"]["invalidation"] == [{"close": "below", "of": "definition"}]
    #: a new strategy's plan: in the form, no invalidation
    assert cf.DEFAULTS["ends"] == cf.CONTRACT and "invalidation" not in cf.DEFAULTS["configuration"]


def test_no_time_exit_in_the_contract_s_form_r2():
    d = contract()
    d["result"]["composition"]["after_fill"] = {"kind": "time_exit", "n": "12"}
    assert "$.result.composition.after_fill: no exit after N candles in the contract's form (R2)" in cf.check(
        d["result"]["composition"], d["selection"]["criteria"])
