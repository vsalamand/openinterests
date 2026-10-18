"""THE GESTURES ON A POSITION (swing trader experience mandate §1, §2 lot 4, D2): their checks and their figures — one
definition for the page's sheet, which shows them before Confirm, and for the trader, which checks them again before
anything is sent.

- MOVE STOP, both ways: the new stop on its side of the price now; a stop moved away from the entry bounds the loss it
  would leave FROM THE ENTRY — max(0, −side × quantity × (new stop − entry)) — by the risk per trade the order used
  (`risk_budget.usd`): zero while the stop protects a gain, never the distance from the price now, never
  |entry − stop|. The R stays on the initial stop.

Pure functions: no read, no order."""
from __future__ import annotations

from decimal import Decimal as D

#: THE REGISTER OF THE GESTURES ASKED ON THE PAGE, beside the close requests: the trader reads it
REQUESTS = "position-requests.jsonl"
STOP_MOVE = "stop_move_requested"
TARGET_MOVE = "target_move_requested"
REDUCE = "reduce_requested"
#: REDUCE BY QUARTERS (D2)
FRACTIONS = ("0.25", "0.5", "0.75")


def _side(short: bool) -> D:
    return D(-1) if short else D(1)


def stop_refusal(*, short: bool, qty, entry, new, mark, max_loss) -> "str | None":
    """Why the stop cannot be moved to `new`, or None: beyond the price now; or a loss from the entry above the risk
    per trade."""
    qty, entry, new = abs(D(str(qty))), D(str(entry)), D(str(new))
    if mark is not None and ((new <= D(str(mark))) if short else (new >= D(str(mark)))):
        return f"a stop at {new} is on the wrong side of the price now {D(str(mark))}"
    loss = max(D(0), -_side(short) * qty * (new - entry))
    if loss > D(str(max_loss)):
        return f"a stop at {new} could lose ${loss:.2f} from the entry — more than the ${D(str(max_loss)):.2f} risked per trade"
    return None


def target_refusal(*, short: bool, new, mark) -> "str | None":
    """Why the Target cannot be moved to `new`, or None: a Target on the wrong side of the price would sell at once."""
    new = D(str(new))
    if mark is not None and ((new >= D(str(mark))) if short else (new <= D(str(mark)))):
        return f"a Target at {new} is on the wrong side of the price now {D(str(mark))}"
    return None


def at_the_stops(state: dict, orders: list) -> D:
    """« AT THE STOPS » (§1), from Hyperliquid's own reads — `clearinghouseState` and `frontendOpenOrders` —: the signed
    sum side × quantity × (stop − entry) over the positions whose stop RESTS (a reduce-only trigger; the one covering the
    most if several); a position without one adds nothing (Positions names it apart)."""
    stops = {}
    for o in orders:
        if o.get("isTrigger") and o.get("reduceOnly"):
            stops.setdefault(o["coin"], []).append(o)
    total = D(0)
    for row in state.get("assetPositions") or ():
        p = row["position"]
        xs = stops.get(p["coin"])
        if xs:
            stop = D(str(max(xs, key=lambda x: D(str(x["sz"])))["triggerPx"]))
            total += D(str(p["szi"])) * (stop - D(str(p["entryPx"])))
    return total


def this_trade(*, short: bool, qty, limit, stop) -> D:
    """This trade at its stop, from its limit: side × quantity × (stop − limit) — negative while the stop is on its side."""
    return _side(short) * abs(D(str(qty))) * (D(str(stop)) - D(str(limit)))


def stop_after(*, short: bool, qty, entry, new, mark, initial_risk) -> dict:
    """The sheet's figures (§1): « At the stop after » signed from the entry, the loss from the entry the new stop could
    leave, « To the stop after » from the price now, and the R the initial risk keeps."""
    side, qty, entry, new = _side(short), abs(D(str(qty))), D(str(entry)), D(str(new))
    at = side * qty * (new - entry)
    return {"at_stop_after": at, "loss": max(D(0), -at),
            "to_stop_after": None if mark is None else side * qty * (new - D(str(mark))),
            "initial_risk": D(str(initial_risk))}
