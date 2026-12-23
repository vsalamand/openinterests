"""S6 OF THE PRE-ORDER REVIEW: THE PROFILES AND THE KEPT DEPTH (technical design 2.8.0, AD-111 to AD-116; AT-52 to
AT-56). The map draws the day as the chart at 1h and the week as the chart at 4h (`market.profiles`, proven equal to
the chart in `test_profiles.py`); I6, T6, the node obstacles of T1 and T2 read them; I5 swing reads the book's depth the
decisions service keeps 24 hours. None of them serves a row before v0005 (AD-62): here a version is v0004 plus their
rows, words as `CATALOGUE.md` writes them, and `reads.profiles`."""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import horizon as hz
from openinterests.preorder import catalogue as cm
from openinterests.preorder import depth as dp
from openinterests.preorder import facts as fx
from openinterests.preorder import map as pmap
from openinterests.preorder import rules
from openinterests.preorder import worker as wk
from tests.test_preorder_book import Pacer, Post, read
from tests.test_preorder_facts import CLOSE, ticket, world

S = 1_000
AT = CLOSE + 600 * S
DAY0 = CLOSE // 1000 // 86_400 * 86_400
WEEK0 = DAY0 - 0 * 86_400                    # 2026-12-14 is a Monday
DAY_MS = 86_400_000
INTRADAY, SWING = (hz.INTRADAY, hz.TARGET_NEAR), (hz.SWING, hz.TARGET_FAR)
FIXTURE = Path(__file__).parent / "fixtures" / "profiles" / "sessions-2026-12-20.json"


def with_rows(profiles: bool = True) -> cm.Catalogue:
    """v0004 with I6 and T6 on both horizons, I5 on swing too, T1's left by obstacle, and `reads.profiles`."""
    doc = copy.deepcopy(cm.load("v0004").doc)
    doc["reads"] = dict(doc.get("reads") or {}, profiles=profiles)
    for fid, family, left, rights, order in (
            ("I6", "Stop", "Stop in busy prices", {"intraday": "{low} to {high} today",
                                                   "swing": "{low} to {high} this week"}, 905),
            ("T6", "Target", "Slow path to target", {"intraday": "{pct}% in busy prices",
                                                     "swing": "{pct}% in busy prices"}, 906)):
        for h, right in rights.items():
            doc["rows"].append({"id": fid, "family": family, "horizons": [h], "colour": "amber", "trace_only": False,
                                "order": order, "left": {"long": left, "short": left},
                                "right": {"long": right, "short": right}})
    for r in doc["rows"]:
        if r["id"] == "I5":
            r["horizons"] = ["intraday", "swing"]
        if r["id"] == "T1":
            r["left_by"] = {"level": dict(r["left"]), "node": {"long": "Busy prices before target",
                                                               "short": "Busy prices before target"}}
    return cm.Catalogue(doc)


CAT = with_rows()


def summary(val, vah, poc, heavy=()) -> dict:
    return {"val": val, "vah": vah, "poc": poc, "heavy": [list(n) for n in heavy], "thin": []}


def session(start, *, val=655.0, vah=660.0, poc=657.0, heavy=(), tpo=None, prev_poc=640.0, current=True) -> dict:
    return {"start_s": start, "unit_s": 3_600, "fine_s": 300, "step": 0.5,
            "current": {"volume": summary(val, vah, poc, heavy), "tpo": tpo} if current else None,
            "previous": {"volume": summary(prev_poc - 2, prev_poc + 2, prev_poc), "tpo": None},
            "naked_poc": None}


def mapped(day=None, week=None, state="read") -> dict:
    m = world(profiles={"day": day or session(DAY0), "week": week or session(WEEK0)})
    m["inputs"][pmap.PROFILE] = {"state": state, "age_s": 0, "why": None}
    return m


def run(fid, m, *, h=INTRADAY, cat=CAT, live=None, **over):
    o = ticket(at_ms=AT, **over)
    return next(f for f in fx.evaluate(o, m, None, h, cat, live=live) if f["id"] == fid)


def said(f, cat=CAT, side="long"):
    return cat.words(cat.row(f["id"], f["horizon"]), side, f["figures"], left_kind=f["left_kind"])


# -- AT-52: the sessions and their reads ----------------------------------------------------------------------------------

def _kept(rows):
    return [dict(k, t=int(k["t"])) for k in rows]


def test_at52_the_map_draws_the_day_on_5m_and_the_week_on_the_unit_the_chart_s_frame_picks():
    doc = json.loads(FIXTURE.read_text())
    close = doc["close_ms"]
    eth = {k: _kept(v) for k, v in doc["ETH"].items()}
    got, state = pmap.profiles_of({"5m": eth["5m"], "15m": eth["15m"]}, eth["1h"], eth["4h"], close)
    assert state["state"] == "read"
    assert got["day"]["fine_s"] == 300 and got["week"]["fine_s"] == 900
    assert got["day"]["start_s"] == close // 1000 // 86_400 * 86_400
    v = got["day"]["current"]["volume"]
    assert v["val"] <= v["poc"] <= v["vah"]
    #: ONE 5M CANDLE LATE: read; TWO: that session not read (PO-REQ-32), the other served
    assert pmap.profiles_of({"5m": eth["5m"][:-1], "15m": eth["15m"]}, eth["1h"], eth["4h"], close)[1]["state"] == "read"
    late, _why = pmap.profiles_of({"5m": eth["5m"][:-2], "15m": eth["15m"]}, eth["1h"], eth["4h"], close)
    assert set(late) == {"week"}
    #: THE DAY READ, THE WEEK NOT YET (2026-12-23): an intraday order's facts read theirs, a swing one's say « not read »
    day, why = pmap.profiles_of({"day": eth["5m"], "week": "15m candles not read: 429"}, eth["1h"], eth["4h"], close)
    assert day == {"day": got["day"]} and (why["state"], why["why"]) == ("read", "15m candles not read: 429")
    m = world(profiles=day)
    m["inputs"][pmap.PROFILE] = why
    assert run("I6", m, stop="650")["unread"] == [] and run("I6", m, h=SWING, stop="650")["unread"] == ["Profile"]
    assert pmap.profiles_of({"5m": "5m candles not read: 429", "15m": "15m"}, eth["1h"], eth["4h"],
                            close) == (None, {"state": "not_read", "age_s": None, "why": "5m candles not read: 429"})


def test_at52_the_map_reads_no_fine_candle_for_a_version_without_the_profiles(tmp_path, monkeypatch):
    asked = []

    class Reads:
        def candles(self, coin, interval, now_ms):
            asked.append(interval)
            if interval in pmap.FINE:
                raise AssertionError("a fine read for v0004")
            return f"{interval} candles not read: test"

        def spotting_events(self, coin, close_ms):
            return None

        def listing(self, coin, now_ms):
            return {}

        def __getattr__(self, name):
            return lambda *a, **k: None
    w = wk.Worker(tmp_path, reads=Reads(), clock=lambda: CLOSE / 1000 + 5)
    #: v0004, AS IT WAS PACKAGED (v0005 reads the profiles, S7)
    monkeypatch.setattr(cm, "PACKAGED", "v0004")
    assert wk.reads_profiles() is False
    s = w.series("ETH", CLOSE)
    assert s["fine"] is None and not set(asked) & set(pmap.FINE)
    built = pmap.build("ETH", CLOSE, s)
    assert pmap.PROFILE not in built["inputs"] and built["profiles"] is None
    #: A VERSION THAT READS THEM: both sessions' series read, each from its previous session's open, the day's first
    monkeypatch.setattr(wk, "reads_profiles", lambda: True)

    class Fine(Reads):
        def candles(self, coin, interval, now_ms, since_ms=None):
            asked.append((interval, since_ms))
            return f"{interval} candles not read: test"
    asked.clear()
    w = wk.Worker(tmp_path, reads=Fine(), clock=lambda: CLOSE / 1000 + 5)
    assert set(w.series("ETH", CLOSE)["fine"]) == {"day", "week"}
    needs = pmap.fine_needs(CLOSE)
    assert [a for a in asked if a[1] is not None] == [needs["day"], needs["week"]]
    assert needs["day"] == ("5m", (CLOSE // DAY_MS - 1) * DAY_MS) and needs["week"][1] < needs["day"][1]


# -- AT-54: I6 and T6 -------------------------------------------------------------------------------------------------------

def test_at54_i6_a_long_s_stop_inside_today_s_value_area_fires_with_its_range():
    f = run("I6", mapped(day=session(DAY0, val=648.0, vah=664.0)), stop="650")
    assert f["fired"] and said(f) == ("Stop in busy prices", "$648 to $664 today")
    assert sum(map(len, said(f))) <= 40
    assert [fx.range_text(x) for x in ("664.50", "97120", "0.012340")] == ["$664.5", "$97,120", "$0.01234"]
    #: AT THE VALUE AREA'S LOW: not inside, silent
    assert not run("I6", mapped(day=session(DAY0, val=650.0, vah=664.0)), stop="650")["fired"]


def test_at54_i6_on_a_heavy_node_of_the_week_for_a_swing_and_mirrored_for_a_short():
    m = mapped(week=session(WEEK0, val=600.0, vah=610.0, heavy=[(649.0, 652.0, 650.5)]))
    f = run("I6", m, h=SWING, stop="650")
    assert f["fired"] and said(f) == ("Stop in busy prices", "$649 to $652 this week")
    short = mapped(day=session(DAY0, val=670.0, vah=680.0))
    g = run("I6", short, side="short", stop="674")
    assert g["fired"] and said(g, side="short") == ("Stop in busy prices", "$670 to $680 today")


def test_at54_i6_without_a_stop_or_in_the_session_s_first_hour_does_not_apply():
    assert not run("I6", mapped(), stop=None)["applicable"]
    assert not run("I6", mapped(day=session(DAY0, current=False)), stop="650")["applicable"]


def test_at54_t6_fires_at_62_percent_of_the_path_in_heavy_nodes_silent_at_49():
    heavy = [(662.0, 668.2, 665.0)]                           # 6.2 of a 10 path
    f = run("T6", mapped(day=session(DAY0, heavy=heavy)), target="672")
    assert f["fired"] and said(f) == ("Slow path to target", "62% in busy prices")
    assert not run("T6", mapped(day=session(DAY0, heavy=[(662.0, 666.9, 664.0)])), target="672")["fired"]


@pytest.mark.parametrize("fid", ["I6", "T6"])
def test_the_profile_not_read_says_profile_and_a_version_without_it_never_runs_them(fid):
    f = run(fid, mapped(state="not_read"), target="672")
    assert f["unread"] == ["Profile"] and not f["fired"]
    v4 = cm.load("v0004")
    assert all(g["id"] != fid for g in fx.evaluate(ticket(at_ms=AT, target="672"), mapped(), None, INTRADAY, v4))


# -- AT-55: the node obstacles of T1 and T2 ----------------------------------------------------------------------------------

def test_at55_t1_intraday_on_today_s_poc_and_on_yesterday_s():
    f = run("T1", mapped(day=session(DAY0, poc=665.0)), target="672")
    assert f["fired"] and said(f) == ("Busy prices before target", "$665.00, 30% along")
    g = run("T1", mapped(day=session(DAY0, poc=640.0, prev_poc=664.0)), target="672")
    assert g["fired"] and g["figures"]["price"] == "$664.00"


def test_at55_t1_swing_on_the_week_s_vah_only_with_the_entry_under_it():
    m = mapped(week=session(WEEK0, val=600.0, vah=668.0, poc=600.0))
    f = run("T1", m, h=SWING, target="682")
    assert f["fired"] and said(f) == ("Busy prices before target", "$668.00, 30% along")
    over = mapped(week=session(WEEK0, val=600.0, vah=660.0, poc=600.0))
    assert not run("T1", over, h=SWING, target="682")["fired"]


def test_at55_t2_intraday_on_a_heavy_node_s_peak_never_the_price_t1_said():
    #: THE POC'S ROW IS HEAVY: its peak is the POC, T1'S obstacle; T2 takes the next node (finding 3, PO-REQ-15)
    day = session(DAY0, poc=665.0, vah=675.0, heavy=[(664.5, 665.5, 665.0), (667.5, 668.5, 668.0)])
    facts = fx.evaluate(ticket(at_ms=AT, target="680"), mapped(day=day), None, INTRADAY, CAT)
    t1, t2 = (next(f for f in facts if f["id"] == i) for i in ("T1", "T2"))
    assert t1["fired"] and t1["figures"]["price"] == "$665.00"
    assert t2["fired"] and said(t2) == ("Busy prices before target", "$668.00")


def test_at55_t2_swing_reads_no_node():
    week = session(WEEK0, poc=600.0, vah=610.0, heavy=[(667.5, 668.5, 668.0)])
    assert not run("T2", mapped(week=week), h=SWING, target="700")["fired"]


def test_at55_no_level_ahead_and_the_profile_not_read_t1_is_not_read_a_level_ahead_still_fires():
    assert run("T1", mapped(state="not_read"), target="672")["unread"] == ["Profile"]
    v4 = run("T1", mapped(state="not_read"), target="672", cat=cm.load("v0004"))
    assert v4["read"] and not v4["fired"]                      # v0004 reads no profile: as served


# -- AT-56: I5 swing on the kept depth ----------------------------------------------------------------------------------------

#: A BOOK AROUND $662: $39K resting at $650, a long's stop 12 under the entry
DEPTH_BIDS = [(661, 10), (650, 60), (640, 1000)]
DEPTH_ASKS = [(663, 10), (672, 60), (684, 1000)]


def kept(n, *, newest_ms=AT - 60 * S):
    out = []
    for i in range(n):
        t = newest_ms - i * rules.DEPTH_EVERY_S * S
        out += [read(t, DEPTH_BIDS, DEPTH_ASKS, 3), read(t + 300, DEPTH_BIDS, DEPTH_ASKS, 2)]
    return {"reads": out, "kept": bool(out)}


def test_at56_i5_swing_the_median_depth_beyond_the_stop_thinner_than_the_order_fires():
    f = run("I5", mapped(), h=SWING, stop="650", size="100", live={"depth": kept(60)})
    assert f["fired"] and said(f) == ("Stop may fill worse", "$39K bids for $65K")
    assert f["values"]["reads"] == 60


def test_at56_47_rounds_kept_do_not_apply_and_a_keeper_stopped_31_minutes_ago_is_not_read():
    assert not run("I5", mapped(), h=SWING, stop="650", size="100", live={"depth": kept(47)})["applicable"]
    stale = run("I5", mapped(), h=SWING, stop="650", size="100", live={"depth": kept(60, newest_ms=AT - 31 * 60 * S)})
    assert stale["unread"] == ["Book depth"]
    assert not run("I5", mapped(), h=SWING, stop="650", size="100", live=None)["applicable"]


def test_at56_the_swing_review_never_asks_the_live_book_for_i5():
    assert fx.book_needs(ticket(stop="650"), world(), SWING, CAT) is None


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def test_at56_the_keeper_reads_twice_per_market_each_15_minutes_24_markets_at_most_and_keeps_24_hours(tmp_path):
    cache = tmp_path / "preorder" / "map-cache"
    cache.mkdir(parents=True)
    for i in range(30):
        (cache / f"C{i}.json").write_text(json.dumps({"coin": f"C{i}", "close_ms": CLOSE - i * 3_600_000}))
    (cache / "OLD.json").write_text(json.dumps({"coin": "OLD", "close_ms": CLOSE - 8 * 86_400_000}))
    clock = Clock(CLOSE / 1000)
    post, pacer = Post(clock, bids=DEPTH_BIDS, asks=DEPTH_ASKS), Pacer()
    d = dp.Depth(tmp_path, post=post, clock=clock, pacer=pacer)
    assert dp.markets(tmp_path, CLOSE)[:2] == ["C0", "C1"] and len(dp.markets(tmp_path, CLOSE)) == 24
    assert d.run_once() == 48 and len(post.bodies) == 48 and pacer.spent == [2] * 48
    assert {b["nSigFigs"] for b in post.bodies} == {3, 2} and "OLD" not in {b["coin"] for b in post.bodies}
    clock.t += 899
    assert d.run_once() == 0
    clock.t += 1
    assert d.run_once() == 48
    assert len(d.of("C0", int(clock.t * 1000))["reads"]) == 4
    #: KEPT ON DISK, READ BACK BY ANOTHER SERVICE; 24 HOURS ONLY
    again = dp.Depth(tmp_path, post=post, clock=clock, pacer=pacer)
    assert len(again.of("C0", int(clock.t * 1000))["reads"]) == 4
    assert again.of("C0", int(clock.t * 1000) + 24 * 3_600_000)["reads"] == []


def test_a_round_deferred_by_the_pacer_reads_nothing_and_keeps_nothing(tmp_path):
    cache = tmp_path / "preorder" / "map-cache"
    cache.mkdir(parents=True)
    (cache / "ETH.json").write_text(json.dumps({"coin": "ETH", "close_ms": CLOSE}))
    clock = Clock(CLOSE / 1000)
    post = Post(clock)
    d = dp.Depth(tmp_path, post=post, clock=clock, pacer=Pacer(deferred=True))
    assert d.run_once() == 0 and post.bodies == [] and d.status["skipped"] == 2
    assert d.of("ETH", CLOSE)["reads"] == []


def test_the_desk_keeps_no_depth_for_a_version_without_an_i5_swing_row(monkeypatch):
    from openinterests.app import web_decide as W

    class Desk:
        depth = None
        _raw_info = W.Desk._raw_info
    monkeypatch.setattr(cm, "PACKAGED", "v0004")
    assert W.Desk._depth(Desk()) is None
    #: v0005 HOLDS I5 SWING: the desk keeps the depth (its keeper built on the decisions service's raw reader)
    monkeypatch.setattr(cm, "PACKAGED", "v0005")
    assert cm.load().row("I5", "swing") is not None
