"""THE AUTOMATIC KEY LEVEL (Vincent, 2026-10-27; Playbook v15, option B): ONE strategy breaks a key level without being
written once per period — the engine chooses the reference.

- THE REFERENCES: a period's Open, Previous High and Previous Low, of the periods strictly longer than the setup's
  unit, known at the close judged; a period older than the contract is proven absent by the history's COVERAGE, never
  by its first record alone; one that exists and is not covered is unknown — nothing chosen, never « none »;
- AT EACH ENTRY CLOSE, the confirmation's included: a reference just CROSSED (previous close ≤ L < close; a Short the
  mirror) is the trigger — the highest crossed (a Short: the lowest), equal prices named by the longest period —;
  otherwise the nearest AHEAD is a new wait's level, sealed at Confirm, the only one that counts once authorised;
- THE ORDER KEPT: authorised before, the trader sends the wait at its trigger (existing); confirmed after a fresh
  crossing, the strategy's limit sits on the level crossed — named, shown, sealed and sent at that price — and every
  other trigger's immediate entry keeps today's (at once);
- one proposal per configuration; a restart never makes an old crossing new."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from openinterests.ideas import recommendations as recs
from openinterests.ideas.strategies import arming, document as doc, engine, levels as lv
from tests.test_prepared_entry_identifiable_levels import level_doc, reading as arming_reading
from tests.test_prepared_entry_levels_scenes import pass_at
from tests.test_prepared_entry_waiting_engine import _approve
from tests.test_strategies_arming import BREAK, CONF, H, _k
from tests.test_strategies_hourly_engine import hours, put_in_service, root  # noqa: F401 - fixture

DAY, H4 = 86_400_000, 4 * 3_600_000
W, M = D("11.2"), D("11.5")                      # the scene's Weekly and Monthly previous highs, above its 11.0


def ms(*a) -> int:
    return int(datetime(*a, tzinfo=timezone.utc).timestamp() * 1000)


def key_doc(order=True, **over) -> dict:
    d = level_doc(kind="key")
    if order:
        d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "breakout_level"}
    d["selection"]["criteria"][1].update(over)
    return d


def refs(*xs, why=None):
    """`levels.key_references` replaced by the scene's own references — (value, period, element) —, at every close."""
    got = [(D(str(v)), tf, el, ms(2026, 10, 19)) for v, tf, el in xs]
    return lambda *a, **k: (got, why)


# -- the references, from the levels matrix ---------------------------------------------------------------------------

def _series(first_day: int, at: int, price=D("10")) -> tuple:
    daily = [_k(t, price + 1, price - 1, price) for t in range(first_day, at // DAY * DAY, DAY)]
    four = [_k(t, price + 1, price - 1, price) for t in range(max(first_day, at - 20 * DAY), at // H4 * H4, H4)]
    return daily, four


def test_the_references_are_the_open_and_previous_extremes_of_the_periods_longer_than_the_setup():
    at = ms(2026, 10, 27, 12)
    daily, four = _series(ms(2023, 1, 1), at)
    got, why = lv.key_references(daily, four, at_ms=at, setup_unit="4h")
    assert why is None
    assert {(tf, el) for _v, tf, el, _o in got} == {(tf, el) for tf in ("Daily", "Weekly", "Monthly", "Quarterly", "Yearly")
                                                    for el in ("open", "prev_high", "prev_low")}
    got, _ = lv.key_references(daily, four, at_ms=at, setup_unit="Daily")
    assert {tf for _v, tf, _e, _o in got} == {"Weekly", "Monthly", "Quarterly", "Yearly"}
    got, _ = lv.key_references(daily, four, at_ms=at, setup_unit="1h")
    assert "4H" in {tf for _v, tf, _e, _o in got}


def test_no_period_is_ever_proven_absent_a_history_that_does_not_reach_it_is_unknown():
    """Vincent, 2026-10-27: neither the venue's first candle nor the date a read was asked from establishes a listing,
    and no independent listing fact is recorded — a young market's uncovered period is unknown, nothing chosen."""
    at = ms(2026, 10, 27, 12)
    daily, four = _series(ms(2026, 3, 1), at)                      # first served in March 2026
    assert lv.key_references(daily, four, at_ms=at, setup_unit="4h")[1] == "Yearly · Open unknown · history not covering it"
    daily, four = _series((at - 30 * DAY) // DAY * DAY, at)         # 800 days asked, 30 received
    assert lv.key_references(daily, four, at_ms=at, setup_unit="4h")[1] == \
        "Monthly · Previous High unknown · history not covering it"


def test_a_missing_daily_candle_in_a_window_is_said_never_skipped():
    """The review's case: the year's high on one day — its candle missing, the reference is unknown, its day said."""
    at = ms(2026, 10, 27, 12)
    daily, four = _series(ms(2024, 1, 1), at)
    high = ms(2025, 3, 14)
    daily = [_k(k["t"], 20, 9, 10) if k["t"] == high else k for k in daily]
    got, why = lv.key_references(daily, four, at_ms=at, setup_unit="4h")
    assert why is None and (D("20"), "Yearly", "prev_high") in {(v, tf, el) for v, tf, el, _o in got}
    got, why = lv.key_references([k for k in daily if k["t"] != high], four, at_ms=at, setup_unit="4h")
    assert why == "Daily candle missing on 2025-03-14" and ("Yearly", "prev_high") not in {(tf, el) for _v, tf, el, _o in got}


def test_the_open_s_first_day_must_be_served():
    at = ms(2026, 10, 27, 12)
    daily, four = _series(ms(2024, 1, 1), at)
    gone = [k for k in daily if k["t"] != ms(2026, 10, 1)]          # the Monthly Open's day
    assert lv.key_references(gone, four, at_ms=at, setup_unit="4h")[1] == "Daily candle missing on 2026-10-01"
    #: a period that opened today: its Open is the day's first 4h candle
    four = [k for k in four if k["t"] != ms(2026, 10, 27)]
    assert lv.key_references(daily, four, at_ms=at, setup_unit="4h")[1] == "4h candle missing at 2026-10-27 00:00 UTC"


def test_a_previous_4h_not_served_is_unknown():
    at = ms(2026, 10, 27, 12)
    daily, four = _series(ms(2024, 1, 1), at)
    four = [k for k in four if k["t"] != ms(2026, 10, 27, 4)]
    assert lv.key_references(daily, four, at_ms=at, setup_unit="1h")[1] == "4h candle missing at 2026-10-27 04:00 UTC"


def test_unread_candles_are_unknown():
    _got, why = lv.key_references("1d candles not served", [], at_ms=ms(2026, 10, 27), setup_unit="4h")
    assert why == "1d candles not served"


def test_the_references_are_those_known_at_the_close_judged_the_week_turns_at_its_first_4h_close():
    daily, four = _series(ms(2026, 6, 1), ms(2026, 10, 27))
    hi = {t: D("10") + (t - ms(2026, 6, 1)) // (7 * DAY) for t in range(ms(2026, 6, 1), ms(2026, 10, 27), DAY)}  # a week, a high
    daily = [_k(k["t"], hi[k["t"]] + 2, D("9"), D("10")) for k in daily]
    four = [_k(k["t"], hi[k["t"] // DAY * DAY] + 2, D("9"), D("10")) for k in four]

    def weekly(at):
        got, _ = lv.key_references(daily, four, at_ms=at, setup_unit="Daily")
        return next(v for v, tf, el, _o in got if (tf, el) == ("Weekly", "prev_high"))
    monday = ms(2026, 10, 26)
    assert weekly(monday + 3 * H) == weekly(monday - H)                      # the week turned, no 4h close of it yet
    assert weekly(monday + H4) != weekly(monday - H)                          # its first 4h close: the new reference


# -- the choice at a close ---------------------------------------------------------------------------------------------

def _closes(*cs) -> list:
    return [_k(CONF + i * H, c, c, c) for i, c in enumerate(cs)]


def choose(monkeypatch, closes, *xs, long=True, crossed=True, why=None):
    monkeypatch.setattr(lv, "key_references", refs(*xs, why=why))
    return arming.key_level(arming_reading(CONF), CONF, _closes(*closes), "4h", long, crossed=crossed)


def test_a_reference_just_crossed_is_retained_before_the_next_one_ahead(monkeypatch):
    """The review's case: closes 99 then 101, the Daily high at 100, the Weekly at 110."""
    xs = ((100, "Daily", "prev_high"), (110, "Weekly", "prev_high"))
    k = choose(monkeypatch, (99, 101), *xs)
    assert (k["level"], k["name"], k["crossed"]) == (D("100"), "Daily · Previous High", True)
    k = choose(monkeypatch, (99, 101), *xs, crossed=False)              # a new wait: the nearest ahead, never behind
    assert (k["level"], k["name"], k["crossed"]) == (D("110"), "Weekly · Previous High", False)


def test_several_crossed_at_one_close_the_farthest_a_short_the_lowest(monkeypatch):
    xs = ((100, "Daily", "prev_high"), (105, "Weekly", "open"), (110, "Monthly", "prev_high"))
    assert choose(monkeypatch, (99, 112), *xs)["level"] == D("110")
    assert choose(monkeypatch, (112, 98), *xs, long=False)["level"] == D("100")


def test_equal_prices_are_named_by_the_longest_period(monkeypatch):
    xs = ((110, "Weekly", "prev_high"), (110, "Monthly", "prev_high"), (110, "Daily", "open"))
    assert choose(monkeypatch, (99, 111), *xs)["name"] == "Monthly · Previous High"
    assert choose(monkeypatch, (99, 101), *xs, crossed=False)["name"] == "Monthly · Previous High"


def test_a_short_waits_for_the_nearest_below(monkeypatch):
    xs = ((90, "Weekly", "prev_low"), (95, "Daily", "prev_low"), (120, "Monthly", "prev_high"))
    k = choose(monkeypatch, (101, 100), *xs, long=False, crossed=False)
    assert (k["level"], k["name"]) == (D("95"), "Daily · Previous Low")


def test_none_ahead_only_when_every_reference_is_known_unknown_otherwise(monkeypatch):
    assert choose(monkeypatch, (99, 101), (90, "Weekly", "prev_low")) == {"why": "no key level above", "unknown": False}
    k = choose(monkeypatch, (99, 101), (110, "Weekly", "prev_high"), why="Yearly · Previous High unknown · history not covering it")
    assert k == {"why": "Yearly · Previous High unknown · history not covering it", "unknown": True}


def test_a_key_level_is_an_entry_trigger_naming_nothing_else():
    assert doc.validate(key_doc()) == []
    d = key_doc()
    d["selection"]["criteria"][1]["params"]["period"] = "Weekly"
    assert any("the engine chooses it" in e for e in doc.validate(d))
    d = key_doc(role="context")
    assert any("Entry trigger" in e for e in doc.validate(d))


# -- the armed configuration -------------------------------------------------------------------------------------------

def with_closes(T, *tail) -> list:
    """The arming scene's 1h candles to T, its last closed ones closing at `tail`."""
    from tests.test_strategies_arming import hourly
    h = hourly(T, breakout=False)
    for j, c in enumerate(reversed(tail)):
        h[-2 - j] = _k(h[-2 - j]["t"], max(D(str(c)), D("11.1")), D("10.9"), c, D("11.0"))
    return h


def test_the_confirmation_close_may_be_the_crossing_for_this_kind_alone(monkeypatch):
    monkeypatch.setattr(lv, "key_references", refs((11.2, "Weekly", "prev_high")))
    r = arming_reading(CONF, h=with_closes(CONF, "11.0", "11.3"))
    assert arming.state(key_doc(), r)["state"] == arming.ENTRY
    assert arming.state(level_doc(kind="period", period="Weekly", level="prev_high"), r)["reasons"] == [
        "no entry close after the confirmation yet"]                     # every other trigger: strictly after


def test_once_authorised_the_sealed_level_is_the_only_one_that_counts(monkeypatch):
    monkeypatch.setattr(lv, "key_references", refs((11.2, "Weekly", "prev_high"), (11.5, "Monthly", "prev_high")))
    d, T = key_doc(), CONF + 3 * H
    conf = arming.state(d, arming_reading(T))["configuration"]["id"]
    sealed = {"configuration": conf, "index": 1, "level": "11.5"}
    crossing_another = arming_reading(T, h=with_closes(T, "11.0", "11.3"))   # 11.2 crossed, 11.5 not
    assert arming.state(d, crossing_another)["state"] == arming.ENTRY       # unauthorised: the crossing is the trigger
    assert arming.state(d, crossing_another, sealed=sealed)["state"] == arming.WAITING
    assert arming.state(d, arming_reading(T, h=with_closes(T, "11.0", "11.6")), sealed=sealed)["state"] == arming.ENTRY


def test_a_new_wait_never_retains_a_level_the_price_is_already_beyond(monkeypatch):
    """A crossing judged while the configuration still waits (its Context failing at that close): the wait written
    then takes the nearest ahead, never the level just crossed — an old crossing could otherwise send later."""
    monkeypatch.setattr(lv, "key_references", refs((11.2, "Weekly", "prev_high"), (11.5, "Monthly", "prev_high")))
    T = CONF + 3 * H
    r = arming_reading(T, h=with_closes(T, "11.0", "11.3"))
    got = arming.trigger_level(key_doc(), r, {"state": arming.WAITING})
    assert (got["level"], got["crossed"]) == (D("11.5"), False)
    assert arming.trigger_level(key_doc(), r, {"state": arming.ENTRY})["level"] == D("11.2")


# -- end to end on the engine ------------------------------------------------------------------------------------------

def scene(monkeypatch, root, d=None, at=lambda T: ((W, "Weekly", "prev_high"), (M, "Monthly", "prev_high"))):
    monkeypatch.setattr(lv, "key_references", lambda daily, four, *, at_ms, setup_unit:
                        ([(D(str(v)), tf, el, ms(2026, 10, 19)) for v, tf, el in at(at_ms)], None))
    put_in_service(root, d=d or key_doc())


def test_ahead_it_prepares_crossed_unauthorised_it_proposes_the_limit_on_the_level_crossed(root, tmp_path_factory, monkeypatch):
    approval = tmp_path_factory.mktemp("approval")
    scene(monkeypatch, root)
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    assert (D(w["waiting"]["level"]), w["waiting"]["sealed"]) == (W, True)
    assert w["waiting"]["words"] == "1H close > Weekly high of 19 Oct" and w["order"]["price"] == "11.2"
    out = pass_at(root, BREAK, approval=approval)                            # 11.0 → 11.3: 11.2 crossed, unauthorised
    assert out["issued"] == 1
    [r] = engine.recommendations(root)
    assert r["order"] == {"kind": "limit", "price": "11.2",
                          "level": {"name": "Weekly · Previous High", "words": "Weekly high of 19 Oct", "value": "11.2",
                                    "origin_ms": ms(2026, 10, 19), "period": "Weekly", "part": "prev_high"}}
    assert {"price": 11.2, "title": "Weekly high of 19 Oct", "timeframe": "1h", "kind": "trigger"} in r["trigger"]["named"]
    [w] = recs.waiting(root)
    assert w["status"] == "ended"


def test_the_level_shown_is_the_level_confirmed_and_sent(root, tmp_path_factory, monkeypatch):
    from openinterests.notify import recommendations as rt
    from openinterests.notify import momentum_texts as telegram
    from openinterests.app import trade_view
    from tests.profile_scene import set_profile
    approval = tmp_path_factory.mktemp("approval")
    scene(monkeypatch, root)
    set_profile(root, "500")
    pass_at(root, CONF, approval=approval)
    pass_at(root, BREAK, approval=approval)
    [r] = engine.recommendations(root)
    fiche = recs.as_fiche(r)
    assert trade_view.level_tail(fiche["limit_order"]) == " · Weekly high of 19 Oct"
    n = telegram.numbers(fiche, price=(D("11.2"), BREAK))
    assert "Entry <b>11.200</b> · limit · Weekly high of 19 Oct" in telegram.prepared_lines(fiche, n)[0]
    sheet, why = rt.testnet_proposal(r, 1, BREAK // 1000 + 60, account="0x" + "1" * 40, sz_decimals=2, root=root)
    assert why == "" and sheet["limit_px"] == 11.2 and sheet["order"] == "limit"
    assert "at 11.2 on the Weekly high of 19 Oct," in sheet["order_type"]


def test_authorised_before_the_crossing_the_trader_sends_the_wait_and_nothing_else_is_proposed(root, tmp_path_factory, monkeypatch):
    approval = tmp_path_factory.mktemp("approval")
    scene(monkeypatch, root)
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    _approve(approval, w["id"])
    out = pass_at(root, BREAK, approval=approval)
    assert out["issued"] == 0 and "authorised before the trigger" in out["not_issued"]["pullback"]["AVAX"]
    [w] = recs.waiting(root)
    assert [e["close_ms"] for e in w["events"] if e["kind"] == "triggered"] == [BREAK]


def test_a_level_crossed_after_another_was_authorised_neither_triggers_nor_replaces_it(root, tmp_path_factory, monkeypatch):
    approval = tmp_path_factory.mktemp("approval")
    #: at the confirmation only the Monthly 11.5 is ahead; a Weekly 11.2 appears afterwards
    scene(monkeypatch, root, at=lambda T: ((M, "Monthly", "prev_high"),) + (((W, "Weekly", "prev_high"),) if T > CONF else ()))
    pass_at(root, CONF, approval=approval)
    [w] = recs.waiting(root)
    assert D(w["waiting"]["level"]) == M
    _approve(approval, w["id"])
    ups = (BREAK - H, BREAK)                                                   # 11.3 crosses 11.2, then 11.6 crosses 11.5
    out = pass_at(root, BREAK, approval=approval, hs=hours(BREAK, ups=ups))
    assert out["issued"] == 0 and engine.recommendations(root) == []
    [w] = recs.waiting(root)
    assert D(w["waiting"]["level"]) == M and not [e for e in w["events"] if e["kind"] == "triggered"]
    pass_at(root, BREAK + H, approval=approval, hs=hours(BREAK + H, ups=ups))
    [w] = recs.waiting(root)
    assert [e["close_ms"] for e in w["events"] if e["kind"] == "triggered"] == [BREAK + H]


def test_one_proposal_per_setup_a_restart_never_makes_an_old_crossing_new(root, tmp_path_factory, monkeypatch):
    approval = tmp_path_factory.mktemp("approval")
    scene(monkeypatch, root, at=lambda T: ((W, "Weekly", "prev_high"),) + (((D("11.25"), "Daily", "open"),) if T > BREAK else ()))
    pass_at(root, CONF, approval=approval)
    pass_at(root, BREAK, approval=approval)
    pass_at(root, BREAK, approval=approval)                                   # the same close again: a restart
    for T in range(BREAK + H, BREAK + 4 * H, H):                               # 11.3 stays: no close crosses again
        pass_at(root, T, approval=approval)
    assert len(engine.recommendations(root)) == 1


def test_unknown_references_prepare_nothing_and_say_why(root, tmp_path_factory, monkeypatch):
    approval = tmp_path_factory.mktemp("approval")
    monkeypatch.setattr(lv, "key_references", refs((11.2, "Weekly", "prev_high"),
                                                   why="Yearly · Previous High unknown · history not covering it"))
    put_in_service(root, d=key_doc())
    out = pass_at(root, CONF, approval=approval)
    assert recs.waiting(root) == [] and engine.recommendations(root) == []
    assert "Yearly · Previous High unknown" in out["not_issued"]["pullback"]["AVAX"]


def test_nothing_ahead_and_every_reference_known_no_key_level_above(root, tmp_path_factory, monkeypatch):
    approval = tmp_path_factory.mktemp("approval")
    monkeypatch.setattr(lv, "key_references", refs((10.5, "Weekly", "prev_low")))
    put_in_service(root, d=key_doc())
    out = pass_at(root, CONF, approval=approval)
    assert recs.waiting(root) == [] and "no key level above" in out["not_issued"]["pullback"]["AVAX"]


def test_at_once_the_order_type_is_kept_after_a_fresh_crossing(root, tmp_path_factory, monkeypatch):
    approval = tmp_path_factory.mktemp("approval")
    scene(monkeypatch, root, d=key_doc(order=False))
    pass_at(root, CONF, approval=approval)
    pass_at(root, BREAK, approval=approval)
    [r] = engine.recommendations(root)
    assert "order" not in r                                                   # at once, within its caps: today's


@pytest.mark.parametrize("params", [{"kind": "b"}, {"kind": "period", "period": "Weekly", "level": "prev_high"},
                                    {"kind": "pivot", "side": "high", "strength": "2"}])
def test_every_existing_trigger_keeps_no_order_on_its_immediate_entry(root, tmp_path_factory, monkeypatch, params):
    """Only the new kind gets the limit after a fresh crossing; B, a period level and a pivot keep today's."""
    from tests.test_prepared_entry_levels_scenes import pivoted
    approval = tmp_path_factory.mktemp("approval")
    d = level_doc(**params)
    d["result"]["composition"]["entry"]["order"] = {"kind": "limit", "price": "breakout_level"}
    put_in_service(root, d=d)
    for T in range(CONF, BREAK + 3 * H, H):
        pass_at(root, T, approval=approval, hs=pivoted(T) if params["kind"] == "pivot" else hours(T, ups=(BREAK - H, BREAK + H)))
    assert all("order" not in r for r in engine.recommendations(root))


def test_the_real_reading_of_a_young_market_is_unknown_never_no_key_level(root, tmp_path_factory):
    """No reference replaced: the engine's own reading of the scene, whose Daily history does not reach the previous
    year — unknown, its reason said, no wait and no proposal, never « no key level »."""
    approval = tmp_path_factory.mktemp("approval")
    put_in_service(root, d=key_doc())
    out = pass_at(root, CONF, approval=approval)
    said = out["not_issued"]["pullback"]["AVAX"]
    assert "unknown · history not covering it" in said and "no key level" not in said
    assert recs.waiting(root) == [] and engine.recommendations(root) == []
