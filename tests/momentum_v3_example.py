"""A rules-v3 plan fiche for the tests: the review's Coin A as a CONDITIONAL
plan sent before the move. Structure on 4h candles: A the leg's low 3.050
(2026-09-29 12:00), B the pivot high 3.500 (2026-09-30 20:00) — the entry
level —, C the higher low 3.1801 (2026-10-01 08:00), stop one step under it,
3.180; last close 3.420 at 2026-10-02 00:00, detected at 00:00:31 UTC.
1R = 0.32, size 234.37, 1R $75. Entry zone 3.500 → 3.5333, the lower of
3.500 + 0.5 × 0.32 = 3.660 and 3.180 ÷ 0.90 = 3.5333…, the 10 % stop limit.
Target: the weekly swing high 3.620, credible, above the zone (+0.25R at the buy limit 3.5333); the previous
week low 3.550 under it is shown, a former support."""
from __future__ import annotations

import copy
import json
from pathlib import Path

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())
AT = "2026-10-02T00:00:31.000Z"
PID = "mbs-COINA-2026093020-2026100108"

FILTERS_V3 = [
    ("24 h volume", "41200000", "> 5000000", "Hyperliquid dayNtlVlm"),
    ("trend", "close 3.41 > EMA 50 3.02", "above", "Hyperliquid Daily"),
    ("RSI", "64.2", "55 to 75", "Hyperliquid Daily"),
    ("ADX", "27.5", "> 22", "Hyperliquid Daily"),
    ("relative strength", "beats BTC by 0.19 over 7 days", "7 days", "Hyperliquid Daily"),
    ("structure", "pivot high 3.500 then higher low 3.1801 > 3.050, close 3.420 between",
     "confirmed, unbroken", "Hyperliquid 4h candles"),
    ("24 h change", "0.062", "<= 0.30", "Hyperliquid 4h candles"),
    ("7-day change", "0.21", "<= 0.60", "Hyperliquid 4h candles"),
    ("open interest", "1061 vs 1000 at 2026-09-29T00:00:12.000Z", "higher than at t − 72 h",
     "Hyperliquid, captured"),
    ("funding", "0.00004", "< 0.0001 per hour", "Hyperliquid asset context"),
]
TARGET = {"price": "3.620", "kind": "weekly swing high", "level_at": "2026-09-09T00:00:00.000Z",
          "source": "Hyperliquid Daily candles", "share": "1/3", "r_from_plan": "0.63",
          "anchors": None,
          "obstacles": [
              {"price": "3.550", "kind": "previous week low", "at": "2026-09-22T00:00:00.000Z",
               "r_from_plan": "0.37", "credible": False,
               "why": "a former support, not a resistance"},
              {"price": "3.620", "kind": "weekly swing high", "at": "2026-09-09T00:00:00.000Z",
               "r_from_plan": "0.63", "credible": True,
               "why": "a resistance with no Daily close above it since it formed"}]}


def v3_fiche(**over) -> dict:
    f = copy.deepcopy(EXAMPLE)
    f.update({
        "plan_id": PID, "version": 3, "scan_id": "h4-2026-10-02T00",
        "breakout_day": "2026-09-30T20:00:00.000Z", "rank": 1, "score": None,
        "time_limit_at": None, "scan_at": AT,
        "entry": {"mode": "conditional", "price": "3.500", "at": AT, "recomputed": False},
        "signal_expires_at": "2026-10-04T00:00:31.000Z",
        "filters": [{"name": n, "value": v, "rule": r, "source": s, "read_at": AT}
                    for n, v, r, s in FILTERS_V3],
        "signal": {"timeframe": "4h", "kind": "pivot high, then a higher low",
                   "entry": "3.500", "entry_at": "2026-09-30T20:00:00.000Z",
                   "low": "3.1801", "low_at": "2026-10-01T08:00:00.000Z",
                   "origin": "3.050", "origin_at": "2026-09-29T12:00:00.000Z",
                   "confirmed_at": "2026-10-01T20:00:00.000Z", "last_close": "3.420",
                   "last_close_at": "2026-10-02T00:00:00.000Z", "detected_at": AT},
        "entry_window": {"level": "3.500", "max_price": "3.5333",
                         "max_basis": "10 % stop limit", "state": "waiting",
                         "triggered_at": None, "triggered_price": None, "closed_at": None,
                         "closed_price": None, "target_reached_at": None,
                         "first_above_max_at": None},
        "running": None, "target": copy.deepcopy(TARGET),
        #: the plan's reference price: the detection's mark 3.450 (`targets.plan_rr`)
        "execution": dict(EXAMPLE["execution"], suggested=dict(
            EXAMPLE["execution"]["suggested"], entry_price="3.450")),
    })
    f.update(over)
    return f
