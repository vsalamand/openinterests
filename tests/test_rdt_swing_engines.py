"""LOT C3 — RDT SWING'S FIVE DECIDING STEPS (Market, Selection, Levels, Ranking, Planning), pure functions reading
the rules of a versioned file (framing `openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5,
lot C3; the rules, `03-specifications-des-moteurs.md` revision 5).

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
    rk = rs.ranking([lv], rules, instant, volume_x_4h={})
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

def test_a_candle_still_in_progress_at_the_instant_is_never_read():
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    rising = dict(four[-1], t=four[-1]["t"] + H4, c=four[-1]["c"] * 2, h=four[-1]["c"] * 2)   # closes at instant + 4h
    day = dict(daily[-1], t=daily[-1]["t"] + DAY, c=daily[-1]["c"] / 2)
    base = rs.market(daily, four, RULES, instant, mode="absolute-trend", reference="X")
    trap = rs.market(daily + [day], four + [rising], RULES, instant, mode="absolute-trend", reference="X")
    assert trap == base and base["window_open"]


def test_a_missing_last_4h_candle_makes_the_score_not_evaluable_never_the_countermove():
    # 03 « Cas limites »: nothing new, nothing cancelled for that sole motive; the window runs on (rev. 5, M1-3)
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN + 1)
    m = rs.market(daily, four[:-1], RULES, instant, mode="absolute-trend", reference="X")
    assert (m["state"], m["n"], m["a"]) == ("up", None, None)
    assert m["window_open"] and m["window"]["opened_ms"] == instant - H4 and m["factor"] is None


def test_a_missing_last_daily_candle_makes_the_market_not_evaluable():
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    m = rs.market(daily[:-1], four, RULES, instant + DAY, mode="absolute-trend", reference="X")
    assert (m["state"], m["window_open"], m["plans_allowed"]) == ("not_evaluable", False, False)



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


def test_in_absolute_trend_the_selection_itself_says_its_strengths_are_not_applicable():
    # review of #1584, minor 7: « sans objet » is the module's word, never the test harness's
    m = _chain()[0]
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    asset = {"coin": "X", "daily": daily, "four_h": four, "volume_24h_usd": D(6_000_000), "volume_x_24h": D("1.3"),
             "levels": []}
    sel = rs.selection(asset, m, RULES, instant)
    assert (sel["countermove_rs"], sel["background_rs"]) == ("not_applicable", "not_applicable")


# -- the review of #1584 (03 rev. 5, M1-12, M1-13, M1-14, M5-5) ------------------------------------------------------

def test_a_close_beyond_I_cancels_the_plan_even_when_another_input_is_missing():
    # M5-5: each cancellation reason is judged with what it reads; the market not evaluable suspends only its own
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    below = dict(four[-1], c=D(50), l=D(49))
    market = {"mode": "absolute-trend", "state": "not_evaluable", "plans_allowed": False}
    armed = {"side": "long", "s": 1, "I": "100", "setup_id": "compression"}
    pl = rs.planning(_kept(), market, RULES, instant, daily=daily, four_h=four[:-1] + [below], levels=[], tick="0.01",
                     armed=armed)
    assert (pl["status"], pl["reason"]) == ("cancelled", "closed_beyond_invalidation")


def test_a_countermove_ended_without_window_cancels_for_its_own_reason():
    # review minor 5: « window closed » only when the countermove's own window closed
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    market = {"mode": "absolute-trend", "state": "up", "plans_allowed": False, "countermove": None,
              "window": {"opened_ms": 1, "ends_ms": 2, "closed_ms": 2, "reason": "elapsed"},
              "last_countermove": {"kind": "pullback", "end_reason": "start_point_regained", "turn_ms": None}}
    armed = {"side": "long", "s": 1, "I": "100", "setup_id": "compression"}
    pl = rs.planning(_kept(), market, RULES, instant, daily=daily, four_h=four, levels=[], tick="0.01", armed=armed)
    assert (pl["status"], pl["reason"]) == ("cancelled", "countermove_ended:start_point_regained")


#: a fall of 18 candles, three flat ones, then one close far above the start point
REGAIN = (0.995,) * 18 + (1.0,) * 3 + (1.2,)


def test_a_missing_4h_candle_never_hides_a_close_beyond_the_frozen_start_point():
    # M1-12: the hole makes the score unevaluable for 12 closes; the end of the Repli by a close above H reads no score
    daily, four, instant = _cut(*_series(tail=REGAIN), 230 * 6)
    m = rs.market(daily, four[:-4] + four[-3:], RULES, instant, mode="absolute-trend", reference="X")
    assert m["n"] is None and m["state"] == "up"
    assert m["countermove"]["end_reason"] == "start_point_regained" and m["countermove"]["ended_ms"] == instant


def test_a_missing_4h_candle_never_stops_a_countermove_from_starting():
    # M1-12: the start of a Repli reads the closes and ATR_j, not the score
    daily, four, instant = _cut(*_series(tail=(0.995,) * 18), 230 * 6)
    # the first falling candle is missing: the Repli starts a few closes later, inside the 12 the hole spoils
    m = rs.market(daily, four[:-18] + four[-17:], RULES, instant, mode="absolute-trend", reference="X")
    whole = rs.market(daily, four, RULES, instant, mode="absolute-trend", reference="X")
    assert whole["countermove"]["start_ms"] == m["countermove"]["start_ms"] < instant - 6 * H4


def test_an_old_hole_never_switches_a_market_off():
    # M1-13: a daily candle missing 200 days ago is read by no short measure today; the SMAs run on present candles
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    m = rs.market(daily[:20] + daily[21:], four, RULES, instant, mode="absolute-trend", reference="X")
    assert m["state"] == "up" and m["n"] is not None


def test_an_old_4h_hole_is_read_by_no_daily_box_nor_by_the_4h_compression_window():
    # M1-13: the daily boxes read no 4h candle; the Compression bonus reads the last 12 4h candles only — evaluable
    # with a hole 1 270 candles back, « not evaluable » with one among its 12
    m = _chain()[0]
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)

    def asset(four_h):
        return {"coin": "X", "daily": daily, "four_h": four_h, "volume_24h_usd": D(6_000_000),
                "volume_x_24h": D("1.3"), "levels": []}

    old = rs.selection(asset(four[:100] + four[101:]), m, RULES, instant)
    assert old["status"] != "not_evaluable" and old["box"] == "orderly_daily"
    assert old["bonuses"]["compression"] is not None
    recent = rs.selection(asset(four[:-5] + four[-4:]), m, RULES, instant)
    assert recent["bonuses"]["compression"] is None


def test_too_short_a_history_for_an_event_is_not_evaluable_never_no_event():
    # review minor 4: flat closes, 60 days — the SMA 100 and 200 of a day cannot be computed
    daily = [{"t": i * DAY, "o": D(10), "h": D(11), "l": D(9), "c": D(10), "v": D(1)} for i in range(60)]
    with pytest.raises(rs._NOT_EVALUABLE):
        rs._daily_events(daily, 1, rs.Rules(RULES), 60 * DAY)


def test_a_4h_history_shorter_than_the_rules_read_is_not_evaluable():
    # M2-10: under the start point's lookback, the Repli and the window are « not evaluable », never « no Repli »: the
    # selection is not evaluable (never empty), and an armed plan is not cancelled for that alone
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    m = rs.market(daily, four[-30:], RULES, instant, mode="absolute-trend", reference="X")
    assert (m["state"], m["n"], m["plans_allowed"], m["countermove_evaluable"]) == ("up", None, False, False)
    assert "history" in m["reason"]
    asset = {"coin": "X", "daily": daily, "four_h": four, "volume_24h_usd": D(6_000_000), "volume_x_24h": D("1.3"),
             "levels": []}
    assert rs.selection(asset, m, RULES, instant)["status"] == "not_evaluable"
    armed = {"side": "long", "s": 1, "I": "100", "setup_id": "compression"}
    pl = rs.planning(_kept(), m, RULES, instant, daily=daily, four_h=four, levels=[], tick="0.01", armed=armed)
    assert pl["status"] == "not_verified"


# -- the second review of #1584 (03 rev. 5, M1-14 rewritten, M1-15, M2-9, M2-10) -------------------------------------

def test_a_hole_among_the_pivots_candles_makes_the_score_not_evaluable():
    # M1-15: box 2 reads the 4h candles of the last 10 days; a hole 30 candles back is among them (not among the 13)
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    assert rs.market(daily, four, RULES, instant, mode="absolute-trend", reference="X")["n"] is not None
    m = rs.market(daily, four[:-30] + four[-29:], RULES, instant, mode="absolute-trend", reference="X")
    assert m["n"] is None and m["state"] == "up"


def test_a_hole_between_the_last_big_candle_and_now_makes_the_score_not_evaluable():
    # M1-15: box 5 reads from the 20 candles before the last big candle to this close; a hole 70 candles back, after a
    # big candle 80 back, is read by box 5 alone
    daily, four = _series()
    j = len(four) - 80
    four = four[:j] + [dict(four[j], h=four[j]["c"] * D("1.05"))] + four[j + 1:]
    instant = four[-1]["t"] + H4
    assert rs.market(daily, four, RULES, instant, mode="absolute-trend", reference="X")["n"] is not None
    m = rs.market(daily, four[:-70] + four[-69:], RULES, instant, mode="absolute-trend", reference="X")
    assert m["n"] is None


def test_the_volume_penalty_reads_its_21_days_contiguous():
    # M1-15: a daily hole 18 days back is outside ATR_j's 15 candles but inside the penalty's 21
    daily, four, instant = _cut(*_series(tail=PULLBACK), TURN)
    m = rs.market(daily[:-18] + daily[-17:], four, RULES, instant, mode="absolute-trend", reference="X")
    assert m["state"] == "up" and m["n"] is None


def test_enough_history_counts_the_days_since_the_first_daily_candle():
    # M2-9: 200 days since the market's first daily candle, one of them missing, is enough history
    daily = [{"t": i * DAY, "o": D(10), "h": D(11), "l": D(9), "c": D(10), "v": D(1)} for i in range(200)]
    ctx = {"r": rs.Rules(RULES), "daily": daily[:50] + daily[51:], "instant": 200 * DAY}
    assert rs._box_history(ctx)[0] == "pass"


def _json(x):
    return json.loads(json.dumps(x))


SAME = ("state", "n", "a", "boxes", "penalties", "countermove", "last_countermove", "window", "window_open",
        "plans_allowed", "factor", "countermove_evaluable", "carry")


@pytest.mark.parametrize("k", range(TURN - 3, TURN + 8))
def test_the_next_close_from_the_prior_state_equals_the_full_replay(k):
    # M1-14: the state of M1 is carried by the registry — the output at close k, read back as JSON, continues on the
    # candles closed since (here a sliding window of the last 200 4h candles) to the same output as a full replay
    daily, four, _ = _cut(*_series(tail=PULLBACK), k + 1)
    prior = _json(rs.market(daily, four[:-1], RULES, four[-1]["t"], mode="absolute-trend", reference="X"))
    instant = four[-1]["t"] + H4
    full = rs.market(daily, four, RULES, instant, mode="absolute-trend", reference="X")
    step = rs.market(daily, four[-200:], RULES, instant, mode="absolute-trend", reference="X", prior=prior)
    assert {f: step[f] for f in SAME} == {f: _json(full)[f] for f in SAME}
    assert full["carry"]["close_ms"] == instant


def test_a_prior_state_on_a_window_too_short_for_the_start_point_is_not_evaluable():
    # M2-10 with M1-14: the candles given must cover the start point's lookback before the first close continued
    daily, four, _ = _cut(*_series(tail=PULLBACK), TURN + 1)
    prior = _json(rs.market(daily, four[:-1], RULES, four[-1]["t"], mode="absolute-trend", reference="X"))
    m = rs.market(daily, four[-20:], RULES, four[-1]["t"] + H4, mode="absolute-trend", reference="X", prior=prior)
    assert (m["countermove_evaluable"], m["plans_allowed"]) == (False, False)


# -- the oracle's hand cases -----------------------------------------------------------------------------------------
#
# Every case of `tests/fixtures/rdt_swing/m*.json` runs here; only the keys present in its `expected` are asserted
# (README, « A case »), nested ones included. The functions below only translate: the oracle's inputs into the
# module's arguments, the module's output into the oracle's words. No expected value is written here.

FIXTURES = Path(__file__).parent / "fixtures" / "rdt_swing"
STEPS = ("m1_market", "m2_selection", "m3_levels", "m4_ranking", "m5_planning")


def _expand(series: "dict | None") -> list:
    """The README's compact series, read by the oracle's own reference reading (`check_hand_values.expand`)."""
    if series is None:
        return []
    import importlib.util
    spec = importlib.util.spec_from_file_location("rdt_swing_hand_values", FIXTURES / "check_hand_values.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.expand(series)


def _cases():
    out = []
    for step in STEPS:
        p = FIXTURES / f"{step}.json"
        if p.exists():
            doc = json.loads(p.read_text(encoding="utf-8"))
            out += [pytest.param(step, c, id=c["id"]) for c in doc.get("cases", [])]
    return out


SIDE_S = {"long": 1, "short": -1}
STATE = {"up": "Hausse", "down": "Baisse", "range": "Range", "not_evaluable": "non évaluable"}
STATE_BACK = {v: k for k, v in STATE.items()}
BOX_NAMES = {"liquid": "Liquide", "history": "Assez d'histoire", "right_side": "Du bon côté",
             "orderly_daily": "Journalier ordonné", "not_extended": "Pas trop étendu",
             "held_or_gave": "A tenu / a cédé", "volume": "Poussé par du volume", "room": "De la place"}
RESULTS = {"pass": "pass", "fail": "fail", "not_evaluable": "non évaluable", "not_applicable": "sans objet"}
BONUS_NAMES = {"record": "Record", "daily_event": "Événement journalier", "compression": "Compression",
               "continuation": "Continuation"}
SCORE_BOXES = ("net_move", "pivots", "wicks", "heikin_ashi", "big_candle", "volume", "stacked")


def _turn_name(kind):
    return {"pullback": "Support trouvé", "bounce": "Rebond essoufflé"}[kind]


def _countermove(cm: "dict | None", s: int):
    if cm is None:
        return None
    ended = {"turn": _turn_name(cm["kind"]),
             "start_point_regained": "clôture au-dessus du H figé" if s > 0 else "clôture au-dessous du B figé",
             "no_turn_in_time": "60 bougies sans support", "background_changed": "changement d'état de fond"}
    return {"kind": {"pullback": "Repli", "bounce": "Rebond"}[cm["kind"]], "extreme": cm["start_close"],
            "extreme_candle_t": cm["start_candle_ms"], "atr_j": cm["atr_j"], "threshold": cm["threshold"],
            "started_candle_t": cm["start_ms"] - H4, "status": "ongoing" if cm["ended_ms"] is None else "ended",
            "ended_by": ended.get(cm["end_reason"]),
            "ended_candle_t": None if cm["ended_ms"] is None else cm["ended_ms"] - H4}


def _m1(case):
    ref = case["inputs"]["reference"]
    m = rs.market(_expand(ref["daily"]), _expand(ref["h4"]), RULES, case["instant_ms"], mode=case["mode"],
                  reference=ref["name"])
    s = rs._side(m["state"]) or SIDE_S[case["side"]]
    at = [e for e in m["events"] if e["at_ms"] == case["instant_ms"]]
    event = None
    for e in at:
        if e["event"] == "turn":
            event = _turn_name(e["kind"])
        elif e["event"] in ("pullback_started", "bounce_started") and event is None:
            event = "Repli" if e["event"] == "pullback_started" else "Rebond"
    w = m["window"]
    window = {"open": m["window_open"]}
    if w is not None:
        window.update(opened_candle_t=w["opened_ms"] - H4,
                      closed_by={"elapsed": "6 bougies écoulées", "aligned_score_below": "a < 3",
                                 "background_changed": "changement d'état de fond"}.get(w["reason"]))
    evaluable = m["n"] is not None
    return {"background": STATE[m["state"]], "allowed_side": {1: "long", -1: "short"}.get(rs._side(m["state"])),
            "universe": "non évaluable" if m["state"] == "not_evaluable" else "évaluable",
            "boxes": [m["boxes"][k] for k in SCORE_BOXES] if evaluable else None,
            "penalties": m["penalties"], "n": m["n"] if evaluable else "non évaluable",
            "a": (int(D(m["a"])) if m["a"] is not None else None) if evaluable else "non évaluable",
            "event_at_instant": event, "counter_move": _countermove(m["countermove"], s),
            "last_counter_move": _countermove(m["last_countermove"], s), "window": window,
            "size_factor": {None: None, "1": "1", "0.5": "1/2"}[m["factor"]], "plans_may_exist": m["plans_allowed"]}


def _market_from(given: dict, mode: str) -> dict:
    """The oracle's M1 state (an M2 input) as the module's market output."""
    cm = given.get("counter_move")
    window = given.get("window") or {}
    mine = None
    if cm:
        turned = cm.get("ended_by") in ("Support trouvé", "Rebond essoufflé")
        mine = {"kind": {"Repli": "pullback", "Rebond": "bounce"}[cm["kind"]],
                "start_candle_ms": cm["extreme_candle_t"], "start_ms": cm["started_candle_t"] + H4,
                "turn_ms": cm["ended_candle_t"] + H4 if turned else None}
    alive = bool(cm) and cm.get("status") == "ongoing"
    return {"mode": mode, "state": STATE_BACK[given["background"]], "reference": given.get("reference"),
            "countermove": mine, "window_open": bool(window.get("open")),
            "plans_allowed": alive or bool(window.get("open"))}


def _asset(given: dict) -> dict:
    return {"coin": given["name"], "daily": _expand(given.get("daily")), "four_h": _expand(given.get("h4")),
            "volume_24h_usd": given.get("volume_24h_usd"), "volume_x_24h": given.get("volume_x_24h"),
            "levels": given.get("daily_levels")}


def _m2(case):
    inp = case["inputs"]
    ref = inp.get("reference")
    reference = {"daily": _expand(ref["daily"]), "four_h": _expand(ref["h4"])} if ref else None
    sel = rs.selection(_asset(inp["asset"]), _market_from(inp["market"], case["mode"]), RULES, case["instant_ms"],
                       reference=reference)
    boxes = {BOX_NAMES[b["box"]]: RESULTS[b["result"]] for b in sel["boxes"]}
    reason = None
    if sel["status"] in ("left_out", "not_evaluable"):
        result = "fail" if sel["status"] == "left_out" else "non évaluable"
        reason = {"box": BOX_NAMES.get(sel["box"]), "result": result}
    held = boxes.get("A tenu / a cédé")

    def word(value):                                 # « sans objet » is the module's « not_applicable », never ours
        return "sans objet" if value == "not_applicable" else value

    fr = word(sel["countermove_rs"])
    if fr is None and held == "non évaluable":
        fr = "non évaluable"
    return {"selection": "empty" if sel["status"] == "empty" else "evaluated", "kept": sel["status"] == "kept",
            "reason": reason, "boxes": boxes, "bonuses": [BONUS_NAMES[k] for k, v in sel["bonuses"].items() if v],
            "fr_counter": fr, "fr_background": word(sel["background_rs"])}


def _selected(name, side, mode, **kw):
    s = SIDE_S[side]
    sel = dict(rs.Rules(RULES).identity(mode=mode, kind="selection", instant_ms=1), coin=name, side=side, s=s,
               status="kept", box=None, **kw)
    return sel


EVENTS = {("extreme", 1): "plus haut des 50 jours", ("extreme", -1): "plus bas des 50 jours",
          ("sma", 1): "reprise de la moyenne {}", ("sma", -1): "perte de la moyenne {}"}


def _m3(case):
    a = _asset(case["inputs"]["asset"])
    out = rs.levels(a, _selected(a["coin"], case["side"], case["mode"]), RULES, case["instant_ms"])
    setup = {"level": {"compression": "compression", "breakout": "cassure récente qui tient"}.get(out["setup_id"]),
             "no_level": "aucun", "not_evaluable": "non évaluable"}[out["status"]]
    got = {"setup": setup, "N": out["N"], "I": out["I"]}
    if out["breakout_event"]:
        e = out["breakout_event"]
        got["breakout"] = {"candle_t": out["breakout_day_ms"], "broken_level": out["broken_level"],
                           "event": EVENTS[(e["event"], SIDE_S[case["side"]])].format(e["days"])}
    return got


STATUS = {"ready": "prêt à partir", "rank_1": "rang 1", "list_full": "liste pleine"}


def _rank(candidates, instant):
    rows = []
    for c in candidates:
        fr = c.get("fr_counter")
        sel = _selected(c["name"], c["side"], c["mode"], bonus_count=len(c["bonuses"]),
                        countermove_rs=None if fr in (None, "sans objet") else fr)
        if not c.get("kept", True):
            sel["status"] = "left_out"
        rows.append(dict(sel, status="level" if c.get("has_level", True) else "no_level",
                         setup_id="compression" if c.get("has_level", True) else None, selection=sel))
    out = rs.ranking(rows, RULES, instant, volume_x_4h={c["name"]: c.get("volume_x_4h") for c in candidates})
    ranked = [{"name": x["coin"], "rank": x["rank"], "status": STATUS[x["status"]], "position": x["position"]}
              for x in out if x["status"] != "without_plan"]
    return ranked, [x["coin"] for x in out if x["status"] == "without_plan"]


def _m4(case):
    inp = case["inputs"]
    if "universes" in inp:
        return {"by_universe": {u["universe"]: _rank(u["candidates"], case["instant_ms"])[0]
                                for u in inp["universes"]}}
    ranked, without = _rank(inp["candidates"], case["instant_ms"])
    return {"ranking": ranked, "without_plan": without}




REFUSED = {"gain_below_half_risk": "gain trop court", "risk_not_positive": "risque nul ou négatif"}
CANCELLED = {"closed_beyond_invalidation": "clôture au-delà de I", "no_more_level": "plus de niveau",
             "window_closed": "fenêtre fermée", "countermove_ended": "fenêtre fermée"}


def _m5(case):
    inp, instant = case["inputs"], case["instant_ms"]
    if "armed_plan" in inp:
        return _m5_cancel(case)
    a = _asset(inp["asset"])
    sel = _selected(a["coin"], case["side"], case["mode"])
    lv = dict(sel, status="level", setup_id="compression", N=inp["levels"]["N"], I=inp["levels"]["I"], selection=sel)
    pl = rs.planning(lv, {}, RULES, instant, daily=a["daily"], four_h=[], levels=a["levels"],
                     tick=inp["asset"].get("price_step"))
    s = SIDE_S[case["side"]]
    source = {"daily_level": "niveau journalier",
              "all_time_extreme": "plus haut historique" if s > 0 else "plus bas historique",
              "fallback_atr": "E + 2 ATR_j" if s > 0 else "E - 2 ATR_j"}.get(pl["target_from"])
    plan = ({"E": pl["E"], "P": pl["P"], "C": pl["C"], "target_from": source} if pl["status"] == "planned" else
            "non évaluable" if pl["status"] == "not_evaluable" else None)
    return {"plan": plan, "risk_per_unit": pl["risk"], "gain_per_unit": pl["gain"], "equilibrium_rate": pl["breakeven"],
            "refused": REFUSED.get(pl["reason"]) if pl["status"] == "refused" else None}


def _m5_cancel(case):
    inp, instant = case["inputs"], case["instant_ms"]
    armed, up = inp["armed_plan"], inp["upstream_at_close"]
    s = SIDE_S[armed["side"]]
    state = ("up" if s > 0 else "down") if up["background_unchanged"] else ("down" if s > 0 else "up")
    is_open = up["window_or_repli"] == "open"
    # « closed »: the countermove turned, and its window closed at this close
    market = {"mode": case["mode"], "state": state, "plans_allowed": is_open,
              "window": None if is_open else {"opened_ms": instant - 6 * H4, "closed_ms": instant},
              "last_countermove": None if is_open else {"end_reason": "turn", "turn_ms": instant - 6 * H4}}
    sel = _selected("X", armed["side"], case["mode"])
    if not up["m2_kept"]:
        sel.update(status="left_out", box="volume")
    status = {"compression": "level", "cassure récente qui tient": "level", "aucun": "no_level",
              "non évaluable": "not_evaluable"}[up["m3_setup"]]
    lv = dict(sel, status=status, setup_id="compression" if status == "level" else None, N=armed["N"], I=armed["I"],
              selection=sel)
    close = inp["close_4h"]
    four_h = [{"t": instant - (H4 if close is not None else 2 * H4), "o": D(close or 0), "h": D(close or 0),
               "l": D(close or 0), "c": D(close or 0), "v": D(1)}]
    pl = rs.planning(lv, market, RULES, instant, daily=[], four_h=four_h, levels=[], tick="0",
                     armed={"side": armed["side"], "s": s, "I": armed["I"], "setup_id": "compression"})
    cancelled = pl["status"] == "cancelled"
    return {"armed": not cancelled, "cancelled": CANCELLED.get(pl["reason"]) if cancelled else None,
            "verified": pl["status"] != "not_verified"}


RUN = {"m1_market": _m1, "m2_selection": _m2, "m3_levels": _m3, "m4_ranking": _m4, "m5_planning": _m5}


def _same(expected, got, where="") -> list:
    """The differences between the oracle's `expected` and the module's mapped output, on the keys the oracle wrote;
    a decimal compared at the places the oracle wrote it."""
    if isinstance(expected, dict):
        if not isinstance(got, dict):
            return [f"{where}: expected {expected!r}, got {got!r}"]
        return [d for k, v in expected.items() for d in _same(v, got.get(k, "<absent>"), f"{where}.{k}")]
    if isinstance(expected, list):
        if not isinstance(got, list) or len(got) != len(expected):
            return [f"{where}: expected {expected!r}, got {got!r}"]
        return [d for i, (e, g) in enumerate(zip(expected, got)) for d in _same(e, g, f"{where}[{i}]")]
    if isinstance(expected, str) and isinstance(got, (str, int, D)) and not isinstance(got, bool):
        try:
            e, g = D(expected), D(str(got))
        except ArithmeticError:
            return [] if expected == got else [f"{where}: expected {expected!r}, got {got!r}"]
        places = -e.as_tuple().exponent if e.as_tuple().exponent < 0 else 0
        rounded = g.quantize(D(1).scaleb(-places)) if places else g
        return [] if rounded == e or g == e else [f"{where}: expected {expected}, got {got}"]
    return [] if expected == got else [f"{where}: expected {expected!r}, got {got!r}"]


@pytest.mark.parametrize("step,case", _cases())
def test_the_oracle_hand_case(step, case):
    assert case.get("expected") is not None, "every question is decided in 03 revision 5: a case asserts its result"
    got = RUN[step](case)
    assert _same(case["expected"], got) == []
