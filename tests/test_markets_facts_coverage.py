"""THE FACTS PASS COVERS THE WHOLE UNIVERSE, HOUR AFTER HOUR (review of 2026-11-02, IMPORTANT: the first pass on the VPS
was cut by its unit's limit after 205 of 346 markets and published nothing).

- Each market's facts carry their own time; the pass publishes as it goes, so an interrupted pass keeps what it read.
- A pass starts with the markets never valued, then the oldest: an interruption never leaves the same markets behind.
- The pass stops starting markets at its deadline, before its unit's limit; what is not reached is « pending », never
  confused with a value really unavailable (read, with its reason).
- The weekly whole re-read is spread over passes, a few markets each.
- A market without fresh facts for longer than `LATE_MS` is « late », and the pass says it (its unit's alert).
"""
from __future__ import annotations

import json

from openinterests.app import columns
from openinterests.market import markets_facts as mf
from tests.test_markets_facts import NOW, Reader, perps_rows, spot_rows

H = 3_600_000
COINS = ["A", "B", "C", "D", "E"]


def _run(root, coins=COINS, now=NOW, stop_after=None, read=None):
    done = []

    def stop():
        return stop_after is not None and len(done) >= stop_after
    read = read or Reader()
    return mf.run(root, coins, now_ms=now, read=read, daily_read=read, spot_rows=spot_rows, perps_rows=perps_rows,
                  stop=stop, progress=done.append)


def test_an_interrupted_pass_publishes_what_it_read_and_says_the_rest_is_pending(tmp_path):
    doc = _run(tmp_path, stop_after=2)
    assert sorted(doc["at"]) == ["A", "B"] and doc["at"]["A"] == NOW
    assert doc["pending"] == ["C", "D", "E"]
    assert doc["complete"] is False
    assert mf.load(tmp_path)["pending"] == ["C", "D", "E"]


def test_the_next_pass_starts_with_the_markets_never_valued_then_the_oldest(tmp_path):
    _run(tmp_path, stop_after=2)
    order = []
    doc = mf.run(tmp_path, COINS, now_ms=NOW + H, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
                 perps_rows=perps_rows, stop=lambda: len(order) >= 3, progress=order.append)
    assert order == ["C", "D", "E"]
    assert doc["complete"] is False and doc["pending"] == []        # A and B still fresh: nothing pending
    order.clear()
    mf.run(tmp_path, COINS, now_ms=NOW + 2 * H, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
           perps_rows=perps_rows, stop=lambda: False, progress=order.append)
    assert order[:2] == ["A", "B"]                                    # the oldest first


def test_a_complete_pass_covers_every_market(tmp_path):
    doc = _run(tmp_path)
    assert doc["complete"] is True and doc["pending"] == [] and doc["late"] == []
    assert sorted(doc["at"]) == COINS


def test_a_value_really_unavailable_is_read_with_its_reason_not_pending(tmp_path):
    from openinterests.market import candles as cd

    class Failing(Reader):
        def __call__(self, coin, interval, start, now, **_k):
            if coin == "C":
                raise cd.Unavailable("C: candles not served")
            return super().__call__(coin, interval, start, now)
    doc = _run(tmp_path, read=Failing())
    assert "C" in doc["at"] and "C" not in doc["pending"]
    assert any("not served" in why for why in doc["unknown"]["C"].values())


def test_a_market_left_unvalued_too_long_is_late(tmp_path):
    _run(tmp_path, stop_after=2)
    doc = mf.run(tmp_path, COINS, now_ms=NOW + mf.LATE_MS + H, read=Reader(), daily_read=Reader(),
                 spot_rows=spot_rows, perps_rows=perps_rows, stop=lambda: True)
    assert doc["late"] == COINS                                       # nothing valued since: every market late


def test_a_market_that_left_the_universe_leaves_the_document(tmp_path):
    _run(tmp_path)
    doc = _run(tmp_path, coins=["A", "B"], now=NOW + H)
    assert sorted(doc["at"]) == ["A", "B"] and "C" not in doc["markets"]


def test_the_weekly_whole_re_read_is_spread_over_passes(tmp_path):
    _run(tmp_path)
    read = Reader()
    later = NOW + mf.REFRESH_MS + H
    mf.run(tmp_path, COINS, now_ms=later, read=read, daily_read=Reader(), spot_rows=spot_rows, perps_rows=perps_rows,
           renew_per_pass=2)
    step12 = 12 * H
    assert len([s for (iv, s) in read.calls if iv == "12h" and s <= later - 300 * step12]) == 2


def test_markets_shows_a_market_s_facts_by_its_own_time(tmp_path):
    """Markets takes each market's values when THEIR time is fresh, not the document's."""
    capture = {"t_ms": NOW + 3 * H, "ctx": {}}
    extra = {"t_ms": NOW + 3 * H, "at": {"A": NOW + 3 * H, "B": NOW - H},
             "markets": {"A": {"rsi": {"1h": "55"}}, "B": {"rsi": {"1h": "40"}}}}
    assert columns._facts_of(extra, capture, "A") == {"rsi": {"1h": "55"}}
    assert columns._facts_of(extra, capture, "B") == {}
    #: a document written before the times per market: the document's time, as before
    old = {"t_ms": NOW + 3 * H, "markets": {"B": {"rsi": {"1h": "40"}}}}
    assert columns._facts_of(old, capture, "B") == {"rsi": {"1h": "40"}}


def test_the_pass_and_markets_share_one_freshness():
    assert mf.FRESH_MS == columns.FACTS_FRESH_MS


def test_the_pass_says_its_coverage_and_alerts_only_on_late_markets(tmp_path):
    doc = _run(tmp_path, stop_after=2)
    code, line = mf.verdict(doc, valued=2, seconds=2100)
    assert code == 0 and "valued 2 of 5 markets" in line and "incomplete" in line and "3 pending" in line
    late = mf.run(tmp_path, COINS, now_ms=NOW + mf.LATE_MS + H, read=Reader(), daily_read=Reader(),
                  spot_rows=spot_rows, perps_rows=perps_rows, stop=lambda: True)
    code, line = mf.verdict(late, valued=0, seconds=1)
    assert code == 1 and "5 late" in line and "A" in line
    code, line = mf.verdict(_run(tmp_path / "full"), valued=5, seconds=60)
    assert code == 0 and "complete" in line and "incomplete" not in line


def test_the_deadline_ends_the_pass_before_its_unit_s_limit():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    unit = (root / "deploy" / "openinterests-markets-facts.service").read_text()
    limit = int(re.search(r"TimeoutStartSec=(\d+)", unit).group(1))
    src = (root / "scripts" / "machine" / "markets_facts.py").read_text()
    closing = int(re.search(r"^CLOSING_S = (\d+)$", src, re.M).group(1))
    deadline = eval(re.search(r"^DEADLINE_S = (.+)$", src, re.M).group(1), {"CLOSING_S": closing})
    #: room for the last market, paced, and the document's writing (`CLOSING_S`, measured on the VPS:
    #: tests/test_markets_pass_room.py)
    assert deadline + closing <= limit


def test_a_publication_during_the_pass_never_says_complete(tmp_path, monkeypatch):
    """Seen on the VPS (2026-11-02 22:28 UTC): a publication every 25 markets said « complete » with 146 pending."""
    monkeypatch.setattr(mf, "PUBLISH_EVERY", 2)
    seen = []
    real = mf.os.replace

    def spy(src, dst):
        real(src, dst)
        if str(dst).endswith(mf.FILE):
            seen.append(mf.load(tmp_path)["complete"])
    monkeypatch.setattr(mf.os, "replace", spy)
    _run(tmp_path)
    assert seen[:-1] and not any(seen[:-1]) and seen[-1] is True


def test_each_market_is_valued_at_its_own_instant_on_the_candles_closed_then(tmp_path):
    """Measured on the VPS (2026-11-03 00:20): a pass can run past the next close; a market valued after it reads the
    candles closed by then, and its facts are fresh from that instant — never from the pass's start."""
    times = iter([NOW, NOW + 10 * 60_000, NOW + 50 * 60_000, NOW + 51 * 60_000, NOW + 52 * 60_000] + [NOW + H] * 9)
    read = Reader()
    calls = []
    doc = mf.run(tmp_path, ["A", "B", "C"], now_ms=NOW, read=read, daily_read=Reader(), spot_rows=spot_rows,
                 perps_rows=perps_rows, clock=lambda: next(times), progress=calls.append)
    assert doc["at"] == {"A": NOW, "B": NOW + 10 * 60_000, "C": NOW + 50 * 60_000}


def test_a_heavy_pass_s_leftovers_are_the_markets_valued_last_and_go_first_next(tmp_path):
    clock = iter(range(NOW, NOW + 10 ** 9, 60_000))
    mf.run(tmp_path, COINS, now_ms=NOW, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
           perps_rows=perps_rows, clock=lambda: next(clock))
    order = []
    mf.run(tmp_path, COINS, now_ms=NOW + H, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
           perps_rows=perps_rows, stop=lambda: len(order) >= 3, progress=order.append)
    assert order == ["A", "B", "C"]                     # valued first last time: first again
    order2 = []
    mf.run(tmp_path, COINS, now_ms=NOW + 2 * H, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
           perps_rows=perps_rows, progress=order2.append)
    assert order2[:2] == ["D", "E"]                     # left over: first now


def test_the_pass_yields_to_the_engine_reading(tmp_path):
    import time as _t
    ledger = tmp_path / "reads"
    ledger.mkdir()
    now = 1_793_700_000.0
    day = _t.strftime("%Y-%m-%d", _t.gmtime(now))
    (ledger / f"reads-{day}.jsonl").write_text(
        json.dumps({"t": now - 30, "w": 21, "who": "strategies"}) + "\n"
        + json.dumps({"t": now - 5, "w": 21, "who": "markets-facts"}) + "\n")
    assert mf.engine_reading(tmp_path, now_s=now)
    assert not mf.engine_reading(tmp_path, now_s=now + 61)
    assert not mf.engine_reading(tmp_path / "none", now_s=now)
    #: SPOTTING'S RUN TOO (epic-spotting-notifications, AD-4): Markets' pass never reads beside it
    (ledger / f"reads-{day}.jsonl").write_text(json.dumps({"t": now - 30, "w": 21, "who": "spotting"}) + "\n")
    assert mf.engine_reading(tmp_path, now_s=now)
    (ledger / f"reads-{day}.jsonl").write_text(
        json.dumps({"t": now - 30, "w": 21, "who": "strategies"}) + "\n"
        + json.dumps({"t": now - 5, "w": 21, "who": "markets-facts"}) + "\n")
    waits, busy = [], iter([True, True, False])
    read = mf.yielding(lambda *a, **k: "read", busy=lambda: next(busy), sleep=waits.append, stop=lambda: False)
    assert read("A", "1h", 0, 1) == "read" and len(waits) == 2


def test_a_market_valued_is_published_within_a_few_markets():
    """Measured on the VPS (2026-11-03 01:20 – 01:35): Markets' stale count fell by steps of 25, the markets already
    valued waiting for the next publication; a market valued is published within five."""
    assert mf.PUBLISH_EVERY <= 5


def test_the_deadline_reached_while_yielding_to_the_engine_reads_nothing(tmp_path):
    """Review of 2026-11-03: the engine busy and the deadline reached, the reader was called anyway. Now the market
    being valued is left as it was — its facts published before kept, its instant unchanged, never « unavailable » —
    and the pass ends."""
    _run(tmp_path)                                           # every market valued at NOW
    before = mf.load(tmp_path)
    calls, state = [], {"n": 0}

    def read(coin, interval, start, now):
        calls.append(coin)
        return Reader()(coin, interval, start, now)

    def stop():
        return state["n"] >= 1                               # the deadline falls while the engine reads

    def busy():
        state["n"] += 1
        return True
    yielding = mf.yielding(read, busy=busy, sleep=lambda s: None, stop=stop)
    doc = mf.run(tmp_path, COINS, now_ms=NOW + mf.FRESH_MS - 1, read=yielding, daily_read=yielding,
                 spot_rows=spot_rows, perps_rows=perps_rows, stop=lambda: False)
    assert calls == []
    assert doc["complete"] is False
    assert doc["at"] == before["at"] and doc["markets"] == before["markets"] and doc["unknown"] == before["unknown"]


def test_a_week_old_daily_series_beyond_the_budget_serves_its_tail(tmp_path):
    from openinterests.market import daily_cache
    calls = []

    def read(coin, interval, start, now, **_k):
        calls.append((start, now))
        return Reader()(coin, interval, start, now)
    cached = daily_cache.reader(tmp_path, read)
    day = daily_cache.DAY
    cached("A", "1d", NOW - 800 * day, NOW)
    kept = daily_cache._load(tmp_path, "A")
    daily_cache._save(tmp_path, "A", from_day=kept["from_day"], to_day=kept["to_day"],
                      full_day=kept["full_day"] - daily_cache.REFRESH_DAYS, rows=kept["rows"])
    later = NOW + day
    calls.clear()
    cached("A", "1d", later - 800 * day, later, renew=False)
    assert len(calls) == 1 and calls[0][0] >= later - 4 * day          # its tail only
    assert mf.renewal_due(tmp_path, "A", now_ms=later)
    calls.clear()
    cached("A", "1d", later - 800 * day, later)                         # the engine's default: whole again
    assert calls[0][0] <= later - 800 * day


def _traded(root, volumes: dict, t_ms=NOW):
    from openinterests.market import capture
    capture.append(root, {"t_ms": t_ms, "ctx": {c: ["1", "10", "10", "0.00001", str(v)] for c, v in volumes.items()},
                          "prev_day": {}})


def test_the_markets_traded_most_are_valued_first_after_each_close_then_the_oldest(tmp_path):
    """Winston's review of the shared data, 2026-12-23: the oldest first whatever its volume, BTC's flows were 144
    minutes old and the pre-order review said « Not read »."""
    _traded(tmp_path, {"A": 1e6, "B": 2e6, "C": 6e6, "D": 3e6, "E": 9e9})
    _run(tmp_path)
    order = []
    mf.run(tmp_path, COINS, now_ms=NOW + H, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
           perps_rows=perps_rows, stop=lambda: len(order) >= 3, progress=order.append)
    assert order == ["E", "C", "A"]
    #: VALUED SINCE THAT CLOSE, never again before the next one: the others go on
    order.clear()
    mf.run(tmp_path, COINS, now_ms=NOW + H + 20 * 60_000, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
           perps_rows=perps_rows, stop=lambda: len(order) >= 2, progress=order.append)
    assert order == ["B", "D"]


def test_a_close_during_the_pass_brings_the_markets_traded_most_back_first_and_the_others_all_come(tmp_path):
    _traded(tmp_path, {"A": 1e6, "B": 2e6, "C": 3e6, "D": 4e6, "E": 9e9})
    _run(tmp_path)
    order, close = [], NOW // H * H + 2 * H
    start = close - 2 * 60_000

    def clock():                                        # each market takes two minutes: the close passes after the first
        return start + 2 * 60_000 * len(order)
    doc = mf.run(tmp_path, COINS, now_ms=start, read=Reader(), daily_read=Reader(), spot_rows=spot_rows,
                 perps_rows=perps_rows, clock=clock, progress=order.append)
    assert order[0] == "E" and order.count("E") == 2 and order.index("E", 1) == 2, order     # settled a minute after it
    assert sorted(set(order)) == COINS and len(order) == 6 and doc["complete"] is True


def test_the_markets_traded_most_are_bounded_so_that_the_others_keep_their_turn(tmp_path):
    many = {f"M{i:03d}": 6e6 + i for i in range(mf.LIQUID_MAX + 20)}
    _traded(tmp_path, many)
    got = mf.traded_most(tmp_path, list(many), now_ms=NOW)
    assert len(got) == mf.LIQUID_MAX and got[0] == max(many, key=many.get)
    assert mf.traded_most(tmp_path / "none", list(many), now_ms=NOW) == []
