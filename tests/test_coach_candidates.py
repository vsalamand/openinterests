"""S3.4 OF THE PRE-ORDER REVIEW (technical design 2.3.0, AD-80, AD-82): the candidates and their false-discovery
control, PROFILE, the targets kept like the stops, G1's one set and its R proof. Done when (design §10): BH at 10 % over
the tried; promotion only for candidates; PROFILE silent under 20 trades and on a value not read at the order; a trade of
30 Oct with a take-profit under a day's move in the set, one without daily candles « not read »; the proof's n equals
the set's."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.account import context as C, insights as I
from openinterests.coach import candidates as CA, versions as V
from openinterests.market import horizon as hz
from openinterests.preorder import catalogue as cm, facts as fx
from tests.test_history_insights import H, T, entry_order, long_trade, order, record
from tests.test_preorder_facts import CLOSE, WEEK, account, profile_record, run, ticket

DAY = 86_400_000
#: 2026-10-30 08:00 UTC
OCT_30 = 1_793_347_200_000


# -- the false-discovery control -----------------------------------------------------------------------------------------

def test_benjamini_hochberg_at_10_percent_over_every_pair_tried():
    """Ten tried: p(i) ≤ i/10 × 0.10. 0.004 ≤ 0.01, 0.019 ≤ 0.02, 0.025 ≤ 0.03; 0.05 > 0.04 and every later one above its
    bound: the first three pass, the fourth not, although 0.05 alone would pass at 10 %."""
    ps = [0.05, 0.004, 0.6, 0.025, 0.019, 0.3, 0.9, 0.2, 0.08, 0.7]
    assert CA.benjamini_hochberg(ps) == [False, True, False, True, True, False, False, False, False, False]
    #: THE SAME p ON ONE PAIR TRIED PASSES: the control is over the tried, never over the promoted
    assert CA.benjamini_hochberg([0.05]) == [True]
    assert CA.benjamini_hochberg([]) == []


def _row(k, r, closed_ms, fired=("I1",), ran=(), shown=None, horizon="swing"):
    return {"k": k, "r": str(r), "closed_ms": closed_ms, "review": "reviewed",
            "reviews": [{"cloid": k, "horizon": horizon, "fired": list(fired), "ran": list(ran),
                         "shown": list(fired if shown is None else shown), "colours": {}}]}


def _account(n_hit, n_other, *, hit_r="-1", other_r="0.5", shown=None, now=CLOSE):
    """`n_hit` trades opened 13–21 UTC where I1 fired, `n_other` trades where I1 ran (another hour), each alternately
    before and within the last 8 weeks."""
    rows, per = [], {}
    for i in range(n_hit):
        k = f"h{i}"
        rows.append(_row(k, hit_r, now - (10 * WEEK if i % 2 else WEEK), shown=shown))
        per[k] = {"values": {"hour": "Opened 13–21 UTC"}}
    for i in range(n_other):
        k = f"o{i}"
        rows.append(_row(k, other_r, now - (10 * WEEK if i % 2 else WEEK), fired=(), ran=("I1",)))
        per[k] = {"values": {"hour": "Opened 00–08 UTC"}}
    costs = [{"key": [["hour", "Opened 13–21 UTC"]], "n": n_hit, "dollars": "-100"}]
    return {"rows": rows, "profiles": {"costs": costs, "per_trade": per}}


EFFECTS = {"I1@swing": {"kept": D("-0.3"), "n1": 30, "n0": 30}}


def test_a_candidate_is_promoted_only_past_20_fires_its_test_passed_and_its_sign_on_both_periods():
    got = CA.mine({"a": _account(24, 24, shown=())}, EFFECTS, now_ms=CLOSE)
    [c] = got["candidates"]
    assert got["tried"] == 1 and got["q"] == 0.10
    assert (c["id"], c["n1"], c["n0"], c["passed"], c["steady"], c["state"]) == (
        "hour=Opened 13–21 UTC|I1@swing", 24, 24, True, True, CA.PROMOTED)
    #: 19 FIRES: tried and passed, never promoted
    [c] = CA.mine({"a": _account(19, 24, shown=())}, EFFECTS, now_ms=CLOSE)["candidates"]
    assert c["passed"] and c["state"] == CA.PASSED
    #: A FACT WHOSE EFFECT IS NOT BELOW ZERO MAKES NO PAIR
    assert CA.mine({"a": _account(24, 24)}, {"I1@swing": {"kept": D("0.1")}}, now_ms=CLOSE)["tried"] == 0


def test_a_promoted_pair_whose_trades_showed_the_fact_is_that_fact_s_combined_reading():
    [c] = CA.mine({"a": _account(24, 24)}, EFFECTS, now_ms=CLOSE)["candidates"]
    assert c["shared"] == 24 and c["state"] == CA.COMBINED
    #: I2 BY ITS BAND, shown and fired alike (review of 4d572ce1)
    acc = _account(24, 24)
    for row in acc["rows"]:
        it = row["reviews"][0]
        it.update(fired=["I2"] if it["fired"] else [], ran=["I2"] if it["ran"] else [],
                  shown=["I2"] if it["shown"] else [], colours={"I2": "amber"} if it["fired"] else {})
    [c] = CA.mine({"a": acc}, {"I2:amber@swing": {"kept": D("-0.3"), "n1": 30, "n0": 30}}, now_ms=CLOSE)["candidates"]
    assert (c["unit"], c["shared"], c["state"]) == ("I2:amber@swing", 24, CA.COMBINED)


def test_a_candidate_s_state_changes_a_version_a_tried_one_never_does():
    packaged = cm.load().doc
    promoted = CA.mine({"a": _account(24, 24, shown=())}, {}, now_ms=CLOSE)
    assert promoted["tried"] == 0
    got = CA.mine({"a": _account(24, 24, shown=())}, EFFECTS, now_ms=CLOSE)
    doc, _p = V.next_version(packaged, None, {}, now_ms=CLOSE, candidates=got)
    assert doc["promoted"] == ["hour=Opened 13–21 UTC|I1@swing"]
    assert [c["kind"] for c in doc["changes"]] == ["base", "candidate"]
    same, _p = V.next_version(packaged, doc, {}, now_ms=CLOSE + DAY, candidates=got)
    assert same is None
    tried = CA.mine({"a": _account(19, 24, shown=())}, EFFECTS, now_ms=CLOSE)
    back, _p = V.next_version(packaged, doc, {}, now_ms=CLOSE + DAY, candidates=tried)
    assert back["promoted"] == [] and back["changes"][0]["before"] == CA.PROMOTED
    #: A TRIED OR PASSED ONE, ON A VERSION OF THE SAME BASE THAT NEVER PROMOTED IT: no version (review of 4d572ce1)
    assert tried["candidates"][0]["state"] == CA.PASSED
    assert V.next_version(packaged, back, {}, now_ms=CLOSE + 2 * DAY, candidates=tried)[0] is None
    #: NO CANDIDATES GIVEN (the mining skipped): nothing moves, the promoted kept
    kept, _p = V.next_version(packaged, doc, {}, now_ms=CLOSE + DAY, candidates=None)
    assert kept is None


# -- PROFILE at the order ------------------------------------------------------------------------------------------------

def _profile(acc_over=None, **rec_over):
    acc = account(record=profile_record(**rec_over), now_ms=CLOSE, **(acc_over or {}))
    return run(ticket(), None, acc)["PROFILE"]


def test_profile_fires_for_the_costliest_matched_profile_that_meets_the_rule():
    f = _profile()
    assert f["fired"] and f["colour"] == "amber" and f["right_kind"] == "r"
    assert f["figures"] == {"name": "ETH", "usd": "−$259.38", "n": "20", "r": "−20.0"}
    assert f["values"]["profile"]["filter"].startswith("p-") and f["values"]["profile"]["kept"] == "-0.6000"


def test_profile_silent_under_20_trades_on_the_profile_or_on_the_account():
    f = _profile(n=19)
    assert not f["fired"] and f["values"]["matched"][0]["why"] == "fewer than 20 trades"
    f = _profile(n=12, others=7)
    assert not f["fired"] and f["values"]["matched"][0]["why"] == "fewer than 20 trades on the account"


def test_profile_silent_when_its_cost_is_not_the_same_before_and_within_the_last_8_weeks():
    rec = profile_record()
    for t in rec["trades"]:
        if t["k"].startswith("p"):
            t["r"] = "0.6" if t["closed_ms"] > CLOSE - 8 * WEEK else "-2"
    f = run(ticket(), None, account(record=rec, now_ms=CLOSE))["PROFILE"]
    assert not f["fired"] and f["values"]["matched"][0]["why"] == "not the same sign before and within the last 8 weeks"


def test_profile_silent_on_a_value_not_read_at_the_order():
    """A profile resting on the prior level, the size or the paid funding never fires: the ticket does not read them."""
    rec = profile_record()
    rec["profiles"]["costs"][0]["key"] = [["prior", "Near prior high"]]
    f = run(ticket(), None, account(record=rec, now_ms=CLOSE))["PROFILE"]
    assert not f["fired"] and f["values"]["matched"] == [] and f["values"]["order"]["prior"] is None


def test_profile_title_is_his_own_name_exactly_or_what_costs_name_in_the_present():
    rec = profile_record()
    rec["profiles"]["costs"][0].update(key=[["hour", "Opened 08–13 UTC"]], name="Opened 08–13 UTC")
    acc = account(record=rec, now_ms=CLOSE)                                      # 10:00 UTC
    assert run(ticket(), None, acc)["PROFILE"]["figures"]["name"] == "Opening 08–13 UTC"
    own = {I.definition(rec["profiles"]["costs"][0]): "morning FOMO"}
    assert run(ticket(), None, dict(acc, names=own))["PROFILE"]["figures"]["name"] == "morning FOMO"


def test_profile_history_not_read_is_not_read_never_silent():
    acc = account(now_ms=CLOSE)
    acc["inputs"] = dict(acc["inputs"], History={"state": "not_read"})
    f = run(ticket(), None, acc)["PROFILE"]
    assert not f["fired"] and f["unread"] == ["History"]


# -- the targets kept like the stops, how a trade ended ------------------------------------------------------------------

def _targets(fills, *, records=None, orders=None):
    trades = I.trades_of(fills, [])
    I.stops(trades, records if records is not None else {}, orders if orders is not None else [])
    I.targets(trades, records if records is not None else {}, orders if orders is not None else [])
    return trades


def test_a_take_profit_in_the_kept_orders_is_the_trade_s_target_the_earliest_on_the_profit_side():
    fills = long_trade(T, oid=5, exit="110")
    orders = order(1, T - 10 * H, otype="Limit", side="B", status="filled", at=T - 10 * H) + entry_order(5, T) \
        + order(7, T + 60_000, otype="Take Profit Market", px="110", status="filled", at=T + H) \
        + order(8, T + 120_000, otype="Take Profit Market", px="99", status="canceled", at=T + 2 * 60_000)
    [t] = _targets(fills, orders=orders)
    assert (t["target_status"], t["target"], t["target_ms"]) == (I.TARGET_KNOWN, D("110"), T + 60_000)
    [row] = I.kept_trades([dict(t, net_usd=D(10))])
    assert (row["target"], row["target_status"], row["opened_ms"]) == ("110", "known", T)


def test_a_trade_covered_without_a_take_profit_is_without_a_target_uncovered_not_known_unread_not_read():
    fills = long_trade(T, oid=5)
    orders = order(1, T - 10 * H, otype="Limit", side="B", status="filled", at=T - 10 * H) + entry_order(5, T)
    assert _targets(fills, orders=orders)[0]["target_status"] == I.WITHOUT_TARGET
    assert _targets(fills, orders=entry_order(5, T))[0]["target_status"] == I.TARGET_NOT_KNOWN
    trades = I.trades_of(fills, [])
    I.targets(trades, None, orders)
    assert (trades[0]["target_status"], trades[0]["ended"]) == (I.NOT_READ, None)


def test_the_product_record_s_target_dated_at_its_press():
    fills = long_trade(T, oid=5)
    rec = dict(record("BTC", T - 5000, T + H, "92"), target="118")
    [t] = _targets(fills, records={"k": rec}, orders=entry_order(5, T))
    assert (t["target_status"], t["target"], t["target_ms"]) == (I.TARGET_KNOWN, D("118"), T - 5000)


def test_a_target_moved_after_the_entry_is_dated_at_its_order_the_original_one_kept_earliest():
    """REVIEW OF 4d572ce1: the record keeps the current target (« Move target » rewrites it); dated at its press, it
    beat the original take-profit the history keeps, and a far target moved near put the trade in G1's set."""
    fills = long_trade(T, oid=5, exit="105")
    rec = dict(record("BTC", T - 5000, T + H, "92"), target="105")
    orders = order(1, T - 10 * H, otype="Limit", side="B", status="filled", at=T - 10 * H) + entry_order(5, T) \
        + order(7, T + 60_000, otype="Take Profit Market", px="130", status="canceled", at=T + 30 * 60_000) \
        + order(8, T + 30 * 60_000, otype="Take Profit Market", px="105", status="filled", at=T + H)
    [t] = _targets(fills, records={"k": rec}, orders=orders)
    assert (t["target"], t["target_ms"]) == (D("130"), T + 60_000)
    #: AN EARLIER TRADE'S TAKE-PROFIT AT THE SAME PRICE NEVER DATES IT (second review of 4d572ce1)
    older = order(3, T - 9 * H, otype="Take Profit Market", px="105", status="canceled", at=T - 8 * H)
    [t] = _targets(fills, records={"k": rec}, orders=orders + older)
    assert (t["target"], t["target_ms"]) == (D("130"), T + 60_000)


def test_how_a_trade_ended_from_its_last_fill_s_order_never_from_the_price():
    fills = long_trade(T, oid=5)
    base = order(1, T - 10 * H, otype="Limit", side="B", status="filled", at=T - 10 * H) + entry_order(5, T)
    for otype, kind in (("Stop Market", "stop"), ("Take Profit Limit", "target"), ("Market", "closed")):
        [t] = _targets(fills, orders=base + order(6, T + 60_000, otype=otype, status="filled", at=T + H))
        assert t["ended"] == {"kind": kind, "ms": T + H}
    [t] = _targets(fills, orders=base)
    assert t["ended"]["kind"] == "closed"                                       # its order not kept


# -- G1's set and its proof ----------------------------------------------------------------------------------------------

def _daily(first_ms, n, rng="10"):
    """`n` closed Daily candles ending the day before `first_ms`, each of range `rng` around 100: an ATR 14 1D of
    `rng`."""
    start = (first_ms // DAY - n) * DAY
    return [[start + i * DAY, "100", str(100 + D(rng) / 2), str(100 - D(rng) / 2), "100", "1"] for i in range(n)]


def _store(coin, first_ms):
    rows = _daily(first_ms, 330)
    return {"candles": {coin: {"1d": {"from_ms": rows[0][0], "to_ms": first_ms + DAY, "rows": rows}}},
            "hours": {}, "funding": {}}


def test_a_trade_of_30_october_with_a_take_profit_under_a_day_s_move_is_in_g1_s_set_one_without_candles_not_read():
    near = _targets(long_trade(OCT_30, oid=5, exit="105"),
                    orders=order(1, OCT_30 - 10 * H, otype="Limit", side="B", status="filled", at=OCT_30 - 10 * H)
                    + entry_order(5, OCT_30) + order(7, OCT_30 + 60_000, otype="Take Profit Market", px="105",
                                                     status="filled", at=OCT_30 + H))
    far = _targets(long_trade(OCT_30, oid=15, exit="115", coin="ETH"),
                   orders=order(11, OCT_30 - 10 * H, otype="Limit", side="B", status="filled", at=OCT_30 - 10 * H,
                                coin="ETH") + entry_order(15, OCT_30, coin="ETH")
                   + order(17, OCT_30 + 60_000, otype="Take Profit Market", px="115", status="filled",
                           at=OCT_30 + H, coin="ETH"))
    bare = _targets(long_trade(OCT_30, oid=25, exit="105", coin="SOL"),
                    orders=order(21, OCT_30 - 10 * H, otype="Limit", side="B", status="filled", at=OCT_30 - 10 * H,
                                 coin="SOL") + entry_order(25, OCT_30, coin="SOL")
                    + order(27, OCT_30 + 60_000, otype="Take Profit Market", px="105", status="filled",
                            at=OCT_30 + H, coin="SOL"))
    trades = near + far + bare
    store = _store("BTC", OCT_30)
    store["candles"]["ETH"] = _store("ETH", OCT_30)["candles"]["ETH"]
    tagged = C.tag(trades, {"store": store, "missing": {}}, now_ms=OCT_30 + 2 * DAY)
    by = {C.key(t): tagged[C.key(t)]["target_near"] for t in trades}
    assert [by[C.key(t)] for t in trades] == [True, False, None]
    for t in trades:
        t.update(stop_status=I.STOP_KNOWN, r=D("0.5"))
    rows = I.kept_trades([dict(t, net_usd=D(5)) for t in trades])
    rows, g1 = I.g1_set(rows, by, None)
    assert g1 == {"keys": [C.key(near[0])], "n": 1, "r": "0.50"}
    #: A REVIEWED OPENING ENTRY'S RECORDED REASON DECIDES; A PASS WITHOUT THE CONTEXT KEEPS THE PREVIOUS SET
    rows[1]["reviews"] = [{"reason": hz.TARGET_NEAR, "at": OCT_30 + 3000}]       # its fill stamped 3 s before
    _rows, g1 = I.g1_set(rows, by, None)
    assert g1["n"] == 2
    #: AN ADD'S REVIEW, sent after the first fill, never decides for the trade (review of 4d572ce1)
    _rows, g1 = I.g1_set([dict(r, reviews=[{"reason": hz.TARGET_NEAR, "at": OCT_30 + H}]) if i == 1 else r
                          for i, r in enumerate(rows)], by, None)
    assert g1["n"] == 1
    _rows, kept = I.g1_set([dict(r, reviews=[]) for r in rows], None, rows)
    assert kept["n"] == 1


def test_g1_s_proof_is_his_r_over_the_set_its_n_the_set_s_and_the_market_figure_while_it_is_empty():
    t = str(D("662") + D("0.6") * D("8.6"))
    acc = account(record={"trades": [], "g1": {"keys": [f"k{i}" for i in range(8)], "n": 8, "r": "-4.48"}})
    f = run(ticket(target=t), None, acc)["G1"]
    cat = cm.load()
    assert cat.words(cat.row("G1", "swing"), "long", f["figures"], right_kind=f["right_kind"]) == (
        "Target too close", "−4.5R on 8 trades")
    assert f["values"]["set_n"] == len(acc["record"]["g1"]["keys"])
    for empty in ({"trades": [], "g1": {"keys": [], "n": 0, "r": "0.00"}}, {"trades": []}):
        f = run(ticket(target=t), None, account(record=empty))["G1"]
        assert cat.words(cat.row("G1", "swing"), "long", f["figures"], right_kind=f["right_kind"]) == (
            "Target too close", "0.6× a day's move")
    assert fx.r_text(D("-4.48")) == "−4.5" and fx.r_text(D("1.25")) == "+1.3"


def test_the_history_s_clock_skew_is_the_journal_s():
    """`insights.SKEW_MS` is written in the history, which imports nothing of the signed trading: equal to the
    journal's (full proof of 3c1b5109, run 50620397554, red on the import)."""
    from openinterests.account import insights
    from openinterests.orders import journal
    assert insights.SKEW_MS == journal.SKEW_MS
