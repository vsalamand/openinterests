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
#: AN ORDER ON THE BOOK MODIFIED (manual trade mandate §0decies): its new limit, stop or Target, and the size the page
#: computed at them — checked again by the trader before anything is sent
ORDER_MODIFY = "order_modify_requested"
#: REDUCE BY QUARTERS (D2)
FRACTIONS = ("0.25", "0.5", "0.75")


def _px(x) -> str:
    """A price as every surface writes it (manual trade mandate §0septies.1)."""
    from openinterests.app.ui import price_text
    return price_text(D(str(x)))


def _side(short: bool) -> D:
    return D(-1) if short else D(1)


def stop_refusal(*, short: bool, qty, entry, new, mark, max_loss) -> "str | None":
    """Why the stop cannot be moved to `new`, or None: beyond the price now; or a loss from the entry above the risk
    per trade."""
    qty, entry, new = abs(D(str(qty))), D(str(entry)), D(str(new))
    if mark is not None and ((new <= D(str(mark))) if short else (new >= D(str(mark)))):
        #: A REFUSAL'S REASON, SHORT (Vincent, 2026-10-18): the figures are the sheet's rows
        return f"wrong side of the price {_px(mark)}"
    loss = max(D(0), -_side(short) * qty * (new - entry))
    if loss > D(str(max_loss)):
        return f"over the ${D(str(max_loss)):.2f} risk per trade"
    return None


def target_refusal(*, short: bool, new, mark) -> "str | None":
    """Why the Target cannot be moved to `new`, or None: a Target on the wrong side of the price would sell at once."""
    new = D(str(new))
    if mark is not None and ((new >= D(str(mark))) if short else (new <= D(str(mark)))):
        return f"wrong side of the price {_px(mark)}"
    return None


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


#: A LIMIT ENTRY ON THE WRONG SIDE OF THE PRICE (Mainnet, 2026-11-25: an AAVE short at 90.0 with AAVE at 90.74, a BTC long
#: at 59 000 with BTC at 57 900 — each sent `Gtc`, each filled at once as a taker while the trader believed he waited for
#: his price). Vincent, that day: « il faut refuser un limit buy s'il ne correspond à ce qui est voulu par le user »
BUY_ABOVE = "A buy limit sits below the price."
SELL_UNDER = "A sell limit sits above the price."


def limit_refusal(*, short: bool, limit, price) -> "str | None":
    """Why a limit entry cannot rest at `limit`, or None: at or past `price` — for a buy the best ask, for a sell the best
    bid (« Modify order »: the mid it has always judged on) — it would fill at once, a taker's market entry. Never an
    exit's, a protection's or a market entry's check."""
    limit, price = D(str(limit)), D(str(price))
    if short:
        return SELL_UNDER if limit <= price else None
    return BUY_ABOVE if limit >= price else None
