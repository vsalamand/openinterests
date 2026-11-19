"""WHAT THE SCREEN SAYS OF A PROTECTION — trading plan, lot L5; beta Mainnet mandate rev. 3 §6.5.

Read at Hyperliquid, never deduced. A stop is ACTIVE when it is the position's own (`isPositionTpsl`) for a position
held, or an order of its own once no entry rests on its market (an attached stop whose limit filled); WAITING when it is
the position's own while flat, or attached to an entry still resting — the feasibility found such a stop sold nothing
while its limit was incomplete (`faisabilite/BILAN-FINAL.md`). A waiting stop protects nothing: the position it would
cover is « Not protected », its gesture « Set stop ». TRIGGERED is the stop's own order as Hyperliquid states it by its
cloid (`orderStatus`: triggered or filled), the quantity it sold read on that order's own fills."""
from __future__ import annotations

from decimal import Decimal as D

ACTIVE, WAITING = "active", "waiting"
#: AN ORDER HYPERLIQUID STATES TRIGGERED: its trigger reached, its market order sent — filled, in all or in part
FIRED = ("triggered", "filled")


def is_stop(o: dict) -> bool:
    """A STOP RESTING, as Hyperliquid lists it: a reduce-only trigger of the « Stop » kind."""
    return bool(o.get("isTrigger") and o.get("reduceOnly") and str(o.get("orderType", "")).startswith("Stop"))


def state(o: dict, held, book) -> str:
    """A stop's state on its market: `held` the position's signed size, `book` the account's open orders."""
    if o.get("isPositionTpsl"):
        return ACTIVE if held else WAITING
    entering = any(x.get("coin") == o.get("coin") and not x.get("reduceOnly") for x in book)
    return WAITING if entering else ACTIVE


def stops(coin: str, held, book) -> list:
    """THE STOPS THAT PROTECT the position on `coin` — active, as Hyperliquid lists them; none flat."""
    return [o for o in book if o.get("coin") == coin and is_stop(o) and held and state(o, held, book) == ACTIVE]


def exited(status, fills) -> "tuple[D, D, int] | None":
    """A STOP TRIGGERED: `(sold, of, oid)` — what its own fills sold, of the size it was triggered for — from its order
    read by its cloid (`orderStatus`) and the account's fills; None while it is not stated triggered."""
    got = (status or {}).get("order") if isinstance(status, dict) else None
    if not isinstance(got, dict) or got.get("status") not in FIRED:
        return None
    order = got.get("order") or {}
    oid = order.get("oid")
    sold = sum((D(str(f["sz"])) for f in fills or () if f.get("oid") == oid), D(0))
    return sold, max(D(str(order.get("origSz") or 0)), sold), oid
