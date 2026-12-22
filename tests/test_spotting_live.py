"""THE LIVE SET AND THE CHECKED ACCOUNTS (epic-spotting-notifications, story 7.6; technical design AD-1, AD-7, AD-21;
contract `live_events`, `checked_accounts`): the run writes `live.json` at each close, ids only, each checked market's
latest event alive; a funding flip judged on 48 hours of kept funding; `live` reads that file alone, kept in memory, says
nothing once a run is missed and drops an entry at its close plus 24 hours; `checked` is the operator alone, and the run
chooses its watchlists through it."""
from __future__ import annotations

import json
import os
from decimal import Decimal as D
from pathlib import Path

from openinterests.spotting import detect as dt
from openinterests.spotting import limits as lm
from openinterests.spotting import live as lv
from openinterests.spotting import run as sr
from openinterests.spotting import store
from tests import test_spotting_run as tr

H, DAY, MIN = dt.H, dt.DAY, 60_000
CLOSE, OP, OTHER, BASE = tr.CLOSE, tr.OP, tr.OTHER, tr.BASE


def _flat(close=D(100)):
    return [{"t": t, "o": D(100), "h": max(close, D(101)), "l": D(99), "c": close, "v": D(1)}
            for t in range(tr.MONDAY - 30 * H, CLOSE, H)]


def _with_close(at_ms, close):
    """Flat candles but one: the candle closing at `at_ms` closes at `close`."""
    return [dict(k, c=close, h=max(close, k["h"])) if k["t"] == at_ms - H else k for k in _flat()]


def _paid(rate_of):
    """Paid funding for each hour of the 60 before the close, `rate_of(hour_ms)`."""
    return {"paid": {h: rate_of(h) for h in range(CLOSE - 60 * H, CLOSE + 1, H)}, "in_force": {}}


def _reclaim(coin, close_ms, name="PDH", price="110"):
    return {"id": dt.event_id(coin, dt.RECLAIM, [name], close_ms), "coin": coin, "kind": dt.RECLAIM,
            "levels": [{"name": name, "price": price}], "close_ms": close_ms, "close": "100", "extreme": "112",
            "move": "down", "mean_rate": None, "bridged_hour_ms": None}


def _flip(coin, close_ms, mean="0.00002"):
    return {"id": dt.event_id(coin, dt.FUNDING_FLIP, [], close_ms), "coin": coin, "kind": dt.FUNDING_FLIP,
            "levels": [], "close_ms": close_ms, "close": "100", "extreme": None, "move": None, "mean_rate": mean,
            "bridged_hour_ms": None}


# -- the live set, written by the run ----------------------------------------------------------------------------------

def test_a_run_writes_each_watched_market_s_latest_live_event_ids_only(tmp_path):
    """AD-21 live set: SOL swept at this close; HYPE swept 6 hours ago then its funding flipped 2 hours ago, both alive
    (the latest only, SP-REQ-71); ETH swept 3 hours ago and closed back above its level since (ended); BTC nothing."""
    store.write_events(tmp_path, [_reclaim("HYPE", CLOSE - 6 * H), _flip("HYPE", CLOSE - 2 * H),
                                  _reclaim("ETH", CLOSE - 3 * H)])
    candles = {"SOL": tr._bars(), "ETH": _with_close(CLOSE - H, D(111)), "HYPE": _flat(), "BTC": _flat()}
    seen = {}

    def funding(coin, a, b):
        seen[coin] = (a, b)
        return _paid(lambda h: D("0.00002"))
    x, _, _ = tr._inputs(tmp_path, watch={OP: ["SOL", "ETH", "HYPE", "BTC"]}, candles=lambda c: candles[c],
                         funding=funding)
    sr.run(tmp_path, x, net="mainnet", base=BASE)
    doc = json.loads((tmp_path / "spotting" / "live.json").read_text())
    [sol] = store.events_at(tmp_path, CLOSE)
    assert doc == {"close_ms": CLOSE, "judged": ["BTC", "ETH", "HYPE", "SOL"], "coins": {
        "SOL": {"id": sol["id"], "kind": dt.RECLAIM, "close_ms": CLOSE},
        "HYPE": {"id": _flip("HYPE", CLOSE - 2 * H)["id"], "kind": dt.FUNDING_FLIP, "close_ms": CLOSE - 2 * H}}}
    #: AD-21 FUNDING WINDOW: each market's funding read reaches 48 hours before the close at least
    assert all(a <= CLOSE - 48 * H and b == CLOSE for a, b in seen.values())
    #: A RERUN OF THE CLOSE, NO CANDLE READ AGAIN: the same live set
    x2, _, _ = tr._inputs(tmp_path, at=CLOSE + 7 * MIN, watch={OP: ["SOL", "ETH", "HYPE", "BTC"]},
                          candles=lambda c: candles[c], funding=funding)
    sr.run(tmp_path, x2, net="mainnet", base=BASE)
    assert json.loads((tmp_path / "spotting" / "live.json").read_text()) == doc


def test_the_live_file_says_the_markets_judged_at_its_close_and_never_one_not_read(tmp_path):
    """Agent watchlist, AW-REQ-11: HYPE's candles unread, ETH's daily ones, BTC's close candle, SUI's funding (no flip
    judged): none said judged, though none has a live entry; SOL is. A rerun reads the missing ones and keeps SOL's."""
    watch = {OP: ["SOL", "HYPE", "ETH", "BTC", "SUI"]}

    def candles(coin):
        if coin == "HYPE":
            raise sr.Unread("no room")
        return [k for k in _flat() if k["t"] != CLOSE - H] if coin == "BTC" else _flat()
    paid = _paid(lambda h: D("0.00002"))
    x, _, _ = tr._inputs(tmp_path, watch=watch, candles=candles,
                         funding=lambda c, a, b: {"paid": {}, "in_force": {}} if c == "SUI" else paid)
    real = x.daily
    x.daily = lambda c: [] if c == "ETH" else real(c)
    line = sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert sorted(line["unread"]) == ["BTC", "ETH", "HYPE"]
    assert lv.known(tmp_path, CLOSE + 5 * MIN) == (set(), {"SOL"})
    x, _, _ = tr._inputs(tmp_path, at=CLOSE + 7 * MIN, watch=watch, candles=lambda c: _flat(), funding=lambda *a: paid)
    sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert lv.known(tmp_path, CLOSE + 8 * MIN) == (set(), {"SOL", "HYPE", "ETH", "BTC"})


def test_a_rerun_after_a_run_stopped_before_its_live_file_says_no_market_judged(tmp_path, monkeypatch):
    """The state saved, the live file not: the rerun reads nothing again, so the event of that close is in no live entry;
    the market is not said judged."""
    x, _, _ = tr._inputs(tmp_path, watch={OP: ["SOL"]})
    with monkeypatch.context() as m:
        m.setattr(lv, "write", lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
        try:
            sr.run(tmp_path, x, net="mainnet", base=BASE)
        except OSError:
            pass
    assert store.events_at(tmp_path, CLOSE) and lv.known(tmp_path, CLOSE + 5 * MIN) is None
    x, _, _ = tr._inputs(tmp_path, at=CLOSE + 7 * MIN, watch={OP: ["SOL"]})
    sr.run(tmp_path, x, net="mainnet", base=BASE)
    assert lv.known(tmp_path, CLOSE + 8 * MIN) == (set(), set())


def test_a_funding_flip_is_judged_on_48_hours_of_kept_funding_means():
    """AD-21 funding window: a flip 20 hours old stays alive while its later 24-hour means keep its sign, and ends once
    a later mean turns to the other side — each mean read from the 24 hours before it."""
    flip = _flip("BTC", CLOSE - 20 * H)
    held = _paid(lambda h: D("0.00002"))
    assert lv.latest([flip], _flat(), held, CLOSE)["id"] == flip["id"]
    turned = _paid(lambda h: D("0.00002") if h <= CLOSE - 4 * H else D("-0.0002"))
    assert dt.funding_mean(turned, CLOSE)[0] < 0
    assert lv.latest([flip], _flat(), turned, CLOSE) is None


# -- the reader --------------------------------------------------------------------------------------------------------

def _live(root, close_ms, coins):
    store.replace(root, lv.FILE, {"close_ms": close_ms, "coins": coins})


def test_a_missed_run_shows_no_event(tmp_path):
    """AD-21 missed run: the file's close older than the last close but one gives nothing."""
    _live(tmp_path, CLOSE, {"SOL": {"id": "a", "kind": dt.RECLAIM, "close_ms": CLOSE}})
    assert set(lv.live(tmp_path, CLOSE + 3 * MIN)) == {"SOL"}
    #: 16:03, THE 16:00 RUN NOT YET WRITTEN: the 15:00 file still reads
    assert set(lv.live(tmp_path, CLOSE + H + 3 * MIN)) == {"SOL"}
    #: 17:03, THE 16:00 RUN MISSED: nothing
    assert lv.live(tmp_path, CLOSE + 2 * H + 3 * MIN) == {}


def test_an_entry_is_dropped_at_its_close_plus_24_hours(tmp_path):
    """AD-21 life's end."""
    _live(tmp_path, CLOSE, {"ETH": {"id": "e", "kind": dt.RECLAIM, "close_ms": CLOSE - DAY + H},
                            "SOL": {"id": "s", "kind": dt.RECLAIM, "close_ms": CLOSE}})
    assert set(lv.live(tmp_path, CLOSE + H - 1)) == {"ETH", "SOL"}
    assert set(lv.live(tmp_path, CLOSE + H)) == {"SOL"}
    #: NO FILE: no live event (a release before 7.6, a run never made)
    assert lv.live(tmp_path / "none", CLOSE) == {}


def test_the_reader_reads_live_json_alone_kept_while_its_mtime_and_size_hold(tmp_path, monkeypatch):
    """AD-21 one file read."""
    _live(tmp_path, CLOSE, {"SOL": {"id": "a", "kind": dt.RECLAIM, "close_ms": CLOSE}})
    opened = []
    real = Path.read_bytes

    def read_bytes(self):
        opened.append(self.name)
        return real(self)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: (_ for _ in ()).throw(AssertionError(self)))
    for _ in range(3):
        assert set(lv.live(tmp_path, CLOSE + MIN)) == {"SOL"}
    assert opened == ["live.json"]
    #: REPLACED BY THE NEXT RUN: read again
    monkeypatch.undo()
    _live(tmp_path, CLOSE + H, {"HYPE": {"id": "b", "kind": dt.FUNDING_FLIP, "close_ms": CLOSE + H}})
    path = tmp_path / "spotting" / lv.FILE
    os.utime(path, ns=(path.stat().st_mtime_ns + 1_000_000, path.stat().st_mtime_ns + 1_000_000))
    assert set(lv.live(tmp_path, CLOSE + H + MIN)) == {"HYPE"}


# -- the checked accounts ----------------------------------------------------------------------------------------------

def test_checked_is_the_operator_alone(tmp_path):
    """SP-REQ-75 (AD-1) operator checked: true for the account spotting follows, false for any other or none."""
    lm.note_followed(tmp_path, OP.upper().replace("0X", "0x"))
    assert lv.checked(tmp_path, OP) and lv.checked(tmp_path, OP.upper().replace("0X", "0x"))
    assert not lv.checked(tmp_path, OTHER) and not lv.checked(tmp_path, None)
    assert not lv.checked(tmp_path / "none", OP)


def test_the_run_chooses_the_watchlists_it_reads_through_checked(tmp_path, monkeypatch):
    """AD-1 one choice of watchlists: the operator's alone today; every account `checked` names once S4 changes it."""
    x, _, _ = tr._inputs(tmp_path, watch={OP: ["SOL"], OTHER: ["ETH"]})
    assert sr.run(tmp_path, x, net="testnet", base=BASE)["coins"] == ["SOL"]
    assert lm.followed(tmp_path) == OP
    monkeypatch.setattr(lv, "checked", lambda root, address: address in (OP, OTHER))
    x2, _, _ = tr._inputs(tmp_path, at=CLOSE + H + 5 * MIN, watch={OP: ["SOL"], OTHER: ["ETH"]})
    assert sr.run(tmp_path, x2, net="testnet", base=BASE)["coins"] == ["ETH", "SOL"]
