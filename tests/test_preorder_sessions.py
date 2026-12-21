"""THE MARKET HOURS AND THE SESSION FACTS (epic-pre-order-review, technical design 2.5.0, S5.1: AD-92, AD-93; AT-32,
AT-33). The calendar is pure over UTC instants; G7 and G9 read it at the order's instant, never the map's close. Their
rows join the catalogue with v0004 (S5.5): here a version is the packaged one plus the two rows of `CATALOGUE.md`."""
from __future__ import annotations

import copy
from datetime import datetime
from decimal import Decimal as D
from zoneinfo import ZoneInfo

import pytest

from openinterests.market import interpretation
from openinterests.market import sessions as ss
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from openinterests.preorder import map as pmap
from tests.test_preorder_facts import ticket, world

NY = ZoneInfo("America/New_York")
H, MIN = 3_600_000, 60_000


def ny(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=NY).timestamp() * 1000)


def utc(text: str) -> int:
    return int(datetime.fromisoformat(text + "+00:00").timestamp() * 1000)


def with_rows() -> cm.Catalogue:
    """The packaged version with G7 (swing) and G9 (intraday), words as `CATALOGUE.md` writes them."""
    doc = copy.deepcopy(cm.load("v0003").doc)
    for fid, h, right, order in (("G7", "swing", "Closes in {h}h", 900), ("G9", "intraday", "US open in {min} min", 901)):
        left = "Weekend gap ahead" if fid == "G7" else "Volatile open ahead"
        doc["rows"].append({"id": fid, "family": "Session", "horizons": [h], "colour": "amber", "trace_only": False,
                            "order": order, "left": {"long": left, "short": left},
                            "right": {"long": right, "short": right}})
    return cm.Catalogue(doc)


CAT = with_rows()


# -- AT-32: the calendar --------------------------------------------------------------------------------------------------

def test_the_classes_with_hours_are_the_outlook_s_classes_with_sessions():
    assert set(ss.KIND_OF) == set(interpretation.SESSIONS)


def test_a_friday_s_session_closes_into_the_weekend():
    at = ny("2026-12-18T15:00")
    assert ss.in_session(ss.US_CASH, at)
    assert ss.next_long_close(ss.US_CASH, at) == ny("2026-12-18T16:00")
    assert ss.session_start_after(ss.US_CASH, at) == ny("2026-12-21T09:30")


def test_a_weeknight_is_no_long_close_and_the_next_one_is_friday_s():
    at = ny("2026-12-16T20:00")
    assert not ss.in_session(ss.US_CASH, at) and not ss.closed_long(ss.US_CASH, at)
    assert ss.next_long_close(ss.US_CASH, at) == ny("2026-12-18T16:00")


def test_christmas_eve_closes_early_and_christmas_is_closed():
    assert ss.next_long_close(ss.US_CASH, ny("2026-12-24T10:00")) == ny("2026-12-24T13:00")
    assert ss.closed_long(ss.US_CASH, ny("2026-12-25T12:00"))
    assert ss.session_start_after(ss.US_CASH, ny("2026-12-25T12:00")) == ny("2026-12-28T09:30")


def test_the_futures_open_on_sunday_evening_and_pause_daily():
    assert not ss.in_session(ss.FUTURES, ny("2026-12-20T17:30"))
    assert ss.in_session(ss.FUTURES, ny("2026-12-20T18:30"))
    assert not ss.in_session(ss.FUTURES, ny("2026-12-21T17:30"))
    assert not ss.closed_long(ss.FUTURES, ny("2026-12-21T17:30"))
    assert ss.next_long_close(ss.FUTURES, ny("2026-12-14T12:00")) == ny("2026-12-18T17:00")


def test_good_friday_closes_the_futures_from_thursday():
    assert ss.next_long_close(ss.FUTURES, ny("2027-03-24T12:00")) == ny("2027-03-25T17:00")


def test_an_instant_past_the_years_written_is_not_covered():
    assert ss.covered(utc("2026-12-20T12:00"))
    assert not ss.covered(utc("2028-01-03T12:00"))
    assert not ss.covered(utc("2027-12-28T12:00"))


# -- AT-33: G7 and G9 -----------------------------------------------------------------------------------------------------

def stock(**over) -> dict:
    return world(**{"coin": "xyz:MSTR", "market_type": "stocks", "market_class": "Stocks", "market_hours": ss.US_CASH,
                    "atr_1h_us": "2", **over})


def fact(fid, order, m, horizon) -> dict:
    return next(f for f in fx.evaluate(order, m, None, horizon, CAT) if f["id"] == fid)


SWING = ("swing", "default")
INTRADAY = ("intraday", "target_near")


@pytest.mark.parametrize("side", ["long", "short"])
def test_g7_fires_within_72_hours_of_friday_s_close_and_says_the_hours(side):
    at = ny("2026-12-16T15:00")                 # Wednesday: Friday 16:00 is 49 hours away
    got = fact("G7", ticket(coin="xyz:MSTR", side=side, at_ms=at), stock(), SWING)
    assert got["fired"] and got["figures"] == {"h": "49"}
    left, right = CAT.words(CAT.row("G7", "swing"), side, got["figures"])
    assert (left, right) == ("Weekend gap ahead", "Closes in 49h")


def test_g7_is_silent_73_hours_before_the_close():
    got = fact("G7", ticket(coin="xyz:MSTR", at_ms=ny("2026-12-15T15:00")), stock(), SWING)
    assert got["applicable"] and got["read"] and not got["fired"]


def test_g7_on_a_saturday_says_the_underlying_closed():
    got = fact("G7", ticket(coin="xyz:MSTR", at_ms=ny("2026-12-19T12:00")), stock(), SWING)
    assert got["fired"] and got["figures"] == {"h": "0"} and got["values"]["closed"]


@pytest.mark.parametrize("at", ["2026-12-18T17:00", "2026-12-21T08:00"])
def test_g7_from_friday_s_close_to_monday_s_open_says_the_underlying_closed(at):
    got = fact("G7", ticket(coin="xyz:MSTR", at_ms=ny(at)), stock(), SWING)
    assert got["fired"] and got["figures"] == {"h": "0"}, at


def test_a_stock_listed_abroad_has_neither_session_fact():
    skhx = stock(coin="xyz:SKHX", market_hours=ss.ABROAD)
    assert not fact("G7", ticket(coin="xyz:SKHX", at_ms=ny("2026-12-18T05:00")), skhx, SWING)["applicable"]
    assert not fact("G9", ticket(coin="xyz:SKHX", stop="661", at_ms=ny("2026-12-17T08:50")), skhx,
                    INTRADAY)["applicable"]


def test_g7_reads_the_order_s_instant_not_the_map_s_close():
    m = stock(close_ms=ny("2026-12-15T15:00") // H * H)
    assert fact("G7", ticket(coin="xyz:MSTR", at_ms=ny("2026-12-16T15:00")), m, SWING)["fired"]


def test_g7_has_no_intraday_row_and_no_crypto_hours():
    assert not fact("G7", ticket(coin="xyz:MSTR", at_ms=ny("2026-12-17T15:00")), stock(), INTRADAY)["applicable"]
    btc = world(coin="BTC", market_class="Crypto")
    assert not fact("G7", ticket(coin="BTC", at_ms=ny("2026-12-17T15:00")), btc, SWING)["applicable"]


def test_a_builder_s_market_whose_type_is_not_read_is_not_read():
    unread = stock(market_type=None, market_class=None, market_hours=None)
    got = fact("G7", ticket(coin="xyz:MSTR", at_ms=ny("2026-12-17T15:00")), unread, SWING)
    assert got["applicable"] and not got["read"] and got["unread"] == ["Market hours"]


def test_a_type_read_with_no_class_has_no_hours():
    pre_ipo = stock(coin="xyz:SPACEX", market_type="preipo", market_class=None, market_hours=None)
    assert not fact("G7", ticket(coin="xyz:SPACEX", at_ms=ny("2026-12-17T15:00")), pre_ipo, SWING)["applicable"]


@pytest.mark.parametrize("coin", ["io:SKHX", "io:TCNT", "io:XIAOMI", "xyz:SMSN"])
def test_the_asian_listings_without_a_proof_are_abroad_by_name(coin):
    assert ss.hours_of("Stocks", coin, None) == ss.ABROAD
    assert ss.hours_of("Stocks", "io:NVDA", None) == ss.US_CASH


def test_an_instant_past_the_calendar_is_market_hours_not_read():
    for fid, h in (("G7", SWING), ("G9", INTRADAY)):
        got = fact(fid, ticket(coin="xyz:MSTR", at_ms=utc("2028-02-01T14:00")), stock(), h)
        assert not got["read"] and got["unread"] == ["Market hours"], fid


@pytest.mark.parametrize("side,stop", [("long", "661"), ("short", "663")])
def test_g9_fires_40_minutes_before_the_open_on_a_stop_under_the_session_s_atr(side, stop):
    got = fact("G9", ticket(coin="xyz:MSTR", side=side, stop=stop, at_ms=ny("2026-12-17T08:50")), stock(), INTRADAY)
    assert got["fired"] and got["figures"] == {"min": "40"}
    assert CAT.words(CAT.row("G9", "intraday"), side, got["figures"]) == ("Volatile open ahead", "US open in 40 min")


def test_g9_is_silent_61_minutes_before_the_open_or_on_a_stop_at_the_session_s_atr():
    early = fact("G9", ticket(coin="xyz:MSTR", stop="661", at_ms=ny("2026-12-17T08:29")), stock(), INTRADAY)
    wide = fact("G9", ticket(coin="xyz:MSTR", stop="660", at_ms=ny("2026-12-17T08:50")), stock(), INTRADAY)
    assert not early["fired"] and early["read"] and not wide["fired"] and wide["read"]


def test_g9_only_on_a_stock_with_a_stop_and_intraday():
    oil = world(coin="xyz:CL", market_type="commodities", market_class="Commodities", market_hours=ss.FUTURES)
    assert not fact("G9", ticket(coin="xyz:CL", stop="661", at_ms=ny("2026-12-17T08:50")), oil, INTRADAY)["applicable"]
    assert not fact("G9", ticket(coin="xyz:MSTR", stop=None, at_ms=ny("2026-12-17T08:50")), stock(),
                    INTRADAY)["applicable"]
    assert not fact("G9", ticket(coin="xyz:MSTR", stop="661", at_ms=ny("2026-12-17T08:50")), stock(),
                    SWING)["applicable"]


def test_g9_without_the_session_s_atr_is_candles_not_read_only_when_the_open_is_near():
    near = fact("G9", ticket(coin="xyz:MSTR", stop="661", at_ms=ny("2026-12-17T08:50")), stock(atr_1h_us=None),
                INTRADAY)
    far = fact("G9", ticket(coin="xyz:MSTR", stop="661", at_ms=ny("2026-12-17T12:00")), stock(atr_1h_us=None),
               INTRADAY)
    assert not near["read"] and near["unread"] == ["Candles"] and far["read"] and not far["fired"]


def test_the_session_facts_open_no_file_and_read_no_clock_when_they_run(monkeypatch):
    """The runtime isolation of `test_preorder_facts`, on G7 and G9 themselves (the packaged version runs neither)."""
    import builtins
    import io
    import pathlib
    import time

    def refused(*_a, **_k):
        raise AssertionError("a file or the clock read by a session fact")
    ss.intervals(ss.US_CASH)
    monkeypatch.setattr(builtins, "open", refused)
    monkeypatch.setattr(io, "open", refused)
    for name in ("read_text", "read_bytes", "open", "exists", "is_file", "stat"):
        monkeypatch.setattr(pathlib.Path, name, refused)
    for name in ("time", "time_ns", "monotonic", "localtime", "gmtime"):
        monkeypatch.setattr(time, name, refused)
    for h, at in ((SWING, "2026-12-16T15:00"), (INTRADAY, "2026-12-17T08:50")):
        fid = "G7" if h == SWING else "G9"
        assert fact(fid, ticket(coin="xyz:MSTR", stop="661", at_ms=ny(at)), stock(), h)["fired"], fid


def test_v0003_runs_neither_session_fact_v0004_both():
    order = ticket(coin="xyz:MSTR", at_ms=ny("2026-12-17T08:50"))
    ids = {f["id"] for f in fx.evaluate(order, stock(), None, SWING, cm.load("v0003"))}
    assert not ids & {"G7", "G9"}
    assert "G7" in {f["id"] for f in fx.evaluate(order, stock(), None, SWING, cm.load("v0004"))}


# -- the map's class and the session's ATR -------------------------------------------------------------------------------

def candles(first_ms: int, n: int, spread_in=D(4), spread_out=D(1)) -> list:
    out = []
    for i in range(n):
        t = first_ms + i * H
        s = spread_in if ss.overlaps(ss.US_CASH, t, t + H) else spread_out
        out.append({"t": t, "o": D(100), "h": D(100) + s / 2, "l": D(100) - s / 2, "c": D(100), "v": D(1)})
    return out


def test_the_map_keeps_the_class_and_a_stock_s_atr_on_its_session_hours():
    close = utc("2026-12-18T21:00")
    hours = candles(close - 400 * H, 400)
    m = pmap.build("xyz:MSTR", close, {"1h": hours, "4h": [], "1d": [], "events": [], "type": "Stocks"})
    assert m["v"] == pmap.VERSION == 7 and (m["market_class"], m["market_hours"]) == ("Stocks", ss.US_CASH)
    assert D(m["atr_1h_us"]) == D(4)
    assert D(m["atr"]["1h"]) < D(4)
    crypto = pmap.build("BTC", close, {"1h": hours, "4h": [], "1d": [], "events": [], "type": "Crypto"})
    assert crypto["market_class"] == "Crypto" and crypto["market_hours"] is None and crypto["atr_1h_us"] is None
    unread = pmap.build("xyz:MSTR", close, {"1h": hours, "4h": [], "1d": [], "events": []})
    assert unread["market_class"] is None
    #: SK HYNIX, MINIMAX AND UNITREE, LISTED IN SEOUL, HONG KONG AND SHANGHAI: no US hours
    for coin in ("xyz:SKHX", "xyz:MINIMAX", "xyz:UNITREE"):
        abroad = pmap.build(coin, close, {"1h": hours, "4h": [], "1d": [], "events": [], "type": "Stocks"})
        assert abroad["market_hours"] == ss.ABROAD and abroad["atr_1h_us"] is None, coin


def test_every_stock_s_proof_abroad_is_read_abroad_by_the_proof_alone():
    """The proof's branch, without the names: every builder stock whose Binance underlying is not a US share."""
    from openinterests.market import binance
    proofs = binance.LIST["markets"]["proofs"]
    abroad = {c for c, p in proofs.items() if (p.get("binance") or {}).get("underlyingType") not in (None, "EQUITY")
              and "EQUITY" in (p.get("binance") or {}).get("underlyingType", "")}
    assert {"xyz:SKHX", "xyz:MINIMAX", "xyz:CXMT", "xyz:UNITREE"} <= abroad
    for coin in abroad:
        assert ss.hours_of("Stocks", "dex:" + coin.split(":")[-1] + "X", proofs[coin]) == ss.ABROAD, coin
    assert ss.hours_of("Stocks", "xyz:MSTR", proofs["xyz:MSTR"]) == ss.US_CASH


def test_a_review_judges_the_market_hours_at_its_own_instant():
    from openinterests.preorder import review as rv

    class Maps:
        def map(self, coin, now_ms):
            return stock()
    at = ny("2026-12-16T15:00")
    got = rv.run(ticket(coin="xyz:MSTR", target=None), at, maps=Maps(), account=None, catalogue=CAT)
    g7 = next(f for f in got["facts"] if f["id"] == "G7")
    assert g7["fired"] and g7["figures"] == {"h": "49"}
