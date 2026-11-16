"""OPPORTUNITY RECAPS AT CHOSEN TIMES (Notifications framing, reviews 40-notifications rev 2.1; GO Vincent 2026-10-29):
« At each close » is today's list, message for message; « At chosen times » sends at most one recap per slot — never a
duplicate, never a burst, never an expired or undecidable opportunity, never an empty message — its close included
within its window, Paris days and clocks, a strategy left out never listed and never deactivated."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest

from openinterests.research import recaps
from tests.test_recommendations_telegram import ETH, SOL, Scene, a_short
from tests.account_scene import mine

H, M = 3_600_000, 60_000
CLOSE = "2026-10-10T12:00:00.000Z"                     # 14:00 Paris, Saturday


def at(hm: str, day="2026-10-10") -> int:
    """Seconds at `hm` Paris on `day`."""
    return recaps.instant(date.fromisoformat(day), hm) // 1000


def prefs(s, at_s, **kw):
    recaps.write(s.root, dict({"mode": "times", "times": ["17:00"]}, **kw), at_ms=at_s * 1000)


def sent(s):
    return [m["text"] for m in s.double.envoyes.values()]


def pass_done(s, close_ms):
    with (s.root / "recommendations" / "closes.jsonl").open("a") as f:
        f.write(json.dumps({"close_ms": close_ms, "status": "done"}) + "\n")


def run_at(s, hm, day="2026-10-10"):
    s.t = at(hm, day)
    return s.run()


def test_at_each_close_is_today_s_list_message_for_message(tmp_path):
    a, b = Scene(tmp_path / "a", SOL, ETH, scan=False), Scene(tmp_path / "b", SOL, ETH, scan=False)
    recaps.write(b.root, {"mode": "close", "times": ["08:00"]}, at_ms=0)
    a.run(), b.run()
    assert sent(a) == sent(b) and sent(a)[0].startswith("<b>Close · 14:00 Paris</b>")


def test_a_recap_at_its_time_waits_for_its_close_s_pass_and_is_sent_once(tmp_path):
    """Close 15:00 UTC (17:00 Paris), its pass recorded at 17:02: the 17:00 recap leaves at 17:02 — once."""
    s = Scene(tmp_path, SOL, ETH, scan=False)
    prefs(s, at("12:00"))
    for hm in ("16:58", "17:00", "17:01"):
        run_at(s, hm)
    assert sent(s) == []
    pass_done(s, at("17:00") * 1000)
    run_at(s, "17:02")
    [text] = sent(s)
    assert text.splitlines()[:2] == ["<b>Recap · 17:00 Paris</b>", "⏰ Valid until <b>Sun 11 Oct, 14:00</b>"]
    for hm in ("17:03", "17:30", "18:00"):
        run_at(s, hm)
    assert len(sent(s)) == 1
    s.open("SOL")                                                          # the recap's button opens its card
    assert len(sent(s)) == 2 and "SOL" in sent(s)[1]


def test_a_close_s_recommendation_after_the_window_waits_for_the_next_slot(tmp_path):
    """No pass by 17:10: the 17:00 recap leaves at 17:10 with what is there; one produced at 17:11 goes to 18:00."""
    s = Scene(tmp_path, SOL, scan=False)
    prefs(s, at("12:00"), times=["17:00", "18:00"])
    run_at(s, "17:09")
    assert sent(s) == []
    run_at(s, "17:10")
    assert len(sent(s)) == 1 and "SOL" in sent(s)[0] and "ETH" not in sent(s)[0]
    late = dict(ETH, issued_at="2026-10-10T15:11:00.000Z", close="2026-10-10T15:00:00.000Z")
    (s.root / "recommendations" / f"{late['id']}.json").write_text(json.dumps(late))
    run_at(s, "17:11")
    assert len(sent(s)) == 1                                               # never a second 17:00 recap
    pass_done(s, at("18:00") * 1000)
    run_at(s, "18:01")
    assert len(sent(s)) == 2 and "ETH" in sent(s)[1] and "Recap · 18:00 Paris" in sent(s)[1]


def test_never_expired_never_empty(tmp_path):
    gone = dict(SOL, valid_until_ms=at("16:00") * 1000)
    s = Scene(tmp_path, gone, scan=False)
    prefs(s, at("12:00"), times=["17:30"])
    run_at(s, "17:30")
    assert sent(s) == [] and recaps.done(s.root)["2026-10-10 17:30"]["sent"] is False


def test_only_what_the_trade_page_lets_decide(tmp_path):
    """A market whose page says « stale data » (its candles kept before the last 4h close) waits for the next slot."""
    from openinterests.research.momentum_breakout import chart
    s = Scene(tmp_path, SOL, ETH, scan=False)
    prefs(s, at("12:00"), times=["17:30", "18:30"])
    old = at("17:30") * 1000 // (4 * H) * (4 * H) - 4 * H
    chart.save_candles(s.root, {"SOL": [{"t": old - 4 * H, "o": "1", "h": "1", "l": "1", "c": "1"}]}, close_ms=old)
    run_at(s, "17:30")
    assert "ETH" in sent(s)[0] and "SOL" not in sent(s)[0]
    last = at("18:30") * 1000 // (4 * H) * (4 * H)
    chart.save_candles(s.root, {"SOL": [{"t": last - 4 * H, "o": "1", "h": "1", "l": "1", "c": "1"}]}, close_ms=last)
    run_at(s, "18:30")
    assert "SOL" in sent(s)[1]


def test_deadlines_per_strategy_when_they_differ(tmp_path):
    soon = a_short("ETH", "2521.4", "2551.2", "2461.8", "0.1678", "5.00")
    soon.update(valid_until_ms=at("21:00") * 1000)
    s = Scene(tmp_path, SOL, soon, scan=False)
    prefs(s, at("12:00"), times=["17:30"])
    run_at(s, "17:30")
    lines = sent(s)[0].splitlines()
    assert lines[0] == "<b>Recap · 17:30 Paris</b>" and not any("Valid until" in x for x in lines)
    assert "<b>Divergence fade · Short</b> · until 21:00" in lines and "<b>Ttttt · Long</b> · until Sun 14:00" in lines


def test_missed_slots_give_one_recap_and_none_past_the_grace(tmp_path):
    s = Scene(tmp_path, SOL, scan=False)
    prefs(s, at("12:00"), times=["17:15", "17:20"])
    run_at(s, "17:25")
    run_at(s, "17:40")
    assert [t.splitlines()[0] for t in sent(s)] == ["<b>Recap · 17:20 Paris</b>"]
    late = Scene(tmp_path / "late", SOL, scan=False)
    prefs(late, at("12:00"), times=["17:15"])
    run_at(late, "17:46")
    assert sent(late) == []


def test_a_time_saved_after_it_passed_and_a_time_put_back_never_fire_again_that_day(tmp_path):
    s = Scene(tmp_path, SOL, scan=False)
    prefs(s, at("17:31"), times=["17:15"])
    run_at(s, "17:35")
    assert sent(s) == []
    s2 = Scene(tmp_path / "back", SOL, scan=False)
    prefs(s2, at("12:00"), times=["17:15"])
    run_at(s2, "17:15")
    prefs(s2, at("17:20"), times=["17:25"])
    prefs(s2, at("17:21"), times=["17:15", "17:25"])
    run_at(s2, "17:25")
    assert [t.splitlines()[0] for t in sent(s2)] == ["<b>Recap · 17:15 Paris</b>"]   # 17:25: nothing new to decide


def test_an_unselected_day_sends_nothing(tmp_path):
    s = Scene(tmp_path, SOL, scan=False)
    prefs(s, at("12:00"), times=["17:15"], days=["Mon", "Tue", "Wed", "Thu", "Fri"])
    run_at(s, "17:15")                                                    # Saturday
    assert sent(s) == []


def former_left_out(root, *ids, **prefs):
    """A per-strategy « In recaps » list saved before 2026-11-14, as `profile.json` holds it."""
    (mine(root) / "profile.json").write_text(json.dumps({"notifications": dict({"mode": "close"}, **prefs,
                                                                         excluded=list(ids))}))


def test_a_former_left_out_list_is_no_longer_read_and_keeps_its_activation(tmp_path):
    """Was « a strategy left out is never listed »: the per-strategy switch is gone (ONE FOLLOW SETTING, Vincent
    2026-11-14), a list saved before is no longer read — every strategy in the recaps
    by the global preference, its activation untouched."""
    eth = a_short("ETH", "2521.4", "2551.2", "2461.8", "0.1678", "5.00")
    s = Scene(tmp_path, SOL, eth, scan=False)
    act = s.root / "strategies" / "activations.jsonl"
    act.parent.mkdir(parents=True, exist_ok=True)
    act.write_text('{"event": "activated", "strategy": "fade"}\n')
    former_left_out(s.root, "fade")
    s.run()
    assert "Divergence fade" in sent(s)[0] and "Ttttt" in sent(s)[0]
    assert act.read_text() == '{"event": "activated", "strategy": "fade"}\n'


def test_a_builder_scan_is_sent_at_once_at_chosen_times(tmp_path):
    s = Scene(tmp_path, SOL, ETH)                                         # a scan
    prefs(s, at("12:00"))
    s.run()
    assert sent(s)[0].startswith("<b>Scan")


def test_back_to_each_close_sends_what_was_held_as_one_list(tmp_path):
    later = dict(ETH, id="ttttt--ETH-2", close="2026-10-10T16:00:00.000Z", issued_at="2026-10-10T16:01:00.000Z")
    s = Scene(tmp_path, SOL, later, scan=False)
    prefs(s, at("12:00"), times=["23:00"])
    run_at(s, "18:02")
    assert sent(s) == []
    recaps.write(s.root, {"mode": "close"}, at_ms=at("18:05") * 1000)
    run_at(s, "18:06")
    assert len(sent(s)) == 1 and "SOL" in sent(s)[0] and "ETH" in sent(s)[0]


def test_a_week_minute_by_minute_one_recap_per_slot(tmp_path):
    """Mon–Fri at 08:00, 13:00, 18:00 — their closes' passes at +2 min —, on Wednesday 13:00 removed and 07:00
    added after it passed: each slot once, at its close's pass, nothing on the weekend, never two in one minute."""
    p = dict(recaps.clean({"mode": "times", "times": ["08:00", "13:00", "18:00"],
                           "days": ["Mon", "Tue", "Wed", "Thu", "Fri"]}), set_at_ms=0)
    done, fired = set(), []
    t = recaps.instant(date(2026, 10, 12), "00:00")                       # Monday
    for minute in range(7 * 24 * 60):
        now = t + minute * M
        if now == recaps.instant(date(2026, 10, 14), "10:00"):
            p = dict(recaps.clean({"mode": "times", "times": ["07:00", "08:00", "18:00"], "days": p["days"]}),
                     set_at_ms=now)
        slot = recaps.due(p, now_ms=now, done_keys=done, pass_done=lambda c, now=now: now >= c + 2 * M)
        if slot:
            done.update([slot["key"], *slot["earlier"]])
            fired.append((slot["key"], (now - slot["at_ms"]) // M))
    assert len(fired) == 14 and len({k for k, _ in fired}) == 14 and {d for _, d in fired} == {2}
    assert ("2026-10-14 13:00", 2) not in fired and ("2026-10-14 07:00", 2) not in fired
    assert not any(k.startswith(("2026-10-17", "2026-10-18")) for k, _ in fired)


@pytest.mark.parametrize("day,hm,utc", [("2026-03-29", "02:30", "2026-03-29T01:00"),   # skipped: 03:00 CEST
                                        ("2026-10-25", "02:30", "2026-10-25T00:30"),   # repeated: the first
                                        ("2026-10-26", "00:30", "2026-10-25T23:30")])  # a Paris day, not UTC's
def test_paris_clocks_and_days(day, hm, utc):
    got = datetime.fromtimestamp(recaps.instant(date.fromisoformat(day), hm) / 1000, timezone.utc)
    assert got.strftime("%Y-%m-%dT%H:%M") == utc


def test_the_preference_s_words_and_bounds():
    assert recaps.summary(recaps.clean({"mode": "times", "times": ["18:00", "08:00", "13:00"],
                                        "days": ["Mon", "Tue", "Wed", "Thu", "Fri"]})) == \
        "Up to 3 recaps a day · Mon–Fri · 08:00, 13:00, 18:00 · Paris"
    assert recaps.summary(recaps.clean({"mode": "times", "times": ["08:00"]})) == "Up to 1 recap a day · 08:00 · Paris"
    assert recaps.summary(recaps.DEFAULT) == "After each close · every day · Paris"
    for bad in ({"mode": "times", "times": []}, {"mode": "times", "times": ["08:03"]},
                {"mode": "times", "times": [f"{h:02d}:00" for h in range(13)]},
                {"mode": "times", "times": ["08:00"], "days": ["Xyz"]}, {"mode": "never"}):
        with pytest.raises(ValueError):
            recaps.clean(bad)


def test_a_recap_carries_watching_s_changes_since_the_previous_recap(tmp_path):
    """As a close's list carries its close's (rec-list*), a recap carries Watching's changes from the closes since the
    previous recap, each configuration in its last state; the next recap, only the newer ones."""
    from tests.test_swing_watching_changed import cycle
    s = Scene(tmp_path, SOL, scan=False)
    prefs(s, at("12:00"), times=["16:30", "18:30"])
    cycle(s.root, (CLOSE, "AAVE", "armed"), ("2026-10-10T13:00:00.000Z", "SUI", "armed"),
          ("2026-10-10T14:00:00.000Z", "SUI", "invalidated"), ("2026-10-10T15:00:00.000Z", "DOGE", "armed"))
    run_at(s, "16:30")
    assert sent(s)[0].split("\n\n")[-2].splitlines() == ["<b>Watching</b>", "AAVE · ttttt · armed",
                                                         "SUI · ttttt · invalidated"]
    later = dict(ETH, close="2026-10-10T15:00:00.000Z")
    (s.root / "recommendations" / f"{later['id']}.json").write_text(json.dumps(later))
    run_at(s, "18:30")
    assert sent(s)[1].split("\n\n")[-2].splitlines() == ["<b>Watching</b>", "DOGE · ttttt · armed"]


def _armed(root, close, coin, strategy, what="armed"):
    """A Watching change, through the arming log's own writer."""
    from openinterests.research.strategies import armed
    armed._note(root, [{"close_ms": _ms_of(close),
                        "close": close, "strategy": strategy, "version": 1, "coin": coin, "configuration": "c",
                        "event": what}])


def _ms_of(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)


def test_a_former_left_out_list_hides_nothing_in_a_recap_watching_included(tmp_path):
    """Was « a strategy left out is nowhere in a recap »: the switch is gone (ONE FOLLOW SETTING, Vincent
    2026-11-14), the former list no longer read — its Watching changes are said with the others'."""
    s = Scene(tmp_path, SOL, scan=False)
    former_left_out(s.root, "fade", mode="times", times=["17:30"], set_at_ms=at("12:00") * 1000)
    _armed(s.root, CLOSE, "AAVE", "fade")
    _armed(s.root, CLOSE, "TIA", "ttttt")
    run_at(s, "17:30")
    [text] = sent(s)
    assert "SOL" in text and "TIA · ttttt · armed" in text and "AAVE" in text


def test_the_window_is_the_recommendation_s_production_time_never_the_notifier_s_pass(tmp_path):
    """No pass of the notifier until 17:12: produced at 17:11 for the 17:00 close, it waits for 18:00; produced at
    17:09, it is the 17:00 recap's."""
    late = dict(SOL, close="2026-10-10T15:00:00.000Z", issued_at="2026-10-10T15:11:00.000Z")
    s = Scene(tmp_path, late, scan=False)
    prefs(s, at("12:00"), times=["17:00", "18:00"])
    run_at(s, "17:12")
    assert sent(s) == []
    pass_done(s, at("18:00") * 1000)
    run_at(s, "18:01")
    assert [t.splitlines()[0] for t in sent(s)] == ["<b>Recap · 18:00 Paris</b>"] and "SOL" in sent(s)[0]
    on_time = dict(SOL, close="2026-10-10T15:00:00.000Z", issued_at="2026-10-10T15:09:00.000Z")
    s2 = Scene(tmp_path / "on-time", on_time, scan=False)
    prefs(s2, at("12:00"), times=["17:00", "18:00"])
    run_at(s2, "17:12")
    assert [t.splitlines()[0] for t in sent(s2)] == ["<b>Recap · 17:00 Paris</b>"] and "SOL" in sent(s2)[0]


def test_a_slot_with_only_a_wait_armed_sends_its_watching_line(tmp_path):
    """Nothing to decide, a configuration armed — a wait to authorise — since the last recap: one recap, its Watching
    line, no deadline, no button."""
    s = Scene(tmp_path, scan=False)
    prefs(s, at("12:00"), times=["18:30"])
    _armed(s.root, "2026-10-10T16:00:00.000Z", "COINC", "ttttt")
    run_at(s, "18:30")
    [m] = s.double.envoyes.values()
    assert m["text"].splitlines()[:3] == ["<b>Recap · 18:30 Paris</b>", "", "<b>Watching</b>"]
    assert "COINC · ttttt · armed" in m["text"] and "Valid until" not in m["text"] and not m.get("reply_markup")
    run_at(s, "18:45")
    assert len(sent(s)) == 1


def test_at_each_close_watching_alone_is_said_too(tmp_path):
    """Inverted (Vincent, 2026-10-30, « watching-alone »): at each close, Watching's changes with nothing to decide are
    said, in the recaps' own message (tests/test_watching_alone_at_close.py)."""
    s = Scene(tmp_path, scan=False)
    _armed(s.root, "2026-10-10T14:00:00.000Z", "COINC", "ttttt")
    s.run()
    assert len(sent(s)) == 1 and "COINC · ttttt · armed" in sent(s)[0]