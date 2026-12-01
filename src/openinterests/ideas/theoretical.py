"""THEORETICAL RESULTS AND COSTS, INDEPENDENT OF ANY SYSTEM (framing `openinterests-reviews/81-trading-intelligence/
CADRAGE.md` §8: « Réutilisé en l'adaptant : … le remplissage théorique et le portefeuille, le suivi, l'évaluation »).

What a published idea would have done, had its ticket been placed as written — never what a user did. Given a plan's
entry bound `E`, stop `P` and Target `C`, its side `s` (+1 long, −1 short), its idea's publication and end, and the
market's closed 1h candles, funding rates and costs:

- `market_costs`: the market's taker fee per side (Hyperliquid's formula, `market/fees_formula.py`) and the product's
  pessimistic slippage model (`simulation/exp1/engine.py`), at entry and at the stop;
- `fill`: the theoretical fill, from the first hour opening at the idea's publication or after, never before;
- `manage`: the ticket's policy — the stop and the Target on the whole size, the first touched ends it;
- `evaluate`: the result in R (`1 R = |E − P|`), net of each execution's fee, of every hourly funding settlement and of
  the slippage already in the prices;
- `witness`: the twin trade on a reference market, as a net return on the capital engaged;
- `aggregate`: the measures of a set of trade lines, per group, never added together, with one interval.

Every number is an argument: this module holds no system's rule, reads no rules file, no clock, no file, no network,
and imports no order, account, execution, journal or portfolio module. Lines are the registry's theoretical lines
(`ideas/registry.py`); `system_id`, `version` and `setup_id` are their data, nothing more.

Carried unchanged in substance from lot C4 of RDT Swing (tag `rdt-swing-2026-11-30`), with the readings decided there
that concern no rule of RDT (`77-trade-like-a-machine/v2/03-specifications-des-moteurs.md` rev. 5, « Précisions de
lecture » M8-1 to M8-3, M9-1 to M9-9), each cited where it applies.
"""
from __future__ import annotations

from decimal import Decimal

from ..market import fees_formula
from ..simulation.exp1.engine import MODELS, slip_for_rank
from . import measures

D = Decimal
HOUR = 3_600_000
LONG, SHORT = 1, -1
FILLED, UNFILLED, PENDING, OPEN, ENDED = "filled", "unfilled", "pending", "open", "ended"
NOT_EVALUABLE, NA = "not_evaluable", "not_applicable"
STOP, TARGET, FORCED_END = "stop", "target", "forced_end"
TOO_FEW_WINDOWS = "too_few_windows"
#: A TRADE'S RESULT, TWO EVENTS, TWO IDS (M9-8: « non évaluable jusqu'à ce que la donnée existe »): an `end` without its
#: result, written while a rate or a price is missing, and the evaluated `end` once they exist — the second supersedes
#: the first in the measures, whatever their order; each is written once under its own id (`ideas/registry.py`)
END, END_NOT_EVALUABLE = "end", "end_not_evaluable"
#: the registry's kinds a trade's lines take; the others (market, selection, plan, cancel) are not measured here
TRADE_KINDS = ("signal", "unfilled", "step", "end")
REGISTRY_KINDS = ("market", "selection", "plan", "cancel") + TRADE_KINDS


def _s(x) -> "str | None":
    return None if x is None else str(x)


def _beyond(x, level, s: int) -> bool:
    """`x` strictly beyond `level` in the direction `s`."""
    return x > level if s == LONG else x < level


# -- costs ----------------------------------------------------------------------------------------------------------

def _model(x: float) -> D:
    """A rate of the product's slippage model, written in basis points and computed in binary floats (3 × 1e-4 × 2 is
    0.0006000000000000001): read back at twelve significant digits, its decimal value."""
    return D(f"{x:.12g}")


def market_costs(coin: str, *, base_taker, fees: "dict | None" = None, liquidity_rank: "int | None" = None) -> dict:
    """The costs of one market: the taker fee per side — `base_taker` on the first DEX; on a deployed market (`dex:`
    prefix) Hyperliquid's formula on its public `deployer_fee_scale` and `growth_mode`, never confirmed (the
    aligned-quote factor is not published) — and the product's pessimistic slippage: at entry by the market's
    liquidity rank (`slip_for_rank`), at the stop the model's stop slippage. A datum missing makes the costs « not
    evaluable », with the reason: nothing is guessed."""
    out = {"fee_rate": None, "fee_basis": None, "entry_slip": None, "stop_slip": None, "slippage_basis": None,
           "reason": None}
    if ":" not in coin:
        fee, basis = D(str(base_taker)), "first DEX taker"
    else:
        scale = (fees or {}).get("deployer_fee_scale")
        if scale is None:
            out["reason"] = f"{coin}: deployer fee scale not published"
            return out
        growth = bool((fees or {}).get("growth_mode"))
        fee = fees_formula.deployed_taker(base_taker, scale, growth)
        basis = f"deployed market: scale {scale}" + (", growth mode" if growth else "") + " (not confirmed)"
    if liquidity_rank is None:
        out["reason"] = f"{coin}: no liquidity rank"
        return out
    out.update(fee_rate=_s(fee), fee_basis=basis,
               entry_slip=_s(_model(slip_for_rank(int(liquidity_rank), pessimistic=True))),
               stop_slip=_s(_model(MODELS["pessimistic"]["stop_slip"])),
               slippage_basis=f"product pessimistic model, liquidity rank {int(liquidity_rank)}")
    return out


# -- the theoretical execution, the ticket's policy -----------------------------------------------------------------

def fill(*, s: int, E, published_ms: int, idea_end_ms: int, entry_slip, hourly: list, instant_ms: int,
         unit_ms: int = HOUR, near=None) -> dict:
    """The theoretical fill of a limit order at `E`, on the candles of `unit_ms` closed at `instant_ms`, from the first
    opening at the idea's publication or after (never before), while the idea lives (`idea_end_ms`, excluded). The
    first retained candle opening on the right side of `E`, slippage included: filled at its open plus slippage (minus,
    for a short); else the limit waits: filled at `E` in the first candle whose low (high, for a short) reaches it —
    never beyond `E`. Not filled before the idea ends: « unfilled ». An absent candle is skipped, the next present one
    is judged (M8-3).

    `near`, the entry zone's other edge (the Break / Bounce plan's event close; `openinterests-reviews/
    81-trading-intelligence/DECISIONS-2026-11-30.md`, « Vivante n'est pas exécutable »; O59): the ticket is sent only
    while the price is in the zone from `near` to `E`. The first candle fills at its open only when that open lies in
    the zone; otherwise the first candle whose range reaches the zone fills at the worst price it traded there — `E`,
    or short of `E` its own high (low, for a short) —, never a price beyond `near` on the stop's side. None: no near
    edge, as before."""
    out = {"status": PENDING, "price": None, "hour_t": None, "how": None, "idea_end_ms": idea_end_ms}
    if entry_slip is None:
        out["status"] = NOT_EVALUABLE
        return out
    E, slip = D(str(E)), D(str(entry_slip))
    N = None if near is None else D(str(near))
    first = -(-published_ms // unit_ms) * unit_ms
    ks = sorted((k for k in hourly if first <= k["t"] < idea_end_ms and k["t"] + unit_ms <= instant_ms),
                key=lambda k: k["t"])
    if ks and not _beyond(ks[0]["o"] * (1 + s * slip), E, s) and (N is None or not _beyond(N, ks[0]["o"], s)):
        out.update(status=FILLED, price=_s(ks[0]["o"] * (1 + s * slip)), hour_t=ks[0]["t"], how="open")
        return out
    for k in ks:
        reaches_e = (k["l"] <= E) if s == LONG else (k["h"] >= E)
        reaches_n = N is None or ((k["h"] >= N) if s == LONG else (k["l"] <= N))
        if reaches_e and reaches_n:
            #: the worst price the candle traded in the zone: `E`, or short of it the candle's extreme toward it
            worst = E if N is None else (min(E, k["h"]) if s == LONG else max(E, k["l"]))
            out.update(status=FILLED, price=_s(worst), hour_t=k["t"], how="limit")
            return out
    if instant_ms >= idea_end_ms:
        out["status"] = UNFILLED
    return out


def manage(*, s: int, P, C, filled: dict, stop_slip, hourly: list, instant_ms: int, unit_ms: int = HOUR) -> dict:
    """The ticket's policy: a stop at `P` and a Target at `C` on the whole size, the first touched ends it; no partial
    exit, no stop moved, no maximum duration. In each closed candle from the entry's: a candle opening beyond the stop
    exits at its open, slippage included, the entry candle included — never the favourable exit at `P` (M9-9); a
    candle touching `P` exits at `P` minus the stop slippage (plus, for a short); the Target counts from the candle
    after the entry (M8-2) and exits at `C`, without slippage — a limit (M8-1); one candle touching both: the stop
    first. An absent candle exits nothing; the next present one is judged (M8-3)."""
    P, C, slip = D(str(P)), D(str(C)), D(str(stop_slip))
    out = {"status": OPEN, "kind": None, "price": None, "hour_t": None, "gap": False}
    for k in sorted((k for k in hourly if k["t"] >= filled["hour_t"] and k["t"] + unit_ms <= instant_ms),
                    key=lambda k: k["t"]):
        entry = k["t"] == filled["hour_t"]
        if _beyond(P, k["o"], s):
            out.update(status=ENDED, kind=STOP, price=_s(k["o"] * (1 - s * slip)), hour_t=k["t"], gap=True)
            return out
        if (k["l"] <= P) if s == LONG else (k["h"] >= P):
            out.update(status=ENDED, kind=STOP, price=_s(P * (1 - s * slip)), hour_t=k["t"])
            return out
        if not entry and ((k["h"] >= C) if s == LONG else (k["l"] <= C)):
            out.update(status=ENDED, kind=TARGET, price=_s(C), hour_t=k["t"])
            return out
    return out


# -- the result -----------------------------------------------------------------------------------------------------

def settlements(fill_hour: int, exit_hour: int) -> list:
    """The hourly funding settlements strictly after the fill and up to the exit included (M9-2)."""
    return list(range(fill_hour + HOUR, exit_hour + HOUR, HOUR))


def evaluate(trade: dict, *, fee_rate, funding: dict, prices: dict) -> dict:
    """A theoretical trade's result in R (`1 R = |E − P|`), the whole size out at one price (the ticket's Target sells
    everything): gross `(exit − fill) × s ÷ R`; the fee of each execution at its own price (M9-1); the funding of each
    hourly settlement strictly after the fill and up to the exit included, at that hour's rate, on the position's
    value at the hour's open (`prices`), paid by a long on a positive rate, received by a short (M9-2) — `funding_r`
    is what it adds to the result. A rate or a price missing: the net result is « not evaluable », counted apart,
    never estimated (M9-8). Also `return`, the net result over the capital engaged (the fill's notional)."""
    s = trade["s"]
    fill_px, exit_px = D(str(trade["fill_price"])), D(str(trade["exit_price"]))
    R = abs(D(str(trade["E"])) - D(str(trade["P"])))
    gross = (exit_px - fill_px) * s / R
    fees = D(str(fee_rate)) * (fill_px + exit_px) / R
    out = {"gross_r": _s(gross), "fees_r": _s(fees), "funding_r": None, "net_r": None, "return": None,
           "status": NOT_EVALUABLE, "reason": None}
    hours = settlements(trade["fill_hour_t"], trade["exit_hour_t"])
    missing = [h for h in hours if funding.get(h) is None or prices.get(h) is None]
    if missing:
        out["reason"] = f"funding rate or hour price missing at {missing}"
        return out
    paid = sum((D(str(funding[h])) * D(str(prices[h])) for h in hours), D(0))
    funding_r = -s * paid / R
    net = gross - fees + funding_r
    out.update({"funding_r": _s(funding_r), "net_r": _s(net), "return": _s(net * R / fill_px), "status": "evaluated"})
    return out


def witness(trade: dict, *, hourly: list, funding: dict, fee_rate, slip) -> dict:
    """The twin trade on a reference market (`08-plan-de-validation.md`, « Témoin de marché »): same side, same capital
    engaged, entering at the open of the hour the trade was filled in and leaving at the close of the hour it exited in
    (M9-7), paying its own instrument's slippage at both, its fees and its funding (M9-6) — read as the net return on
    the capital engaged. Whether a trade has a twin is the caller's: without one it is « not applicable », never 0 %."""
    s = trade["s"]
    at = {k["t"]: k for k in hourly}
    k_in, k_out = at.get(trade["fill_hour_t"]), at.get(trade["exit_hour_t"])
    out = {"status": NOT_EVALUABLE, "entry_price": None, "exit_price": None, "return": None, "reason": None}
    if k_in is None or k_out is None or fee_rate is None or slip is None:
        out["reason"] = "a reference hour, its fee or its slippage is missing"
        return out
    slip = D(str(slip))
    x0, x1 = k_in["o"] * (1 + s * slip), k_out["c"] * (1 - s * slip)
    out.update(entry_price=_s(x0), exit_price=_s(x1))
    hours = settlements(trade["fill_hour_t"], trade["exit_hour_t"])
    if any(funding.get(h) is None or h not in at for h in hours):
        out["reason"] = "a reference funding rate or hour is missing"
        return out
    paid = sum((D(str(funding[h])) * at[h]["o"] for h in hours), D(0))
    out.update({"status": "evaluated",
                "return": _s((s * (x1 - x0) - D(str(fee_rate)) * (x0 + x1) - s * paid) / x0)})
    return out


# -- the measures, read from the lines only -------------------------------------------------------------------------

def _trade_key(line: dict) -> str:
    return f"{line['coin']}/{line.get('setup_id')}/{line['signal_ms']}"


def aggregate(lines: list, instant_ms: int, *, system_id: str, version: int, by: tuple, cluster: str,
              level) -> list:
    """The measures of one system version's theoretical trades, read from its registry lines only, as of `instant_ms`,
    per group of the line fields `by` (a universe, a side, a configuration…): rows never added together, no total.
    A line that is not a theoretical registry line of `system_id` is refused — an executed result never shares their
    table; another version's lines are skipped (each version its own measures).

    Per row: `signals`, `unfilled`, `unfilled_rate` over the signals whose fate is known (filled or unfilled),
    `trades` (ended and evaluated, each once), `not_evaluable` (ended, no evaluated result yet: counted apart, M9-8 —
    an evaluated `end` supersedes an `end` not evaluable), `uncertain` (a result or a non-fill resting on an hour not
    observed, `unobserved_hours`: in no other count, O69), `forced_ends`, `win_rate` (R net > 0), `mean_r_net`,
    `profit_factor` (none without a loss; an R net of 0 counts on neither side, M9-3), `worst_streak` (most consecutive
    losses, R net < 0, in exit order: M9-4), `windows` and `window_means` — the trades' clusters, by the line field the
    caller names (`cluster`) —, the one `interval` (M9-5), and the `witness` — « not applicable » when no trade of the
    row has a twin. A trade without its cluster makes the interval « not evaluable », never one silent cluster."""
    for x in lines:
        if x.get("system_id") != system_id or x.get("kind") not in REGISTRY_KINDS:
            raise ValueError("only this system's theoretical registry lines are measured: an executed result never "
                             "shares their table")
    groups = {}
    for x in lines:
        if x.get("version") == version and x["close_ms"] <= instant_ms and x["kind"] in TRADE_KINDS:
            groups.setdefault(tuple(x.get(k) for k in by), []).append(x)
    return [dict(zip(by, k), **_row(v, D(str(level)), cluster))
            for k, v in sorted(groups.items(), key=lambda kv: str(kv[0]))]


def _row(lines: list, level: D, cluster: str) -> dict:
    signals = [x for x in lines if x["kind"] == "signal"]
    #: A RESULT RESTING ON AN HOUR NOT OBSERVED (O69, Vincent 2026-11-30: « Ne présente jamais comme certain un résultat
    #: qui dépend d'une période non observable »): a trade whose end or non-fill carries `unobserved_hours` is counted
    #: apart, « uncertain », in no measure
    uncertain = {_trade_key(x) for x in lines if x["kind"] in ("end", "unfilled") and x.get("unobserved_hours")}
    unfilled = {_trade_key(x) for x in lines if x["kind"] == "unfilled"} - uncertain
    filled = {_trade_key(x) for x in lines if x["kind"] == "step" and x.get("event") == "filled"} - uncertain
    exited = {_trade_key(x) for x in lines if x["kind"] == "step" and x.get("event") == "exited"} - uncertain
    evaluated = {}
    for x in lines:                                   # one result a trade: its evaluated end, whatever the order
        if x["kind"] == "end" and x.get("net_r") is not None and _trade_key(x) not in uncertain:
            evaluated.setdefault(_trade_key(x), x)
    ends = sorted(evaluated.values(), key=lambda x: (x["exit_hour_t"], x["coin"]))
    pending = {_trade_key(x) for x in lines if x["kind"] == "end"} - set(evaluated) - uncertain
    known = len(unfilled) + len(filled)
    rn = [D(x["net_r"]) for x in ends]
    n = len(rn)
    wins, losses = [v for v in rn if v > 0], [v for v in rn if v < 0]
    streak = worst = 0
    for v in rn:
        streak = streak + 1 if v < 0 else 0
        worst = max(worst, streak)
    windows, unclustered = {}, False
    for x, v in zip(ends, rn):
        if x.get(cluster) is None:
            unclustered = True
        else:
            windows.setdefault(x[cluster], []).append(v)
    mean = sum(rn, D(0)) / n if n else None
    twins = [(D(x["return"]), D(x["witness"]["return"])) for x in ends
             if isinstance(x.get("witness"), dict) and x["witness"].get("status") == "evaluated"]
    has_twin = any(isinstance(x.get("witness"), dict) for x in ends)
    return {"signals": len(signals), "unfilled": len(unfilled),
            "unfilled_rate": _s(D(len(unfilled)) / known) if known else None,
            "trades": n, "uncertain": len(uncertain), "not_evaluable": len((exited - set(evaluated)) | pending),
            "forced_ends": sum(1 for x in ends if x.get("exit_kind") == FORCED_END),
            "win_rate": _s(D(len(wins)) / n) if n else None, "mean_r_net": _s(mean),
            "profit_factor": _s(sum(wins, D(0)) / -sum(losses, D(0))) if losses else None,
            "worst_streak": worst, "windows": None if unclustered else len(windows),
            "window_means": {str(k): _s(sum(v, D(0)) / len(v)) for k, v in sorted(windows.items(), key=str)},
            "interval": {"status": NOT_EVALUABLE, "level": _s(level), "windows": None, "trades": n,
                         "reason": f"a trade without its {cluster}"} if unclustered
            else interval(windows, mean, n, level),
            "witness": NA if ends and not has_twin else {
                "trades": len(twins),
                "mean_trade_return": _s(sum((a for a, _b in twins), D(0)) / len(twins)) if twins else None,
                "mean_witness_return": _s(sum((b for _a, b in twins), D(0)) / len(twins)) if twins else None}}


def interval(windows: dict, mean, n: int, level) -> dict:
    """The one interval on the displayed mean `m = Σ n_v·m_v ÷ Σ n_v` (`m_v` the mean of the `n_v` trades born in
    window `v`, `W` windows): the standard error `√(W ÷ (W − 1)) · √(Σ n_v²·(m_v − m)²) ÷ Σ n_v` and Student's quantile
    at `W − 1` degrees, at `level` (M9-5); fewer than two windows: no interval."""
    level = D(str(level))
    w = len(windows)
    if w < 2:
        return {"status": TOO_FEW_WINDOWS, "level": _s(level), "windows": w, "trades": n}
    spread = sum((D(len(v)) ** 2 * (sum(v, D(0)) / len(v) - mean) ** 2 for v in windows.values()), D(0))
    se = (D(w) / (w - 1)).sqrt() * spread.sqrt() / n
    t = measures.student_t_quantile(1 - (1 - level) / 2, w - 1)
    return {"status": "computed", "level": _s(level), "windows": w, "trades": n, "se": _s(se), "t": _s(t),
            "low": _s(mean - t * se), "high": _s(mean + t * se)}
