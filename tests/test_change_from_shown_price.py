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
from openinterests.market.series_break import crosses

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

def test_a_split_no_pass_has_seen_yet_never_shows_as_a_move():
    """xyz:SNDK, 2026-11-20: 753.69, then 92.58. Hyperliquid's previous day price of that hour was not recorded: held to
    the same rule whether it is adjusted or not."""
    c = cap({"xyz:SNDK": "92.58"}, {"xyz:SNDK": "750"})
    before = {w: {"xyz:SNDK": ctx("753.69")} for w in columns.WINDOW_MS}
    said = {"t_ms": PASS, "at": {"xyz:SNDK": PASS},
            "markets": {"xyz:SNDK": {"price_change": {"1h": "0.2", "4h": "1", "24h": "2", "7d": "9"}}}}
    for extra in (None, said):
        assert set(table(c, before, extra)["xyz:SNDK"]["price_change"].values()) == {None}
    #: the previous day price adjusted by Hyperliquid: its change is read, the kept captures' are not
    adjusted = table(cap({"xyz:SNDK": "92.58"}, {"xyz:SNDK": "90"}), before, said)["xyz:SNDK"]["price_change"]
    assert adjusted["24h"] is not None and adjusted["7d"] is None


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
    assert got["split_ms"] == {"": str(end - 5 * H)} and "24h" not in got.get("price_change", {})
    json.dumps(got)
    whole, _ = mf.facts_of(ev.Reading(coin="xyz:SNDK", signal_candle_ms=end - 4 * H, at_ms=T, daily="not read",
                                      four_hours="not read", candles={"1h": hours[-5:]}, closed_at_ms=end))
    assert "split_ms" not in whole


def test_no_market_of_the_real_capture_loses_a_true_figure_to_the_split_rule():
    """178 deployers' markets on 2026-11-30, no split unseen that day: every change the closed candles read is shown, the
    largest gap between the two being 1.13 (xyz:SHAZ, 1h) under the threshold of 1.25."""
    from tests import home_scene
    capture_, bases, doc = home_scene.real()
    got = columns.facts(capture_, bases, doc, now_ms=capture_["t_ms"])
    lost = [(c, w) for c, f in got.items() if ":" in c for w, x in f["price_change"].items()
            if x is None and ((doc["markets"].get(c) or {}).get("price_change") or {}).get(w) is not None]
    assert lost == [] and sum(":" in c for c in got) == 178


def test_the_change_s_sheet_says_what_it_measures():
    x = metrics.REGISTRY["price_change"]
    assert (x["sheet"], x["freq"]) == ("Price change over the period.", metrics.CAPTURE)


@pytest.mark.parametrize("coin, now, before, closed, want", [
    ("xyz:SNDK", "92.58", "753.69", None, True), ("xyz:SNDK", "92.58", "753.69", "2", True),
    #: para:ANSEM, 7 days to 2026-11-30 (the real capture kept in the tests): a move its whole candles say too
    ("para:ANSEM", "42.3", "100", "-59.1", False), ("para:ANSEM", "42.3", "100", None, True),
    #: a 2-for-1 and a 3-for-2 before the pass reads their candle, the price drifting either way in the hour (review of
    #: 0c9cf295): 100 to 50.2 showed as −49.8 %
    ("xyz:ABC", "50.2", "100", "0.3", True), ("xyz:ABC", "46", "100", "0.3", True), ("xyz:ABC", "58", "100", "0.3", True),
    ("xyz:ABC", "66.7", "100", "0.3", True), ("xyz:ABC", "61", "100", None, True), ("xyz:ABC", "74", "100", "-1", True),
    #: a reverse split
    ("xyz:ABC", "196", "100", "0.3", True), ("xyz:ABC", "148", "100", None, True),
    #: a 3-for-2 after a week up 20 %: −20 % is no move either
    ("xyz:ABC", "80", "100", "20", True),
    #: the same sizes, moves the closed candles say: shown
    ("xyz:ABC", "50.2", "100", "-48", False), ("xyz:ABC", "66.7", "100", "-30", False),
    ("xyz:ABC", "148", "100", "41", False),
    #: a first-DEX market does not split: WLFI −70 % in 7 days is a move
    ("WLFI", "29.8", "100", None, False), ("WLFI", "50.2", "100", "0.3", False), ("xyz:MU", "101", "100", None, False)])
def test_two_prices_across_a_split(coin, now, before, closed, want):
    assert crosses(coin, D(now), D(before), None if closed is None else D(closed)) is want
