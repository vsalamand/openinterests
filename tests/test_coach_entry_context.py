"""EACH POSITION'S ENTRY CONTEXT (epic entry context, lot 1): the review's own map at the last closed hour before the first
fill, with who held each side in that hour; nothing later enters it; written once; a night missed caught up; what is
not there said « not read »; the rest of the night untouched by its failure."""
from __future__ import annotations

import gzip
import json
import time
from decimal import Decimal as D

import pytest

from openinterests.account import history as AH
from openinterests.coach import entry_context as ec, night
from openinterests.market import capture, candles as cd, daily_cache, hl_flow, kept_candles, markets_facts
from openinterests.preorder import map as pm, outside
from tests.test_preorder_map import CLOSE, walk

NET = "testnet"
A, B = "0x" + "a" * 40, "0x" + "b" * 40
H, H4, DAY = pm.H, pm.H4, pm.DAY
STEP = {"5m": 300_000, "15m": 900_000, "1h": H, "4h": H4, "1d": DAY}
#: FILLED 7 MINUTES AFTER THE CLOSE (Monday 10:07 UTC), READ BY THE NIGHT AT 00:20
OPENED, NIGHT = CLOSE + 7 * 60_000, CLOSE + 14 * H + 20 * 60_000


@pytest.fixture(autouse=True)
def _no_outside(monkeypatch):
    monkeypatch.setenv("OI_NETWORK", NET)
    monkeypatch.setattr(outside, "_get", lambda url, timeout=0: [] if "binance" in url else {"result": {"data": []}})


class Venue:
    """`candleSnapshot` over a series that goes on past the close, `after` moving everything later than it; as Hyperliquid,
    the candle still open at `endTime` is served too."""

    def __init__(self, after: str = "0", fails=()):
        self.after, self.fails, self.calls, self.unread = D(after), set(fails), [], []

    def series(self, iv):
        step = STEP[iv]
        end = NIGHT // step * step
        out = walk({"5m": 4600, "15m": 1600, "1h": 1000, "4h": 400, "1d": 900}[iv], step, end, seed=step // 1000)
        return [k if k["t"] + step <= CLOSE else {**k, **{f: k[f] + self.after for f in "ohlc"}} for k in out]

    def __call__(self, body):
        req = body["req"]
        self.calls.append((req["coin"], req["interval"], night.cost(body)))
        if req["interval"] in self.fails:
            raise OSError("not answered")
        step = STEP[req["interval"]]
        return [{"t": k["t"], "T": k["t"] + step - 1, "s": req["coin"], "i": req["interval"], **{f: str(k[f]) for f in "ohlcv"}}
                for k in self.series(req["interval"]) if req["startTime"] <= k["t"] <= req["endTime"]]


def _fills(coin="BTC", at=OPENED, tid=1, closed=None):
    """An opening as Hyperliquid tells it, in two fills, ordered anywhere; closed at `closed`."""
    row = {"coin": coin, "px": "100", "fee": "0", "closedPnl": "0"}
    out = [dict(row, side="B", sz="1", startPosition="0", dir="Open Long", time=at, tid=tid),
           dict(row, side="B", sz="1", startPosition="1", dir="Open Long", time=at + 60_000, tid=tid + 1)]
    return out + ([dict(row, side="A", sz="2", startPosition="2", dir="Close Long", time=closed, tid=tid + 2)] if closed else [])


def _account(root, address, fills):
    folder = root / NET / "accounts" / address
    folder.mkdir(parents=True, exist_ok=True)
    (folder / AH.FILLS_FILE).write_text(json.dumps({"rows": fills, "read_at_ms": 0}))
    return folder


def _kept(folder, coin="BTC", at=OPENED):
    return json.loads((folder / ec.DIR / f"{coin}@{at}.json").read_text())


def _run(root, venue, *addresses, now_ms=NIGHT):
    return ec.run(root, NET, addresses or (A,), now_ms=now_ms, read=venue)


def _line(t, long_usd, as_of, mark_ms=None):
    row = [long_usd, 100 - long_usd, 10, 10, 9, 9]
    return json.dumps({"t_ms": t, "markets": {"BTC": {"as_of_ms": as_of, **({} if mark_ms is None else {"mark_ms": mark_ms}), "share": 0.98, "groups": {
        "top": row, "whales": row, "retail": [1, 1, 1, 1, 1, 1], "known": 0.9}}}}, separators=(",", ":")) + "\n"


def _hours(root, *lines, t=CLOSE - H):
    path = root / "oi-levels" / "hours" / (time.strftime("%Y-%m-%d", time.gmtime(t / 1000)) + ".jsonl.gz")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress("".join(lines).encode()))


def _world(root, venue, later: str):
    """Every file the map reads, each going on past the close with `later` for its value there."""
    for iv in ("1h", "4h"):
        kept_candles._save(root, "BTC", iv, venue.series(iv), NIGHT)
    end = NIGHT // DAY
    daily_cache._save(root, "BTC", from_day=end - 900, to_day=end, full_day=end, rows=venue.series("1d"))
    #: EVERY HALF HOUR, TWO MINUTES BEFORE IT, 26 h before the close to 14 h after; and one a minute after the close, nearer
    for t in sorted([CLOSE + 60_000, *(CLOSE - i * H // 2 - 120_000 for i in range(26 * 2, -28, -1))]):
        mark = "100" if t <= CLOSE else later
        capture.append(root, {"t_ms": t, "ctx": {"BTC": ["1000" if t <= CLOSE else later, mark, "100", "0.00001"] + ["1"] * 8}})
    last, n = NIGHT // H * H, hl_flow.KEEP
    of = lambda t, x: x if t < CLOSE else int(later)                                                      # noqa: E731
    hours = [last - (n - i) * H for i in range(n)]
    path = root / hl_flow.FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"t_ms": last - H, "hours": {"BTC": {
        "t_ms": last - H, "buy": [of(t, 5) for t in hours], "sell": [of(t, 3) for t in hours], "gaps": []}}}))
    (root / markets_facts.FILE).write_text(json.dumps({"markets": {"BTC": {"cvd_perps_pct": {"1h": later}}}, "at": {"BTC": last}}))
    (root / markets_facts.HOURS_FILE).write_text(json.dumps({"hours": {"BTC": {
        "t_ms": last, "delta": [str(of(last - (100 - i) * H, 7)) for i in range(100)]}}}))
    ratio = [[CLOSE - i * H, "1.2" if i >= 1 else later] for i in range(700, -14, -1)]
    outside._save(root / outside.DIR / "ratio-BTCUSDT.json", {"hours": ratio, "read_ms": last})


def test_nothing_later_than_the_hour_enters_the_map(tmp_path):
    """The same world to the close, two different ones after it: the same map, its series read."""
    got = []
    for name, later in (("one", "40"), ("two", "9000")):
        root, venue = tmp_path / name, Venue(after=later)
        root.mkdir()
        _world(root, venue, later)
        folder = _account(root, A, _fills())
        assert _run(root, venue)["failed"] == []
        got.append(_kept(folder)["map"])
    assert got[0] == got[1]
    m = got[0]
    states = {k: v["state"] for k, v in m["inputs"].items()}
    assert m["close_ms"] == CLOSE and {k for k, v in states.items() if v == pm.READ} >= {
        "Candles", "4h candles", "Daily candles", "Profile", "HL flow", "Flow hours", "Open interest", "Accounts ratio"}, states
    assert m["hl_flow"]["24h"] == {"buy": 120, "sell": 72, "gaps": 0} and m["ratio"]["last"] == "1.2"
    #: THE FACTS PASS KEEPS ITS LAST HOUR ONLY: said, never that later hour's figure
    assert m["flow"] is None and "last hour only" in m["inputs"]["Flows"]["why"]


def test_the_map_is_the_one_the_review_built_at_that_hour(tmp_path):
    """The decisions service's worker a minute after the close, on what was there then, against the night 14 hours later."""
    from openinterests.preorder import worker as wk
    venue = Venue()
    _world(tmp_path / "late", venue, "40")
    mine = ec.map_at(ec.Past(tmp_path / "late", now_ms=NIGHT, post=venue), "BTC", CLOSE)
    _world(tmp_path / "live", venue, "40")
    for iv in ("1h", "4h"):                             # the same first candle: Wilder's averages start there
        rows = [k for k in kept_candles.stored(tmp_path / "late", "BTC", iv) if k["t"] + STEP[iv] <= CLOSE]
        kept_candles._save(tmp_path / "live", "BTC", iv, rows, CLOSE)
    from tests.test_preorder_worker import Clock
    clock = Clock(CLOSE + 60_000)
    reads = wk.Reads(tmp_path / "live", clock=clock, sleep=clock.sleep, post=venue, not_after=True)
    w = wk.Worker(tmp_path / "live", reads=reads, clock=clock, sleep=clock.sleep)
    live = pm.build("BTC", CLOSE, w.series("BTC", CLOSE))
    #: BUT WHAT ONLY THE PRESENT HOLDS (the facts pass's last hour) and the flows' file, live an hour ahead in this world
    apart = ("inputs", "flow", "flow_hours", "hl_flow", "built_ms")
    assert {k: v for k, v in mine.items() if k not in apart} == {k: v for k, v in live.items() if k not in apart}


def test_a_position_opened_on_hyperliquid_only_is_kept_once_open_or_closed(tmp_path):
    folder = _account(tmp_path, A, _fills() + _fills("ETH", OPENED + H, 5, closed=OPENED + 2 * H))
    said = _run(tmp_path, Venue())
    assert (said["kept"], said["left"], said["failed"]) == (2, 0, [])
    doc = _kept(folder)
    assert (doc["side"], doc["close_ms"], doc["complete"], doc["recomputed"]) == ("Long", CLOSE, True, False)
    assert _kept(folder, "ETH", OPENED + H)["close_ms"] == CLOSE + H
    #: ONCE: the next night reads nothing and writes nothing
    before = {p: p.read_bytes() for p in (folder / ec.DIR).iterdir()}
    again = Venue()
    assert _run(tmp_path, again, now_ms=NIGHT + DAY)["kept"] == 0 and again.calls == []
    assert {p: p.read_bytes() for p in (folder / ec.DIR).iterdir()} == before


def test_a_position_whose_opening_is_not_in_the_fills_is_left_out(tmp_path):
    folder = _account(tmp_path, A, _fills()[1:])
    assert _run(tmp_path, Venue())["kept"] == 0 and not (folder / ec.DIR).exists()


def test_a_missed_night_is_caught_up_and_an_old_trade_is_marked_recomputed(tmp_path):
    old = CLOSE - 20 * DAY + 60_000
    folder = _account(tmp_path, A, _fills() + _fills("ETH", old, 5, closed=old + H))
    assert _run(tmp_path, Venue(), now_ms=NIGHT + 2 * DAY)["kept"] == 2
    assert _kept(folder)["recomputed"] is False
    doc = _kept(folder, "ETH", old)
    assert doc["recomputed"] is True and doc["complete"] is True and doc["map"]["state"]["1d"]["name"]
    #: ITS FINE CANDLES NO LONGER SERVED BACK TO ITS WEEK'S OPEN: never a profile cut short
    assert doc["map"]["inputs"]["Profile"]["state"] == doc["map"]["inputs"]["Open interest"]["state"] == pm.NOT_READ
    assert "no longer served" in doc["map"]["inputs"]["Profile"]["why"]


def test_a_read_that_fails_is_not_read_then_tried_again_until_whole(tmp_path):
    folder = _account(tmp_path, A, _fills())
    _run(tmp_path, Venue(fails=("4h",)))
    doc = _kept(folder)
    assert doc["complete"] is False and doc["map"]["inputs"]["4h candles"]["state"] == pm.NOT_READ
    assert doc["map"]["atr"]["4h"] is None and doc["map"]["funding_in_force"] is None
    _run(tmp_path, Venue(), now_ms=NIGHT + DAY)
    doc = _kept(folder)
    assert (doc["complete"], doc["tries"], doc["map"]["inputs"]["4h candles"]["state"]) == (True, 2, pm.READ)


def test_who_held_each_side_is_the_hour_s_own_line_or_not_read(tmp_path):
    folder = _account(tmp_path, A, _fills())
    _hours(tmp_path, _line(CLOSE - 2 * H, 10, CLOSE - H + 5_000), _line(CLOSE - H, 70, CLOSE + 5_000, CLOSE + 5_000),
           _line(CLOSE, 90, CLOSE + H + 5_000))
    _run(tmp_path, Venue())
    got = _kept(folder)["positioning"]
    assert (got["state"], got["t_ms"], got["held"]["top"]["pct"], got["held"]["whales"]["pct"]) == ("read", CLOSE - H, 70, 70)
    assert got["held"]["retail"] is None                # too few accounts: no figure
    #: READ AFTER THE FIRST FILL, OR THE HOUR NOT RECORDED: None, never the neighbouring hour's
    late = ec.positioning(tmp_path, "BTC", CLOSE, CLOSE + 1_000)
    assert (late["held"], late["why"]) == (None, "may hold a read later than the first fill")
    for close in (CLOSE + 2 * H, CLOSE + 5 * DAY):
        got = ec.positioning(tmp_path, "BTC", close, close + 60_000)
        assert (got["state"], got["held"], got["why"]) == (pm.NOT_READ, None, "not recorded for that hour")


def test_two_accounts_each_its_own_records_one_map_for_the_same_hour(tmp_path):
    a, b = _account(tmp_path, A, _fills()), _account(tmp_path, B, _fills(at=OPENED + 5_000, tid=9))
    one = Venue()
    said = _run(tmp_path, one, A, B)
    assert said["kept"] == 2 and _kept(a)["map"] == _kept(b, at=OPENED + 5_000)["map"]
    assert len(list((a / ec.DIR).iterdir())) == len(list((b / ec.DIR).iterdir())) == 1
    assert len(one.calls) == len(set(one.calls))        # nothing read twice
    text = "".join(p.read_text() for f in (a, b) for p in (f / ec.DIR).iterdir())
    assert "0x" not in text


def test_the_night_s_budget_newest_first_the_rest_the_next_nights(tmp_path):
    folder = _account(tmp_path, A, [x for i in range(12) for x in _fills(f"C{i}", OPENED - i * H, 10 * i + 1)])
    venue = Venue()
    said = _run(tmp_path, venue)
    one = max(sum(w for c, _iv, w in venue.calls if c == coin) for coin in {c for c, *_ in venue.calls} - {"BTC"})
    assert 0 < said["kept"] < 12 and said["left"] == 12 - said["kept"]
    assert said["weight"] < ec.SPEND + one + 60 and (folder / ec.DIR / f"C0@{OPENED}.json").exists()
    for i in range(1, 5):
        said = _run(tmp_path, Venue(), now_ms=NIGHT + i * H)
    assert said["left"] == 0 and len(list((folder / ec.DIR).iterdir())) == 12


def _night(root, read, tmp_path):
    from tests.test_coach_night import _pass, _readers
    (tmp_path / "person.json").write_text(json.dumps({"person": "vincent", "accounts": [A, B]}))
    return night.run(root, NET, now_ms=NIGHT, read=read, person_path=tmp_path / "person.json", insights_run=_pass,
                     readers_of=_readers, log=None)


def test_a_refused_read_leaves_the_rest_of_the_night_as_it_was(tmp_path):
    root = tmp_path / "root"
    _account(root, A, _fills())
    _account(root, B, [])

    def refused(body):
        refused.unread.append("candleSnapshot")
        raise night.Incomplete("no room")
    refused.unread = []
    got = _night(root, refused, tmp_path)
    assert night.failures(got) == [] and "incomplete" not in got and got["entry_context"]["left"] == 1
    assert got["accounts"][A]["insights"] == "complete" and "files" in got["persons"]["vincent"]


def test_a_position_that_raises_is_said_tried_three_nights_then_left_and_never_fails_the_night(tmp_path, monkeypatch):
    root = tmp_path / "root"
    _account(root, A, _fills())
    _account(root, B, [])
    monkeypatch.setattr(ec, "map_at", lambda *a: 1 / 0)
    for left in (1, 1, 0):
        got = _night(root, Venue(), tmp_path)
        assert night.failures(got) == [] and got["accounts"][A]["insights"] == "complete"
        assert "ZeroDivisionError" in got["entry_context"]["failed"][0] and got["entry_context"]["left"] == left
    assert _night(root, Venue(), tmp_path)["entry_context"]["failed"] == []


def test_a_failed_outside_read_is_asked_again_each_night_and_the_shared_file_never_written(tmp_path, monkeypatch):
    """The live review failed at that very close too (`tried_ms`): the night asks all the same, on a copy of its own."""
    folder = _account(tmp_path, A, _fills())
    shared = tmp_path / outside.DIR / "ratio-BTCUSDT.json"
    outside._save(shared, {"hours": [[CLOSE - i * H, "1.2"] for i in range(700, 5, -1)], "tried_ms": CLOSE, "read_ms": CLOSE - 5 * H})
    before, asked = shared.read_bytes(), []

    def down(url, timeout=0):
        asked.append(url)
        raise OSError("down")
    monkeypatch.setattr(outside, "_get", down)
    for i in range(2):
        n = len(asked)
        _run(tmp_path, Venue(), now_ms=NIGHT + i * DAY)
        assert any("binance" in u for u in asked[n:]) and any("deribit" in u for u in asked[n:])
        assert _kept(folder)["complete"] is False
    assert shared.read_bytes() == before and [p.name for p in shared.parent.iterdir()] == [shared.name]


def test_a_rank_over_less_than_a_week_of_hours_is_not_read(tmp_path):
    for name in ("ratio-BTCUSDT", "dvol-BTC"):
        outside._save(tmp_path / outside.DIR / f"{name}.json", {"hours": [[CLOSE - i * H, "1.2"] for i in range(167, 0, -1)]})
    folder = _account(tmp_path, A, _fills())
    _run(tmp_path, Venue(), now_ms=NIGHT + 8 * DAY)
    m = _kept(folder)["map"]
    assert m["ratio"] is None and m["dvol"] is None
    assert m["inputs"]["Accounts ratio"]["state"] == m["inputs"]["DVOL"]["state"] == pm.NOT_READ


def test_a_line_that_may_hold_a_read_later_than_the_first_fill_is_not_read(tmp_path):
    """A late collector dates its positions back (`as_of_ms`): the publication's instant is what bounds them, kept in the
    hour's line; a line without it is bounded by the latest pull that keeps an hour."""
    from scripts.machine import oi_levels_pull as pull
    assert ec.HOUR_LATE_MS == pull.HOUR_LATE_MS
    groups = {g: [70, 30, 10, 10, 9, 9] for g in ("top", "whales", "retail")}
    doc = {"coin": "BTC", "as_of_ms": CLOSE - 60_000, "mark_ms": CLOSE + 5_000, "mark": 100,
           "groups": {**groups, "known": 0.9}, "coverage": {"oi_usd": 1, "share": 0.98}}
    pull.keep_hour(tmp_path / "oi-levels", {"BTC": doc}, CLOSE + 5_000, CLOSE + 90_000)
    assert ec.positioning(tmp_path, "BTC", CLOSE, CLOSE + 4_000)["held"] is None
    assert ec.positioning(tmp_path, "BTC", CLOSE, CLOSE + 5_000)["held"]["top"]["pct"] == 70
    _hours(tmp_path, _line(CLOSE - H, 70, CLOSE - 60_000))
    assert ec.positioning(tmp_path, "BTC", CLOSE, CLOSE + 14 * 60_000)["held"] is None
    assert ec.positioning(tmp_path, "BTC", CLOSE, CLOSE + 15 * 60_000)["held"]["top"]["pct"] == 70
