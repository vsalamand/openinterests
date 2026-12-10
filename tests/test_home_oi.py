"""THE HOME'S OPEN INTEREST (framing 90-home-watchlist, lot 3, validated by Vincent on 2026-12-09; levels in dollars, his
comment of 2026-12-09): per hour and per family, the sum of the closes the fold keeps (the asset page's own); a market
without family in Total only; a row summed is never written again; the capture never fails because of the Home."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam of the desk's scene

from openinterests.market import capture as cap
from openinterests.market import home_oi
from openinterests.market import kept_series as ks

H = 3_600_000
DAY = 24 * H
MIN = 60_000
CATS = {"BTC": "crypto", "ETH": "crypto", "xyz:NVDA": "stocks", "xyz:GOLD": "commodities"}


def ms(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp() * 1000)


def put(root, t_ms: int, **coins):
    """One capture: each coin `(contracts, mark)`; `xyz_NVDA` stands for `xyz:NVDA`, `zz_NEW` for `zz:NEW`."""
    ctx = {c.replace("xyz_", "xyz:").replace("zz_", "zz:"): [str(oi), str(m), str(m), "0.00001", "1000"]
           for c, (oi, m) in coins.items()}
    cap.append(root, {"t_ms": t_ms, "source": cap.SOURCE, "categories": CATS, "ctx": ctx})


def folded(root, now_ms: int) -> None:
    while ks.fold(root, now_ms=now_ms):
        pass


@pytest.fixture(autouse=True)
def _capture_alone(tmp_path, monkeypatch):
    """The capture's own hours: the repository's history before it (lot 5) left aside, but in the test that writes one."""
    monkeypatch.setattr(home_oi, "HISTORY", tmp_path / "no-history.csv")


def test_the_history_before_the_capture_and_the_capture_make_one_series_and_a_gap_stays_empty(tmp_path, monkeypatch):
    """Lot 5 (framing `90-home-watchlist/LOT5.md`): the history file's rows before the capture's first hour, never one of
    its hours again; the months without data no row, a break in every line (never zero, never a line across)."""
    from openinterests.app import home_page
    start = ms("2026-12-01T00:00:00")
    for k in range(48):
        put(tmp_path, start + k * H + MIN, BTC=(k + 1, 1))
    now = start + 48 * H - MIN
    folded(tmp_path, now)
    home_oi.keep(tmp_path, categories=CATS)
    home_oi.now(tmp_path, t_ms=now, categories=CATS)
    first, last = ms("2026-06-10T00:00:00"), ms("2026-07-31T20:00:00")
    history = tmp_path / "history.csv"
    hours = list(range(first, last + 1, 4 * H)) + [start, start + 4 * H]        # two hours the capture holds
    #: THE FIRST DAY WITHOUT ITS HIP-3 MARKETS: TradFi empty, served None (unknown, never 0); Total, the markets known
    history.write_text("hour,Total,Crypto,TradFi,BTC\n" + "".join(
        f"{t},9,9,,7\n" if t < first + DAY else f"{t},9,9,0,7\n" for t in hours))
    monkeypatch.setattr(home_oi, "HISTORY", history)
    got = home_oi.window(tmp_path, "All")
    t, btc = got["t"], got["usd"]["BTC"]
    assert t == sorted(set(t)) and got["first"] == first and got["step"] == 4 * H
    assert got["history"] == [last, start] and got["partial"] == [first, first + DAY - 4 * H]
    assert got["usd"]["TradFi"][:7] == [None] * 6 + [0] and got["usd"]["Total"][:7] == [9] * 7 and btc[0] == 7
    kept =[x for x, v in zip(t, btc) if v is not None]
    assert [x for x in kept if x < start] == list(range(first, last + 1, 4 * H))
    assert [v for x, v in zip(t, btc) if x >= start and v is not None][:2] == [4, 8]    # the capture's, not the file's
    hole = [k for k, x in enumerate(t) if last < x < start + 3 * H]
    assert [t[k] for k in hole] == list(range(last + 4 * H, start + 3 * H, 4 * H))       # its width kept, step by step
    assert all(got["usd"][f][k] is None for f in home_oi.FAMILIES for k in hole)
    #: A PERIOD WHOSE START THE DATA REACH: 24H (the capture), 180D (the history from 10 Jun), All; 7D, 30D and 90D start
    #: in the gap (never two days of capture stretched over them); 1Y before the history
    on = home_page.enabled(got)
    assert [p for p, x in on.items() if x] == ["24H", "180D", "All"]


def test_an_hour_the_history_cannot_price_hip3_keeps_a_total_of_every_market_it_knows():
    """Lot 5, Vincent's words of 2026-12-09 (« tu fais le total du reste »): from HIP-3's start until Ironflow's first
    HIP-3 row, Total is the sum of the markets Ironflow has, the first dex; TradFi unknown, None (never 0)."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "home_oi_history", Path(__file__).resolve().parents[1] / "scripts" / "home_oi_history.py")
    hist = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hist)
    before, after = hist.HIP3_FROM - 4 * H, hist.HIP3_FROM + 4 * H
    found = [(before, "BTC", 1, 100.0), (before, "ETH", 1, 50.0), (after, "BTC", 1, 110.0), (after, "ETH", 1, 40.0),
             (after + 4 * H, "BTC", 1, 120.0), (after + 4 * H, "xyz:NVDA", 2, 30.0)]
    got, unpriced = hist.sums(found, CATS, prices=None)
    assert got[before] == {"Total": 150.0, "Crypto": 150.0, "TradFi": 0.0, "BTC": 100.0}
    assert got[after] == {"Total": 150.0, "Crypto": 150.0, "TradFi": None, "BTC": 110.0}
    assert got[after + 4 * H] == {"Total": 150.0, "Crypto": 120.0, "TradFi": 30.0, "BTC": 120.0} and not unpriced
    assert hist.line(after, got[after]) == f"{after},150,150,,110"


def test_each_hour_holds_the_sum_of_the_asset_pages_closes_per_family(tmp_path):
    t = ms("2026-12-07T10:00:00")
    #: TWO CAPTURES IN 10:00 (its close the last), ONE IN 11:00; `zz:NEW`, a market with no family, counts in Total
    put(tmp_path, t + 5 * MIN, BTC=(10, 100), ETH=(50, 4), xyz_NVDA=(30, 2), zz_NEW=(1, 1))
    put(tmp_path, t + 50 * MIN, BTC=(12, 110), ETH=(50, 5), xyz_NVDA=(40, 2), xyz_GOLD=(2, 10))
    put(tmp_path, t + H + 5 * MIN, BTC=(20, 200), ETH=(60, 5), xyz_NVDA=(40, 3), xyz_GOLD=(2, 20))
    now = t + H + 6 * MIN
    folded(tmp_path, now)
    assert home_oi.keep(tmp_path, categories=CATS) == 1             # from the fold's first row, 10:00
    closes = {c: ks.open_interest(tmp_path, c, "1h", start_ms=t, now_ms=now)["oi"][0][4]
              for c in ("BTC", "ETH", "xyz:NVDA", "xyz:GOLD", "zz:NEW")}
    assert closes == {"BTC": 1320, "ETH": 250, "xyz:NVDA": 80, "xyz:GOLD": 20, "zz:NEW": 1}
    home_oi.now(tmp_path, t_ms=now, categories=CATS)
    got = home_oi.window(tmp_path, "24H")
    i = got["t"].index(t)
    assert got["usd"]["Total"][i] == sum(closes.values())
    assert got["usd"]["Crypto"][i] == 1320 + 250 and got["usd"]["TradFi"][i] == 80 + 20
    assert got["usd"]["BTC"][i] == 1320
    #: THE HOUR STILL OPEN LAST: its closes so far (11:05)
    assert got["t"][-1] == now and got["usd"]["Total"][-1] == 20 * 200 + 60 * 5 + 40 * 3 + 2 * 20
    assert got["usd"]["TradFi"][-1] == 40 * 3 + 2 * 20 and got["usd"]["BTC"][-1] == 4000


def test_a_row_summed_is_never_written_again_and_a_gap_stays_a_gap(tmp_path):
    t = ms("2026-12-07T00:00:00")
    put(tmp_path, t + MIN, BTC=(1, 10))
    put(tmp_path, t + 2 * H + MIN, BTC=(3, 10))         # no capture in 01:00
    folded(tmp_path, t + 3 * H + MIN)
    assert home_oi.keep(tmp_path, categories=CATS) == 3
    path = tmp_path / "series" / "home" / "2026.csv"
    before = path.read_text()
    assert [int(x.split(",")[0]) for x in before.splitlines()] == [t, t + 2 * H]
    assert home_oi.keep(tmp_path, categories=CATS) == 0
    put(tmp_path, t + 3 * H + 2 * MIN, BTC=(4, 10))
    folded(tmp_path, t + 4 * H + MIN)
    assert home_oi.keep(tmp_path, categories=CATS) == 1
    assert path.read_text() == before + f"{t + 3 * H},40,40,0,40\n"


def test_a_first_run_sums_the_fold_s_whole_history_a_week_at_a_time(tmp_path):
    first = ms("2026-12-01T00:00:00")
    for k in range(9 * 24):
        put(tmp_path, first + k * H + MIN, BTC=(k + 1, 2), xyz_NVDA=(1, 3))
    now = first + 9 * DAY + MIN
    folded(tmp_path, now)
    assert [home_oi.keep(tmp_path, categories=CATS) for _ in range(3)] == [168, 48, 0]
    home_oi.now(tmp_path, t_ms=now, categories=CATS)
    got = home_oi.window(tmp_path, "All")
    assert got["first"] == first and got["t"][0] == first and got["step"] == H and len(got["t"]) == 9 * 24 + 1
    assert got["usd"]["BTC"][0] == 2 and got["usd"]["TradFi"][0] == 3 and got["usd"]["Total"][215] == 216 * 2 + 3


def test_a_capture_whose_categories_are_unread_sums_no_hour(tmp_path):
    t = ms("2026-12-07T10:00:00")
    put(tmp_path, t + MIN, BTC=(1, 10), xyz_NVDA=(1, 5))
    folded(tmp_path, t + H + MIN)
    assert home_oi.run(tmp_path, capture={"t_ms": t + H + MIN, "categories": {}}) == 0
    assert not (tmp_path / "series" / "home" / "2026.csv").exists()
    assert home_oi.run(tmp_path, capture={"t_ms": t + H + 2 * MIN, "categories": CATS}) == 1
    assert (tmp_path / "series" / "home" / "2026.csv").read_text() == f"{t},15,10,5,10\n"


def test_a_capture_whose_categories_are_unread_leaves_the_open_hour_s_sums_as_they_were(tmp_path):
    """UNKNOWN IS NEVER FLAT: a capture without categories writes no `now.json`; the API never serves a TradFi 0 from
    it, the last sums written stay its last point."""
    t = ms("2026-12-07T10:00:00")
    put(tmp_path, t + MIN, BTC=(1, 10), xyz_NVDA=(1, 5))
    folded(tmp_path, t + 2 * MIN)
    home_oi.run(tmp_path, capture={"t_ms": t + 2 * MIN, "categories": CATS})
    path = tmp_path / "series" / "home" / "now.json"
    before = path.read_text()
    put(tmp_path, t + 7 * MIN, BTC=(1, 10), xyz_NVDA=(2, 5))
    folded(tmp_path, t + 8 * MIN)
    home_oi.run(tmp_path, capture={"t_ms": t + 8 * MIN, "categories": {}})
    assert path.read_text() == before
    got = home_oi.window(tmp_path, "24H")
    assert got["t"] == [t + 2 * MIN] and got["usd"]["TradFi"] == [5] and got["usd"]["Total"] == [15]


def test_a_market_s_closes_are_read_from_its_file_s_end_however_long_it_is(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("".join(f"{k * H},1,1,1,{k}\n" for k in range(20_000)) + "999")    # a last line being written
    assert home_oi._closes(path, 19_990 * H, 19_999 * H) == {k * H: k for k in range(19_990, 20_000)}
    assert home_oi._closes(path, 5 * H, 7 * H) == {5 * H: 5, 6 * H: 6, 7 * H: 7}
    assert home_oi._closes(tmp_path / "none.csv", 0, H) == {}


def test_a_period_serves_its_first_hour_then_each_step_s_last_value(tmp_path):
    start = ms("2026-12-01T00:00:00")
    for k in range(48):
        put(tmp_path, start + k * H + MIN, BTC=(k + 1, 1))
    now = start + 48 * H - MIN
    folded(tmp_path, now)
    home_oi.keep(tmp_path, categories=CATS)
    home_oi.now(tmp_path, t_ms=now, categories=CATS)
    day = home_oi.window(tmp_path, "24H")
    assert day["step"] == H and day["first"] == start
    assert day["t"][0] == start + 24 * H and day["t"][-1] == now and len(day["t"]) == 24
    year = home_oi.window(tmp_path, "1Y")
    assert year["step"] == DAY and year["t"] == [start, start + 23 * H, now]     # each day's last value
    assert home_oi.window(tmp_path, "nonsense")["w"] == "All"
    assert home_oi.window(tmp_path / "none", "7D") == {}


def test_the_capture_never_fails_because_of_the_home(tmp_path, monkeypatch):
    """The Home's sums fail (a full disk): the capture is written, the script ends 0."""
    from tests.test_kept_series import script
    from tests.test_momentum_capture import _fake_time, first_market_only

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(home_oi, "run", boom)
    clock, sleep, _slept = _fake_time()
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=first_market_only(), clock=clock, sleep=sleep) == 0
    assert list(tmp_path.glob(f"{cap.PREFIX}*{cap.SUFFIX}"))


def test_the_capture_sums_the_home_s_hours_after_its_fold(tmp_path):
    from tests.test_kept_series import script
    from tests.test_momentum_capture import NOON_MS, _fake_time, first_market_only
    for k in range(3):
        put(tmp_path, NOON_MS - (3 - k) * H + MIN, BTC=(10 + k, 2))
    clock, sleep, _slept = _fake_time()
    hl = first_market_only()

    def post(body):
        return [["BTC", "crypto"]] if body["type"] == "perpCategories" else hl(body)
    assert script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=post, clock=clock, sleep=sleep) == 0
    rows = (tmp_path / "series" / "home" / f"{home_oi._year(NOON_MS)}.csv").read_text().splitlines()
    assert [r.split(",")[:2] for r in rows[-3:]] == [[str(NOON_MS - (3 - k) * H), str((10 + k) * 2)] for k in range(3)]
    assert json.loads((tmp_path / "series" / "home" / "now.json").read_text())["t_ms"] >= NOON_MS


def test_the_desk_serves_the_home_s_open_interest_to_anyone(tmp_path, sdk_types):
    """`/api/home/oi`: the market's, for anyone, read from the files the capture keeps, nothing from the network."""
    from openinterests.account.request import MARKET
    from openinterests.app import web_decide
    from tests.test_asset_page import scene
    assert web_decide.ROUTES[("GET", web_decide.HOME_OI_PATH)] == MARKET
    s = scene(tmp_path)
    root = s.desk.service._momentum
    assert s.desk.home_oi("7D") == {}
    t = s.now_ms() - MIN
    ks.fold(root, now_ms=t)
    home_oi.run(root, capture={"t_ms": t, "categories": {"AVAX": "crypto"}})
    got = s.desk.home_oi("7D")
    assert got["w"] == "7D" and got["t"] == [t] and got["usd"]["Total"][0] > 0
    assert got["usd"]["Crypto"] == got["usd"]["Total"]


@pytest.mark.parametrize("coin,cats,want", [("BTC", {}, ("Total", "Crypto", "BTC")), ("ETH", {}, ("Total", "Crypto")),
                                            ("xyz:NVDA", {"xyz:NVDA": "stocks"}, ("Total", "TradFi")),
                                            ("xyz:EUR", {"xyz:EUR": "fx"}, ("Total", "TradFi")),
                                            ("km:NEW", {}, ("Total",))])
def test_a_market_counts_in_its_families(coin, cats, want):
    assert home_oi.families(coin, cats) == want


def test_a_fold_file_names_its_market():
    assert home_oi._market("xyz_NVDA", CATS) == "xyz:NVDA" and home_oi._market("BTC", CATS) == "BTC"
