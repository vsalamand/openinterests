"""LOT C3 — RDT SWING'S FIVE DECIDING STEPS (Market, Selection, Levels, Ranking, Planning), pure functions reading
the rules of a versioned file (framing `openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5,
lot C3; the rules, `03-specifications-des-moteurs.md` revision 4).

THE CONFORMANCE CASES are not written here: they are an independent oracle's, computed by hand from 03 alone, under
`tests/fixtures/rdt_swing/` (see its README). This file loads every case and runs the module on it, mapping the
module's output to the oracle's vocabulary. The tests written here prove only what the oracle cannot see: purity, the
numbers read from the rules file, the identity every output carries, « not evaluable » for a missing input.
"""
from __future__ import annotations

import ast
import copy
import json
import os
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import rdt_swing as rs
from openinterests.ideas import registry, system_rules

MODULE = Path(rs.__file__)
DAY, H4 = 86_400_000, 14_400_000
RULES = system_rules.load("rdt-swing", 1)


# -- a plain series, for the tests of what the oracle cannot see ----------------------------------------------------

def _series(days: int = 230, tail=(), wick_up: float = 0.996) -> tuple:
    """4h candles rising 0.08 % a candle, then the multipliers of `tail` (its rising candles with a longer lower
    wick); the daily candles composed of them."""
    prices, p = [], 100.0
    for i in range(days * 6 - len(tail)):
        p *= 1.0008
        prices.append(p)
    for m in tail:
        p *= m
        prices.append(p)
    four, prev, n0 = [], prices[0], days * 6 - len(tail)
    for i, c in enumerate(prices):
        o = prev
        wick = wick_up if i >= n0 and c > o else 0.999
        four.append({"t": i * H4, "o": D(f"{o:.6f}"), "h": D(f"{max(o, c) * 1.001:.6f}"),
                     "l": D(f"{min(o, c) * wick:.6f}"), "c": D(f"{c:.6f}"), "v": D(100 + i % 7)})
        prev = c
    daily = []
    for d in range(days):
        ks = four[d * 6:(d + 1) * 6]
        daily.append({"t": d * DAY, "o": ks[0]["o"], "h": max(k["h"] for k in ks), "l": min(k["l"] for k in ks),
                      "c": ks[-1]["c"], "v": sum(k["v"] for k in ks)})
    return daily, four


#: a pullback of 18 candles, then a rise: the turn comes at the 1 372nd 4h close, with a = 4 (found by running it)
PULLBACK = (0.995,) * 18 + (1.006,) * 12
TURN = 1372


def _cut(daily, four, n):
    instant = four[n - 1]["t"] + H4
    return [k for k in daily if k["t"] + DAY <= instant], four[:n], instant


def _chain(rules=RULES, n=TURN, mode="absolute-trend"):
    daily, four, instant = _cut(*_series(tail=PULLBACK), n)
    m = rs.market(daily, four, rules, instant, mode=mode, reference="X")
    asset = {"coin": "X", "daily": daily, "four_h": four, "volume_24h_usd": D(6_000_000), "volume_x_24h": D("1.3"),
             "levels": [D(500)]}
    sel = rs.selection(asset, m, rules, instant)
    lv = rs.levels(asset, sel, rules, instant)
    rk = rs.ranking([lv], rules, instant)
    pl = rs.planning(lv, m, rules, instant, daily=daily, four_h=four, levels=asset["levels"], tick=D("0.01"))
    return m, sel, lv, rk, pl


# -- purity: no order, no account, no network, no clock, no file ----------------------------------------------------

FORBIDDEN_PACKAGES = ("openinterests.orders", "openinterests.account", "openinterests.execution")
FORBIDDEN_MODULES = ("urllib.request", "http.client", "socket", "requests", "httpx")


def test_importing_the_engines_loads_no_order_account_execution_or_network_module():
    code = "import sys, openinterests.ideas.rdt_swing; print('\\n'.join(sorted(sys.modules)))"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True).stdout
    loaded = set(out.split())
    assert "openinterests.ideas.rdt_swing" in loaded
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN_PACKAGES) or m in FORBIDDEN_MODULES) == []


def test_the_engines_module_reads_no_clock_and_no_file():
    names = set()
    for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.add((node.module or "").split(".")[0])
        elif isinstance(node, ast.Call) and getattr(node.func, "id", None) == "open":
            names.add("open()")
    assert names & {"time", "datetime", "os", "pathlib", "io", "random", "open()", "json"} == set()


def test_no_rule_value_is_written_in_the_code():
    # the only numbers are the rule's shape — 0, 1 and 2 (a box's ±1, the last two pivots, a median's middle) — and
    # the length of a day and of an hour; every threshold, period and multiple is read from the rules file
    allowed = {0, 1, 2, 3_600_000, 86_400_000}
    found = {n.value for n in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8")))
             if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)}
    assert found - allowed == set()


def _kept(mode="absolute-trend", s=1, setup="compression", N="110", I="100") -> dict:
    """An M3 output by hand: a kept asset with its level — what planning reads."""
    sel = dict(rs.Rules(RULES).identity(mode=mode, kind="selection", instant_ms=TURN * H4),
               coin="X", side={1: "long", -1: "short"}[s], s=s, status="kept", box=None)
    return dict(sel, status="level", setup_id=setup, N=N, I=I, selection=sel)


def test_a_value_changed_in_the_rules_changes_the_decision():
    m = _chain()[0]
    assert m["window_open"] and m["window"]["ends_ms"] - m["window"]["opened_ms"] == 6 * H4
    other = copy.deepcopy(RULES)
    other["parameters"]["M1"]["window_4h_candles"]["value"] = 1
    w1 = _chain(rules=other)[0]["window"]
    assert w1["ends_ms"] - w1["opened_ms"] == H4
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    plans = []
    for bound in (0.2, 0.4):
        other = copy.deepcopy(RULES)
        other["parameters"]["M5"]["entry_bound_atr_daily"]["value"] = bound
        plans.append(rs.planning(_kept(), m, other, instant, daily=daily, four_h=four, levels=[], tick="0.01"))
    assert D(plans[1]["E"]) - D("110") == 2 * (D(plans[0]["E"]) - D("110")) > 0


# -- the identity every output carries: the registry takes it unchanged --------------------------------------------

def test_every_output_carries_its_identity_and_is_accepted_by_the_registry(tmp_path):
    m, sel, lv, rk, _ = _chain()
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    pl = rs.planning(_kept(), m, RULES, instant, daily=daily, four_h=four, levels=[], tick="0.01")
    assert pl["kind"] == "plan" and pl["setup_id"] == "compression" and pl["status"] in ("planned", "refused")
    rows = [m, sel, lv, pl] + rk
    for row in rows:
        assert (row["system_id"], row["version"], row["sha256"]) == ("rdt-swing", 1, RULES["sha256"])
        assert row["mode"] == "absolute-trend" and "setup_id" in row and row["close_ms"] == instant
        json.dumps(row)                                  # plain JSON: numbers as Decimal strings
    assert m["setup_id"] is None and sel["setup_id"] is None
    flat = [{k: v for k, v in r.items() if k not in ("levelled", "selection")} for r in rows]
    assert registry.append(tmp_path, flat) == len(flat)


# -- « not evaluable »: never a pass, never a fail -------------------------------------------------------------------

def test_a_candle_still_open_at_the_instant_makes_the_market_not_evaluable():
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    m = rs.market(daily, four, RULES, instant - 1, mode="absolute-trend", reference="X")
    assert (m["state"], m["a"], m["window_open"]) == ("not_evaluable", None, False)


def test_a_missing_last_candle_makes_the_market_not_evaluable():
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    m = rs.market(daily, four[:-1], RULES, instant, mode="absolute-trend", reference="X")
    assert m["state"] == "not_evaluable"


def test_a_missing_volume_makes_the_asset_not_evaluable_never_left_out():
    m = _chain()[0]
    assert m["plans_allowed"]
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    asset = {"coin": "X", "daily": daily, "four_h": four, "volume_24h_usd": None, "volume_x_24h": D("1.3"),
             "levels": []}
    sel = rs.selection(asset, m, RULES, instant)
    assert (sel["status"], sel["box"]) == ("not_evaluable", "liquid")


def test_an_armed_plan_is_not_cancelled_for_a_missing_input_alone():
    m = _chain()[0]
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    lv = _kept()
    lv["selection"] = dict(lv["selection"], status="not_evaluable", box="volume")
    armed = {"side": "long", "s": 1, "I": "100", "setup_id": "compression"}
    pl = rs.planning(lv, m, RULES, instant, daily=daily, four_h=four, levels=[], tick="0.01", armed=armed)
    assert (pl["status"], pl["kind"]) == ("not_verified", "plan")


def test_in_absolute_trend_the_comparison_box_is_not_applicable_never_a_pass():
    assert rs._box_held_or_gave({"mode": "absolute-trend"}) == ("not_applicable", None)


# -- the oracle's hand cases -----------------------------------------------------------------------------------------

FIXTURES = Path(__file__).parent / "fixtures" / "rdt_swing"
STEPS = ("m1_market", "m2_selection", "m3_levels", "m4_ranking", "m5_planning")


def _cases():
    out = []
    for step in STEPS:
        p = FIXTURES / f"{step}.json"
        if p.exists():
            doc = json.loads(p.read_text(encoding="utf-8"))
            out += [pytest.param(step, c, id=f"{step}:{c.get('id')}") for c in doc.get("cases", [])]
    return out
