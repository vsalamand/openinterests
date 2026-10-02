"""A rules-v3 plan fiche for the tests: the review's Coin A (entry 3.500 at
2026-10-02 00:00:31 UTC, stop 3.180, 1 R $75.00), signalled by the 4h candle
of 2026-10-01 20:00–24:00 closing at 3.480 above the confirmed pivot high
3.400 of 2026-10-01 08:00. Maximum price: the lower of 3.500 + 0.5 × 0.32 =
3.660 and 3.180 ÷ 0.90 = 3.5333… → 3.5333, the 10 % stop limit."""
from __future__ import annotations

import copy
import json
from pathlib import Path

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())
AT = "2026-10-02T00:00:31.000Z"

FILTERS_V3 = [
    ("24 h volume", "41200000", "> 5000000", "Hyperliquid dayNtlVlm"),
    ("trend", "close 3.41 > EMA 50 3.02", "above", "Hyperliquid Daily"),
    ("RSI", "64.2", "55 to 75", "Hyperliquid Daily"),
    ("ADX", "27.5", "> 22", "Hyperliquid Daily"),
    ("relative strength", "beats BTC by 0.19 over 7 days", "7 days", "Hyperliquid Daily"),
    ("pivot breakout", "4h close 3.480 > pivot 3.400", "strictly above", "Hyperliquid 4h candles"),
    ("24 h change", "0.062", "<= 0.30", "Hyperliquid 4h candles"),
    ("7-day change", "0.21", "<= 0.60", "Hyperliquid 4h candles"),
    ("cleanliness", "body 0.82, upper wick 0.07", "body >= 0.60, wick <= 0.30",
     "the breakout 4h candle"),
    ("breakout volume", "2.4 to 2.6", ">= 1.8 on the lower bound", "Hyperliquid 15-minute candles"),
    ("open interest", "1061 vs 1000 at 2026-09-29T00:00:12.000Z", "higher than at t − 72 h",
     "Hyperliquid, captured"),
    ("funding", "0.00004", "< 0.0001 per hour", "Hyperliquid asset context"),
]


def v3_fiche(**over) -> dict:
    f = copy.deepcopy(EXAMPLE)
    f.update({
        "plan_id": "mbs-h4-2026-10-02T00-COINA", "version": 3, "scan_id": "h4-2026-10-02T00",
        "breakout_day": "2026-10-01T20:00:00.000Z", "rank": 1, "score": None,
        "time_limit_at": None,
        "signal_expires_at": "2026-10-04T00:00:00.000Z",
        "filters": [{"name": n, "value": v, "rule": r, "source": s, "read_at": AT}
                    for n, v, r, s in FILTERS_V3],
        "signal": {"timeframe": "4h", "level": "3.400", "level_kind": "confirmed 4h pivot high",
                   "pivot_at": "2026-10-01T08:00:00.000Z",
                   "candle_at": "2026-10-01T20:00:00.000Z",
                   "close_at": "2026-10-02T00:00:00.000Z", "close": "3.480", "low": "3.181",
                   "detected_at": AT},
        "entry_window": {"max_price": "3.5333", "max_basis": "10 % stop limit",
                         "level": "3.400", "state": "open", "closed_at": None,
                         "closed_price": None, "first_above_max_at": None},
        "running": None,
        #: The nearest level met above the 4h candle's high: a weekly swing
        #: high of 3.620, (3.620 − 3.500) / 0.32 = +0.38R from the plan price.
        "target": {"price": "3.620", "kind": "weekly swing high",
                   "level_at": "2026-09-09T00:00:00.000Z",
                   "source": "Hyperliquid Daily candles", "share": "1/3",
                   "r_from_plan": "0.38", "anchors": None},
    })
    f.update(over)
    return f
