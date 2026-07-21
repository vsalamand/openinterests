from __future__ import annotations

SPOT_BUY_CONFIRM_BTC = 1000
ROUNDING_RULE = "half-unit at displayed precision (decimals, else trailing zeros); abs values"


def build_levels(structure: dict) -> dict:
    vp = structure.get("vp_week", {})
    closes = structure.get("last_4h_closes") or []
    return {
        "bull_trigger_usd": vp.get("vah"),
        "bear_trigger_usd": vp.get("val"),
        "best_4h_candle_close": max(closes) if closes else None,
        "spot_buy_confirm_btc": SPOT_BUY_CONFIRM_BTC,
    }


def build_derived(structure: dict, levels: dict) -> dict:
    spot = structure["spot_usd"]
    bull = levels["bull_trigger_usd"]
    bear = levels["bear_trigger_usd"]
    day_low = structure.get("day_low")
    up_pct = round((bull - spot) / spot * 100, 1) if spot else None
    dn_pct = round((spot - bear) / spot * 100, 1) if spot else None
    return {
        "dist_up_pct": up_pct,
        "dist_up_usd": round(bull - spot),
        "dist_dn_pct": dn_pct,
        "dist_dn_usd": round(spot - bear),
        "dip_to_trigger_usd": round(day_low - bear) if day_low is not None else None,
        "breakeven_display_pct": up_pct,
        "rounding_rule": ROUNDING_RULE,
    }


def build_referentiels(perps: dict, spot_block: dict) -> dict:
    cohort = (perps.get("cohort_7d") or {}).get("btc")
    cvd = spot_block.get("cvd_24h_btc")
    return {
        "this week": f"7-day OI build window (cohort {cohort:,} BTC); week VP window"
        if cohort is not None else "7-day window",
        "all week": f"spot CVD 7d ~ {cvd:,} BTC" if cvd is not None else "7-day CVD window",
        "this morning": "morning dip and funding spike from the pre-session candles",
    }
