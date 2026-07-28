from __future__ import annotations

SPOT_BUY_CONFIRM_BTC = 1000
ROUNDING_RULE = "half-unit at displayed precision (decimals, else trailing zeros); abs values"


#: A shelf closer to spot than this is noise, not a trigger.
MIN_TRIGGER_DIST_PCT = 0.2


def build_levels(structure: dict, options: "dict | None" = None,
                 orderbook: "dict | None" = None,
                 profile: str = "tactical") -> dict:
    """Position-aware triggers: the FIRST real decision either side of spot.

    Inside the weekly value area the triggers are its edges (VAH up, VAL
    down). When price trades OUTSIDE the area, the near edge becomes the
    reclaim trigger and the other side moves to the nearest structural shelf
    (prior day extreme, 30-day composite level, bid/ask wall, gamma flip).
    Reader feedback called the old always-VAH/VAL pair cognitive friction: a
    +4% up trigger while the actual first decision (the VAL reclaim) sat 1%
    away.
    """
    vp = structure.get("vp_week", {})
    comp = structure.get("vp_comp30", {})
    spot = structure.get("spot_usd")
    vah, val = vp.get("vah"), vp.get("val")
    bull, bear = vah, val

    def shelves():
        # Swing triggers never sit on intraday furniture: no prior-day
        # extremes, no order-book walls — only multi-day structure.
        if profile == "swing":
            candidates = (comp.get("vah"), comp.get("poc"), comp.get("val"),
                          (options or {}).get("flip_usd"))
        else:
            candidates = (structure.get("pdh"), structure.get("pdl"),
                          comp.get("vah"), comp.get("poc"), comp.get("val"),
                          (orderbook or {}).get("top_bid_wall_price"),
                          (orderbook or {}).get("top_ask_wall_price"),
                          (options or {}).get("flip_usd"))
        return [x for x in candidates if isinstance(x, (int, float))]

    if spot is not None and val is not None and spot < val:
        bull = val  # the first reclaim, not the far VAH
        below = [x for x in shelves() if x < spot * (1 - MIN_TRIGGER_DIST_PCT / 100)]
        bear = max(below) if below else val
    elif spot is not None and vah is not None and spot > vah:
        bear = vah  # the first give-back
        above = [x for x in shelves() if x > spot * (1 + MIN_TRIGGER_DIST_PCT / 100)]
        bull = min(above) if above else vah

    closes = structure.get("last_4h_closes") or []
    return {
        "bull_trigger_usd": bull,
        "bear_trigger_usd": bear,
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
        "all week": f"spot CVD 24h ~ {cvd:,} BTC" if cvd is not None else "24h CVD window",
        "this morning": "morning dip and funding spike from the pre-session candles",
    }
