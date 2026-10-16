"""THE CARD'S PICTURE AT THE SIGNAL'S TIMEFRAME, WIDE ENOUGH TO READ ITS CONTEXT (Vincent, 2026-10-16: « élargir le
cadrage pour montrer assez d'historique pour lire le contexte et la structure du marché au timeframe du signal »):
a 4h signal's picture frames 150 4h candles (25 days), a Daily signal's is drawn on Daily candles — 120 of them,
four months — kept by the engine's Daily cache (`strategies.daily_cache`), never read for the picture. Replayed on
the grouped validation's real records (`fixtures/grouped_validation_2026-10-15.json`): kPEPE's 4h pullback, xyz:HOOD's
Daily breakdown."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research import recommendations as recs
from openinterests.research.momentum_breakout import chart
from openinterests.research.strategies import daily_cache

DATA = json.loads((Path(__file__).parent / "fixtures" / "grouped_validation_2026-10-15.json").read_text())
NOW = DATA["now_ms"]
DAY = 86_400_000


def fiche(coin):
    return recs.as_fiche(DATA["records"][coin], now_ms=NOW)


def candles_4h(coin):
    return [{"t": int(k["t"]), **{f: D(str(k[f])) for f in ("o", "h", "l", "c")}} for k in DATA["candles_4h"][coin]]


def daily(last_close: D, n: int = 200) -> list:
    """`n` closed Daily candles up to the day before NOW, around `last_close`."""
    end = NOW // DAY
    out = []
    for i in range(n):
        c = last_close * (1 + D(((i * 7) % 11) - 5) / 100)
        out.append({"t": (end - n + i) * DAY, "o": c, "h": c * D("1.02"), "l": c * D("0.98"), "c": c, "v": D(1000)})
    return out


def a_root(tmp_path):
    root = tmp_path / "momentum"
    d = root / recs.DIR
    d.mkdir(parents=True)
    for coin in ("kPEPE", "xyz:HOOD"):
        r = DATA["records"][coin]
        (d / f"{r['id']}.json").write_text(json.dumps(r))
        chart.save_candles(root, {coin: candles_4h(coin)}, close_ms=NOW // chart.H4_MS * chart.H4_MS)
    hood = daily(D(str(DATA["candles_4h"]["xyz:HOOD"][-1]["c"])))
    daily_cache._save(root, "xyz:HOOD", from_day=hood[0]["t"] // DAY, to_day=NOW // DAY, full_day=NOW // DAY, rows=hood)
    return root


def test_a_4h_signal_s_picture_frames_its_4h_context():
    p = chart.card_payload(fiche("kPEPE"), candles_4h("kPEPE"), now_ms=NOW)
    assert (p["tf"], p["tf_s"]) == ("4H", 14400)
    assert p["shown"] == chart.CARD_FRAMES["4h"] and 120 <= p["shown"] <= 180


def test_a_daily_signal_s_picture_is_drawn_on_the_kept_daily_candles(tmp_path):
    root = a_root(tmp_path)
    drawn = {}
    out = chart.refresh_pictures(root, now_ms=NOW, render=lambda p, path: drawn.__setitem__(Path(path).name, p))
    hood_id, kpepe_id = DATA["records"]["xyz:HOOD"]["id"], DATA["records"]["kPEPE"]["id"]
    assert {hood_id, kpepe_id} <= set(out["rendered"]), out
    hood = drawn[chart.picture_path(root, hood_id).name]
    assert (hood["tf"], hood["tf_s"]) == ("1D", 86400)
    times = [b["time"] for b in hood["bars"]]
    assert all(t % 86400 == 0 for t in times) and (times[-1] + 86400) * 1000 <= NOW      # closed Daily candles only
    assert hood["shown"] == chart.CARD_FRAMES["1d"] and len(times) >= hood["shown"]
    assert (hood["stop"], hood["target"]) == (111.981, 70.701)                              # the plan, unchanged
    kpepe = drawn[chart.picture_path(root, kpepe_id).name]
    assert (kpepe["tf"], kpepe["shown"]) == ("4H", chart.CARD_FRAMES["4h"])


def test_a_daily_signal_without_kept_daily_candles_keeps_its_4h_picture(tmp_path):
    """No Daily series kept for the market (the engine's cache not written yet): the 4h picture as before, never none."""
    root = a_root(tmp_path)
    (root / daily_cache.DIR / "xyz_HOOD.json.gz").unlink()
    drawn = {}
    chart.refresh_pictures(root, now_ms=NOW, render=lambda p, path: drawn.__setitem__(Path(path).name, p))
    hood = drawn[chart.picture_path(root, DATA["records"]["xyz:HOOD"]["id"]).name]
    assert (hood["tf"], hood["shown"]) == ("4H", chart.CARD_FRAMES["4h"])


@pytest.mark.render
def test_the_picture_shows_its_frame_of_candles():
    playwright = pytest.importorskip("playwright.sync_api")
    p = chart.card_payload(fiche("kPEPE"), candles_4h("kPEPE"), now_ms=NOW)
    with playwright.sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            page = b.new_page(viewport={"width": chart.PICTURE[0], "height": chart.PICTURE[1]})
            page.set_content(chart.standalone_html(p))
            page.wait_for_function("window.__drawn === true", timeout=20000)
            got = page.evaluate("() => window.oiCharts[window.oiCharts.length - 1].timeScale().getVisibleLogicalRange()")
        finally:
            b.close()
    n = len(p["bars"])
    assert round(got["from"]) == max(0, n - p["shown"])
