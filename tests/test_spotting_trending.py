"""THE HOME'S « TRENDING », THE RULE ALONE (framing 109-spotting): what Vincent validated, given again by the served code
from what the rule is given at the three closes he saw (`tests/fixtures/spotting/`)."""
from __future__ import annotations

import gzip
import json
import statistics
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from openinterests.spotting import trending as tr

H, DAY = tr.H, tr.DAY
SCENES = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "spotting" / "scan-scenes.json.gz").read_bytes()))


def ms(text: str) -> int:
    return int(datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp() * 1000)


def _level(raw: "dict | None", hour: dict) -> "dict | None":
    """A level of the fixture as the module keeps one. The fixture's price is the text shown."""
    if raw is None:
        return None
    word, rest = raw["words"].split(" ", 1)
    text = raw["price"].removeprefix("at ").lstrip("$").replace(",", "")
    names = {v: k for k, v in tr.LEVEL_NAMES.items()}
    if rest in names:
        over = {"Broke": rest.endswith("High"), "Reclaimed": True, "Lost": False, "Swept": rest.endswith("Low")}[word]
        return {"words": raw["words"], "price": text, "x": float(text), "over": over, "name": names[rest]}
    return {"words": f"{word} {rest.split(' ', 1)[1]}", "price": text, "x": float(text), "name": None,
            "over": None if word == "Hit" else hour["c"] > hour["o"]}


def scene(name: str, cls: str) -> dict:
    out = {}
    for coin, m in SCENES[name]["classes"][cls].items():
        hours = []
        for h in m["hours"]:
            now = list(h.get("now") or [None] * 7)
            now[tr.OI], now[tr.FUNDING] = h["oi_pct"], h["funding"]
            usual = h["before"][tr.VOLUME] if "before" in h else None
            hours.append({"t": h["t"], "o": h["o"], "c": h["c"], "now": now, "z": h["z"], "oi_from": h["oi_from"],
                          "times": now[tr.VOLUME] / statistics.fmean(usual) if usual else None,
                          "level": _level(h["level"], h)})
        out[coin] = {"day_usd": m["day_usd"], "now": m["now"], "oi_now": m["oi_now"], "rsi": m["rsi"], "hours": hours}
    return out


@pytest.mark.parametrize("cls", tr.CLASSES)
@pytest.mark.parametrize("name", sorted(SCENES))
def test_the_three_scenes_give_the_rows_vincent_validated_texts_included(name, cls):
    got = tr.ranked(cls, scene(name, cls), SCENES[name]["see_ms"])
    assert [r["coin"] for r in got] == [r["coin"] for r in SCENES[name]["expected"][cls]]
    assert got == SCENES[name]["expected"][cls]


@pytest.mark.parametrize("name", sorted(SCENES))
def test_the_scenes_z_are_found_from_the_same_hours_before(name):
    n = 0
    for markets in SCENES[name]["classes"].values():
        for m in markets.values():
            for h in m["hours"]:
                for i in tr.FIGURES if "before" in h else ():
                    got, want = tr.z(i, h["now"][i], h["before"][i]), h["z"][i]
                    assert (got is None) == (want is None) and (got is None or abs(got - want) < 1e-4)
                    n += 1
    assert n == 140


@pytest.mark.parametrize("name", sorted(SCENES))
def test_a_level_still_true_is_told_as_the_scenes_told_it(name):
    see = SCENES[name]["see_ms"]
    for cls in tr.CLASSES:
        for coin, m in SCENES[name]["classes"][cls].items():
            for h in m["hours"]:
                if h["level"]:
                    assert tr.holds(_level(h["level"], h), h["t"], m["now"], see) == h["level"]["still"], (coin, h["level"])


# -- the same hours before -------------------------------------------------------------------------------------------------

def test_tradfi_s_same_hour_is_new_york_s_across_the_clock_change_and_its_days_are_of_one_kind():
    """New York moves its clock on 14 March 2027: its open is 14:30 UTC before, 13:30 after. Presidents' Day (15 February)
    is a closed day, among the weekends. Crypto trades every day, by UTC."""
    monday = ms("2027-03-15 14:00")                                     # the hour of the open, 09:00 to 10:00 in New York
    got = tr.same_hours("TradFi", monday)
    assert got[:2] == (ms("2027-03-12 15:00"), ms("2027-03-11 15:00"))
    assert ms("2027-02-15 15:00") not in got and ms("2027-02-16 15:00") in got
    closed = tr.same_hours("TradFi", ms("2027-02-20 15:00"))
    assert closed[:3] == (ms("2027-02-15 15:00"), ms("2027-02-14 15:00"), ms("2027-02-13 15:00"))
    assert tr.same_hours("Crypto", monday)[:3] == (ms("2027-03-14 14:00"), ms("2027-03-13 14:00"), ms("2027-03-12 14:00"))


def test_a_z_is_told_from_ten_values_the_hour_itself_included():
    assert tr.z(tr.PRICE, 3.0, [1.0, -1.0] * 4) is None                 # nine values
    assert tr.z(tr.PRICE, 3.0, [1.0, -1.0] * 4 + [0.0]) == pytest.approx(2.7 / 1.61 ** .5)
    assert tr.z(tr.PRICE, None, [1.0] * 19) is None and tr.z(tr.PRICE, 1.0, [1.0] * 19) is None
    #: AN OPEN INTEREST THAT NEVER MOVES IS NOT UNUSUAL AT 0.05 %: its deviation never under 0.1 %
    assert abs(tr.z(tr.OI, 0.05, [0.0] * 19)) < 1


# -- the level of an hour ----------------------------------------------------------------------------------------------------

DAY0 = ms("2026-12-16 00:00")                                           # a Wednesday


def _daily():
    """Yesterday 90 to 110, the days before 50 to 200: only yesterday's levels are near."""
    out = [{"t": DAY0 - i * DAY, "o": Decimal(100), "h": Decimal(200), "l": Decimal(50), "c": Decimal(100),
            "v": Decimal(1)} for i in range(60, 1, -1)]
    return out + [dict(out[-1], t=DAY0 - DAY, h=Decimal(110), l=Decimal(90))]


def _hours(*bars) -> dict:
    """1h candles from midnight, each `(o, h, l, c)`."""
    return {DAY0 + i * H: {"t": DAY0 + i * H, "v": Decimal(1), **{k: Decimal(str(x)) for k, x in zip("ohlc", b)}}
            for i, b in enumerate(bars)}


@pytest.mark.parametrize("last, words, over", [
    ((109, 112, 108, 111), "Broke Prev day High", True),
    ((109, 112, 108, 108.5), "Swept Prev day High", False),
    ((91, 92, 88, 89), "Broke Prev day Low", False),
    ((91, 92, 88, 91.5), "Swept Prev day Low", True),
    ((100, 105, 99, 101), None, None)])
def test_an_hour_s_level_is_named_as_it_was_crossed_and_from_where(last, words, over):
    flat = (100, 101, 99, 100)
    candles = _hours(flat, flat, last)
    got = tr.level_of(candles, _daily(), None, DAY0 + 3 * H)
    assert (got and (got["words"], got["over"])) == (words and (words, over))


def test_a_level_crossed_back_is_reclaimed_or_lost_and_only_the_first_sweep_of_a_day_is_one():
    flat = (100, 101, 99, 100)
    out = _hours(flat, (100, 113, 100, 112), (112, 113, 105, 106))
    assert tr.level_of(out, _daily(), None, DAY0 + 3 * H)["words"] == "Lost Prev day High"
    under = _hours(flat, (100, 100, 87, 88), (88, 96, 87, 95))
    assert tr.level_of(under, _daily(), None, DAY0 + 3 * H)["words"] == "Reclaimed Prev day Low"
    twice = _hours(flat, (109, 112, 108, 108.5), (109, 112, 108, 108.5))
    assert tr.level_of(twice, _daily(), None, DAY0 + 2 * H)["words"] == "Swept Prev day High"
    assert tr.level_of(twice, _daily(), None, DAY0 + 3 * H) is None


def test_without_a_level_of_the_days_the_wall_the_hour_went_through_whole_is_said_the_largest():
    candles = _hours((100, 101, 99, 100), (100, 106, 99, 105))
    levels = {"wall_above": {"price": 102.5, "low": 102.0, "high": 103.0, "usd": 2e6},
              "liq_above": {"price": 104.0, "low": 103.9, "high": 104.1, "usd": 1e6},
              "wall_below": {"price": 98.0, "low": 97.9, "high": 98.1, "usd": 9e6}, "liq_below": None}
    got = tr.level_of(candles, _daily(), levels, DAY0 + 2 * H)
    assert (got["words"], got["price"], got["over"]) == ("Broke OI wall", "102.50", True)
    #: LIQUIDATIONS THAT WENT OFF STAY TRUE WHEREVER THE PRICE GOES; a wall touched, not crossed, is not broken
    levels["liq_above"]["usd"] = 3e6
    got = tr.level_of(candles, _daily(), levels, DAY0 + 2 * H)
    assert got["words"] == "Hit liquidation cluster" and tr.holds(got, DAY0 + 2 * H, 1.0, DAY0 + 3 * H)
    levels = {"wall_above": {"price": 105.0, "low": 104.5, "high": 105.5, "usd": 2e6}}
    assert tr.level_of(candles, _daily(), levels, DAY0 + 2 * H) is None


def test_a_day_s_level_is_said_no_more_once_its_day_is_over():
    candles = _hours((100, 101, 99, 100), (109, 112, 108, 111))
    got = tr.level_of(candles, _daily(), None, DAY0 + 2 * H)
    assert tr.holds(got, DAY0 + 2 * H, 111.0, DAY0 + 23 * H) and not tr.holds(got, DAY0 + 2 * H, 109.0, DAY0 + 23 * H)
    assert not tr.holds(got, DAY0 + 2 * H, 111.0, DAY0 + 25 * H)


def test_an_open_interest_is_never_changed_by_a_change_of_source():
    """Captures from one close on, the kept dollars before: the hour between the two is told by the dollars alone."""
    candles = [{"t": DAY0 + i * H, **{k: Decimal(100) for k in "ohlc"}, "v": Decimal(1)} for i in range(4)]
    f = tr.Figures(candles, captures={DAY0 + 3 * H: (12.0, .001, 0), DAY0 + 4 * H: (15.0, .001, 0)},
                   oi_usd={DAY0 + i * H: 1000 * (i + 1) for i in range(4)})
    assert f.at(tr.OI, DAY0 + 4 * H) == pytest.approx(25) and f.at(tr.OI, DAY0 + 3 * H) == pytest.approx(50)
    assert tr.Figures(candles, since=DAY0 + 3 * H, oi_usd=f.oi_usd).at(tr.OI, DAY0 + 3 * H) is None
