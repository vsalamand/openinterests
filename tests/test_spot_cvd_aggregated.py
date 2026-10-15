"""THE AGGREGATED SPOT CVD, BINANCE SPOT + COINBASE (Vincent, 2026-10-15: « utilise les fenêtres complètes et
comparables, sans attendre indéfiniment un historique complet »).

CVD 24h over the window W = the six 4h candles closed by the last 4h close E, the same E on every venue. A venue's
flow over W = Σ (taker buy − taker sell) in dollars: Binance spot from its klines (2 × taker buy quote − quote
volume), Coinbase from the collector's 4h measures (taker buy quote − taker sell quote). THE RULE:

- every venue that reads the market's taker side (Binance spot when mapped, Coinbase when its trades are collected)
  holds W complete → their sum, named « Binance spot + Coinbase »;
- otherwise Binance spot alone, complete, named « Binance spot » — an incomplete window is never summed;
- a market on Coinbase alone → Coinbase alone when W is complete, named « Coinbase »;
- nothing complete → unknown (None), never a zero.

The pane under the chart: on 1H and 4H, the cumulative sum over the longest run of consecutive closed candles that
both venues hold, ending at the latest one they both hold; fewer than two → Binance spot alone, as before."""
from __future__ import annotations

import json
import random

import pytest

from openinterests.research.spot import live, store
from tests.test_spot_live_reads import LAST_CLOSE, NOW, fake

H, H4 = 3_600_000, 4 * 3_600_000


def put(root, product, period, open_ms, buy_q, sell_q):
    store.append(root, [store.measure("coinbase", product, period, open_ms, volume="1", quote_volume=str(buy_q + sell_q),
                                      taker_buy="1", taker_sell="0", taker_buy_quote=str(buy_q),
                                      taker_sell_quote=str(sell_q), trades=1)], now_ms=NOW)


def six(root, product="ZRO-USD", end=LAST_CLOSE, skip=()):
    """Coinbase's six 4h measures of the window closing at `end`: each 30 bought, 10 sold (+20, volume 40)."""
    for i in range(6):
        if i not in skip:
            put(root, product, "4h", end - (6 - i) * H4, 30, 10)


def read(spot_root, coin="ZRO", calls=None):
    return live.read("/nonexistent-root", [coin], now_ms=NOW, get=fake([] if calls is None else calls), cache=False,
                     spot_root=spot_root)[coin]["cvd"]


def test_both_venues_complete_sum_their_dollar_flows_over_the_same_window(tmp_path):
    six(tmp_path)
    got = read(tmp_path)
    #: Binance spot (tests/test_spot_live_reads.py): −60 over 600; Coinbase: six × (30 − 10) = +120 over 6 × 40 = 240
    assert {k: got[k] for k in ("usd", "volume", "close_ms", "venues")} == {
        "usd": "60", "volume": "840", "close_ms": LAST_CLOSE, "venues": ["binance-spot", "coinbase"]}
    assert live.source_name(got) == "Binance spot + Coinbase"


@pytest.mark.parametrize("hole", ["missing", "gap"])
def test_an_incomplete_coinbase_window_is_never_summed_binance_spot_alone_named(tmp_path, hole):
    six(tmp_path, skip={2})
    if hole == "gap":
        store.append(tmp_path, [store.gap("coinbase", "ZRO-USD", "4h", LAST_CLOSE - 4 * H4, LAST_CLOSE - 3 * H4,
                                          "an hour of this 4h period is missing")], now_ms=NOW)
    got = read(tmp_path)
    assert {k: got[k] for k in ("usd", "volume", "close_ms", "venues")} == {
        "usd": "-60", "volume": "600", "close_ms": LAST_CLOSE, "venues": ["binance-spot"]}
    assert live.source_name(got) == "Binance spot"


def test_the_venues_windows_are_aligned_on_the_same_close(tmp_path):
    six(tmp_path, end=LAST_CLOSE - H4)                     # Coinbase one close behind: its window is not W
    assert read(tmp_path)["venues"] == ["binance-spot"]
    put(tmp_path, "ZRO-USD", "4h", LAST_CLOSE - H4, 1000, 0)  # now complete up to E; the older candle not in W
    got = read(tmp_path)
    assert got["venues"] == ["binance-spot", "coinbase"]
    assert (got["usd"], got["volume"]) == (str(-60 + 5 * 20 + 1000), str(600 + 5 * 40 + 1000))


def test_a_market_on_coinbase_alone_reads_coinbase_named_or_nothing(tmp_path):
    calls = []
    assert read(tmp_path, "FARTCOIN", calls) is None       # nothing collected yet: unknown, never a zero
    six(tmp_path, "FARTCOIN-USD")
    got = read(tmp_path, "FARTCOIN", calls)
    assert {k: got[k] for k in ("usd", "volume", "close_ms", "venues")} == {
        "usd": "120", "volume": "240", "close_ms": LAST_CLOSE, "venues": ["coinbase"]}
    assert live.source_name(got) == "Coinbase" and not [u for u in calls if "klines" in u]


def test_a_market_whose_coinbase_trades_are_not_collected_is_binance_spot_alone(tmp_path):
    six(tmp_path, "IO-USD")                                # IO is on Coinbase, its trades are not collected
    assert read(tmp_path, "IO")["venues"] == ["binance-spot"]


def test_the_sum_is_deterministic_whatever_the_order_the_store_holds(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    six(a)
    rows = [(LAST_CLOSE - (6 - i) * H4, 30, 10) for i in range(6)]
    random.Random(7).shuffle(rows)
    for t, buy, sell in rows:
        put(b, "ZRO-USD", "4h", t, buy, sell)
    assert json.dumps(read(a), sort_keys=True) == json.dumps(read(b), sort_keys=True) == json.dumps(read(a), sort_keys=True)


def test_the_pane_s_coinbase_flows_by_candle_holes_left_null(tmp_path):
    for i in range(5):
        if i != 1:
            put(tmp_path, "ZRO-USD", "1h", LAST_CLOSE - (5 - i) * H, 7 + i, 2)
    put(tmp_path, "ZRO-USD", "4h", LAST_CLOSE - H4, 10, 15)
    flows = read(tmp_path)["flows"]
    assert flows == {"3600": {"from": LAST_CLOSE - 5 * H, "flows": [5, None, 7, 8, 9]},
                     "14400": {"from": LAST_CLOSE - H4, "flows": [-5]}}


def test_an_old_cache_s_cvd_is_binance_spot_s():
    assert live.source_name({"usd": "1", "volume": "2", "close_ms": 0}) == "Binance spot"
    assert live.source_name(None) is None


def test_the_trade_page_names_the_venues_its_cvd_sums(tmp_path):
    from openinterests.research.strategies import trade_top
    f = {"plan_id": "p", "instrument": "ZRO", "rec_signal": {"verdicts": []}, "strategy": {"id": "s", "version": 1}}
    flows = {"14400": {"from": LAST_CLOSE - H4, "flows": [3]}}
    cvd = {"usd": "60", "volume": "840", "close_ms": LAST_CLOSE, "venues": ["binance-spot", "coinbase"], "flows": flows}
    (tmp_path / live.CACHE).write_text(json.dumps({"ZRO": {"covered": True, "cvd": cvd, "book": None,
                                                            "attempt_ms": NOW}}))
    top = trade_top.tops(tmp_path, [f], now_ms=NOW, capture=None)["p"]
    assert top["cvd_source"] == "Binance spot + Coinbase"
    from openinterests.research.momentum_breakout import trade_view
    assert trade_view.cvd_param(top) == {"symbol": "ZROUSDT", "coinbase": flows}
    page = trade_view.context(top["spot"], None, venues=top["venues"], cvd_source=top["cvd_source"], at_ms=NOW,
                              now_ms=NOW)
    assert "CVD · Binance spot + Coinbase · OB depth · Binance, Coinbase" in page
    #: NOT IN THE CACHE: the page fills it from Binance spot alone, and says so
    (tmp_path / live.CACHE).write_text("{}")
    top = trade_top.tops(tmp_path, [f], now_ms=NOW, capture=None)["p"]
    assert top["cvd_source"] == "Binance spot" and trade_view.cvd_param(top) == {"symbol": "ZROUSDT", "coinbase": None}


def test_the_pane_reads_coinbase_s_flows_with_binance_spot_s_klines():
    from openinterests.research.momentum_breakout import chart
    js = chart.CVD_JS
    assert "function oiCvdSpan(" in js and '"CVD \\u00b7 " + (span ? "Binance spot + Coinbase" : "Binance spot")' in js
    assert "p.cvd.coinbase" in chart.SWITCH_JS


def _span(rows, now, series, tfs):
    from playwright.sync_api import sync_playwright
    from openinterests.research.momentum_breakout import chart
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        page = b.new_page()
        page.set_content("<script>" + chart.CVD_JS + "</script>")
        got = page.evaluate(f"oiCvdSpan({json.dumps(rows)}, {now}, {json.dumps(series)}, {tfs})")
        b.close()
    return got


def kl(t, quote, taker_quote, step=H4):
    return [t, "1", "1", "1", "1", "0", t + step - 1, str(quote), 0, "0", str(taker_quote), "0"]


@pytest.mark.render
def test_the_pane_sums_the_longest_run_both_venues_hold_ending_at_their_last_common_candle():
    rows = [kl(i * H4, 100, 60) for i in range(6)] + [kl(6 * H4, 1e9, 1e9)]    # Binance +20 each; the last forming
    now = 6 * H4 + 60_000
    #: Coinbase: a hole at candle 1, then candles 2, 3, 4; candle 5 not collected yet
    series = {"14400": {"from": 0, "flows": [100, None, 1, 2, 3]}}
    assert _span(rows, now, series, 14400) == [{"time": 2 * H4 // 1000, "value": 21},
                                               {"time": 3 * H4 // 1000, "value": 43},
                                               {"time": 4 * H4 // 1000, "value": 66}]
    #: fewer than two candles held by both, another timeframe, or no Coinbase flows: Binance spot alone (null)
    assert _span(rows, now, {"14400": {"from": 0, "flows": [None, None, None, None, 5]}}, 14400) is None
    assert _span(rows, now, series, 3600) is None and _span(rows, now, None, 14400) is None
