"""COINBASE TRADES (swing product mandate, lot 5): an up-tick — the maker sold — counts as a taker buy;
collected from now on with a cursor per product; every trade between two polls read back to the
cursor; an hour closed by a later trade or a minute after its end; the hours a poll could not reach
recorded as a gap, never filled; a 4h measure the sum of its four closed UTC hours; the versioned,
costed list. Recorded answers only."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

from openinterests.research.spot import coinbase_trades as ct
from openinterests.research.spot import comparable as cmp
from openinterests.research.spot import lists, store

H = ct.H
MIN = 60_000
#: 2026-10-13 08:00 UTC, a 4h boundary.
T0 = 1_791_878_400_000
#: A real answer of 2026-10-13 (GET products/BTC-USD/trades?limit=3).
REAL = [{"trade_id": 1105436056, "side": "buy", "size": "0.00000012", "price": "83225.03000000",
         "time": "2026-10-13T12:32:48.123457Z"},
        {"trade_id": 1105436055, "side": "sell", "size": "0.00000008", "price": "83225.03000000",
         "time": "2026-10-13T12:32:47.808859Z"}]


def _iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat().replace("+00:00", "Z")


class Venue:
    """Coinbase trades, recorded: `trades` [(time ms, side, size)], ids from 1, newest first, `page` a page."""

    def __init__(self, page=1000):
        self.trades, self.page, self.asked = [], page, []

    def at(self, ms, side="sell", size="1", price="10"):
        self.trades.append({"trade_id": len(self.trades) + 1, "side": side, "size": size, "price": price,
                            "time": _iso(ms)})

    def __call__(self, url):
        self.asked.append(url)
        after = parse_qs(urlsplit(url).query).get("after")
        older = [t for t in self.trades if not after or t["trade_id"] < int(after[0])]
        return list(reversed(older))[: self.page]


def _poll(tmp_path, venue, now):
    return ct.poll(tmp_path, "HBAR-USD", now_ms=now, get=venue, sleep=lambda s: None)


def test_an_up_tick_counts_as_a_taker_buy():
    hour = ct._empty(0)
    for trade in REAL:
        ct.add(hour, trade)
    assert (hour["buy"], hour["sell"], hour["n"]) == ("0.00000008", "0.00000012", 2)   # « sell » = taker bought
    assert Decimal(hour["quote"]) == Decimal("0.00000020") * Decimal("83225.03")


def test_from_now_on_the_hours_are_summed_and_closed_by_a_later_trade_or_their_end(tmp_path):
    venue = Venue()
    venue.at(T0 + 30 * MIN)                                  # before the first full hour: not summed
    assert _poll(tmp_path, venue, T0 + 31 * MIN) == ([], 1)
    venue.at(T0 + H + 5 * MIN, "sell", "3")
    venue.at(T0 + H + 9 * MIN, "buy", "1")
    venue.at(T0 + 3 * H + 1 * MIN, "buy", "2")              # closes 09:00, and 10:00 had no trade
    records, _ = _poll(tmp_path, venue, T0 + 3 * H + 2 * MIN)
    assert [(r["open_ms"], r["taker_buy"], r["taker_sell"], r["trades"]) for r in records] == [
        (T0 + H, "3", "1", 2), (T0 + 2 * H, "0", "0", 0)]
    assert cmp.venue_delta(records[0])["delta"] == Decimal("0.5")
    assert cmp.venue_delta(records[1])["why"] == "no volume in this candle"
    assert _poll(tmp_path, venue, T0 + 4 * H + 30 * 1000)[0] == []        # 11:00 ended 30 s ago: not yet
    records, _ = _poll(tmp_path, venue, T0 + 4 * H + MIN)
    assert [(r["period"], r.get("open_ms", r.get("gap_from_ms"))) for r in records] == [("1h", T0 + 3 * H), ("4h", T0)]
    four = store.read(tmp_path, "coinbase", "4h", "HBAR-USD")
    assert four == ({}, [store.gap("coinbase", "HBAR-USD", "4h", T0, T0 + 4 * H, ct.MISSING)])   # 08:00 not summed


def test_a_4h_measure_is_the_sum_of_its_four_closed_hours(tmp_path):
    venue = Venue()
    venue.at(T0 - MIN)
    _poll(tmp_path, venue, T0 - MIN)
    for i, (side, size) in enumerate([("sell", "1"), ("buy", "2"), ("sell", "4"), ("sell", "8")]):
        venue.at(T0 + i * H + MIN, side, size)
    records, _ = _poll(tmp_path, venue, T0 + 3 * H + 30 * MIN)
    assert [r["open_ms"] for r in records] == [T0, T0 + H, T0 + 2 * H]            # 11:00 still open
    records, _ = _poll(tmp_path, venue, T0 + 4 * H + MIN)
    assert [(r["period"], r["open_ms"]) for r in records] == [("1h", T0 + 3 * H), ("4h", T0)]
    assert {k: records[1][k] for k in ("volume", "taker_buy", "taker_sell", "trades", "close_ms")} == {
        "volume": "15", "taker_buy": "13", "taker_sell": "2", "trades": 4, "close_ms": T0 + 4 * H}
    hours = store.read(tmp_path, "coinbase", "1h", "HBAR-USD")[0]
    assert Decimal(records[1]["taker_buy"]) == sum(Decimal(h["taker_buy"]) for h in hours.values())


def test_every_trade_since_the_cursor_is_read_back_page_by_page(tmp_path):
    venue = Venue(page=2)
    venue.at(T0 - MIN)
    _poll(tmp_path, venue, T0 - MIN)
    for i in range(7):
        venue.at(T0 + i * MIN)
    records, sent = _poll(tmp_path, venue, T0 + H + MIN)
    assert sent == 4 and venue.asked[-1].endswith("&after=3")                    # pages 8-7, 6-5, 4-3, 2-1
    assert records[0]["trades"] == 7 and store.cursor(tmp_path, "coinbase", "trades", "HBAR-USD")["last_id"] == 8


def test_hours_a_poll_cannot_reach_are_a_gap_never_filled(tmp_path, monkeypatch):
    monkeypatch.setattr(ct, "MAX_PAGES", 2)
    venue = Venue(page=2)
    venue.at(T0 - MIN)
    _poll(tmp_path, venue, T0 - MIN)
    for i in range(9):
        venue.at(T0 + i * 20 * MIN)                          # 08:00 .. 10:40, ids 2..10
    records, sent = _poll(tmp_path, venue, T0 + 3 * H + 5 * MIN)
    assert sent == 2                                         # ids 10..7 read (09:40 .. 10:40); 2..6 never
    assert records[0] == store.gap("coinbase", "HBAR-USD", "1h", T0, T0 + 2 * H, ct.BEHIND)
    assert [(r["open_ms"], r["trades"]) for r in records[1:]] == [(T0 + 2 * H, 3)]      # 10:00 wholly seen
    assert cmp.at(tmp_path, "coinbase", "HBAR-USD", "1h", T0 + 2 * H)["why"] == f"gap: {ct.BEHIND}"


def test_each_product_is_polled_at_its_interval(tmp_path):
    venue = Venue()
    venue.at(T0)
    ct.collect(tmp_path, now_ms=T0, get=venue, sleep=lambda s: None, products={"HBAR-USD": 15, "BTC-USD": 5})
    asked = len(venue.asked)
    ct.collect(tmp_path, now_ms=T0 + 5 * MIN, get=venue, sleep=lambda s: None, products={"HBAR-USD": 15, "BTC-USD": 5})
    assert [u.split("/")[4] for u in venue.asked[asked:]] == ["BTC-USD"]


def test_the_list_is_versioned_costed_and_drawn_from_the_first_market():
    assert (ct.LIST["schema"], ct.LIST["version"]) == ("openinterests-coinbase-trades/1", 1)
    covered = {p for p, _ in lists.LISTS["coinbase"]["symbols"].values()}
    for coin, p in ct.LIST["products"].items():
        assert lists.source(coin, "coinbase")[0] == p["product"] in covered
        assert p["usd_24h"] >= 1_000_000 and 5 <= p["every_minutes"] <= 60
        assert {"trades_per_hour", "pages_per_day", "requests_per_day", "disk_bytes_per_day"} <= set(p)
    assert ct.LIST["totals"]["products"] == len(ct.LIST["products"])
    assert ct.LIST["totals"]["pages_per_day"] == round(sum(p["pages_per_day"] for p in ct.LIST["products"].values()), 1)
