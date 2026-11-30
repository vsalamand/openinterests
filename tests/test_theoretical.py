"""THEORETICAL RESULTS AND COSTS, INDEPENDENT OF ANY SYSTEM (framing `openinterests-reviews/81-trading-intelligence/
CADRAGE.md` §8): `ideas/theoretical.py`, carried from lot C4 of RDT Swing (tag `rdt-swing-2026-11-30`) without any of
its rules.

THE CONFORMANCE CASES are an independent oracle's, computed by hand without reading the code
(`tests/fixtures/theoretical/`, copied unchanged from the C4 fixtures: the cases whose inputs are a plan's E, P, C and
the candles — the fill, the ticket's policy, the result, the witness, the measures; none judges a rule of RDT). This
file maps them to the module and asserts only the keys the oracle wrote. The tests below them prove what the oracle
cannot see: no rule, no order module, the costs the product's own, the measures re-read from the registry.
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

from openinterests.ideas import registry, system_rules
from openinterests.ideas import theoretical as th

FIXTURES = Path(__file__).parent / "fixtures" / "theoretical"
MODULE = Path(th.__file__)
H, H4, DAY = 3_600_000, 14_400_000, 86_400_000
SIDE_S = {"long": 1, "short": -1}
#: 03 rev. 5, M9-5 (the oracle's reading): the one interval at 95 %
LEVEL = "0.95"
STEP_MS = {"1d": DAY, "4h": H4, "1h": H}


def _expand(series: dict) -> list:
    """The oracle's compact series (its README): one candle a row, `{"repeat": n, …}`, `{"cycle": [...], "times": n}`
    or `{"skip": n}` (a hole), the first opening at `start`, each next one `step` later."""
    step, t, out = STEP_MS[series["step"]], series["start"], []
    for row in series["candles"]:
        if "skip" in row:
            t += step * row["skip"]
            continue
        rows = row["cycle"] * row["times"] if "cycle" in row else [row] * row.get("repeat", 1)
        for r in rows:
            out.append({"t": t, **{k: D(r[k]) for k in "ohlcv"}})
            t += step
    return out


def _same(expected, got, where="") -> list:
    """The differences on the keys the oracle wrote; a decimal compared at the places the oracle wrote it."""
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


# -- the oracle's cases ---------------------------------------------------------------------------------------------

def _hold(case, plan, rate, f, hourly):
    g = th.manage(s=SIDE_S[plan["side"]], P=plan["P"], C=plan["C"], filled=f, stop_slip=rate, hourly=hourly,
                  instant_ms=case["instant_ms"])
    return None if g["status"] == th.OPEN else {"kind": g["kind"], "price": g["price"], "hour_t": g["hour_t"]}


def _fill(case):
    inp = case["inputs"]
    t0, plan, rate = inp["t0_close_ms"], inp["plan"], inp["slippage_rate"]
    #: a replay (`published_ms` null): one full hour after the close, the oracle's convention (its README)
    published = inp["published_ms"] if inp["published_ms"] is not None else t0 + H
    end = min(inp["idea_end_ms"], inp.get("plan_cancelled_at_ms") or inp["idea_end_ms"])
    hourly = _expand(inp["h1"])
    f = th.fill(s=SIDE_S[plan["side"]], E=plan["E"], published_ms=published, idea_end_ms=end, entry_slip=rate,
                hourly=hourly, instant_ms=case["instant_ms"])
    got = {"filled": f["status"] == th.FILLED, "fill_price": f["price"], "fill_hour_t": f["hour_t"],
           "status": {th.UNFILLED: "non rempli"}.get(f["status"], f["status"])}
    if f["status"] == th.FILLED:
        got["exit"] = _hold(case, plan, rate, f, hourly)
    return got


def _policy(case):
    inp = case["inputs"]
    hourly, rate, s = _expand(inp["h1"]), D(inp["slippage_rate"]), SIDE_S[inp["plan"]["side"]]
    entry = next((k for k in hourly if k["t"] == inp["fill_hour_t"]), None)
    at_open = entry is not None and entry["o"] * (1 + s * rate) == D(inp["fill_price"])
    f = {"price": inp["fill_price"], "hour_t": inp["fill_hour_t"], "how": "open" if at_open else "limit"}
    ex = _hold(case, inp["plan"], inp["slippage_rate"], f, hourly)
    return {"exit": ex, "status": "ouverte" if ex is None else "sortie"}


def _hours_of(trade, listed, value):
    """The case's hourly list as {hour: value}; an empty list is the derivation's « no funding »: rate 0 at every
    settlement, the price unused."""
    if listed:
        return {x["t"]: x[value] for x in listed}
    return {h: "0" if value == "rate" else trade["fill_price"] for h in th.settlements(trade["fill_hour_t"],
                                                                                        trade["exit_hour_t"])}


def _trade(case):
    inp = case["inputs"]
    tr = inp["trade"]
    ev = th.evaluate(dict(tr, s=SIDE_S[tr["side"]]), fee_rate=inp["fee_rate_per_side"],
                     funding=_hours_of(tr, inp["funding"], "rate"),
                     prices=_hours_of(tr, inp["hour_open_prices"], "open"))
    return {"gross_r": ev["gross_r"], "fees_r": ev["fees_r"], "funding_r": ev["funding_r"],
            "r_net": ev["net_r"] if ev["status"] == "evaluated" else "non évaluable",
            "counted_apart": ev["status"] != "evaluated"}


SYSTEM = "rdt-swing"                               # any registered system: the lines' identity is data here
BY = ("universe", "mode", "side")
#: THE TRADES' CLUSTER FOR THE ONE INTERVAL, named by the caller: the oracle's « window », the market window a trade was
#: born in
CLUSTER = "window"
#: KEYS OF THE ORACLE'S `expected` THAT ARE NOT CARRIED, and why — the case itself is never edited: the mean weighted by
#: RDT Swing's size factor (the playbook drops the size modulated by the market: CADRAGE.md §6.3, §8 « Retiré »)
NOT_CARRIED = {"mean_r_net_factor_weighted": "RDT Swing's size factor, retired (81 CADRAGE §8)"}


def _lines_of(given: dict) -> list:
    """Registry lines for the trades and unfilled signals of an aggregate case: a signal, its fill, its exit and its
    end for each trade (the end at its exit); a signal and its unfilled end for each unfilled one."""
    line, out = given["line"], []
    for i, x in enumerate(given["trades_in_exit_order"] + given["unfilled"]):
        end_ms = x.get("exit_ms") or x["idea_end_ms"]
        t0 = end_ms - DAY + i
        sig = {"system_id": SYSTEM, "version": 1, "kind": "signal", "event": "signal", "close_ms": t0,
               "setup_id": "compression", **line, "coin": x["id"], "signal_ms": t0, "window": x["window"]}
        out.append(sig)
        if "r_net" in x:
            out.append(dict(sig, kind="step", event="filled", close_ms=t0 + H4))
            out.append(dict(sig, kind="step", event="exited", close_ms=end_ms))
            out.append(dict(sig, kind="end", event="end", close_ms=end_ms, exit_hour_t=end_ms, exit_kind="stop",
                            net_r=x["r_net"], witness=th.NA if line["mode"] == "absolute-trend" else None))
        else:
            out.append(dict(sig, kind="unfilled", event="unfilled", close_ms=end_ms))
    return out


def _measures(row: dict) -> dict:
    iv = row["interval"]
    return dict(row, interval_95="trop peu de fenêtres" if iv["status"] == th.TOO_FEW_WINDOWS else iv)


def _rows(lines, t):
    return th.aggregate(lines, t, system_id=SYSTEM, version=1, by=BY, cluster=CLUSTER, level=LEVEL)


def _evaluation(case):
    inp, t = case["inputs"], case["instant_ms"]
    if "lines" in inp:
        return {"rows": [_measures(x) for x in _rows([x for g in inp["lines"] for x in _lines_of(g)], t)],
                "total_row": None}
    if "trades_in_exit_order" in inp:
        return _measures(_rows(_lines_of(inp), t)[0])
    tr = inp["trade"]
    if tr.get("status") == "non rempli":
        row = _rows(_lines_of({"line": {"universe": "Crypto", "mode": case["mode"], "side": tr["side"]},
                               "trades_in_exit_order": [], "unfilled": [{"id": "U", "window": "W",
                                                                         "idea_end_ms": t}]}), t)[0]
        return {"r_net": row["mean_r_net"], "counts_in": "non-remplissage" if row["unfilled"] == 1 else None}
    if "reference" in inp:
        return _witness(case)
    if "fee_rate_per_side" not in inp:
        #: no twin in absolute trend (08, « Témoin »): the trade's end carries « not applicable », and the module's
        #: measures say the line has no witness — never a 0 %
        row = _rows(_lines_of({"line": {"universe": "Commodities", "mode": tr["mode"], "side": tr["side"]},
                               "trades_in_exit_order": [{"id": tr["name"], "r_net": "0", "window": "W",
                                                         "exit_ms": t}], "unfilled": []}), t)[0]
        return {"witness": {th.NA: "sans objet"}.get(row["witness"], row["witness"])}
    return _trade(case)


def _pct(x):
    return None if x is None else str(D(x) * 100)


def _witness(case):
    inp = case["inputs"]
    tr, ref = inp["trade"], inp["reference"]
    #: the return on the capital engaged does not depend on 1 R: any E, P give it (here 1 R = 1)
    trade = dict(tr, s=SIDE_S[tr["side"]], E=tr["fill_price"], P=str(D(tr["fill_price"]) - SIDE_S[tr["side"]]))
    ev = th.evaluate(trade, fee_rate=tr["fee_rate_per_side"], funding=_hours_of(tr, tr["funding"], "rate"),
                     prices=_hours_of(tr, [], "open"))
    tw = th.witness(trade, hourly=_expand(ref["h1"]), funding=_hours_of(tr, ref["funding"], "rate"),
                    fee_rate=ref["fee_rate_per_side"], slip=ref["slippage_rate"])
    return {"trade_return_pct": _pct(ev["return"]),
            "witness": {"entry_price": tw["entry_price"], "exit_price": tw["exit_price"],
                        "return_pct": _pct(tw["return"])}}


STEPS = {"fill": _fill, "policy": _policy, "evaluation": _evaluation}


def _cases():
    out = []
    for step in STEPS:
        doc = json.loads((FIXTURES / f"{step}.json").read_text(encoding="utf-8"))
        out += [pytest.param(step, c, id=c["id"]) for c in doc["cases"]]
    return out


@pytest.mark.parametrize("step,case", _cases())
def test_the_oracle_hand_case(step, case):
    assert "pending" not in json.dumps(case["expected"])
    expected = {k: v for k, v in case["expected"].items() if k not in NOT_CARRIED}
    assert _same(expected, STEPS[step](case)) == []


def test_the_cases_carried_are_the_ones_that_judge_no_rule_of_a_system():
    counts = {s: len(json.loads((FIXTURES / f"{s}.json").read_text())["cases"]) for s in STEPS}
    assert counts == {"fill": 9, "policy": 10, "evaluation": 14}
    for s in STEPS:
        for c in json.loads((FIXTURES / f"{s}.json").read_text())["cases"]:
            assert not {"plan_at_previous_close", "candidates", "portfolio", "universes"} & set(c["inputs"]), c["id"]


# -- no rule, no order module ---------------------------------------------------------------------------------------

FORBIDDEN = ("openinterests.orders", "openinterests.account", "openinterests.execution", "openinterests.app",
             "openinterests.ideas.rdt_swing", "openinterests.ideas.system_rules")


def test_the_module_loads_no_rule_order_account_or_execution_module():
    code = "import sys, openinterests.ideas.theoretical; print('\\n'.join(sorted(sys.modules)))"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(p for p in sys.path if p)}
    loaded = set(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                                check=True).stdout.split())
    assert {"openinterests.market.fees_formula", "openinterests.simulation.exp1.engine"} <= loaded
    assert sorted(m for m in loaded if m.startswith(FORBIDDEN) or "journal" in m or "portfolio" in m) == []


def test_the_module_reads_no_clock_and_no_file():
    names = set()
    for node in ast.walk(ast.parse(MODULE.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            names.add((node.module or "").split(".")[0])
        elif isinstance(node, ast.Call) and getattr(node.func, "id", None) == "open":
            names.add("open()")
    assert names & {"time", "datetime", "os", "pathlib", "io", "random", "open()", "json"} == set()


def test_the_fee_formula_is_one_the_orders_reuse_never_a_copy():
    fees = ast.parse((MODULE.parents[1] / "orders" / "fees.py").read_text())
    imported = {f"{n.module}.{a.name}" for n in ast.walk(fees) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert "openinterests.market.fees_formula.deployed_taker" in imported
    formula = ast.parse((MODULE.parents[1] / "market" / "fees_formula.py").read_text())
    assert not [n for n in ast.walk(formula) if isinstance(n, (ast.Import, ast.ImportFrom))
                and "orders" in ast.dump(n)]


def test_a_result_resting_on_an_hour_not_observed_is_counted_apart_never_measured():
    """O69 (Vincent, 2026-11-30, night): « Ne présente jamais comme certain un résultat qui dépend d'une période non
    observable. » A trade whose end, or a non-fill, carries `unobserved_hours` is « uncertain »: outside the trades,
    the means and the non-fills."""
    lines = _lines_of({"line": {"universe": "Crypto", "mode": "relative-strength", "side": "long"},
                       "trades_in_exit_order": [{"id": "T1", "r_net": "2.0", "window": "W-A", "exit_ms": 10 * DAY},
                                                {"id": "T2", "r_net": "-1.0", "window": "W-B", "exit_ms": 11 * DAY}],
                       "unfilled": [{"id": "U", "window": "W-A", "idea_end_ms": 12 * DAY}]})
    marked = [dict(x, unobserved_hours=[5 * DAY]) if x["coin"] in ("T2", "U") and x["kind"] in ("end", "unfilled")
              else x for x in lines]
    row = th.aggregate(marked, 20 * DAY, system_id=SYSTEM, version=1, by=BY, cluster=CLUSTER, level=LEVEL)[0]
    assert (row["trades"], row["mean_r_net"], row["unfilled"], row["uncertain"]) == (1, "2.0", 0, 2)
    plain = th.aggregate(lines, 20 * DAY, system_id=SYSTEM, version=1, by=BY, cluster=CLUSTER, level=LEVEL)[0]
    assert (plain["trades"], plain["unfilled"], plain["uncertain"]) == (2, 1, 0)


def test_an_executed_line_never_enters_the_measures():
    executed = {"coin": "SOL", "kind": "fill", "px": "100", "sz": "1", "closedPnl": "3"}
    with pytest.raises(ValueError, match="executed result never shares"):
        th.aggregate([executed], 1, system_id=SYSTEM, version=1, by=BY, cluster=CLUSTER, level=LEVEL)
    with pytest.raises(ValueError):
        th.aggregate([{"system_id": "another", "kind": "end", "close_ms": 1}], 2, system_id=SYSTEM, version=1,
                     by=BY, cluster=CLUSTER, level=LEVEL)
    assert th.aggregate([{"system_id": SYSTEM, "version": 2, "kind": "end", "close_ms": 1}], 2, system_id=SYSTEM,
                        version=1, by=BY, cluster=CLUSTER, level=LEVEL) == []


# -- costs ----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("coin, fees, rank, fee, entry", [
    ("BTC", None, 1, "0.00045", "0.0004"),                                          # first DEX, top-5 liquidity
    ("SOL", None, 10, "0.00045", "0.0006"),
    ("HYPE", None, 40, "0.00045", "0.001"),
    ("xyz:TSLA", {"deployer_fee_scale": "1.0", "growth_mode": True}, 30, "0.00009", "0.001"),
    ("xyz:GOLD", {"deployer_fee_scale": "0.5", "growth_mode": False}, 12, "0.000675", "0.0006"),
])
def test_the_costs_are_the_products_fee_formula_and_pessimistic_slippage(coin, fees, rank, fee, entry):
    got = th.market_costs(coin, base_taker="0.00045", fees=fees, liquidity_rank=rank)
    assert (D(got["fee_rate"]), D(got["entry_slip"]), D(got["stop_slip"])) == (D(fee), D(entry), D("0.001"))
    from openinterests.orders import fees as order_fees
    if fees:
        assert D(order_fees.reference_fee(coin, fees)["taker_rate"]) == D(fee)


def test_a_market_without_its_cost_data_is_not_evaluable():
    assert "no liquidity rank" in th.market_costs("BTC", base_taker="0.00045")["reason"]
    deployed = th.market_costs("xyz:TSLA", base_taker="0.00045", fees={"growth_mode": True}, liquidity_rank=1)
    assert deployed["fee_rate"] is None and "deployer fee scale not published" in deployed["reason"]
    f = th.fill(s=1, E="102", published_ms=H, idea_end_ms=DAY, entry_slip=None, hourly=[], instant_ms=DAY)
    assert f["status"] == th.NOT_EVALUABLE


def test_an_entry_hour_opening_beyond_the_stop_exits_at_its_open_even_after_a_limit_fill():
    hourly = [{"t": H, "o": D("103"), "h": D("103.5"), "l": D("102.5"), "c": D("103"), "v": D(1)},
              {"t": 2 * H, "o": D("96"), "h": D("96.5"), "l": D("95"), "c": D("96"), "v": D(1)}]
    f = th.fill(s=1, E="102", published_ms=H, idea_end_ms=DAY, entry_slip="0.0004", hourly=hourly, instant_ms=H4)
    assert (f["status"], f["price"], f["hour_t"]) == (th.FILLED, "102", 2 * H)
    g = th.manage(s=1, P="97", C="112", filled=f, stop_slip="0.001", hourly=hourly, instant_ms=H4)
    assert (g["kind"], D(g["price"]), g["gap"]) == (th.STOP, D(96) * D("0.999"), True)


def test_student_t_quantiles_are_the_tables():
    from openinterests.ideas import measures
    assert [measures.student_t_quantile("0.975", df) for df in (1, 2, 30)] == [
        D("12.706204736"), D("4.302652730"), D("2.042272456")]


# -- the measures, re-read from the registry ------------------------------------------------------------------------

def test_every_figure_is_reread_from_the_registry_and_a_replay_writes_nothing(tmp_path):
    sha = system_rules.PINNED[SYSTEM][1]
    lines = [dict(x, sha256=sha, id=f"{SYSTEM}/v1/{x['coin']}/{x['signal_ms']}/{x['event']}")
             for x in _lines_of({"line": {"universe": "Crypto", "mode": "relative-strength", "side": "long"},
                                 "trades_in_exit_order": [
                                     {"id": "T1", "r_net": "2.0", "window": "W-A", "exit_ms": 10 * DAY},
                                     {"id": "T2", "r_net": "-1.0", "window": "W-B", "exit_ms": 11 * DAY}],
                                 "unfilled": []})]
    assert registry.append(tmp_path, lines) == len(lines)
    assert registry.append(tmp_path, lines) == 0                     # the same lines again: written once
    on_disk = [json.loads(x) for x in registry.path(tmp_path, SYSTEM).read_text().splitlines()]
    assert _rows(on_disk, 12 * DAY) == _rows(lines, 12 * DAY)
    row = _rows(on_disk, 12 * DAY)[0]
    assert (row["trades"], row["mean_r_net"], row["windows"], row["interval"]["status"]) == (2, "0.5", 2, "computed")


def _trade_lines(*, net_rs: list, cluster="W-A") -> list:
    """One trade's registry lines: its signal, fill and exit, then one `end` per result given — `None` a result not
    evaluable yet (its own event, `end_not_evaluable`, its own id), a value the evaluated `end`."""
    sig = {"system_id": SYSTEM, "version": 1, "kind": "signal", "event": "signal", "close_ms": DAY,
           "setup_id": "compression", "universe": "Crypto", "mode": "relative-strength", "side": "long",
           "coin": "SOL", "signal_ms": DAY, "window": cluster}
    out = [sig, dict(sig, kind="step", event="filled", close_ms=DAY + H4),
           dict(sig, kind="step", event="exited", close_ms=2 * DAY)]
    for v in net_rs:
        out.append(dict(sig, kind="end", event=th.END if v is not None else th.END_NOT_EVALUABLE, close_ms=2 * DAY,
                        exit_hour_t=2 * DAY, exit_kind="stop", net_r=v, witness=None))
    return out


def test_an_end_not_evaluable_is_superseded_by_its_evaluated_end_whatever_their_order(tmp_path):
    # M9-8: « non évaluable jusqu'à ce que la donnée existe » — then evaluated, counted once
    first, later = _trade_lines(net_rs=[None]), _trade_lines(net_rs=[None, "1.5"])
    assert [(r["trades"], r["not_evaluable"]) for r in _rows(first, 3 * DAY)] == [(0, 1)]
    for lines in (later, later[:3] + later[:2:-1]):                 # the pending end first, or last
        row = _rows(lines, 3 * DAY)[0]
        assert (row["trades"], row["not_evaluable"], row["mean_r_net"]) == (1, 0, "1.5")
    sha = system_rules.PINNED[SYSTEM][1]
    ided = [dict(x, sha256=sha, id=f"{SYSTEM}/v1/SOL/{DAY}/{x['event']}") for x in later]
    assert registry.append(tmp_path, ided[:4]) == 4                    # the close that could not evaluate it
    assert registry.append(tmp_path, ided) == 1                        # the close at which the data exists
    assert registry.append(tmp_path, ided) == 0                        # a replay writes nothing
    row = _rows(registry.read(tmp_path, SYSTEM), 3 * DAY)[0]
    assert (row["trades"], row["not_evaluable"], row["mean_r_net"]) == (1, 0, "1.5")


def test_the_interval_clusters_by_the_key_the_caller_names_never_one_silent_cluster():
    lines = _trade_lines(net_rs=["1"], cluster="W-A") + [
        dict(x, coin="ETH", window="W-B") for x in _trade_lines(net_rs=["-1"], cluster="W-B")]
    row = th.aggregate(lines, 3 * DAY, system_id=SYSTEM, version=1, by=BY, cluster="window", level=LEVEL)[0]
    assert (row["windows"], row["interval"]["status"]) == (2, "computed")
    assert "mean_r_net_factor_weighted" not in row                     # no size factor: CADRAGE §8, « Retiré »
    without = [{k: v for k, v in x.items() if k != "window"} for x in lines]
    row = th.aggregate(without, 3 * DAY, system_id=SYSTEM, version=1, by=BY, cluster="window", level=LEVEL)[0]
    assert (row["windows"], row["interval"]["status"]) == (None, th.NOT_EVALUABLE)
    assert row["mean_r_net"] == "0" and row["trades"] == 2
    with pytest.raises(TypeError):                                    # the cluster is the caller's, never a default
        th.aggregate(lines, 3 * DAY, system_id=SYSTEM, version=1, by=BY, level=LEVEL)


def test_a_writer_killed_mid_save_leaves_no_temporary_file_behind(tmp_path):
    from openinterests.market import kept_candles as kc
    rows = [{"t": 0, "o": D(1), "h": D(1), "l": D(1), "c": D(1), "v": D(1)}]
    target = kc._path(tmp_path, "BTC", "1h")
    target.parent.mkdir(parents=True)
    for role in ("markets", "system"):
        stale = target.with_name(f".{target.name}.{role}.tmp")
        stale.write_bytes(b"half a write")                            # what a killed writer of this role left
        kc._save(tmp_path, "BTC", "1h", rows, 1, writer=role)
        assert not stale.exists()
    assert sorted(p.name for p in target.parent.iterdir()) == [target.name]
    assert kc._load(tmp_path, "BTC", "1h")["rows"][0]["c"] == D(1)
