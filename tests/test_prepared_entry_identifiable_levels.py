"""IDENTIFIABLE TRIGGER LEVELS (Mainnet readiness plan, revision 4 — M3's named extension, lot N2), on the arming scene
(A–B–C Daily, A 8.0, B 12.0, C 9.0; 1h flat at 11.0, highs 11.1):

- a trigger may name the B of the confirmed structure, a fixed level of a period — the Open, the Previous High, Low
  or Mid —, or the last confirmed swing pivot of the entry's unit; the event is the entry unit's close beyond it;
- preparation is judged by ELEMENT, never by the matrix's state: the Open is preparable though its period runs, a
  Current High/Low/Mid is not (it moves during the wait); a pivot serves once confirmed, never before;
- the value confirmed is the one that triggers an authorised wait on a fixed level — a new value of its definition
  never does (`arming.state(sealed=…)`); the mobile families keep their evolving criterion under the cap frozen at
  Confirm (revision 3): they are never sealed."""
from __future__ import annotations

import copy
from decimal import Decimal as D

from openinterests.research.strategies import arming, configuration as cf, document as doc, levels as lv
from tests.test_strategies_arming import CONF, H, _k, b_doc, hourly
from tests.test_strategies_arming import reading as _reading

H4 = 4 * H


def reading(T, d=None, h=None):
    """The arming scene's reading, with its 4h candles — the levels matrix reads them —, gathered from its 1h ones."""
    from dataclasses import replace
    r = _reading(T, d, h)
    closed = [k for k in r.candles["1h"] if k["t"] + H <= T]
    four = []
    for t in sorted({k["t"] // H4 * H4 for k in closed}):
        ks = [k for k in closed if k["t"] // H4 * H4 == t]
        if len(ks) == 4:
            four.append({"t": t, "o": ks[0]["o"], "h": max(k["h"] for k in ks), "l": min(k["l"] for k in ks),
                         "c": ks[-1]["c"], "v": D(4)})
    return replace(r, four_hours=four)


def level_doc(**params) -> dict:
    """B's scene with its Entry a close beyond an identifiable level of the 1h unit."""
    d = b_doc()
    d["selection"]["criteria"][1] = {"element": "level.condition", "params": dict({"candle": "1H"}, **params),
                                     "comparison": params.pop("comparison", "closes_above"), "values": [],
                                     "role": "entry"}
    return d


def with_close(T, close) -> list:
    """The 1h candles to T, the last closed one closing at `close`."""
    h = hourly(T, breakout=False)
    h[-2] = _k(h[-2]["t"], max(D(str(close)), D("11.1")), D("10.9"), close, D("11.0"))
    return h


# -- B of the confirmed structure -------------------------------------------------------------------------------------

def test_b_is_the_level_the_next_close_must_pass_and_its_close_beyond_it_is_the_entry():
    d = level_doc(kind="b")
    assert doc.validate(d) == []
    r = reading(CONF + 2 * H)
    a = arming.state(d, r)
    assert a["state"] == arming.WAITING
    got = arming.trigger_level(d, r, a)
    assert (got["level"], got["element"], got["kind"]) == (D("12.0"), "level.condition", "b")
    assert arming.state(d, reading(CONF + 3 * H, h=with_close(CONF + 3 * H, "11.9")))["state"] == arming.WAITING
    assert arming.state(d, reading(CONF + 3 * H, h=with_close(CONF + 3 * H, "12.1")))["state"] == arming.ENTRY


def test_b_belongs_to_a_structure_s_entry_alone():
    d = level_doc(kind="b")
    d["selection"]["criteria"][1]["role"] = "context"
    assert any("B" in e for e in doc.validate(d))
    d = level_doc(kind="b", level="prev_high")
    assert doc.validate(d) != []


# -- a fixed level of a period ----------------------------------------------------------------------------------------

def test_a_period_s_fixed_level_is_preparable_with_its_value_and_its_origin():
    d = level_doc(kind="period", period="Daily", level="prev_high")
    assert doc.validate(d) == []
    r = reading(CONF + 2 * H)
    cell = lv.matrix(r.daily, r.four_hours, at_ms=CONF + 2 * H)["Daily"]["prev_high"]
    got = arming.trigger_level(d, r, arming.state(d, r))
    assert got["level"] == D(str(cell["value"])) and got["kind"] == "period"
    assert got["origin_ms"] == cell["period"][0] and got["name"] == "Daily · Previous High"


def test_preparation_is_judged_by_element_never_by_state():
    r = reading(CONF + 2 * H)
    #: the Open is fixed from its opening, though its period runs (EVOLVING): preparable
    d = level_doc(kind="period", period="Weekly", level="open")
    assert lv.matrix(r.daily, r.four_hours, at_ms=CONF + 2 * H)["Weekly"]["open"]["state"] == lv.EVOLVING
    assert isinstance(arming.trigger_level(d, r, arming.state(d, r)), dict)
    #: a Current High moves during the wait: refused for a prepared entry, said why
    for el in ("cur_high", "cur_low", "cur_mid"):
        d = level_doc(kind="period", period="Daily", level=el)
        got = arming.trigger_level(d, r, arming.state(d, r))
        assert isinstance(got, str) and "moves during the wait" in got, got


# -- the last confirmed swing pivot -----------------------------------------------------------------------------------

def pivoted(T) -> list:
    """1h candles with a confirmed swing high 11.25 (strength 2), and a higher high 11.4 two candles from the last
    closed — not confirmed yet."""
    h = hourly(T, breakout=False)
    last = len(h) - 2                                          # the last closed one
    h[last - 6] = _k(h[last - 6]["t"], "11.25", "10.9", "11.0")
    h[last - 1] = _k(h[last - 1]["t"], "11.4", "10.9", "11.0")
    return h


def test_the_last_confirmed_pivot_is_the_level_never_one_not_yet_confirmed():
    d = level_doc(kind="pivot", side="high", strength="2")
    assert doc.validate(d) == []
    T = CONF + 20 * H
    r = reading(T, h=pivoted(T))
    got = arming.trigger_level(d, r, arming.state(d, r))
    assert (got["level"], got["kind"]) == (D("11.25"), "pivot")
    k = pivoted(T)
    assert got["origin_ms"] == k[len(k) - 2 - 6]["t"]
    #: its close beyond it is the entry
    h = pivoted(T)
    h[-2] = _k(h[-2]["t"], "11.3", "10.9", "11.3")
    assert arming.state(d, reading(T, h=h))["state"] == arming.ENTRY


def test_a_close_is_judged_against_the_pivot_known_when_its_candle_opened_never_one_it_confirms():
    d = level_doc(kind="pivot", side="high", strength="2")
    T = CONF + 20 * H
    h = hourly(T, breakout=False)
    last = len(h) - 2
    h[last - 8] = _k(h[last - 8]["t"], "11.15", "10.9", "11.0")      # confirmed long before: the level known
    h[last - 2] = _k(h[last - 2]["t"], "11.25", "10.9", "11.0")      # confirmed by the very close judged: not yet
    h[last] = _k(h[last]["t"], "11.2", "10.9", "11.2")
    assert arming.state(d, reading(T, h=h))["state"] == arming.ENTRY  # above 11.15, the pivot known


def test_a_pivot_is_read_beyond_on_its_own_side():
    assert doc.validate(level_doc(kind="pivot", side="low", strength="2")) != []          # a close above a low: no
    assert doc.validate(level_doc(kind="pivot", side="high", strength="2", comparison="closes_below")) != []


# -- the value confirmed triggers -------------------------------------------------------------------------------------

def test_an_authorised_fixed_level_triggers_on_its_sealed_value_alone():
    d = level_doc(kind="period", period="Daily", level="prev_high")
    T = CONF + 3 * H
    r = reading(T, h=with_close(T, "11.3"))
    a = arming.state(d, r)
    now = D(str(lv.matrix(r.daily, r.four_hours, at_ms=T)["Daily"]["prev_high"]["value"]))
    conf = a["configuration"]["id"]
    below, above = now - D("0.5"), now + D("0.5")
    #: the value confirmed under the close: the entry, whatever the definition reads now
    assert arming.state(d, r, sealed={"configuration": conf, "index": 1, "level": min(below, D("11.2"))})["state"] \
        == arming.ENTRY
    #: the value confirmed above the close: no entry, even when the definition's value now is passed
    h = with_close(T, str(now + D("0.1")))
    assert arming.state(d, reading(T, h=h))["state"] == arming.ENTRY
    assert arming.state(d, reading(T, h=h), sealed={"configuration": conf, "index": 1, "level": above})["state"] \
        == arming.WAITING
    #: another configuration's seal is not this one's
    assert arming.state(d, reading(T, h=h), sealed={"configuration": "other", "index": 1, "level": above})["state"] \
        == arming.ENTRY


def test_the_mobile_families_are_never_sealed():
    for d in (b_doc(), level_doc(kind="b")):
        got = arming.trigger_level(d, reading(CONF + 2 * H), arming.state(d, reading(CONF + 2 * H)))
        assert got["sealed"] is (d["selection"]["criteria"][1]["element"] == "level.condition")


def test_existing_versions_are_unchanged():
    d = b_doc()
    before = copy.deepcopy(d)
    assert doc.validate(d) == [] and d == before and doc.fingerprint(d) == doc.fingerprint(before)
    got = arming.trigger_level(d, reading(CONF + 2 * H))
    assert (got["level"], got["element"]) == (D("11.1"), "m.breakout_high")
    assert cf.read(d)["entry"]["kind"] == "trigger"
