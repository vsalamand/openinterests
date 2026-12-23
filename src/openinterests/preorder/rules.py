"""THE REVIEW'S OWN THRESHOLDS (technical design AD-63, contract `rules.own`): only what no Market data tile judges, each
named by the catalogue id that reads it (`97-pre-order-review/CATALOGUE.md`, its « Catalogue » table and §2). Every
tile notion is imported from `market/readings.py`, never copied here: the strong trend's floor of the tiles
(`TREND_ADX`), the stretch (`STRETCH_ATR`), the Volatility tile's expanding and compressed figures (`EXPANDING`,
`COMPRESSED`) and Data's averages (`LEVELS`). Every window (the pools, the unit of « ahead », the trend's unit, the
funding's hours) is the horizon's (`market/horizon.WINDOWS`), never held here.

The loop (S3) moves only the values below, within bounds, never one imported (PO-REQ-93)."""
from __future__ import annotations

from decimal import Decimal

from openinterests.market import readings

# -- imported, never copied (AD-63, PO-REQ-105) -------------------------------------------------------------------------
#: G5'S « NO TREND » AND ITS STRETCH: the tiles' own rule (ADX 14 under the trend's floor; close beyond the EMA 20 by
#: two ATR 14)
NO_TREND_ADX = readings.TREND_ADX
STRETCH = Decimal(str(readings.STRETCH_ATR))
#: I7 AND G12: the Volatility tile's figure, expanding and compressed (and I7 intraday's 1h ATR against its median)
WIDE = Decimal(str(readings.EXPANDING))
CALM = Decimal(str(readings.COMPRESSED))
#: S2'S FLOWS AND POSITIONING (design 2.1.0, AD-72): judged by the tiles' own functions, called — `perps_pressure` and
#: `spot_pressure` (their share `PRESSURE` and floor `SPOT_FLOOR`, as shown), `positioning` (`OI_MOVE`), `volume_word`
#: (`HEAVY`), `funding` (`FUNDING_HOT_RATE`); the floor read once here, so that a fact never loads the page's modules
#: while it runs
SPOT_FLOOR = readings.spot_floor()

# -- the map's (S1.2): the swing pivots and the equal highs and lows (AD-64) --------------------------------------------
#: A STRICT PIVOT: its high (low) strictly above (under) those of the two closed candles on each side
PIVOT_STRENGTH = 2
#: THE CLOSED CANDLES OF ITS UNIT A PIVOT IS LOOKED FOR IN (1h; 4h for swing pools)
PIVOT_BACK = 72
#: EQUAL HIGHS OR LOWS: two strict pivots of one kind within this many ATR 14 1h of each other
EQUAL_ATR_1H = Decimal("0.1")

# -- the facts' own (S1.3), by catalogue id ------------------------------------------------------------------------------
#: I1: THE STOP CLOSER THAN THIS MANY ATR 14 1H to the entry, in both readings
I1_ATR_1H = Decimal("1")
#: I2: THE STOP BETWEEN A POOL AND THIS MANY ATR 14 1H in front of it; red within `I2_RED_ATR_1H`, amber beyond (the
#: red band is fixed: the loop never moves it, PO-REQ-92)
I2_ZONE_ATR_1H = Decimal("1")
I2_RED_ATR_1H = Decimal("0.25")
#: I3: THE STOP BETWEEN A POOL AND THIS MANY ATR 14 1H beyond it
I3_ATR_1H = Decimal("0.5")
#: I7 INTRADAY: the stop under this many ATR 14 1h now (Mary, round 28); SWING: under this many ATR 14 1D now
I7_STOP_ATR_1H = Decimal("1.5")
I7_STOP_ATR_1D = Decimal("1")
#: G12: THE STOP AT `G12_FROM_ATR_1H` ATR 14 1H NOW OR MORE (the case I1 lets through) but under one usual hour
G12_FROM_ATR_1H = Decimal("1")
#: T1, T2: AN OBSTACLE COUNTS IN THE FIRST PART OF THE PATH, at most this share of it from the entry (T2 is silent in
#: the second half, Mary, round 28)
PATH_SHARE = Decimal("0.5")
#: T2: AN OBSTACLE MORE THAN THIS MANY ATR 14 1H BEFORE THE TARGET
T2_CLEAR_ATR_1H = Decimal("0.25")
#: T2 SWING: the averages swing traders watch, by Data's names (`readings.LEVELS`)
T2_SWING_AVERAGES = tuple(n for n in readings.LEVELS if n.startswith(("EMA 50 ", "SMA 200 ", "VWAP 7D", "VWAP 30D")))
#: T5 SWING: THE TARGET AT THIS MANY ATR 14 1W OR MORE from the entry
T5_ATR_1W = Decimal("1")
#: D7, G10: A STRONG TREND, the history's trend name against the side with ADX 14 at this or more (Mary, round 28; the
#: tiles' floor `TREND_ADX` says a trend, not a strong one)
STRONG_ADX = Decimal("25")
#: D3: AN UNTESTED HIGH (LOW) WITHIN THIS MANY ATR OF THE HORIZON'S « ahead » UNIT from the entry
D3_ATR = Decimal("1")
#: G6: A KEY LEVEL BROKEN AND HELD IN THE LAST HOURS (4 intraday, 24 swing), the entry within this many ATR of the
#: horizon's « ahead » unit on its far side
G6_HOURS = {"intraday": 4, "swing": 24}
G6_ATR = Decimal("1")
#: G11: THE ORDER'S LIQUIDATION WITHIN THIS MANY ATR 14 1H BEYOND THE STOP
G11_ATR_1H = Decimal("0.5")
#: I4: THE LIQUIDATIONS OF THE ORDER'S SIDE BETWEEN ITS ENTRY AND THIS MANY ATR 14 1H BEYOND ITS STOP, at this share of
#: the market's open interest or more (`CATALOGUE.md`: « 1 % or more of OI »)
I4_ATR_1H = Decimal("0.5")
I4_OI_SHARE = Decimal("0.01")
#: D2 SWING: THE FUNDING PAID BY THE ORDER'S SIDE OVER A DAY, at this many R or more at its stop (CATALOGUE.md §2)
D2_DAY_R = Decimal("0.1")
#: D6: THE PREMIUM OVER THE ORACLE IN THE TOP TENTH OF ITS 7 DAYS (the bottom tenth for a short), and at least this much
#: in percent of the oracle (Mary, round 28)
D6_TENTH = Decimal("0.9")
D6_MIN_PCT = Decimal("0.03")
#: D11: THE NEW EXTREME IN THE WINDOW'S LAST CANDLES (design 2.5.0, AD-95); the entry within one ATR 14 1h of it (Mary,
#: round 28)
D11_RECENT = 3

# -- S5's (design 2.5.0) -----------------------------------------------------------------------------------------------
#: G7 SWING: THE UNDERLYING'S WEEKEND OR HOLIDAY CLOSE WITHIN THIS MANY HOURS of the order (Mary, round 28)
G7_HOURS = 72
#: G9 INTRADAY: THE US CASH OPEN WITHIN THIS MANY MINUTES, the stop under this many ATR 14 1h of the US-session hours
G9_MINUTES = 60
G9_ATR_1H_US = Decimal("1")
#: THE BOOK'S (S5.4, AD-97, AD-98; Mary, round 28), intraday only. I5: THE SIZE RESTING WITHIN THIS MANY ATR 14 1H BEYOND
#: THE STOP, below the order's own size at its stop
I5_ZONE_ATR_1H = Decimal("0.25")
#: I5 IS JUDGED ON ITS ZONE ON A READ WHOSE AGGREGATION'S STEP IS AT MOST THIS SHARE OF IT; on a coarser one, on an upper
#: bound of the depth there, firing only when even that bound is below the order (relecteur, S5.4)
I5_STEP_OF_ZONE = Decimal("0.5")
#: D5: WITHIN THIS MANY ATR 14 1H OF THE MID, the size against the order this many times the size with it or more
D5_ZONE_ATR_1H = Decimal("0.5")
D5_TIMES = Decimal("2")
#: T3: A LEVEL BETWEEN THE ENTRY AND THE TARGET HOLDING THIS MANY TIMES THE MEDIAN SIZE OF ITS SIDE'S LEVELS READ, on
#: two reads 25 to 35 seconds apart at the same aggregation (phantom walls filtered)
T3_TIMES = Decimal("5")
#: S6'S PROFILES (design 2.8.0, AD-112): A HEAVY NODE, a run of rows each at this many times the session's mean row or
#: more (the review's own, no tile judges a heavy row); A THIN NODE, a run at the volume tile's « thin » ratio or less
#: between two heavy ones (`readings.THIN`, imported, never copied: `tests/test_thresholds_by_import.py`)
HEAVY_NODE_X = Decimal("1.5")
THIN_NODE_X = Decimal(readings.THIN)
#: T6: THIS SHARE OF THE PATH OR MORE INSIDE THE SESSION'S HEAVY NODES (AD-113)
T6_SHARE = Decimal("0.5")
#: I5 SWING'S DEPTH KEPT OVER 24 HOURS (AD-115, AD-116): a read every this many seconds, the median over this many
#: reads reaching the zone at least (12 hours), « Book depth » not read when the newest is this many seconds old
DEPTH_EVERY_S = 900
DEPTH_MIN_READS = 48
DEPTH_STALE_S = 1_800
#: S7 (design 2.8.0, AD-118 to AD-120). G13: THE ACCOUNTS RATIO AT THIS PERCENTILE OF ITS 30 DAYS OR ABOVE (a long: the
#: share of the hours at or under it; a short in mirror, the share at or over it)
G13_PERCENTILE = Decimal("0.9")
#: I8: DVOL'S LAST CLOSE RANKED THIS HIGH OR HIGHER AMONG THE 720 HOURS BEFORE IT (its top 20 %)
I8_RANK = Decimal("0.8")
#: G8: A RELEASE WITHIN THIS MANY HOURS OF THE ORDER'S INSTANT, by horizon
G8_HOURS = {"intraday": 24, "swing": 7 * 24}
#: THE DEPTH MARKETS AT MOST, and how long a coin whose map was built stays one
DEPTH_MARKETS = 24
DEPTH_WANTED_S = 7 * 86_400
