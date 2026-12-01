"""ONE MARKET, ONE WINDOW, ONE FIGURE AND ONE SOURCE ON EVERY SURFACE (Vincent's GO of 2026-11-30, framing 83): Markets'
CVD Spot column, the asset page's Data tab, the trade page's « CVD 24h » and the CVD pane under a trade page's chart
give the same 24h CVD Spot, with the same venues named, on a 4h close — the window every one of them can read. All sum
the venues by `spot.flow`'s rule (the pane by the same rule in the browser's script, run here by node)."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from decimal import Decimal as D

import pytest

from openinterests.app import asset_page, columns, ui
from openinterests.market import chart
from openinterests.market import markets_facts as mf
from openinterests.market.spot import live, store
from tests.test_markets_facts import Reader

H, H4 = 3_600_000, 4 * 3_600_000
CLOSE = 1_793_000_000_000 // (24 * H) * (24 * H)           # a 4h close, 00:00 UTC
NOW = CLOSE + 20 * 60_000                                   # the hourly pass's minute, :20
COIN, PAIR, PRODUCT = "ZRO", "ZROUSDT", "ZRO-USD"


def hour(t):
    """Binance spot's hour at `t`: quote volume, taker buy quote — its delta 2 × buy − volume."""
    k = t // H
    return D(1000 + k % 7 * 10), D(480 + k % 5 * 13)


def spot_rows(coin, interval, start, end):
    return {t: (D(0), hour(t)[0], 2 * hour(t)[1] - hour(t)[0]) for t in range(start // H * H, end // H * H, H)}


def kline(t, step):
    hs = range(t, t + step, H)
    q, b = sum(hour(x)[0] for x in hs), sum(hour(x)[1] for x in hs)
    return [t, "1", "1", "1", "1", "0", t + step - 1, str(q), 0, "0", str(b), "0"]


def coinbase(root, skip=()):
    for i in range(48):
        t = CLOSE - (48 - i) * H
        if t in skip:
            continue
        buy, sell = D(30 + i % 3), D(10 + i % 4)
        store.append(root, [store.measure("coinbase", PRODUCT, "1h", t, volume="1", quote_volume=str(buy + sell),
                                          taker_buy="1", taker_sell="0", taker_buy_quote=str(buy),
                                          taker_sell_quote=str(sell), trades=1)], now_ms=NOW)
    for j in range(12):
        t = CLOSE - (12 - j) * H4
        got = store.read(root, "coinbase", "1h", PRODUCT)[0]
        hs = [t + i * H for i in range(4)]
        if all(x in got for x in hs):
            buy = sum(D(got[x]["taker_buy_quote"]) for x in hs)
            sell = sum(D(got[x]["taker_sell_quote"]) for x in hs)
            store.append(root, [store.measure("coinbase", PRODUCT, "4h", t, volume="4", quote_volume=str(buy + sell),
                                              taker_buy="1", taker_sell="0", taker_buy_quote=str(buy),
                                              taker_sell_quote=str(sell), trades=4)], now_ms=NOW)


def markets(tmp_path, spot_root):
    read = Reader()
    r, perps = mf.reading(tmp_path, COIN, now_ms=NOW, read=read, daily_read=read, spot_rows=spot_rows,
                          perps_rows=lambda *a, **k: {})
    got, _why = mf.facts_of(r, perps, mf.coinbase_hours(COIN, spot_root))
    capture = {"t_ms": NOW, "ctx": {COIN: ["1000", "2", "0", "0.00001", "5000000"]}}
    return columns.facts(capture, extra={"t_ms": NOW, "at": {COIN: NOW}, "markets": {COIN: got}}, now_ms=NOW)[COIN]


def trade_page(spot_root):
    def get(url):
        assert "interval=4h" in url
        return [kline(CLOSE - (8 - i) * H4, H4) for i in range(8)]
    got = live.read("/nonexistent-root", [COIN], now_ms=NOW, get=get, cache=False, spot_root=spot_root)[COIN]["cvd"]
    return D(got["usd"]), live.source_name(got), got.get("flows")


def pane(flows):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not on this machine")
    rows = [kline(CLOSE - (24 - i) * H, H) for i in range(24)]
    times = [r[0] // 1000 for r in rows]
    js = chart.CVD_JS.replace("%(surface)s", "#111113")
    expr = f"oiCvdSeries({json.dumps(times)}, {json.dumps(rows)}, {NOW}, {json.dumps(flows)}, 3600)"
    out = subprocess.run([node, "-e", js + ";var g=" + expr + ";console.log(JSON.stringify({agg:g.agg,"
                          "last:g.data[g.data.length-1].value}))"], capture_output=True, text=True, check=True)
    got = json.loads(out.stdout)
    return D(str(got["last"])), "Binance spot + Coinbase" if got["agg"] else "Binance spot"


@pytest.mark.parametrize("hole, name", [((), "Binance spot + Coinbase"), ((CLOSE - 7 * H,), "Binance spot")])
def test_the_24h_cvd_spot_is_one_figure_and_one_source_on_every_surface(tmp_path, hole, name):
    spot_root = tmp_path / "spot"
    coinbase(spot_root, skip=hole)
    f = markets(tmp_path / "root", spot_root)
    #: MARKETS: the column's value, NO VENUE SAID (Vincent, 2026-12-01: « pas la peine d'afficher la source ici »)
    x = columns.value(f, "spot_cvd", "24h")
    cell = columns.row(COIN, f, spec={"metric": "spot_cvd", "window": "24h"})
    assert f["spot_cvd_source"]["24h"] == name and 'class="sub lv"' not in cell and "Coinbase" not in cell
    #: THE ASSET PAGE'S DATA TAB: the same figure, its venues behind the ⓘ beside its name, never in clear
    said = name.replace("Binance spot", "Binance")
    html = asset_page.data_tab(COIN, f, oi_total=None, capture={}, cvd_pair=PAIR, books=None)
    detail = re.search(r'<span class="mn">CVD Spot \$ · 24h<button type="button" class="oii" aria-label="More" '
                       r'data-tip="([^"]+)">.*?</button></span><span class="mv"><i>[^<]*</i><b[^>]*>([^<]+)</b>', html)
    #: ITS ⓘ SAYS THE VENUES AND THE VOLUME ITS SHARE IS OF: CVD $ ÷ that volume = CVD % (ergonomics review, 2026-12-01)
    base = f["spot_cvd_volume"]["24h"]
    assert detail and detail.group(2) == columns.value_text("spot_cvd", x)
    assert detail.group(1) == f"{said} · volume {ui.money_short(base)}"
    assert abs(x / base * 100 - columns.value(f, "spot_cvd_pct", "24h")) < D("1e-9")
    assert "Spot venues" not in html and "<i>Binance</i>" not in html
    #: THE TRADE PAGE'S « CVD 24h » (six 4h candles closed by the same close) and THE PANE (24 1h bars to the close)
    usd, source, flows = trade_page(spot_root)
    assert (usd, source) == (x, name)
    assert pane(flows) == (x, name)


def test_a_market_coinbase_alone_reads_shows_its_cvd_and_its_venue_in_markets_and_in_data(tmp_path):
    """O74, Coinbase alone (VVV: collected, no Binance spot pair): Markets' value and the Data tab's say one figure, the
    Data tab's ⓘ « Coinbase »; the Pressure question is asked, its floor on Coinbase's volume."""
    from openinterests.market import binance

    def none(coin, interval, start, end):
        raise binance.Unavailable(binance.NO_SPOT_PAIR)
    cb = {t: (D(5000), D(200000)) for t in range(CLOSE - 48 * H, CLOSE, H)}
    read = Reader()
    r, perps = mf.reading(tmp_path, "VVV", now_ms=NOW, read=read, daily_read=read, spot_rows=none,
                          perps_rows=lambda *a, **k: {t: (D(-10), D(1000)) for t in range(CLOSE - 48 * H, CLOSE, H)})
    got, _why = mf.facts_of(r, perps, cb)
    capture = {"t_ms": NOW, "ctx": {"VVV": ["1000", "2", "0", "0.00001", "5000000"]}}
    f = columns.facts(capture, extra={"t_ms": NOW, "at": {"VVV": NOW}, "markets": {"VVV": got}}, now_ms=NOW)["VVV"]
    x = columns.value(f, "spot_cvd", "24h")
    assert x == D(120000) and f["spot_cvd_source"]["24h"] == "Coinbase"
    assert "Coinbase" not in columns.row("VVV", f, spec={"metric": "spot_cvd", "window": "24h"})
    html = asset_page.data_tab("VVV", f, oi_total=None, capture={}, cvd_pair=None, books=None)
    assert 'data-q="pressure"' in html
    assert re.search(r'<span class="mn">CVD Spot \$ · 24h<button type="button" class="oii" aria-label="More" '
                     r'data-tip="Coinbase · volume \$4\.8M">.*?</button></span><span class="mv"><i>[^<]*</i><b[^>]*>'
                     + re.escape(columns.value_text("spot_cvd", x)) + "</b>", html)
    from openinterests.market import readings as rd
    assert rd.pressure(f, "24h")["words"] != rd.NOT_AVAILABLE
