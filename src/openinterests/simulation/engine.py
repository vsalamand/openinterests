"""THE ONE PAPER SIMULATOR — `simulate`, called once per signal, twice when approved.

Pure. The same function simulates the REFERENCE (from the signal: the signal
candle's close) and the RECORDED paper trade (from the approval: the mark
read when the confirmed decision was consumed). Only the starting instant and
the starting price differ; there is no second engine, no mode branch.

THE RULES (contract MVP 1, §Simulation)
---------------------------------------
- Entry: starting price × (1 ± 0.04 %), adverse.
- Size: 1 R = 10 $; stop distance = 2 % of the fill; size = 10 $ / distance,
  rounded DOWN to the BTC size step. Recomputed at each starting instant.
- Stop: intrabar, on the candle's low (long) or high (short); exit at the
  stop level × (1 ∓ 0.10 %). Never moved.
- Take profit (`driver-ema-v2`, ratified 2026-09-23): a target at 2 R, above
  the entry for a long and below it for a short, touched intrabar on the
  candle's high (long) or low (short); the exit is AT the level, a limit fill
  with no slippage. A version without a target (`driver-ema-v1`) is simulated
  exactly as before: its trades are never recomputed with one.
- Rule exit: decided at a decision instant `H` (opposite cross on the candle
  closing at `H`); exit at the OPEN of the candle opening at `H` × (1 ∓
  0.04 %).
- Precedence inside one hour, in this order: the STOP wins over everything —
  when the stop and the target are touched in the same candle, the stop is
  taken; then the target, which is reached before the close that decides an
  opposite cross; then the rule exit, which happens at the next open.
- The candle containing the starting instant is evaluated in full: a stop
  touched earlier in that hour counts (pessimistic, stated in the contract).
- Funding: every recorded hourly rate strictly after the start and up to the
  exit, `side × rate × entry notional`.
- Fees: the recorded `userCrossRate` of the execution's UTC day, on the entry
  and on the exit notional. No rate for that day: the simulation is
  INCOMPLETE, never priced with a default.
- A SPECIALIST'S PLAN (`plan`, contract MVP 2 §2) brings its own levels,
  materialised at proposal and never recomputed: the stop and the target
  are market levels (the size is 1 R over the distance from the fill to
  that stop); the rule exit is a 1h close beyond a FIXED level, taken at the
  next open × (1 ∓ 0.04 %); the time stop is a DATE, taken at the open of
  the candle starting then. Same precedence: stop, target, then the exits
  decided on a close.
- Missing data: a closed candle absent before the horizon stops the
  evaluation there — the position is kept, its status is unknown, nothing is
  invented. When the candle is recorded later, the evaluation resumes in
  chronological order, stop first on each candle.
"""
from __future__ import annotations

from openinterests.research.paper.model import (ENTRY_SLIP, HOUR_S, LONG, RISK_USD, RULE, STOP, STOP_PCT, STOP_SLIP,
                                                TARGET, TIME, D, floor_hour, px, r_of, size, usd, utc_day)


def _s(value):
    return None if value is None else str(value)


def stop_price(fill, side: int):
    """The stop, 2 % from the fill, below for a long and above for a short."""
    return px(D(fill) - side * D(fill) * STOP_PCT)


def target_price(fill, side: int, target_r):
    """The take profit, `target_r` × the stop distance away from the fill."""
    return px(D(fill) + side * D(fill) * STOP_PCT * D(target_r))


def entry(side: int, start_price, target_r=None, plan=None) -> dict:
    """Fill, stop, size, notional — and the target when the driver has one.

    With a specialist's `plan`, the stop and the target are its levels and
    the size is 1 R over the distance from this fill to that stop."""
    if side not in (1, -1):
        raise ValueError(f"side {side!r} is neither long nor short")
    fill = px(D(start_price) * (1 + side * ENTRY_SLIP))
    if plan is not None:
        stop, cible = px(plan["stop"]), px(plan["target"])
        if side * (fill - stop) <= 0:
            raise ValueError(f"stop {stop} is not on the losing side of {fill}")
        qty = size(RISK_USD / abs(fill - stop))
        return {"fill": fill, "stop": stop, "size": qty,
                "notional": usd(qty * fill), "target": cible}
    distance = fill * STOP_PCT
    stop = stop_price(fill, side)
    qty = size(RISK_USD / distance)
    termes = {"fill": fill, "stop": stop, "size": qty,
              "notional": usd(qty * fill)}
    if target_r is not None:
        termes["target"] = target_price(fill, side, target_r)
    return termes


def fee_for(fees: list, ts: int) -> "dict | None":
    """The recorded taker rate that prices an execution at `ts`.

    Only a read of the SAME UTC day qualifies: the latest read at or before
    `ts`, else the first read later that day. A read of another day is never
    used — a rate cannot be back-dated across a day change, nor carried over
    to the next one.
    """
    jour = utc_day(ts)
    meme_jour = [f for f in fees if utc_day(f["t_read"]) == jour]
    avant = [f for f in meme_jour if f["t_read"] <= ts]
    if avant:
        return max(avant, key=lambda f: f["t_read"])
    apres = [f for f in meme_jour if f["t_read"] > ts]
    return min(apres, key=lambda f: f["t_read"]) if apres else None


def simulate(*, side: int, start_ts: int, start_price, candles: dict,
             opens: dict, exit_decision_ts, funding: dict, fees: list,
             horizon_ts: int, target_r=None, plan=None) -> dict:
    """One simulation. Every number of the result is a string.

    `candles`: closed candles by opening second, `(o, h, l, c)` Decimals;
    `opens`: opening price of the candle in progress at a decision, by its
    opening second; `funding`: hourly rate by hour; `fees`: recorded reads
    `{"rate", "address", "t_read", "source"}`; `horizon_ts`: the last
    decision instant — every candle closing at or before it should exist.
    """
    e = entry(side, start_price, target_r, plan)
    niveau = None if plan is None else D(plan["rule_exit_level"])
    butoir = None if plan is None else int(plan["time_stop_ts"])
    fill, stop, qty, notional = e["fill"], e["stop"], e["size"], e["notional"]
    cible = e.get("target")
    t = floor_hour(start_ts)
    exit_px = kind = exit_at = None
    gap_at = None
    best = D(0)
    last_px, last_ts = None, None
    exit_pending = False
    evaluated = 0
    while t + HOUR_S <= horizon_ts:
        bougie = candles.get(t)
        if bougie is None:
            gap_at = t
            break
        o, h, l, c = bougie
        evaluated += 1
        favorable = (h - fill) if side == LONG else (fill - l)
        best = max(best, favorable * qty)
        touche = l <= stop if side == LONG else h >= stop
        if touche:
            #: THE STOP WINS OVER EVERYTHING inside one hour: when the stop
            #: and the target are touched in the same candle, nothing tells
            #: which came first, and the losing one is taken.
            exit_px, kind, exit_at = px(stop * (1 - side * STOP_SLIP)), STOP, t + HOUR_S
            break
        last_px, last_ts = c, t + HOUR_S
        if cible is not None and (h >= cible if side == LONG else l <= cible):
            #: THE TARGET, reached inside the hour — before any close that
            #: could decide an opposite cross. A limit fill, at the level.
            exit_px, kind, exit_at = cible, TARGET, t + HOUR_S
            break
        if plan is not None:
            #: THE EXITS DECIDED ON THIS CLOSE, at the next open: back beyond
            #: the fixed level, or the date of the time stop.
            franchi = c < niveau if side == LONG else c > niveau
            if franchi or t + HOUR_S >= butoir:
                exit_decision_ts = t + HOUR_S
                kind = RULE if franchi else TIME
        if exit_decision_ts is not None and t + HOUR_S == exit_decision_ts:
            suivante = candles.get(exit_decision_ts)
            ouverture = suivante[0] if suivante else opens.get(exit_decision_ts)
            if ouverture is None:
                exit_pending = True
                break
            exit_px, exit_at = px(ouverture * (1 - side * ENTRY_SLIP)), exit_decision_ts
            kind = kind or RULE
            break
        t += HOUR_S

    incomplete = []
    fee_in = fee_for(fees, start_ts)
    if fee_in is None:
        incomplete.append(f"no fee rate recorded for UTC day {utc_day(start_ts)}")
    fin = exit_at if exit_at is not None else horizon_ts
    heures = range(floor_hour(start_ts) + HOUR_S, fin + 1, HOUR_S)
    connu = max(funding) if funding else None
    cout_funding = D(0)
    manquantes = []
    for heure in heures:
        if heure in funding:
            cout_funding += side * D(funding[heure]) * notional
        elif exit_at is not None or (connu is not None and heure <= connu):
            manquantes.append(heure)
    if manquantes:
        incomplete.append(f"funding missing for {len(manquantes)} hour(s)")
    cout_funding = usd(cout_funding)

    resultat = {
        "side": side, "start_ts": start_ts, "start_price": _s(D(start_price)),
        "fill": _s(fill), "stop": _s(stop), "target": _s(cible),
        #: A PLAN'S RATIO IS MEASURED FROM THIS FILL: target and stop are
        #: levels, and one base serves the rule, the card and the replay.
        "target_r": _s((abs(cible - fill) / abs(fill - stop)).quantize(D("0.01"))
                       if plan is not None else
                       None if target_r is None else D(target_r)),
        "size": _s(qty),
        "notional": _s(notional), "fee_entry": fee_in,
        "stop_loss_gross": _s(usd(qty * abs(fill - stop))),
        #: THE PLANNED SIDES OF THE TRADE, BEFORE COSTS: what the stop and the
        #: target are worth at their level. The net result, further down,
        #: counts fees, funding and slippage — which is why a target reached
        #: pays a little less than its planned 2 R.
        "target_gain_gross": _s(None if cible is None else usd(qty * abs(cible - fill))),
        "best_r": _s(r_of(best)), "candles_evaluated": evaluated,
        "funding": _s(cout_funding), "gap_at": gap_at,
        "exit_pending": exit_pending,
    }
    #: THE NET LOSS AT THE STOP, fees and stop slippage included — what
    #: "modelled risk" means once costs are counted. Uses the entry day's rate.
    if fee_in is not None:
        sortie_stop = px(stop * (1 - side * STOP_SLIP))
        brut_stop = side * (sortie_stop - fill) * qty
        frais_stop = D(fee_in["rate"]) * (notional + sortie_stop * qty)
        resultat["stop_loss_net"] = _s(usd(brut_stop - frais_stop))
    else:
        resultat["stop_loss_net"] = None

    if exit_at is None:
        resultat.update({"status": "open", "exit": None, "exit_kind": None,
                         "exit_ts": None, "last_price": _s(last_px),
                         "last_ts": last_ts})
        if last_px is not None and fee_in is not None:
            brut = side * (last_px - fill) * qty
            frais = D(fee_in["rate"]) * (notional + last_px * qty)
            net = usd(brut - frais - cout_funding)
            resultat.update({"unrealized": _s(net), "unrealized_r": _s(r_of(net)),
                             "fees_so_far": _s(usd(D(fee_in["rate"]) * notional))})
        else:
            resultat.update({"unrealized": None, "unrealized_r": None,
                             "fees_so_far": None})
        resultat["incomplete"] = incomplete
        return resultat

    fee_out = fee_for(fees, exit_at)
    if fee_out is None:
        incomplete.append(f"no fee rate recorded for UTC day {utc_day(exit_at)}")
    brut = usd(side * (exit_px - fill) * qty)
    resultat.update({"status": "closed", "exit": _s(exit_px), "exit_kind": kind,
                     "exit_ts": exit_at, "fee_exit": fee_out,
                     "gross": _s(brut), "held_s": exit_at - start_ts,
                     "incomplete": incomplete})
    if incomplete:
        resultat.update({"fees": None, "net": None, "r": None})
        return resultat
    frais = usd(D(fee_in["rate"]) * notional + D(fee_out["rate"]) * exit_px * qty)
    net = usd(brut - frais - cout_funding)
    resultat.update({"fees": _s(frais), "net": _s(net), "r": _s(r_of(net))})
    return resultat
