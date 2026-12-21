"""A SPOTTED EVENT'S TYPICAL ORDER, REVIEWED AT ITS CLOSE (epic-pre-order-review, PRD 4.5 « The spotting link »;
technical design 2.4.0, §11: AT-22 to AT-24, AT-27). The order is the event button's table as one pure function; its
review runs the market facts only, read as swing, on the map of the event's close, and shows nothing."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import map as pm
from openinterests.spotting import detect as dt
from openinterests.spotting import store
from openinterests.spotting import typical as tp
from tests.test_preorder_facts import CLOSE, flowing, level, oi, world
from tests.test_preorder_map import CLOSE as MAP_CLOSE, H, series, walk

CAT = cm.load()
KEYS = [{"name": "PML", "price": "80"}, {"name": "PWL", "price": "90"}, {"name": "PDL", "price": "100"},
        {"name": "PDH", "price": "110"}, {"name": "PWH", "price": "120"}, {"name": "PMH", "price": "130"}]


def event(kind=dt.RECLAIM, move=dt.UP, close="105", extreme="98.5", coin="ETH", close_ms=CLOSE) -> dict:
    return {"id": dt.event_id(coin, kind, ["PDL"], close_ms), "coin": coin, "kind": kind,
            "levels": [{"name": "PDL", "price": "100"}], "close_ms": close_ms, "close": close, "extreme": extreme,
            "move": move, "mean_rate": None, "bridged_hour_ms": None}


def flip(close="105") -> dict:
    return event(kind=dt.FUNDING_FLIP, move=None, close=close, extreme=None)


# -- AT-22: the typical order, the button's table ----------------------------------------------------------------------

def test_at22_a_low_swept_then_reclaimed_is_a_long_stopped_one_step_under_its_wick_aimed_at_the_next_level_up():
    [got] = tp.orders(event(), KEYS)
    assert got == {"side": "long", "skipped": None, "order": {
        "side": "long", "type": "market", "entry": "105", "stop": "98.499", "target": "110"}}


def test_at22_a_high_broken_and_held_upward_is_a_long_and_its_mirrors_are_shorts():
    [up] = tp.orders(event(kind=dt.BREAK_HOLD, close="112", extreme="109.2"), KEYS)
    #: FIVE SIGNIFICANT FIGURES: a step of 0.01 over 100
    assert up["order"] == {"side": "long", "type": "market", "entry": "112", "stop": "109.19", "target": "120"}
    [down] = tp.orders(event(move=dt.DOWN, close="108", extreme="111.4"), KEYS)
    assert down["order"] == {"side": "short", "type": "market", "entry": "108", "stop": "111.41", "target": "100"}


def test_at22_a_funding_flip_is_a_long_and_a_short_each_stopped_at_the_nearest_level_against_it():
    long, short = tp.orders(flip(), KEYS)
    assert long["order"] == {"side": "long", "type": "market", "entry": "105", "stop": "100", "target": "110"}
    assert short["order"] == {"side": "short", "type": "market", "entry": "105", "stop": "110", "target": "100"}


def test_at22_no_level_against_a_side_skips_it_and_none_beyond_leaves_no_target():
    long, short = tp.orders(flip(close="135"), KEYS)
    assert long["order"] == {"side": "long", "type": "market", "entry": "135", "stop": "130", "target": None}
    assert short == {"side": "short", "order": None, "skipped": tp.NO_STOP_LEVEL}
    assert [x["skipped"] for x in tp.orders(flip(close=None), KEYS)] == [tp.NO_CLOSE, tp.NO_CLOSE]
    assert tp.orders(event(), None) == [{"side": "long", "order": None, "skipped": tp.LEVELS_NOT_READ}]


def test_the_step_is_one_unit_of_the_price_s_quoted_decimals():
    assert tp.step(D("98.5")) == D("0.001") and tp.step(D("43210")) == D("1") and tp.step(D("0.004")) == D("0.000001")


# -- AT-23: the market facts only, read as swing ----------------------------------------------------------------------

LEVELS = [level("PDL", 600), level("PDH", 670), level("PWL", 560), level("PWH", 720)]


def _reclaim(close="662", extreme="655") -> dict:
    return event(close=close, extreme=extreme)


def test_at23_the_account_s_facts_and_g11_are_not_applicable_never_not_read():
    [line] = tp.review(_reclaim(), world(levels=LEVELS), CAT, CLOSE + 300_000)
    by = {f["id"]: f for f in line["facts"]}
    #: THOSE THE VERSION HOLDS (I5 joins with v0004, S5.5)
    for fid in (f for f in fx.TYPICAL_NA if f in CAT.ids):
        assert by[fid]["applicable"] is False and by[fid]["values"] == {"why": "typical order"}, fid
        assert by[fid]["unread"] == [], fid
    assert all(r["id"] != cm.NOT_READ for r in line["shown"])
    assert [r["id"] for r in line["shown"]] == [cm.NOTHING] and line["flagged"] is False


def test_at23_read_as_swing_even_with_a_target_under_a_day_s_move():
    #: THE TARGET 8 FROM THE ENTRY, UNDER THE DAY'S ATR OF 8.6: a ticket would read it intraday
    [line] = tp.review(_reclaim(), world(levels=LEVELS), CAT, CLOSE)
    assert line["order"]["target"] == "670"
    assert line["horizon"] == {"value": "swing", "reason": "typical"}
    assert {f["horizon"] for f in line["facts"]} == {"swing"}


def test_at23_perps_selling_into_a_rising_open_interest_against_the_long_would_show_d1():
    m = world(levels=LEVELS, flow=flowing({"4h": "-2.4"}), oi=oi(w24h=("3.0", "4200000")))
    [line] = tp.review(_reclaim(), m, CAT, CLOSE)
    assert line["flagged"] is True and [r["id"] for r in line["shown"]] == ["D1"]
    assert line["shown"][0] == {"id": "D1", "left": "Shorts piling in", "right": line["shown"][0]["right"],
                                "colour": "amber"}


def test_the_line_names_the_event_the_order_the_catalogue_and_holds_no_address():
    [line] = tp.review(_reclaim(), world(levels=LEVELS), CAT, CLOSE + 300_000)
    assert {k: line[k] for k in ("v", "t_ms", "event_id", "coin", "kind", "close_ms", "side", "skipped", "catalogue",
                                 "map_close_ms")} == {
        "v": 1, "t_ms": CLOSE + 300_000, "event_id": _reclaim()["id"], "coin": "ETH", "kind": "reclaim",
        "close_ms": CLOSE, "side": "long", "skipped": None, "catalogue": CAT.version, "map_close_ms": CLOSE}
    assert "0x" not in repr(line)


# -- AT-24: no price after the close ---------------------------------------------------------------------------------

def test_at24_candles_after_the_close_change_nothing():
    s = series()
    m = pm.build("SOL", MAP_CLOSE, s)
    later = pm.build("SOL", MAP_CLOSE, series(**{"1h": s["1h"] + walk(5, H, MAP_CLOSE + 5 * H, seed=99)}))
    last = s["1h"][-1]
    e = event(coin="SOL", close_ms=MAP_CLOSE, close=str(last["c"]), extreme=str(last["l"]))
    assert tp.review(e, later, CAT, MAP_CLOSE) == tp.review(e, m, CAT, MAP_CLOSE)


def test_at24_the_map_of_another_close_is_never_used():
    asked = []

    def map_of(coin, close_ms):
        asked.append((coin, close_ms))
        return world(levels=LEVELS, close_ms=close_ms - H)
    [line] = tp.review_events([_reclaim()], map_of, CAT, CLOSE)
    assert asked == [("ETH", CLOSE)]
    assert line["skipped"].startswith(tp.REVIEW_FAILED) and line["facts"] == [] and line["flagged"] is False


def test_a_map_not_built_is_said_on_each_side_of_its_events_and_the_others_are_reviewed():
    def map_of(coin, close_ms):
        if coin == "BTC":
            raise OSError("no candles")
        return world(levels=LEVELS)
    lines = tp.review_events([flip(close="662") | {"coin": "BTC"}, _reclaim()], map_of, CAT, CLOSE)
    assert [(x["coin"], x["side"], (x["skipped"] or "")[:13]) for x in lines] == [
        ("BTC", "long", "map_not_built"), ("BTC", "short", "map_not_built"), ("ETH", "long", "")]


# -- the machine's review: the worker's own reads of the event's close, nothing else -----------------------------------

def test_the_machine_reviews_on_the_map_the_worker_s_reads_build_at_the_event_s_close(tmp_path, monkeypatch):
    from openinterests.preorder import worker
    from tests.test_spotting_run import _script
    from openinterests.coach import person
    from openinterests.spotting import send as sd
    asked, loaded = [], []

    def series_of(self, coin, close_ms):
        asked.append((coin, close_ms, self.reads.who, self.reads.not_after))
        return series()
    real_load = cm.load
    monkeypatch.setattr(worker.Worker, "series", series_of)
    monkeypatch.setattr(worker.Worker, "start", lambda self: (_ for _ in ()).throw(AssertionError("never started")))
    monkeypatch.setattr(cm, "load", lambda *a, **k: loaded.append(k) or real_load(*a, **k))
    op = "0x" + "ab" * 20
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "OI_NETWORK": "testnet", sd.OPERATOR_ENV: op}
    x, _base = _script()._inputs(tmp_path, env, "testnet", clock=lambda: MAP_CLOSE / 1000 + 300, sleep=lambda s: None,
                                 call=None)
    assert "review_weight" not in x.measures()
    last = series()["1h"][-1]
    e = event(coin="SOL", close_ms=MAP_CLOSE, close=str(last["c"]), extreme=str(last["l"]))
    [line] = x.review([e])
    #: SPOTTING'S OWN ROLE, NO CAPTURE AFTER THE CLOSE, THE FOLLOWED ACCOUNT'S PERSON'S CATALOGUE (AD-86, AD-87)
    assert asked == [("SOL", MAP_CLOSE, "spotting", True)]
    assert loaded == [{"person_dir": person.folder(tmp_path, "testnet", op)}]
    assert line == tp.review(e, pm.build("SOL", MAP_CLOSE, series()), real_load(), MAP_CLOSE + 300_000)[0]
    assert x.measures()["review_weight"] == 0
    assert not (tmp_path / "preorder").exists()


def test_at24_the_open_interest_and_the_premium_never_read_a_capture_after_the_close(tmp_path):
    from openinterests.market import capture
    from openinterests.preorder import worker
    for t, oi_now in ((MAP_CLOSE - 180_000, "1000"), (MAP_CLOSE + 120_000, "1300")):
        capture.append(tmp_path, {"t_ms": t, "ctx": {"SOL": [oi_now, "150", "149.9", "0.00001", "1e8"]}})
    #: THE DECISIONS SERVICE'S READ: THE NEAREST EITHER SIDE, the :02's; SPOTTING'S: THE :57'S
    assert worker.Reads(tmp_path).oi("SOL", MAP_CLOSE)["now"] == "1300"
    got = worker.Reads(tmp_path, who="spotting", not_after=True)
    assert got.oi("SOL", MAP_CLOSE)["now"] == "1000" and got.oi("SOL", MAP_CLOSE)["t_ms"] == MAP_CLOSE - 180_000
    assert got.premium("SOL", MAP_CLOSE)["t_ms"] == MAP_CLOSE - 180_000


def test_the_open_interest_s_hour_before_is_the_nearest_capture_whichever_side_as_the_ticket_reads_it(tmp_path):
    from openinterests.market import capture
    from openinterests.preorder import worker
    now = MAP_CLOSE - 180_000
    #: AN HOUR BEFORE, ONE CAPTURE 0.7 s AFTER `now`'s hour back and one five minutes before it
    for t, oi_now in ((now, "1000"), (now - H + 700, "900"), (now - H - 300_000, "800")):
        capture.append(tmp_path, {"t_ms": t, "ctx": {"SOL": [oi_now, "150", "149.9", "0.00001", "1e8"]}})
    got = worker.Reads(tmp_path, who="spotting", not_after=True).oi("SOL", MAP_CLOSE)
    assert got["now"] == "1000" and got["before"]["1h"] == "900"


# -- AT-27: written once ----------------------------------------------------------------------------------------------

def test_at27_one_line_per_event_and_side_a_rerun_writing_nothing_twice(tmp_path):
    lines = tp.review_events([_reclaim(), flip(close="662") | {"id": "f" * 16}], lambda c, t: world(levels=LEVELS),
                             CAT, CLOSE)
    assert len(store.write_typical(tmp_path, lines)) == 3
    assert store.write_typical(tmp_path, lines) == []
    got = store.typical_in(tmp_path, CLOSE, CLOSE + 1)
    assert sorted((x["event_id"], x["side"]) for x in got) == sorted((x["event_id"], x["side"]) for x in lines)
    assert store.typical_path(tmp_path, CLOSE).name.startswith("typical-")
    assert store.typical_in(tmp_path, CLOSE + 1, CLOSE + H) == []
