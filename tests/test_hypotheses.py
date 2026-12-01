"""THE TRADE HYPOTHESES — BREAK AND BOUNCE (`ideas/hypotheses.py`; framing `openinterests-reviews/81-trading-intelligence/
SPEC-HYPOTHESES.md`, objections O56 to O58 in `81-trading-intelligence/O56-O58.md`).

Built cases: a 4h series drawn through anchor prices, each anchor a strict pivot (its wick one point beyond its
neighbours'), on a Daily ATR of exactly 10 (half of it, 5, groups the pivots). The independent oracle's hand cases, from
the specification only, are `tests/test_hypotheses_hand_cases.py`.
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.ideas import hypotheses as hx
from openinterests.ideas import registry, system_rules
from openinterests.ideas import theoretical as th

H, H4, DAY = hx.H, hx.H4, hx.DAY
T0 = 1_780_000_000_000 // DAY * DAY
RULES = system_rules.load("break-bounce", 1)
P = hx.parameters(RULES)
COSTS = {"fee_rate": "0.00045", "entry_slip": "0.0004", "stop_slip": "0.001"}
STEP = lambda price: D("0.01")


def series(anchors, *, t0=T0, wick=D("0.5"), spike=D("1")) -> list:
    """4h candles whose closes run straight between `anchors` [(index, price)]; each candle opens at the previous close;
    an anchor that is a local top (bottom) gets its high (low) `spike` beyond the others: a strict pivot."""
    closes = {}
    for (i0, p0), (i1, p1) in zip(anchors, anchors[1:]):
        for i in range(i0, i1 + 1):
            closes[i] = (D(p0) + (D(p1) - D(p0)) * (i - i0) / (i1 - i0)).quantize(D("0.0001"))
    prices = dict(anchors)
    out, prev = [], None
    for i in sorted(closes):
        c = closes[i]
        o = c if prev is None else prev
        h, lo = max(o, c) + wick, min(o, c) - wick
        if i in prices and min(prices) < i < max(prices):
            before, after = closes[i - 1], closes[i + 1]
            if c > before and c > after:
                h += spike
            if c < before and c < after:
                lo -= spike
        out.append({"t": t0 + i * H4, "o": o, "h": h, "l": lo, "c": c, "v": D(1)})
        prev = c
    return out


def daily(n=40, *, end_ms):
    """Daily candles of range 10 around 100, closed by `end_ms`: a Daily ATR 14 of exactly 10."""
    first = end_ms // DAY * DAY - n * DAY
    return [{"t": first + i * DAY, "o": D(100), "h": D(105), "l": D(95), "c": D(100), "v": D(1)} for i in range(n)]


#: A RANGE (no 4h trend): resistance R touched at 100 and 140 (highs 121.5 and 122.5: one level at 122.5, two
#: contacts), a low at 120 (93.5), then a higher strong low F at 160 (106.5) and a rise to 115 at 179; `LEAD` candles
#: of a steady rise before candle 0, so that every close from 120 on has its window of 180
LEAD = 60
RANGE = [(-LEAD, 30), (0, 60), (100, 120), (120, 95), (140, 121), (160, 108), (179, 115)]
#: THE RANGE BROKEN: a fine low at 172 (116), then the first close above 122.5 at 176
CONFIRM = RANGE[:-1] + [(170, 119), (172, "117.5"), (175, 121), (176, 124)]


def upto(k, i):
    """The candles closed by anchor index `i`'s close."""
    return k[:i + LEAD + 1]


def ctx(trend_4h="none", **more):
    return dict({"trend_4h": trend_4h, "trend_1d": "none", "reference": None, "is_reference": False}, **more)


# -- the levels (§3) ------------------------------------------------------------------------------------------------

def test_strong_pivots_within_half_a_daily_atr_are_one_level_at_their_extreme():
    k = series(RANGE)
    lv = hx.levels(k, D(10), P)
    highs = [x for x in lv if x["kind"] == hx.HIGH]
    assert [(x["price"], x["contacts"]) for x in highs] == [(D("122.5"), [T0 + 100 * H4, T0 + 140 * H4])]
    lows = sorted((x["price"], x["contacts"]) for x in lv if x["kind"] == hx.LOW)
    assert lows == [(D("93.5"), [T0 + 120 * H4]), (D("106.5"), [T0 + 160 * H4])]
    assert all(x["crossed_ms"] is None and not x["back"] for x in lv)


def test_a_wider_gap_than_half_a_daily_atr_makes_two_levels():
    assert len([x for x in hx.levels(series(RANGE), D("1.9"), P) if x["kind"] == hx.HIGH]) == 2


def test_a_level_is_crossed_by_the_first_close_beyond_it_after_its_last_contact_and_back_by_a_close_returning():
    k = series(RANGE[:-1] + [(175, 124), (179, 122)])
    r = next(x for x in hx.levels(k, D(10), P) if x["kind"] == hx.HIGH)
    first = next(x for x in k if x["t"] > r["contacts"][-1] and x["c"] > r["price"])
    assert r["crossed_ms"] == first["t"] and r["back"] is True


# -- the hypotheses (§4) --------------------------------------------------------------------------------------------

def test_in_a_range_the_resistance_gives_a_long_break_and_a_short_rejection():
    k = series(RANGE)
    lv = hx.levels(k, D(10), P)
    longs = hx.derive(k, lv, 1, "none", D(2), P)
    assert [(h["scenario"], h["level"], h["invalidation"], h["first_contact_ms"]) for h in longs] == [
        (hx.BREAK, D("122.5"), D("106.5"), T0 + 100 * H4)]
    shorts = hx.derive(k, lv, -1, "none", D(2), P)
    assert [(h["scenario"], h["level"], h["invalidation"], h["objective"]) for h in shorts] == [
        (hx.BOUNCE, D("122.5"), D("123.5"), D("106.5"))]


def test_a_trend_allows_its_side_only_and_a_trend_not_read_allows_nothing():
    k = series(RANGE)
    lv = hx.levels(k, D(10), P)
    assert hx.derive(k, lv, -1, "up", D(2), P) == []
    assert hx.derive(k, lv, 1, None, D(2), P) == [] and hx.derive(k, lv, -1, None, D(2), P) == []


def test_without_a_trend_a_break_needs_a_resistance_touched_twice():
    k = series([(-LEAD, 30), (0, 60), (140, 121), (160, 108), (179, 115)])
    lv = hx.levels(k, D(10), P)
    assert [h["scenario"] for h in hx.derive(k, lv, 1, "none", D(2), P)] == []
    assert [h["scenario"] for h in hx.derive(k, lv, 1, "up", D(2), P)] == [hx.BREAK]


def test_in_an_uptrend_a_former_resistance_under_the_price_gives_a_long_bounce():
    k = series(RANGE[:-1] + [(170, 130), (179, 128)])
    lv = hx.levels(k, D(10), P)
    got = hx.derive(k, lv, 1, "up", D(2), P)
    bounce = [h for h in got if h["scenario"] == hx.BOUNCE]
    assert [(h["level"], h["invalidation"], h["aligned"]) for h in bounce] == [(D("122.5"), D("121.5"), True)]


# -- the identity (§1; O56) -----------------------------------------------------------------------------------------

def _run(k4, closes, *, trend="none", lines=None, hourly=(), costs=COSTS, context=None, funding=None):
    lines = list(lines or [])
    out = []
    for i in closes:
        close_ms = T0 + i * H4 + H4
        r = hx.judge("TEST", rules=RULES, close_ms=close_ms, at_ms=close_ms + H, four_hours=upto(k4, i),
                     daily=daily(end_ms=close_ms), hourly=[x for x in hourly if x["t"] + H <= close_ms],
                     context=context or ctx(trend), costs=costs, funding=funding or {}, step_of=STEP, lines=lines)
        assert r["why"] is None, r["why"]
        lines += r["lines"]
        out.append(r)
    return lines, out


def test_a_hypothesis_keeps_its_identity_when_its_first_contact_leaves_the_window():
    """O56, the bug first: the level's first contact (candle 100) slides out of the 180-candle window while its second
    (140) holds it; derived again, its first contact is 140 — under the literal identity, a second birth."""
    k = series(RANGE[:-1] + [(179, 115), (290, 121)])
    lines, _ = _run(k, range(179, 291), trend="up")
    born = [x for x in lines if x["event"] == hx.BORN and x["scenario"] == hx.BREAK]
    assert [(x["hypothesis"], x["first_contact_ms"]) for x in born] == [
        (f"TEST:long:break:{T0 + 100 * H4}", T0 + 100 * H4)]
    w = upto(k, 290)[-180:]
    again = hx.derive(w, hx.levels(w, D(10), P), 1, "up", D(2), P)
    assert [h["first_contact_ms"] for h in again] == [T0 + 140 * H4]   # what the literal identity would have used


def test_an_ended_hypothesis_is_never_reborn_on_the_same_level():
    k = series(RANGE)
    lines, _ = _run(k, range(170, 180))
    born = next(x for x in lines if x["event"] == hx.BORN and x["scenario"] == hx.BREAK)
    ended = dict(born, event=hx.END, reason=hx.INVALIDATED, id=born["id"].replace("/born", "/ended"))
    _lines, out = _run(k, [179], lines=lines + [ended])
    assert [x for x in out[0]["lines"] if x["event"] == hx.BORN and x["scenario"] == hx.BREAK] == []


def test_the_level_and_invalidation_written_at_birth_do_not_move_while_it_lives():
    k = series(RANGE)
    lines, out = _run(k, range(160, 180))
    b = next(x for x in lines if x["event"] == hx.BORN and x["scenario"] == hx.BREAK)
    #: born at the close that confirms F (160): the close of candle 165
    assert (D(b["level"]), D(b["invalidation"]), b["born_ms"]) == (D("122.5"), D("106.5"), T0 + 166 * H4)
    assert [(v["level"], v["invalidation"]) for v in out[-1]["living"] if v["scenario"] == hx.BREAK] == [
        (D("122.5"), D("106.5"))]


# -- the confirmation and the plan (§4, §5; O58) ------------------------------------------------------------------

def test_the_worst_price_of_the_zone_is_on_each_side_its_far_bound():
    assert hx.entry_bound(D(100), D(95), 1, P) == D("102.5")                   # close + 0.5 R
    assert hx.entry_bound(D(100), D(91), 1, P) == D(91) / D("0.9")             # the stop 10 % away
    assert hx.entry_bound(D(100), D(105), -1, P) == D("97.5")
    assert hx.entry_bound(D(100), D(109), -1, P) == D(109) / D("1.1")


def test_the_net_reward_to_risk_is_counted_from_the_worst_price_with_each_executions_fee():
    long_ = hx.net_rr(s=1, worst=D("102.5"), stop=D(95), target=D(110), fee_rate="0.00045")
    assert long_ == (D("7.5") - D("0.00045") * D("212.5")) / (D("7.5") + D("0.00045") * D("197.5"))
    short = hx.net_rr(s=-1, worst=D("97.5"), stop=D(105), target=D(90), fee_rate="0.00045")
    assert short == (D("7.5") - D("0.00045") * D("187.5")) / (D("7.5") + D("0.00045") * D("202.5"))
    assert long_ < 1 and short < 1 and long_ != short


def test_the_plan_of_a_break_and_its_minimum_net_rr_read_from_the_rules():
    k = upto(series(CONFIRM), 176)[-180:]
    before = k[:-1]
    h = dict(hx.derive(before, hx.levels(before, D(10), P), 1, "none", D(2), P)[0], born_ms=k[-2]["t"])
    j = hx.confirmed(h, k, band=D(1))
    lv_now = hx.levels(k, D(10), P)
    end = k[-1]["t"] + H4
    args = dict(step_of=STEP, fee_rate="0.00045", close_ms=end)
    got = hx.plan(h, k, daily(end_ms=end), lv_now, j, p=dict(P, min_net_rr=D("0.5")), **args)
    #: stop one step under the last fine low (116); worst price 124 + 0.5 × 8.01 = 128.005, on the grid 128.00 (Q-GRID); no strong level nor credible Daily
    #: level above: the projection 122.5 + (122.5 − 106.5)
    assert (got["stop"], got["worst"], got["target"], got["target_kind"]) == (
        D("115.99"), D("128.00"), D("138.5"), "projection: level + height to the floor")
    assert "refused" not in got and got["valid_until_ms"] == end + 6 * H4
    assert got["net_rr"] == hx.net_rr(s=1, worst=D("128.00"), stop=D("115.99"), target=D("138.5"), fee_rate="0.00045")
    assert hx.plan(h, k, daily(end_ms=end), lv_now, j, p=P, **args)["refused"] == hx.RR_BELOW


def test_a_break_is_confirmed_by_the_first_close_beyond_its_level():
    k = series(CONFIRM + [(178, 125)])
    h = {"side": "long", "scenario": hx.BREAK, "level": D("122.5"), "invalidation": D("106.5"),
         "born_ms": T0 + 166 * H4}
    assert hx.confirmed(h, upto(k, 175), band=None) is None and hx.confirmed(h, upto(k, 176), band=None) == -1
    assert hx.confirmed(h, upto(k, 177), band=None) is None                       # the first close beyond was 176's


# -- one theoretical position per market, to its exit (O58) ---------------------------------------------------------

def _ready(ident, *, exited=False, unfilled=False):
    base = {"coin": "TEST", "hypothesis": ident}
    out = [dict(base, kind=hx.KIND, event=hx.BORN), dict(base, kind=hx.KIND, event=hx.CONFIRMED),
           dict(base, kind="signal", event="signal"), dict(base, kind=hx.KIND, event=hx.END, reason=hx.VALIDITY)]
    if unfilled:
        return out + [dict(base, kind="unfilled", event="unfilled")]
    out.append(dict(base, kind="step", event="filled"))
    return out + ([dict(base, kind="step", event="exited")] if exited else [])


def test_the_market_stays_taken_after_the_ideas_validity_until_its_position_exits():
    """O58, the bug first: the study prototype freed the market at the end of the six candles of validity."""
    assert hx._taken(hx.fold(_ready("A"), "TEST")) == "A"
    assert hx._taken(hx.fold(_ready("A", exited=True), "TEST")) is None
    assert hx._taken(hx.fold(_ready("A", unfilled=True), "TEST")) is None


# -- the selection and the ranking (§6; O57) ----------------------------------------------------------------------

def _view(coin, state, verdicts, distance):
    return {"coin": coin, "state": state, "elements": verdicts, "distance_atr_daily": D(distance)}


def test_relative_strength_never_ranks_a_market_o67():
    """O67 (Vincent, 2026-11-30, night): « Son absence ne doit pas pénaliser certains univers dans le classement [...]
    exclue cet élément du calcul du rang, y compris du départage par nombre d'éléments non lus, pour tous les marchés en
    V1 ». At an equal count, gold (no reference, so no relative strength) used to pass before a nearer crypto market
    whose relative strength is not read; the distance now decides. The Admin still reads « not read »."""
    F, N, X = hx.FAVORABLE, hx.NEUTRAL, hx.NOT_READ
    crypto = _view("SOL", hx.WATCHING, {"daily_context": F, "maturity": N, "reference_market": N,
                                        "relative_strength": X}, "0.3")
    gold = _view("xyz:GOLD", hx.WATCHING, {"daily_context": F, "maturity": N}, "0.5")
    assert [v["coin"] for v in hx.rank([gold, crypto])] == ["SOL", "xyz:GOLD"]
    h = {"side": "long", "scenario": hx.BREAK, "contacts": [1]}
    shown = hx.elements(h, {"trend_1d": "up", "reference": "BTC", "is_reference": False, "reference_trend_1d": "none",
                            "relative_strength": None})
    assert shown["relative_strength"] == hx.NOT_READ and hx.count(shown) == (1, 1)
    #: another element not read still ranks after one read
    other = _view("ADA", hx.WATCHING, {"daily_context": X, "maturity": F, "reference_market": N,
                                       "relative_strength": X}, "0.1")
    assert [v["coin"] for v in hx.rank([other, gold])] == ["xyz:GOLD", "ADA"]


def test_ready_before_watching_then_the_count_then_fewer_not_read_then_the_distance():
    F, U, N, X = hx.FAVORABLE, hx.UNFAVORABLE, hx.NEUTRAL, hx.NOT_READ
    views = [_view("W", hx.WATCHING, {"a": F, "b": F, "c": F}, "0.1"),
             _view("R-missing", hx.READY, {"a": F, "b": X}, "0.1"),
             _view("R-read", hx.READY, {"a": F, "b": N}, "0.9"),
             _view("R-best", hx.READY, {"a": F, "b": F, "c": F, "d": U}, "2")]
    assert [v["coin"] for v in hx.rank(views)] == ["R-best", "R-read", "R-missing", "W"]


def test_an_element_not_read_is_said_and_never_counted():
    h = {"side": "long", "scenario": hx.BREAK, "contacts": [1, 2]}
    e = hx.elements(h, {"trend_1d": None, "reference": "BTC", "is_reference": False, "reference_trend_1d": "down",
                        "relative_strength": None}, at_confirmation={"participation": "heavy", "positioning": None})
    assert e == {"daily_context": hx.NOT_READ, "maturity": hx.FAVORABLE, "reference_market": hx.UNFAVORABLE,
                 "relative_strength": hx.NOT_READ, "participation": hx.FAVORABLE, "positioning": hx.NOT_READ}
    assert hx.count(e) == (1, 3)


def test_the_context_is_the_products_readings_of_a_real_row_of_markets_facts():
    """Lot 1's readings on a real capture (`tests/fixtures/market_reading/`), never a reading of the engine's own."""
    import gzip
    from openinterests.app import columns
    from openinterests.market import market_reading as mr, readings
    doc = json.loads(gzip.decompress((Path(__file__).with_name("fixtures") / "market_reading" /
                                      "real-capture-2026-11-30.json.gz").read_bytes()))
    rows = columns.facts(doc["capture"], doc["bases"], doc["facts"], now_ms=doc["capture"]["t_ms"])
    seen = set()
    for coin in ("BTC", "ETH", "SOL", "xyz:SP500", "xyz:GOLD"):
        f = rows[coin]
        ref = mr.REFERENCES.get(f.get("type"))
        got = hx.context_from(coin, f, rows.get(ref))
        r = mr.reading(f)
        assert (got["trend_4h"], got["trend_1d"]) == (r["trend_4h"], r["trend_1d"]), coin
        assert got["reference"] == ref and got["is_reference"] == (ref == coin)
        assert got["reference_trend_1d"] == (None if ref is None else mr.reading(rows[ref])["trend_1d"])
        act = readings.activity(f, "4h")
        assert (got["participation_4h"] is None) == (act["tone"] == readings.NA)
        assert got["relative_strength"] is None
        seen.add(got["participation_4h"])
    assert seen - {None}                                               # not vacuous: a 4h participation read


def test_the_reference_market_and_a_universe_without_one_have_no_reference_element():
    h = {"side": "short", "scenario": hx.BOUNCE, "contacts": [1]}
    assert set(hx.elements(h, {"trend_1d": "down", "reference": "BTC", "is_reference": True})) == {
        "daily_context", "maturity"}
    assert set(hx.elements(h, {"trend_1d": "down", "reference": None},
                           at_confirmation={"participation": "thin", "positioning": "rising"})) == {
        "daily_context", "maturity", "participation"}                       # positioning: Break only


# -- the registry, the rules, the module ----------------------------------------------------------------------------

def test_every_line_is_a_registry_line_and_a_replayed_close_writes_nothing(tmp_path):
    k = series(CONFIRM)
    lines, out = _run(k, range(166, 177))
    assert any(x["event"] == hx.BORN for x in lines)
    assert registry.append(tmp_path, lines) == len(lines)
    again = []
    for i in range(166, 177):
        close_ms = T0 + i * H4 + H4
        r = hx.judge("TEST", rules=RULES, close_ms=close_ms, at_ms=close_ms + H, four_hours=upto(k, i),
                     daily=daily(end_ms=close_ms), hourly=[], context=ctx(), costs=COSTS, funding={}, step_of=STEP,
                     lines=[x for x in lines if x["close_ms"] < close_ms])
        again += r["lines"]
    assert registry.append(tmp_path, again) == 0


def test_a_close_whose_costs_are_not_evaluable_is_not_judged():
    k = series(RANGE)
    r = hx.judge("TEST", rules=RULES, close_ms=k[-1]["t"] + H4, at_ms=k[-1]["t"] + H4, four_hours=k,
                 daily=daily(end_ms=k[-1]["t"] + H4), hourly=[], context=ctx(), costs={"fee_rate": None, "reason": "x"},
                 funding={}, step_of=STEP, lines=[])
    assert r["lines"] == [] and "costs not evaluable" in r["why"]


def test_the_rules_are_the_pinned_version_and_the_ideas_ends_are_the_products():
    assert RULES["setups"] == [hx.BREAK, hx.BOUNCE]
    assert (P["min_net_rr"], P["ready_validity_4h"], P["window_candles"]) == (D(1), 6, 180)
    from openinterests.ideas import trade_ideas
    assert (hx.STOP, hx.TARGET, hx.VALIDITY, hx.LATE) == (trade_ideas.STOP, trade_ideas.TARGET, trade_ideas.EXPIRED,
                                                          trade_ideas.LATE)


#: THE ORDER MODULE IT MAY READ: `orders.record`, the date helper `plan_levels` and `targets` already read
FORBIDDEN = ("openinterests.account", "openinterests.execution", "openinterests.app", "openinterests.ideas.trade_ideas")


def test_the_module_loads_no_order_account_execution_or_page_module_and_reads_no_clock():
    code = "import sys, openinterests.ideas.hypotheses; print('\\n'.join(sorted(sys.modules)))"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    loaded = set(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                                check=True).stdout.split())
    orders = sorted(m for m in loaded if m.startswith("openinterests.orders"))
    assert orders == ["openinterests.orders", "openinterests.orders.record"]
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN) or "journal" in m or "portfolio" in m) == []
    names = set()
    for node in ast.walk(ast.parse(Path(hx.__file__).read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.add((node.module or "").split(".")[0])
    assert names & {"time", "datetime", "os", "pathlib", "random", "json"} == set()


def test_no_number_of_the_system_is_written_in_the_code():
    """Every parameter is read from the rules file: no numeric literal but 0, 1, 2 and the time units."""
    allowed = {0, 1, 2, -1, H, H4, DAY}
    found = [n.value for n in ast.walk(ast.parse(Path(hx.__file__).read_text(encoding="utf-8")))
             if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)
             and n.value not in allowed]
    assert found == []


# -- a Bounce's confirmation (§4) ---------------------------------------------------------------------------------

def _k(rows, t0=T0):
    return [{"t": t0 + i * H4, "o": D(o), "h": D(h), "l": D(lo), "c": D(c), "v": D(1)}
            for i, (o, h, lo, c) in enumerate(rows)]


BOUNCE_LONG = {"side": "long", "scenario": hx.BOUNCE, "level": D(100), "tolerance": D(1), "born_ms": T0 + H4}


def test_a_bounce_is_confirmed_by_the_first_close_above_the_high_of_its_last_contact():
    k = _k([(105, 106, 104, 105),                  # the birth candle: closes at T0 + H4
            (105, 105, "100.8", 102),              # a contact: low within 100 + 1, close above 100 − 1
            (102, "102.4", "101.5", 102),          # no close above the contact's high (105)
            (102, "105.6", 102, "105.5")])         # the first close above 105
    assert hx.confirmed(BOUNCE_LONG, k[:3], band=D(1)) is None
    assert hx.confirmed(BOUNCE_LONG, k, band=D(1)) == 1


def test_a_contact_closing_beyond_the_tolerance_confirms_nothing_and_the_birth_candle_is_no_contact():
    beyond = _k([(105, 106, 104, 105), (105, 105, "98.5", "98.9"), ("98.9", 106, "98.9", "105.5")])
    assert hx.confirmed(BOUNCE_LONG, beyond, band=D(1)) is None
    at_birth = _k([(105, 106, "100.5", 102), (102, "105.6", 102, "105.5")])
    assert hx.confirmed(dict(BOUNCE_LONG, born_ms=T0 + H4), at_birth, band=D(1)) is None


def test_a_short_rejection_is_the_mirror_on_real_prices():
    h = {"side": "short", "scenario": hx.BOUNCE, "level": D(100), "tolerance": D(1), "born_ms": T0 + H4}
    k = _k([(95, 96, 94, 95), (95, "99.2", 95, 98), (98, "98.5", "97.6", 98), (98, 98, "94.4", "94.5")])
    assert hx.confirmed(h, k, band=D(1)) == 1


def test_a_bounces_contact_band_is_the_judged_closes_4h_atr_and_not_read_without_it():
    """O65, decided by Vincent (2026-11-30, night): the oracle's reading (spec §4, « à une demi-ATR 4 h près »). Born
    with a margin of 1, the band at the judged close is 0.2: a low of 100.8 is no contact; with the ATR not read, no
    confirmation — the invalidation stays the one written at birth (O56)."""
    k = _k([(105, 106, 104, 105), (105, 105, "100.8", 102), (102, "102.4", "101.5", 102),
            (102, "105.6", 102, "105.5")])
    assert hx.confirmed(BOUNCE_LONG, k, band=D("0.2")) is None
    assert hx.confirmed(BOUNCE_LONG, k, band=D(1)) == 1
    assert hx.confirmed(BOUNCE_LONG, k, band=None) is None


# -- a Ready idea's life, and its position after it (§4, §5; O58) ----------------------------------------------------

#: THE RANGE BROKEN WITH ROOM: a fine low at 174 (118.5), the first close above 122.5 at 176 (124); flat at 124 after
ROOM = RANGE[:-1] + [(172, 122), (174, 120), (175, 121), (176, 124), (200, 124)]


def _hours(start_ms, n, *, low="123.8", high="124.2", at=None):
    out = [{"t": start_ms + i * H, "o": D(124), "h": D(high), "l": D(low), "c": D(124), "v": D(1)} for i in range(n)]
    for i, row in (at or {}).items():
        out[i] = dict(out[i], **{k: D(v) for k, v in row.items()})
    return out


def test_a_position_living_through_an_hour_not_observed_is_never_a_certain_result_o69():
    """O69 (Vincent, 2026-11-30, night): « Une bougie horaire manquante pendant une position théorique peut cacher un
    contact avec le stop ou l'objectif [...] Ne présente jamais comme certain un résultat qui dépend d'une période non
    observable. » Hour 30 of the position is missing (the shared brick's M8-3 skips it, fixed by the oracle's case
    m8-10): its exit and its end carry the hour, and the end says « uncertain »."""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    hourly = [x for x in _hours(confirm_ms, 24 * 6, at={60: {"h": "139"}}) if x["t"] != confirm_ms + 30 * H]
    lines, _ = _run(k, range(160, 195), hourly=hourly, trend="up")
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    trade = {x["event"]: x for x in lines if x["hypothesis"] == ident and x["kind"] != hx.KIND}
    assert trade["filled"]["unobserved_hours"] == []
    assert trade["exited"]["unobserved_hours"] == [confirm_ms + 30 * H]
    end = trade.get(th.END) or trade[th.END_NOT_EVALUABLE]
    assert (end["unobserved_hours"], end["certainty"]) == ([confirm_ms + 30 * H], hx.UNCERTAIN)
    whole, _ = _run(k, range(160, 195), hourly=_hours(confirm_ms, 24 * 6, at={60: {"h": "139"}}), trend="up")
    end = next(x for x in whole if x["kind"] == "end")
    assert (end["unobserved_hours"], end["certainty"]) == ([], hx.CERTAIN)


def test_an_idea_never_filled_while_an_hour_was_not_observed_is_uncertain_o69():
    """O69: a missing hour while the idea lived could hide its fill."""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    below = {"o": "123", "h": "123.5", "l": "122.5", "c": "123"}            # out of the zone toward the stop: no fill
    hourly = [x for x in _hours(confirm_ms, 40, at={i: below for i in range(40)}) if x["t"] != confirm_ms + 3 * H]
    lines, _ = _run(k, range(160, 186), hourly=hourly, trend="up")
    unfilled = next(x for x in lines if x["event"] == "unfilled")
    assert confirm_ms + 3 * H in unfilled["unobserved_hours"]


def test_the_coherence_check_finds_a_recorded_result_the_candles_do_not_give_o69():
    """O69: « Vérifie la cohérence entre la position observée et son résultat enregistré. »"""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    hourly = _hours(confirm_ms, 24 * 6, at={60: {"h": "139"}})
    lines, _ = _run(k, range(160, 195), hourly=hourly, trend="up")
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    now = T0 + 195 * H4
    args = dict(hourly=hourly, four_hours=upto(k, 194), costs=COSTS, funding={}, now_ms=now)
    ok = hx.audit_trade(lines, "TEST", ident, **args)
    assert (ok["consistent"], ok["differences"], ok["unobserved_hours"]) == (True, [], [])
    forged = [dict(x, exit_price="140") if x.get("event") == "exited" else x for x in lines]
    bad = hx.audit_trade(forged, "TEST", ident, **args)
    assert bad["consistent"] is False and any("exit_price" in d for d in bad["differences"])
    holed = [x for x in hourly if x["t"] != confirm_ms + 30 * H]
    seen = hx.audit_trade(lines, "TEST", ident, **dict(args, hourly=holed))
    assert seen["consistent"] is False and seen["unobserved_hours"] == [confirm_ms + 30 * H]


def test_an_idea_whose_only_hours_to_enter_were_not_observed_is_never_a_certain_non_fill_o69():
    """Review of O69, IMPORTANT 1: the hour after the publication is missing and the 4h candle proves the stop touched
    in it: the idea ends in an hour unknown, nothing is entered — and its non-fill rests on that hour."""
    k = [dict(x) for x in series(ROOM)]
    confirm_ms = T0 + 177 * H4
    i = next(n for n, x in enumerate(k) if x["t"] == confirm_ms)
    k[i] = dict(k[i], l=D(118))
    hourly = [x for x in _hours(confirm_ms, 40) if not confirm_ms + H <= x["t"] < confirm_ms + H4]
    lines, _ = _run(k, range(160, 180), hourly=hourly, trend="up")
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    end = next(x for x in lines if x["event"] == hx.END and x["hypothesis"] == ident)
    assert (end["reason"], end["end_hour_known"]) == (hx.STOP, False)
    unfilled = next(x for x in lines if x["event"] == "unfilled" and x["hypothesis"] == ident)
    assert confirm_ms + H in unfilled["unobserved_hours"]


def test_the_hour_between_the_ready_close_and_its_publication_is_observed_too_o69():
    """Second review of O69: the idea's end is read from its close, its publication comes an hour later — hour 0 missing,
    its 4h candle proving a touch, the idea ends in an hour unknown, never filled: the non-fill rests on hour 0."""
    k = [dict(x) for x in series(ROOM)]
    confirm_ms = T0 + 177 * H4
    i = next(n for n, x in enumerate(k) if x["t"] == confirm_ms)
    k[i] = dict(k[i], l=D(118))
    hourly = [x for x in _hours(confirm_ms, 40, at={2: {"l": "118"}}) if x["t"] != confirm_ms]
    lines, _ = _run(k, range(160, 180), hourly=hourly, trend="up")
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    unfilled = next(x for x in lines if x["event"] == "unfilled" and x["hypothesis"] == ident)
    assert unfilled["unobserved_hours"] == [confirm_ms]
    got = hx.audit_trade(lines, "TEST", ident, hourly=hourly, four_hours=upto(k, 179), costs=COSTS, funding={},
                         now_ms=T0 + 180 * H4)
    assert (got["consistent"], got["unobserved_hours"]) == (False, [confirm_ms])


def test_the_coherence_check_reads_an_end_evaluated_later_beside_its_first_end_o69():
    """Review of O69, IMPORTANT 2 (M9-8): `end_not_evaluable` while a rate is missing, then `end` once it is read —
    written beside each other, a coherent history; and an idea never filled is audited up to its own end only."""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    hourly = _hours(confirm_ms, 24 * 6, at={60: {"h": "139"}})
    lines, _ = _run(k, range(160, 194), hourly=hourly, trend="up")
    rates = {confirm_ms + n * H: "0" for n in range(24 * 6)}
    lines, _ = _run(k, [194], lines=lines, hourly=hourly, trend="up", funding=rates)
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    events = [x["event"] for x in lines if x["hypothesis"] == ident and x["kind"] == "end"]
    assert events == [th.END_NOT_EVALUABLE, th.END]
    got = hx.audit_trade(lines, "TEST", ident, hourly=hourly, four_hours=upto(k, 194), costs=COSTS, funding=rates,
                         now_ms=T0 + 195 * H4)
    assert (got["consistent"], got["differences"]) == (True, [])


def test_a_never_filled_idea_is_audited_up_to_its_end_and_an_end_keeps_its_exits_hours_o69():
    """Review of O69, MINOR 1 and 2: an hour missing after a non-fill's end is not its hour; the `end` line keeps the
    hours its exit was judged without."""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    below = {"o": "123", "h": "123.5", "l": "122.5", "c": "123"}
    hourly = [x for x in _hours(confirm_ms, 60, at={i: below for i in range(60)}) if x["t"] != confirm_ms + 50 * H]
    lines, _ = _run(k, range(160, 192), hourly=hourly, trend="up")
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    assert next(x for x in lines if x["event"] == "unfilled")["unobserved_hours"] == []
    got = hx.audit_trade(lines, "TEST", ident, hourly=hourly, four_hours=upto(k, 191), costs=COSTS, funding={},
                         now_ms=T0 + 192 * H4)
    assert (got["consistent"], got["unobserved_hours"]) == (True, [])
    holed = [x for x in _hours(confirm_ms, 24 * 6, at={60: {"h": "139"}}) if x["t"] != confirm_ms + 30 * H]
    first, _ = _run(series(ROOM), range(160, 194), hourly=holed, trend="up")
    whole = _hours(confirm_ms, 24 * 6, at={60: {"h": "139"}})
    rates = {confirm_ms + n * H: "0" for n in range(24 * 6)}
    later, _ = _run(series(ROOM), [194], lines=first, hourly=whole, trend="up", funding=rates)
    end = next(x for x in later if x["kind"] == "end" and x["event"] == th.END)
    assert (end["unobserved_hours"], end["certainty"]) == ([confirm_ms + 30 * H], hx.UNCERTAIN)


def test_the_position_outlives_its_ideas_validity_and_frees_the_market_at_its_exit():
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    hourly = _hours(confirm_ms, 24 * 6, at={60: {"h": "139"}})
    lines, out = _run(k, range(160, 195), hourly=hourly, trend="up")
    ready = next(x for x in lines if x["event"] == hx.CONFIRMED)
    assert (ready["close_ms"], D(ready["plan"]["worst"]), D(ready["plan"]["stop"]), D(ready["plan"]["target"])) == (
        confirm_ms, D("126.75"), D("118.49"), D("138.5"))
    ended = next(x for x in lines if x["event"] == hx.END and x["hypothesis"] == ready["hypothesis"])
    assert (ended["reason"], ended["close_ms"]) == (hx.VALIDITY, confirm_ms + 6 * H4)
    filled = next(x for x in lines if x["event"] == "filled")
    assert (D(filled["fill_price"]), filled["fill_hour_t"]) == (D(124) * D("1.0004"), confirm_ms + H)
    exited = next(x for x in lines if x["event"] == "exited")
    assert (exited["exit_kind"], D(exited["exit_price"]), exited["exit_hour_t"]) == (
        th.TARGET, D("138.5"), confirm_ms + 60 * H)
    taken = [hx._taken(hx.fold([x for x in lines if x["close_ms"] <= t], "TEST"))
             for t in (confirm_ms, confirm_ms + 6 * H4, confirm_ms + 15 * H4, confirm_ms + 16 * H4)]
    assert taken == [ready["hypothesis"], ready["hypothesis"], ready["hypothesis"], None]
    assert next(x for x in lines if x["event"] in (th.END, th.END_NOT_EVALUABLE))["event"] == th.END_NOT_EVALUABLE


def test_a_return_toward_the_stop_ends_nothing_and_the_idea_is_executable_again_in_its_zone():
    """D6: « Un retour vers le stop ne la termine pas » ; « Elle peut le redevenir si le prix revient dans la zone »."""
    k = series(RANGE[:-1] + [(172, 122), (174, 120), (175, 121), (176, 124), (177, 123), (178, 125), (200, 125)])
    hourly = _hours(T0 + 177 * H4, 12, low="122.9", high="125.2")
    lines, out = _run(k, range(160, 180), hourly=hourly, trend="up")
    assert not [x for x in lines if x["event"] == hx.END and x.get("state") == hx.READY]
    states = [next(v["execution"] for v in r["living"] if v["state"] == hx.READY) for r in out[-3:-1]]   # closes of 177, 178
    assert states == [{"state": hx.OUT_OF_ZONE, "toward": "stop"}, {"state": hx.EXECUTABLE, "toward": None}]
    assert out[-1]["view"]["execution"] == {"state": hx.EXECUTABLE, "toward": None}


@pytest.mark.parametrize("side, price, state, toward", [
    ("long", "100", hx.EXECUTABLE, None), ("long", "102.5", hx.EXECUTABLE, None),
    ("long", "99.99", hx.OUT_OF_ZONE, "stop"), ("long", "102.51", hx.OUT_OF_ZONE, "target"),
    ("short", "100", hx.EXECUTABLE, None), ("short", "97.5", hx.EXECUTABLE, None),
    ("short", "100.01", hx.OUT_OF_ZONE, "stop"), ("short", "97.49", hx.OUT_OF_ZONE, "target")])
def test_the_execution_state_is_the_current_price_against_the_zone_on_each_side(side, price, state, toward):
    plan = {"close": "100", "worst": "102.5" if side == "long" else "97.5"}
    assert hx.execution(plan, side, D(price)) == {"state": state, "toward": toward}


def test_the_theoretical_fill_never_happens_outside_the_zone_toward_the_stop():
    """O59, the bug first: 132 of 321 replayed fills were at an open under the event's close — a ticket the pre-send
    control refuses."""
    h = lambda t, o, hi, lo: {"t": t, "o": D(o), "h": D(hi), "l": D(lo), "c": D(o), "v": D(1)}
    hourly = [h(H, "99", "99.5", "98"), h(2 * H, "99.5", "101", "99.2"), h(3 * H, "101", "103", "100.5")]
    args = dict(s=1, E="102.5", published_ms=H, idea_end_ms=DAY, entry_slip="0", hourly=hourly, instant_ms=4 * H)
    assert (th.fill(**args)["price"], th.fill(**args)["how"]) == ("99", "open")          # without its near edge
    got = th.fill(**args, near="100")
    assert (got["status"], got["price"], got["hour_t"], got["how"]) == (th.FILLED, "101", 2 * H, "limit")
    short = th.fill(s=-1, E="97.5", published_ms=H, idea_end_ms=DAY, entry_slip="0", near="100", instant_ms=4 * H,
                    hourly=[h(H, "101", "102", "100.5"), h(2 * H, "100.5", "100.8", "96")])
    assert (short["price"], short["hour_t"]) == ("97.5", 2 * H)


def test_no_idea_of_a_universe_whose_session_rule_is_pending_is_published():
    assert hx.publishable(RULES, "Crypto") == (True, None)
    assert hx.publishable(RULES, "Stocks")[0] is False and hx.publishable(RULES, "Indices")[0] is False
    assert hx.publishable(RULES, None) == (False, "universe not read")


def test_the_home_shows_every_ready_then_the_first_five_watching_of_the_one_ranking():
    F, X = hx.FAVORABLE, hx.NOT_READ
    views = [dict(_view(f"W{i}", hx.WATCHING, {"a": F} if i % 2 else {"a": X}, str(i)), publishable=True)
             for i in range(8)]
    views += [dict(_view("R", hx.READY, {}, "3"), publishable=True),
              dict(_view("STOCK", hx.READY, {"a": F}, "0"), publishable=False)]
    got = hx.home(views, RULES)
    assert [v["coin"] for v in got["ready"]] == ["R"]
    assert [v["coin"] for v in got["watching"]] == ["W1", "W3", "W5", "W7", "W0"]
    assert got["watching_total"] == 8


def _ready_lines(universe="Crypto"):
    k = series(ROOM)
    hours = _hours(T0 + 177 * H4, 4)
    lines, _ = _run(k, range(160, 178), hourly=hours, context=ctx("up", universe=universe))
    ready = next(x for x in lines if x["event"] == hx.CONFIRMED)
    return lines, ready, k, hours


def test_the_pre_send_control_decides_on_the_live_price_never_on_a_display_state():
    """O59 (D6, D7): zone 124 to 126.75 above a stop at 118.49; the control reads the registry, the closed candles up to
    the instant it names and the live price it read itself."""
    lines, ready, k, hours = _ready_lines()
    ident, last = ready["hypothesis"], T0 + 178 * H4
    fours = upto(k, 177)
    check = lambda price, **kw: hx.send_check(lines, "TEST", ident, price, **dict(
        dict(hourly=hours, four_hours=fours, now_ms=last), **kw))
    ok = check(D(125))
    assert (ok["allowed"], D(ok["zone"]["near"]), D(ok["zone"]["far"]), D(ok["stop"]), ok["side"], ok["ended"]) == (
        True, D(124), D("126.75"), D("118.49"), "long", None)
    assert (check(D("123.9"))["allowed"], check(D("123.9"))["why"]) == (False, "out of zone, toward the stop")
    assert (check(D(127))["allowed"], check(D(127))["why"]) == (False, "out of zone, toward the target")
    gone = check(D(125), hourly=hours + _hours(last, 2, at={0: {"h": "127"}}), now_ms=last + 2 * H)
    assert (gone["allowed"], gone["ended"]) == (False, hx.LATE)
    until = int(ready["plan"]["valid_until_ms"])
    expired = check(D(125), four_hours=[x for x in k if x["t"] + H4 <= until], now_ms=until)
    assert (expired["allowed"], expired["ended"]) == (False, hx.VALIDITY)    # its end line not written yet
    assert hx.send_check(lines, "TEST", "TEST:long:break:0", D(125), hourly=hours, four_hours=fours,
                         now_ms=last)["allowed"] is False


def test_the_pre_send_control_has_no_permissive_default_and_refuses_what_it_cannot_read():
    """Review of #1596, finding 2 (O59): without its instant and its candles, `idea_end_at` read « no end »."""
    lines, ready, k, hours = _ready_lines()
    ident, last = ready["hypothesis"], T0 + 178 * H4
    with pytest.raises(TypeError):
        hx.send_check(lines, "TEST", ident, D(125))                            # noqa: the missing arguments
    stale = hx.send_check(lines, "TEST", ident, D(125), hourly=hours, four_hours=upto(k, 177), now_ms=last + 2 * H)
    assert stale["allowed"] is False and stale["why"].startswith("not read")   # two hours of the open block missing
    assert hx.send_check(lines, "TEST", ident, None, hourly=hours, four_hours=upto(k, 177),
                         now_ms=last)["why"] == "not read: no live price"


def test_a_missing_hour_is_never_nothing_touched_its_closed_4h_candle_decides():
    """Review of #1596, finding A (UNKNOWN ≠ FLAT): `_touched` skipped a missing hour as « nothing touched »."""
    ready = {"side": "long", "close_ms": T0, "plan": {"worst": "126.75", "stop": "118.49", "target": "138.5",
                                                      "valid_until_ms": str(T0 + 6 * H4)}}
    h = lambda t, lo, hi: {"t": t, "o": D(124), "h": D(hi), "l": D(lo), "c": D(124), "v": D(1)}
    hours = [h(T0, "123.8", "124.2")]                                         # hours 1 to 3 of the block missing
    stop_in_block = [{"t": T0, "o": D(124), "h": D("124.5"), "l": D(118), "c": D(124), "v": D(1)}]
    got = hx._ready_end(ready, "106.5", hours, stop_in_block, T0 + H4)
    assert (got["why"], got["at"], got["hour"], got["hour_known"]) == (hx.STOP, T0 + H4, T0 + H, False)
    calm = [dict(stop_in_block[0], l=D("123.5"))]
    assert hx._ready_end(ready, "106.5", hours, calm, T0 + H4) == {"why": None}
    open_block = hx._ready_end(ready, "106.5", hours, [], T0 + 2 * H)        # its 4h candle not closed
    assert open_block["why"] is None and open_block["not_read"] == f"1h candle {T0 + H} not read"
    #: never `validity` where a touch is proven by the 4h candle of the validity's own close
    last_block = [{"t": T0 + 5 * H4, "o": D(124), "h": D(127), "l": D("123.5"), "c": D(124), "v": D(1)}]
    fours = [dict(calm[0], t=T0 + i * H4) for i in range(5)] + last_block
    assert hx._ready_end(ready, "106.5", [], fours, T0 + 6 * H4)["why"] == hx.LATE


def test_a_4h_close_beyond_the_invalidation_ends_the_idea_even_if_not_judged_in_its_pass():
    ready = {"side": "long", "close_ms": T0, "plan": {"worst": "126.75", "stop": "100", "target": "138.5",
                                                      "valid_until_ms": str(T0 + 6 * H4)}}
    four = [{"t": T0, "o": D(124), "h": D(125), "l": D(124), "c": D(124), "v": D(1)},
            {"t": T0 + H4, "o": D(124), "h": D(124), "l": D("108.9"), "c": D(109), "v": D(1)},
            {"t": T0 + 2 * H4, "o": D(109), "h": D(125), "l": D(109), "c": D(125), "v": D(1)}]
    got = hx._ready_end(ready, "110", [], four, T0 + 3 * H4)
    assert (got["why"], got["at"]) == (hx.INVALIDATED, T0 + 2 * H4)


def test_an_idea_held_from_publication_is_never_sendable():
    lines, ready, k, hours = _ready_lines("Stocks")
    got = hx.send_check(lines, "TEST", ready["hypothesis"], D(125), hourly=hours, four_hours=upto(k, 177),
                        now_ms=T0 + 178 * H4)
    assert got["allowed"] is False and "session rule pending" in got["why"]


def test_no_theoretical_entry_at_or_after_a_definitive_end_and_no_phantom_position():
    """Review of #1596, finding 1 (O66): published an hour after its close, as in production, the idea ends `late` in
    hour 0 (past W), the price is back in the zone in hour 1 — no entry: the fill used to be written after the end."""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    hours = _hours(confirm_ms, 8, at={0: {"h": "127"}})
    lines, _ = _run(k, range(160, 179), hourly=hours, trend="up")
    ready = next(x for x in lines if x["event"] == hx.CONFIRMED)
    assert ready["published_ms"] == confirm_ms + H
    end = next(x for x in lines if x["event"] == hx.END and x["hypothesis"] == ready["hypothesis"])
    assert (end["reason"], end["ended_ms"], end["end_hour_ms"]) == (hx.LATE, confirm_ms + H, confirm_ms)
    events = [x["event"] for x in lines if x["hypothesis"] == ready["hypothesis"] and x["kind"] != hx.KIND]
    assert events == ["signal", "unfilled"]
    now = confirm_ms + 2 * H4
    fours = upto(k, 178)
    assert hx._taken(hx.fold(lines, "TEST")) is None
    assert hx.taken_at(lines, "TEST", hourly=hours, four_hours=fours, costs=COSTS, now_ms=now) is None
    assert hx.position_at(lines, "TEST", ready["hypothesis"], hourly=hours, four_hours=fours, costs=COSTS,
                          now_ms=now)["status"] == "unfilled"


def test_a_break_whose_first_close_beyond_was_not_judged_is_never_confirmed_later():
    """Review of #1596, finding 6: the close of 176 (the first above 122.5) is not judged; at 177's the Break used to
    confirm on a later close."""
    k = series(CONFIRM + [(178, 125)])
    lines, _ = _run(k, list(range(160, 176)) + [177], trend="up")
    ends = [(x["reason"], x["ended_ms"]) for x in lines if x["event"] == hx.END and x["scenario"] == hx.BREAK]
    assert ends == [(hx.EVENT_NOT_JUDGED, T0 + 177 * H4)]
    assert not [x for x in lines if x["event"] == hx.CONFIRMED]


def test_an_invalidation_on_a_close_not_judged_is_still_seen():
    """Finding 6: the close under the floor (106.5) at 170 is not judged; the price is back above it at 171."""
    k = series(RANGE[:-1] + [(168, 112), (170, 105), (171, 112), (179, 115)])
    lines, _ = _run(k, list(range(160, 170)) + [171], trend="up")
    ends = [(x["reason"], x["ended_ms"]) for x in lines if x["event"] == hx.END and x["scenario"] == hx.BREAK]
    assert ends == [(hx.INVALIDATED, T0 + 171 * H4)]


def test_a_trend_not_read_confirms_nothing_and_a_contrary_trend_wins_over_a_confirmation():
    """Finding B (Q-REFUSAL-ORDER, « non lu » first)."""
    k = series(CONFIRM)
    lines, _ = _run(k, range(160, 176), trend="up")                   # born at 165, the first close above at 176
    _, unread = _run(k, [176], lines=lines, trend=None)
    assert [x["event"] for x in unread[0]["lines"] if x["scenario"] == hx.BREAK] == []
    assert unread[0]["not_read"] == "trend 4h not read"
    _, contrary = _run(k, [176], lines=lines, trend="down")
    assert [(x["event"], x["reason"]) for x in contrary[0]["lines"] if x["scenario"] == hx.BREAK] == [
        (hx.END, hx.TREND_TURNED)]
    _, read = _run(k, [176], lines=lines, trend="up")                 # read: the confirmation's plan is judged
    assert [x["reason"] for x in read[0]["lines"] if x["scenario"] == hx.BREAK] == ["plan refused: " + hx.RR_BELOW]


def test_without_daily_candles_the_higher_scale_is_not_read_never_empty():
    """Finding C: no Daily candle, the ATR given — the order-2 target is unknown, never « no credible level »."""
    k = upto(series(CONFIRM), 176)[-180:]
    before = k[:-1]
    h = dict(hx.derive(before, hx.levels(before, D(10), P), 1, "none", D(2), P)[0], born_ms=k[-2]["t"])
    got = hx.plan(h, k, [], hx.levels(k, D(10), P), -1, step_of=STEP, fee_rate="0.00045", p=P,
                  close_ms=k[-1]["t"] + H4)
    assert got["refused"] == hx.NOT_READ_PLAN


def test_a_bounces_stop_is_one_step_beyond_its_contact_candle_only():
    """Finding 5, spec §5: « Un pas de prix au-delà du plus bas du contact » — the confirmation candle's lower low
    (100.5) is not the contact's (100.8)."""
    k = _k([(105, 106, 104, 105), (105, 105, "100.8", 102), (102, "102.4", "101.5", 102),
            (102, "105.6", "100.5", "105.5")])
    h = dict(BOUNCE_LONG, aligned=True, contacts=[T0], invalidation=D(99))
    j = hx.confirmed(h, k, band=D(1))
    assert j == 1
    got = hx.plan(h, k, [], [], j, step_of=STEP, fee_rate="0.00045", p=P, close_ms=k[-1]["t"] + H4)
    assert got["stop"] == D("100.79")


def test_the_level_shown_does_not_follow_its_group_when_a_new_contact_moves_it():
    """Finding 3: a new strong high at 170 (123.5, closing 122) moves the group to 123.5; the Break shown at 122.5
    confirms at its own price, 122.8 at 180, under the group's new extreme."""
    k = series(RANGE[:-1] + [(170, 122), (176, 117), (180, "122.8"), (190, 123)])
    lines, _ = _run(k, range(160, 181), trend="up")
    born = next(x for x in lines if x["event"] == hx.BORN and x["scenario"] == hx.BREAK)
    w = upto(k, 180)[-180:]
    group = next(x for x in hx.levels(w, D(10), P) if set(x["contacts"]) & set(born["contacts"]))
    assert (D(born["level"]), group["price"]) == (D("122.5"), D("123.5"))
    confirmed = [x for x in lines if x["hypothesis"] == born["hypothesis"] and x["event"] in (hx.CONFIRMED, hx.END)]
    assert [(x["event"], x["close_ms"]) for x in confirmed][:1] in ([(hx.CONFIRMED, T0 + 181 * H4)],
                                                                    [(hx.END, T0 + 181 * H4)])


def test_an_entry_certainly_before_the_end_in_its_own_hour_is_kept():
    """Second review of #1596, N1 (O66 is « no entry AFTER an end »): published an hour after its close, hour 1 opens
    in the zone at 125 and passes W (126.75) at 127.5 — filled at its open, 125 × 1.0004, then `late`."""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    hours = _hours(confirm_ms, 8, at={1: {"o": "125", "h": "127.5", "l": "124.9"}})
    lines, _ = _run(k, range(160, 179), hourly=hours, trend="up")
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    end = next(x for x in lines if x["event"] == hx.END and x["hypothesis"] == ident)
    assert (end["reason"], end["ended_ms"]) == (hx.LATE, confirm_ms + 2 * H)
    filled = next(x for x in lines if x["event"] == "filled" and x["hypothesis"] == ident)
    assert (D(filled["fill_price"]), filled["fill_hour_t"]) == (D("125.05"), confirm_ms + H)
    fours = upto(k, 178)
    assert hx.position_at(lines, "TEST", ident, hourly=hours, four_hours=fours, costs=COSTS,
                          now_ms=confirm_ms + 2 * H4)["status"] == "open"


@pytest.mark.parametrize("why, o, entered", [(hx.LATE, "123.5", True), (hx.STOP, "123.5", False),
                                             (hx.STOP, "124.5", True), (hx.LATE, "127", False),
                                             (hx.INVALIDATED, "123.5", False)])
def test_in_the_hour_of_an_end_only_an_entry_certainly_before_it(why, o, entered):
    """N1: the open in the zone always; inside the hour for `late` when it opened short of W; else ambiguous."""
    pl = {"close": "124", "worst": "126.75"}
    assert hx._entry_ok({"why": why, "hour_known": True}, {"o": D(o)}, pl, 1) is entered


def test_the_control_reads_nothing_without_the_4h_candles_since_the_confirmation():
    """N2 (O59): `four_hours` must cover every closed block from the confirmation to the instant."""
    lines, ready, k, hours = _ready_lines()
    ident, now = ready["hypothesis"], T0 + 178 * H4 + H
    later = hours + _hours(T0 + 178 * H4, 1)
    got = hx.send_check(lines, "TEST", ident, D(125), hourly=later, four_hours=upto(k, 176), now_ms=now)
    assert got["allowed"] is False and got["why"] == f"not read: 4h candle {T0 + 177 * H4} not read"
    pos = hx.position_at(lines, "TEST", ident, hourly=later, four_hours=upto(k, 176), costs=COSTS, now_ms=now)
    assert pos["status"] == hx.NOT_READ


def test_after_a_missing_hour_the_first_later_hour_read_dates_the_end():
    """N3: hour 1 missing, hour 2 read passes W, the 4h candle proves it: `late` at hour 2's close, not the block's."""
    ready = {"side": "long", "close_ms": T0, "plan": {"worst": "126.75", "stop": "118.49", "target": "138.5",
                                                      "valid_until_ms": str(T0 + 6 * H4)}}
    h = lambda t, hi: {"t": t, "o": D(124), "h": D(hi), "l": D("123.8"), "c": D(124), "v": D(1)}
    hours = [h(T0, "124.2"), h(T0 + 2 * H, "127"), h(T0 + 3 * H, "124.2")]
    four = [{"t": T0, "o": D(124), "h": D(127), "l": D("123.8"), "c": D(124), "v": D(1)}]
    got = hx._ready_end(ready, "106.5", hours, four, T0 + H4)
    assert (got["why"], got["at"], got["hour"], got["hour_known"]) == (hx.LATE, T0 + 3 * H, T0 + H, False)


def test_a_trend_not_read_never_keeps_a_hypothesis_whose_level_left_the_window():
    """N5: the trend not read skips the confirmation, never the end « level left the window »."""
    k = series(RANGE[:-1] + [(179, 115), (290, 121), (330, "121.5")])
    lines, _ = _run(k, range(179, 316), trend="up")
    _, out = _run(k, range(316, 324), lines=lines, trend=None)                 # 140, its last contact, leaves at 320
    ends = [x["reason"] for r in out for x in r["lines"] if x["event"] == hx.END and x["scenario"] == hx.BREAK]
    assert ends == [hx.OUT_OF_WINDOW]


def test_daily_candles_with_a_missing_day_are_not_read_as_the_higher_scale():
    """N6: a hole in the Daily candles: the order-2 ladder is not read, never « no credible level »."""
    k = upto(series(CONFIRM), 176)[-180:]
    before = k[:-1]
    h = dict(hx.derive(before, hx.levels(before, D(10), P), 1, "none", D(2), P)[0], born_ms=k[-2]["t"])
    days = daily(end_ms=k[-1]["t"] + H4)
    holed = days[:10] + days[11:]
    got = hx.plan(h, k, holed, hx.levels(k, D(10), P), -1, step_of=STEP, fee_rate="0.00045", p=P,
                  close_ms=k[-1]["t"] + H4)
    assert got["refused"] == hx.NOT_READ_PLAN
    stale = days[:-2]
    assert hx.plan(h, k, stale, hx.levels(k, D(10), P), -1, step_of=STEP, fee_rate="0.00045", p=P,
                   close_ms=k[-1]["t"] + H4)["refused"] == hx.NOT_READ_PLAN


def test_a_position_is_never_open_past_an_hour_not_read():
    """N7: filled, then an hour missing before the instant: « not read », never « open »."""
    lines, ready, k, hours = _ready_lines()
    ident = ready["hypothesis"]
    holed = hours[:2] + hours[3:]
    pos = hx.position_at(lines, "TEST", ident, hourly=holed, four_hours=upto(k, 177), costs=COSTS,
                         now_ms=T0 + 178 * H4)
    assert pos["status"] == hx.NOT_READ


def test_a_position_filled_before_the_end_lives_on():
    """O66: an open position outlives its idea — filled in hour 1, the idea ends `late` in hour 2."""
    k = series(ROOM)
    confirm_ms = T0 + 177 * H4
    hours = _hours(confirm_ms, 8, at={2: {"h": "127"}})
    lines, _ = _run(k, range(160, 179), hourly=hours, trend="up")
    ident = next(x for x in lines if x["event"] == hx.CONFIRMED)["hypothesis"]
    assert [x["event"] for x in lines if x["hypothesis"] == ident and x["kind"] != hx.KIND] == ["signal", "filled"]
    assert hx._taken(hx.fold(lines, "TEST")) == ident


def test_the_home_counts_the_living_ready_against_those_executable_now():
    """O62 (D7): « 4 Ready · 0 in zone »."""
    plan = {"close": "100", "worst": "102.5"}
    views = [dict(_view(c, hx.READY, {}, "1"), side="long", plan=plan, universe=u, publishable=True,
                  execution={"state": hx.EXECUTABLE, "toward": None})
             for c, u in (("A", "Crypto"), ("B", "Crypto"), ("C", "Commodities"), ("D", "Crypto"))]
    got = hx.ready_counts(views, prices={"A": D(99), "B": D(103), "C": D("99.9"), "D": D(90)})
    assert got == {"overall": {"ready": 4, "executable": 0},
                   "by_universe": {"Crypto": {"ready": 3, "executable": 0}, "Commodities": {"ready": 1, "executable": 0}}}
    assert hx.ready_counts(views)["overall"] == {"ready": 4, "executable": 4}     # at their last judged close
    assert hx.home(views, RULES)["counts"]["overall"] == {"ready": 4, "executable": 4}


def test_nothing_in_the_engine_prepares_or_sends_an_order():
    """D7, « Copy trade »: the ticket's preparation and the user's explicit confirmation stay the order path's (R8)."""
    tree = ast.parse(Path(hx.__file__).read_text(encoding="utf-8"))
    called = {getattr(n.func, "attr", getattr(n.func, "id", None)) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    assert not {c for c in called if c and any(w in c.lower() for w in ("order", "ticket", "send_", "sign"))}


def test_a_break_whose_price_leaves_the_zone_ends_late():
    k = series(RANGE[:-1] + [(172, 122), (174, 120), (175, 121), (176, 124), (177, 128), (200, 128)])
    lines, _ = _run(k, range(160, 179), hourly=_hours(T0 + 177 * H4, 12, low="123.9", high="128.5"), trend="up")
    ended = [x for x in lines if x["event"] == hx.END and x.get("state") == hx.READY]
    assert [(x["reason"], x["close_ms"]) for x in ended] == [(hx.LATE, T0 + 178 * H4)]
