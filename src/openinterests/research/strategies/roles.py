"""EVENT OR CONDITION — every criterion of the catalogue and of Momentum's plan filters, in one table (Vincent,
2026-10-13, on the designer's v5):

- an EVENT happened at a candle — a swing high or low swept, a divergence, an A-B-C structure confirmed, a close
  through a level or a high, the shape of the signal candle. It is the trigger: shown in the Signal line with its
  candle and drawn on the chart, NEVER read again (today's price against the swept level, or the divergence read
  anew, would give a false conclusion);
- a CONDITION can genuinely be read again now — the 24h volume, a range of RSI, the trend against its EMA, the ADX,
  the strength against BTC or ETH, a change in %, the open interest's change, the funding. The Checklist lists
  these alone, at detection and now. A condition failing now is information, never an exit.

`role(c)` reads a criterion (its element, and for a level its comparison: a crossing or a sweep is an event, a
close above or below a level a condition); an element missing from the table is an error, never a guess."""
from __future__ import annotations

EVENT, CONDITION, RETIRED = "event", "condition", "retired"

ELEMENTS = {
    # the engine's elements (Momentum's v6 and the kept versions)
    "universe": CONDITION,
    "daily.close_vs_ema": CONDITION, "daily.rsi": CONDITION, "daily.adx": CONDITION,
    "daily.relative_strength_7d": CONDITION, "daily.relative_strength_24h_7d": CONDITION,
    "daily.change_24h": CONDITION, "daily.change_7d": CONDITION,
    "4h.change_24h": CONDITION, "4h.change_7d": CONDITION,
    "ctx.funding": CONDITION, "ctx.oi_vs_72h": CONDITION, "ctx.oi_vs_24h": CONDITION,
    "daily.close_above_20d_high": EVENT, "daily.body": EVENT, "daily.upper_wick": EVENT,
    "4h.structure_abc": EVENT, "divergence": EVENT,
    # the Builder's catalogue
    "m.close_vs_ema": CONDITION, "m.ema_vs_ema": CONDITION, "m.rsi": CONDITION, "m.adx": CONDITION,
    "m.change": CONDITION, "m.volume": CONDITION, "m.volume_change": CONDITION, "m.oi_change": CONDITION,
    "m.funding": CONDITION, "m.relative_strength": CONDITION,
    "m.breakout_high": EVENT, "m.breakdown_low": EVENT, "m.structure_abc": EVENT, "m.structure_abc_short": EVENT,
    "m.body": EVENT, "m.upper_wick": EVENT,
    # a level: by its comparison (`LEVEL_EVENTS`)
    "level.key": CONDITION, "level.condition": CONDITION,
    "retired.market_cap": RETIRED, "retired.breakout_volume": RETIRED,
}
#: a level crossed or swept is an event; a close above, below or within a level is a condition
LEVEL_EVENTS = ("crossed_up", "crossed_down", "swept_above", "swept_below")

#: MOMENTUM'S PLAN FILTERS, as its fiches name them (`market.CRITERIA`)
MOMENTUM_FILTERS = {
    "24 h volume": CONDITION, "trend": CONDITION, "RSI": CONDITION, "ADX": CONDITION, "relative strength": CONDITION,
    "24 h change": CONDITION, "7-day change": CONDITION, "open interest": CONDITION, "funding": CONDITION,
    "structure": EVENT,
}


def role(c: dict) -> str:
    """`event`, `condition` or `retired` of a criterion; KeyError for an element not in the table."""
    e = c["element"]
    if e in ("level.key", "level.condition") and c.get("comparison") in LEVEL_EVENTS:
        return EVENT
    return ELEMENTS[e]
