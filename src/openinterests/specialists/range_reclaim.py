"""RANGE RECLAIM — the second family (`range-reclaim`, v1), built from its brief.

Pure: closed 1h candles in, a setup with its plan in fixed levels — or the
named reason for silence — out. No clock, no file, no network. Brief:
`docs/history/machine/MVP2-T2-MANDATE.md` §2. No edge is claimed.

WHAT IT WATCHES (long; the short mirrors it at yesterday's high)
----------------------------------------------------------------
It decides only at 4-hour boundaries (00:00, 04:00 … UTC), on the 4h candle
aggregated from the four 1h candles closing then. The context is yesterday's
UTC high and low, from its 24 closed 1h candles. The trigger: the 4h candle
trades below yesterday's low and closes back above it.

Silent, in this order, when: data is missing · the 4h candle did not trade
beyond yesterday's range, or traded beyond both sides · it closed beyond
the level (a breakout, not a reclaim) · a 1h close of the day before this
candle is already beyond that level · an earlier candle of the day already
swept that side ·
the sweep goes deeper than `max_depth_atr` × ATR(14, 4h) · the stop distance
is outside [`stop_min_pct`, `stop_max_pct`] · the target/risk ratio is below
`min_ratio`. A card or trade of this agent already open silences it too —
the pilot knows that, not the family.

ONE BASE FOR THE RATIO
----------------------
The estimated entry is the 4h close × (1 + 0.04 %) (short: − 0.04 %), the
price the card shows and the outcome engine fills at. The threshold, the
card's ratio, the entry zone and the replay all measure from it.

THE PLAN, FIXED AT PROPOSAL
---------------------------
Stop: the sweep low − `stop_buffer_atr` × ATR(14, 4h). Target: a market
level, yesterday's high — set by the family, not a setting. Rule exit: a 1h
close back below yesterday's low. Time stop: `max_hours` after the signal.
Card validity: `approval_window_min` minutes, inside an entry zone from
yesterday's low up to the price where the ratio falls to `min_ratio`.

ATR(14, 4h) is the simple mean of the true range of the 14 aggregated 4h
candles closing at the decision.
"""
from __future__ import annotations

from decimal import Decimal

from .family import DEC, FIXED, INT, REPLAY, TYPED, Param, load_examples, validate

FAMILY = "range-reclaim"
VERSION = 1
NAME = "Range reclaim"
JOB = ("Waits for BTC to trade beyond yesterday's range and close back inside "
       "it on a 4-hour candle, then proposes the move back across the range.")
TIMEFRAME = "4h"
DECISION_H = 4
EXITS = {"stop": FIXED, "target": FIXED, "rule_exit": FIXED, "time_stop": FIXED}
#: The series it reads, and the age it accepts at T (§4 of mandate T3): the
#: candle closing at the decision.
SERIES = {"candles": 3600}
EXIT_TEXTS = {"stop": {"long": "Stop", "short": "Stop"},
              "target": {"long": "Target", "short": "Target"},
              "rule_exit": {"long": "Back below yesterday's low",
                            "short": "Back above yesterday's high"},
              "time_stop": {"long": "Time stop", "short": "Time stop"}}
#: The replay is its normal path; a Pine transcription is optional
#: (addendum 1 §3).
DOSSIER_KINDS = (REPLAY, TYPED)
CONFIRM_S = 60
#: Its demonstration: a fixed named scenario committed with the family
#: (addendum 1 §4), run at the version the admin chooses.
SCENARIO = "range-reclaim-2026-06-18"

HOUR, BLOCK, DAY = 3600, 4 * 3600, 86400
ATR_N = 14
LONG, SHORT = 1, -1
#: The engine's adverse entry slippage: the one base of every ratio.
ENTRY_SLIP = Decimal("0.0004")

PARAMS = (
    Param("min_ratio", DEC, "1.5", "1", "5", "× risk", "Minimum target/risk",
          "Silent when yesterday's high pays less than this many times the risk, "
          "measured from the estimated entry."),
    Param("max_depth_atr", DEC, "1", "0.1", "3", "ATR", "Deepest sweep",
          "Silent when the dip below yesterday's low goes deeper than this, in "
          "ATR(14) of the 4-hour candles."),
    Param("stop_buffer_atr", DEC, "0.1", "0", "1", "ATR", "Stop buffer",
          "The stop sits this far below the dip's lowest point, the swing low of "
          "the 4-hour candle."),
    Param("stop_min_pct", DEC, "1", "0.1", "5", "%", "Smallest stop",
          "Silent when the stop is closer than this to the estimated entry."),
    Param("stop_max_pct", DEC, "5", "0.5", "10", "%", "Largest stop",
          "Silent when the stop is farther than this from the estimated entry."),
    Param("max_hours", INT, "48", "4", "96", "hours", "Time stop",
          "Hours after the signal before the trade ends at the next open."),
    Param("approval_window_min", INT, "15", "1", "60", "minutes", "Card validity",
          "Minutes after the signal during which the card can be approved."),
)

MISSING, NO_SWEEP, BOTH, BREAKOUT = "missing_data", "no_sweep", "both_sides", "breakout"
ALREADY_BEYOND, NOT_FIRST, TOO_DEEP = "closed_beyond_today", "not_first_sweep", "too_deep"
STOP_RANGE, RATIO = "stop_range", "ratio"
SILENCES = {
    MISSING: "a candle needed by the rule is missing",
    NO_SWEEP: "yesterday's range was not traded through",
    BOTH: "the candle traded through both sides of yesterday's range",
    BREAKOUT: "it closed beyond the level: a breakout, not a reclaim",
    ALREADY_BEYOND: "an earlier hourly close of the day is already beyond the level",
    NOT_FIRST: "that side of the range was already swept today",
    TOO_DEEP: "the sweep went deeper than allowed",
    STOP_RANGE: "the stop distance is outside the allowed range",
    RATIO: "the target pays less than the minimum target/risk",
}

_Q = Decimal("0.00000001")


def _q(x):
    return str(x.quantize(_Q)) if isinstance(x, Decimal) else x


def check(values: dict) -> list:
    lus, refus = validate(PARAMS, values)
    if refus:
        return refus
    if lus["stop_min_pct"] >= lus["stop_max_pct"]:
        refus.append("stop_min_pct must be below stop_max_pct")
    return refus


def block(candles: dict, volumes: dict, start: int):
    """The 4h candle opening at `start`, from its four 1h candles; `None` if
    one is missing."""
    heures = [start + HOUR * k for k in range(4)]
    if any(t not in candles for t in heures):
        return None
    o = candles[heures[0]][0]
    h = max(candles[t][1] for t in heures)
    l = min(candles[t][2] for t in heures)
    c = candles[heures[-1]][3]
    return o, h, l, c


def atr4(candles, volumes, decision_ts, n=ATR_N):
    """Simple mean of the true range of the `n` 4h candles closing at or
    before `decision_ts`; `None` on a gap."""
    blocs = [block(candles, volumes, decision_ts - BLOCK * k) for k in range(n + 1, 0, -1)]
    if any(b is None for b in blocs):
        return None
    total = Decimal(0)
    for avant, b in zip(blocs, blocs[1:]):
        _o, h, l, _c = b
        total += max(h - l, abs(h - avant[3]), abs(l - avant[3]))
    return total / n


def _silent(code, **facts):
    return {"status": "silent", "why": code, "text": SILENCES[code],
            "facts": {k: _q(v) for k, v in facts.items()}}


def estimated_entry(close, side) -> Decimal:
    return (Decimal(close) * (1 + side * ENTRY_SLIP)).quantize(Decimal("0.01"))


def ratio(target, entry, stop) -> Decimal:
    risque = abs(entry - stop)
    return (target - entry) * (1 if target >= stop else -1) / risque if risque else Decimal(0)


def evaluate(candles: dict, volumes: dict, decision_ts: int, values: dict) -> dict:
    """The family's verdict at `decision_ts`, a 4-hour boundary."""
    if decision_ts % BLOCK:
        raise ValueError(f"decision instant {decision_ts} is not a 4-hour boundary")
    refus = check(values)
    if refus:
        raise ValueError("; ".join(refus))
    p, _r = validate(PARAMS, values)
    debut = decision_ts - BLOCK
    jour = debut - debut % DAY
    bougie = block(candles, volumes, debut)
    hier = [jour - DAY + HOUR * k for k in range(24)]
    if bougie is None or any(t not in candles for t in hier):
        return _silent(MISSING)
    haut = max(candles[t][1] for t in hier)
    bas = min(candles[t][2] for t in hier)
    o, h, l, c = bougie
    sous, dessus = l < bas, h > haut
    if not (sous or dessus):
        return _silent(NO_SWEEP, yesterday_low=bas, yesterday_high=haut)
    if sous and dessus:
        return _silent(BOTH, yesterday_low=bas, yesterday_high=haut)
    side = LONG if sous else SHORT
    niveau, cible = (bas, haut) if side == LONG else (haut, bas)
    extreme = l if side == LONG else h
    faits = {"yesterday_low": bas, "yesterday_high": haut, "level": niveau,
             "sweep": extreme, "close": c}
    au_dela = (lambda x: x < niveau) if side == LONG else (lambda x: x > niveau)
    if au_dela(c):
        return _silent(BREAKOUT, **faits)
    #: The hours of the day BEFORE this 4h candle: none may have closed
    #: beyond the level, and none may have swept it. Inside the candle, an
    #: hourly close beyond the level is part of the sweep it reclaims.
    avant = range(jour, debut, HOUR)
    if any(t not in candles for t in avant):
        return _silent(MISSING)
    if any(au_dela(candles[t][3]) for t in avant):
        return _silent(ALREADY_BEYOND, **faits)
    if any((candles[t][2] < niveau) if side == LONG else (candles[t][1] > niveau)
           for t in avant):
        return _silent(NOT_FIRST, **faits)
    moyenne = atr4(candles, volumes, decision_ts)
    if moyenne is None:
        return _silent(MISSING)
    if abs(niveau - extreme) > p["max_depth_atr"] * moyenne:
        return _silent(TOO_DEEP, atr=moyenne, **faits)
    stop = extreme - side * p["stop_buffer_atr"] * moyenne
    entree = estimated_entry(c, side)
    distance_pct = abs(entree - stop) / entree * 100
    if not p["stop_min_pct"] <= distance_pct <= p["stop_max_pct"]:
        return _silent(STOP_RANGE, stop=stop, risk_pct=distance_pct, **faits)
    r = ratio(cible, entree, stop)
    if r < p["min_ratio"]:
        return _silent(RATIO, ratio=r.quantize(Decimal("0.01")), estimated_entry=entree,
                       stop=stop, target=cible, **faits)
    #: The zone's far bound: the MID at which the estimated entry pays
    #: exactly `min_ratio` — the same base as the threshold above.
    bord = (cible + p["min_ratio"] * stop) / (1 + p["min_ratio"]) / (1 + side * ENTRY_SLIP)
    zone = (niveau, bord) if side == LONG else (bord, niveau)
    faits.update(atr=moyenne, stop=stop, target=cible, estimated_entry=entree,
                 ratio=r.quantize(Decimal("0.01")), risk_pct=distance_pct)
    plan = {"side": side, "close_ref": _q(c), "stop": _q(stop), "target": _q(cible),
            "rule_exit_level": _q(niveau),
            "time_stop_ts": decision_ts + p["max_hours"] * HOUR,
            "zone_low": _q(zone[0]), "zone_high": _q(zone[1]),
            "expires": decision_ts + p["approval_window_min"] * 60,
            "t_signal": decision_ts}
    return {"status": "setup", "side": side,
            "facts": {k: _q(v) for k, v in faits.items()}, "plan": plan}


def in_zone(plan: dict, price) -> bool:
    prix = Decimal(str(price))
    return Decimal(plan["zone_low"]) <= prix <= Decimal(plan["zone_high"])


def zone_exit_reason(plan: dict, price) -> "str | None":
    prix = Decimal(str(price))
    rate = (prix < Decimal(plan["zone_low"]) if plan["side"] == LONG
            else prix > Decimal(plan["zone_high"]))
    if rate:
        return ("price back below yesterday's low" if plan["side"] == LONG
                else "price back above yesterday's high")
    if not in_zone(plan, prix):
        return "price left the entry zone"
    return None


def describe(facts: dict, side: int, *, price, clock) -> list:
    """WHY NOW, in three parts: the trigger fact with its numbers, the
    thesis, the trade's invalidation after entry (mandate §1, Messages)."""
    if side == LONG:
        return [
            f"BTC traded below yesterday's low ({price(facts['level'])}) down to "
            f"{price(facts['sweep'])}, and the 4-hour candle closed back above it "
            f"at {price(facts['close'])}.",
            f"The move back into yesterday's range can continue up to yesterday's "
            f"high, {price(facts['target'])}.",
            f"Invalidated after entry by an hourly close back below "
            f"{price(facts['level'])}.",
        ]
    return [
        f"BTC traded above yesterday's high ({price(facts['level'])}) up to "
        f"{price(facts['sweep'])}, and the 4-hour candle closed back below it at "
        f"{price(facts['close'])}.",
        f"The move back into yesterday's range can continue down to yesterday's "
        f"low, {price(facts['target'])}.",
        f"Invalidated after entry by an hourly close back above "
        f"{price(facts['level'])}.",
    ]


def reading(side: int) -> str:
    """No separate reading: the thesis is part of Why now."""
    return ""


def rule_text(values: dict) -> list:
    v = {k: str(x) for k, x in values.items()}
    return [
        "Every 4 hours (00:00, 04:00 … UTC), on the 4-hour candle that just closed:",
        "if it traded below yesterday's low and closed back above it — the first "
        "such sweep of the day, with no earlier hourly close of the day below "
        "that low — "
        f"and the dip is no deeper than {v['max_depth_atr']} ATR,",
        f"then propose a long: stop {v['stop_buffer_atr']} ATR under the dip, "
        f"target yesterday's high, valid {v['approval_window_min']} minutes, ended "
        f"by an hourly close back below yesterday's low or after {v['max_hours']} hours;",
        f"else stay silent — also when the target pays less than {v['min_ratio']} "
        f"× the risk from the estimated entry, or the stop is not between "
        f"{v['stop_min_pct']} % and {v['stop_max_pct']} % away.",
        "The short mirrors it at yesterday's high.",
    ]


EXAMPLES = load_examples(FAMILY)


def declaration() -> dict:
    return {"family": FAMILY, "version": VERSION, "name": NAME, "job": JOB,
            "timeframe": TIMEFRAME, "decision_h": DECISION_H,
            "exits": dict(EXITS), "confirm_s": CONFIRM_S,
            "params": [p.__dict__ for p in PARAMS], "silences": dict(SILENCES)}
