"""COINBASE TRADES (swing product mandate, lot 5; Vincent's decisions of 2026-10-14): a « sell » print —
the maker sold, an up-tick — counts as an aggressive buy; collected from now on, forward from a cursor
per product; a market behind or failing loses nothing and is said PENDING CATCH-UP until later polls
resume it; only ids Coinbase's own answer skips are an unrecoverable gap; one market's failure never
stops the others; a status file per run; a 4h measure the sum of its four closed UTC hours; the
versioned, costed list. Recorded answers only."""
from __future__ import annotations

import json
import urllib.error
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from openinterests.market.spot import coinbase_trades as ct
from openinterests.market.spot import comparable as cmp
from openinterests.market.spot import lists, store

H = ct.H
MIN = 60_000
#: 2026-10-13 08:00 UTC, a 4h boundary.
T0 = 1_791_878_400_000
#: 300 consecutive real BTC-USD trades of 2026-10-14 08:01-08:02 UTC (GET products/BTC-USD/trades?limit=300).
REAL = json.loads((Path(__file__).parent / "fixtures" / "spot" / "coinbase-btc-usd-trades.json").read_text())


def _iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat().replace("+00:00", "Z")


class Venue:
    """Coinbase trades, recorded: ids from 1; `after=X` serves the `ct.PAGE` newest ids below X; a call
    whose number is in `down` answers HTTP 429; ids in `skipped` are never served."""

    def __init__(self, down=(), skipped=()):
        self.trades, self.asked, self.down, self.skipped = [], [], set(down), set(skipped)

    def at(self, ms, side="sell", size="1", price="10"):
        self.trades.append({"trade_id": len(self.trades) + 1, "side": side, "size": size, "price": price,
                            "time": _iso(ms)})

    def __call__(self, url):
        self.asked.append(url)
        if len(self.asked) in self.down:
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
        after = parse_qs(urlsplit(url).query).get("after")
        older = [t for t in self.trades if (not after or t["trade_id"] < int(after[0]))
                 and t["trade_id"] not in self.skipped]
        return list(reversed(older))[: ct.PAGE]


@pytest.fixture(autouse=True)
def small_pages(monkeypatch):
    monkeypatch.setattr(ct, "PAGE", 2)


def _start(tmp_path, venue, product="HBAR-USD"):
    """The first poll: the cursor at the newest trade, summing from the next full hour (T0)."""
    venue.at(T0 - MIN)
    ct.poll(tmp_path, product, now_ms=T0 - MIN, get=venue, sleep=lambda s: None)


def _poll(tmp_path, venue, now, **kw):
    return ct.poll(tmp_path, "HBAR-USD", now_ms=now, get=venue, sleep=lambda s: None, **kw)


def test_a_sell_print_is_an_up_tick_and_counts_as_an_aggressive_buy():
    trades = sorted(REAL, key=lambda t: t["trade_id"])
    ticks = {}
    for a, b in zip(trades, trades[1:]):
        if Decimal(a["price"]) != Decimal(b["price"]):
            key = ("up" if Decimal(b["price"]) > Decimal(a["price"]) else "down", b["side"])
            ticks[key] = ticks.get(key, 0) + 1
    assert ticks == {("up", "sell"): 57, ("up", "buy"): 14, ("down", "buy"): 29, ("down", "sell"): 1}
    hour = ct._empty(0)
    for t in trades:
        ct.add(hour, t)
    sells = [t for t in trades if t["side"] == "sell"]
    assert Decimal(hour["buy"]) == sum(Decimal(t["size"]) for t in sells)                # « sell » = bought
    assert Decimal(hour["buy_quote"]) == sum(Decimal(t["size"]) * Decimal(t["price"]) for t in sells)
    assert hour["n"] == 300


def test_from_now_on_the_hours_are_summed_and_closed_by_a_later_trade_or_their_end(tmp_path):
    venue = Venue()
    venue.at(T0 - 30 * MIN)                                  # before the first full hour: not summed
    _poll(tmp_path, venue, T0 - 29 * MIN)
    venue.at(T0 + 5 * MIN, "sell", "3")
    venue.at(T0 + 9 * MIN, "buy", "1")
    venue.at(T0 + 2 * H + 1 * MIN, "buy", "2")               # closes 08:00, and 09:00 had no trade
    got = _poll(tmp_path, venue, T0 + 2 * H + 2 * MIN)
    assert [(r["open_ms"], r["taker_buy"], r["taker_sell"], r["taker_buy_quote"], r["trades"])
            for r in got["records"]] == [(T0, "3", "1", "30", 2), (T0 + H, "0", "0", "0", 0)]
    assert cmp.venue_delta(got["records"][0])["delta"] == Decimal("0.5")
    assert _poll(tmp_path, venue, T0 + 3 * H + 30 * 1000)["records"] == []        # ended 30 s ago: not yet
    assert [r["open_ms"] for r in _poll(tmp_path, venue, T0 + 3 * H + MIN)["records"]] == [T0 + 2 * H]


def test_a_4h_measure_is_the_sum_of_its_four_closed_hours(tmp_path):
    venue = Venue()
    _start(tmp_path, venue)
    for i, (side, size) in enumerate([("sell", "1"), ("buy", "2"), ("sell", "4"), ("sell", "8")]):
        venue.at(T0 + i * H + MIN, side, size)
    assert [r["open_ms"] for r in _poll(tmp_path, venue, T0 + 3 * H + 30 * MIN)["records"]] == [T0, T0 + H, T0 + 2 * H]
    records = _poll(tmp_path, venue, T0 + 4 * H + MIN)["records"]
    assert [(r["period"], r["open_ms"]) for r in records] == [("1h", T0 + 3 * H), ("4h", T0)]
    assert {k: records[1][k] for k in ("volume", "taker_buy", "taker_sell", "taker_buy_quote", "trades")} == {
        "volume": "15", "taker_buy": "13", "taker_sell": "2", "taker_buy_quote": "130", "trades": 4}


def test_the_poll_reads_forward_from_the_cursor_page_by_page_to_the_newest(tmp_path):
    venue = Venue()
    _start(tmp_path, venue)                                  # cursor at id 1
    for i in range(5):
        venue.at(T0 + i * MIN)                               # ids 2..6
    got = _poll(tmp_path, venue, T0 + H + MIN)
    assert [u.partition("after=")[2] for u in venue.asked[1:]] == ["4", "6", "8", ""]   # 2-3, 4-5, 6; the head
    assert got["caught_up"] and got["records"][0]["trades"] == 5
    assert store.cursor(tmp_path, "coinbase", "trades", "HBAR-USD")["last_id"] == 6


def test_a_market_behind_is_pending_catch_up_and_later_polls_fill_it_with_no_gap(tmp_path):
    venue = Venue()
    _start(tmp_path, venue)
    for i in range(9):
        venue.at(T0 + i * 20 * MIN)                          # 08:00 .. 10:40, ids 2..10
    got = _poll(tmp_path, venue, T0 + 3 * H + 5 * MIN, max_pages=2)
    assert not got["caught_up"] and [r["open_ms"] for r in got["records"]] == [T0]   # 09:00 not closed by time
    got = _poll(tmp_path, venue, T0 + 3 * H + 6 * MIN, max_pages=3)
    assert got["caught_up"] and [(r["period"], r["open_ms"], r["trades"]) for r in got["records"]] == [
        ("1h", T0 + H, 3), ("1h", T0 + 2 * H, 3)]
    assert store.read(tmp_path, "coinbase", "1h", "HBAR-USD")[1] == []           # no gap was ever written


def test_one_market_failing_is_said_incomplete_and_never_stops_the_others(tmp_path):
    venue = Venue()
    products = {"BTC-USD": 5, "HBAR-USD": 5}
    venue.at(T0 - MIN)
    ct.collect(tmp_path, now_ms=T0 - MIN, get=venue, sleep=lambda s: None, products=products)
    venue.at(T0 + MIN, "sell", "1")
    venue.down = {len(venue.asked) + 1}                      # BTC-USD's next read answers 429
    got = ct.collect(tmp_path, now_ms=T0 + H + MIN, get=venue, sleep=lambda s: None, products=products)
    assert got["failed"] == ["BTC-USD (HTTPError 429)"] and got["polled"] == 2
    status = ct.read_status(tmp_path)["markets"]
    assert status["HBAR-USD"]["state"] == "current" and status["HBAR-USD"]["gaps"] == []
    btc = status["BTC-USD"]
    assert btc["state"] == "failing" and btc["last_success_ms"] == T0 - MIN
    assert btc["last_error"] == {"at_ms": T0 + H + MIN, "why": "HTTPError 429"}
    assert btc["cursor"] == {"last_id": 1, "hour_open_ms": T0}
    assert btc["gaps"] == [{"from_ms": T0, "to_ms": T0 + H + MIN, "status": "pending catch-up",
                            "reason": "HTTPError 429"}]
    ct.collect(tmp_path, now_ms=T0 + H + 2 * MIN, get=venue, sleep=lambda s: None, products=products)
    btc = ct.read_status(tmp_path)["markets"]["BTC-USD"]                # a failing market is polled at once
    assert btc["state"] == "current" and btc["gaps"] == [] and btc["last_success_ms"] == T0 + H + 2 * MIN
    assert store.read(tmp_path, "coinbase", "1h", "BTC-USD")[0][T0]["trades"] == 1    # caught up, nothing lost


def test_only_ids_absent_from_coinbase_answer_are_an_unrecoverable_gap(tmp_path):
    venue = Venue(skipped={3, 4})
    _start(tmp_path, venue)
    for minute in (0, 10, 20, 30, 70):
        venue.at(T0 + minute * MIN)                          # ids 2..6; 3 and 4 never served
    #: the absent trades lie before 08:30 (id 5): the 08:00 hour is the gap; 09:00 holds id 6 alone
    records = _poll(tmp_path, venue, T0 + 2 * H + MIN)["records"]
    reason = "trade ids 3..4 absent from Coinbase's answer"
    assert records[0] == store.gap("coinbase", "HBAR-USD", "1h", T0, T0 + H, reason)
    assert [(r["open_ms"], r["trades"]) for r in records[1:2]] == [(T0 + H, 1)]
    ct.collect(tmp_path, now_ms=T0 + 2 * H + 2 * MIN, get=venue, sleep=lambda s: None, products={"HBAR-USD": 5})
    assert ct.read_status(tmp_path)["markets"]["HBAR-USD"]["gaps"] == [
        {"from_ms": T0, "to_ms": T0 + H, "reason": reason, "status": "unrecoverable"}]


def test_a_whole_window_coinbase_skips_is_crossed_never_a_stall(tmp_path):
    venue = Venue(skipped={2, 3})
    _start(tmp_path, venue)                                  # cursor at id 1; a page is two ids
    for minute in (0, 10, 20, 70):
        venue.at(T0 + minute * MIN)                          # ids 2..5; the window 2-3 is never served
    records = _poll(tmp_path, venue, T0 + 2 * H + MIN)["records"]
    assert records[0]["why"] == "trade ids 2..3 absent from Coinbase's answer"
    assert store.cursor(tmp_path, "coinbase", "trades", "HBAR-USD")["last_id"] == 5


def test_a_failure_mid_catch_up_keeps_what_was_read(tmp_path):
    venue = Venue()
    _start(tmp_path, venue)
    for i in range(5):
        venue.at(T0 + i * 20 * MIN)                          # ids 2..6
    venue.down = {len(venue.asked) + 2}                      # the second window answers 429
    got = _poll(tmp_path, venue, T0 + 2 * H + MIN)
    assert got["error"] == "HTTPError 429" and not got["caught_up"]
    assert store.cursor(tmp_path, "coinbase", "trades", "HBAR-USD")["last_id"] == 3
    got = _poll(tmp_path, venue, T0 + 2 * H + 2 * MIN)
    assert got["caught_up"] and [(r["open_ms"], r["trades"]) for r in got["records"]] == [(T0, 3), (T0 + H, 2)]


def test_each_product_is_polled_at_its_interval(tmp_path):
    venue = Venue()
    venue.at(T0)
    ct.collect(tmp_path, now_ms=T0, get=venue, sleep=lambda s: None, products={"HBAR-USD": 15, "BTC-USD": 5})
    asked = len(venue.asked)
    ct.collect(tmp_path, now_ms=T0 + 5 * MIN, get=venue, sleep=lambda s: None, products={"HBAR-USD": 15, "BTC-USD": 5})
    assert {u.split("/")[4] for u in venue.asked[asked:]} == {"BTC-USD"}


def test_a_product_spotting_watches_is_due_at_the_first_run_after_each_1h_close(tmp_path):
    """epic-spotting-notifications, AD-4: the event's hour read from Coinbase by :08, whatever its interval."""
    venue = Venue()
    venue.at(T0 - 10 * MIN)
    products = {"HBAR-USD": 60, "BTC-USD": 60}
    ct.collect(tmp_path, now_ms=T0 - 10 * MIN, get=venue, sleep=lambda s: None, products=products)
    asked = len(venue.asked)
    ct.collect(tmp_path, now_ms=T0 + 3 * MIN, get=venue, sleep=lambda s: None, products=products,
               hourly=frozenset({"HBAR-USD"}))
    assert {u.split("/")[4] for u in venue.asked[asked:]} == {"HBAR-USD"}
    asked = len(venue.asked)
    #: ONCE AN HOUR: the next run of the same hour leaves it to its interval
    ct.collect(tmp_path, now_ms=T0 + 8 * MIN, get=venue, sleep=lambda s: None, products=products,
               hourly=frozenset({"HBAR-USD"}))
    assert venue.asked[asked:] == []
    (tmp_path / "coinbase" / "trades").mkdir(parents=True, exist_ok=True)
    (tmp_path / "coinbase" / "trades" / ct.WATCHED).write_text(f'{{"products": ["HBAR-USD"], "t_ms": {T0}}}')
    assert ct.watched(tmp_path, now_ms=T0 + H) == frozenset({"HBAR-USD"})
    #: SPOTTING STOPPED: its list no longer makes anything due
    assert ct.watched(tmp_path, now_ms=T0 + 3 * H) == frozenset()


def test_the_list_is_versioned_costed_and_drawn_from_the_first_market():
    assert (ct.LIST["schema"], ct.LIST["version"]) == ("openinterests-coinbase-trades/1", 2)
    #: V2 ADDS, NEVER DROPS (framing 83 §6 step 1 bis): WLFI and SKY over the rule on 2026-11-30, v1's 64 kept
    assert len(ct.LIST["products"]) == 66 and {"WLFI", "SKY"} <= set(ct.LIST["products"])
    covered = {p for p, _ in lists.LISTS["coinbase"]["symbols"].values()}
    for coin, p in ct.LIST["products"].items():
        assert lists.source(coin, "coinbase")[0] == p["product"] in covered
        assert p["usd_24h"] >= 1_000_000 and 5 <= p["every_minutes"] <= 60
        assert {"trades_per_hour", "pages_per_day", "requests_per_day", "disk_bytes_per_day"} <= set(p)
    assert ct.LIST["totals"]["products"] == len(ct.LIST["products"])
    assert ct.LIST["totals"]["pages_per_day"] == round(sum(p["pages_per_day"] for p in ct.LIST["products"].values()), 1)
