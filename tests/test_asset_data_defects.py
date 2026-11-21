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
    xs = ["-21", "21", "0", "-0.04", "0.004", "-1.95", "1.25", "-0.045", "33.333"]
    got = p.evaluate("(xs) => xs.map(x => oiSpot.share(+x))", xs)
    assert got == [columns.value_text("spot_cvd_pct", D(x)) for x in xs]
    p.close()
