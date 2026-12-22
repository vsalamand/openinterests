"""THE ONE HORIZON RULE (epic-pre-order-review, technical design 2.0.0, AD-63; coach spine AD-52; PRD 4.3 « The horizon »,
PO-REQ-77 to PO-REQ-80, PO-REQ-106): the plan's horizon read from its target, else from the Profile's style, Swing by
default; never from the stop nor from the chart's unit. Recorded, never shown. The review, spotting's readings line,
entry context and structure management read this rule and these windows; none keeps its own.

Vincent, 2026-12-18: « Les trades qui durent moins d'une heure sont des perdants. Les gagnants durent plusieurs
jours. » On account A's trades with a stop and a target, a target under one usual day's move (1 ATR 14 1D) lost and one
at or beyond it won (PRD « The need »). Pure: no clock, no file, no network."""
from __future__ import annotations

from decimal import Decimal

INTRADAY, SWING = "intraday", "swing"
STYLES = (INTRADAY, SWING)
#: WHY THE HORIZON IS WHAT IT IS, recorded with it (contract `horizon.read`)
TARGET_FAR, TARGET_NEAR, PROFILE, DEFAULT = "target_far", "target_near", "profile", "default"
#: THE PROFILE'S STYLE UNTIL ITS SETTING IS BUILT (S5): Swing, the default the setting will carry
DEFAULT_STYLE = SWING

#: EACH HORIZON'S WINDOWS (contract `horizon.windows`, PRD « Units per horizon »), in the names the product reads them
#: by: an ATR or a trend by the market map's unit (« 1h », « 4h », « 1d », « 1w »); a flow or open interest by the
#: tiles' window (`readings.WINDOWS`), the price move with its volume and its open interest by `move` (D9, G2; design
#: 2.1.0, S2); the pools by level name and pivot unit; the volatility and the target's room by
#: the market map's field; the funding to the liquidation and the events in hours; the RSI divergence on two units, the
#: trade's then the one above, the higher said when both stand (design 2.9.0, AD-123; PRD 4.6, PO-REQ-115).
WINDOWS = {
    INTRADAY: {
        "stop_room": "1h",
        "pools": ("PDH", "PDL", "pivots_1h", "equal_1h"),
        "ahead": "1h",
        "flow": "1h",
        "oi": "4h",
        "flow_alone": "1h",
        "move": "1h",
        "funding_to_liq_h": 24,
        "trend_unit": "4h",
        "no_trend_unit": "4h",
        "volatility": "atr1h_median_30d",
        "target_room": "atr_1d_less_day_range",
        "profile": "day",
        "events_h": 24,
        "momentum": ("1h", "4h"),
    },
    SWING: {
        "stop_room": "1h",
        "pools": ("PDH", "PDL", "PWH", "PWL", "PMH", "PML", "pivots_4h", "equal_4h"),
        "ahead": "4h",
        "flow": "4h",
        "oi": "24h",
        "flow_alone": "24h",
        "move": "24h",
        "funding_to_liq_h": 72,
        "trend_unit": "1d",
        "no_trend_unit": "1d",
        "volatility": "volatility_x_90d",
        "target_room": "atr_1w",
        "profile": "week",
        "events_h": 7 * 24,
        "momentum": ("4h", "1d"),
    },
}


def _d(x) -> "Decimal | None":
    return None if x is None else Decimal(str(x))


def read(target, entry, atr_1d, style) -> "tuple[str, str]":
    """`(horizon, reason)` of a plan: a target at least one ATR 14 1D from the entry, swing (`target_far`); closer,
    intraday (`target_near`). With no target, or with no ATR 14 1D read to judge it by (UNKNOWN is never FLAT), the
    Profile's style (`profile`), else Swing (`default`)."""
    if style is not None and style not in STYLES:
        raise ValueError(f"unknown style: {style!r}")
    target, entry, atr_1d = _d(target), _d(entry), _d(atr_1d)
    if target is not None and entry is not None and atr_1d is not None and atr_1d > 0:
        if abs(target - entry) >= atr_1d:
            return SWING, TARGET_FAR
        return INTRADAY, TARGET_NEAR
    if style is not None:
        return style, PROFILE
    return DEFAULT_STYLE, DEFAULT
