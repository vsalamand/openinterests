"""THE PREVIEW (mandate §1.4, §5.1): up to ten instruments judged at the last closes, every
criterion with its value, its data instant, its state and its reason; for a selected
instrument, the plan the template would compute under the draft's risk rules, with the
dated preview capital; and the same instant under the base version. A preview explains
one instant; it measures nothing, issues nothing and sends nothing.

The reads are Hyperliquid's public ones (one capture of the asset contexts, each
instrument's Daily and 4h candles, the comparators'), every request spending from the
pacer it is given — on the VPS, the shared one; the open interest of 72 h and 24 h before
comes from the 5-minute captures under the root.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.momentum_breakout import capture, indicators, pivot4h

from . import evaluate as ev
from . import template, words

D = Decimal
MAX_INSTRUMENTS = 10
DAY, H4 = ev.DAY, ev.H4
#: Daily candles read per instrument: the previous calendar year for the level matrix.
DAILY_DAYS = 800
FULL_HISTORY_DAYS = 3000


def _closed(rows: list, step: int, end_ms: int) -> list:
    return [k for k in rows if k["t"] + step <= end_ms]


def _oi_at(root):
    """(open interest 72 h before, 24 h before) of a coin at an instant, from the captures."""
    def at(coin, t):
        if not root:
            return None, None
        return (capture.open_interest_at(root, coin, t - capture.D_MINUS_3_MS),
                capture.value_at(root, coin, t - capture.D_MINUS_1_MS, capture.OI))
    return at


def readings(coins: list, *, root, now_ms: int, read=cd.read, contexts=capture.read, pacer=None,
             oi_at=None) -> tuple:
    """({coin: Reading}, {"four_hours", "daily", "read"} instants, the capture itself)."""
    if not coins or len(coins) > MAX_INSTRUMENTS:
        raise ValueError(f"a preview reads 1 to {MAX_INSTRUMENTS} instruments")
    signal = now_ms // H4 * H4 - H4
    ctx = contexts(pacer=pacer, sizes=True)
    t = ctx["t_ms"]

    def candles(coin, interval, days):
        step = cd.INTERVAL_MS[interval]
        try:
            return _closed(read(coin, interval, now_ms - days * DAY, now_ms, pacer=pacer), step, signal + H4)
        except cd.Unavailable:
            return f"{interval} candles not served"

    comparators = {}
    for n in ("BTC", "ETH"):
        cs = candles(n, "1d", indicators.WINDOW + 10)
        if not isinstance(cs, str):
            cs = [k for k in cs if k["t"] + DAY <= signal][-indicators.WINDOW:]
            if len(cs) >= 8:
                comparators[n] = (indicators.change(cs, 1), indicators.change(cs, 7))
    out = {}
    for coin in coins:
        values = ctx["ctx"].get(coin)
        reads = None if values is None else {"oi_now": values[0], "mark": values[1], "funding": values[3],
                                             "day_notional": values[4]}
        d3, d1 = (oi_at or _oi_at(root))(coin, t)
        out[coin] = ev.Reading(coin=coin, signal_candle_ms=signal, at_ms=t,
                               daily=candles(coin, "1d", DAILY_DAYS), four_hours=candles(coin, "4h", 40),
                               ctx=reads, oi_d3=d3, oi_d1=d1, comparators=comparators)
    instants = {"four_hours": signal + H4, "daily": signal // DAY * DAY, "read": t}
    return out, instants, ctx


def _verdict(v: ev.Verdict, c: "dict | None") -> dict:
    label, where, rule = words.criterion(c) if c else ("24h volume", "read", "")
    return {"element": v.element, "label": label, "where": where, "rule": rule, "state": v.state,
            "value": v.value, "shown": words.shown(v.element, v.value), "at_ms": v.at_ms, "reason": v.reason}


def _day(iso: str) -> str:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%-d %b")


def plan_rows(plan: "dict | str", capital: dict, coin: str, doc: dict) -> list:
    """The plan block, row by row (label, figure, how it was reached): the reference size."""
    if isinstance(plan, str):
        return [["No plan", "", plan]]
    t, size, limit = plan["target"], D(plan["size_ref"]), D(plan["buy_limit"])
    share = (D(doc["risk"]["risk_per_plan"]) * 100).normalize()
    return [["Buy up to", plan["buy_limit"], plan["limit_basis"]],
            ["Stop", plan["initial_stop"], "one step under C"],
            ["Target", t["price"], f"{t['kind']} · {_day(t['level_at'])}" if t.get("level_at") else t["kind"]],
            ["Size", plan["size_ref"], f"{coin} · ${(size * limit).quantize(D(1)):f}"],
            ["Risk", f"${D(plan['risk_ref_usd']).quantize(D('0.01')):f}",
             f"{share:f} % of ${D(capital['amount']).normalize():f} reference, set {_day(capital['at'])}"]]


def run(doc: dict, coins: list, *, root, now_ms: int, base: "dict | None" = None, capital: "dict | None" = None,
        read=cd.read, contexts=capture.read, pacer=None, oi_at=None) -> dict:
    """The preview of `doc` on `coins` (and of `base` on the same reads)."""
    rs, instants, ctx = readings(coins, root=root, now_ms=now_ms, read=read, contexts=contexts, pacer=pacer,
                                 oi_at=oi_at)
    rows = []
    for coin, r in rs.items():
        out = ev.evaluate(doc, r)
        row = {"coin": coin, "selected": out["selected"], "mark": (r.ctx or {}).get("mark"),
               "first": None if out["first"] is None else _verdict(out["first"], None)["reason"],
               "verdicts": [_verdict(out["universe"], None)] + [
                   _verdict(v, c) for v, c in zip(out["verdicts"], doc["selection"]["criteria"])],
               "passed": sum(v.state == ev.PASS for v in out["verdicts"]),
               "undecidable": sum(v.state == ev.UNDECIDABLE for v in out["verdicts"]),
               "plan": None, "base": None}
        if base is not None:
            b = ev.evaluate(base, r)
            row["base"] = {"selected": b["selected"], "first": None if b["first"] is None else b["first"].reason}
        if out["selected"] and doc["result"]["kind"] == "plan:4h-structure-long" and capital:
            facts = pivot4h.structure_facts([k for k in r.four_hours if k["t"] <= r.signal_candle_ms])
            try:
                daily = _closed(read(coin, "1d", now_ms - FULL_HISTORY_DAYS * DAY, now_ms, pacer=pacer),
                                DAY, r.signal_candle_ms + H4)
            except cd.Unavailable:
                daily = []
            sz = (ctx.get("sizes") or {}).get(coin)
            row["plan"] = (template.plan(doc, {"facts": facts, "mark": r.ctx["mark"]}, sz=sz,
                                         capital_usd=capital["amount"], daily=daily, decision_ms=r.at_ms)
                           if sz is not None else "size decimals not served")
            row["plan_rows"] = plan_rows(row["plan"], capital, coin, doc)
        rows.append(row)
    return {"instants": instants, "capital": capital, "instruments": rows,
            "say": "A preview explains one instant. It measures nothing."}
