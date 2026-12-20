"""THE PREDICTED FUNDING (epic-pre-order-review, technical design 2.5.0, S5.2: AD-94; AT-34, AT-35). The capture reads
`predictedFundings` once and keeps Hyperliquid's own venue's hourly rate on its line; the worker gives the newest
capture's rate as of the review's instant (a typical order's event close), its age judged there; D2 and G4 read it
only on a version that says so (`reads.predicted_funding`), never making themselves « not read » by it."""
from __future__ import annotations

import copy
from decimal import Decimal as D

import pytest

from openinterests.market import capture as cap
from openinterests.market import horizon as hz
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import worker as wk
from tests.test_momentum_capture import NOON_MS, answer
from tests.test_preorder_facts import ticket, world

MIN = 60_000
PREDICTED = [["BTC", [["BinPerp", {"fundingRate": "0.0001", "nextFundingTime": 1, "fundingIntervalHours": 8}],
                      ["HlPerp", {"fundingRate": "0.0000125", "nextFundingTime": 1, "fundingIntervalHours": 1}]]],
             ["ETH", [["HlPerp", {"fundingRate": "0.0004", "nextFundingTime": 1, "fundingIntervalHours": 1}]]],
             ["JUP", [["HlPerp", {"fundingRate": "abc", "nextFundingTime": 1, "fundingIntervalHours": 1}]]]]


def hyperliquid(predicted=PREDICTED):
    asked = []

    def post(body):
        asked.append(body["type"])
        if body["type"] == "perpDexs":
            return [None]
        if body["type"] == "predictedFundings":
            if isinstance(predicted, Exception):
                raise predicted
            return predicted
        return answer()
    return post, asked


# -- AT-34: kept by the capture, read as of an instant -------------------------------------------------------------

def test_a_capture_keeps_hyperliquid_s_own_hourly_predicted_rate():
    post, asked = hyperliquid()
    got = cap.read(post=post, clock=lambda: NOON_MS / 1000, predicted=True)
    assert got[cap.PREDICTED] == {"BTC": "0.0000125", "ETH": "0.0004"}
    assert asked.count("predictedFundings") == 1


@pytest.mark.parametrize("failure", [OSError("down"), {"not": "a list"}])
def test_a_failed_predicted_read_leaves_the_key_absent_and_the_capture_written(failure):
    post, _ = hyperliquid(failure)
    got = cap.read(post=post, clock=lambda: NOON_MS / 1000, predicted=True)
    assert cap.PREDICTED not in got and got["ctx"]


def test_only_the_momentum_capture_reads_it():
    post, asked = hyperliquid()
    assert cap.PREDICTED not in cap.read(post=post, clock=lambda: NOON_MS / 1000)
    assert "predictedFundings" not in asked


def captures(tmp_path, *at_ms, predicted=PREDICTED):
    for t in at_ms:
        post, _ = hyperliquid(predicted)
        cap.append(tmp_path, cap.read(post=post, clock=lambda t=t: t / 1000, predicted=True))
    return wk.Reads(tmp_path)


def test_the_worker_gives_the_newest_capture_at_or_before_the_instant_and_its_age(tmp_path):
    reads = captures(tmp_path, NOON_MS, NOON_MS + 5 * MIN)
    got = reads.predicted("ETH", NOON_MS + 7 * MIN)
    assert got == {"rate": "0.0004", "t_ms": NOON_MS + 5 * MIN, "age_ms": 2 * MIN}
    #: A TYPICAL ORDER AT ITS CLOSE reads no capture after it
    assert reads.predicted("ETH", NOON_MS + 4 * MIN)["t_ms"] == NOON_MS
    assert reads.predicted("JUP", NOON_MS + 7 * MIN) is None
    assert reads.predicted("ETH", NOON_MS - MIN) is None


# -- AT-35: D2 and G4 -----------------------------------------------------------------------------------------------

def reading(cat=None) -> cm.Catalogue:
    doc = copy.deepcopy((cat or cm.load()).doc)
    doc["reads"] = {"predicted_funding": True}
    return cm.Catalogue(doc)


V3, V4 = cm.load(), reading()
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
