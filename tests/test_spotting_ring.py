"""THE STRONGEST HOURS SAID ON TELEGRAM (framing 109-spotting, lot 2): the rule and its text against the replay Vincent's
drawings come from, 1 to 22 December 2026 (`tests/fixtures/spotting/ring-replay.json.gz`: the hours of its 70 crypto markets,
its bars, its 92 closes, and its 83 messages once a market needs a price at 2 or a level, each text written from the
reference's own figures); TradFi's the same way (lot 3, `ring-replay-tradfi.json.gz`: 81 markets, its bars, its 46 messages
once a company's most traded contract alone rings and SP500 leads); what a scan writes; who receives it, once, in time."""
from __future__ import annotations

import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from openinterests.account import files as af
from openinterests.spotting import counters as ct
from openinterests.spotting import link, quiet as qt
from openinterests.spotting import ring, scan, store
from openinterests.spotting import send as sd
from openinterests.spotting import texts as tx
from openinterests.spotting import trending as tr
from tests.test_spotting_counters import ADDR, Info, fill, funding
from tests.test_spotting_scan import CLOSE, MIN, MOVES, World
from tests.test_spotting_trending import _level

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "machine"))
import spotting_counters  # noqa: E402

H, DAY = ring.H, ring.DAY
BASE = "https://app.openinterests.trade"
REPLAY = json.loads(gzip.decompress((Path(__file__).parent / "fixtures" / "spotting" / "ring-replay.json.gz").read_bytes()))
DAYS = [d for d, _ in REPLAY["bars"][:-1]]
TRADFI = json.loads(gzip.decompress(
    (Path(__file__).parent / "fixtures" / "spotting" / "ring-replay-tradfi.json.gz").read_bytes()))


def ms(text: str) -> int:
    return int(datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp() * 1000)


# -- the replay ----------------------------------------------------------------------------------------------------------------

def test_the_bar_of_each_night_is_the_replay_s_and_the_last_one_is_the_one_served_until_seven_days_are_kept():
    for day, want in REPLAY["bars"]:
        assert ring.bar(REPLAY["hours"], tr.CRYPTO, day, REPLAY["from_ms"]) == want
    assert REPLAY["bars"][-1] == [ms("2026-12-23 00:00"), ring.REPLAY_BAR[tr.CRYPTO]]


@pytest.mark.parametrize("only_told, n", [(False, 92), (True, 83)])
def test_the_replay_rings_at_its_own_closes_its_markets_in_its_own_order(only_told, n):
    want = {m["close"]: m["names"] for m in REPLAY["messages"]} if only_told else dict(REPLAY["rings"])
    got = {}
    for day, bar in REPLAY["bars"][:-1]:
        got.update(ring.rings(REPLAY["hours"], bar, day, day + DAY, only_told=only_told))
    assert {t: [c for _, c in q] for t, q in got.items()} == want and len(got) == n


def _said(m: dict, cls: str = tr.CRYPTO) -> dict:
    """The message `m` of the replay, built by the module from the figures of its markets at its close."""
    markets, see = {}, m["close"] + ring.SEEN_MS
    for coin, x in m["markets"].items():
        hour = dict(x["hour"], level=_level(x["hour"]["level"], x["hour"]))
        markets[coin] = {"class": cls, "now": x["now"], "oi_now": x["oi_now"], "rsi": x["rsi"], "hours": [hour]}
        #: THE STRENGTH ITSELF FOUND AGAIN, AND THE RIGHT TO RING
        close, s, may = ring.told(markets[coin], hour, see)
        assert close == m["close"] and s == pytest.approx(x["s"], abs=1e-5) and may
    kept = ring.roll({}, markets, m["close"], see)
    kept["bars"][cls] = {"day_ms": (m["close"] - 1) // DAY * DAY, "strength": m["bar"]}
    return ring.message(kept, cls, markets, see, written_ms=see)


@pytest.mark.parametrize("cls, n", [(tr.CRYPTO, 83), (tr.TRADFI, 46)])
def test_every_message_is_written_as_the_drawing_writes_it(cls, n):
    messages = (REPLAY if cls == tr.CRYPTO else TRADFI)["messages"]
    assert len(messages) == n
    for m in messages:
        got = _said(m, cls)
        assert (got["close_ms"], got["coin"]) == (m["close"], m["names"][0])
        assert [x["coin"] for x in got["also"]] == m["names"][1:4]
        text = ring.text(got, BASE)
        assert tx.plain(text) == tx.plain(m["text"]) and text.split("\n")[0] == m["text"].split("\n")[0]
        for name in m["names"]:                         # PUMP is a market
            text = text.replace(name, "")
        assert not tx.direction_words(text) and "\u2014" not in text


def test_the_two_crypto_messages_vincent_validated_links_included():
    by_close = {m["close"]: m for m in REPLAY["messages"]}
    zec = _said(by_close[ms("2026-12-22 20:00")])
    [m] = ring.messages(zec["close_ms"], [{"event": zec}], BASE)
    assert m["text"] == ("<b>ZEC +10.4% in 1h</b>, z\u00a03.8, $658.58\nReclaimed Prev day Low, $608.00\n"
                         "OI +4.7%, z\u00a02.0\nCVD perps +$25.7M, z\u00a03.1\nVolume 5.2\u00d7, z\u00a02.4")
    assert m["buttons"] == [("View ZEC", f"{BASE}/asset/zec/?spot={zec['id']}")] and m["events"] == [zec["id"]]
    btc = _said(by_close[ms("2026-12-22 21:00")])
    [m] = ring.messages(btc["close_ms"], [{"event": btc}], BASE)

    def also(coin, name, change):
        return f'<a href="{BASE}/asset/{coin}/?spot={btc["id"]}">{name}</a>\u00a0{change}'
    assert m["text"] == ("<b>BTC +3.5% in 1h</b>, z\u00a03.4, $47,037\nBroke Prev day High, $46,457\n"
                         "CVD perps +$268.2M, z\u00a03.7\n\nAlso "
                         + ", ".join([also("near", "NEAR", "+4.9%"), also("kpepe", "kPEPE", "+3.4%"),
                                      also("strk", "STRK", "+9.7%")]))
    assert m["buttons"] == [("View BTC", f"{BASE}/asset/btc/?spot={btc['id']}")]


# -- TradFi's replay --------------------------------------------------------------------------------------------------------------

def _tradfi(i: int) -> dict:
    """The hours kept as on the `i`th day, its contracts' `day_usd` that day (told only where a company has several)."""
    return {"markets": {c: {"class": tr.TRADFI, "day_usd": (TRADFI["day_usd"].get(c) or {i: 1})[i], "hours": q}
                        for c, q in TRADFI["hours"].items()}}


def test_tradfi_s_bar_of_each_night_is_the_replay_s_and_the_last_one_is_served_until_seven_days_are_kept():
    hours = ring.of_class(_tradfi(0), tr.TRADFI)
    for day, want in TRADFI["bars"]:
        assert ring.bar(hours, tr.TRADFI, day, TRADFI["from_ms"]) == want
    assert TRADFI["bars"][-1] == [ms("2026-12-23 00:00"), ring.REPLAY_BAR[tr.TRADFI]] == [ms("2026-12-23 00:00"), 10.6]


def test_tradfi_rings_at_the_replay_s_46_closes_its_markets_in_its_order_no_company_twice():
    got, every = {}, {}
    for i, (day, bar) in enumerate(TRADFI["bars"][:-1]):
        kept = _tradfi(i)
        got.update(ring.rings(ring.ringing(kept, tr.TRADFI), bar, day, day + DAY, only_told=True))
        every.update(ring.rings(ring.of_class(kept, tr.TRADFI), bar, day, day + DAY, only_told=True))
    assert {t: [c for _, c in q] for t, q in got.items()} == {m["close"]: m["names"] for m in TRADFI["messages"]}
    #: EVERY CONTRACT COUNTED, one close more: EWY's small one, an hour before the one people trade; and MU said twice
    assert (len(got), len(every)) == (46, 47)
    assert [c for _, c in every[ms("2026-12-15 01:00")]] == ["io:EWY"] and ms("2026-12-15 01:00") not in got
    assert got[ms("2026-12-15 02:00")][0][1] == "xyz:EWY"
    assert all(len({tr.company(c) for _, c in q}) == len(q) for q in got.values())


def test_the_tradfi_message_vincent_validated_its_button_on_its_contract():
    tsla = _said(next(m for m in TRADFI["messages"] if m["close"] == ms("2026-12-15 11:00")), tr.TRADFI)
    [m] = ring.messages(tsla["close_ms"], [{"event": tsla}], BASE)
    assert m["text"] == ("<b>TSLA +1.8% in 1h</b>, z\u00a02.8, $371.44\nBroke Prev day High, $370.31\n"
                         "OI +6.2%, z\u00a02.9\nVolume 5.4\u00d7, z\u00a03.6")
    assert m["buttons"] == [("View TSLA", f"{BASE}/asset/xyz-tsla/?spot={tsla['id']}")]
    assert tsla["coin"] == "xyz:TSLA" and tsla["class"] == tr.TRADFI


def test_sp500_leads_its_class_when_it_rings_as_btc_does():
    m = _said(next(m for m in TRADFI["messages"] if m["close"] == ms("2026-12-05 13:00")), tr.TRADFI)
    assert m["strength"] < min(x["strength"] for x in m["also"])
    text = ring.text(m, BASE)
    assert tx.plain(text).split("\n")[:2] == ["SP500 \u22120.4% in 1h, z\u00a0\u22123.2, $7,231.6",
                                             "Broke Prev day Low, $7,249.7"]
    assert tx.plain(text).endswith("Also COIN\u00a0\u22124.7%, IREN\u00a0\u22123.5%, CRCL\u00a0\u22124.7%")
    assert f'<a href="{BASE}/asset/xyz-coin/?spot={m["id"]}">COIN</a>' in text


def test_a_currency_s_prices_carry_no_dollar_sign():
    m = _said(next(m for m in TRADFI["messages"] if m["names"] == ["xyz:EUR"]), tr.TRADFI)
    assert tx.plain(ring.text(m, BASE)).split("\n")[:2] == ["EUR \u22120.3% in 1h, z\u00a0\u22122.9, 1.0779",
                                                           "Broke Prev day Low, 1.0793"]


# -- the rule's edges -------------------------------------------------------------------------------------------------------------

T0 = ms("2026-12-10 10:00")


def test_a_market_rings_again_only_after_four_hours_without_an_hour_at_the_bar():
    hours = [[T0 + n * H, 9.0, True] for n in (0, 4, 8, 13)]
    assert list(ring.rings({"SOL": hours}, 9.0, 0, T0 + DAY, only_told=True)) == [T0, T0 + 13 * H]
    #: AN HOUR WHOSE PRICE DID NOT MOVE NEITHER RINGS NOR HOLDS THE NEXT
    hours = [[T0, 9.0, False], [T0 + H, 9.0, True]]
    assert list(ring.rings({"SOL": hours}, 9.0, 0, T0 + DAY, only_told=True)) == [T0 + H]


def test_btc_leads_whatever_its_strength():
    got = ring.rings({"SOL": [[T0, 12.0, True]], "BTC": [[T0, 9.0, True]], "ETH": [[T0, 11.0, True]]}, 9.0, 0, T0,
                     only_told=True)
    assert [c for _, c in got[T0]] == ["BTC", "SOL", "ETH"]
    #: CRYPTO HAS NO COMPANY: each of its markets rings for itself, a name alike or not
    alike = {"markets": {c: {"class": tr.CRYPTO, "hours": [[T0, 9.0, True]]} for c in ("BTC", "flx:BTC")}}
    assert ring.ringing(alike, tr.CRYPTO) == ring.of_class(alike, tr.CRYPTO)


@pytest.mark.parametrize("small, large", [("io:MU", "xyz:MU"), ("xyz:SKHY", "xyz:SKHX")])
def test_of_two_contracts_of_a_company_at_one_close_the_most_traded_rings_alone_on_the_page_s_choice(small, large):
    def market(usd, volume):
        return {"class": tr.TRADFI, "day_usd": usd, "now": 105.0, "oi_now": 1100.0, "rsi": None,
                "hours": [_hour(z=[2.5, volume, 2.0, 3.0, None, 3.0, None])]}
    markets = {small: market(3e5, 9.0), large: market(3e7, 3.0)}
    kept = ring.roll({}, markets, T0, T0 + MIN)
    kept["bars"][tr.TRADFI] = {"day_ms": (T0 - 1) // DAY * DAY, "strength": 6.0}
    m = ring.message(kept, tr.TRADFI, markets, T0 + MIN, written_ms=T0 + MIN)
    assert (m["coin"], m["also"]) == (large, [])
    assert [r["coin"] for r in tr.ranked(tr.TRADFI, markets, T0 + MIN)] == [large]
    #: THE LARGE ONE QUIET, not even read for a day: the small one still rings for nobody
    kept = ring.roll(kept, {small: dict(markets[small], hours=[_hour(t=T0 + 25 * H)])}, T0 + 25 * H, T0 + 25 * H + MIN)
    kept["bars"][tr.TRADFI] = {"day_ms": (T0 + 25 * H - 1) // DAY * DAY, "strength": 6.0}
    assert ring.message(kept, tr.TRADFI, {small: markets[small]}, T0 + 25 * H + MIN, written_ms=T0) is None


def _hour(**over):
    z = [2.5, 3.0, 2.0, 3.0, None, 3.0, None]
    return {"t": T0, "o": 100.0, "c": 105.0, "now": [0.05, 9e6, 5.0, 5.0, 0.001, 1e6, None], "z": z, "oi_from": 1000.0,
            "times": 3.0, "level": None, "usd_24h": 6e6, **over}


@pytest.mark.parametrize("over, now, want", [
    ({}, 105.0, True),
    ({"z": [1.9, 3.0, 2.0, 3.0, None, 3.0, None]}, 105.0, False),                      # the price under 2, no level
    ({}, 100.0, False),                                                                 # its move undone since
    ({"z": [1.9, 3.0, 2.0, 3.0, None, 3.0, None],
      "level": {"words": "Broke Prev day High", "price": "104.00", "x": 104.0, "over": True, "name": "PDH"}}, 105.0, True),
    ({"z": [1.9, 3.0, 2.0, 3.0, None, 3.0, None],
      "level": {"words": "Broke Prev day High", "price": "104.00", "x": 104.0, "over": True, "name": "PDH"}}, 103.0, False),
])
def test_a_market_may_ring_when_its_price_reads_2_or_it_holds_a_level_when_the_message_is_built(over, now, want):
    got = ring.told({"now": now, "oi_now": 1100.0, "rsi": None}, _hour(**over), T0 + 20 * MIN)
    assert got[0] == T0 and got[2] is want


def test_five_markets_at_one_close_make_one_message_and_three_names_after_the_first():
    markets = {f"C{i}": {"class": tr.CRYPTO, "now": 105.0, "oi_now": 1100.0, "rsi": None,
                         "hours": [_hour(z=[2.5, 3.0 + i, 2.0, 3.0, None, 3.0, None])]} for i in range(5)}
    kept = ring.roll({}, markets, T0, T0 + MIN)
    kept["bars"][tr.CRYPTO] = {"day_ms": (T0 - 1) // DAY * DAY, "strength": 6.0}
    m = ring.message(kept, tr.CRYPTO, markets, T0 + MIN, written_ms=T0 + MIN)
    assert (m["coin"], [x["coin"] for x in m["also"]]) == ("C4", ["C3", "C2", "C1"])


def test_under_5m_over_24_hours_a_market_counts_for_nothing():
    market = {"now": 105.0, "oi_now": 1100.0, "rsi": None}
    assert ring.told(market, _hour(usd_24h=4.9e6), T0 + MIN) is None
    assert ring.told(market, _hour(usd_24h=5e6), T0 + MIN) is not None


def test_the_bar_is_the_replay_s_until_seven_days_are_kept_then_its_own_reset_once_a_day_and_the_hours_pruned():
    first = REPLAY["from_ms"]
    markets = {c: {"class": tr.CRYPTO, "to": q[-1][0] if q else 0, "hours": q} for c, q in REPLAY["hours"].items()}

    def kept(close, **bars):
        return {"v": 1, "close_ms": close, "from_ms": first, "bars": bars,
                "markets": {c: dict(m, hours=[h for h in m["hours"] if h[0] <= close]) for c, m in markets.items()}}
    assert ring.set_bar(kept(first + 7 * DAY - H), tr.CRYPTO) == 9.5
    own = kept(first + 7 * DAY + H)
    assert ring.set_bar(own, tr.CRYPTO) == REPLAY["bars"][0][1] == 8.05
    #: 00:00 UTC IS STILL THE DAY BEFORE'S; ITS OWN DAY'S BAR, ONCE SET, STANDS TO THE NEXT NIGHT
    assert ring.set_bar(kept(first + 8 * DAY, Crypto=own["bars"]["Crypto"]), tr.CRYPTO) == 8.05
    assert ring.set_bar(kept(first + 8 * DAY + H, Crypto=own["bars"]["Crypto"]), tr.CRYPTO) == REPLAY["bars"][1][1]
    end = REPLAY["to_ms"]
    rolled = ring.roll(kept(end), {}, end + H, end + H + 10 * MIN)
    times = [h[0] for m in rolled["markets"].values() for h in m["hours"]]
    assert min(times) > end + H - 15 * DAY and rolled["from_ms"] == first
    #: MORE THAN A DAY NOT SCANNED: its days start again
    assert ring.roll(kept(end), {}, end + 25 * H, end + 26 * H)["from_ms"] == end + H


# -- what a scan writes ---------------------------------------------------------------------------------------------------------

@pytest.fixture
def low_bar(monkeypatch):
    """The scan's world is quiet by the replay's bar: its moves reach this one."""
    monkeypatch.setitem(ring.REPLAY_BAR, tr.CRYPTO, 6.0)


def said(root) -> list:
    return store.rings_in(root, 0, CLOSE + 30 * DAY)


def kept_hours(root) -> dict:
    return json.loads((root / "spotting" / scan.RING_HOURS).read_text())


def test_a_first_run_writes_the_last_close_alone_and_keeps_the_day_s_hours(tmp_path, low_bar):
    line = World(tmp_path).run()
    [m] = said(tmp_path)
    assert (m["coin"], m["close_ms"], m["class"], m["kind"]) == ("BTC", CLOSE, "Crypto", "trending")
    assert m["change"] == "+3.0%" and m["level"] == {"words": "Broke OI wall", "price": "101.00"}
    #: SOL MOVED TWO HOURS BEFORE: never said, its hour kept, so that it does not ring again before four hours
    kept = kept_hours(tmp_path)
    assert [h[0] for h in kept["markets"]["SOL"]["hours"] if h[1] >= 6] == [CLOSE - 2 * H]
    assert kept["markets"]["SOL"]["to"] == CLOSE and kept["from_ms"] == CLOSE - DAY
    assert line["rings"] == {"Crypto": {"bar": 6.0, "coins": ["BTC"]}, "TradFi": {"bar": 10.6, "coins": []}}
    assert kept["markets"]["xyz:NVDA"]["day_usd"] == 48e6 and kept["markets"]["xyz:NVDA"]["hours"]


@pytest.fixture
def both_ring(monkeypatch, low_bar):
    """BTC and NVDA at the same close, each at its class's bar."""
    monkeypatch.setitem(ring.REPLAY_BAR, tr.TRADFI, 6.0)
    monkeypatch.setitem(MOVES, ("xyz:NVDA", CLOSE), 105)
    monkeypatch.delitem(MOVES, ("xyz:NVDA", CLOSE - H))


def test_a_close_where_both_classes_ring_writes_a_message_each(tmp_path, both_ring):
    line = World(tmp_path).run()
    got = said(tmp_path)
    assert [(m["class"], m["coin"], m["close_ms"]) for m in got] == [("Crypto", "BTC", CLOSE), ("TradFi", "xyz:NVDA", CLOSE)]
    assert got[0]["id"] != got[1]["id"] and [x["coins"] for x in line["rings"].values()] == [["BTC"], ["xyz:NVDA"]]


@pytest.mark.parametrize("down, left", [("Crypto", "xyz:NVDA"), ("TradFi", "BTC")])
def test_one_class_s_failure_costs_neither_the_other_s_message_nor_the_hours(tmp_path, both_ring, monkeypatch, down, left):
    whole = ring.message
    monkeypatch.setattr(ring, "message", lambda kept, cls, *a, **k: 1 / 0 if cls == down else whole(kept, cls, *a, **k))
    line = World(tmp_path).run()
    assert [m["coin"] for m in said(tmp_path)] == [left] and kept_hours(tmp_path)["close_ms"] == CLOSE
    assert line["ring_failed"].startswith(f"{down}: ZeroDivisionError")


def test_the_first_run_after_the_installation_says_nothing_of_a_market_already_moving(tmp_path, low_bar, monkeypatch):
    """The hours the served scan kept before this rule: they have no `usd_24h`, and there is no file of the bar."""
    monkeypatch.setitem(MOVES, ("BTC", CLOSE - H), 104)
    w = World(tmp_path, CLOSE - H)
    w.run()
    (tmp_path / "spotting" / scan.RING_HOURS).unlink()
    for p in (tmp_path / "spotting").glob("rings-*"):
        p.unlink()
    doc = w.hours()
    for m in doc["markets"].values():
        for h in m["hours"]:
            del h["usd_24h"]
    store.replace(tmp_path, scan.HOURS, doc)
    w.now = CLOSE + 5 * MIN
    w.run()
    assert [h[0] for h in kept_hours(tmp_path)["markets"]["BTC"]["hours"] if h[1] >= 6] == [CLOSE - H, CLOSE]
    assert said(tmp_path) == []


def test_a_run_that_catches_up_several_closes_writes_the_last_one_s_alone(tmp_path, low_bar):
    w = World(tmp_path, CLOSE - 3 * H)
    w.run()
    assert said(tmp_path) == []
    w.now = CLOSE + 5 * MIN
    w.run()                                             # SOL's hour, two closes before, and BTC's
    assert [(m["coin"], m["close_ms"]) for m in said(tmp_path)] == [("BTC", CLOSE)]
    w.run()                                             # the close judged already
    assert len(said(tmp_path)) == 1


def test_a_run_cut_writes_nothing_to_send_and_the_next_one_only_its_own_close(tmp_path, low_bar):
    w = World(tmp_path)

    def cut(coin):
        if coin == "xyz:NVDA":
            raise scan.Late()
    w.on_read = cut
    assert w.run()["stays"] == "out of time" and said(tmp_path) == []
    assert not (tmp_path / "spotting" / scan.RING_HOURS).exists()
    w.on_read, w.now = lambda coin: None, CLOSE + H + 5 * MIN
    assert "rows" in w.run() and said(tmp_path) == []
    assert CLOSE in [h[0] for h in kept_hours(tmp_path)["markets"]["BTC"]["hours"]]


def test_a_failure_of_the_message_never_costs_the_home_its_record_and_is_said(tmp_path, monkeypatch):
    monkeypatch.setattr(ring, "roll", lambda *a: 1 / 0)
    line = World(tmp_path).run()
    assert line["rows"] == {"Crypto": 2, "TradFi": 1} and "stays" not in line
    assert line["ring_failed"].startswith("ZeroDivisionError") and scan.record(tmp_path)["close_ms"] == CLOSE


# -- who receives it --------------------------------------------------------------------------------------------------------------

CHAT, TOKEN, OTHER = 4242, "123:abc", "0x" + "b" * 40
T = ms("2026-12-17 11:00")                              # the close of the message sent below
AT = T + 11 * MIN + 15_000
LOSING = dict(fills=[fill("AVAX", "B", "10", "40", T - 9 * H, fee="0.2"),
                     fill("AVAX", "A", "10", "28.2", T - 6 * H, "10", fee="0.2")],
              funding=[funding("AVAX", "-1.6", T - 7 * H)])
LIMIT = {"allocated_usd": "10000", "allocated_history": [{"at_ms": T - 40 * H, "usd": "10000"}],
         "spotting": {"limits": [{"at_ms": T - 12 * H, "day_loss_pct": "2", "trades_per_day": None}]}}


class Telegram:
    def __init__(self, *fail):
        self.calls, self.fail = [], list(fail)

    def __call__(self, token, payload, *, timeout=None):
        assert token == TOKEN
        self.calls.append(payload)
        if self.fail and (exc := self.fail.pop(0)):
            raise exc
        return {"message_id": len(self.calls)}


def _ring(close=T, coin="ZEC"):
    m = dict(_said(next(x for x in REPLAY["messages"] if x["names"][0] == coin and x["close"] >= ms("2026-12-22 20:00"))),
             close_ms=close, id=f"{close // H:016x}")
    return m


#: THE PRICES AT WHICH THE TWO MESSAGES STAND: over the hour's open and the level, for each market they name
HOLDING = {"ZEC": 659.0, "BTC": 47_050.0, "NEAR": 1e6, "kPEPE": 1e6, "STRK": 1e6}


class Mainnet:
    """The job as systemd runs it, every account and its log on disk, Telegram and Hyperliquid answered here; the last
    capture two minutes old, at `prices`."""

    def __init__(self, root, *fail, profile=None, net="mainnet", prices=HOLDING, **info):
        self.root, self.net, self.now, self.tg, self.prices = root, net, AT, Telegram(*fail), prices
        self.info = Info(**info)
        self.folder = self.account(ADDR, profile or {})
        self.reads = lambda *a, **k: (self.info, lambda c, s: __import__("decimal").Decimal("100000"),
                                      lambda: {"weight": 0, "waited_s": 0})

    def account(self, address, profile):
        folder = af.account_root(self.root, address, self.net)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "profile.json").write_text(json.dumps(profile))
        return folder

    def run(self, **environ):
        env = {"OI_NETWORK": self.net, "OI_MOMENTUM_DIR": str(self.root), sd.OPERATOR_ENV: ADDR, sd.TOKEN_ENV: TOKEN,
               sd.CHAT_ENV: str(CHAT), **environ}
        if self.prices is not None:
            doc = {"t_ms": self.now - 2 * MIN, "ctx": {c: ["1", str(p), "1", "0", "1"] for c, p in self.prices.items()}}
            with gzip.open(self.root / "asset-ctx-2026-12-17.jsonl.gz", "at") as f:
                f.write(json.dumps(doc) + "\n")
        return spotting_counters.main({k: v for k, v in env.items() if v is not None}, clock=lambda: self.now / 1000,
                                      sleep=lambda s: setattr(self, "now", self.now + int(s * 1000)), call=self.tg,
                                      reads=self.reads)

    def fates(self, folder=None):
        return [(x["fate"], x["reason"]) for x in store.log_lines(folder or self.folder) if x["kind"] == ring.KIND]


def test_the_message_reaches_the_chat_of_the_alerts_once_its_log_before_and_after(tmp_path):
    m = Mainnet(tmp_path)
    store.write_ring(tmp_path, _ring())
    assert store.write_ring(tmp_path, _ring()) is False
    assert m.run() == 0 and m.run() == 0
    [sent] = m.tg.calls
    assert sent["chat_id"] == CHAT and sent["text"].startswith("<b>ZEC +10.4% in 1h</b>") and sent["parse_mode"] == "HTML"
    assert sent["reply_markup"] == {"inline_keyboard": [[{"text": "View ZEC", "url":
                                                          f"{BASE}/asset/zec/?spot={_ring()['id']}"}]]}
    assert m.fates() == [(sd.SENDING, None), (sd.SENT, None)]
    assert link.last_alert(m.folder, 0, m.now)["fate"] == sd.SENT


def test_the_same_message_written_twice_in_the_file_is_sent_once(tmp_path):
    m = Mainnet(tmp_path)
    for _ in range(2):
        store.append(tmp_path / "spotting" / "rings-2026-12.jsonl", _ring())
    m.run()
    assert len(m.tg.calls) == 1


@pytest.mark.parametrize("fail", [KeyboardInterrupt(), sd.Uncertain("timeout"), sd.Refused(502, "Bad Gateway")])
def test_killed_between_its_log_and_its_call_or_unsure_it_is_never_sent_again(tmp_path, fail):
    m = Mainnet(tmp_path, fail)
    store.write_ring(tmp_path, _ring())
    try:
        m.run()
    except KeyboardInterrupt:
        assert m.fates() == [(sd.SENDING, None)]
    m.now += 5 * MIN
    m.run()
    assert len(m.tg.calls) == 1 and (sd.SENT, None) not in m.fates()


def test_past_its_window_it_is_dropped_and_logged_once(tmp_path):
    m = Mainnet(tmp_path)
    store.write_ring(tmp_path, _ring())
    m.now = T + 41 * MIN + 15_000
    m.run(), m.run()
    assert m.tg.calls == [] and m.fates() == [(sd.DROPPED, sd.LATE)]


def test_the_latest_a_scan_ends_still_leaves_two_runs_of_the_sender():
    """The scan: from :05, 23 minutes at most; the sender: every five minutes from :01:15."""
    ticks = [n * 5 * MIN + 75_000 for n in range(12)]
    assert len([t for t in ticks if 28 * MIN < t < ring.WINDOW_MS - sd.LAST_CALL_MS]) == 2


def test_with_the_alerts_off_or_not_yet_on_nothing_leaves_nor_is_logged(tmp_path):
    m = Mainnet(tmp_path, profile={"spotting": {"on": False}})
    store.write_ring(tmp_path, _ring())
    m.run()
    m.account(ADDR, {"spotting": {"on": True, "on_at_ms": T + 60 * MIN}})
    m.now = T + 61 * MIN
    m.run()
    assert m.tg.calls == [] and m.fates() == []


def test_a_limit_reached_quiets_it_on_the_read_of_the_same_run_after_the_notice(tmp_path):
    m = Mainnet(tmp_path, profile=LIMIT, **LOSING)
    store.write_ring(tmp_path, _ring())
    assert m.run() == 0
    assert [x["text"].split("\n")[0] for x in m.tg.calls] == ["<b>No alerts until 00:00 UTC</b>"]
    assert m.fates() == [(qt.QUIETED, "quiet_day_loss")]


def test_an_account_receives_it_in_its_own_chat_only_where_the_hourly_alerts_go(tmp_path):
    m = Mainnet(tmp_path)
    linked = {"notifications": {"telegram": {"chat_id": 77, "linked_at_ms": T - DAY}}, "spotting": {"on": True}}
    other = m.account(OTHER, linked)
    (other / "fills.jsonl").write_text("{}\n")
    store.write_ring(tmp_path, _ring())
    m.run()
    assert [x["chat_id"] for x in m.tg.calls] == [CHAT]         # the 1h switch off: the followed account alone
    from openinterests.spotting import limits as lm
    lm.note_followed(tmp_path, ADDR, every=True)
    m.run()
    assert [x["chat_id"] for x in m.tg.calls] == [CHAT, 77] and m.fates(other)[-1] == (sd.SENT, None)


@pytest.mark.parametrize("profile", [None, LIMIT])
def test_the_counters_down_never_cost_the_message(tmp_path, profile):
    """With a limit, its last read stands for 15 minutes, as for the hourly alerts."""
    m = Mainnet(tmp_path, profile=profile)
    assert m.run() == 0
    m.now += 5 * MIN
    store.write_ring(tmp_path, _ring())

    def down(*a, **k):
        raise OSError("hyperliquid")
    m.reads = down
    with pytest.raises(OSError):
        m.run()
    assert m.fates() == [(sd.SENDING, None), (sd.SENT, None)]


def test_a_failure_of_the_message_never_costs_the_counters_their_read_nor_the_notice(tmp_path, monkeypatch, capsys):
    from openinterests.spotting import ring_send
    m = Mainnet(tmp_path, profile=LIMIT, **LOSING)
    store.write_ring(tmp_path, _ring())
    monkeypatch.setattr(ring_send, "run", lambda *a, **k: 1 / 0)
    assert m.run() == 1
    assert [x["text"].split("\n")[0] for x in m.tg.calls] == ["<b>No alerts until 00:00 UTC</b>"]
    assert ct.lines(m.folder, "2026-12-17")[-1]["ok"] and "ZeroDivisionError" in capsys.readouterr().err


def test_too_many_messages_for_telegram_waits_for_the_next_run_then_arrives_once(tmp_path):
    m = Mainnet(tmp_path, sd.Refused(429, "Too Many Requests", retry_after=600))
    store.write_ring(tmp_path, _ring())
    m.run()
    assert m.now - AT < spotting_counters.RINGS_S * 1000 and m.fates() == [(sd.SENDING, None), (sd.WAITING, sd.TOO_MANY)]
    m.now += 5 * MIN
    m.run()
    m.now += 5 * MIN
    m.run()
    assert len(m.tg.calls) == 2 and m.fates()[2:] == [(sd.SENDING, None), (sd.SENT, None)]


def test_the_time_left_gone_before_the_call_waits_too_and_past_the_window_it_is_late(tmp_path):
    #: A FIRST ANSWER ASKS 12 SECONDS: under a connection's time is left of the pass, the second call never leaves
    m = Mainnet(tmp_path, *[sd.Refused(429, "Too Many Requests", retry_after=12)] * 9)
    store.write_ring(tmp_path, _ring())
    m.run()
    assert m.fates()[-1] == (sd.WAITING, sd.PASS_ENDED) and len(m.tg.calls) == 1
    m.now = T + 41 * MIN
    m.run(), m.run()
    assert m.fates()[2:] == [(sd.DROPPED, sd.LATE)] and len(m.tg.calls) == 1


def test_a_second_account_does_not_reach_a_pass_that_ended_and_gets_its_message_at_the_next_run(tmp_path):
    from openinterests.spotting import limits as lm
    m = Mainnet(tmp_path, sd.Refused(429, "Too Many Requests", retry_after=6))
    other = m.account(OTHER, LINKED)
    lm.note_followed(tmp_path, ADDR, every=True)
    store.write_ring(tmp_path, _ring())
    m.run()
    assert m.fates()[-1] == (sd.SENT, None) and m.fates(other) == []
    m.run()
    assert m.fates(other)[-1] == (sd.SENT, None) and [x["chat_id"] for x in m.tg.calls] == [CHAT, CHAT, 77]


# -- still true as it leaves -------------------------------------------------------------------------------------------------------

def test_a_level_lost_since_the_scan_loses_its_line_the_hour_s_figures_unchanged(tmp_path):
    m = Mainnet(tmp_path, prices=dict(HOLDING, ZEC=607.0))      # under its level, over the hour's open
    store.write_ring(tmp_path, _ring())
    assert _ring()["still"]["o"] < 607.0 < _ring()["still"]["level"]["x"]
    m.run()
    assert tx.plain(m.tg.calls[0]["text"]).split("\n") == ["ZEC +10.4% in 1h, z\u00a03.8, $658.58", "OI +4.7%, z\u00a02.0",
                                                          "CVD perps +$25.7M, z\u00a03.1", "Volume 5.2\u00d7, z\u00a02.4"]


@pytest.mark.parametrize("coin, gone", [("ZEC", {"ZEC": 590.0}), ("BTC", {"BTC": 45_000.0})])
def test_a_message_no_longer_true_is_dropped_and_logged_so_and_no_other_market_takes_its_place(tmp_path, coin, gone):
    m = Mainnet(tmp_path, prices={**HOLDING, **gone})
    store.write_ring(tmp_path, _ring(coin=coin))
    m.run()
    m.prices = HOLDING                                          # true again five minutes later: decided
    m.now += 5 * MIN
    m.run()
    assert m.tg.calls == [] and m.fates() == [(sd.DROPPED, "no longer true")]


def test_an_also_name_no_longer_true_goes_and_the_line_with_the_last_one(tmp_path):
    ring_ = _ring(coin="BTC")
    m = ring.current(ring_, dict(HOLDING, kPEPE=0.0), AT)
    assert [x["coin"] for x in m["also"]] == ["NEAR", "STRK"]
    m = Mainnet(tmp_path, prices={"BTC": HOLDING["BTC"]})
    store.write_ring(tmp_path, ring_)
    m.run()
    assert "Also" not in m.tg.calls[0]["text"] and m.tg.calls[0]["text"].endswith("z\u00a03.7")


def test_without_a_capture_of_fifteen_minutes_nothing_leaves_until_one_is_kept(tmp_path):
    m = Mainnet(tmp_path, prices=None)
    store.write_ring(tmp_path, _ring())
    m.run()
    m.prices = {"BTC": 1.0}                                     # captured, without this market
    m.run()
    assert m.tg.calls == [] and m.fates() == []
    m.prices, m.now = HOLDING, m.now + 5 * MIN
    m.run()
    assert m.fates() == [(sd.SENDING, None), (sd.SENT, None)]


# -- one message a chat ------------------------------------------------------------------------------------------------------------

LINKED = {"notifications": {"telegram": {"chat_id": 77, "linked_at_ms": T - DAY}}, "spotting": {"on": True}}


@pytest.mark.parametrize("mine, theirs", [({}, {}), (LIMIT, {}), ({}, LIMIT)])
def test_two_accounts_of_one_chat_receive_it_once_whatever_their_pass_and_no_file_names_the_chat(tmp_path, mine, theirs):
    from openinterests.spotting import limits as lm
    m = Mainnet(tmp_path, profile=mine)
    same = {**theirs, "notifications": {"telegram": {"chat_id": CHAT, "linked_at_ms": T - DAY}},
            "spotting": {**(theirs.get("spotting") or {}), "on": True}}
    other = m.account(OTHER, same)
    lm.note_followed(tmp_path, ADDR, every=True)
    store.write_ring(tmp_path, _ring())
    m.run()
    m.now += 5 * MIN
    m.run()
    assert len(m.tg.calls) == 1
    assert sorted(x[-1] for x in (m.fates(), m.fates(other))) == [(sd.DROPPED, "sent to its chat already"), (sd.SENT, None)]
    assert not [p for p in tmp_path.rglob("spotting/*") if p.is_file() and str(CHAT) in p.read_text()]


def test_an_account_linked_to_a_chat_that_has_it_receives_nothing_at_a_later_run_the_first_one_s_alerts_off(tmp_path):
    from openinterests.spotting import limits as lm
    m = Mainnet(tmp_path, sd.Uncertain("timeout"))
    lm.note_followed(tmp_path, ADDR, every=True)
    store.write_ring(tmp_path, _ring())
    m.run()                                                     # it may have arrived
    m.account(ADDR, {"spotting": {"on": False}})
    other = m.account(OTHER, {"notifications": {"telegram": {"chat_id": CHAT, "linked_at_ms": T - DAY}},
                              "spotting": {"on": True}})
    m.now += 5 * MIN
    m.run()
    assert len(m.tg.calls) == 1 and m.fates(other) == [(sd.DROPPED, "sent to its chat already")]


# -- both classes at one close -----------------------------------------------------------------------------------------------------

BOTH = {**HOLDING, "xyz:TSLA": 372.0}


def _two(root) -> list:
    """ZEC's message and TSLA's, of the same close."""
    tsla = _said(next(m for m in TRADFI["messages"] if m["close"] == ms("2026-12-15 11:00")), tr.TRADFI)
    got = [_ring(), dict(tsla, close_ms=T, id="f" * 16)]
    for m in got:
        store.write_ring(root, m)
    return got


def _of(m, coin) -> list:
    return [(x["fate"], x["reason"]) for x in store.log_lines(m.folder) if x["coin"] == coin]


SENT = [(sd.SENDING, None), (sd.SENT, None)]


def test_the_two_messages_of_a_close_both_reach_the_chat_in_one_run_once_for_all_its_accounts(tmp_path):
    from openinterests.spotting import limits as lm
    m = Mainnet(tmp_path, prices=BOTH)
    m.account(OTHER, {"notifications": {"telegram": {"chat_id": CHAT, "linked_at_ms": T - DAY}}, "spotting": {"on": True}})
    lm.note_followed(tmp_path, ADDR, every=True)
    _two(tmp_path)
    m.run(), m.run()
    assert [x["text"].split(" ")[0] for x in m.tg.calls] == ["<b>ZEC", "<b>TSLA"]
    assert _of(m, "ZEC") == _of(m, "xyz:TSLA") == SENT


@pytest.mark.parametrize("fail, coin, other", [([sd.Refused(400, "Bad Request")], "ZEC", "xyz:TSLA"),
                                               ([None, sd.Refused(400, "Bad Request")], "xyz:TSLA", "ZEC")])
def test_one_of_the_two_refused_the_other_is_sent(tmp_path, fail, coin, other):
    m = Mainnet(tmp_path, *fail, prices=BOTH)
    _two(tmp_path)
    m.run(), m.run()
    assert _of(m, coin) == [(sd.SENDING, None), (sd.REFUSED, "400")] and _of(m, other) == SENT and len(m.tg.calls) == 2


def test_one_of_the_two_no_longer_true_is_dropped_alone_and_one_refused_for_their_number_tried_again_alone(tmp_path):
    m = Mainnet(tmp_path, prices=dict(BOTH, ZEC=590.0))
    _two(tmp_path)
    m.run()
    assert _of(m, "ZEC") == [(sd.DROPPED, "no longer true")] and _of(m, "xyz:TSLA") == SENT
    m = Mainnet(tmp_path / "b", sd.Refused(429, "Too Many Requests", retry_after=600), prices=BOTH)
    _two(m.root)
    m.run()
    assert _of(m, "ZEC")[-1] == (sd.WAITING, sd.TOO_MANY) and _of(m, "xyz:TSLA") == SENT
    m.now += 5 * MIN
    m.run()
    assert _of(m, "ZEC")[2:] == SENT and len(m.tg.calls) == 3


def test_a_first_call_so_slow_that_the_pass_has_no_room_left_leaves_the_second_to_the_next_run(tmp_path):
    m = Mainnet(tmp_path, prices=BOTH)
    _two(tmp_path)
    fast = m.tg

    def slow(*a, **k):
        m.now += 6_000 * (not fast.calls)
        return fast(*a, **k)
    m.tg = slow
    m.run()
    assert _of(m, "ZEC") == SENT and _of(m, "xyz:TSLA") == []
    m.now += 5 * MIN
    m.run()
    assert _of(m, "xyz:TSLA") == SENT and len(fast.calls) == 2


# -- the reports -------------------------------------------------------------------------------------------------------------------

def test_the_messages_are_no_alert_of_the_reports_nor_of_the_order_and_have_their_own_count(tmp_path):
    from openinterests.spotting import report as R
    folder, jan = af.account_root(tmp_path, ADDR), ms("2027-01-01 01:00")

    def line(t, name, fate, coin="ZEC", kind=ring.KIND):
        store.log(folder, {"t_ms": t, "event_id": name, "fate": fate, "reason": None, "coin": coin, "kind": kind,
                           "agrees": None if kind == ring.KIND else True, "msg_id": 1})
    trade = {"k": "ZEC", "coin": "ZEC", "side": "Long", "opened_ms": T + 30 * MIN, "closed_ms": T + 3 * H, "net": "1.00",
             "r": "1.00", "reviews": [], "review": "not reviewed"}

    def update():
        said = R.update(tmp_path, folder, [trade], complete_from_ms=None, now_ms=jan)
        return said, R.load(folder, "2026-12")
    line(T, "a" * 16, sd.SENT), line(T + 20 * MIN, "a" * 16, sd.OPENED, "NEAR"), line(T + H, "b" * 16, sd.SENT)
    assert update() == ({"marked": 0, "written": 0}, None)      # no alert ever sent
    line(T - 5 * H, "c" * 16, sd.SENT, "SOL", "reclaim")
    said, got = update()
    assert said == {"marked": 0, "written": 1} and got["first_alert_ms"] == T - 5 * H
    assert got["alerts"] == {"sent": 1, "opened": None, "traded": {"n": 0, "of": 1, "pct": "0.0"}}
    assert got["from_alerts"]["trades"] == 0 and got["others"]["trades"] == 1 and set(got["by_event"]) == {"reclaim"}
    assert got["trending"] == {"sent": 2, "opened": {"n": 1, "of": 2, "pct": "50.0"}}
    assert sd.learned(folder) == {"traded": {}, "net_usd": {}, "opened": {}}
    from scripts import daily_digest
    assert daily_digest.spotting_report_lines(got)["trending"] == "trending: 2 messages sent, 50 % opened within 1h (of 2)"


def test_the_unit_gives_the_counters_their_240_seconds_beside_the_two_passes():
    import re
    unit = (Path(__file__).resolve().parents[1] / "deploy" / "openinterests-spotting-counters.service").read_text()
    limit = int(re.search(r"^TimeoutStartSec=(\d+)$", unit, re.M).group(1))
    assert 240 + 2 * spotting_counters.RINGS_S <= limit < 300


def test_testnet_sends_nothing(tmp_path):
    m = Mainnet(tmp_path, net="testnet")
    store.write_ring(tmp_path, _ring())
    assert m.run() == 0 and m.tg.calls == [] and m.fates() == []


def test_mainnet_without_its_bot_says_a_message_waits(tmp_path, capsys):
    m = Mainnet(tmp_path)
    assert m.run(**{sd.TOKEN_ENV: None}) == 0
    store.write_ring(tmp_path, _ring())
    assert m.run(**{sd.TOKEN_ENV: None}) == 1 and m.fates() == []
    said = capsys.readouterr().err
    assert "the scan's message for Telegram not sent, ZEC at 17 Dec 11:00 UTC: " in said and "counters" not in said


def test_an_account_s_failure_is_said_with_the_message_s_name(tmp_path, monkeypatch, capsys):
    m = Mainnet(tmp_path)
    store.write_ring(tmp_path, _ring())
    monkeypatch.setattr(ring, "current", lambda *a: 1 / 0)
    assert m.run() == 1 and "not sent, ZEC at 17 Dec 11:00 UTC: ZeroDivisionError" in capsys.readouterr().err


# -- the link opened ---------------------------------------------------------------------------------------------------------------

def test_the_message_s_link_and_an_also_s_are_recorded_with_their_market_once_each(tmp_path, monkeypatch):
    from openinterests.app import web_decide as W
    folder = af.account_root(tmp_path, ADDR)
    m = _ring(coin="BTC")
    store.write_ring(tmp_path, m)

    class Service:
        _momentum = str(tmp_path)

    def desk():
        d = object.__new__(W.Desk)
        d.service, d.clock = Service(), lambda: AT / 1000
        d._account = lambda: ADDR
        return d

    def opened(coin):
        with W.spot_link(m["id"]):
            desk().spot_opened(coin)
        return [(x["coin"], x["kind"], x["t_ms"]) for x in store.log_lines(folder) if x["fate"] == sd.OPENED]
    assert opened("BTC") == []                          # never sent to this account
    store.log(folder, sd._line(AT, m, sd.SENT, msg_id=1))
    assert opened("BTC") == [("BTC", "trending", AT)] and opened("BTC") == [("BTC", "trending", AT)]
    assert opened("NEAR") == [("BTC", "trending", AT), ("NEAR", "trending", AT)]
    assert len(opened("DOGE")) == 2                     # a market the message does not name
