"""THE MINUTE'S RENDER, BOUNDED (VPS, 2026-10-14: after the release, `openinterests-paper.service` used ~16 s of
CPU a minute against ~6.9 s before, with a 50 s limit it shares with the 4h close's engine; Vincent: « pas ok de
consommer autant pour des pages web »). What these tests hold:

- a capture window decodes only the captures it needs: each line's `t_ms` is read first, and only the lines inside
  the window are decoded — the values found are exactly the ones a full decode finds;
- inside one render (`capture.memo()`), each day file is decompressed once, whatever the number of readers
  (`latest`, `open_interests_at`, `value_at`), and a capture appended meanwhile is still seen; outside, nothing is
  kept;
- the render makes no spot read: the spot values come from the cache file alone (`spot.live.cached`), refreshed
  after the pages are written (`spot.live.refresh`), within a time budget;
- the ended recommendations' tops and pages are computed once per render.
"""
from __future__ import annotations

import gzip
import json
from decimal import Decimal

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

from openinterests.research.momentum_breakout import capture as cap

T0 = 1_790_640_000_000                                  # 2026-09-29 00:00 UTC
STEP = 300_000


def _ctx(i):
    return {"BTC": [str(1000 + i), "60000", "60000", "0.0000125", "1000000"],
            "ETH": [str(2000 + i), "3000", "3000", "0.0000100", "500000"]}


def _day(root, *, n=288, start=T0):
    for i in range(n):
        cap.append(root, {"t_ms": start + i * STEP, "source": cap.SOURCE, "ctx": _ctx(i), "invalid": [],
                          "markets": [cap.FIRST], "unread": [], "prev_day": {"BTC": "59000"}})


class Counting:
    """`json.loads` of the capture module, counted."""

    def __init__(self, monkeypatch):
        self.n = 0
        real = json.loads

        def loads(s, *a, **k):
            self.n += 1
            return real(s, *a, **k)
        monkeypatch.setattr(cap.json, "loads", loads)


def test_a_window_decodes_only_the_captures_it_needs(tmp_path, monkeypatch):
    _day(tmp_path)
    counted = Counting(monkeypatch)
    found = cap.value_at(tmp_path, "BTC", T0 + 100 * STEP + 60_000, cap.OI)
    assert found == (Decimal("1100"), T0 + 100 * STEP)
    #: ±10 minutes hold at most five captures of a 5-minute cadence
    assert counted.n <= 5, counted.n


def test_the_latest_capture_decodes_one_line(tmp_path, monkeypatch):
    _day(tmp_path)
    counted = Counting(monkeypatch)
    got = cap.latest(tmp_path, now_ms=T0 + 50 * STEP + 1)
    assert got["t_ms"] == T0 + 50 * STEP and got["ctx"] == _ctx(50)
    assert counted.n == 1


def test_a_line_written_in_another_key_order_is_still_read(tmp_path):
    """A line whose `t_ms` is not first (an older or a hand-written writer): decoded whole, never skipped."""
    with gzip.open(tmp_path / f"{cap.PREFIX}{cap._day(T0)}{cap.SUFFIX}", "at") as f:
        f.write(json.dumps({"ctx": _ctx(7), "t_ms": T0 + 7 * STEP}) + "\n")
        f.write(json.dumps({"t_ms": T0 + 9 * STEP, "ctx": _ctx(9)}) + "\n")      # the tests' own spacing
    assert cap.value_at(tmp_path, "BTC", T0 + 7 * STEP, cap.OI) == (Decimal("1007"), T0 + 7 * STEP)
    assert cap.open_interests_at(tmp_path, T0 + 9 * STEP)["ETH"] == Decimal("2009")
    assert cap.latest(tmp_path, now_ms=T0 + 8 * STEP)["t_ms"] == T0 + 7 * STEP


def _readers(root, now):
    return (cap.latest(root, now_ms=now), cap.latest(root, now_ms=now),
            cap.open_interests_at(root, now - cap.D_MINUS_1_MS), cap.open_interests_at(root, now - 3_600_000),
            [cap.value_at(root, c, now - k * 3_600_000, cap.DAY_NOTIONAL) for c in ("BTC", "ETH") for k in (1, 2, 3)])


def test_within_one_render_each_day_file_is_decompressed_once(tmp_path, monkeypatch):
    _day(tmp_path, start=T0 - 86_400_000)
    _day(tmp_path)
    now = T0 + 287 * STEP + 1
    plain = _readers(tmp_path, now)
    opened = []
    real = cap._read_day
    monkeypatch.setattr(cap, "_read_day", lambda p: opened.append(str(p)) or real(p))
    with cap.memo():
        assert _readers(tmp_path, now) == plain
        assert _readers(tmp_path, now) == plain
        #: KEPT COMPRESSED (the service's 200 MB): the memo holds the file's own bytes, not its text
        assert sum(len(v[1]) for v in cap._MEMO.values()) == sum(p.stat().st_size for p in tmp_path.glob("asset-*"))
    assert sorted(opened) == sorted(set(opened)) and len(opened) == 2, opened


@pytest.mark.parametrize("member", ["one", "split"])
def test_a_day_file_not_written_capture_by_capture_reads_the_same(tmp_path, member):
    """One gzip member for many captures, or a line across two members: the memo reads them as `gzip` does."""
    path = tmp_path / f"{cap.PREFIX}{cap._day(T0)}{cap.SUFFIX}"
    lines = [json.dumps({"t_ms": T0 + i * STEP, "ctx": _ctx(i)}) + "\n" for i in range(20)]
    if member == "one":
        with gzip.open(path, "wt") as f:
            f.writelines(lines)
    else:
        for line in lines:
            for part in (line[:10], line[10:]):
                with gzip.open(path, "at") as f:
                    f.write(part)
    plain = _readers(tmp_path, T0 + 19 * STEP + 1), cap.value_at(tmp_path, "ETH", T0 + 5 * STEP, cap.OI)
    with cap.memo():
        assert (_readers(tmp_path, T0 + 19 * STEP + 1), cap.value_at(tmp_path, "ETH", T0 + 5 * STEP, cap.OI)) == plain
    assert plain[1] == (Decimal("2005"), T0 + 5 * STEP)


def test_a_capture_being_written_fails_the_read_as_gzip_does(tmp_path):
    _day(tmp_path, n=3)
    path = tmp_path / f"{cap.PREFIX}{cap._day(T0)}{cap.SUFFIX}"
    path.write_bytes(path.read_bytes()[:-7])
    with pytest.raises(EOFError):
        cap.latest(tmp_path, now_ms=T0 + 86_000_000)
    with cap.memo(), pytest.raises(EOFError):
        cap.latest(tmp_path, now_ms=T0 + 86_000_000)


def test_a_capture_appended_within_the_render_is_seen(tmp_path):
    _day(tmp_path, n=10)
    with cap.memo():
        assert cap.latest(tmp_path, now_ms=T0 + 86_000_000)["t_ms"] == T0 + 9 * STEP
        cap.append(tmp_path, {"t_ms": T0 + 10 * STEP, "ctx": _ctx(10)})
        assert cap.latest(tmp_path, now_ms=T0 + 86_000_000)["t_ms"] == T0 + 10 * STEP


def test_outside_a_render_nothing_is_kept(tmp_path):
    _day(tmp_path, n=10)
    with cap.memo():
        cap.latest(tmp_path, now_ms=T0 + 86_000_000)
        with cap.memo():                                # nested: the outer one keeps its own
            cap.latest(tmp_path, now_ms=T0 + 86_000_000)
        assert cap._MEMO
    assert cap._MEMO is None


def test_a_broken_line_outside_the_window_no_longer_stops_the_read(tmp_path):
    """Read first by its `t_ms`, a line far from the window is never decoded; inside it, it fails as before."""
    _day(tmp_path, n=5)
    with gzip.open(tmp_path / f"{cap.PREFIX}{cap._day(T0)}{cap.SUFFIX}", "at") as f:
        f.write('{"t_ms": %d, "ctx": {"BTC": [' % (T0 + 50 * STEP) + "\n")
    assert cap.value_at(tmp_path, "BTC", T0 + 2 * STEP, cap.OI) == (Decimal("1002"), T0 + 2 * STEP)
    with pytest.raises(ValueError):
        cap.value_at(tmp_path, "BTC", T0 + 50 * STEP, cap.OI)


# -- the spot values: from the cache file alone in the render, refreshed after it ---------------------------------

from openinterests.research.spot import live  # noqa: E402

NOW = 1791898800000                                         # 13 Oct 14:20 UTC


def _never(url):
    raise AssertionError(f"a spot read in the render: {url}")


def test_the_render_s_spot_values_are_the_cache_s_and_read_nothing(tmp_path, monkeypatch):
    kept = {"BTC": {"covered": True, "cvd": {"usd": "-60", "volume": "600", "close_ms": NOW - 2 * 3_600_000},
                    "book": {"imbalance": "0.1000", "at_ms": NOW - 60_000, "bids": "1", "asks": "1"},
                    "attempt_ms": NOW - 9 * 60_000}}                        # older than five minutes: still not read
    (tmp_path / live.CACHE).write_text(json.dumps(kept))
    monkeypatch.setattr(live, "_get", _never)
    got = live.cached(tmp_path, ["BTC", "ETH", "xyz:SPCX", "BTC"])
    assert got == {"BTC": {k: kept["BTC"][k] for k in ("covered", "cvd", "book")},
                   #: not read yet: unknown, the page says « — not read »; no spot venue: as before
                   "ETH": {"covered": True, "cvd": None, "book": None},
                   "xyz:SPCX": {"covered": False, "cvd": None, "book": None}}
    assert live.asked(tmp_path) == ["BTC", "ETH", "xyz:SPCX"]


def test_an_unreadable_cache_is_unknown_never_an_error(tmp_path):
    (tmp_path / live.CACHE).write_text("{not json")
    assert live.cached(tmp_path, ["BTC"]) == {"BTC": {"covered": True, "cvd": None, "book": None}}


def test_the_refresh_reads_the_markets_the_render_asked_within_its_budget(tmp_path):
    from tests.test_spot_live_reads import fake
    live.cached(tmp_path, ["ZRO", "IO", "BTC"])
    calls, ticks = [], iter([0.0, 1.0, 2.0, 30.0])                 # the budget spent after the second market
    live.refresh(tmp_path, now_ms=NOW, get=fake(calls), budget_s=20, clock=lambda: next(ticks))
    kept = json.loads((tmp_path / live.CACHE).read_text())
    assert sorted(kept) == ["IO", "ZRO"] and kept["ZRO"]["attempt_ms"] == NOW
    #: the next render reads them from the cache; the market left out is read at the next refresh
    assert live.cached(tmp_path, ["ZRO"])["ZRO"]["cvd"]["usd"] == "-60"


def test_nothing_asked_reads_nothing(tmp_path):
    calls = []
    live.refresh(tmp_path / "other", now_ms=NOW, get=lambda u: calls.append(u))
    assert calls == []


def _paper_command():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "paper_command_cost", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "paper.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_pilot_refreshes_the_spot_values_after_its_pages_are_written(tmp_path, monkeypatch):
    paper = _paper_command()
    order = []
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(tmp_path))
    monkeypatch.setattr(paper, "_render_live", lambda snap, d: order.append(("render", cap._MEMO is not None)))
    monkeypatch.setattr(live, "refresh", lambda root, *, now_ms: order.append(("refresh", str(root))))
    paper.render_live({}, tmp_path)
    assert order == [("render", True), ("refresh", str(tmp_path))]


def test_a_failed_refresh_never_fails_the_pilot(tmp_path, monkeypatch):
    paper = _paper_command()
    monkeypatch.setenv("OI_MOMENTUM_DIR", str(tmp_path))
    monkeypatch.setattr(paper, "_render_live", lambda snap, d: None)

    def down(root, *, now_ms):
        raise OSError("down")
    monkeypatch.setattr(live, "refresh", down)
    paper.render_live({}, tmp_path)


def test_the_minute_s_render_reads_no_spot_venue(tmp_path, monkeypatch, sdk_types):
    """THE GUARD (2026-10-14): Momentum's render, as production runs it, with a recommendation on a market spot
    venues cover and no spot value kept — no Binance or Coinbase read: its Positioning waits as skeletons the page
    fills itself; Hyperliquid Testnet's account reads alone remain."""
    import urllib.request
    from openinterests.research.spot import lists
    from openinterests.research.momentum_breakout import pages as mpages, ui
    from tests.test_parcours_common import Path_
    s = Path_(tmp_path)
    s.propose()
    real = lists.sources
    monkeypatch.setattr(lists, "sources", lambda c: {"binance-spot": ("COINBUSDT", 1), "coinbase": ("COINB-USD", 1)}
                        if c == "COINB" else real(c))
    one = lists.source
    monkeypatch.setattr(lists, "source", lambda c, v: lists.sources(c).get(v) if c == "COINB" else one(c, v))
    hosts = []

    def recorded(req, *a, **k):
        url = req if isinstance(req, str) else req.full_url
        hosts.append(url.split("/")[2])
        raise OSError("sealed")
    monkeypatch.setattr(urllib.request, "urlopen", recorded)
    files = s.site()
    #: COINB's own trade page (Vincent, 2026-10-16: NO MARKET PAGE — every link opens the concerned trade's)
    coinb = next(f for f in mpages.rec_fiches(s.tn.sc.root, s.tn.sc.approval, s.tn.sc.t * 1000)
                if f["instrument"] == "COINB")
    page = files[ui.file_of(ui.page_href(coinb))]
    assert 'data-sk="cvd" data-pair="COINBUSDT"' in page
    assert 'data-books="binance-spot:COINBUSDT coinbase:COINB-USD"' in page
    assert live.asked(s.tn.sc.root) and "COINB" in live.asked(s.tn.sc.root)
    assert not [x for x in hosts if "binance" in x or "coinbase" in x], hosts
    assert set(hosts) <= {"api.hyperliquid-testnet.xyz"}, hosts


def test_the_tops_read_each_version_and_each_market_s_candles_once(tmp_path, monkeypatch):
    """Ended recommendations accumulate: their tops read one version per (strategy, version) and one kept close
    per market, whatever their number — the same tops as one read each."""
    from openinterests.research.momentum_breakout import chart
    from openinterests.research.strategies import store, trade_top
    recs = [{"plan_id": f"p{i}", "instrument": ("BTC", "ETH")[i % 2], "rec_signal": {"verdicts": []},
             "strategy": {"id": "s", "version": 1 + i % 2}} for i in range(6)]
    loads, closes = [], []
    monkeypatch.setattr(store, "load", lambda root, i, v: loads.append((i, v)) or {"selection": {
        "universe": {"notional_24h_floor": "1"}, "criteria": []}})
    monkeypatch.setattr(chart, "kept_close", lambda root, c: closes.append(c) or NOW - 3_600_000)
    got = trade_top.tops(tmp_path, recs, now_ms=NOW, capture=None)
    assert sorted(loads) == [("s", 1), ("s", 2)] and sorted(closes) == ["BTC", "ETH"]
    assert len(got) == 6 and got["p0"] == got["p2"]


# -- a market's first render shows its spot values (Vincent, 2026-10-14: « — not read » refused) -------------------

def _engine_script():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "se_cost", Path(__file__).resolve().parents[1] / "scripts" / "machine" / "strategies_engine.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_a_new_recommendation_s_market_is_read_when_it_is_written_and_its_first_render_shows_it(tmp_path):
    """THE WARM PATH: the engine's pass writes a recommendation on AVAX and reads AVAX's spot values right then;
    its first render finds them in the cache and reads no venue."""
    from tests import test_strategies_engine as tse
    from tests.test_spot_live_reads import binance_book, coinbase_book, kline
    store_root = tse.root.__wrapped__(tmp_path)
    tse.copy_of_momentum(store_root)
    calls, close = [], tse.NOW // 14_400_000 * 14_400_000

    def fake(calls):
        def get(url):
            calls.append(url)
            return ([kline(close - (7 - i) * 14_400_000, 100, 40) for i in range(7)] if "klines" in url
                    else binance_book() if "depth" in url else coinbase_book())
        return get
    se = _engine_script()
    assert se.main([], {"OI_MOMENTUM_DIR": str(store_root)}, clock=lambda: tse.NOW / 1000, read=tse.read,
                   contexts=tse.contexts, oi_at=tse.oi_at, pacer=object(), spot_get=fake(calls)) == 0
    [r] = tse.engine.recommendations(store_root)
    assert r["instrument"] == "AVAX" and any("AVAXUSDT" in u for u in calls)
    got = live.cached(store_root, ["AVAX"])
    assert got["AVAX"]["cvd"] is not None and got["AVAX"]["book"] is not None


def test_a_pass_with_no_new_recommendation_reads_no_venue(tmp_path):
    from tests import test_strategies_engine as tse
    store_root = tse.root.__wrapped__(tmp_path)
    se = _engine_script()
    assert se.main([], {"OI_MOMENTUM_DIR": str(store_root)}, clock=lambda: tse.NOW / 1000, read=tse.read,
                   contexts=tse.contexts, oi_at=tse.oi_at, pacer=object(), spot_get=_never) == 0
