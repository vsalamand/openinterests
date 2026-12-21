"""THE BOOK (epic-pre-order-review, technical design 2.5.0, S5.4: AD-96 to AD-98; AT-37 to AT-40). The decisions
service keeps the `l2Book` answers its ticket's quote reads and, while a review wants the coin, reads it again when its
newest read that reaches is 5 s old, at the finest aggregation that reaches, spent on the background's pacer
« preorder » through the raw reader. I5, D5 and T3 judge the kept reads at the review's instant. Their rows join the
catalogue with v0004 (S5.5): here a version is the packaged one plus the three intraday rows of `CATALOGUE.md`."""
from __future__ import annotations

import copy
import inspect
import json
from decimal import Decimal as D

import pytest

from openinterests.app import web_decide as W
from openinterests.market import candles as cd
from openinterests.market import horizon as hz
from openinterests.preorder import book as bk
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import review as rv
from openinterests.preorder import rules
from tests.test_preorder_facts import CLOSE, ticket, world

S = 1_000
AT = CLOSE + 600 * S                        # the review's instant, ten minutes after the close
INTRADAY = (hz.INTRADAY, hz.TARGET_NEAR)


def with_rows() -> cm.Catalogue:
    """The packaged version with I5 (Stop), D5 (Flow) and T3 (Target), intraday, words as `CATALOGUE.md` writes them."""
    doc = copy.deepcopy(cm.load("v0003").doc)
    for fid, family, left, right, order in (
            ("I5", "Stop", ("Stop may fill worse", "Stop may fill worse"), ("{usd} bids for {order}",
                                                                           "{usd} asks for {order}"), 902),
            ("D5", "Flow", ("Sellers stacked above", "Buyers stacked below"), ("{x}× the bids", "{x}× the asks"), 903),
            ("T3", "Target", ("Wall before target", "Wall before target"), ("{usd} sell at {price}",
                                                                         "{usd} buy at {price}"), 904)):
        doc["rows"].append({"id": fid, "family": family, "horizons": ["intraday"], "colour": "amber",
                            "trace_only": False, "order": order, "left": {"long": left[0], "short": left[1]},
                            "right": {"long": right[0], "short": right[1]}})
    return cm.Catalogue(doc)


CAT = with_rows()


def answer(t_ms, bids, asks):
    return {"coin": "ETH", "time": t_ms, "levels": [[{"px": str(p), "sz": str(s), "n": 1} for p, s in bids],
                                                    [{"px": str(p), "sz": str(s), "n": 1} for p, s in asks]]}


def read(t_ms, bids, asks, nsig=None) -> dict:
    return bk.parse(answer(t_ms, bids, asks), t_ms, nsig)


#: A BOOK AROUND $662 (the facts' world: ATR 14 1h $2): best bid 661.9, best ask 662.1, mid 662
BIDS = [(661.9, 10), (661.5, 10), (661, 10), (650, 50), (649.6, 14.6), (649, 1000)]
ASKS = [(662.1, 10), (662.5, 10), (663, 10), (665, 10), (669.4, 60), (671, 10)]


def run(fid, *, side="long", reads=(), h=INTRADAY, **over):
    if side == "short":
        over.setdefault("stop", "674")
    o = ticket(side=side, at_ms=AT, **over)
    got = fx.evaluate(o, world(), None, h, CAT, live={"book": {"reads": list(reads)}})
    return next(f for f in got if f["id"] == fid)


# -- AT-39: I5 and D5 -----------------------------------------------------------------------------------------------------

def test_at39_i5_the_bids_beyond_a_long_s_stop_thinner_than_the_order_at_its_stop():
    f = run("I5", size="100", reads=[read(AT - 2 * S, BIDS, ASKS)])
    #: 650 × 50 + 649.6 × 14.6 = $41,984 within 0.25 ATR 1h under the stop; the order, 100 at 650 = $65,000
    assert f["fired"] and f["figures"] == {"usd": "$42K", "order": "$65K"}
    assert CAT.words(CAT.row("I5", "intraday"), "long", f["figures"]) == ("Stop may fill worse", "$42K bids for $65K")
    assert D(f["values"]["resting_usd"]) == D("41984.16")


def test_at39_i5_silent_when_the_book_behind_the_stop_holds_the_order():
    assert not run("I5", size="50", reads=[read(AT - 2 * S, BIDS, ASKS)])["fired"]


def test_at39_i5_the_short_reads_the_asks_over_its_stop():
    asks = [(662.1, 10), (674, 5), (674.4, 5)]
    f = run("I5", side="short", size="20", reads=[read(AT - 2 * S, BIDS, asks)])
    #: 674 × 5 + 674.4 × 5 = $6,742 within 0.25 ATR 1h over the stop; the order, 20 at 674 = $13,480
    assert f["fired"] and f["figures"] == {"usd": "$6.7K", "order": "$13.5K"} and f["values"]["side"] == "asks"
    assert CAT.words(CAT.row("I5", "intraday"), "short", f["figures"])[1] == "$6.7K asks for $13.5K"
    assert not run("I5", side="short", size="10", reads=[read(AT - 2 * S, BIDS, asks)])["fired"]


def test_at39_i5_without_a_size_or_a_stop_does_not_apply_and_swing_has_no_row():
    assert not run("I5", size=None, reads=[read(AT - 2 * S, BIDS, ASKS)])["applicable"]
    assert not run("I5", stop=None, size="100", reads=[read(AT - 2 * S, BIDS, ASKS)])["applicable"]
    assert not run("I5", size="100", h=(hz.SWING, hz.DEFAULT), reads=[read(AT - 2 * S, BIDS, ASKS)])["applicable"]


def test_at39_d5_asks_stacked_2_4_times_the_bids_within_half_an_hour_s_move_of_the_mid():
    bids = [(661.9, 10), (661.5, 10), (661, 5)]
    asks = [(662.1, 20), (662.5, 30), (663, 10), (663.5, 1000)]
    r = read(AT - 2 * S, bids, asks)
    long = run("D5", reads=[r])
    #: mid 662, zone ±1: bids 661.9×10 + 661.5×10 + 661×5 = 16539; asks 662.1×20 + 662.5×30 + 663×10 = 39747
    assert long["fired"] and long["figures"] == {"x": "2.4"}
    assert CAT.words(CAT.row("D5", "intraday"), "long", long["figures"]) == ("Sellers stacked above", "2.4× the bids")
    assert not run("D5", side="short", reads=[r])["fired"]
    assert not run("D5", h=(hz.SWING, hz.DEFAULT), reads=[r])["applicable"]


# -- AT-40: T3 ------------------------------------------------------------------------------------------------------------

def test_at40_a_wall_between_entry_and_target_on_two_reads_30_s_apart_fires():
    f = run("T3", target="670", reads=[read(AT - 2 * S, BIDS, ASKS), read(AT - 32 * S, BIDS, ASKS)])
    assert f["fired"] and f["figures"] == {"usd": "$40.2K", "price": "$669.40"}
    assert CAT.words(CAT.row("T3", "intraday"), "long", f["figures"]) == ("Wall before target", "$40.2K sell at $669.40")


def test_at40_a_wall_on_one_read_only_is_silent_and_read():
    f = run("T3", target="670", reads=[read(AT - 2 * S, BIDS, ASKS)])
    assert not f["fired"] and f["read"] and f["values"]["wall"] == "candidate"
    gone = [a for a in ASKS if a[0] != 669.4]
    f = run("T3", target="670", reads=[read(AT - 2 * S, BIDS, ASKS), read(AT - 32 * S, BIDS, gone)])
    assert not f["fired"] and f["read"] and f["values"]["wall"] == "not confirmed"


def test_at40_a_wall_beyond_the_target_is_silent():
    assert not run("T3", target="668", reads=[read(AT - 2 * S, BIDS, ASKS), read(AT - 32 * S, BIDS, ASKS)])["fired"]


def test_at40_the_older_read_at_another_aggregation_does_not_confirm():
    f = run("T3", target="670", reads=[read(AT - 2 * S, BIDS, ASKS), read(AT - 32 * S, BIDS, ASKS, nsig=4)])
    assert not f["fired"] and f["values"]["wall"] == "candidate"


# -- AT-37, AT-38: freshness and depth ------------------------------------------------------------------------------------

@pytest.mark.parametrize("fid,over", [("I5", {"size": "100"}), ("D5", {}), ("T3", {"target": "670"})])
def test_at37_a_book_10_s_old_is_not_read_and_says_book(fid, over):
    f = run(fid, reads=[read(AT - 10 * S, BIDS, ASKS)], **over)
    assert not f["fired"] and not f["read"] and f["unread"] == ["Book"]
    assert run(fid, reads=[read(AT - 9 * S, BIDS, ASKS), read(AT - 39 * S, BIDS, ASKS)], **over)["read"]
    assert run(fid, reads=[], **over)["unread"] == ["Book"]


def test_at38_a_price_beyond_the_deepest_level_of_a_full_side_is_not_read():
    #: 20 levels a side, ten cents apart: the bids reach 660.0, the stop's zone needs 649.5
    bids = [(round(661.9 - i * 0.1, 1), 10) for i in range(20)]
    asks = [(round(662.1 + i * 0.1, 1), 10) for i in range(20)]
    f = run("I5", size="100", reads=[read(AT - 2 * S, bids, asks)])
    assert not f["read"] and f["unread"] == ["Book"] and f["values"]["book"] == "not deep enough"
    #: A COARSER AGGREGATION THAT REACHES: a level counts within half its step of the zone ($0.10 at nSigFigs 4); at
    #: nSigFigs 3 ($1, twice the zone) within a full step, an upper bound
    finer = [(661.9, 10), (655, 10), (650, 60), (648, 10)] + [(647 - i * 0.1, 1) for i in range(16)]
    f = run("I5", size="100", reads=[read(AT - 2 * S, finer, asks, nsig=4), read(AT - 1 * S, bids, asks)])
    assert f["read"] and f["values"]["book_nsig"] == 4 and D(f["values"]["resting_usd"]) == D("39000")
    coarse = [(661.9, 10), (660, 10), (650, 60), (640, 10)] + [(630 - i * 10, 1) for i in range(16)]
    f = run("I5", size="100", reads=[read(AT - 2 * S, coarse, asks, nsig=3), read(AT - 1 * S, bids, asks)])
    assert f["read"] and f["values"]["bound"] == "upper" and D(f["values"]["resting_usd"]) == D("39000")


def test_the_review_reads_no_book_and_records_the_book_s_state():
    class Maps:
        def map(self, coin, now_ms=None):
            return world()
    order = ticket(size="100", target="668")
    got = rv.run(order, AT, maps=Maps(), account=None, catalogue=CAT,
                 live={"book": {"reads": [read(AT - 2 * S, BIDS, ASKS)]}})
    assert got["horizon"]["value"] == hz.INTRADAY and got["inputs"]["Book"] == {"state": "read", "age_s": 2.0}
    needs = got["book_needs"]
    #: THE FARTHEST PRICES: the stop's zone under 650 (649.5) and the entry's half hour above 662 (663)
    assert D(needs["low"]) == D("649.5") and D(needs["high"]) == D("668")
    #: A VERSION WITHOUT A BOOK ROW (v0003): nothing wanted, no Book input
    plain = rv.run(order, AT, maps=Maps(), account=None, catalogue=cm.load("v0003"), live=None)
    assert plain["book_needs"] is None and "Book" not in plain["inputs"]


def test_a_book_fact_s_proof_moving_is_not_a_new_state():
    t = rv.ticket_of(ticket())
    a = [{"id": "D5", "left": "Sellers stacked above", "right": "2.4× the bids", "colour": "amber"}]
    b = [dict(a[0], right="2.6× the bids")]
    assert rv.hash_of(t, a) == rv.hash_of(t, b)
    assert rv.hash_of(t, a) != rv.hash_of(t, [dict(a[0], colour="red")])
    i1 = [{"id": "I1", "left": "Stop too tight", "right": "0.4× an hour's move", "colour": "amber"}]
    assert rv.hash_of(t, i1) != rv.hash_of(t, [dict(i1[0], right="0.5× an hour's move")])


def test_i5_does_not_apply_to_a_typical_order():
    assert "I5" in fx.TYPICAL_NA


# -- AT-37: the books kept, wanted and read again -------------------------------------------------------------------------

class Post:
    def __init__(self, clock, bids=BIDS, asks=ASKS):
        self.clock, self.bodies, self.bids, self.asks = clock, [], bids, asks

    def __call__(self, body):
        self.bodies.append(dict(body))
        return answer(int(self.clock() * 1000), self.bids, self.asks)


class Pacer:
    def __init__(self, deferred=False):
        self.spent, self.deferred = [], deferred

    def spend(self, w):
        if self.deferred:
            raise cd.Deferred(6)
        self.spent.append(w)


def books(tmp_path, t, **kw):
    clock = {"t": t / 1000}
    post = Post(lambda: clock["t"], **kw)
    b = bk.Books(tmp_path, post=post, clock=lambda: clock["t"], pacer=Pacer())
    b.start = lambda: b                        # the thread not started: the turns driven by the test
    return b, post, clock


NEEDS = {"low": "649.5", "high": "668"}
DENSE_BIDS = [(round(3000 - 0.1 * i, 1), 1) for i in range(20)]
DENSE_ASKS = [(round(3000.1 + 0.1 * i, 1), 1) for i in range(20)]
NEEDS_FAR = {"low": "2984.5", "high": "3060", "stop": {"low": "2984.5", "high": "2985.5"}}


def test_at37_a_quote_s_read_is_kept_and_given_newest_first(tmp_path):
    b, _post, _clock = books(tmp_path, AT)
    b.note("ETH", answer(AT - 3 * S, BIDS, ASKS), AT)
    b.note("ETH", answer(AT - 3 * S, BIDS, ASKS), AT)                 # the same read, once
    b.note("ETH", answer(AT - 1 * S, BIDS, ASKS), AT)
    got = b.of("ETH", AT)["reads"]
    assert [r["t_ms"] for r in got] == [AT - 1 * S, AT - 3 * S] and got[0]["bids"][0] == (D("661.9"), D("10"))
    assert b.of("ETH", AT + 61 * S)["reads"] == [] and b.of("BTC", AT)["reads"] == []


def test_at37_a_book_dated_ahead_of_its_read_is_never_fresher_than_its_read(tmp_path):
    #: A `time` AHEAD OF THE CLOCK (Hyperliquid's, or the clock stepped back): dated at the read, never ahead of it
    b, post, _clock = books(tmp_path, AT)
    b.note("ETH", answer(AT + 600 * S, BIDS, ASKS), AT)
    [kept] = b.of("ETH", AT)["reads"]
    assert kept["t_ms"] == AT and b.of("ETH", AT + 61 * S)["reads"] == []
    b.want("ETH", NEEDS, AT + 6 * S)
    assert b.run_once(AT + 6 * S) == 1 and len(post.bodies) == 1
    #: A READ KEPT BEFORE THE CLOCK STEPPED BACK is ahead of the review: not read, never fresh, never due
    for fid, over in (("I5", {"size": "100"}), ("D5", {}), ("T3", {"target": "670"})):
        assert run(fid, reads=[read(AT + 5 * S, BIDS, ASKS)], **over)["unread"] == ["Book"], fid
    b, post, _clock = books(tmp_path, AT)
    b._reads["ETH"] = [dict(kept, t_ms=AT + 5 * S)]
    b.want("ETH", NEEDS, AT)
    assert b.run_once(AT) == 1 and len(post.bodies) == 1


def test_at39_i5_on_a_read_coarser_than_half_its_zone_fires_only_when_even_its_bound_is_thinner():
    #: ATR 14 1h $2: the zone 0.5 under the stop 650; at nSigFigs 3 the step is $1, twice the zone: every level a full
    #: step around the zone counts (an upper bound of the depth, whatever the aggregation's rounding), and I5 fires only
    #: when even that bound is below the order — never « not read » for a coarse book
    thick = read(AT - 2 * S, [(662, 10), (650, 50), (649, 1000)], [(663, 10)], nsig=3)
    f = run("I5", size="100", reads=[thick])
    assert f["read"] and not f["fired"] and f["values"]["bound"] == "upper"
    thin = read(AT - 2 * S, [(662, 10), (650, 20), (640, 1000)], [(663, 10)], nsig=3)
    f = run("I5", size="100", reads=[thin])
    assert f["fired"] and D(f["values"]["resting_usd"]) == D("13000") and f["values"]["bound"] == "upper"
    #: A FINE READ THAT REACHES IS PREFERRED, judged on its zone widened by half its step
    fine = read(AT - 3 * S, BIDS, ASKS, nsig=4)
    f = run("I5", size="100", reads=[thick, fine])
    assert f["values"]["book_nsig"] == 4 and f["values"]["bound"] == "zone" and f["fired"]


def test_at37_the_stop_s_zone_is_read_at_its_own_aggregation_in_turn_with_the_farthest_need(tmp_path):
    #: ETH at $3,000, its book read 20 levels ten cents apart: the target $60 away needs nSigFigs 3 ($10), the stop's
    #: zone $15.5 away nSigFigs 4 ($1)
    b, post, clock = books(tmp_path, AT, bids=DENSE_BIDS, asks=DENSE_ASKS)
    b.note("ETH", answer(AT, DENSE_BIDS, DENSE_ASKS), AT)
    b.want("ETH", NEEDS_FAR, AT)
    clock["t"] = (AT + 6 * S) / 1000
    assert b.run_once(AT + 6 * S) == 1 and post.bodies[-1].get("nSigFigs") == 4      # the stop's zone first
    b.note("ETH", answer(AT + 6 * S, [(3000 - i, 1) for i in range(20)], [(3000 + i, 1) for i in range(1, 21)]),
           AT + 6 * S, 4)
    clock["t"] = (AT + 12 * S) / 1000
    assert b.run_once(AT + 12 * S) == 1 and post.bodies[-1].get("nSigFigs") == 3      # then the farthest need
    clock["t"] = (AT + 18 * S) / 1000
    assert b.run_once(AT + 18 * S) == 1 and post.bodies[-1].get("nSigFigs") == 4      # in turn, at its own


def test_a_quote_noted_on_its_whole_second_keeps_the_refresh_s_read_of_that_second(tmp_path):
    #: THE DESK'S CLOCK IS IN WHOLE SECONDS, THE REFRESH'S IN MILLISECONDS: within `CLOCK_SLACK_MS`, never dropped
    b, _post, _clock = books(tmp_path, AT)
    b.note("ETH", answer(AT + 700, BIDS, ASKS), AT + 700, 4)                        # the refresh, at .700
    b.note("ETH", answer(AT + 400, BIDS, ASKS), AT)                                 # the quote, noted at .000
    assert [(r["t_ms"], r["nsig"]) for r in b.of("ETH", AT)["reads"]] == [(AT + 700, 4), (AT, None)]
    assert run("I5", size="100", reads=b.of("ETH", AT)["reads"])["read"]


def test_each_span_is_read_again_within_5_s_two_reads_a_turn_at_most(tmp_path):
    #: TWO SPANS AT TWO AGGREGATIONS: each read again 5 s after its own last read, never left 10 s (`STALE_MS`) old
    b, post, clock = books(tmp_path, AT, bids=DENSE_BIDS, asks=DENSE_ASKS)
    b.note("ETH", answer(AT, DENSE_BIDS, DENSE_ASKS), AT)
    b.want("ETH", NEEDS_FAR, AT)
    sent = []
    for s in range(0, 21):
        clock["t"] = (AT + s * S) / 1000
        if b.run_once(AT + s * S):
            sent.append((s, b._last["ETH"]))
    stops, alls = [s for s, span in sent if span == "stop"], [s for s, span in sent if span == "all"]
    assert stops[:2] == [0, 5] and alls[:2] == [1, 6] and len(post.bodies) == len(sent)
    #: EACH SPAN READ AGAIN WITHIN ITS 5 S AND THE LOOP'S SECOND: never 10 s old
    for got in (stops, alls):
        assert len(got) >= 4 and max(b - a for a, b in zip(got, got[1:])) <= 6


def test_an_aggregation_whose_newest_read_no_longer_reaches_is_not_chosen_again(tmp_path):
    b, _post, _clock = books(tmp_path, AT, bids=DENSE_BIDS, asks=DENSE_ASKS)
    deep = ([(3000 - 10 * i, 1) for i in range(20)], [(3000 + 10 * i, 1) for i in range(1, 21)])
    b.note("ETH", answer(AT - 40 * S, *deep), AT - 40 * S, 3)
    b.note("ETH", answer(AT - 20 * S, DENSE_BIDS, DENSE_ASKS), AT - 20 * S, 3)       # the book thickened
    b.want("ETH", {"low": "2940", "high": "3060"}, AT)
    b._missed[("ETH", "all")] = 3                                                     # the last read at 3 fell short
    assert b.due("ETH", b.wanted(AT)["ETH"], AT) == (True, 2, "all")


def test_at37_read_again_after_5_s_and_not_before_one_read_a_coin_each_5_s(tmp_path):
    b, post, clock = books(tmp_path, AT)
    b.note("ETH", answer(AT, BIDS, ASKS), AT)
    b.want("ETH", NEEDS, AT)
    assert b.run_once(AT + 4 * S) == 0 and post.bodies == []
    clock["t"] = (AT + 5 * S) / 1000
    assert b.run_once(AT + 5 * S) == 1 and post.bodies == [{"type": "l2Book", "coin": "ETH"}]
    assert b._pacer.spent == [bk.WEIGHT]
    assert b.run_once(AT + 9 * S) == 0
    assert b.run_once(AT + 10 * S) == 1


def test_at37_a_read_deferred_past_its_turn_is_skipped_and_the_book_ages(tmp_path):
    b, post, _clock = books(tmp_path, AT)
    b._pacer = Pacer(deferred=True)
    b.want("ETH", NEEDS, AT)
    assert b.run_once(AT) == 0 and post.bodies == [] and b.status["skipped"] == 1


def test_at37_a_failed_read_is_skipped(tmp_path):
    b, _post, _clock = books(tmp_path, AT)

    def down(body):
        raise OSError("down")
    b.post = down
    b.want("ETH", NEEDS, AT)
    assert b.run_once(AT) == 0 and b.status["failed"] == 1 and b.of("ETH", AT)["reads"] == []


def test_at37_the_want_lapses_75_s_after_the_last_request(tmp_path):
    b, post, clock = books(tmp_path, AT)
    b.want("ETH", NEEDS, AT)
    assert "ETH" in b.wanted(AT + 74 * S) and "ETH" not in b.wanted(AT + 75 * S)
    clock["t"] = (AT + 80 * S) / 1000
    assert b.run_once(AT + 80 * S) == 0 and post.bodies == []


def test_at37_a_limit_ticket_s_requests_60_s_apart_each_find_a_fresh_read_and_one_30_s_older(tmp_path):
    b, _post, clock = books(tmp_path, AT)
    for at in (AT, AT + 60 * S):
        b.want("ETH", NEEDS, at)
        for t in range(at, at + 60 * S, S):
            clock["t"] = t / 1000
            b.run_once(t)
        ask = at + 60 * S - 1
        reads = b.of("ETH", ask)["reads"]
        assert ask - reads[0]["t_ms"] < bk.BOUND_MS
        assert any(25 * S <= reads[0]["t_ms"] - r["t_ms"] <= 35 * S and r["nsig"] == reads[0]["nsig"] for r in reads)


def test_at37_the_refresh_spends_on_the_background_s_pacer_preorder(tmp_path):
    clock = {"t": AT / 1000}
    post = Post(lambda: clock["t"])
    b = bk.Books(tmp_path, post=post, clock=lambda: clock["t"])
    b.start = lambda: b
    b.want("ETH", NEEDS, AT)
    assert b.run_once(AT) == 1
    window = json.loads((tmp_path / "reads" / "window.json").read_text())
    assert [s[1:] for s in window] == [[bk.WEIGHT, "preorder"]] and "preorder" in cd.BACKGROUND


def test_at38_a_need_beyond_the_full_precision_book_reads_the_coarsest_needed(tmp_path):
    bids = [(round(661.9 - i * 0.1, 1), 10) for i in range(20)]
    asks = [(round(662.1 + i * 0.1, 1), 10) for i in range(20)]
    b, post, clock = books(tmp_path, AT, bids=bids, asks=asks)
    b.note("ETH", answer(AT, bids, asks), AT)
    b.want("ETH", {"low": "640", "high": "668"}, AT)
    #: 22 from the mid: 20 levels of n = 3 reach $20, of n = 2 $200 — the read at n = 2
    assert b.run_once(AT) == 1 and post.bodies == [{"type": "l2Book", "coin": "ETH", "nSigFigs": 2}]


def test_the_l2book_weight_is_the_budget_s():
    from openinterests.orders import budget
    assert "l2Book" in budget.LIGHT and budget.weight({"type": "l2Book", "coin": "ETH"}) == bk.WEIGHT


def test_the_aggregation_s_step_and_its_estimate():
    assert bk.step(None, 662) == 0 and bk.step(5, D("662")) == D("0.01") and bk.step(3, 662) == 1
    assert bk.step(2, D("0.0412")) == D("0.001")
    assert bk.nsig_for(D("662"), D("0.2")) == 5 and bk.nsig_for(D("662"), 30) == 2


# -- the desk: the quote's reads noted, the raw reader, the route's want --------------------------------------------------

def test_the_quote_s_and_the_limit_s_book_reads_are_noted():
    for fn in (W.Desk._quote_inputs, W.Desk._entry_at):
        assert "self._noting(coin," in inspect.getsource(fn)


def test_the_desk_notes_the_quote_s_book_and_reads_again_through_the_raw_reader(tmp_path):
    class Service:
        _momentum = tmp_path

    raw = []

    def inner(body):
        raw.append(body)
        return answer(AT, BIDS, ASKS)

    def charged(body):
        raise AssertionError("the pages' budget never pays for the refresh")
    charged.__wrapped__ = inner
    desk = W.Desk.__new__(W.Desk)
    desk.service, desk.clock = Service(), lambda: AT / 1000
    Service._reader = staticmethod(charged)
    got = desk._noting("ETH", lambda body: answer(AT - S, BIDS, ASKS))({"type": "l2Book", "coin": "ETH"})
    assert got["time"] == AT - S and [r["t_ms"] for r in desk.books.of("ETH", AT)["reads"]] == [AT - S]
    desk._noting("ETH", lambda body: {"universe": []})({"type": "meta"})          # another read: not a book
    assert len(desk.books.of("ETH", AT)["reads"]) == 1
    desk.books.post({"type": "l2Book", "coin": "ETH"})
    assert raw == [{"type": "l2Book", "coin": "ETH"}]


def test_a_note_that_fails_is_never_felt_by_the_quote(tmp_path):
    desk = W.Desk.__new__(W.Desk)
    desk.clock = lambda: AT / 1000

    class Broken:
        def note(self, *a, **k):
            raise RuntimeError("broken")
    desk.books = Broken()
    assert desk._noting("ETH", lambda body: {"levels": "x"})({"type": "l2Book", "coin": "ETH"}) == {"levels": "x"}


def test_the_book_s_rules_are_the_review_s_own():
    assert (rules.I5_ZONE_ATR_1H, rules.D5_ZONE_ATR_1H, rules.D5_TIMES, rules.T3_TIMES) == (
        D("0.25"), D("0.5"), D("2"), D("5"))
    assert set(fx.BOOK_FACTS) <= set(fx.FACTS) and set(fx.BOOK_FACTS) <= set(cm.load().ids)
