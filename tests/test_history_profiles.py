"""THE PROFILES READ AT EACH TRADE'S DATE (epic history report, S2; `account.context`, `account.profiles`, the pass in
`account.insights`): each trade's eleven dimension values from data before its first fill, its 1 % read, and the
account's profiles formed, filtered, de-duplicated, ranked, marked and named as the validated mock-ups do. One test per
row of the story's I/O matrix, on synthetic fills, candles and funding — no network (Vincent's kept account:
`test_history_insights_kept`)."""
from __future__ import annotations

import json
import math
from decimal import Decimal as D

import pytest

from openinterests.account import context as C, files as af, insights as I, profiles as P
from openinterests.market import interpretation, market_reading
from tests.test_history_insights import (A, B2, H, NET, T, Hyperliquid, funding_row, judged, long_trade, run,
                                         short_trade)

DAY, H4 = 86_400_000, 4 * H
#: A FIRST FILL MID-DAY: 13:30 UTC
T0 = T // DAY * DAY + 13 * H + 30 * 60_000
NOW = T0 + 30 * DAY


def series(coin, interval, start, n, f) -> list:
    """`n` candles of `interval` from `start` as Hyperliquid answers them, closes on `f(i)`."""
    step = C.STEP[interval]
    out = []
    for i in range(n):
        c, o = D(str(round(f(i), 4))), D(str(round(f(i - 1), 4)))
        out.append({"t": start + i * step, "T": start + (i + 1) * step - 1, "s": coin, "i": interval, "o": str(o),
                    "c": str(c), "h": str(max(o, c) * D("1.004")), "l": str(min(o, c) * D("0.996")), "v": "1000",
                    "n": 10})
    return out


def market(hl, coin, f=lambda i: 100 + 0.3 * i + 3 * math.sin(i / 5), days=400):
    """`coin`'s Daily and 4h candles in the double, from `days` before T0 to NOW."""
    d0, h0 = T0 // DAY * DAY - days * DAY, T0 // H4 * H4 - days * 6 * H4
    hl.candles[(coin, "1d")] = series(coin, "1d", d0, (NOW - d0) // DAY, f)
    hl.candles[(coin, "4h")] = series(coin, "4h", h0, (NOW - h0) // H4, lambda i: f(i / 6))


def rate(coin, hour_ms, r):
    return {"coin": coin, "fundingRate": str(r), "premium": "0", "time": hour_ms + 59}


def as_store(hl) -> dict:
    """The context store as a pass leaves it, from the double's candles and rates, everything kept to NOW."""
    store = {"candles": {}, "hours": {}, "funding": {}}
    for (coin, iv), rows in hl.candles.items():
        if iv == "1h":
            continue
        store["candles"].setdefault(coin, {})[iv] = {
            "rows": [[k["t"], k["o"], k["h"], k["l"], k["c"], k["v"]] for k in rows if k["T"] < NOW],
            "from_ms": rows[0]["t"], "to_ms": NOW}
    for coin, rows in hl.rates.items():
        store["funding"][coin] = {str(x["time"] // H * H): x["fundingRate"] for x in rows}
    return {"store": store, "missing": {}}


def values_of(trades, got, now_ms=NOW) -> dict:
    return C.tag(trades, got, now_ms=now_ms)


def one(trades, got, t) -> dict:
    return values_of(trades, got)[C.key(t)]


def row(key, values, net, closed, r=None) -> dict:
    return {"key": key, "values": values, "net": D(str(net)), "closed_ms": closed, "r": None if r is None else D(str(r))}


def by_name(rep) -> dict:
    return {p["name"]: p for p in rep["costs"] + rep["pays"]}


# -- HR-REQ-30: no look-ahead ---------------------------------------------------------------------------------------

def test_values_come_from_the_previous_closed_day_the_entry_hour_s_funding_and_trades_closed_before():
    hl = Hyperliquid()
    market(hl, "BTC")
    #: FIVE TRADES CLOSED BEFORE, OF 100 EACH; the trade at T0 sized 1 (100); one closed after it, sized 50
    fills = [x for i in range(5) for x in long_trade(T0 - (10 - i) * DAY, oid=10 + 2 * i)]
    fills += long_trade(T0, oid=40, hold=2 * H) + long_trade(T0 + 3 * H, oid=50, sz="50", hold=H)
    trades = judged(fills)
    t = next(x for x in trades if x["opened_ms"] == T0)
    hour = T0 // H * H
    hl.rates["BTC"] = [rate("BTC", hour, "0.00002"), rate("BTC", hour + H, "-0.001")]
    got = one(trades, as_store(hl), t)["values"]
    assert got["size"] == "Usual size" and got["funding"] == "Paying funding"
    #: THE DAILY IS THE OUTLOOK'S OWN STATE AT THE FIRST FILL (HR-REQ-34), the day in progress not among its candles
    daily = [C._candles([[k["t"], k["o"], k["h"], k["l"], k["c"], k["v"]]])[0] for k in hl.candles[("BTC", "1d")]]
    st = interpretation.market_state("BTC", daily, at_ms=T0, sessions=False)
    assert got["daily"] == P.trend_name(st["state"], "Long", "1D")
    #: EVERYTHING AFTER THE FIRST FILL CHANGED: the day in progress and after, the 4h candle in progress and after, the
    #: next hour's funding, a trade closed after it — no value moves
    later = Hyperliquid()
    later.candles = {k: [dict(c, h=str(D(c["h"]) * 3), c=str(D(c["c"]) * 2), o=str(D(c["o"]) * 2))
                         if c["t"] + C.STEP[k[1]] > T0 // H * H else c for c in v] for k, v in hl.candles.items()}
    later.rates["BTC"] = [rate("BTC", hour, "0.00002"), rate("BTC", hour + H, "0.5")]
    assert one(trades, as_store(later), t)["values"] == got
    #: …AND THE PREVIOUS CLOSED DAY IS READ: its high moved onto the entry price, « Near prior high »
    moved = Hyperliquid()
    moved.candles, moved.rates = dict(hl.candles), hl.rates
    prev = T0 // DAY * DAY - DAY
    moved.candles[("BTC", "1d")] = [dict(c, h="100.5") if c["t"] == prev else c for c in hl.candles[("BTC", "1d")]]
    assert one(trades, as_store(moved), t)["values"]["prior"] == "Near prior high"


def test_the_prior_levels_are_the_chart_s_key_levels_daily_and_weekly_at_any_instant():
    """The account's PDH, PDL, PWH, PWL (computed in `account/`, which never imports the strategies' package) equal the
    chart's `levels.key_levels` at every hour across weeks, ties, the history's start and a listing mid-week included."""
    from openinterests.ideas.strategies import levels
    start = 1_700_006_400_000 // C.DAY * C.DAY + 3 * C.DAY                    # a Thursday: the first week not covered
    daily = [{"t": start + i * C.DAY, "o": 100.0, "c": 100.0, "h": 100.0 + (i * 7) % 5, "l": 90.0 - (i * 3) % 4}
             for i in range(40)]
    checked = 0
    for at in range(start, start + 42 * C.DAY, 3 * C.H + 1_234):
        theirs = {x["name"]: D(x["price"]) for x in levels.key_levels(daily, [], at_ms=at)
                  if x["name"] in ("PDH", "PDL", "PWH", "PWL")}
        assert C.prior_levels(daily, at_ms=at) == theirs, at
        checked += len(theirs) == 4
    assert checked > 100


def test_size_against_the_median_before_added_while_losing_and_funding_against_the_base_rate():
    """DIM-6, DIM-7, DIM-11: the largest notional held against the median of the trades closed before (over 1.5×
    large, under half small); an opening fill below a long's average entry so far; a long paying above the base rate
    only, a short below zero."""
    hl = Hyperliquid()
    market(hl, "BTC")
    fills = [x for i in range(5) for x in long_trade(T0 - (10 - i) * DAY, oid=10 + 2 * i)]
    big, small, added, more = T0, T0 + DAY, T0 + 2 * DAY, T0 + 3 * DAY
    fills += long_trade(big, oid=40, sz="2") + long_trade(small, oid=42, sz="0.4")
    from tests.test_history_insights import fill
    #: A LONG BOUGHT AT 100, THEN 1 MORE AT 98 (below its average: added while losing), sold at 101
    fills += [fill(added, "B", "1", "0", "100", oid=44), fill(added + H, "B", "1", "1", "98", oid=45),
              fill(added + 2 * H, "A", "2", "2", "101", oid=46, pnl="4")]
    #: …AND ONE BOUGHT AT 100, THEN 1 MORE AT 102: no add to a loser
    fills += [fill(more, "B", "1", "0", "100", oid=47), fill(more + H, "B", "1", "1", "102", oid=48),
              fill(more + 2 * H, "A", "2", "2", "103", oid=49, pnl="4")]
    fills += short_trade(T0 + 4 * DAY, oid=50)
    trades = judged(fills)
    for at in (big, small, added, more, T0 + 4 * DAY):
        hl.rates.setdefault("BTC", []).append(rate("BTC", at // H * H, "0.00001"))     # positive, under the base rate
    got = {t["opened_ms"]: one(trades, as_store(hl), t)["values"] for t in trades if t["opened_ms"] >= T0}
    assert got[big]["size"] == "Large size" and got[small]["size"] == "Small size"
    assert got[added]["added"] == "Added to losers" and got[more]["added"] == "No adds to losers"
    assert got[big]["funding"] == "No funding paid" and got[T0 + 4 * DAY]["funding"] == "No funding paid"
    hl.rates["BTC"] = [rate("BTC", T0 + 4 * DAY, "-0.00001")]
    short = next(t for t in trades if t["opened_ms"] == T0 + 4 * DAY)
    assert one(trades, as_store(hl), short)["values"]["funding"] == "Paying funding"


# -- HR-REQ-31, HR-REQ-32, HR-REQ-33: reach and failures --------------------------------------------------------------

def test_a_trade_before_the_candles_reach_is_not_read_on_them_and_out_of_their_profiles_only(tmp_path):
    hl = Hyperliquid()
    market(hl, "BTC", days=1300)
    old_at = T0 - 900 * DAY
    hl.fills[A] = long_trade(old_at, oid=1, exit="90", hold=H // 2) + long_trade(T0, oid=3, exit="90", hold=H // 2) \
        + long_trade(T0 + DAY, oid=5, hold=2 * H)
    hl.orders[A] = []
    got = run(tmp_path, hl, now_ms=NOW)
    [(old, v)] = [(k, v) for k, v in got["profiles"]["per_trade"].items() if k.startswith(f"BTC@{old_at}-")]
    #: 4h: Hyperliquid serves 5 000 bars, some 833 days from NOW: 900 days before T0 is past it; the Daily reaches it
    assert v["values"]["h4"] is None and v["not_read"]["h4"] == "before the 4h candles' reach"
    assert v["values"]["daily"] is not None and got["last"]["context"]["status"] == C.COMPLETE
    listed = got["profiles"]["costs"] + got["profiles"]["pays"]
    assert [p for p in listed if old in p["trades"]]                # in the profiles of the other dimensions…
    assert not [p for p in listed if old in p["trades"] and "h4" in p["values"]]       # …never on the 4h


@pytest.mark.parametrize("down, dim", [("candleSnapshot", "daily"), ("fundingHistory", "funding")])
def test_a_failed_read_is_not_read_with_its_reason_then_read_at_the_next_due_pass(tmp_path, down, dim):
    hl = Hyperliquid()
    market(hl, "BTC")
    hl.fills[A] = long_trade(T0, oid=1, exit="90", hold=3 * H) + long_trade(T0 + DAY, oid=3)
    hl.orders[A] = []
    #: TWO HOURS INSIDE THE LOSING TRADE, never 1 % its way; each entry hour's funding rate
    hl.candles[("BTC", "1h")] = series("BTC", "1h", -(-T0 // H) * H, 2, lambda i: 100)
    hl.rates["BTC"] = [rate("BTC", at // H * H, "0.00002") for at in (T0, T0 + DAY)]
    hl.down = {down}
    got = run(tmp_path, hl, now_ms=NOW)
    ctx = got["last"]["context"]
    assert ctx["status"] == C.PARTIAL and any(f"{down} down" in r for r in ctx["reasons"])
    per = got["profiles"]["per_trade"]
    assert all(v["values"][dim] is None and f"{down} down" in v["not_read"][dim] for v in per.values())
    #: S1'S RESULTS UNCHANGED BY IT; A MINUTE ON, THE PASS IS DUE AND READS THEM
    assert got["last"]["status"] == I.COMPLETE and got["baseline"]["all"]["trades"] == 2
    with af.account(A):
        assert not I.due(tmp_path, NET, NOW + 30_000) and I.due(tmp_path, NET, NOW + 60_000)
    hl.down = set()
    got = run(tmp_path, hl, now_ms=NOW + 60_000)
    assert got["last"]["context"]["status"] == C.COMPLETE
    assert all(v["values"][dim] is not None for v in got["profiles"]["per_trade"].values())
    if dim == "funding":
        assert {v["values"]["funding"] for v in got["profiles"]["per_trade"].values()} <= {"Paying funding",
                                                                                         "No funding paid"}
    else:
        assert got["profiles"]["one_percent"]["covered"] == 1 and got["profiles"]["one_percent"]["losing"] == 1
    with af.account(A):
        assert not I.due(tmp_path, NET, NOW + 10 * 60_000)


def test_a_deployed_market_s_type_from_the_capture_without_it_its_daily_and_4h_not_read_and_read_again(tmp_path):
    """A HIP-3 market (`xyz:TSLA`): its type from the capture's categories, its Daily and 4h read; no capture, both
    « not read » with the reason, the context partial — due again, never final."""
    from openinterests.market import capture
    hl = Hyperliquid()
    market(hl, "xyz:TSLA")
    hl.fills[A] = long_trade(T0, oid=1, coin="xyz:TSLA", exit="90") + long_trade(T0 + DAY, oid=3, coin="xyz:TSLA")
    hl.orders[A] = []
    got = run(tmp_path, hl, now_ms=NOW)
    ctx = got["last"]["context"]
    assert ctx["status"] == C.PARTIAL and C.CATEGORIES_NOT_READ in ctx["reasons"]
    per = got["profiles"]["per_trade"].values()
    assert all(v["values"][d] is None and v["not_read"][d] == C.CATEGORIES_NOT_READ for v in per for d in ("daily", "h4"))
    with af.account(A):
        assert I.due(tmp_path, NET, NOW + 60_000)
    capture.append(tmp_path, {"t_ms": NOW, "categories": {"xyz:TSLA": "stocks"}})
    got = run(tmp_path, hl, now_ms=NOW + 60_000)
    assert got["last"]["context"]["status"] == C.COMPLETE
    assert all(v["values"]["daily"] is not None and v["values"]["h4"] is not None
               for v in got["profiles"]["per_trade"].values())


def test_the_budget_refusing_a_read_leaves_values_pending_never_not_read_and_the_next_pass_finishes(tmp_path):
    from openinterests.orders import budget as B
    hl = Hyperliquid()
    market(hl, "BTC")
    market(hl, "ETH")
    hl.fills[A] = long_trade(T0, oid=1, exit="90") + long_trade(T0 + DAY, oid=3, coin="ETH")
    hl.orders[A] = []
    calls = []

    def budgeted(body):
        """The pages' share: two market reads, then `Yielded`."""
        if body["type"] in ("candleSnapshot", "fundingHistory"):
            calls.append(body)
            if len(calls) > 2:
                raise B.Yielded(20)
        return hl(body)
    got = run(tmp_path, budgeted, now_ms=NOW)
    ctx = got["last"]["context"]
    assert ctx["status"] == C.PENDING and "Yielded" in ctx["stopped"] and len(calls) == 3
    assert "profiles" not in got                                    # none formed from a part of the context
    assert sum(c["pending"] for c in ctx["coverage"].values()) > 0
    assert all(c["not_read"] == 0 for d, c in ctx["coverage"].items() if d in ("daily", "h4", "prior", "funding"))
    with af.account(A):
        kept = json.loads((af.account_root(tmp_path, A, NET) / C.FILE).read_text())
        assert kept["candles"]["BTC"]["1d"]["rows"] and I.due(tmp_path, NET, NOW + 60_000)
    #: THE NEXT DUE PASS READS ONLY WHAT IS MISSING, THEN FORMS THE PROFILES
    asked = len(hl.market)
    got = run(tmp_path, hl, now_ms=NOW + 60_000)
    assert got["last"]["context"]["status"] == C.COMPLETE and got["profiles"]["trades"] == 2
    assert {(b["req"]["coin"], b["req"]["interval"]) for b in hl.market[asked:] if b["type"] == "candleSnapshot"} \
        == {("ETH", "1d"), ("ETH", "4h")}


def test_a_long_span_is_read_by_chunks_of_1000_bars_a_refusal_keeps_the_chunks_read(tmp_path):
    """2 500 4h bars before NOW: three requests, none over 1 000 bars (each under the warm reads' share); a refusal
    after the first keeps it, and the next pass reads on from its end."""
    now = (T0 // H4 - C.BEFORE) * H4 + 2500 * H4
    hl = Hyperliquid()
    f = lambda i: 100 + 0.3 * i + 3 * math.sin(i / 5)                    # noqa: E731
    d0, h0 = T0 // DAY * DAY - 400 * DAY, T0 // H4 * H4 - 400 * 6 * H4
    hl.candles[("BTC", "1d")] = series("BTC", "1d", d0, (now - d0) // DAY, f)
    hl.candles[("BTC", "4h")] = series("BTC", "4h", h0, (now - h0) // H4, lambda i: f(i / 6))
    #: A TRADE AT T0 AND ONE NEAR NOW: the whole span needed
    hl.fills[A], hl.orders[A] = long_trade(T0, oid=1) + long_trade(now - 10 * H, oid=3), []

    def four(bodies):
        return [b["req"] for b in bodies if b["type"] == "candleSnapshot" and b["req"]["interval"] == "4h"]
    #: A REFUSAL AFTER THE FIRST 4h CHUNK
    got = run(tmp_path, _yielding(hl, lambda b: b["type"] == "candleSnapshot" and len(four(hl.market)) >= 1
                                  and b["req"]["interval"] == "4h"), now_ms=now)
    assert got["last"]["context"]["status"] == C.PENDING
    with af.account(A):
        kept = C.load(tmp_path, NET)["candles"]["BTC"]["4h"]
    [first] = four(hl.market)
    assert kept["to_ms"] == first["endTime"] == first["startTime"] + C.CHUNK * H4 and len(kept["rows"]) == C.CHUNK
    asked = len(hl.market)
    got = run(tmp_path, hl, now_ms=now + 60_000)
    assert got["last"]["context"]["status"] == C.COMPLETE and got["profiles"]["per_trade"]
    more = four(hl.market[asked:])
    assert more[0]["startTime"] == kept["to_ms"] and len(more) == 2
    assert all(r["endTime"] - r["startTime"] <= C.CHUNK * H4 for r in four(hl.market))
    #: THE SAME SPAN IN ONE PASS: three requests
    hl.market = []
    run(tmp_path / "again", hl, now_ms=now)
    assert len(four(hl.market)) == 3 and all(r["endTime"] - r["startTime"] <= C.CHUNK * H4 for r in four(hl.market))


def test_an_entry_hour_too_young_for_its_funding_row_is_read_again_never_kept_as_none(tmp_path):
    """A pass two minutes into the entry hour, its row not served yet: the funding pending, the context not complete;
    the next due pass reads the row. An hour past SETTLE_MS without a row: « none » for good."""
    hl = Hyperliquid()
    market(hl, "BTC")
    at = NOW // H * H + 60_000
    hl.fills[A], hl.orders[A] = long_trade(at, oid=1, hold=30_000), []
    got = run(tmp_path, hl, now_ms=at + 2 * 60_000)
    ctx = got["last"]["context"]
    assert ctx["status"] == C.PENDING and ctx["coverage"]["funding"]["pending"] == 1
    with af.account(A):
        assert str(at // H * H) not in C.load(tmp_path, NET)["funding"].get("BTC", {})
        assert I.due(tmp_path, NET, at + 3 * 60_000)
    hl.rates["BTC"] = [rate("BTC", at // H * H, "0.00002")]
    got = run(tmp_path, hl, now_ms=at + 3 * 60_000)
    assert got["last"]["context"]["status"] == C.COMPLETE
    assert [v["values"]["funding"] for v in got["profiles"]["per_trade"].values()] == ["Paying funding"]
    #: SETTLED WITHOUT A ROW: none for good
    old = Hyperliquid()
    market(old, "BTC")
    old.fills[A], old.orders[A] = long_trade(at, oid=1, hold=30_000), []
    got = run(tmp_path / "old", old, now_ms=at + C.SETTLE_MS + H)
    v = next(iter(got["profiles"]["per_trade"].values()))
    assert got["last"]["context"]["status"] == C.COMPLETE and v["not_read"]["funding"] == "no funding rate for the entry hour"


def _yielding(hl, refuse):
    """The pages' share: `refuse(body)` true, `Yielded` — the double otherwise."""
    from openinterests.orders import budget as B

    def budgeted(body):
        if refuse(body):
            raise B.Yielded(20)
        return hl(body)
    return budgeted


def test_a_pending_pass_after_a_complete_one_keeps_the_profiles_formed(tmp_path):
    hl = Hyperliquid()
    market(hl, "BTC")
    market(hl, "ETH")
    hl.fills[A] = long_trade(T0, oid=1, exit="90") + long_trade(T0 + DAY, oid=3)
    hl.orders[A] = []
    first = run(tmp_path, hl, now_ms=NOW)
    assert first["last"]["context"]["status"] == C.COMPLETE and first["profiles"]["trades"] == 2
    #: A NEW TRADE ON ANOTHER MARKET; ITS MARKET READS REFUSED
    hl.fills[A] += long_trade(NOW + 60_000, oid=5, coin="ETH", hold=60_000)
    got = run(tmp_path, _yielding(hl, lambda b: b["type"] in ("candleSnapshot", "fundingHistory")),
              now_ms=NOW + 10 * 60_000)
    assert got["last"]["context"]["status"] == C.PENDING and got["latest"]["all"]["trades"] == 3
    assert got["profiles"] == first["profiles"]                     # same at_ms, same trades: the last ones formed


@pytest.mark.parametrize("refusal, sends", (("RateLimited", 1), ("Yielded", 2)))
def test_hyperliquid_s_429_is_never_waited_for_our_budget_s_refusal_is(tmp_path, refusal, sends):
    """READS WAIT (the plan's Design Notes) for our own budget only: Hyperliquid's 429 (`RateLimited`) on a context read
    — one send, no sleep, the context pending, the next view's pass continuing; a `Yielded` waited out, sent again."""
    from openinterests.orders import budget as B
    hl = Hyperliquid()
    market(hl, "BTC")
    sent, slept, now = [], [], [0.0]

    def read(body):
        sent.append(body)
        if len(sent) == 1:
            raise getattr(B, refusal)(10)
        return hl(body)

    def sleep(s):
        slept.append(s)
        now[0] += s
    with af.account(A):
        got = C.read(tmp_path, NET, judged(long_trade(T0, oid=1)), now_ms=NOW, read=read, patience=1800, sleep=sleep,
                     clock=lambda: now[0])
    assert sent[0] == sent[sends - 1] and (len(sent) == 1) == (refusal == "RateLimited")
    if refusal == "RateLimited":
        assert slept == [] and C.status(got)[0] == C.PENDING and "RateLimited" in got["stopped"]
    else:
        assert slept == [10] and got["stopped"] is None


def test_a_refused_hourly_read_holds_the_1_percent_read_only_never_the_profiles(tmp_path):
    hl = Hyperliquid()
    market(hl, "BTC")
    hl.fills[A] = long_trade(T0, oid=1, exit="90", hold=3 * H) + long_trade(T0 + DAY, oid=3)
    hl.orders[A] = []
    hl.rates["BTC"] = [rate("BTC", at // H * H, "0.00002") for at in (T0, T0 + DAY)]
    got = run(tmp_path, _yielding(hl, lambda b: b["type"] == "candleSnapshot" and b["req"]["interval"] == "1h"),
              now_ms=NOW)
    assert got["last"]["context"]["status"] == C.PENDING
    assert got["profiles"]["trades"] == 2 and got["profiles"]["one_percent"]["pending"] == 1
    with af.account(A):
        assert I.due(tmp_path, NET, NOW + 60_000)


# -- HR-REQ-34, HR-REQ-35, HR-REQ-36: the states, long and short ----------------------------------------------------

@pytest.mark.parametrize("word, long, short", [
    ("Uptrend", "With 1D trend", "Against 1D trend"), ("Uptrend · accelerating", "With 1D trend", "Against 1D trend"),
    ("Uptrend · momentum fading", "With 1D trend", "Against 1D trend"),
    ("Uptrend · stretched", "Stretched 1D trend", "Against 1D trend"),
    ("Downtrend", "Against 1D trend", "With 1D trend"), ("Downtrend · accelerating", "Against 1D trend", "With 1D trend"),
    ("Downtrend · momentum fading", "Against 1D trend", "With 1D trend"),
    ("Downtrend · stretched", "Against 1D trend", "Stretched 1D trend"),
    ("Breakout", "1D breakout", "Against 1D breakout"), ("Breakdown", "Against 1D breakout", "1D breakout"),
    ("No trend", "No 1D trend", "No 1D trend"), ("Compression", "No 1D trend", "No 1D trend"),
    ("Choppy", "No 1D trend", "No 1D trend"),
    ("Pullback", "1D trend turning", "1D trend turning"), ("Uptrend pausing", "1D trend turning", "1D trend turning"),
    ("Lower high", "1D trend turning", "1D trend turning"), ("Higher low", "1D trend turning", "1D trend turning"),
    ("Rebound", "1D trend turning", "1D trend turning"), ("Downtrend pausing", "1D trend turning", "1D trend turning")])
def test_each_market_state_has_its_short_name_by_side(word, long, short):
    assert P.trend_name(word, "Long", "1D") == long and P.trend_name(word, "Short", "1D") == short
    assert P.trend_name(word, "Short", "4h") == short.replace("1D", "4h")


def test_every_word_of_the_product_s_states_is_mapped_and_a_word_outside_fails():
    for w in interpretation.WORDS:
        if w != interpretation.NOT_READ:
            assert P.trend_name(w, "Long", "1D") in P.VOCABULARY["daily"]
    for bad in ("Sideways", "Uptrend · melting", "Breakout · stretched"):
        with pytest.raises(ValueError):
            P.trend_name(bad, "Long", "1D")


@pytest.mark.parametrize("f", [lambda i: 100 + 0.3 * i + 3 * math.sin(i / 5),
                               lambda i: 300 - 0.3 * i + 3 * math.sin(i / 5), lambda i: 100 + 2 * math.sin(i / 3)])
def test_the_daily_is_market_state_s_word_and_the_4h_state_s_on_closed_4h_both_against_the_side(f):
    hl = Hyperliquid()
    market(hl, "BTC", f=f)
    trades = judged(long_trade(T0, oid=1) + short_trade(T0 + 2 * H, oid=3))
    got = values_of(trades, as_store(hl))
    daily = C._candles([[k["t"], k["o"], k["h"], k["l"], k["c"], k["v"]] for k in hl.candles[("BTC", "1d")]])
    four = C._candles([[k["t"], k["o"], k["h"], k["l"], k["c"], k["v"]] for k in hl.candles[("BTC", "4h")]])
    for t in trades:
        at = t["opened_ms"]
        st = interpretation.market_state("BTC", [k for k in daily if k["t"] < at], at_ms=at, sessions=False)
        closed = [k for k in four if k["t"] + H4 <= at // H * H]
        st4 = interpretation.state(closed, H4, market_reading.trend("x", closed, at_ms=at)["4h"], vol=None)
        v = got[C.key(t)]["values"]
        assert v["daily"] == P.trend_name(st["state"], t["side"], "1D")
        assert v["h4"] == P.trend_name(st4["state"], t["side"], "4h")


def test_a_state_not_read_is_not_read():
    hl = Hyperliquid()
    market(hl, "BTC", days=10)                                  # too few candles for a trend
    trades = judged(long_trade(T0, oid=1))
    got = values_of(trades, as_store(hl))[C.key(trades[0])]
    assert got["values"]["daily"] is None and got["values"]["h4"] is None
    assert got["not_read"]["daily"] and got["not_read"]["h4"]


# -- HR-REQ-37: known at order time ---------------------------------------------------------------------------------

def test_profiles_on_holding_time_and_added_while_losing_are_not_known_at_order_the_others_are():
    rows = [row(f"k{i}", {"hold": "Under 1h" if i < 3 else "Held 1–4h", "added": "Added to losers" if i % 2 else
                          "No adds to losers", "side": "Longs" if i < 2 else "Shorts",
                          "hour": "Opened 00–08 UTC" if i in (0, 3) else "Opened 13–21 UTC"},
                -10 * (i + 1) if i < 3 else 5, i) for i in range(6)]
    every = {}
    for key, _ids in P.groups(rows).items():
        values = dict(key)
        every[P.name(values)] = all(P.KNOWN_AT_ORDER[d] for d in values)
    assert every["Under 1h"] is False and every["Added to losers"] is False and every["Longs · Under 1h"] is False
    assert every["Longs"] is True and every["Opened 00–08 UTC"] is True and every["Shorts · Opened 13–21 UTC"] is True
    rep = P.report(rows)
    assert all(p["known_at_order"] == all(P.KNOWN_AT_ORDER[d] for d in p["values"]) for p in rep["costs"] + rep["pays"])
    assert {P.KNOWN_AT_ORDER[d] for d in ("hold", "added")} == {False}
    assert all(P.KNOWN_AT_ORDER[d] for d in P.IDS if d not in ("hold", "added"))


# -- HR-REQ-38, HR-REQ-39: two accounts -----------------------------------------------------------------------------

def test_each_account_s_profiles_are_formed_from_its_own_trades_one_or_two_values_of_different_dimensions(tmp_path):
    hl = Hyperliquid()
    market(hl, "BTC")
    market(hl, "ETH")
    hl.fills[A] = [x for i in range(4) for x in long_trade(T0 + i * DAY, oid=10 + 2 * i, exit="90" if i % 2 else "120",
                                                           hold=2 * H if i % 2 else H // 2)]
    hl.fills[B2] = [x for i in range(4) for x in short_trade(T0 + i * DAY + H, oid=50 + 2 * i, coin="ETH",
                                                             exit="110" if i % 2 else "95", hold=2 * H if i % 2 else H // 2)]
    hl.orders[A], hl.orders[B2] = [], []
    a, b = run(tmp_path, hl, A, now_ms=NOW), run(tmp_path, hl, B2, now_ms=NOW)
    for got, coin in ((a, "BTC"), (b, "ETH")):
        p = got["profiles"]
        assert p["trades"] == 4 and all(k.startswith(coin + "@") for k in p["per_trade"])
        listed = p["costs"] + p["pays"]
        assert listed and all(k.startswith(coin + "@") for x in listed for k in x["trades"])
        assert all(1 <= len(x["key"]) <= 2 and len({d for d, _v in x["key"]}) == len(x["key"]) for x in listed)
    for who in (A, B2):
        assert (af.account_root(tmp_path, who, NET) / C.FILE).is_file()


# -- HR-REQ-40, HR-REQ-41: one trade --------------------------------------------------------------------------------

def test_one_trade_lists_no_profile_and_returns_its_short_names(tmp_path):
    hl = Hyperliquid()
    market(hl, "ETH")
    hl.fills[A], hl.orders[A] = long_trade(T0, oid=1, coin="ETH", exit="90"), []
    got = run(tmp_path, hl, now_ms=NOW)["profiles"]
    assert got["costs"] == [] and got["pays"] == [] and got["tried"] > 0
    [(k, t)] = got["per_trade"].items()
    assert t["names"][:2] == ["Longs", "ETH"] and "1–4h" in t["names"] and len(t["two"]) == 2
    assert t["two"][0] == t["values"]["daily"]


def test_a_profile_holding_every_trade_is_never_listed():
    """HR-REQ-40: two losing ETH longs differing only by their holding time — « ETH », « Longs » and every value they
    share hold the whole account: no list holds a profile, though each would be the largest."""
    rows = [row("a", {"market": "ETH", "side": "Longs", "hold": "Under 1h"}, -10, 1),
            row("b", {"market": "ETH", "side": "Longs", "hold": "Held 1–4h"}, -20, 2)]
    rep = P.report(rows)
    assert rep["costs"] == [] and rep["pays"] == [] and rep["tried"] == 4 + 5     # 4 values, 5 pairs of them


# -- HR-REQ-42 to HR-REQ-44, HR-REQ-46: Karim's four trades (HR-UJ-2) ------------------------------------------------

KARIM = [
    ("ETH", "Longs", "Held 1–4h", "Opened 13–21 UTC", "Against 1D trend", "4h trend turning", "Away from levels",
     "Paying funding", -64),
    ("SOL", "Longs", "Held 4–24h", "Opened 08–13 UTC", "With 1D trend", "With 4h trend", "Near prior high",
     "No funding paid", -186),
    ("BTC", "Longs", "Held 1–4h", "Opened 13–21 UTC", "With 1D trend", "4h trend turning", "Near prior low",
     "No funding paid", 38),
    ("ETH", "Shorts", "Under 1h", "Opened 08–13 UTC", "No 1D trend", "Against 4h trend", "Away from levels",
     "No funding paid", 80),
]


def karim(n=4):
    return [row(f"k{i}", {"market": m, "side": s, "hold": h, "hour": o, "weekend": "Weekday", "size": None,
                          "added": "No adds to losers", "daily": d, "h4": f, "prior": p, "funding": u}, net, i)
            for i, (m, s, h, o, d, f, p, u, net) in enumerate(KARIM[:n])]


def test_karim_s_four_trades_longs_cost_eth_pays_both_few_trades_weekday_never_listed():
    rep = P.report(karim())
    costs, pays = rep["costs"][0], rep["pays"][0]
    assert (costs["name"], costs["n"], costs["won"], costs["dollars"], costs["mark"]) == \
        ("Longs", 3, 1, D("-212"), "few trades")
    assert (pays["name"], pays["n"], pays["won"], pays["dollars"], pays["mark"]) == ("ETH", 2, 1, D("16"), "few trades")
    assert all(p["mark"] == "few trades" for p in rep["costs"] + rep["pays"])
    assert not [p for p in rep["costs"] + rep["pays"] if "Weekday" in p["values"].values()
                and len(p["values"]) == 1]
    assert all(p["n"] >= 2 for p in rep["costs"] + rep["pays"])


# -- HR-REQ-82, HR-REQ-83: half of the account -----------------------------------------------------------------------

#: TWELVE TRADES BY CLOSING DATE, 8 LONGS; THE FIRST 8 HOLD 5 OF THEM
SIDES = "LLSLSLSLLLLS"


def _half(n):
    """The first `n` of SIDES' trades: longs losing 50 each, shorts winning 10, two markets alternating."""
    return [row(f"k{i}", {"side": "Longs" if s == "L" else "Shorts", "market": "BTC" if i % 2 else "ETH"},
                -50 if s == "L" else 10, i) for i, s in enumerate(SIDES[:n])]


def test_from_ten_trades_a_value_holding_over_half_is_listed_neither_alone_nor_in_a_pair_below_ten_it_is():
    rep = P.report(_half(12))
    listed = rep["costs"] + rep["pays"]
    assert listed and not [p for p in listed if "Longs" in p["values"].values()]
    rep8 = P.report(_half(8))
    assert rep8["costs"][0]["name"] == "Longs" and rep8["costs"][0]["n"] == 5


# -- HR-REQ-47, HR-REQ-85: marks --------------------------------------------------------------------------------------

def test_marks_one_trade_s_share_steady_mixed_and_none_on_a_profile_under_ten_in_a_larger_account():
    rows, i = [], 0

    def add(coin, nets):
        nonlocal i
        for x in nets:
            rows.append(row(f"k{i}", {"market": coin}, x, i))
            i += 1
    add("AAA", [-53] + [-5] * 8 + [-7])                         # one trade 53 % of its absolute nets
    add("BBB", [20] * 10)                                       # both halves above the account's average
    add("CCC", [-10] * 5 + [30] * 5)                            # its older half below it
    add("DDD", [1] * 5)                                         # 5 trades in an account of 35
    got = by_name(P.report(rows))
    assert got["AAA"]["mark"] == "53 % from one trade"
    assert got["BBB"]["mark"] == "steady" and got["CCC"]["mark"] == "mixed"
    assert got["DDD"]["mark"] is None


def test_a_trade_carrying_just_over_half_is_never_written_fifty_percent():
    """HR-REQ-47: 50.01 % of the absolute nets is over half: « 51 % from one trade », never « 50 % »."""
    rows = [row("a0", {"market": "AAA"}, -5001, 0)] + [row(f"a{i}", {"market": "AAA"}, -555, i) for i in range(1, 9)] \
        + [row("a9", {"market": "AAA"}, -559, 9)] + [row(f"b{i}", {"market": "BBB"}, 1, 20 + i) for i in range(10)]
    assert by_name(P.report(rows))["AAA"]["mark"] == "51 % from one trade"


# -- HR-REQ-48, HR-REQ-49, HR-REQ-50: lists and ranking ---------------------------------------------------------------

def test_costs_below_zero_pays_above_ten_trades_or_more_ranked_before_a_smaller_profile_of_larger_dollars():
    rows = [row(f"x{i}", {"market": "XXX"}, 5, i) for i in range(12)] \
        + [row(f"y{i}", {"market": "YYY"}, 100, 20 + i) for i in range(5)] \
        + [row(f"z{i}", {"market": "ZZZ"}, -3, 40 + i) for i in range(10)]
    rep = P.report(rows)
    assert [p["name"] for p in rep["pays"]] == ["XXX", "YYY"] and [p["name"] for p in rep["costs"]] == ["ZZZ"]
    assert all(p["dollars"] < 0 for p in rep["costs"]) and all(p["dollars"] > 0 for p in rep["pays"])


# -- HR-REQ-51, HR-REQ-52, HR-REQ-84: de-duplication ----------------------------------------------------------------

def _cand(key, ids, dollars):
    return {"key": tuple(key), "ids": frozenset(ids), "n": len(ids), "dollars": D(dollars), "share": None,
            "closes": [(i, D(dollars) / len(ids)) for i in ids]}


def test_nested_near_duplicate_and_sibling_pairs_keep_the_larger_absolute_result_only():
    s, m, h, p = ("side", "Longs"), ("market", "ETH"), ("hold", "Under 1h"), ("prior", "Away from levels")
    #: NESTED: the pair inside the single value, smaller — dropped; the larger first, whichever it is
    got = P.listed([_cand([s], range(6), -60), _cand([s, h], range(3), -40)], -1, D(0), 20)
    assert [x["key"] for x in got] == [(s,)]
    got = P.listed([_cand([s], range(6), -30), _cand([s, h], range(3), -40)], -1, D(0), 20)
    assert [x["key"] for x in got] == [(s, h)]
    #: NEAR: 4 of the larger's 6 trades shared (over half) — dropped; 3 of 6 (half) — kept
    got = P.listed([_cand([s], range(6), -60), _cand([m], [0, 1, 2, 3, 10], -50)], -1, D(0), 20)
    assert [x["key"] for x in got] == [(s,)]
    got = P.listed([_cand([s], range(6), -60), _cand([m], [0, 1, 2, 10, 11], -50)], -1, D(0), 20)
    assert [x["key"] for x in got] == [(s,), (m,)]
    #: TWO PAIRS SHARING A VALUE: the smaller dropped, though their trades differ
    got = P.listed([_cand([s, h], [0, 1, 2], -60), _cand([s, p], [3, 4, 5], -50), _cand([m, p], [6, 7], -40)],
                   -1, D(0), 20)
    assert [x["key"] for x in got] == [(s, h), (m, p)]


# -- HR-REQ-45, HR-REQ-86: R -----------------------------------------------------------------------------------------

def test_r_and_its_count_only_while_over_half_of_the_trades_have_a_stop_known_listed_by_dollars():
    base = [("ETH", -100, "2"), ("ETH", -50, None), ("BTC", 20, "1"), ("BTC", 30, None), ("SOL", 5, "0.5")]
    rows = [row(f"k{i}", {"market": c}, net, i, r) for i, (c, net, r) in enumerate(base)]
    rep = P.report(rows)                                        # 3 of 5 with a stop known
    eth = by_name(rep)["ETH"]
    assert rep["r_shown"] and eth["r"] == D("2") and eth["r_trades"] == 1
    assert eth in rep["costs"]                                  # dollars below zero, R above: listed by dollars
    rows[4]["r"] = None                                         # 2 of 5: few stops known
    rep = P.report(rows)
    assert not rep["r_shown"] and all(p["r"] is None and p["r_trades"] is None for p in rep["costs"] + rep["pays"])
    assert not P.report(rows[:4])["r_shown"]                    # 2 of 4: half, still few
    assert not P.report(rows[:4] + [dict(rows[4], r=D("1"))], r_read=False)["r_shown"]


# -- HR-REQ-57, HR-REQ-58: names --------------------------------------------------------------------------------------

def test_every_value_names_side_then_market_first_then_the_table_s_order_a_word_outside_fails():
    for dim, vocab in P.VOCABULARY.items():
        for v in vocab or ("xyz:TSLA",):
            assert P.name({dim: v}) == (P.market_name(v) if vocab is None else P.label(dim, v))
    assert P.name({"prior": "Near prior low", "side": "Shorts"}) == "Shorts · Near prior low"
    assert P.name({"hold": "Under 1h", "market": "ETH"}) == "ETH · Under 1h"
    assert P.name({"hold": "Held 4–24h", "side": "Shorts"}) == "Shorts · 4–24h"
    assert P.name({"market": "ETH", "side": "Longs"}) == "Longs · ETH"
    assert P.name({"funding": "Paying funding", "hour": "Opened 08–13 UTC"}) == "Opened 08–13 UTC · Paying funding"
    for bad in ({"side": "Long"}, {"hold": "Scalps"}, {"mood": "Calm"}, {"market": ""}):
        with pytest.raises(ValueError):
            P.name(bad)
    with pytest.raises(ValueError):
        P.groups([row("k", {"prior": "Avoid longs"}, -1, 0)])


# -- HR-REQ-67, HR-REQ-68: the 1 % read ------------------------------------------------------------------------------

def test_the_1_percent_read_counts_a_loser_that_went_1_percent_its_way_and_leaves_out_one_without_an_hour(tmp_path):
    hl = Hyperliquid()
    market(hl, "BTC")
    gone, flat, quick = T0 + 30 * 60_000, T0 + DAY + 30 * 60_000, T0 + 2 * DAY + 10 * 60_000
    hl.fills[A] = long_trade(gone, oid=1, exit="95", hold=5 * H) + long_trade(flat, oid=3, exit="95", hold=5 * H) \
        + short_trade(quick, oid=5, exit="105", hold=40 * 60_000)
    hl.orders[A] = []

    def hours(start, highs):
        return [{"t": start + i * H, "T": start + (i + 1) * H - 1, "s": "BTC", "i": "1h", "o": "100", "c": "100",
                 "h": str(x), "l": "99.5", "v": "1", "n": 1} for i, x in enumerate(highs)]
    first = -(-gone // H) * H
    #: THE HOUR BEFORE THE FIRST FILL REACHED 102: never read (HR-REQ-68); one inside reaches 101, 1 % above 100
    hl.candles[("BTC", "1h")] = hours(first - H, [102, 100.2, 101, 100.5]) + hours(-(-flat // H) * H, [100.9] * 4)
    got = run(tmp_path, hl, now_ms=NOW)["profiles"]["one_percent"]
    assert got["losing"] == 3 and got["covered"] == 2 and got["gone"] == 1
    assert got["dollars"] == "-5.02" and got["trades"] == [f"BTC@{gone}-{gone + 5 * H}"]
    #: ONE REQUEST PER LOSING TRADE HOLDING AN HOUR; NONE FOR THE ONE HELD 40 MINUTES
    assert sum(1 for b in hl.market if b["type"] == "candleSnapshot" and b["req"]["interval"] == "1h") == 2


def test_the_1_percent_read_never_counts_an_hour_opened_before_the_first_fill_or_closed_after_the_last():
    """HR-REQ-68, whatever the store holds: an hour opened before the first fill, or closing after the last, reaching
    1 % is not read; the trade is covered by the hours inside it."""
    trades = judged(long_trade(T0, oid=1, exit="95", hold=3 * H))
    t = trades[0]
    first = -(-T0 // H) * H

    def hour(at, high):
        return [at, "100", str(high), "99.5", "100", "1"]
    store = {"candles": {}, "funding": {}, "hours": {C.key(t): [hour(first - H, 102), hour(first, 100.5),
                                                                hour(first + H, 100.2), hour(first + 2 * H, 103)]}}
    got = C.one_percent(trades, {"store": store, "missing": {}}, now_ms=NOW)
    assert (got["losing"], got["covered"], got["gone"]) == (1, 1, 0)
    store["hours"][C.key(t)][1] = hour(first, 101)
    assert C.one_percent(trades, {"store": store, "missing": {}}, now_ms=NOW)["gone"] == 1


# -- the store: kept, read on -----------------------------------------------------------------------------------------

def test_a_later_pass_reads_only_what_a_new_trade_needs(tmp_path):
    hl = Hyperliquid()
    market(hl, "BTC")
    hl.fills[A], hl.orders[A] = long_trade(T0, oid=1), []
    run(tmp_path, hl, now_ms=NOW)
    asked = len(hl.market)
    run(tmp_path, hl, now_ms=NOW + 5 * 60_000)
    assert len(hl.market) == asked                                  # nothing new: nothing read
    hl.fills[A] += long_trade(NOW + 6 * 60_000, oid=3, hold=60_000)
    run(tmp_path, hl, now_ms=NOW + 10 * 60_000)
    new = hl.market[asked:]
    assert sorted(b["type"] for b in new) == ["candleSnapshot", "candleSnapshot", "fundingHistory"]
    #: READ ON FROM THE LAST BAR KEPT, never the history again
    assert all(b["req"]["startTime"] >= NOW - 2 * DAY for b in new if b["type"] == "candleSnapshot")
