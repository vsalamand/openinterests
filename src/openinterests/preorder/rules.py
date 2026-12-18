"""THE REVIEW'S OWN THRESHOLDS (technical design AD-63, contract `rules.own`): only what no Market data tile judges. Every
tile notion is imported from `market/readings.py`, never copied here.

The map's (S1.2): the swing pivots and the equal highs and lows (AD-64), the rule of the validated mock-ups
(`97-pre-order-review/scripts/world.py`)."""
from __future__ import annotations

from decimal import Decimal

#: A STRICT PIVOT: its high (low) strictly above (under) those of the two closed candles on each side
PIVOT_STRENGTH = 2
#: THE CLOSED CANDLES OF ITS UNIT A PIVOT IS LOOKED FOR IN (1h; 4h for swing pools)
PIVOT_BACK = 72
#: EQUAL HIGHS OR LOWS: two strict pivots of one kind within this many ATR 14 1h of each other
EQUAL_ATR_1H = Decimal("0.1")
