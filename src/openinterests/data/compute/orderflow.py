"""Candle-granularity orderflow proxies (2026-07-31, reader request).

TRUE absorption needs footprint/tick data this pipeline does not have and
will not fake. These are the honest candle-level versions — deterministic,
provenance-ready, each mapped to an existing decision (grades, the
failure-rotation branch), never to a trigger (five mechanical families
already failed the promotion bar on this data):

- absorption:      outsized volume with no displacement (effort vs result —
                   a Wyckoff read at 4h granularity),
- cvd_divergence:  price extreme the spot CVD did not confirm (delta
                   divergence over the swing window),
- oi_flush:        forced positions cleared in 24h — the fuel of the move
                   is spent.

The block is present only when at least one signal fires; the prompt's
conditional rule omits it otherwise.
"""
from __future__ import annotations

import statistics

VOL_X = 2.5        # volume >= 2.5x the 20d median...
RNG_X = 0.6        # ...inside <= 0.6x the median range = absorption candle
SCAN = 12          # look for absorption in the last 12 x 4h candles (2 days)
MEDIAN_N = 120     # 20 days of 4h candles for the medians
DIV_WINDOW = 30    # delta divergence judged over 5 days of 4h candles
FLUSH_PCT = -4.0   # OI down >= 4% in 24h = flush


def build_orderflow(candles_4h: list, oi_4h: "list | None" = None) -> "dict | None":
    """4h candles with vb/vs (taker buy/sell) -> orderflow block or None."""
    if not candles_4h or len(candles_4h) < MEDIAN_N + SCAN:
        return None
    vols = [float(c.get("vb", 0)) + float(c.get("vs", 0)) for c in candles_4h]
    rngs = [float(c["h"]) - float(c["l"]) for c in candles_4h]
    out: dict = {}

    vol_med = statistics.median(vols[-MEDIAN_N:])
    rng_med = statistics.median(rngs[-MEDIAN_N:])
    if vol_med > 0 and rng_med > 0:
        for i in range(len(candles_4h) - 1, len(candles_4h) - 1 - SCAN, -1):
            if vols[i] >= VOL_X * vol_med and rngs[i] <= RNG_X * rng_med:
                out["absorption_px"] = round(float(candles_4h[i]["c"]), 2)
                out["absorption_vol_x"] = round(vols[i] / vol_med, 1)
                out["absorption_age_h"] = (len(candles_4h) - 1 - i) * 4
                break

    win = candles_4h[-DIV_WINDOW:]
    closes = [float(c["c"]) for c in win]
    cvds, running = [], 0.0
    for c in win:
        running += float(c.get("vb", 0)) - float(c.get("vs", 0))
        cvds.append(running)
    half = len(win) // 2
    if len(win) >= DIV_WINDOW:
        if max(closes[half:]) > max(closes[:half]) and \
                max(cvds[half:]) < max(cvds[:half]):
            out["cvd_divergence"] = "bearish"
        elif min(closes[half:]) < min(closes[:half]) and \
                min(cvds[half:]) > min(cvds[:half]):
            out["cvd_divergence"] = "bullish"

    if oi_4h and len(oi_4h) >= 7:
        try:
            now, ago = float(oi_4h[-1]["oi_btc"]), float(oi_4h[-7]["oi_btc"])
            if ago > 0:
                pct = round(100 * (now / ago - 1), 2)
                if pct <= FLUSH_PCT:
                    out["oi_flush_24h_pct"] = pct
        except (KeyError, TypeError, ValueError):
            pass

    return out or None
