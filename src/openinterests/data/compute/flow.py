from __future__ import annotations


def build_perps(candles_4h: list, oi_1d: list, stats_8h: list, spot: float) -> dict:
    last4 = candles_4h[-1]
    taker = (float(last4["vb"]) / float(last4["vs"])) if float(last4.get("vs", 0)) else None
    oi_now = float(oi_1d[-1]["c"])
    oi_prev = float(oi_1d[-2]["c"]) if len(oi_1d) >= 2 else oi_now
    oi_d = ((oi_now - oi_prev) / oi_prev * 100) if oi_prev else None   # 24h % change (unchanged)
    # 7-day cohort build: net OI added since the oldest point in the ~7d window, clamped >= 0
    oi_base = float(oi_1d[-min(len(oi_1d), 8)]["c"])
    cohort_build_btc = round(max(0.0, oi_now - oi_base) / spot) if spot else None
    last_stat = stats_8h[-1]
    return {
        "oi_btc": round(oi_now / spot) if spot else None,
        "oi_d24h_pct": round(oi_d, 2) if oi_d is not None else None,
        "funding_8h_pct": round(float(last_stat["fr"]) * 100, 6),
        "taker_4h": round(taker, 4) if taker is not None else None,
        "cohort_7d": {"btc": cohort_build_btc},
        "liq_24h": {"buy": float(last_stat.get("lb", 0)),
                    "sell": float(last_stat.get("ls", 0))},
    }


def build_spot(candles_1h_24h: list, spot: float, coinbase_candles_24h=None) -> dict:
    net_usd = sum(float(c.get("vb", 0)) - float(c.get("vs", 0)) for c in candles_1h_24h)
    out = {"cvd_24h_btc": round(net_usd / spot, 1) if spot else None}
    if coinbase_candles_24h and spot:
        cb = float(coinbase_candles_24h[-1]["c"])
        out["coinbase_premium_pct"] = round((cb / spot - 1) * 100, 3)
    return out
