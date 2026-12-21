"""THE PREDICTED FUNDING (epic-pre-order-review, technical design 2.5.0, S5.2: AD-94; AT-34, AT-35). After each
capture is written, `predictedFundings` is read once in the funding filler's room and Hyperliquid's own venue's hourly
rate kept two hours in its own file; the worker gives the newest read's rate as of the review's instant (a typical
order's event close), its age judged there; D2 and G4 read it only on a version that says so
(`reads.predicted_funding`), never making themselves « not read » by it."""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.market import capture as cap
from openinterests.market import horizon as hz
from openinterests.market.hl_info import Unavailable
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import worker as wk
from tests.test_momentum_capture import NOON_MS
from tests.test_preorder_facts import ticket, world

MIN = 60_000
#: A REAL ANSWER, trimmed (2026-12-20): three venues a market, a missing interval and a null venue on AI
REAL = json.loads((Path(__file__).parent / "fixtures" / "momentum" / "predicted_fundings.json").read_text())


# -- AT-34: kept after the capture, read as of an instant -----------------------------------------------------------

def test_the_hourly_rate_of_hyperliquid_s_own_venue_is_read_from_the_real_answer():
    assert cap.predicted_rates(lambda body: REAL) == {"AAVE": "0.0000124992", "BTC": "0.0000125",
                                                      "ETH": "0.0000125", "AI": "0.0"}


@pytest.mark.parametrize("answer", [{"not": "a list"}, [], [["BTC", [["BinPerp", {"fundingRate": "1"}]]]]])
def test_an_answer_that_gives_no_hourly_rate_is_said_never_kept_empty(answer):
    with pytest.raises(Unavailable):
        cap.predicted_rates(lambda body: answer)


def test_the_kept_file_holds_two_hours_of_reads(tmp_path):
    for t in (NOON_MS - 3 * 60 * MIN, NOON_MS - 90 * MIN, NOON_MS):
        cap.keep_predicted(tmp_path, t, {"BTC": str(t)})
    assert sorted(cap.predicted_kept(tmp_path)) == [NOON_MS - 90 * MIN, NOON_MS]
    (tmp_path / cap.PREDICTED_FILE).write_text("not json")
    assert cap.predicted_kept(tmp_path) == {}


@pytest.mark.parametrize("fails", [False, True])
def test_the_capture_unit_keeps_it_after_its_line_and_never_fails_by_it(tmp_path, monkeypatch, fails):
    from tests.test_momentum_capture import _fake_time, answer, script
    monkeypatch.setattr(script.series, "FUNDING_CALLS", 0)

    def post(body):
        if body["type"] == "perpDexs":
            return [None]
        if body["type"] == "perpCategories":
            return [["BTC", "crypto"]]
        if body["type"] == "predictedFundings":
            #: THE LINE ALREADY WRITTEN when it is asked
            assert cap.latest(tmp_path, now_ms=NOON_MS + MIN) is not None
            if fails:
                raise OSError("down")
            return REAL
        return answer()
    clock, sleep, _ = _fake_time()
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=clock, sleep=sleep) == 0
    assert cap.latest(tmp_path, now_ms=NOON_MS + MIN)["ctx"]
    got = cap.predicted_kept(tmp_path)
    assert got == {} if fails else list(got.values()) == [cap.predicted_rates(lambda body: REAL)]


def kept(tmp_path, **reads):
    for t, rates in reads.items():
        cap.keep_predicted(tmp_path, int(t), rates)
    return wk.Reads(tmp_path)


def test_the_worker_gives_the_newest_read_at_or_before_the_instant_and_its_age(tmp_path):
    reads = kept(tmp_path, **{str(NOON_MS): {"ETH": "0.0001"}, str(NOON_MS + 5 * MIN): {"ETH": "0.0004"}})
    assert reads.predicted("ETH", NOON_MS + 7 * MIN) == {"rate": "0.0004", "t_ms": NOON_MS + 5 * MIN, "age_ms": 2 * MIN}
    #: A TYPICAL ORDER AT ITS CLOSE reads nothing read after it
    assert reads.predicted("ETH", NOON_MS + 4 * MIN) == {"rate": "0.0001", "t_ms": NOON_MS, "age_ms": 4 * MIN}
    assert reads.predicted("ETH", NOON_MS - MIN) is None
    assert reads.predicted("BTC", NOON_MS + 7 * MIN) is None
    assert wk.Reads(tmp_path / "none").predicted("ETH", NOON_MS) is None


def test_a_read_10_minutes_old_is_not_read(tmp_path):
    reads = kept(tmp_path, **{str(NOON_MS): {"ETH": "0.0004"}})
    assert reads.predicted("ETH", NOON_MS + 10 * MIN - 1)["age_ms"] == 10 * MIN - 1
    assert reads.predicted("ETH", NOON_MS + 10 * MIN) is None


def test_the_review_reads_no_capture_for_a_version_that_does_not_read_it():
    from openinterests.preorder import review as rv

    class Maps:
        def map(self, coin, now_ms):
            return world()

        def live(self, coin, now_ms):
            raise AssertionError("v0003 opens no capture for the predicted rate")
    assert not rv.run(ticket(stop="650"), NOON_MS, maps=Maps(), account=None, catalogue=cm.load("v0003"))["pending"]


# -- AT-35: D2 and G4 -----------------------------------------------------------------------------------------------

def reading(cat=None) -> cm.Catalogue:
    doc = copy.deepcopy((cat or cm.load("v0003")).doc)
    doc["reads"] = {"predicted_funding": True}
    return cm.Catalogue(doc)


V3, V4 = cm.load("v0003"), reading()
INTRADAY, SWING = (hz.INTRADAY, hz.TARGET_NEAR), (hz.SWING, "default")
#: A HOT RATE THE LONG PAYS, PREDICTED FOR THE NEXT HOUR; THE RATE NOW CALM
HOT = {"predicted": {"rate": "0.0004", "t_ms": 0, "age_ms": 2 * MIN}}


def fact(fid, order, m, h, cat, live=None):
    return next(f for f in fx.evaluate(order, m, None, h, cat, live=live) if f["id"] == fid)


def rising() -> dict:
    """The world where the OI rises over G4's windows, the funding now calm."""
    from tests.test_preorder_facts import oi
    return world(oi=oi(**{w: ("5", "5000000") for w in ("1h", "4h", "24h")}))


def test_v0003_reads_no_predicted_rate_its_d2_and_g4_as_served():
    m = rising()
    for fid, h in (("D2", INTRADAY), ("D2", SWING), ("G4", INTRADAY), ("G4", SWING)):
        assert fact(fid, ticket(), m, h, V3, HOT) == fact(fid, ticket(), m, h, V3, None), (fid, h)


def test_g4_fires_on_the_predicted_rate_alone():
    m = rising()
    assert not fact("G4", ticket(), m, SWING, V4, None)["fired"]
    got = fact("G4", ticket(), m, SWING, V4, HOT)
    assert got["fired"] and D(got["values"]["rate_predicted"]) == D("0.0004")


def test_d2_intraday_fires_on_the_predicted_next_hour_its_r_on_the_larger_rate():
    got = fact("D2", ticket(stop="650"), world(), INTRADAY, V4, HOT)
    assert got["fired"] and D(got["values"]["rate"]) == D("0.0004")
    assert got["figures"] == {"r": str((D("0.0004") * 662 / 12).quantize(D("0.01")))}
    assert not fact("D2", ticket(side="short", stop="674"), world(), INTRADAY, V4, HOT)["fired"]


def test_d2_swing_sums_24_hours_at_the_predicted_rate():
    got = fact("D2", ticket(stop="650"), world(), SWING, V4, HOT)
    assert got["figures"] == {"r": "0.5"} and got["fired"]            # 24 × 0.0004 × 662 ÷ 12 = 0.53 R a day


def test_a_stale_or_missing_predicted_rate_lets_the_rate_now_decide_never_unread():
    stale = {"predicted": {"rate": "0.0004", "t_ms": 0, "age_ms": 10 * MIN}}
    for live in (stale, None, {"predicted": None}):
        got = fact("D2", ticket(stop="650"), world(), INTRADAY, V4, live)
        assert got["read"] and not got["fired"] and got["values"]["predicted"] == "not read"


def test_a_builder_s_market_has_no_predicted_part():
    m = world(coin="xyz:MSTR")
    got = fact("D2", ticket(coin="xyz:MSTR", stop="650"), m, INTRADAY, V4, HOT)
    assert got["read"] and not got["fired"] and got["values"]["predicted"].startswith("not listed")


def test_the_review_gives_the_worker_s_live_reads_to_the_facts():
    from openinterests.preorder import review as rv

    class Maps:
        def map(self, coin, now_ms):
            return world()

        def live(self, coin, now_ms):
            return HOT
    got = rv.run(ticket(stop="650"), NOON_MS, maps=Maps(), account=None, catalogue=V4)
    d2 = next(f for f in got["facts"] if f["id"] == "D2")
    assert D(d2["values"]["rate_predicted"]) == D("0.0004")
