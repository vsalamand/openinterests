from __future__ import annotations


def build_perps(candles_4h: list, oi_1d: list, funding: list, spot: float, *, hl: "dict | None" = None) -> dict:
    last4 = candles_4h[-1]
    taker = (float(last4["vb"]) / float(last4["vs"])) if float(last4.get("vs", 0)) else None
    oi_now = float(oi_1d[-1]["c"])
    oi_prev = float(oi_1d[-2]["c"]) if len(oi_1d) >= 2 else oi_now
    oi_d = ((oi_now - oi_prev) / oi_prev * 100) if oi_prev else None   # 24h % change
    oi_base = float(oi_1d[-min(len(oi_1d), 8)]["c"])                    # ~7d cohort build base
    cohort_build_btc = round(max(0.0, oi_now - oi_base) / spot) if spot else None
    fr = float(funding[-1]["fr"])
    oi_btc = round(oi_now / spot) if spot else None
    out = {
        "oi_btc": oi_btc,
        "oi_d24h_pct": round(oi_d, 2) if oi_d is not None else None,
        "funding_8h_pct": round(fr * 100, 6),
        "taker_4h": round(taker, 4) if taker is not None else None,
        "cohort_7d": {"btc": cohort_build_btc},
    }
    if hl:
        f_hl = round(float(hl["funding"]) * 8 * 100, 6)
        oi_hl = round(float(hl["open_interest_btc"]))
        out["funding_8h_pct_hl"] = f_hl
        out["funding_divergence_pts"] = round(f_hl - out["funding_8h_pct"], 6)
        out["oi_btc_hl"] = oi_hl
        out["oi_btc_total"] = (oi_btc + oi_hl) if oi_btc is not None else None
    return out


def funding_pctile(funding: list, min_n: int = 90) -> "int | None":
    """Percentile rank of the LATEST funding rate within the fetched history
    (3 settlements/day on Binance — 90 days ≈ 270 rows). Baseline context the
    reader panel asked for: 'elevated' means nothing without the distribution."""
    rates = [float(f["fr"]) for f in funding]
    if len(rates) < min_n:
        return None
    cur = rates[-1]
    return round(100 * sum(1 for r in rates if r <= cur) / len(rates))


def oi_pctile(oi_1d: list, min_n: int = 20) -> "int | None":
    """Percentile rank of the LATEST daily OI value within the fetched window
    (Binance serves at most ~30 days of openInterestHist)."""
    vals = [float(r["c"]) for r in oi_1d]
    if len(vals) < min_n:
        return None
    cur = vals[-1]
    return round(100 * sum(1 for v in vals if v <= cur) / len(vals))


def cvd_series(candles: list) -> list:
    """Cumulative volume delta over an ordered candle list carrying vb/vs (taker
    buy/sell base volume, BTC). Same length as input, aligned 1:1 by timestamp."""
    out = []
    running = 0.0
    for c in candles:
        running += float(c.get("vb", 0)) - float(c.get("vs", 0))
        out.append({"t": c["t"], "cvd": running})
    return out


def build_spot(candles_1h_24h: list, spot: float, coinbase_candles_24h=None) -> dict:
    # vb/vs are base-asset (BTC) taker volumes from Binance klines, so the net is already a
    # BTC figure: cumulative volume delta in BTC, no price division. (spot is still needed
    # for the coinbase premium below.)
    net = sum(float(c.get("vb", 0)) - float(c.get("vs", 0)) for c in candles_1h_24h)
    out = {"cvd_24h_btc": round(net, 1)}
    if coinbase_candles_24h and spot:
        cb = float(coinbase_candles_24h[-1]["c"])
        out["coinbase_premium_pct"] = round((cb / spot - 1) * 100, 3)
    return out
