"""THE OPEN INTEREST AND THE FUNDING KEPT PER HOUR, SERVED PER CANDLE (framing 88, lot 5, validated 2026-12-08; data of
`maquettes/v9b-volets.md` §2): an hour folds into its open, high, low and close in dollars; W opens on Thursday as
Hyperliquid's own `1w`; a short series says its first instant; nothing kept is ever pruned; a candle's funding is the
mean of the hourly rates paid within it, read within the budget."""
from __future__ import annotations

import importlib.util
from datetime import datetime, timezone
from pathlib import Path

import pytest

from openinterests.market import capture as cap
from openinterests.market import kept_series as ks
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam of the desk's scene

H = 3_600_000
DAY = 24 * H
MIN = 60_000


def ms(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp() * 1000)


def put(root, t_ms: int, **coins):
    """One capture: each coin `(contracts, mark)`."""
    cap.append(root, {"t_ms": t_ms, "source": cap.SOURCE,
                      "ctx": {c: [str(oi), str(m), str(m), "0.00001", "1000"] for c, (oi, m) in coins.items()}})


def test_an_hour_folds_into_its_open_high_low_and_close_in_dollars_and_the_open_hour_waits(tmp_path):
    t = ms("2026-12-07T10:00:00")
    for minute, oi in ((0, 100), (20, 150), (40, 50), (55, 120)):
        put(tmp_path, t + minute * MIN + 30_000, BTC=(oi, 2), ETH=(oi * 10, "0.5"))
    put(tmp_path, t + H + MIN, BTC=(130, 2), ETH=(1, "0.5"))
    assert ks.fold(tmp_path, now_ms=t + H + 2 * MIN) == 11  # from the oldest day file's midnight to 10:00
    rows = (tmp_path / "series" / "oi" / "2026" / "BTC.csv").read_text().splitlines()
    assert rows == [f"{t},200,300,100,240"]                 # contracts × mark: o, h, l, c
    assert ks.fold(tmp_path, now_ms=t + H + 7 * MIN) == 0   # the hour still open is not folded, nothing twice
    #: SERVED AT 4H (the 08:00 candle): the kept hour, then the open hour from the captures
    got = ks.open_interest(tmp_path, "BTC", "4h", start_ms=ms("2026-12-07T08:00:00"), now_ms=t + H + 7 * MIN)
    assert got["oi"] == [[ms("2026-12-07T08:00:00"), 200, 300, 100, 260]]
    #: AT 15M, FROM THE CAPTURES THEMSELVES
    got = ks.open_interest(tmp_path, "BTC", "15m", start_ms=t, now_ms=t + H + 7 * MIN)
    assert got["oi"] == [[t + q * 15 * MIN, v, v, v, v] for q, v in ((0, 200), (1, 300), (2, 100), (3, 240), (4, 260))]


def test_a_week_opens_on_thursday_00_00_utc_as_hyperliquid_s_own_1w(tmp_path):
    wed, thu = ms("2026-12-02T23:00:00"), ms("2026-12-03T00:00:00")
    put(tmp_path, wed + MIN, BTC=(10, 1))
    put(tmp_path, thu + MIN, BTC=(20, 1))
    put(tmp_path, thu + H + MIN, BTC=(30, 1))
    assert ks.fold(tmp_path, now_ms=thu + H + 2 * MIN) == 24    # Wednesday's day; Thursday's first hour next run
    assert ks.fold(tmp_path, now_ms=thu + H + 2 * MIN) == 1
    got = ks.open_interest(tmp_path, "BTC", "W", start_ms=ms("2026-11-01T00:00:00"), now_ms=thu + H + 2 * MIN)
    #: Hyperliquid's `1w` of BTC, read 2026-12-08: 1795651200000 (Thu 26 Nov) and 1796256000000 (Thu 3 Dec)
    assert [c[0] for c in got["oi"]] == [1795651200000, 1796256000000]
    assert got["oi"] == [[1795651200000, 10, 10, 10, 10], [1796256000000, 20, 30, 20, 30]]
    assert ks.unit_of("W") == "1w" and ks.unit_of("D") == "1d" and ks.unit_of("2h") is None


def test_a_short_series_says_its_first_instant_and_nothing_before_it(tmp_path):
    first = ms("2026-12-01T00:00:30")
    for k in range(30):
        put(tmp_path, first + k * H, BTC=(100 + k, 1))
    now = first + 30 * H
    #: A REQUEST READS THE FOLD'S FILES ONLY: before any fold, nothing
    assert ks.open_interest(tmp_path, "BTC", "1w", start_ms=0, now_ms=now) == {"oi": [], "oi_from": None}
    assert ks.fold(tmp_path, now_ms=now) == 24
    got = ks.open_interest(tmp_path, "BTC", "1w", start_ms=now - 104 * 7 * DAY, now_ms=now)
    assert got["oi_from"] == ms("2026-12-01T00:00:00") and len(got["oi"]) == 1
    assert ks.open_interest(tmp_path, "BTC", "15m", start_ms=0, now_ms=now)["oi_from"] == ms("2026-12-01T00:00:00")
    assert ks.fold(tmp_path, now_ms=now) == 6
    for unit in ("1h", "4h", "1d", "1w"):
        got = ks.open_interest(tmp_path, "BTC", unit, start_ms=now - 104 * 7 * DAY, now_ms=now)
        assert got["oi_from"] == ms("2026-12-01T00:00:00"), unit     # the first hour kept
        assert got["oi"][0][0] <= got["oi_from"] and got["oi"][0][1] == 100, unit
    assert len(ks.open_interest(tmp_path, "BTC", "1h", start_ms=0, now_ms=now)["oi"]) == 30
    assert ks.open_interest(tmp_path, "ETH", "1d", now_ms=now) == {"oi": [], "oi_from": None}


def test_nothing_kept_is_ever_pruned_while_the_captures_roll(tmp_path):
    """Eleven days of a capture an hour, each run folding then rolling the window as the capture's process does: the
    captures of the first days are gone, every closed hour of them is still served."""
    t0 = ms("2026-11-20T00:00:00")
    for k in range(11 * 24):
        t = t0 + k * H + 30 * MIN
        put(tmp_path, t, BTC=(1000 + k, 1))
        ks.fold(tmp_path, now_ms=t)
        cap.prune(tmp_path, now_ms=t)
    assert not (tmp_path / "asset-ctx-2026-11-20.jsonl.gz").exists()
    now = t0 + 11 * DAY - 1
    got = ks.open_interest(tmp_path, "BTC", "1h", start_ms=t0, now_ms=now)
    assert [c[0] for c in got["oi"]] == [t0 + k * H for k in range(11 * 24)]
    assert [c[4] for c in got["oi"]] == [1000 + k for k in range(11 * 24)]
    assert got["oi_from"] == t0
    day = ks.open_interest(tmp_path, "BTC", "D", start_ms=t0, now_ms=now)["oi"]
    assert day[0] == [t0, 1000, 1023, 1000, 1023] and len(day) == 11


def test_a_last_line_being_written_is_never_read(tmp_path):
    path = tmp_path / "series" / "oi" / "2026" / "BTC.csv"
    path.parent.mkdir(parents=True)
    t = ms("2026-12-07T10:00:00")
    path.write_text(f"{t},200,300,100,240\n{t + H},26")          # the second row cut while written: « 26 » of 260…
    got = ks.open_interest(tmp_path, "BTC", "1h", start_ms=t, now_ms=t + 2 * H)
    assert got["oi"] == [[t, 200, 300, 100, 240]]


def test_a_member_not_understood_is_passed_and_the_fold_goes_on(tmp_path):
    t = ms("2026-12-07T10:00:00")
    put(tmp_path, t + MIN, BTC=(10, 1))
    day = tmp_path / f"{cap.PREFIX}2026-12-07{cap.SUFFIX}"
    with open(day, "ab") as f:
        f.write(b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03" + b"\xff" * 40)   # a gzip header, its data broken
    put(tmp_path, t + H + MIN, BTC=(20, 1))
    put(tmp_path, t + 2 * H + MIN, BTC=(30, 1))
    while ks.fold(tmp_path, now_ms=t + 2 * H + 2 * MIN):
        pass
    got = ks.open_interest(tmp_path, "BTC", "1h", start_ms=t, now_ms=t + 2 * H + 2 * MIN)
    assert got["oi"] == [[t, 10, 10, 10, 10], [t + H, 20, 20, 20, 20], [t + 2 * H, 30, 30, 30, 30]]


def test_a_request_reads_the_fold_s_files_never_a_capture(tmp_path, monkeypatch):
    t = ms("2026-12-07T10:00:00")
    for k in range(30):
        put(tmp_path, t + k * 5 * MIN + 30_000, BTC=(100 + k, 1))
    now = t + 150 * MIN
    while ks.fold(tmp_path, now_ms=now):
        pass

    def no(*_a, **_k):
        raise AssertionError("a request read the captures")
    monkeypatch.setattr(ks, "_lines", no)
    monkeypatch.setattr(ks, "_day_lines", no)
    q = ks.open_interest(tmp_path, "BTC", "15m", start_ms=t, now_ms=now)["oi"]
    assert [c[0] for c in q] == [t + k * 15 * MIN for k in range(10)]   # 10:00 to 12:15, the open hour's included
    assert q[0] == [t, 100, 102, 100, 102] and q[-1] == [t + 135 * MIN, 127, 129, 127, 129]
    assert ks.open_interest(tmp_path, "BTC", "4h", start_ms=t, now_ms=now)["oi"] == [
        [ms("2026-12-07T08:00:00"), 100, 123, 100, 123], [ms("2026-12-07T12:00:00"), 124, 129, 124, 129]]


class Funding:
    """Hyperliquid's `fundingHistory` over `rates` ({hour: rate}), 500 rows at most from `startTime`, a few ms past
    the hour as it writes them."""

    def __init__(self, rates: dict):
        self.rates, self.asked = rates, []

    def __call__(self, body):
        assert body["type"] == "fundingHistory"
        self.asked.append(body)
        end = body.get("endTime", 10 ** 15)
        hours = [h for h in sorted(self.rates[body["coin"]]) if body["startTime"] <= h + 37 <= end][:500]
        return [{"coin": body["coin"], "fundingRate": self.rates[body["coin"]][h], "premium": "0", "time": h + 37}
                for h in hours]


def test_a_candle_s_funding_is_the_mean_of_the_hourly_rates_paid_within_it(tmp_path):
    now = ms("2026-12-08T04:10:00")
    listed = now // H * H - 3000 * H                    # 3 000 hours of history: six reads back
    rates = {"BTC": {listed + k * H: str(k % 4) + "e-6" for k in range(3001)}}
    post = Funding(rates)
    n = 0
    while ks.fill(tmp_path, post=post, spend=lambda w: True, now_ms=now, coins=["BTC"]):
        n += 1
        assert n < 10
    assert len(post.asked) == 7                         # the last 500 hours, five back, then its listing's hour
    state = ks._load(tmp_path / ks.FUNDING_STATE, {})["BTC"]
    assert state == {"first": listed, "last": now // H * H, "done": True}
    got = ks.funding(tmp_path, "BTC", "4h", start_ms=listed, now_ms=now)
    #: each 4h candle holds the hours paid at 00, 01, 02, 03 of it: rates 0, 1, 2, 3 e-6 in some order, mean 1.5e-6
    assert all(abs(m - 1.5e-6) < 1e-15 for _t, m in got["funding"][:-1])
    assert got["funding_from"] == listed and got["funding_to"] == now // H * H
    d = ks.funding(tmp_path, "BTC", "D", start_ms=listed, now_ms=now)["funding"]
    assert abs(d[1][1] - 1.5e-6) < 1e-15
    assert ks.funding(tmp_path, "BTC", "1h", now_ms=now) == {}


def test_a_4h_candle_s_funding_is_the_mean_of_the_four_hours_it_shows_each_at_its_payment(tmp_path):
    """Framing 88, lot 5: the hour of a rate is the hour Hyperliquid pays it (its `time`), as the 1h pane draws it in the
    browser (`chart_indicators.oiP5Fund`): the 4h candle opening at 00:00 is the mean of the rates paid at 00:00, 01:00,
    02:00 and 03:00 — the four 1h bars under it."""
    now = ms("2026-12-08T04:10:00")
    start = ms("2026-12-08T00:00:00") - 496 * H
    rates = {"BTC": {start + k * H: f"{k}e-6" for k in range(501)}}
    ks.fill(tmp_path, post=Funding(rates), spend=lambda w: True, now_ms=now, coins=["BTC"])
    got = dict(ks.funding(tmp_path, "BTC", "4h", start_ms=start, now_ms=now)["funding"])
    k0 = (ms("2026-12-08T00:00:00") - start) // H
    assert abs(got[ms("2026-12-08T00:00:00")] - (k0 + 1.5) * 1e-6) < 1e-15


def test_funding_reads_only_what_the_budget_admits_and_a_page_s_market_first(tmp_path):
    now = ms("2026-12-08T04:10:00")
    rates = {c: {now // H * H - k * H: "1e-6" for k in range(100)} for c in ("BTC", "ETH", "SOL")}
    post = Funding(rates)
    assert ks.fill(tmp_path, post=post, spend=lambda w: False, now_ms=now, coins=["BTC", "ETH", "SOL"]) == 0
    assert post.asked == []
    ks.want(tmp_path, "SOL", now_ms=now)
    weights = []
    assert ks.fill(tmp_path, post=post, spend=lambda w: weights.append(w) or True, now_ms=now,
                   coins=["BTC", "ETH", "SOL"], calls=2) == 2
    assert [b["coin"] for b in post.asked] == ["SOL", "BTC"] and weights == [45, 45]
    #: AN HOUR LATER the page's market is read to its last hour paid before any other's day
    post.rates["SOL"][now // H * H + H] = "2e-6"
    ks.fill(tmp_path, post=post, spend=lambda w: True, now_ms=now + H, coins=["BTC", "ETH", "SOL"], calls=1)
    assert post.asked[-1]["coin"] == "SOL" and post.asked[-1]["startTime"] == now // H * H + H


def test_the_market_furthest_behind_is_read_first_and_an_hour_costs_an_hour(tmp_path):
    """Mainnet, 2026-12-22, 02:00 to 08:00: 4 to 6 reads an hour for ten asked markets, the largest first, each booked 45
    for one row; xyz:MINIMAX, the smallest watched, stayed hours behind and spotting judged no funding flip on it."""
    now, coins = ms("2026-12-22T04:03:00"), ["BTC", "ETH", "SOL", "ENA", "xyz:MINIMAX"]
    at = now // H * H
    post = Funding({c: {at - k * H: "1e-6" for k in range(100)} for c in coins})
    assert ks.fill(tmp_path, post=post, spend=lambda w: True, now_ms=now, coins=coins, calls=5) == 5
    for c in coins:
        ks.want(tmp_path, c, now_ms=now)
        post.rates[c][at + H] = "1e-6"
    #: FOUR HOUR-LONG READS IN THE WEIGHT OF TWO FULL ONES: the smallest waits, one hour behind
    del post.asked[:]
    weights = []
    assert ks.fill(tmp_path, post=post, spend=lambda w: weights.append(w) or True, now_ms=now + H, coins=coins) == 4
    assert [b["coin"] for b in post.asked] == coins[:4] and weights == [21] * 4
    #: THE NEXT HOUR ALL FIVE ARE BEHIND, ROOM FOR TWO READS: the one two hours behind first, then the largest; a market
    #: just listed, with nothing paid yet, never takes their room
    for c in coins:
        post.rates[c][at + 2 * H] = "1e-6"
    ks.want(tmp_path, "NEW", now_ms=now)
    post.rates["NEW"] = {}
    del post.asked[:]
    room = [True, True, False]
    assert ks.fill(tmp_path, post=post, spend=lambda w: room.pop(0), now_ms=now + 2 * H, coins=["NEW"] + coins) == 2
    assert [b["coin"] for b in post.asked] == ["xyz:MINIMAX", "BTC"]


def test_a_read_that_may_leave_past_the_hour_is_booked_with_that_hour(tmp_path):
    """Review of a4ef10b8: 20 hours asked at :58, sent at :00:30, answers 21 rows (22 of weight)."""
    now = ms("2026-12-22T04:58:00")
    post = Funding({"BTC": {now // H * H - 20 * H: "1e-6"}})
    ks.fill(tmp_path, post=post, spend=lambda w: True, now_ms=now - 20 * H, coins=["BTC"], calls=1)
    ks.want(tmp_path, "BTC", now_ms=now)
    weights = []
    ks.fill(tmp_path, post=post, spend=lambda w: weights.append(w) or False, now_ms=now, coins=["BTC"])
    assert weights == [22]


def test_an_answer_not_understood_keeps_nothing(tmp_path):
    now = ms("2026-12-08T04:10:00")
    assert ks.fill(tmp_path, post=lambda b: {"error": 1}, spend=lambda w: True, now_ms=now, coins=["BTC"]) == 1
    assert ks.funding(tmp_path, "BTC", "4h", now_ms=now) == {"funding": [], "funding_from": None, "funding_to": None}


def test_the_desk_serves_an_asset_s_panes_per_candle_and_keeps_its_funding_to_the_hour(tmp_path, sdk_types):
    """`/api/asset/series`: the market's, read from the files kept, nothing from the network."""
    from tests.test_asset_page import scene
    s = scene(tmp_path)
    t = s.now_ms() - MIN
    ks.fold(s.desk.service._momentum, now_ms=t)             # the capture's own fold
    got = s.desk.asset_series("avax", "4h")
    assert got["unit"] == "4h" and got["oi"] == [[t // (4 * H) * 4 * H, 21_000_000, 21_000_000, 21_000_000, 21_000_000]]
    assert got["oi_from"] == t // H * H and got["funding"] == [] and got["funding_from"] is None
    assert "AVAX" in ks._load(Path(s.desk.service._momentum) / ks.WANTED, {})
    assert "funding" not in s.desk.asset_series("avax", "1h")
    assert s.desk.asset_series("avax", "2h") == {"oi": []} and s.desk.asset_series("nothing", "4h") == {"oi": []}
    assert s.desk.asset_series("avax", "D", "not a time")["unit"] == "1d"


_SPEC = importlib.util.spec_from_file_location(
    "momentum_capture", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_capture.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def test_the_capture_folds_the_oldest_day_before_its_window_rolls_it_out(tmp_path):
    """The capture's process: a day file eight days old is rolled out by this run — its hours are kept first."""
    from tests.test_momentum_capture import NOON_MS, _fake_time, first_market_only
    old = NOON_MS // DAY * DAY - 8 * DAY
    for k in range(24):
        put(tmp_path, old + k * H + MIN, BTC=(10 + k, 2))
    clock, sleep, _slept = _fake_time()
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=first_market_only(), clock=clock, sleep=sleep) == 0
    assert not (tmp_path / f"{cap.PREFIX}{cap._day(old)}{cap.SUFFIX}").exists()
    got = ks.open_interest(tmp_path, "BTC", "D", start_ms=old, now_ms=NOON_MS)
    assert got["oi"][0] == [old, 20, 66, 20, 66] and got["oi_from"] == old


@pytest.mark.parametrize("calls", (ks.FUNDING_CALLS, 11))
def test_funding_waits_for_its_room_behind_a_capture_and_ends_before_the_next(tmp_path, monkeypatch, calls):
    """The review of 65e5296d: behind the capture's own reads the background's smoothing (`SharedPacer`, Mainnet's 190 a
    minute) refused the first funding read, and the fill ended there — nearly nothing ever read. Now it waits for its
    room: behind a capture of Mainnet's twelve markets (280 of weight), all its reads in the pass (11 with the cap
    lifted), every one before the next capture's start less its margin (12:06:15 for the 12:02 timer, 45 s), the background
    never past its ceiling."""
    import json as _json
    from openinterests.market import candles as cd
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    monkeypatch.setattr(ks, "FUNDING_CALLS", calls)
    dexes = [f"d{i}" for i in range(11)]
    now, slept = [ms("2026-12-08T12:02:00") / 1000], []

    def sleep(dt):
        slept.append(dt)
        assert len(slept) < 2000, "a loop on a clock that does not move"
        now[0] += dt
    asked = []

    def post(body):
        asked.append((body["type"], now[0]))
        if body["type"] == "perpDexs":
            return [None] + [{"name": d} for d in dexes]
        if body["type"] == "perpCategories":
            return []
        if body["type"] == "metaAndAssetCtxs":
            name = f"{body['dex']}:X" if body.get("dex") else "BTC"
            return [{"universe": [{"name": name, "szDecimals": 2}]},
                    [{"openInterest": "10", "markPx": "2", "oraclePx": "2", "funding": "0.00001", "dayNtlVlm": "1000"}]]
        assert body["type"] == "fundingHistory"
        return [{"coin": body["coin"], "fundingRate": "0.00001", "premium": "0", "time": int(now[0] * 1000) // H * H}]
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=lambda: now[0], sleep=sleep) == 0
    funding = [t for kind, t in asked if kind == "fundingHistory"]
    assert len(funding) == calls, (len(funding), asked)
    assert max(funding) <= ms("2026-12-08T12:06:15") / 1000
    spends = [_json.loads(x) for x in (tmp_path / "reads" / "reads-2026-12-08.jsonl").read_text().splitlines()]
    back = [(s["t"], s["w"]) for s in spends if s["who"] in cd.BACKGROUND]
    assert {s["who"] for s in spends} == {"capture", "series"}
    for t0, _w in back:
        assert sum(w for t, w in back if t0 <= t < t0 + 60) <= cd.background_share(tmp_path / "reads", t0, "mainnet")


def test_a_capture_that_ends_past_the_grid_makes_no_funding_read_aimed_at_the_next_window():
    """Review of 0564a02f: the deadline came from the capture's end, so a capture started at 12:02:00 and ended at
    12:07:10 aimed its reads at 12:11:15, past the unit's TimeoutStartSec (360 s). It comes from the pass's start."""
    start = datetime(2026, 12, 8, 12, 2, tzinfo=timezone.utc).timestamp()

    class Pacer:
        within, spent = None, 0

        def spend(self, w):
            self.spent += w

    pacer = Pacer()
    spend = ks.spender(pacer, clock=lambda: start + 310, started=start)
    assert spend(45) is False and pacer.spent == 0
    on_time = ks.spender(pacer, clock=lambda: start + 60, started=start)
    assert on_time(45) is True and pacer.within == 300 - 60 - ks.TIMER_MARGIN_S


def test_the_capture_script_bounds_the_funding_by_the_pass_s_start_not_its_capture_s_end(tmp_path, monkeypatch):
    """Review of e602e842: `capture["t_ms"]` is taken after the capture's reads, so a pass started at 12:02:00 whose
    reads ended at 12:07:10 still aimed its funding at the next window. The script passes the pass's start."""
    monkeypatch.setenv("OI_NETWORK", "mainnet")
    now = [ms("2026-12-08T12:02:00") / 1000]
    seen = []

    def spender(pacer, clock=None, started=None):
        seen.append(started)
        return lambda w: False
    monkeypatch.setattr(ks, "spender", spender)

    def post(body):
        if body["type"] == "metaAndAssetCtxs":
            now[0] += 310                                   # the capture's reads end past the grid
            return [{"universe": [{"name": "BTC", "szDecimals": 2}]},
                    [{"openInterest": "10", "markPx": "2", "oraclePx": "2", "funding": "0.00001", "dayNtlVlm": "1"}]]
        return [None] if body["type"] == "perpDexs" else []
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=lambda: now[0],
                       sleep=lambda dt: None) == 0
    assert seen == [ms("2026-12-08T12:02:00") / 1000], seen
