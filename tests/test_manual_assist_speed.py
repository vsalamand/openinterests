"""THE ASSISTED PRICES OPEN FAST (Vincent's test, 2026-11-03: « ça met trop de temps à charger le contenu des prix
proposés »): each opening read the market twice (meta, then allMids) and, every minute, three series of candles again.
Now one read of the market per opening, and the candles kept until their unit's next close — closed candles do not
change before it."""
from __future__ import annotations

from openinterests.ideas.strategies import manual_assist
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam

H4 = 14_400_000


def test_an_opening_reads_the_market_once_and_the_candles_once_per_close(tmp_path, sdk_types):
    s = scene(tmp_path)
    clock = {"t": s.now_ms() / 1000}

    def bars(interval, n, step):
        now = int(clock["t"] * 1000)
        return [{"t": now // step * step - (n - i) * step, "T": now // step * step - (n - i - 1) * step - 1,
                 "o": "10", "h": "10.2", "l": "9.8", "c": str(10 + (i % 7) / 100), "v": "1", "n": 1, "s": "AVAX",
                 "i": interval} for i in range(n)]
    reads = []
    real = s.desk.service._testnet_info
    def info(body):
        reads.append(body["type"])
        if body.get("type") == "candleSnapshot":
            iv = body["req"]["interval"]
            return bars(iv, 320 if iv in ("4h", "1h") else 60, {"1h": 3_600_000, "4h": H4, "1d": 6 * H4}[iv])
        return real(body)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "target": "12"})
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: clock["t"])
    levels({"coin": "AVAX", "unit": "4h"})
    first = list(reads)
    reads.clear()
    clock["t"] += 120                                           # two minutes later, the same 4h candle forming
    levels({"coin": "AVAX", "unit": "4h"})
    assert reads == ["metaAndAssetCtxs"], reads                # one read of the market, no candle again
    #: TWO SERIES: the 4H unit's 320 serves the key levels' 60 of the same interval (Mainnet, 2026-11-25: read apart)
    assert first.count("candleSnapshot") == 2 and "allMids" not in first and "meta" not in first
    reads.clear()
    clock["t"] += 4 * 3600                                     # past the next 4h close
    levels({"coin": "AVAX", "unit": "4h"})
    assert reads.count("candleSnapshot") >= 1


def test_the_market_is_read_once_for_a_few_seconds(tmp_path, sdk_types):
    """Vincent, 2026-11-04 (« charger les prix proposés »): the menu, opened twice within seconds — Entry then Stop —
    read the market twice (0.3–0.5 s each from the VPS). The market's read serves again for MARKET_KEEP_S."""
    s = scene(tmp_path)
    clock = {"t": s.now_ms() / 1000}
    reads = []
    real = s.desk.service._testnet_info
    def info(body):
        reads.append(body["type"])
        if body.get("type") == "candleSnapshot":
            return []
        return real(body)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: clock["t"])
    levels({"coin": "AVAX", "unit": "4h"})
    levels({"coin": "AVAX", "unit": "4h"})
    assert reads.count("metaAndAssetCtxs") == 1
    clock["t"] += manual_assist.MARKET_KEEP_S + 1
    levels({"coin": "AVAX", "unit": "4h"})
    assert reads.count("metaAndAssetCtxs") == 2


def test_a_unit_s_first_opening_reads_its_three_series_together(tmp_path, sdk_types):
    """Profiled on the VPS (2026-11-04): a unit's first opening read its three candle series one after the other,
    0.38 s each — 1.2–1.6 s. They are asked together: one series' wait."""
    import time as _time
    s = scene(tmp_path)
    clock = {"t": s.now_ms() / 1000}
    real = s.desk.service._testnet_info
    def info(body):
        if body.get("type") == "candleSnapshot":
            _time.sleep(0.2)
            return []
        return real(body)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: clock["t"])
    t0 = _time.perf_counter()
    levels({"coin": "AVAX", "unit": "4h"})
    assert _time.perf_counter() - t0 < 0.45                      # three reads one after the other took 0.6 s
