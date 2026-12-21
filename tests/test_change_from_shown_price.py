"""A MARKET'S CHANGE IS THE CHANGE OF THE PRICE SHOWN BESIDE IT (defect served on 2026-12-21, openinterests-reviews
107-app-pages, DEFECT-CHANGE-LAG.md): computed on closed hourly candles by a pass that goes round the markets in up to an
hour, it was one to three hours behind the price — xyz:INTC read −0.12 % while it was up 1 %, ONDO, down 19 %, was absent
from Losers. 24h is the price shown against Hyperliquid's previous day price; 1h, 4h and 7d against the kept capture that
window earlier; an earlier price not read, or a split between the two, is no change at all."""
from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from openinterests.app import asset_page, columns, home_page, market_data, ui
from openinterests.ideas import trade_ideas
from openinterests.market import capture, markets_facts as mf, metrics

H = 3_600_000
#: 2026-12-21 22:17 UTC, a capture; the hourly pass valued the markets at 21:40, on candles closed at 21:00
T = 1_797_891_420_000
PASS = T - 37 * 60_000
INTC, ONDO, NEW = "xyz:INTC", "ONDO", "xyz:NEW"


def ctx(mark, oi="1000000"):
    return [oi, mark, mark, "0.0000125", "50000000"]


def cap(marks: dict, prev: dict, t=T) -> dict:
    return {"t_ms": t, "ctx": {c: ctx(m) for c, m in marks.items()}, "prev_day": prev, "categories": {}}


#: AS SERVED: the pass says INTC down (its last close 2 hours back) while the price shown is up on the day before;
#: ONDO was not valued by the pass
CAP = cap({INTC: "101.05", ONDO: "0.81"}, {INTC: "100", ONDO: "1"})
BASES = {"1h": {INTC: ctx("100.5"), ONDO: ctx("0.9")}, "4h": {INTC: ctx("102")}, "24h": {INTC: ctx("99")},
         "7d": {INTC: ctx("80"), ONDO: ctx("1.2")}}
EXTRA = {"t_ms": PASS, "at": {INTC: PASS}, "markets": {
    INTC: {"price_change": {"1h": "-0.4", "4h": "-0.3", "24h": "-0.12", "7d": "20"}, "volume_change": {"24h": "5"}}}}


def table(c=CAP, bases=BASES, extra=EXTRA, now=T + 60_000, **k):
    return columns.facts(c, bases, extra, now_ms=now, **k)


def test_the_change_is_the_price_shown_against_the_price_each_window_before():
    got = table()
    #: 24h: the previous day price, never the capture of 24 hours before (99) nor the pass's −0.12
    assert got[INTC]["price_change"] == {"1h": (D("101.05") / D("100.5") - 1) * 100, "4h": (D("101.05") / 102 - 1) * 100,
                                         "24h": D("1.05"), "7d": (D("101.05") / 80 - 1) * 100}
    #: a market the pass did not value has its change; the window whose earlier price is missing has none
    assert got[ONDO]["price_change"]["24h"] == D(-19) and got[ONDO]["price_change"]["4h"] is None
    #: the pass's other figures are untouched
    assert got[INTC]["volume_change"]["24h"] == D(5)


def test_an_earlier_price_not_read_is_no_change_never_the_hourly_figure():
    got = table(cap({INTC: "101.05"}, {}), {})[INTC]
    assert got["price_change"] == dict.fromkeys(("1h", "4h", "24h", "7d"))
    row = ui.search_rows(cap({INTC: "101.05"}, {}), bases={}, extra=EXTRA, now_ms=T + 60_000)["rows"][0]
    assert row["d"] == "—"


def test_a_late_capture_gives_no_change():
    got = table(now=T + columns.CAPTURE_STALE_MS + 60_000)[INTC]
    assert columns.value(got, "price_change", "24h") is None and columns.value(got, "price_change", "1h") is None


def test_losers_and_gainers_rank_the_change_shown():
    spec = {"metric": "price_change", "window": "24h", "where": [{"metric": "price_change", "op": "below", "v": ["0"]}]}
    page = columns.board(CAP, bases=BASES, extra=EXTRA, now_ms=T + 60_000,
                         config=dict(columns.default(), view="movers", scope={"tf": "24h", "types": [], "where": []}))
    gainers = page.split('data-col="0"')[1].split('data-col="1"')[0]
    losers = page.split('data-col="1"')[1].split('data-col="2"')[0]
    assert "INTC" in gainers and "INTC" not in losers and "ONDO" in losers
    assert columns.value(table()[ONDO], spec["metric"], spec["window"]) == D(-19)


def test_every_surface_says_the_same_change():
    f, want = table()[INTC], "+1.05%"
    search = {r["c"]: r for r in ui.search_rows(CAP, bases=BASES, extra=EXTRA, now_ms=T + 60_000)["rows"]}
    tape = {r["c"]: r for g in ui.tape_rows(CAP, bases=BASES, extra=EXTRA, now_ms=T + 60_000)["groups"] for r in g}
    assert tape[INTC]["d"] == want and tape[ONDO]["d"] == "−19.00%"
    shown = columns.value_text("price_change", f["price_change"]["24h"])
    assert search[INTC]["t"] == "pos" and shown in asset_page.head(INTC, f)
    assert home_page._figure(f, "price_change", "24h")[0] == shown
    assert market_data._text(f, "price_change", "24h") == shown


def test_the_earlier_prices_are_the_kept_captures_already_read(tmp_path):
    for back, mark in ((168 * H, "80"), (24 * H, "99"), (4 * H, "102"), (H, "100.5")):
        capture.append(tmp_path, cap({INTC: mark}, {}, T - back + 4 * 60_000))
    #: a capture 14 minutes off its window is not that window's
    capture.append(tmp_path, cap({ONDO: "5"}, {}, T - 4 * H - 14 * 60_000))
    capture.append(tmp_path, CAP)
    got = table(CAP, columns.bases(tmp_path, CAP))
    assert got[INTC]["price_change"] == table()[INTC]["price_change"]
    assert got[ONDO]["price_change"]["4h"] is None


# -- a strategy's conditions keep the closed hours -------------------------------------------------------------------

def test_a_strategy_s_conditions_keep_the_closed_hours_figure():
    rows = trade_ideas.Rows(latest=lambda t: CAP, bases_at=lambda t: BASES)
    row = rows.row(INTC, EXTRA["markets"][INTC], T + 60_000)
    assert row["price_change"]["24h"] == D("-0.12") and row["price_change"]["1h"] == D("-0.4")
    assert {k: v for k, v in row.items() if k != "price_change"} == {
        k: v for k, v in columns.facts(CAP, BASES, {"markets": EXTRA["markets"], "at": {INTC: T}},
                                       now_ms=T + 60_000)[INTC].items() if k != "price_change"}


# -- a split is no move ----------------------------------------------------------------------------------------------

M = 60_000
HOUR = T // H * H


def kept(root, coin, marks, *, first=HOUR, every=5 * M, prev="100") -> list:
    """The captures of `coin`, one every 5 minutes, written as the service writes them; their instants."""
    at = [first + k * every for k in range(len(marks))]
    for t, mark in zip(at, marks):
        capture.append(root, cap({coin: str(mark)}, {coin: prev}, t))
    return at


def shown(root, coin, now, row=None, at=None):
    """What a page shows at `now` on the kept captures, the pass having valued `coin` at `at`."""
    c = capture.latest(root, now_ms=now)
    extra = None if row is None else {"markets": {coin: row}, "at": {coin: at or now}}
    return columns.facts(c, columns.bases(root, c), extra, now_ms=now)[coin]["price_change"]


@pytest.mark.parametrize("after", ["50.2", "49", "52", "33.4", "12.5", "199"])
def test_a_price_that_steps_as_a_split_is_unread_until_the_pass_reads_the_hour(tmp_path, after):
    """2-for-1 with its drift, 3-for-1, 8-for-1 (xyz:SNDK), a reverse split: one step between two captures."""
    marks = [100] * 14 + [after] * 20
    at = kept(tmp_path, "xyz:ABC", marks)
    step = at[14]                                                                     # 10 minutes into the next hour
    before = {"price_change": {"24h": "0"}, "hours_to": {"": str(HOUR + H)}}          # the pass, on the hour before
    assert shown(tmp_path, "xyz:ABC", at[13], before)["24h"] == 0
    for now in (step, step + 40 * M):
        for row, t in ((before, now), (before, now - 5 * H), (None, None)):           # fresh, stale, absent
            got = shown(tmp_path, "xyz:ABC", now, row, t)
            assert got["24h"] is None and got["1h"] is None
    #: an hour and ten minutes on, the 1h change is on the new scale alone; 24h still crosses the step
    late = shown(tmp_path, "xyz:ABC", step + 75 * M, before)
    assert late["1h"] == 0 and late["24h"] is None
    #: THE PASS HAS READ THE HOUR: a split, it says so and the window stays unread; no split, the move is shown
    read = {"hours_to": {"": str(HOUR + 2 * H)}}
    assert shown(tmp_path, "xyz:ABC", at[-1], dict(read, split_ms={"": str(HOUR + H)}))["24h"] is None
    assert shown(tmp_path, "xyz:ABC", at[-1], read)["24h"] == D(after) - 100


#: PARA:ANSEM, 2026-11-24, HYPERLIQUID'S 5M CLOSES FROM 08:45 TO 10:40 UTC (candleSnapshot, read on 2026-12-22): its fall
#: is no slope, ÷1.79 in the five minutes to 09:00, then up to 1.2 times each five minutes
ANSEM = ("0.036478 0.036478 0.020424 0.0211 0.0177 0.01652 0.018877 0.01836 0.015173 0.017939 0.018655 0.0199 0.01926 "
         "0.01855 0.02032 0.0193 0.02416 0.02184 0.02175 0.021121 0.021043 0.021168 0.02226").split()


def test_a_real_fall_stays_shown_while_it_happens(tmp_path):
    first = HOUR + 45 * M
    kept(tmp_path, "para:ANSEM", ["0.036478"] * 13, first=first - 65 * M, prev="0.0366")
    at = kept(tmp_path, "para:ANSEM", ANSEM, first=first, prev="0.0366")
    pass_ = {"price_change": {"1h": "-0.1"}, "hours_to": {"": str(HOUR)}}
    for i, now in enumerate(at):
        for row, t in ((pass_, now), (pass_, now - 5 * H), (None, None)):
            got = shown(tmp_path, "para:ANSEM", now, row, t)
            assert got["24h"] == (D(ANSEM[i]) / D("0.0366") - 1) * 100
            back = now - H
            was = D(ANSEM[at.index(back)]) if back in at else D("0.036478")
            assert got["1h"] == (D(ANSEM[i]) / was - 1) * 100


def test_a_market_halted_around_its_split_is_compared_with_its_last_price(tmp_path):
    """xyz:SNDK, 8-for-1: its last trade at 753.69 on 2026-11-19 21:15 UTC, none for four hours, then 92.583 at 01:00
    (candleSnapshot, read on 2026-12-22), whether the captures of the halt held the market or not."""
    for name, halted in (("held", {"xyz:SNDK": "753.69"}), ("away", {})):
        root = tmp_path / name
        capture.append(root, cap({"xyz:SNDK": "753.69", "BTC": "1"}, {}, HOUR))
        for k in range(1, 48):
            capture.append(root, cap({"BTC": "1", **halted}, {}, HOUR + k * 5 * M))
        back = HOUR + 4 * H
        capture.append(root, cap({"xyz:SNDK": "92.583", "BTC": "1"}, {"xyz:SNDK": "750"}, back))
        c = capture.latest(root, now_ms=back)
        assert c["steps"] == {"xyz:SNDK": back} and "away" not in c
        assert set(shown(root, "xyz:SNDK", back).values()) == {None}


def test_a_step_is_judged_between_neighbours_on_a_deployer_s_market_alone(tmp_path):
    #: a first-DEX market never splits; two captures further apart than a missed one say nothing
    kept(tmp_path / "a", "BTC", [100, 40])
    kept(tmp_path / "b", "xyz:ABC", [100, 40], every=20 * M)
    for root, coin in (("a", "BTC"), ("b", "xyz:ABC")):
        c = capture.latest(tmp_path / root, now_ms=T + H)
        assert "steps" not in c and shown(tmp_path / root, coin, c["t_ms"])["24h"] == -60
    #: one capture missed: still neighbours; forgotten once no window reaches it
    at = kept(tmp_path / "c", "xyz:ABC", [100, 40, 40], every=10 * M)
    assert capture.latest(tmp_path / "c", now_ms=at[-1])["steps"] == {"xyz:ABC": at[1]}
    capture.append(tmp_path / "c", cap({"xyz:ABC": "40"}, {}, at[1] + 8 * 24 * H))
    assert "steps" not in capture.latest(tmp_path / "c", now_ms=at[1] + 8 * 24 * H)


def test_a_split_the_pass_saw_leaves_the_windows_across_it_unread_whatever_its_ratio():
    """Once the pass has read it on the candles, it says its hour: the windows after it are read, those across are not."""
    split = T // H * H - 6 * H
    c = cap({"xyz:ABC": "68"}, {"xyz:ABC": "100"})
    bases = {"1h": {"xyz:ABC": ctx("67")}, "4h": {"xyz:ABC": ctx("66")}, "7d": {"xyz:ABC": ctx("98")}}
    extra = {"at": {"xyz:ABC": PASS}, "markets": {"xyz:ABC": {"split_ms": {"": str(split)}}}}
    for at in (PASS, T - 5 * H):            # the pass itself late: its figures age, the hour of a split does not
        got = table(c, bases, dict(extra, at={"xyz:ABC": at}))["xyz:ABC"]["price_change"]
        assert got["24h"] is None and got["7d"] is None
        assert got["1h"] is not None and got["4h"] is not None
    #: a price read inside the split's hour could be on either side of it
    inside = {"at": {"xyz:ABC": PASS}, "markets": {"xyz:ABC": {"split_ms": {"": str(T // H * H - 4 * H)}}}}
    assert table(c, bases, inside)["xyz:ABC"]["price_change"]["4h"] is None


def test_the_pass_says_the_hour_of_a_split():
    end = T // H * H
    hours = [{"t": end - k * H, **{x: D("753.69" if k > 5 else "92.58") for x in "ohlc"}, "v": D(1)}
             for k in range(200, 0, -1)]
    from openinterests.ideas.strategies import evaluate as ev
    r = ev.Reading(coin="xyz:SNDK", signal_candle_ms=end - 4 * H, at_ms=T, daily="not read", four_hours="not read",
                   candles={"1h": hours}, closed_at_ms=end)
    got, _ = mf.facts_of(r)
    assert got["hours_to"] == {"": str(end)}
    assert got["split_ms"] == {"": str(end - 5 * H)} and "24h" not in got.get("price_change", {})
    json.dumps(got)
    whole, _ = mf.facts_of(ev.Reading(coin="xyz:SNDK", signal_candle_ms=end - 4 * H, at_ms=T, daily="not read",
                                      four_hours="not read", candles={"1h": hours[-5:]}, closed_at_ms=end))
    assert "split_ms" not in whole


def test_the_change_s_sheet_says_what_it_measures():
    x = metrics.REGISTRY["price_change"]
    assert (x["sheet"], x["freq"]) == ("Price change over the period.", metrics.CAPTURE)
