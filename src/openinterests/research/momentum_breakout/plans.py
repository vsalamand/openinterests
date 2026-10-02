"""PLANS ISSUED FROM A SCAN — Momentum Breakout Swing, mandate §2, §3, §5.

`issue` turns the six best candidates of a recorded scan into plan fiches
(`record.py`), saved in the store, and says why any is withheld:

- no reference capital entered → no priced plan (`no reference capital`);
- a plan already active on the instrument, or a stop hit within the 14
  days before → not proposed again;
- the ENTRY is the confirmed entry after the breakout: the Hyperliquid mark
  read AGAIN when the fiche is written (`entries`), because the follow
  counts the entry as its first observation and a scan takes about a
  minute; without that read, the scan's own mark (tests only);
- the STOP is one price step below the breakout candle's low, the step being
  Hyperliquid's price grid (five significant figures, at most 6 − size
  decimals); the plan is rejected when it lies more than 10 % below the
  entry (`stop beyond 10 %`), and the stop is never moved closer;
- the SIZE is 0.75 % of the reference capital divided by the entry-to-stop
  distance, rounded DOWN to the asset's size decimals, so the risk at the
  stop never exceeds 0.75 %;
- +2 R is entry + 2 × (entry − stop); the signal expires 48 hours after the
  breakout candle's close; the time limit is 14 days after entry.

Issuing a plan sends nothing: diffusion belongs to step 4, once the
reference follow works.
"""
from __future__ import annotations

import math
from decimal import ROUND_DOWN, Decimal

from . import capture, fees, pivot4h, targets
from . import record as rec

D = Decimal
RISK_FRACTION = D("0.0075")
MAX_STOP_DISTANCE = D("0.10")
DAY_MS = rec.DAY_MS
EXPIRY_MS = 48 * 3600 * 1000
TIME_LIMIT_MS = 14 * DAY_MS
NO_REPEAT_AFTER_STOP_MS = 14 * DAY_MS
STOP_REASONS = ("initial stop", "trailing stop", "stop crossed during interruption")
CONVENTIONS = {"trigger_price": "Hyperliquid mark price", "trailing": "closed 4-hour candles",
               "gap": "first observable price", "missing": "outcome incomplete",
               "fees": "Hyperliquid taker at entry and at exit (reference_fee)",
               "funding": "size × oracle price × hourly rate"}


def price_step(price: Decimal, sz_decimals: int) -> Decimal:
    """Hyperliquid's price grid near `price`: five significant figures, and
    no more than 6 − size decimals."""
    exponent = math.floor(price.log10()) - 4
    return max(D(10) ** exponent, D(10) ** -(6 - sz_decimals))


def _blocked(coin: str, fiches: list, at_ms: int) -> "str | None":
    for f in fiches:
        if f["instrument"] != coin:
            continue
        if f["status"] == "active":
            return "plan already active"
        exit_ = f["result"]["exit"]
        if exit_ and exit_["reason"] in STOP_REASONS \
                and at_ms - rec.ms(exit_["at"]) < NO_REPEAT_AFTER_STOP_MS:
            return "stopped within 14 days"
    return None


def _beats(c: dict) -> str:
    """« beats BTC by 0.081 over 24 h and 0.21 over 7 days » when the scan
    recorded the gaps (fractions, like the changes), else « beats BTC »."""
    name, gaps = c["score"]["comparator"], c.get("outperformance")
    if not gaps:
        return f"beats {name}"
    return f"beats {name} by {gaps[0]} over 24 h and {gaps[1]} over 7 days"


def _filters(c: dict, at: str) -> list:
    d = c["daily"]
    lo, hi = c["volume_bounds"]
    rows = [
        ("24 h volume", c["day_notional"], "> 5000000", "Hyperliquid dayNtlVlm"),
        ("24 h change", d["change_24h"], "0.08 to 0.30", "Hyperliquid Daily candles"),
        ("7-day change", d["change_7d"], "0.15 to 0.60", "Hyperliquid Daily candles"),
        ("breakout", f"close {d['close']} > 20-day high {d['high_20']}", "strictly above",
         "Hyperliquid Daily candles"),
        ("breakout volume", f"{lo} to {hi}", ">= 1.8 on the lower bound",
         "Hyperliquid 1-minute and 15-minute candles"),
        ("cleanliness", f"body {d['body']}, upper wick {d['upper_wick']}",
         "body >= 0.60, wick <= 0.30", "the breakout candle"),
        ("trend", f"close {d['close']} > EMA 50 {d['ema_50']}", "above", "Hyperliquid Daily"),
        ("RSI", d["rsi_14"], "55 to 75", "Hyperliquid Daily"),
        ("ADX", d["adx_14"], "> 22", "Hyperliquid Daily"),
        ("relative strength", _beats(c), "24 h and 7 days",
         "Hyperliquid Daily"),
        ("open interest", f"{c['oi_now']} vs {c['oi_d3']} at {rec.iso(c['oi_d3_at_ms'])}",
         "higher than at t − 72 h", "Hyperliquid, captured"),
        ("funding", c["funding"], "< 0.0001 per hour", "Hyperliquid asset context"),
    ]
    return [{"name": n, "value": str(v), "rule": r, "source": s, "read_at": at}
            for n, v, r, s in rows]


def _fiche(record: dict, c: dict, capital: dict, sz: int, entry_at: tuple,
           fee_params: dict) -> "dict | str":
    entry_text, at_ms = str(entry_at[0]), int(entry_at[1])
    entry = D(entry_text)
    low = D(str(c["daily"]["low"]))
    step = price_step(low, sz)
    stop = (low - step).quantize(step)
    distance = entry - stop
    if distance <= 0 or distance / entry > MAX_STOP_DISTANCE:
        return "stop beyond 10 %"
    cap = D(capital["reference_usd"])
    size_step = D(10) ** -sz
    size = (cap * RISK_FRACTION / distance).quantize(size_step, rounding=ROUND_DOWN)
    if size <= 0:
        return "size below the asset's minimum step"
    risk = size * distance
    at = rec.iso(at_ms)
    scan_at = rec.iso(record["decision_ms"])
    s = c["score"]
    fiche = {
        "schema": rec.SCHEMA, "plan_id": f"mbs-{record['scan_id']}-{c['coin']}",
        "specialist": rec.SPECIALIST, "version": rec.RULES_VERSION,
        "instrument": c["coin"],
        "identity": {"market": c.get("market") or capture.market_of(c["coin"]),
                     "contract": c["coin"]},
        "scan_id": record["scan_id"], "scan_at": scan_at,
        "breakout_day": rec.iso(c["daily"]["breakout_day_ms"]), "rank": c["rank"],
        "filters": _filters(c, scan_at),
        "score": {"total": str(s["total"]), "total_unrounded": str(s["total_unrounded"]),
                  "comparator": s["comparator"],
                  "factors": {k: str(v) for k, v in s["factors"].items()},
                  "relative_volume_estimate": {
                      k: str(v) for k, v in s["relative_volume_estimate"].items()}},
        "reference_capital_usd": str(cap), "reference_capital_set_at": capital["set_at"],
        "entry": {"mode": "confirmed", "price": entry_text, "at": at, "recomputed": False},
        "signal_expires_at": rec.iso(c["daily"]["breakout_day_ms"] + DAY_MS + EXPIRY_MS),
        "initial_stop": str(stop),
        "risk_pct": str((risk / cap * 100).quantize(D("0.01"))),
        "risk_ref_usd": str(risk), "size_ref": str(size),
        "stop_distance_pct": str((distance / entry * 100).quantize(D("0.01"))),
        "activation_2r_price": str((entry + 2 * distance).quantize(step)),
        "trailing": {"basis": "max(EMA10 4h, lowest low of last 3 4h candles)",
                     "active": False, "level": None, "updated_at": None},
        "time_limit_at": rec.iso(at_ms + TIME_LIMIT_MS),
        "reference_fee": fees.reference_fee(c["coin"], fee_params),
        "conventions": dict(CONVENTIONS),
        "status": "active",
        "decision": {"by": "Vincent", "via": "existing Telegram approval flow",
                     "choice": "pending", "at": None},
        "execution": {"state": "not entered",
                      "suggested": {"at": at, "entry_price": entry_text, "size": str(size)},
                      "declared": None, "risk_taken_usd": None, "risk_taken_pct": None},
        "follow": {"observations": 0, "median_interval_s": None, "max_interval_s": None,
                   "interruptions": []},
        "events": [{"kind": "issued", "at": at,
                    "detail": f"rank {c['rank']} of the {record['scan_id']} scan"}],
        "result": {"state": "open", "exit": None, "gross_r": None, "fees_usd": None,
                   "funding_usd": None, "net_usd": None, "final_r_net": None, "missing": [],
                   "incomplete_from": None, "incomplete_reason": None, "target_sale": None},
        "trade_result": None,
        "approval": None,
        "levels": None,
        "signal": None, "entry_window": None, "running": None, "target": None,
    }
    return fiche


def issue(record: dict, *, store: rec.Store, capital: "dict | None", sz_decimals: dict,
          entries: "dict | None" = None, fee_params: "dict | None" = None,
          levels: "dict | None" = None) -> dict:
    """{"issued": [fiche, …], "withheld": {coin: reason}} for this scan;
    `levels` maps a coin to its indicative levels (`levels.compute`)."""
    issued, withheld = [], {}
    existing = store.all()
    known = {f["plan_id"] for f in existing}
    for c in record["candidates"]:
        if c.get("state") != "plan":
            continue
        if f"mbs-{record['scan_id']}-{c['coin']}" in known:
            continue
        if capital is None:
            withheld[c["coin"]] = "no reference capital"
            continue
        reason = _blocked(c["coin"], existing, record["decision_ms"])
        if reason is None and c["coin"] not in sz_decimals:
            reason = "size decimals unknown"
        if reason is None and entries is not None and c["coin"] not in entries:
            reason = "no mark at issuance"
        if reason:
            withheld[c["coin"]] = reason
            continue
        entry_at = entries[c["coin"]] if entries is not None \
            else (c["mark"], record["decision_ms"])
        built = _fiche(record, c, capital, sz_decimals[c["coin"]], entry_at,
                       (fee_params or {}).get(c["coin"], {}))
        if isinstance(built, str):
            withheld[c["coin"]] = built
            continue
        fiche = built
        fiche["levels"] = (levels or {}).get(c["coin"])
        store.save(fiche)
        existing.append(fiche)
        issued.append(fiche)
    return {"issued": issued, "withheld": withheld}


# -- rules v3: a plan from a 4h detection ----------------------------------------------

def _filters_v3(c: dict, at: str) -> list:
    d, s = c["context"], c["signal"]
    lo, hi = c["volume_bounds"]
    rows = [
        ("24 h volume", c["day_notional"], "> 5000000", "Hyperliquid dayNtlVlm"),
        ("trend", f"close {d['close']} > EMA 50 {d['ema_50']}", "above", "Hyperliquid Daily"),
        ("RSI", d["rsi_14"], "55 to 75", "Hyperliquid Daily"),
        ("ADX", d["adx_14"], "> 22", "Hyperliquid Daily"),
        ("relative strength", f"beats {c['comparator']} by {c['outperformance_7d']} over 7 days",
         "7 days", "Hyperliquid Daily"),
        ("pivot breakout", f"4h close {s['close']} > pivot {s['level']}", "strictly above",
         "Hyperliquid 4h candles"),
        ("24 h change", s["change_24h"], "<= 0.30", "Hyperliquid 4h candles"),
        ("7-day change", s["change_7d"], "<= 0.60", "Hyperliquid 4h candles"),
        ("cleanliness", f"body {s['body']}, upper wick {s['upper_wick']}",
         "body >= 0.60, wick <= 0.30", "the breakout 4h candle"),
        ("breakout volume", f"{lo} to {hi}", ">= 1.8 on the lower bound",
         "Hyperliquid 15-minute candles"),
        ("open interest", f"{c['oi_now']} vs {c['oi_d3']} at {rec.iso(c['oi_d3_at_ms'])}",
         "higher than at t − 72 h", "Hyperliquid, captured"),
        ("funding", c["funding"], "< 0.0001 per hour", "Hyperliquid asset context"),
    ]
    return [{"name": n, "value": str(v), "rule": r, "source": s_, "read_at": at}
            for n, v, r, s_ in rows]


def _fiche_v3(record: dict, c: dict, capital: dict, sz: int, entry_at: tuple,
              fee_params: dict, daily: "list | None" = None) -> "dict | str":
    entry_text, at_ms = str(entry_at[0]), int(entry_at[1])
    entry = D(entry_text)
    s = c["signal"]
    level = D(str(s["level"]))
    #: AT OR UNDER THE PIVOT AT DETECTION, the breakout no longer holds: no plan.
    if entry <= level:
        return "breakout no longer holds at detection"
    low = D(str(s["low"]))
    step = price_step(low, sz)
    stop = (low - step).quantize(step)
    distance = entry - stop
    if distance <= 0 or distance / entry > MAX_STOP_DISTANCE:
        return "stop beyond 10 %"
    cap = D(capital["reference_usd"])
    size = (cap * RISK_FRACTION / distance).quantize(D(10) ** -sz, rounding=ROUND_DOWN)
    if size <= 0:
        return "size below the asset's minimum step"
    risk = size * distance
    #: AN ENTRY, AN INVALIDATION AND A NUMERIC TARGET, or no plan (Vincent,
    #: 2026-10-02): the signal stays a candidate, its reason named.
    if not daily:
        return f"{targets.NO_LEVEL}: the Daily history could not be read"
    target = targets.select(daily, decision_ms=int(s["candle_ms"]), candle_high=s["high"],
                            plan_price=entry, stop=stop)
    if isinstance(target, str):
        return target
    at = rec.iso(at_ms)
    scan_at = rec.iso(record["decision_ms"])
    entry_step = price_step(entry, sz)
    top, basis = pivot4h.max_price(entry, stop)
    #: ROUNDED DOWN to the price grid: the bound is never exceeded by rounding.
    top = top.quantize(entry_step, rounding=ROUND_DOWN)
    close_ms = int(s["candle_ms"]) + pivot4h.FOUR_HOURS_MS
    return {
        "schema": rec.SCHEMA, "plan_id": f"mbs-{record['scan_id']}-{c['coin']}",
        "specialist": rec.SPECIALIST, "version": rec.RULES_V3,
        "instrument": c["coin"],
        "identity": {"market": c.get("market") or capture.market_of(c["coin"]),
                     "contract": c["coin"]},
        "scan_id": record["scan_id"], "scan_at": scan_at,
        "breakout_day": rec.iso(int(s["candle_ms"])), "rank": c["rank"],
        "filters": _filters_v3(c, scan_at), "score": None,
        "reference_capital_usd": str(cap), "reference_capital_set_at": capital["set_at"],
        "entry": {"mode": "confirmed", "price": entry_text, "at": at, "recomputed": False},
        "signal_expires_at": rec.iso(close_ms + EXPIRY_MS),
        "initial_stop": str(stop),
        "risk_pct": str((risk / cap * 100).quantize(D("0.01"))),
        "risk_ref_usd": str(risk), "size_ref": str(size),
        "stop_distance_pct": str((distance / entry * 100).quantize(D("0.01"))),
        "activation_2r_price": str((entry + 2 * distance).quantize(step)),
        "trailing": {"basis": "max(EMA10 4h, lowest low of last 3 4h candles)",
                     "active": False, "level": None, "updated_at": None},
        #: NO FORCED EXIT AFTER 14 DAYS (Vincent, 2026-10-01): the stop or the
        #: trailing stop ends the position.
        "time_limit_at": None,
        "reference_fee": fees.reference_fee(c["coin"], fee_params),
        "conventions": dict(CONVENTIONS),
        "status": "active",
        "decision": {"by": "Vincent", "via": "existing Telegram approval flow",
                     "choice": "pending", "at": None},
        "execution": {"state": "not entered",
                      "suggested": {"at": at, "entry_price": entry_text, "size": str(size)},
                      "declared": None, "risk_taken_usd": None, "risk_taken_pct": None},
        "follow": {"observations": 0, "median_interval_s": None, "max_interval_s": None,
                   "interruptions": []},
        "events": [{"kind": "issued", "at": at,
                    "detail": f"4h close above the pivot {s['level']}, {record['scan_id']}"}],
        "result": {"state": "open", "exit": None, "gross_r": None, "fees_usd": None,
                   "funding_usd": None, "net_usd": None, "final_r_net": None, "missing": [],
                   "incomplete_from": None, "incomplete_reason": None, "target_sale": None},
        "trade_result": None, "approval": None, "levels": None,
        "signal": {"timeframe": "4h", "level": str(level), "level_kind": pivot4h.LEVEL_KIND,
                   "pivot_at": rec.iso(int(s["pivot_ms"])), "candle_at": rec.iso(int(s["candle_ms"])),
                   "close_at": rec.iso(close_ms), "close": str(s["close"]), "low": str(low),
                   "detected_at": scan_at},
        "entry_window": {"max_price": str(top), "max_basis": basis, "level": str(level),
                         "state": "open", "closed_at": None, "closed_price": None,
                         "first_above_max_at": None},
        "running": None, "target": target,
    }


def issue_v3(record: dict, *, store: rec.Store, capital: "dict | None", sz_decimals: dict,
             entries: dict, fee_params: "dict | None" = None,
             levels: "dict | None" = None, daily: "dict | None" = None) -> dict:
    """{"issued": [fiche, …], "withheld": {coin: reason}} for a 4h detection;
    the same guards as v2 (capital, a plan already active, 14 days after a
    stop, size decimals, a mark at issuance)."""
    issued, withheld = [], {}
    existing = store.all()
    known = {f["plan_id"] for f in existing}
    for c in record["candidates"]:
        if c.get("state") != "plan" or f"mbs-{record['scan_id']}-{c['coin']}" in known:
            continue
        if capital is None:
            withheld[c["coin"]] = "no reference capital"
            continue
        reason = _blocked(c["coin"], existing, record["decision_ms"])
        if reason is None and c["coin"] not in sz_decimals:
            reason = "size decimals unknown"
        if reason is None and c["coin"] not in entries:
            reason = "no mark at issuance"
        if reason:
            withheld[c["coin"]] = reason
            continue
        built = _fiche_v3(record, c, capital, sz_decimals[c["coin"]], entries[c["coin"]],
                          (fee_params or {}).get(c["coin"], {}), (daily or {}).get(c["coin"]))
        if isinstance(built, str):
            withheld[c["coin"]] = built
            continue
        built["levels"] = (levels or {}).get(c["coin"])
        store.save(built)
        existing.append(built)
        issued.append(built)
    return {"issued": issued, "withheld": withheld}
