"""THE ASSET PAGE'S FIGURES, EACH ON ITS OWN DEFINITION (audit of 2026-11-21 against Hyperliquid and Binance):

- the change beside a price is that price's network's own — Testnet's mark beside Testnet's 24h change, never Mainnet's;
- the asset page's Markets column carries the capture's network, Mainnet, as Markets does;
- « OB depth ±5% » counts a venue's book only when it reaches the ±5% band (`spot.live.band`);
- the hourly funding written with the digits its APR is computed from;
- the CVD's share of its volume signed, as Markets writes it;
- the open interest's change anchored on the capture's own time, so Markets and the asset page agree."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.market import capture
from openinterests.research.momentum_breakout import columns
from tests.test_asset_page import browser, scene  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


# -- 1. the change beside a price, its network's own ----------------------------------------------------------------

def _kst(page: str) -> str:
    return page.split('<div class="kst">')[1].split("</div>")[0]


def _mainnet_down_11(s):
    """Mainnet's 24h change for AVAX, −11 % (the hourly facts pass, Mainnet's)."""
    import json
    (s.root / "markets-facts.json").write_text(json.dumps({"t_ms": s.now_ms() - 600_000, "markets": {"AVAX": {
        "price_change": {"24h": "-11"}}}}))


def test_testnet_s_mark_is_given_testnet_s_own_24h_change(tmp_path, sdk_types):
    """Audit: xyz:NVDA « Testnet mark $295.81 −11.0% » — Testnet's price beside Mainnet's change."""
    s = scene(tmp_path)
    _mainnet_down_11(s)
    s.tn.book.mid_px["AVAX"], s.tn.book.prev_day["AVAX"] = D("10.5"), D("10")
    head = _kst(s.desk.asset_page("avax"))
    assert "<em>Testnet mark</em>" in head
    assert re.search(r'<span class="chg">([^<]+)</span>', head).group(1) == "+5.0%"        # 10.5 against 10
    assert "−11.0%" not in head


def test_testnet_s_previous_day_not_read_no_change_never_mainnet_s(tmp_path, sdk_types):
    s = scene(tmp_path)
    _mainnet_down_11(s)
    head = _kst(s.desk.asset_page("avax"))                         # Testnet's `prevDayPx` absent
    assert "<em>Testnet mark</em>" in head and 'class="chg' not in head


def test_the_desk_serves_testnet_s_previous_day_prices_from_its_display_read_only(tmp_path, sdk_types):
    s = scene(tmp_path)
    svc = s.tn.sc.service
    s.tn.book.prev_day["AVAX"] = D("10")
    assert svc.display_prev_day() is None                          # nothing read yet: none, and no read made for it
    s.desk.asset_page("avax")
    assert svc.display_prev_day() == {"AVAX": "10"}
    from openinterests.research.machine.l4 import service as l4
    s.tn.sc.t += l4.TESTNET_FRESH_MS / 1000 + 1                   # too old for the page, as its mids (#1467: 15 s)
    assert svc.display_prev_day() is None


def test_mainnet_s_mark_keeps_mainnet_s_change():
    from openinterests.app import asset_page
    f = {"type": "Crypto", "mark": D(1), "price_change": {"24h": D("-11")}, "volume": D(1), "oi": D(1), "funding": None}
    assert '<span class="chg neg">−11.0%</span>' in asset_page.head("AVAX", f)


# -- 2. the asset page's Markets column, on the capture's network ---------------------------------------------------

def test_the_asset_page_s_markets_column_carries_mainnet_s_prices_beside_mainnet_s_metrics(tmp_path, sdk_types):
    """Audit: on Testnet the pane drew Testnet's prices beside Mainnet's metrics, unlabelled, where Markets shows the
    same rows at Mainnet's. Its rows carry the capture's network, Mainnet, its price at once — read apart or with the
    page."""
    from tests.test_parcours_common import _kept_columns
    s = scene(tmp_path)
    _kept_columns(s.root)
    apart = s.desk.asset_pane("avax")["html"]
    page = s.desk.asset_page("avax")
    pane = page.split('<aside class="lp">')[1].split("</aside>")[0]
    for html in (apart, pane):
        nets = re.findall(r'class="row cr[^"]*"[^>]*data-net="(\w+)" data-coin="(\w+)"', html)
        assert {c for _n, c in nets} >= {"AVAX", "BTC"} and {n for n, _c in nets} == {"main"}, nets
        assert '<div class="sub cp" data-px>$10.500</div>' in html                  # AVAX at the capture's mark
        assert '"net":"main"' in html                                                # its script redraws at Mainnet's
        #: ITS PROVENANCE NAMED ON TESTNET (review answered by Vincent's « Ok pour moi », 2026-11-21), by the server and
        #: by its script's redraws
        assert re.search(r'<div class="rfoot">[^<]* · Mainnet prices</div>', html), html[-400:]
        import json
        assert json.loads(re.search(r'"pxnet":("[^"]*")', html).group(1)) == " · Mainnet prices"


def test_markets_on_testnet_names_its_mainnet_prices_never_on_mainnet(monkeypatch):
    """The same rows on Markets, the same foot; on Mainnet one network: nothing named."""
    from openinterests.research.momentum_breakout import network
    f = {"type": "Crypto", "mark": D(1), "price_change": {"24h": D("2")}, "volume": D(5), "oi": D(1), "funding": None}
    spec = {"metric": "price_change", "window": "24h", "order": "highest"}
    for net, said in ((network.TESTNET, True), (network.MAINNET, False)):
        monkeypatch.setenv(network.ENV, net)
        html = columns.column({"AVAX": f}, spec, states={}, hrefs={})
        assert ("· Mainnet prices</div>" in html) is said, net


# -- 6. the open interest's change on a fixed window --------------------------------------------------------------

def _oi_scene(tmp_path):
    """The latest capture 4 min before the render (OI 2,000,000 AVAX); one exactly an hour before it (1,000,000) and one
    five minutes after that (1,600,000) — the render's hour ago falls nearer the second."""
    s = scene(tmp_path)
    now = s.now_ms()
    t = now - 4 * 60_000
    row = lambda oi: [oi, "10.5", "10.5", "-0.00001", "50000000"]  # noqa: E731
    capture.append(s.root, {"t_ms": t - 3_600_000, "ctx": {"AVAX": row("1000000")}})
    capture.append(s.root, {"t_ms": t - 3_300_000, "ctx": {"AVAX": row("1600000")}})
    capture.append(s.root, {"t_ms": t, "ctx": {"AVAX": row("2000000")}, "prev_day": {"AVAX": "10"}})
    return s, now, t


def test_the_bases_of_a_capture_are_its_own_time_minus_each_window(tmp_path, sdk_types):
    s, now, t = _oi_scene(tmp_path)
    cap = capture.latest(s.root, now_ms=now)
    assert cap["t_ms"] == t
    got = columns.bases(s.root, cap)
    assert got["1h"]["AVAX"][0] == "1000000"
    assert columns.bases(s.root, None) == {}


def test_the_asset_page_and_markets_read_the_same_open_interest_change_for_one_capture(tmp_path, sdk_types, monkeypatch):
    s, now, _t = _oi_scene(tmp_path)
    _cap, _bases, _extra, (table, _per) = s.desk._left_table(s.root, now)
    assert table["AVAX"]["oi_change"]["1h"] == D(100)                # 2,000,000 against 1,000,000, never 1,600,000
    from openinterests.app import pages, ui
    seen = {}
    real = ui.pages

    def spy(*a, **k):
        seen.update(k)
        return real(*a, **k)
    monkeypatch.setattr(ui, "pages", spy)
    pages.common_pages(s.root, rendered_ms=now)
    assert columns.facts(seen["capture"], seen["bases"])["AVAX"]["oi_change"]["1h"] == D(100)


# -- 5. the CVD's share of its volume, signed -----------------------------------------------------------------------

def test_data_writes_the_cvd_s_share_of_its_volume_signed_as_markets_does():
    """Audit: Data said « CVD Spot $ · 1h 21.0% of vol. −$26.4M » where Markets writes −21.0%."""
    from openinterests.app import asset_page
    f = {"type": "Crypto", "mark": D(1), "spot_cvd": {"1h": D("-26400000")}, "spot_cvd_pct": {"1h": D("-21")},
         "cvd_perps": {"1h": D("5000000")}, "cvd_perps_pct": {"1h": D("3.04")}}
    html = asset_page.data_tab("BTC", f, oi_total=None, capture={}, cvd_pair="BTCUSDT", books=None)
    spot = re.search(r'CVD Spot \$ · 1h</span><span class="mv"><i>([^<]*)</i>', html).group(1)
    perps = re.search(r'CVD Perps \$ · 1h</span><span class="mv"><i>([^<]*)</i>', html).group(1)
    assert spot == f'{columns.value_text("spot_cvd_pct", D("-21"))} of vol.' == "−21.0% of vol."
    assert perps == "+3.0% of vol."


@pytest.mark.render
def test_the_browser_writes_the_cvd_s_share_as_the_server_does(browser):
    """The browser's own read of the spot CVD (`ui.LIVE_JS`, `oiSpot.share`) writes its share in Data's aside: signed,
    exactly as `columns.value_text` — the same figure on both paths."""
    from openinterests.app import ui
    p = browser.new_page()
    p.route(re.compile(r".*"), lambda r: r.abort())
    p.set_content(f"<body><script>{ui.LIVE_JS}</script></body>")
    xs = ["-21", "21", "0", "-0.04", "0.004", "-1.95", "1.25", "-0.045", "33.333", "0.045", "0.005", "-0.015"]
    got = p.evaluate("(xs) => xs.map(x => oiSpot.share(+x))", xs)
    assert got == [columns.value_text("spot_cvd_pct", D(x)) for x in xs]
    p.close()


# -- 3. « OB depth ±5% », only books that reach ±5 % ---------------------------------------------------------------

def _depth(mid, reach, levels=50):
    """A book around `mid` whose levels go `reach` away from it, each side (0.006: Binance's 1,000 levels of BTCUSDT)."""
    step = reach / levels
    return {"bids": [[str(round(mid * (1 - step * (k + 1)), 6)), "1"] for k in range(levels)],
            "asks": [[str(round(mid * (1 + step * (k + 1)), 6)), "2"] for k in range(levels)]}


def test_a_book_that_does_not_reach_five_percent_is_not_read_as_its_band():
    """Audit: limit=1000 covers about ±0.6 % of BTCUSDT — read as « ±5% »."""
    from openinterests.market.spot import live
    assert "limit=5000" in live.DEPTH
    assert live.band(_depth(100, 0.006)) is None
    assert live.band(_depth(100, 0.08)) is not None
    assert live.band({"bids": [], "asks": []}) is None


@pytest.mark.parametrize("binance, coinbase, venues", [(0.006, 0.08, "coinbase"), (0.08, 0.006, "binance"),
                                                       (0.006, 0.006, None), (0.08, 0.08, "both")])
def test_a_venue_whose_book_does_not_reach_the_band_is_left_out(binance, coinbase, venues):
    from openinterests.market.spot import live
    b, c = _depth(100, binance), _depth(100, coinbase)

    def get(url):
        if "klines" in url:
            raise OSError("not this test's")
        return b if "api/v3/depth" in url else c
    got = live.read("/nonexistent-root", ["BTC"], now_ms=1_791_898_800_000, get=get, cache=False)["BTC"]["book"]
    want = {"coinbase": [live.band(c)], "binance": [live.band(b)], "both": [live.band(b), live.band(c)], None: None}[venues]
    if want is None:
        assert got is None
    else:
        bids, asks = sum(x[0] for x in want), sum(x[1] for x in want)
        assert D(got["imbalance"]) == ((bids - asks) / (bids + asks)).quantize(D("0.0001"))


@pytest.mark.render
@pytest.mark.parametrize("binance, coinbase, said", [(0.006, 0.08, "coinbase"), (0.006, 0.006, "Not available")])
def test_the_browser_reads_only_the_books_that_reach_five_percent(browser, binance, coinbase, said):
    """The asset page's own read (`ui.LIVE_JS`): Binance asked 5,000 levels; a book short of ±5 % left out; none
    reaching it — not read, never a narrower band's figure under the ±5 % name."""
    import json
    from openinterests.app import ui
    from openinterests.market.spot import live
    b, c = _depth(100, binance), _depth(100, coinbase)
    asked = []

    def venue(r):
        asked.append(r.request.url)
        r.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"},
                  body=json.dumps(b if "api/v3/depth" in r.request.url else c))
    p = browser.new_page()
    p.route(re.compile(r"https://(api\.binance\.com|api\.exchange\.coinbase\.com)/.*"), venue)
    p.set_content('<body><b id="ob" class="oi-sk" data-sk="book" data-fail="Not available" '
                  f'data-books="binance-spot:BTCUSDT coinbase:BTC-USD"></b><script>{ui.LIVE_JS}</script></body>')
    p.wait_for_function("!document.getElementById('ob').classList.contains('oi-sk')")
    shown = p.inner_text("#ob")
    assert any("api/v3/depth?symbol=BTCUSDT&limit=5000" in u for u in asked)
    if said == "Not available":
        assert shown == "Not available"
    else:
        bids, asks = live.band(c)
        im = round(float((bids - asks) / (bids + asks)) * 100)
        assert shown == ("−" if im < 0 else "+" if im > 0 else "") + f"{abs(im)}%"
    p.close()


# -- 4. the hourly funding with the digits of its APR ---------------------------------------------------------------

FUNDINGS = ["0.0000125", "-0.0000125", "0.00001", "-0.00001", "0.0000124", "0.00000125", "0.0001", "0.00003749",
            "0.0000375", "-0.0000001", "0", "0.000012449"]


@pytest.mark.parametrize("fr", FUNDINGS)
def test_the_hourly_funding_times_a_year_gives_the_apr_shown_beside_it(fr):
    """Audit: 0.00125 %/h written « 0.0012%/h » beside « 11.0% APR » — 0.0012 × 8760 is 10.5 %. The rate is written with
    the digits its APR is computed from, on the header and in Data alike."""
    from openinterests.app import asset_page
    rate, apr = asset_page.funding_text(D(fr))
    hourly = D(rate.removesuffix("%/h").replace("−", "-"))
    assert columns.pct(hourly * 24 * 365) == apr == columns.pct(D(fr) * 24 * 365 * 100)
    assert len(rate.removesuffix("%/h").split(".")[1]) >= 4                  # never fewer digits than before
    f = {"type": "Crypto", "mark": D(1), "price_change": {}, "volume": D(1), "oi": D(1), "funding": D(fr)}
    assert f"{rate} " in asset_page.head("BTC", f) and f"({apr} APR)" in asset_page.head("BTC", f)
    data = asset_page.data_tab("BTC", f, oi_total=None, capture={}, cvd_pair=None, books=None)
    assert re.search(rf'<span class="mn">Funding</span><span class="mv"><i>{re.escape(apr)} APR</i><b[^>]*>'
                     rf'{re.escape(rate)}</b>', data)


def test_the_audit_s_funding_reads_0_00125_beside_11_0_apr():
    from openinterests.app import asset_page
    assert asset_page.funding_text(D("0.0000125")) == ("0.00125%/h", "11.0%")
    assert asset_page.funding_text(D("-0.00001")) == ("−0.0010%/h", "−8.8%")        # four decimals kept when they suffice
