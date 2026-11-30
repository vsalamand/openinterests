"""LOT C4 — RDT SWING MEASURES: Trigger (M6), System Risk (M7), the ticket's policy (M8), Evaluation (M9) (framing
`openinterests-reviews/77-trade-like-a-machine/v2/17-checkpoint-final.md` §5, lot C4: « Trigger, portefeuille
théorique, politique du ticket, R net avec les frais du marché, témoin, un intervalle » — « Chaque chiffre relu dans
le registre ; théorique et exécuté jamais dans une même table ; une clôture rejouée rend les mêmes lignes »; the rules,
`03-specifications-des-moteurs.md` revision 5 with its « Précisions de lecture » M6-1 to M9-9).

THE CONFORMANCE CASES are an independent oracle's, computed by hand from 03 alone (`tests/fixtures/rdt_swing/m6_*.json`
to `m9_*.json`, branch `test/c4-hand-cases`): this file maps them to the module's inputs and its output to the
oracle's vocabulary, and asserts only the keys the oracle wrote. The tests below them prove what the oracle cannot
see: a replayed close writes the same lines once, every figure is re-read from the registry, the theoretical never
meets the executed, the costs are the product's own (the fee formula moved out of `orders/`, the slippage model
imported, both named by the version file), and a market's missing cost data stays missing.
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
from tests.test_rdt_swing_engines import _expand, _same

FIXTURES = Path(__file__).parent / "fixtures" / "rdt_swing"
RULES = system_rules.load("rdt-swing", 1)
H, H4, DAY = 3_600_000, 14_400_000, 86_400_000
SIDE_S = {"long": 1, "short": -1}
STATUS = {rs.ADMITTED: "admis", rs.DEBIT_REACHED: "débit du jour atteint", rs.PORTFOLIO_FULL: "portefeuille plein",
          rs.ALREADY_HELD: "déjà tenu"}


def _factor(x) -> str:
    return {"1/2": "0.5"}.get(x, x)


# -- the oracle's cases ---------------------------------------------------------------------------------------------

def _plan(given: dict, mode: str, coin: str = "X") -> dict:
    s = SIDE_S[given["side"]]
    return dict(rs.Rules(RULES).identity(mode=mode, kind="plan", instant_ms=1, setup_id="compression"),
                coin=coin, side=given["side"], s=s, status="planned", **{k: given[k] for k in "NEPC"})


def _sig(case, given: dict, **kw) -> dict:
    """An admitted signal line, as `measure_close` writes it, for the plan the case gives (its levels raw)."""
    rate = case["inputs"].get("slippage_rate")
    return dict(s=SIDE_S[given["side"]], mode=case["mode"], **{k: given[k] for k in "NEPC"},
                costs={"entry_slip": rate, "stop_slip": rate}, **kw)


def _m6_signal(case):
    inp, t = case["inputs"], case["instant_ms"]
    market = {"state": "up", "window_open": inp["window_open"], "factor": "1", "reference": "BTC",
              "window": {"opened_ms": t - H4}}
    four = [] if inp["close_t0"] is None else [{"t": t - H4, "o": D(inp["close_t0"]), "h": D(inp["close_t0"]),
                                                "l": D(inp["close_t0"]), "c": D(inp["close_t0"]), "v": D(1)}]
    x = rs.signal(_plan(inp["plan_at_previous_close"], case["mode"]), market, RULES, t, four_h=four,
                  volume_x_4h=inp["volume_x_4h"])
    return {"signal": x["status"] == "signal" and inp["admitted_by_m4_m7"], "plan_armed": x["plan_armed"],
            "evaluable": x["status"] != rs.NOT_EVALUABLE}


def _hold(case, plan, f, hourly):
    g = rs.manage(plan, f, RULES, case["instant_ms"], hourly=hourly)
    return None if g["status"] == rs.OPEN else {"kind": g["kind"], "price": g["price"], "hour_t": g["hour_t"]}


def _m6_fill(case):
    inp, t0 = case["inputs"], case["inputs"]["t0_close_ms"]
    sig = _sig(case, inp["plan"], signal_ms=t0, published_ms=rs.publication_ms(t0, inp["published_ms"], RULES))
    hourly = _expand(inp["h1"])
    f = rs.fill(sig, RULES, case["instant_ms"], hourly=hourly, cancelled_ms=inp.get("plan_cancelled_at_ms"))
    assert f["idea_end_ms"] == min(inp["idea_end_ms"], inp.get("plan_cancelled_at_ms") or inp["idea_end_ms"])
    got = {"filled": f["status"] == rs.FILLED, "fill_price": f["price"], "fill_hour_t": f["hour_t"],
           "status": {rs.UNFILLED: "non rempli"}.get(f["status"], f["status"])}
    if f["status"] == rs.FILLED:
        got["exit"] = _hold(case, sig, f, hourly)
    return got


def _signals_ordered(inp, instant):
    """The signals of the instant in M4's order there (C3's `ranking`, on the candidates the case gives)."""
    rows = []
    for c in inp["candidates"]:
        sel = dict(rs.Rules(RULES).identity(mode=c["mode"], kind="selection", instant_ms=instant), coin=c["name"],
                   side=c["side"], s=SIDE_S[c["side"]], status="kept", box=None, bonus_count=len(c["bonuses"]),
                   countermove_rs=c.get("fr_counter"))
        rows.append(dict(sel, status="level", setup_id="compression", selection=sel))
    ranked = rs.ranking(rows, RULES, instant, volume_x_4h={c["name"]: c.get("volume_x_4h") for c in inp["candidates"]})
    return [x["coin"] for x in ranked if x["coin"] in inp["signals_at_instant"] and x["status"] == "ready"]


def _signal_lines(universe, entries):
    """Registry lines for entries the case gives: admitted signals (`signal_ms`), exited (`closed_ms`), or ended
    unfilled (`idea_end_ms`)."""
    r, out = rs.Rules(RULES), []
    for e in entries:
        t = e.get("signal_close_ms") or e.get("signalled_ms") or e.get("opened_ms")
        sig = dict(r.identity(mode="relative-strength", kind="signal", instant_ms=t, setup_id="compression"),
                   universe=universe, coin=e["name"], setup_id="compression", signal_ms=t)
        out.append(sig)
        if e.get("closed_ms"):
            out.append(dict(sig, kind="step", event="exited", close_ms=e["closed_ms"]))
        if e.get("status") == "non rempli":
            out.append(dict(sig, kind="unfilled", event="unfilled", close_ms=e["idea_end_ms"]))
    return out


def _m6_debit(case):
    inp, t = case["inputs"], case["instant_ms"]
    port = rs.book(_signal_lines(inp["universe"], inp.get("entries_today", []) + inp.get("entries_before", [])),
                   RULES, t, universe=inp["universe"])
    order = _signals_ordered(inp, t)
    got = rs.admit([{"coin": c, "factor": "1"} for c in order], port, RULES, t)
    return {"signals": [{"name": x["coin"], "status": STATUS[x["status"]]} for x in got]}


def _m6(case):
    inp = case["inputs"]
    return _m6_signal(case) if "plan_at_previous_close" in inp else _m6_debit(case) if "candidates" in inp \
        else _m6_fill(case)


def _admitted(universe, portfolio, signals, instant):
    port = rs.book(_signal_lines(universe, portfolio), RULES, instant, universe=universe)
    port["entries_today"] = 0          # the M7 cases state no debit (M4's, the m6 cases'): only the places are read
    got = rs.admit([{"coin": x["name"], "factor": _factor(x["size_factor"])} for x in signals], port, RULES, instant)
    return [{"name": x["coin"], "status": STATUS[x["status"]], "weight_r": x["weight_r"]} for x in got]


def _m7(case):
    inp, t = case["inputs"], case["instant_ms"]
    if "universes" in inp:
        return {"by_universe": {u["universe"]: _admitted(u["universe"], u["portfolio"], u["signals"], t)
                                for u in inp["universes"]}}
    return {"signals": _admitted(inp["universe"], inp["portfolio"],
                                 inp.get("signals") or inp["signals_in_m4_order"], t)}


def _m8(case):
    inp = case["inputs"]
    hourly = _expand(inp["h1"])
    sig = _sig(case, inp["plan"])
    entry = next((k for k in hourly if k["t"] == inp["fill_hour_t"]), None)
    rate = D(inp["slippage_rate"])
    at_open = entry is not None and entry["o"] * (1 + sig["s"] * rate) == D(inp["fill_price"])
    f = {"price": inp["fill_price"], "hour_t": inp["fill_hour_t"], "how": "open" if at_open else "limit"}
    ex = _hold(case, sig, f, hourly)
    return {"exit": ex, "status": "ouverte" if ex is None else "sortie"}


def _hours_of(trade, listed, value):
    """The case's hourly list as {hour: value}; an empty list is the derivation's « no funding »: rate 0 at every
    settlement, the price unused."""
    if listed:
        return {x["t"]: x[value] for x in listed}
    return {h: "0" if value == "rate" else trade["fill_price"] for h in
            range(trade["fill_hour_t"] + H, trade["exit_hour_t"] + H, H)}


def _m9_trade(case):
    inp = case["inputs"]
    tr = inp["trade"]
    trade = dict(tr, s=SIDE_S[tr["side"]])
    ev = rs.evaluate(trade, RULES, fee_rate=inp["fee_rate_per_side"], funding=_hours_of(tr, inp["funding"], "rate"),
                     prices=_hours_of(tr, inp["hour_open_prices"], "open"))
    return {"gross_r": ev["gross_r"], "fees_r": ev["fees_r"], "funding_r": ev["funding_r"],
            "r_net": ev["net_r"] if ev["status"] == "evaluated" else "non évaluable",
            "counted_apart": ev["status"] != "evaluated"}


def _lines_of(given: dict, universe="Crypto") -> list:
    """Registry lines for the trades and unfilled signals of an aggregate case: a signal, its fill, its exit and its
    end for each trade (the end at its exit); a signal and its unfilled end for each unfilled one."""
    r, line, out = rs.Rules(RULES), given["line"], []
    for i, x in enumerate(given["trades_in_exit_order"] + given["unfilled"]):
        end_ms = x.get("exit_ms") or x["idea_end_ms"]
        t0 = end_ms - DAY + i                  # a distinct signal close, before its end
        sig = dict(r.identity(mode=line["mode"], kind="signal", instant_ms=t0, setup_id="compression"),
                   universe=line["universe"], side=line["side"], coin=x["id"], signal_ms=t0, window=x["window"],
                   factor=_factor(x.get("size_factor", "1")))
        out.append(sig)
        if "r_net" in x:
            out.append(dict(sig, kind="step", event="filled", close_ms=t0 + H4))
            out.append(dict(sig, kind="step", event="exited", close_ms=end_ms))
            out.append(dict(sig, kind="end", event="end", close_ms=end_ms, exit_hour_t=end_ms, exit_kind="stop",
                            net_r=x["r_net"], witness=rs.NA if line["mode"] == rs.AT else None))
        else:
            out.append(dict(sig, kind="unfilled", event="unfilled", close_ms=end_ms))
    return out


def _measures(row: dict) -> dict:
    iv = row["interval"]
    return dict(row, interval_95="trop peu de fenêtres" if iv["status"] == rs.TOO_FEW_WINDOWS else iv)


def _m9(case):
    inp, t = case["inputs"], case["instant_ms"]
    if "lines" in inp:
        rows = rs.aggregate([x for g in inp["lines"] for x in _lines_of(g)], RULES, t)["rows"]
        return {"rows": [_measures(x) for x in rows], "total_row": None}
    if "trades_in_exit_order" in inp:
        return _measures(rs.aggregate(_lines_of(inp), RULES, t)["rows"][0])
    tr = inp["trade"]
    if tr.get("status") == "non rempli":
        row = rs.aggregate(_lines_of({"line": {"universe": "Crypto", "mode": case["mode"], "side": tr["side"]},
                                      "trades_in_exit_order": [], "unfilled": [{"id": "U", "window": "W",
                                                                                "idea_end_ms": t}]}), RULES, t)
        row = row["rows"][0]
        return {"r_net": row["mean_r_net"], "counts_in": "non-remplissage" if row["unfilled"] == 1 else None}
    if "reference" in inp:
        return _m9_witness(case)
    if "fee_rate_per_side" not in inp:
        return {"witness": "sans objet" if rs.witness(dict(tr, s=SIDE_S[tr["side"]]), mode=tr["mode"], hourly=[],
                                                     funding={}, fee_rate=None, slip=None) == rs.NA else "?"}
    return _m9_trade(case)


def _pct(x):
    return None if x is None else str(D(x) * 100)


def _m9_witness(case):
    inp = case["inputs"]
    tr, ref = inp["trade"], inp["reference"]
    #: the return on the capital engaged does not depend on 1 R: any E, P give it (here 1 R = 1)
    trade = dict(tr, s=SIDE_S[tr["side"]], E=tr["fill_price"], P=str(D(tr["fill_price"]) - SIDE_S[tr["side"]]))
    ev = rs.evaluate(trade, RULES, fee_rate=tr["fee_rate_per_side"], funding=_hours_of(tr, tr["funding"], "rate"),
                     prices=_hours_of(tr, [], "open"))
    tw = rs.witness(trade, mode=case["mode"], hourly=_expand(ref["h1"]), funding=_hours_of(tr, ref["funding"], "rate"),
                    fee_rate=ref["fee_rate_per_side"], slip=ref["slippage_rate"])
    return {"trade_return_pct": _pct(ev["return"]),
            "witness": {"entry_price": tw["entry_price"], "exit_price": tw["exit_price"],
                        "return_pct": _pct(tw["return"])}}


STEPS = {"m6_trigger": _m6, "m7_risk": _m7, "m8_policy": _m8, "m9_evaluation": _m9}


def _cases():
    out = []
    for step in STEPS:
        doc = json.loads((FIXTURES / f"{step}.json").read_text(encoding="utf-8"))
        assert doc.get("open_questions", []) == [], f"{step}: an open question is left"
        out += [pytest.param(step, c, id=c["id"]) for c in doc["cases"]]
    return out


#: CASES WHOSE EXPECTED RESULT THE MODULE DOES NOT REACH, REPORTED — never changed here to fit the code. None.
DISAGREEMENTS: dict = {}


@pytest.mark.parametrize("step,case", _cases())
def test_the_oracle_hand_case(step, case, request):
    assert "pending" not in case and "pending" not in json.dumps(case["expected"])
    if case["id"] in DISAGREEMENTS:
        request.applymarker(pytest.mark.xfail(reason=DISAGREEMENTS[case["id"]], strict=True))
    assert _same(case["expected"], STEPS[step](case)) == []


def test_every_c4_step_has_its_oracle_cases():
    counts = {s: len(json.loads((FIXTURES / f"{s}.json").read_text())["cases"]) for s in STEPS}
    assert all(n >= 8 for n in counts.values()), counts


# -- purity, and the theoretical apart from the executed ------------------------------------------------------------

FORBIDDEN = ("openinterests.orders", "openinterests.account", "openinterests.execution", "openinterests.app",
             "openinterests.portfolio")


def test_the_measures_load_no_order_journal_portfolio_account_or_execution_module():
    code = "import sys, openinterests.ideas.rdt_swing; print('\\n'.join(sorted(sys.modules)))"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    loaded = set(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                                check=True).stdout.split())
    assert {"openinterests.market.fees_formula", "openinterests.simulation.exp1.engine"} <= loaded
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN) or "journal" in m or "portfolio" in m) == []


def test_the_fee_formula_is_one_the_orders_reuse_never_a_copy():
    fees = ast.parse((Path(rs.__file__).parents[1] / "orders" / "fees.py").read_text())
    imported = {f"{n.module}.{a.name}" for n in ast.walk(fees) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert "openinterests.market.fees_formula.deployed_taker" in imported
    formula = ast.parse((Path(rs.__file__).parents[1] / "market" / "fees_formula.py").read_text())
    assert not [n for n in ast.walk(formula) if isinstance(n, (ast.Import, ast.ImportFrom))
                and "orders" in ast.dump(n)]


def test_an_executed_line_never_enters_the_measures():
    executed = {"coin": "SOL", "kind": "fill", "px": "100", "sz": "1", "closedPnl": "3"}
    with pytest.raises(ValueError, match="executed result never shares"):
        rs.aggregate([executed], RULES, 1)


# -- costs ----------------------------------------------------------------------------------------------------------

def test_the_version_names_the_costs_and_a_market_without_its_data_is_not_evaluable():
    doc = RULES["parameters"]
    assert (doc["M6"]["slippage"]["value"], doc["M9"]["fee_per_side_other_dex"]["value"],
            doc["M9"]["interval_level"]["value"]) == (rs.PRODUCT_SLIPPAGE, rs.PRODUCT_FEES, 0.95)
    first = rs.market_costs(RULES, "BTC")
    assert first["fee_rate"] is None and "no liquidity rank" in first["reason"]
    deployed = rs.market_costs(RULES, "xyz:TSLA", fees={"growth_mode": True}, liquidity_rank=1)
    assert deployed["fee_rate"] is None and "deployer fee scale not published" in deployed["reason"]
    unnamed = copy.deepcopy(RULES)
    unnamed["parameters"]["M6"]["slippage"]["value"] = None
    assert "M6.slippage has no value" in rs.market_costs(unnamed, "BTC", liquidity_rank=1)["reason"]


@pytest.mark.parametrize("coin, fees, rank, fee, entry", [
    ("BTC", None, 1, "0.00045", "0.0004"),                                          # first DEX, top-5 liquidity
    ("SOL", None, 10, "0.00045", "0.0006"),
    ("HYPE", None, 40, "0.00045", "0.001"),
    ("xyz:TSLA", {"deployer_fee_scale": "1.0", "growth_mode": True}, 30, "0.00009", "0.001"),
    ("xyz:GOLD", {"deployer_fee_scale": "0.5", "growth_mode": False}, 12, "0.000675", "0.0006"),
])
def test_the_costs_are_the_products_fee_formula_and_pessimistic_slippage(coin, fees, rank, fee, entry):
    got = rs.market_costs(RULES, coin, fees=fees, liquidity_rank=rank)
    assert (D(got["fee_rate"]), D(got["entry_slip"]), D(got["stop_slip"])) == (D(fee), D(entry), D("0.001"))
    from openinterests.orders import fees as order_fees
    if fees:
        assert D(order_fees.reference_fee(coin, fees)["taker_rate"]) == D(fee)


# -- one universe, close after close: the registry, replayed --------------------------------------------------------

T0 = 1_784_548_800_000                                        # 2026-07-20T12:00Z, a 4h close


def _candidate(coin="SOL", t=T0, close="101", N="100", E="102", P="97", C="112", position=1):
    plan = dict(rs.Rules(RULES).identity(mode=rs.RS, kind="plan", instant_ms=t - H4, setup_id="compression"),
                coin=coin, side="long", s=1, status="planned", N=N, E=E, P=P, C=C, I="97.01")
    market = {"state": "up", "window_open": True, "factor": "1", "reference": "BTC", "window": {"opened_ms": t - H4}}
    c = D(close)
    return {"plan": plan, "now": dict(plan, status="planned"), "market": market,
            "rank": {"status": "ready", "position": position, "rank": 3},
            "four_h": [{"t": t - H4, "o": c, "h": c, "l": c, "c": c, "v": D(1)}], "volume_x_4h": "1.2",
            "tick": "0.01", "published_ms": None}


def _hours(start, rows):
    return [{"t": start + i * H, "o": D(o), "h": D(h), "l": D(lo), "c": D(c), "v": D(1)}
            for i, (o, h, lo, c) in enumerate(rows)]


def _markets():
    flat = [("100", "101", "99.5", "100.5")]
    sol = _hours(T0 + H, flat + [("100.5", "101", "99", "100")] * 4 + [("99", "99", "96.5", "97")])
    btc = _hours(T0 + H, [("50000", "50100", "49900", "50000")] * 6)
    rate = {T0 + i * H: "0.0001" for i in range(1, 12)}
    return {"SOL": {"hourly": sol, "funding": rate, "liquidity_rank": 8},
            "BTC": {"hourly": btc, "funding": rate, "liquidity_rank": 1}}


def _run(root, closes, rules=RULES, markets=None):
    for t in closes:
        lines = registry.read(root, "rdt-swing")
        cands = [_candidate()] if t == T0 else []
        registry.append(root, rs.measure_close("Crypto", lines, cands, markets or _markets(), rules, t,
                                               replay=True))


def test_a_replayed_close_writes_the_same_lines_and_none_twice(tmp_path):
    closes = [T0, T0 + H4, T0 + 2 * H4]
    _run(tmp_path, closes)
    first = registry.path(tmp_path, "rdt-swing").read_bytes()
    events = [x["event"] for x in registry.read(tmp_path, "rdt-swing")]
    assert events == ["signal", "filled", "exited", "end"]
    for t in closes:                                           # each close again, on the registry as it now stands
        lines = registry.read(tmp_path, "rdt-swing")
        cands = [_candidate()] if t == T0 else []
        assert rs.measure_close("Crypto", lines, cands, _markets(), RULES, t, replay=True) == []
    _run(tmp_path, closes)
    assert registry.path(tmp_path, "rdt-swing").read_bytes() == first
    # the registry itself writes a line once: the same lines appended again, by a runner that kept no memory
    again = [{k: v for k, v in x.items() if k != "schema"} for x in registry.read(tmp_path, "rdt-swing")]
    assert registry.append(tmp_path, again) == 0
    assert registry.path(tmp_path, "rdt-swing").read_bytes() == first
    # a replay from an empty registry gives the very same lines, byte for byte
    _run(tmp_path / "again", closes)
    assert registry.path(tmp_path / "again", "rdt-swing").read_bytes() == first


def test_a_replay_that_disagrees_with_what_is_written_is_refused(tmp_path):
    _run(tmp_path, [T0])
    sig = registry.read(tmp_path, "rdt-swing")[0]
    before = registry.path(tmp_path, "rdt-swing").read_bytes()
    with pytest.raises(registry.RegistryRefusal, match="already written with another content"):
        registry.append(tmp_path, [dict({k: v for k, v in sig.items() if k != "schema"}, E="101.99")])
    assert registry.path(tmp_path, "rdt-swing").read_bytes() == before


def test_every_figure_is_reread_from_the_registry(tmp_path):
    _run(tmp_path, [T0, T0 + H4, T0 + 2 * H4])
    lines = registry.read(tmp_path, "rdt-swing")
    end = next(x for x in lines if x["kind"] == "end")
    # by hand: filled at the 13:00Z open 100 + 0.06 % (liquidity rank 8, the pessimistic model) = 100.06; the 18:00Z
    # hour touches 97: out at 97 × (1 − 0.1 %) = 96.903; 1 R = 102 − 97 = 5
    assert (D(end["fill_price"]), D(end["exit_price"]), end["exit_kind"]) == (D("100.06"), D("96.903"), "stop")
    gross = (D("96.903") - D("100.06")) / 5
    fees = D("0.00045") * (D("100.06") + D("96.903")) / 5
    funding = -D("0.0001") * (4 * D("100.5") + D("99")) / 5    # settlements 14:00Z to 18:00Z, at each hour's open
    assert (D(end["gross_r"]), D(end["fees_r"]), D(end["funding_r"])) == (gross, fees, funding)
    assert D(end["net_r"]) == gross - fees + funding
    # the witness: BTC flat at 50000, long, entering at the 13:00Z open, leaving at the 18:00Z close, 0.04 % slippage
    x0, x1 = D(50000) * D("1.0004"), D(50000) * D("0.9996")
    tw = (x1 - x0 - D("0.00045") * (x0 + x1) - D("0.0001") * 5 * 50000) / x0
    assert D(end["witness"]["return"]) == tw
    row = rs.aggregate(lines, RULES, T0 + 2 * H4)["rows"][0]
    assert (row["universe"], row["mode"], row["side"], row["signals"], row["trades"]) == ("Crypto", rs.RS, "long",
                                                                                         1, 1)
    assert D(row["mean_r_net"]) == D(end["net_r"]) and row["worst_streak"] == 1
    assert row["interval"]["status"] == rs.TOO_FEW_WINDOWS
    assert D(row["witness"]["mean_witness_return"]) == tw
    # the same aggregate from the bytes on disk, and from the lines in memory
    again = [json.loads(x) for x in registry.path(tmp_path, "rdt-swing").read_text().splitlines()]
    assert rs.aggregate(again, RULES, T0 + 2 * H4) == rs.aggregate(lines, RULES, T0 + 2 * H4)


def test_a_signal_without_its_costs_holds_its_place_for_its_life_then_ends_not_evaluable(tmp_path):
    markets = _markets()
    del markets["SOL"]["liquidity_rank"]          # no rank at the signal: no slippage
    _run(tmp_path, [T0, T0 + H4, T0 + 5 * H4], markets=markets)
    lines = registry.read(tmp_path, "rdt-swing")
    assert [x["event"] for x in lines] == ["signal"]
    assert "SOL: no liquidity rank" in lines[0]["costs"]["reason"]
    assert rs.book(lines, RULES, T0 + 5 * H4, universe="Crypto")["places"] == 1
    _run(tmp_path, [T0 + 6 * H4], markets=markets)
    lines = registry.read(tmp_path, "rdt-swing")
    assert [(x["event"], x["close_ms"], x.get("net_r")) for x in lines] == [("signal", T0, None),
                                                                             ("end", T0 + 6 * H4, None)]
    assert rs.book(lines, RULES, T0 + 6 * H4, universe="Crypto")["places"] == 0
    row = rs.aggregate(lines, RULES, T0 + 6 * H4)["rows"][0]
    assert (row["signals"], row["trades"], row["not_evaluable"], row["unfilled_rate"]) == (1, 0, 1, None)


def test_a_written_fill_is_read_never_recomputed_and_missing_data_writes_nothing(tmp_path):
    _run(tmp_path, [T0, T0 + H4])
    assert [x["event"] for x in registry.read(tmp_path, "rdt-swing")] == ["signal", "filled"]
    lines = registry.read(tmp_path, "rdt-swing")
    late = T0 + 7 * H4                                             # after the idea's life
    assert rs.measure_close("Crypto", lines, [], {}, RULES, late, replay=True) == []
    assert rs.measure_close("Crypto", lines, [], {"SOL": {"unavailable": False}}, RULES, late, replay=True) == []
    # the hours of the fill gone from the data given: the exit and the end still read the fill written
    markets = _markets()
    markets["SOL"]["hourly"] = [k for k in markets["SOL"]["hourly"] if k["t"] > T0 + H]
    out = rs.measure_close("Crypto", lines, [], markets, RULES, late, replay=True)
    assert [x["event"] for x in out] == ["exited", "end"]
    filled = next(x for x in lines if x["event"] == "filled")
    assert out[1]["fill_price"] == filled["price"] and out[1]["fill_hour_t"] == filled["hour_t"]


def test_live_the_fill_starts_at_the_effective_publication_read_in_the_registry(tmp_path):
    lines = []
    out = rs.measure_close("Crypto", lines, [_candidate()], _markets(), RULES, T0, replay=False)
    assert out[0]["published_ms"] is None and out[0]["published_from"] == "awaited"
    registry.append(tmp_path, out)
    lines = registry.read(tmp_path, "rdt-swing")
    assert rs.measure_close("Crypto", lines, [], _markets(), RULES, T0 + H4, replay=False) == []
    # published at 14:30Z: the first hour retained opens at 15:00Z (100.5 + 0.06 %), never the 13:00Z or 14:00Z one
    registry.append(tmp_path, [rs.published(lines[0], T0 + 2 * H + H // 2, RULES)])
    lines = registry.read(tmp_path, "rdt-swing")
    out = rs.measure_close("Crypto", lines, [], _markets(), RULES, T0 + H4, replay=False)
    assert [(x["event"], x["hour_t"], D(x["price"])) for x in out] == [("filled", T0 + 3 * H,
                                                                        D("100.5") * D("1.0006"))]


def test_live_an_idea_never_published_ends_unfilled(tmp_path):
    registry.append(tmp_path, rs.measure_close("Crypto", [], [_candidate()], _markets(), RULES, T0, replay=False))
    lines = registry.read(tmp_path, "rdt-swing")
    out = rs.measure_close("Crypto", lines, [], _markets(), RULES, T0 + 6 * H4, replay=False)
    assert [(x["event"], x["reason"]) for x in out] == [("unfilled", "never_published")]


def test_a_cancellation_at_a_close_frees_the_place_at_that_close(tmp_path):
    markets = _markets()
    markets["SOL"]["hourly"] = _hours(T0 + H, [("104", "105", "103", "104")] * 30)
    registry.append(tmp_path, rs.measure_close("Crypto", [], [_candidate()], markets, RULES, T0, replay=True))
    sig = registry.read(tmp_path, "rdt-swing")[0]
    cancel = dict(rs.Rules(RULES).identity(mode=rs.RS, kind="cancel", instant_ms=T0 + H4, setup_id="compression"),
                  coin="SOL", reason="no_more_level")
    registry.append(tmp_path, [cancel])                          # lot C3's cancellation, written at that close first
    lines = registry.read(tmp_path, "rdt-swing")
    out = rs.measure_close("Crypto", lines, [], markets, RULES, T0 + H4, replay=True)
    assert [(x["event"], x["close_ms"], x["reason"]) for x in out] == [("unfilled", T0 + H4, "plan_cancelled")]
    assert rs.book(lines + out, RULES, T0 + H4, universe="Crypto")["places"] == 0
    assert sig["coin"] == "SOL"


def test_an_entry_hour_opening_beyond_the_stop_exits_at_its_open_even_after_a_limit_fill():
    sig = {"s": 1, "E": "102", "P": "97", "C": "112", "signal_ms": T0, "published_ms": T0 + H,
           "costs": {"entry_slip": "0.0004", "stop_slip": "0.001"}}
    hourly = _hours(T0 + H, [("103", "103.5", "102.5", "103"), ("96", "96.5", "95", "96")])
    f = rs.fill(sig, RULES, T0 + H4, hourly=hourly)
    assert (f["status"], f["price"], f["hour_t"]) == (rs.FILLED, "102", T0 + 2 * H)
    g = rs.manage(sig, f, RULES, T0 + H4, hourly=hourly)
    assert (g["kind"], D(g["price"]), g["gap"]) == (rs.STOP, D(96) * D("0.999"), True)


def test_the_measures_skip_another_version_and_refuse_another_system():
    other = {"system_id": "rdt-swing", "version": 2, "kind": "end", "close_ms": 1, "universe": "Crypto"}
    assert rs.aggregate([other], RULES, 2)["rows"] == []
    with pytest.raises(ValueError):
        rs.aggregate([dict(other, system_id="another-system")], RULES, 2)


def test_an_unfilled_idea_frees_its_place_and_the_debit_counts_the_utc_day(tmp_path):
    gone = _candidate()
    markets = _markets()
    markets["SOL"]["hourly"] = _hours(T0 + H, [("104", "105", "103", "104")] * 30)
    lines = []
    for t in (T0, T0 + H4, T0 + 6 * H4):
        out = rs.measure_close("Crypto", lines, [gone] if t == T0 else [], markets, RULES, t, replay=True)
        registry.append(tmp_path, out)
        lines = registry.read(tmp_path, "rdt-swing")
    assert [(x["event"], x["close_ms"]) for x in lines] == [("signal", T0), ("unfilled", T0 + 6 * H4)]
    assert rs.book(lines, RULES, T0 + 6 * H4, universe="Crypto") == {"held": {}, "places": 0, "entries_today": 0}
    assert rs.book(lines, RULES, T0 + H4, universe="Crypto") == {"held": {"SOL": 1}, "places": 1, "entries_today": 1}


def test_signals_beyond_the_debit_are_logged_with_their_reason(tmp_path):
    cands = [_candidate(coin=c, position=i + 1) for i, c in enumerate(("AAA", "BBB", "CCC"))]
    out = rs.measure_close("Crypto", [], cands, {}, RULES, T0, replay=True)
    assert [(x["coin"], x["kind"], x.get("status")) for x in out] == [
        ("AAA", "signal", None), ("BBB", "signal", None), ("CCC", "selection", rs.DEBIT_REACHED)]
    assert registry.append(tmp_path, out) == 3


def test_e_and_p_are_rounded_at_the_signal_toward_n_and_away_from_the_entry():
    c = _candidate(N="100", E="102.0049", P="96.9951", C="112")
    line = rs.measure_close("Crypto", [], [c], {}, RULES, T0, replay=True)[0]
    assert (line["E"], line["P"], line["E_raw"], line["P_raw"]) == ("102.00", "96.99", "102.0049", "96.9951")
