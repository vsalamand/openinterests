"""VALUE ACCEPTANCE AND PULLBACK — the first family (`value-pullback`, v1).

Pure: closed 1h candles in, a setup with its plan — or the reason for
silence — out. No clock, no file, no network.

THE STRATEGY'S READING, NOT A DEMONSTRATED FACT
-----------------------------------------------
When the market settles beyond yesterday's value and holds there, the day
tends to unfold in that direction, and pullbacks to the day's average price
find buyers (sellers, for a short) benchmarked to it. No edge is claimed.

WHAT IT MEASURES
----------------
- Session VWAP anchored at 00:00 UTC, on closed 1h candles:
  Σ(typical × volume) / Σ volume, typical = (high + low + close) / 3; the
  band is the volume-weighted standard deviation of the typical price
  around it. An ESTIMATE on 1h candles, declared as such.
- Yesterday's value: yesterday's final VWAP ± 1 band (`value_source =
  bands`). All 24 of yesterday's candles are required.
- ATR(14): the simple mean of the true range of the 14 candles closing at
  the decision (a Pine transcription writes `ta.sma(ta.tr, 14)`).

THE RULE (long; the short mirrors it)
-------------------------------------
At a decision instant `H`, the setup candle is the one closing at `H`.
Silent, in this order, when: data is missing · the session is younger than
`quiet_hours` candles · the close is inside yesterday's value · fewer than
`accept_bars` consecutive closes of the session beyond yesterday's value
high · the candle does not touch the day's VWAP and close beyond it · it
pierces deeper than the −1 band · the closes crossed their session VWAP more
than `max_crosses` times over `cross_window` candles · the stop distance is
outside [`stop_min_pct`, `stop_max_pct`]. A pending card or an open position
of the same specialist on the instrument silences it too — the caller knows
that, not the family.

Plan, materialised at proposal: reference entry = the setup close; stop =
the setup candle's low − `stop_buffer_atr` × ATR; target = `target_r` × the
stop distance from the setup close; rule exit = a 1h close back below
yesterday's value high; time stop = `max_bars` candles after `H`. Every exit
is FIXED. The card lives `approval_window_min` minutes after `H`, inside an
ENTRY ZONE: from the day's VWAP read at the signal (below it, the pullback
did not hold) to the price where the fixed plan pays less than `min_rr` R.
"""
from __future__ import annotations

from decimal import Decimal

from .family import DEC, FIXED, INT, TYPED, Param, load_examples, validate

FAMILY = "value-pullback"
VERSION = 1
NAME = "Value acceptance and pullback"
JOB = ("Waits until the market accepts prices beyond yesterday's value, then "
       "proposes the pullback to the day's average price.")
TIMEFRAME = "1h"
VALUE_SOURCE = "bands"
EXITS = {"stop": FIXED, "target": FIXED, "rule_exit": FIXED, "time_stop": FIXED}
#: The series it reads, and the age it accepts at T (§4 of mandate T3): the
#: candle closing at the decision.
SERIES = {"candles": 3600}
#: Fixed in this tranche: the approval service owns the 60 s confirmation.
CONFIRM_S = 60
#: It decides every hour.
DECISION_H = 1
#: The words of its exits, by side.
EXIT_TEXTS = {"stop": {"long": "Stop", "short": "Stop"},
              "target": {"long": "Take profit", "short": "Take profit"},
              "rule_exit": {"long": "Back inside yesterday's value",
                            "short": "Back inside yesterday's value"},
              "time_stop": {"long": "Time stop", "short": "Time stop"}}
#: Its activation policy is unchanged: a typed dossier, Pine transcription
#: included (addendum 1 §3).
DOSSIER_KINDS = (TYPED,)
#: Shown next to the family in the admin (mandate §11, 2026-09-25).
ADMIN_NOTE = ("Draft family: its specialists can be created and tuned, not "
              "activated.")

HOUR, DAY = 3600, 86400
ATR_N = 14
LONG, SHORT = 1, -1

PARAMS = (
    Param("accept_bars", INT, "3", "1", "12", "candles", "Acceptance",
          "Consecutive 1h closes beyond yesterday's value, the latest included."),
    Param("quiet_hours", INT, "3", "0", "12", "hours", "Quiet start",
          "No setup while the session has this many closed candles or fewer."),
    Param("max_crosses", INT, "2", "0", "12", "crossings", "Choppiness limit",
          "Most closes crossing their session VWAP over the window."),
    Param("cross_window", INT, "12", "4", "48", "candles", "Choppiness window",
          "Candles over which VWAP crossings are counted."),
    Param("stop_buffer_atr", DEC, "0.1", "0", "1", "ATR", "Stop buffer",
          "Distance beyond the pullback extreme, in ATR(14)."),
    Param("stop_min_pct", DEC, "0.6", "0.1", "5", "%", "Smallest stop",
          "Below it the target is too small for the costs: silent."),
    Param("stop_max_pct", DEC, "2", "0.2", "10", "%", "Largest stop",
          "Above it the risk is too wide: silent."),
    Param("target_r", DEC, "2", "1", "5", "R", "Target",
          "Target distance in multiples of the stop distance, from the setup close."),
    Param("max_bars", INT, "24", "1", "96", "candles", "Time stop",
          "Candles after the setup before the trade ends at the next open."),
    Param("approval_window_min", INT, "15", "1", "60", "minutes", "Card validity",
          "Minutes after the setup close during which the card can be approved."),
    Param("min_rr", DEC, "1.5", "1", "3", "R", "Entry zone floor",
          "Least ratio the fixed plan must still pay at the price of confirmation."),
)

#: THE SILENCES, a closed vocabulary shown by the admin preview.
MISSING, QUIET, INSIDE, ACCEPTANCE = "missing_data", "quiet_hours", "inside_value", "acceptance"
NO_TOUCH, TOO_DEEP, CHOPPY, STOP_RANGE = "no_touch", "too_deep", "choppy", "stop_range"
SILENCES = {
    MISSING: "a candle needed by the rule is missing",
    QUIET: "the session is too young",
    INSIDE: "price is inside yesterday's value",
    ACCEPTANCE: "not accepted beyond yesterday's value long enough",
    NO_TOUCH: "no pullback to the day's average that held",
    TOO_DEEP: "the pullback pierced the day's lower band",
    CHOPPY: "price keeps crossing the day's average",
    STOP_RANGE: "the stop distance is outside the allowed range",
}

_Q = Decimal("0.00000001")


def _q(x: Decimal) -> str:
    return str(x.quantize(_Q))


def check(values: dict) -> list:
    """Every refusal of a parameter set, the cross-field ones included."""
    lus, refus = validate(PARAMS, values)
    if refus:
        return refus
    if lus["stop_min_pct"] >= lus["stop_max_pct"]:
        refus.append("stop_min_pct must be below stop_max_pct")
    if lus["min_rr"] >= lus["target_r"]:
        refus.append("min_rr must be below target_r: the setup close would "
                     "already be outside the entry zone")
    return refus


def typical(bougie) -> Decimal:
    _o, h, l, c = bougie
    return (h + l + c) / 3


def session_vwap(candles: dict, volumes: dict, day_start: int, until: int):
    """`(vwap, band)` of the session opening at `day_start`, over its candles
    closed at or before `until`; `None` when one of them is missing or the
    volume is zero. Candles are `{open_ts: (o, h, l, c)}` Decimals."""
    fin = min(until, day_start + DAY)
    ouvertures = range(day_start, fin - HOUR + 1, HOUR)
    if not ouvertures or any(t not in candles or t not in volumes for t in ouvertures):
        return None
    volume = sum((volumes[t] for t in ouvertures), Decimal(0))
    if volume <= 0:
        return None
    vwap = sum((typical(candles[t]) * volumes[t] for t in ouvertures), Decimal(0)) / volume
    variance = sum((volumes[t] * (typical(candles[t]) - vwap) ** 2
                    for t in ouvertures), Decimal(0)) / volume
    return vwap, variance.sqrt()


def atr(candles: dict, decision_ts: int, n: int = ATR_N):
    """Simple mean of the true range of the `n` candles closing at or before
    `decision_ts`; `None` if one of them, or the close before them, is absent."""
    ouvertures = [decision_ts - HOUR * k for k in range(n + 1, 0, -1)]
    if any(t not in candles for t in ouvertures):
        return None
    total = Decimal(0)
    for avant, t in zip(ouvertures, ouvertures[1:]):
        _o, h, l, _c = candles[t]
        precedente = candles[avant][3]
        total += max(h - l, abs(h - precedente), abs(l - precedente))
    return total / n


def _crossings(candles, volumes, decision_ts, window):
    """Times the closes changed side of their own session VWAP over the
    `window` candles closing at or before `decision_ts`; `None` on a gap."""
    cotes = []
    for k in range(window, 0, -1):
        t = decision_ts - HOUR * k
        if t not in candles:
            return None
        lu = session_vwap(candles, volumes, t - t % DAY, t + HOUR)
        if lu is None:
            return None
        cotes.append(candles[t][3] > lu[0])
    return sum(1 for a, b in zip(cotes, cotes[1:]) if a != b)


def _silent(code, **facts):
    return {"status": "silent", "why": code, "text": SILENCES[code],
            "facts": {k: _q(v) if isinstance(v, Decimal) else v
                      for k, v in facts.items()}}


def evaluate(candles: dict, volumes: dict, decision_ts: int, values: dict) -> dict:
    """The family's verdict at the decision instant `decision_ts` (a full hour).

    Returns `{"status": "setup", "side", "facts", "plan"}` or
    `{"status": "silent", "why", "text", "facts"}`. Every number is a string.
    Raises `ValueError` on refused parameters or a non-hour instant: a
    specialist whose settings are wrong has no verdict.
    """
    if decision_ts % HOUR:
        raise ValueError(f"decision instant {decision_ts} is not a full hour")
    refus = check(values)
    if refus:
        raise ValueError("; ".join(refus))
    p, _r = validate(PARAMS, values)
    t_setup = decision_ts - HOUR
    jour = t_setup - t_setup % DAY
    if t_setup not in candles or t_setup not in volumes:
        return _silent(MISSING)
    n_session = (decision_ts - jour) // HOUR
    if n_session <= p["quiet_hours"]:
        return _silent(QUIET)
    hier = session_vwap(candles, volumes, jour - DAY, jour)
    aujourd_hui = session_vwap(candles, volumes, jour, decision_ts)
    if hier is None or aujourd_hui is None:
        return _silent(MISSING)
    v_hier, bande_hier = hier
    haut, bas = v_hier + bande_hier, v_hier - bande_hier
    vwap, bande = aujourd_hui
    o, h, l, c = candles[t_setup]
    if bas <= c <= haut:
        return _silent(INSIDE, value_low=bas, value_high=haut, close=c)
    side = LONG if c > haut else SHORT
    niveau = haut if side == LONG else bas

    run = 0
    for k in range(n_session):
        t = t_setup - HOUR * k
        if (candles[t][3] > niveau) if side == LONG else (candles[t][3] < niveau):
            run += 1
        else:
            break
    faits = {"value_low": bas, "value_high": haut, "vwap": vwap, "band": bande,
             "close": c, "accepted_candles": run}
    if run < p["accept_bars"]:
        return _silent(ACCEPTANCE, **faits)
    extreme = l if side == LONG else h
    touche = (l <= vwap < c) if side == LONG else (h >= vwap > c)
    if not touche:
        return _silent(NO_TOUCH, extreme=extreme, **faits)
    if (l < vwap - bande) if side == LONG else (h > vwap + bande):
        return _silent(TOO_DEEP, extreme=extreme, **faits)
    croisements = _crossings(candles, volumes, decision_ts, p["cross_window"])
    moyenne_vraie = atr(candles, decision_ts)
    if croisements is None or moyenne_vraie is None:
        return _silent(MISSING)
    if croisements > p["max_crosses"]:
        return _silent(CHOPPY, crossings=croisements, **faits)

    stop = extreme - side * p["stop_buffer_atr"] * moyenne_vraie
    distance = abs(c - stop)
    risque_pct = distance / c * 100
    if not p["stop_min_pct"] <= risque_pct <= p["stop_max_pct"]:
        return _silent(STOP_RANGE, stop=stop, risk_pct=risque_pct, **faits)
    cible = c + side * p["target_r"] * distance
    bord = (cible + p["min_rr"] * stop) / (1 + p["min_rr"])
    zone = (vwap, bord) if side == LONG else (bord, vwap)
    faits.update(extreme=extreme, atr=moyenne_vraie, risk_pct=risque_pct,
                 accepted_since=t_setup - HOUR * (run - 1), crossings=croisements)
    plan = {"side": side, "close_ref": _q(c), "stop": _q(stop), "target": _q(cible),
            "target_r": str(p["target_r"]), "rule_exit_level": _q(niveau),
            "time_stop_ts": decision_ts + p["max_bars"] * HOUR,
            "zone_low": _q(zone[0]), "zone_high": _q(zone[1]),
            "expires": decision_ts + p["approval_window_min"] * 60,
            "t_signal": decision_ts}
    return {"status": "setup", "side": side,
            "facts": {k: _q(v) if isinstance(v, Decimal) else v
                      for k, v in faits.items()},
            "plan": plan}


def in_zone(plan: dict, price) -> bool:
    """Is `price` still inside the entry zone of this plan? Bounds included."""
    prix = Decimal(str(price))
    return Decimal(plan["zone_low"]) <= prix <= Decimal(plan["zone_high"])


def zone_exit_reason(plan: dict, price) -> "str | None":
    """Why `price` left the zone, in one short line, or `None` if it did not."""
    prix = Decimal(str(price))
    vers_la_valeur = (prix < Decimal(plan["zone_low"]) if plan["side"] == LONG
                      else prix > Decimal(plan["zone_high"]))
    if vers_la_valeur:
        return ("price below the day's average" if plan["side"] == LONG
                else "price above the day's average")
    if not in_zone(plan, prix):
        return "price left the entry zone"
    return None


def describe(facts: dict, side: int, *, price, clock) -> list:
    """Two or three OBSERVED facts, in plain English. `price` and `clock`
    format a price and an instant the way the product shows them."""
    dessus = "Above" if side == LONG else "Below"
    retour = "pullback" if side == LONG else "rally"
    return [
        f"Yesterday's value: {price(facts['value_low'])} – {price(facts['value_high'])}",
        f"{dessus} it since {clock(facts['accepted_since'])} · "
        f"{facts['accepted_candles']} candles",
        f"Day's average: {price(facts['vwap'])} · {retour} to "
        f"{price(facts['extreme'])}, close {price(facts['close'])}",
    ]


def reading(side: int) -> str:
    """The strategy's reading, labelled as such: never a fact."""
    if side == LONG:
        return ("Reading (not a fact): accepted above yesterday's value; the "
                "pullback found buyers at the day's average.")
    return ("Reading (not a fact): accepted below yesterday's value; the rally "
            "found sellers at the day's average.")


def rule_text(values: dict) -> list:
    """The readable rule, if / then / else, with a version's values."""
    v = {k: str(x) for k, x in values.items()}
    return [
        f"Every hour, after the first {v['quiet_hours']} hours of the UTC day:",
        f"if the last {v['accept_bars']} or more 1h closes are beyond yesterday's "
        f"value, and the candle dips to the day's average price (not deeper than "
        f"its lower band) and closes back beyond it,",
        f"then propose the trade: stop {v['stop_buffer_atr']} ATR beyond the dip, "
        f"target {v['target_r']} × the risk, valid {v['approval_window_min']} "
        f"minutes, entry while the plan still pays {v['min_rr']} R;",
        f"else stay silent — also when the price crossed the day's average more "
        f"than {v['max_crosses']} times in {v['cross_window']} hours, or the stop "
        f"is not between {v['stop_min_pct']} % and {v['stop_max_pct']} %.",
    ]


EXAMPLES = load_examples(FAMILY)


def declaration() -> dict:
    """What the admin tool and the catalogue read: nothing is computed."""
    return {"family": FAMILY, "version": VERSION, "name": NAME, "job": JOB,
            "timeframe": TIMEFRAME, "value_source": VALUE_SOURCE,
            "exits": dict(EXITS), "confirm_s": CONFIRM_S,
            "params": [p.__dict__ for p in PARAMS],
            "silences": dict(SILENCES)}
