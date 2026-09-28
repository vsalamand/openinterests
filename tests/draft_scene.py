"""A DRAFT FAMILY AS THE ASSISTANT WOULD WRITE IT, for the case fixed before
the session (mandate MVP 2 T3 §2): when BTC longs have paid a high funding
rate for several hours and the price no longer makes a new 4-hour high,
sell the move back down. With its oracle scenes, written from the rule and
computed by hand before the code is run, and a local stand-in for the
sandbox so the parent's logic runs on any machine."""
from __future__ import annotations

import sys

import pytest

from openinterests.specialists import sandbox

H = 3600
#: A decision at a 4-hour boundary.
T = 1_790_035_200 + 12 * H

SOURCE = '''
from decimal import Decimal
from openinterests.specialists.family import DEC, FIXED, INT, Param, validate

FAMILY = "funding-persistence"
VERSION = 1
NAME = "Funding persistence fade"
JOB = "Sells a rise that longs keep paying for once it stops making new 4-hour highs."
DECISION_H = 4
SERIES = {"candles": 3600, "funding": 7200}
EXITS = {"stop": FIXED, "target": FIXED, "rule_exit": FIXED, "time_stop": FIXED}
EXIT_TEXTS = {"stop": {"long": "Stop hit", "short": "Stop hit"},
              "target": {"long": "Target reached", "short": "Target reached"},
              "rule_exit": {"long": "Back above the high", "short": "Back above the high"},
              "time_stop": {"long": "Time is up", "short": "Time is up"}}
PARAMS = (
    Param("persist_h", INT, "8", "1", "72", "hours", "Persistence", "Hours of high funding."),
    Param("rate_min", DEC, "0.0000125", "0", "0.001", "per hour", "High funding", "Hourly rate."),
    Param("stop_pct", DEC, "1.5", "0.2", "10", "%", "Stop distance", "Above the close."),
    Param("target_r", DEC, "2", "0.5", "5", "R", "Target", "In units of risk."),
    Param("max_hours", INT, "24", "1", "96", "hours", "Time stop", "Hours after the decision."),
    Param("approval_window_min", INT, "15", "5", "60", "min", "Card validity", "Minutes."),
)
MISSING, LOW, NEW_HIGH = "missing_data", "funding_not_high", "new_high"
SILENCES = {MISSING: "a series needed by the rule is missing",
            LOW: "funding was not high for the whole persistence",
            NEW_HIGH: "the last 4-hour candle made a new high"}


def check(values):
    return validate(PARAMS, values)[1]


def _q(x):
    return str(Decimal(x).quantize(Decimal("0.01")))


def evaluate(candles, volumes, decision_ts, values, funding=None):
    p, _r = validate(PARAMS, values)
    heures = [decision_ts - 3600 * k for k in range(p["persist_h"], 0, -1)]
    if funding is None or any(h not in funding for h in heures):
        return {"status": "silent", "why": MISSING, "text": SILENCES[MISSING], "facts": {}}
    if any(funding[h] < p["rate_min"] for h in heures):
        return {"status": "silent", "why": LOW, "text": SILENCES[LOW], "facts": {}}
    blocs = [[decision_ts - 4 * 3600 * (b + 1) + 3600 * k for k in range(4)] for b in (0, 1)]
    if any(t not in candles for bl in blocs for t in bl):
        return {"status": "silent", "why": MISSING, "text": SILENCES[MISSING], "facts": {}}
    dernier = max(candles[t][1] for t in blocs[0])
    avant = max(candles[t][1] for t in blocs[1])
    faits = {"last_high": _q(dernier), "previous_high": _q(avant),
             "funding": str(funding[heures[-1]]), "hours": p["persist_h"]}
    if dernier > avant:
        return {"status": "silent", "why": NEW_HIGH, "text": SILENCES[NEW_HIGH], "facts": faits}
    close = candles[decision_ts - 3600][3]
    stop = close * (1 + p["stop_pct"] / 100)
    cible = close - p["target_r"] * (stop - close)
    plan = {"side": -1, "close_ref": _q(close), "stop": _q(stop), "target": _q(cible),
            "rule_exit_level": _q(avant), "time_stop_ts": decision_ts + p["max_hours"] * 3600,
            "zone_low": _q(close * Decimal("0.998")), "zone_high": _q(close * Decimal("1.002")),
            "expires": decision_ts + p["approval_window_min"] * 60, "t_signal": decision_ts}
    return {"status": "setup", "side": -1, "facts": {**faits, "close": _q(close)}, "plan": plan}


def describe(facts, side, *, price, clock):
    return [f"longs paid {facts['funding']} per hour for {facts['hours']} hours",
            f"4h high {price(facts['last_high'])} under the previous {price(facts['previous_high'])}"]


def reading(side):
    return "Reading: crowded longs that stop pushing tend to unwind."


def rule_text(values):
    p, _r = validate(PARAMS, values)
    return [f"If funding stayed at or above {p['rate_min']} per hour for {p['persist_h']} hours",
            "and the last 4-hour candle made no new high, then sell at the close;",
            "silent otherwise."]


def zone_exit_reason(plan, price):
    return None
'''

VALUES = {"persist_h": "8", "rate_min": "0.0000125", "stop_pct": "1.5", "target_r": "2",
          "max_hours": "24", "approval_window_min": "15"}

NOTE = {"rule": "If longs paid at least 0.0000125 per hour for 8 hours and the last 4-hour "
                "candle made no new high, sell at the close; silent otherwise.",
        "phenomenon": "Longs pay to hold a rise; when the rise stalls they unwind.",
        "where_observed": "Hyperliquid hourly funding and 4h candles aggregated from 1h.",
        "what_data_do_not_prove": "Who holds the longs; whether they unwind.",
        "liquidity_and_costs": "BTC, 0.045 % taker per side, hourly funding paid to the short.",
        "thesis": "Persistent high funding without a new high precedes a pullback.",
        "invalidation_before_entry": "A new 4-hour high.",
        "invalidation_after_entry": "A 1h close above the previous 4-hour high.",
        "freshness": "funding no older than two hours; candles closed at T",
        "cadence": "a few cards a month", "place_in_catalogue":
        "Adds a short on crowded longs; shares BTC with Range Reclaim, not its trigger data."}


def candles(highs_last, highs_before, close=100):
    """Eight 1h candles before T: the previous 4h block, then the last."""
    rows = []
    for k, hh in enumerate(highs_before + highs_last):
        t = T - 8 * H + k * H
        rows.append([t, str(close), str(hh), str(close - 1), str(close), "10"])
    return rows


def funding(rate, hours=8, upto=T - H):
    return [[h, rate] for h in range(upto - (hours - 1) * H, upto + 1, H)]


def scenes():
    carte = {"name": "high funding, no new high", "decision_ts": T,
             "candles": candles([101, 101, 101, 101], [103, 103, 103, 103]),
             "funding": funding("0.00002"),
             "expect": {"status": "setup", "side": -1,
                        "levels": {"close_ref": "100.00", "stop": "101.50", "target": "97.00"}}}
    silence = {"name": "funding not high", "decision_ts": T,
               "candles": candles([101, 101, 101, 101], [103, 103, 103, 103]),
               "funding": funding("0.00001"),
               "expect": {"status": "silent", "why": "funding_not_high"}}
    #: THE BOUNDARY: rows published after T — a rate keyed T, one keyed
    #: T + 1 h, the candle closing after T with a new high — change nothing.
    bord = {**carte, "name": "rows after T are not seen",
            "candles": carte["candles"] + [[T, "100", "110", "99", "100", "10"]],
            "funding": carte["funding"] + [[T, "0.0000001"], [T + H, "0.0000001"]]}
    return [carte, silence, bord]


@pytest.fixture
def local_sandbox(monkeypatch, tmp_path):
    """The parent's logic with the unit replaced by a plain interpreter,
    started in the workspace: `python -I` would import the copies there."""
    def commande(ws, unit, entry="main.py", *, drop=()):
        return [sys.executable, "-I", "-B", "-c",
                f"import os, runpy; os.chdir({str(ws)!r}); runpy.run_path('main.py', run_name='__main__')"]
    monkeypatch.setattr(sandbox, "command", commande)
    return lambda files: sandbox.run(files, root=tmp_path / "sandbox")
