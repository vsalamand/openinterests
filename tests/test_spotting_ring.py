"""THE STRONGEST HOURS SAID ON TELEGRAM (framing 109-spotting, lot 2): the rule and its text against the replay Vincent's
drawings come from, 1 to 22 December 2026 (`tests/fixtures/spotting/ring-replay.json.gz`: the hours of its 70 crypto markets,
its bars, its 92 closes, and its 83 messages once a market needs a price at 2 or a level, each text written from the
reference's own figures); what a scan writes; who receives it, once, in time."""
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


def _said(m: dict) -> dict:
    """The message `m` of the replay, built by the module from the figures of its markets at its close."""
    markets, see = {}, m["close"] + ring.SEEN_MS
    for coin, x in m["markets"].items():
        hour = dict(x["hour"], level=_level(x["hour"]["level"], x["hour"]))
        markets[coin] = {"class": tr.CRYPTO, "now": x["now"], "oi_now": x["oi_now"], "rsi": x["rsi"], "hours": [hour]}
        #: THE STRENGTH ITSELF FOUND AGAIN, AND THE RIGHT TO RING
        close, s, may = ring.told(markets[coin], hour, see)
        assert close == m["close"] and s == pytest.approx(x["s"], abs=1e-5) and may
    kept = ring.roll({}, markets, m["close"], see)
    kept["bars"][tr.CRYPTO] = {"day_ms": (m["close"] - 1) // DAY * DAY, "strength": m["bar"]}
    return ring.message(kept, tr.CRYPTO, markets, see, written_ms=see)


def test_the_83_messages_are_written_as_the_drawing_writes_them():
    for m in REPLAY["messages"]:
        got = _said(m)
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


# -- the rule's edges -------------------------------------------------------------------------------------------------------------

T0 = ms("2026-12-10 10:00")


def test_a_market_rings_again_only_after_four_hours_without_an_hour_at_the_bar():
    hours = [[T0 + n * H, 9.0, True] for n in (0, 4, 8, 13)]
    assert list(ring.rings({"SOL": hours}, 9.0, 0, T0 + DAY, only_told=True)) == [T0, T0 + 13 * H]
    #: AN HOUR WHOSE PRICE DID NOT MOVE NEITHER RINGS NOR HOLDS THE NEXT
    hours = [[T0, 9.0, False], [T0 + H, 9.0, True]]
    assert list(ring.rings({"SOL": hours}, 9.0, 0, T0 + DAY, only_told=True)) == [T0 + H]


def test_btc_leads_whatever_its_strength_and_a_company_is_named_once():
    got = ring.rings({"SOL": [[T0, 12.0, True]], "BTC": [[T0, 9.0, True]], "ETH": [[T0, 11.0, True]]}, 9.0, 0, T0,
                     only_told=True)
    assert [c for _, c in got[T0]] == ["BTC", "SOL", "ETH"]
    got = ring.rings({"xyz:SKHX": [[T0, 9.0, True]], "xyz:SKHY": [[T0, 11.0, True]]}, 9.0, 0, T0, only_told=True)
    assert [c for _, c in got[T0]] == ["xyz:SKHX"]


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
    assert line["rings"] == {"Crypto": {"bar": 6.0, "coins": ["BTC"]}}
    #: TRADFI RINGS NOWHERE IN THIS LOT, ITS HOURS KEPT FOR ITS OWN
    assert kept["markets"]["xyz:NVDA"]["hours"] and "TradFi" not in kept["bars"]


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


class Mainnet:
    """The job as systemd runs it, every account and its log on disk, Telegram and Hyperliquid answered here."""

    def __init__(self, root, *fail, profile=None, net="mainnet", **info):
        self.root, self.net, self.now, self.tg = root, net, AT, Telegram(*fail)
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


def test_a_long_wait_asked_by_telegram_ends_the_pass_never_the_run(tmp_path):
    m = Mainnet(tmp_path, sd.Refused(429, "Too Many Requests", retry_after=600))
    store.write_ring(tmp_path, _ring())
    m.run()
    assert m.now - AT < spotting_counters.RINGS_S * 1000 and m.fates()[-1] == (sd.DROPPED, sd.TELEGRAM)


def test_testnet_sends_nothing(tmp_path):
    m = Mainnet(tmp_path, net="testnet")
    store.write_ring(tmp_path, _ring())
    assert m.run() == 0 and m.tg.calls == [] and m.fates() == []


def test_mainnet_without_its_bot_says_a_message_waits(tmp_path, capsys):
    m = Mainnet(tmp_path)
    assert m.run(**{sd.TOKEN_ENV: None}) == 0
    store.write_ring(tmp_path, _ring())
    assert m.run(**{sd.TOKEN_ENV: None}) == 1 and "missing" in capsys.readouterr().err and m.fates() == []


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
