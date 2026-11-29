"""THE RR OF AN ORDER AT A PRICE, AND A STRATEGY'S MINIMUM AT ENTRY (Vincent, 2026-10-16).

`rr_at`: to the plan's Target over to its stop, both sides — the maths of the RR every screen shows (`ui.rr_now`
rounds it to one decimal). `rr_refusal`: the one rule for every strategy whose version sets `risk.min_rr_at_entry`
(carried on the plan as `min_rr_at_entry`; absent, no control): an RR under it, compared BEFORE ANY ROUNDING, refuses
— at the price a surface reads, and at the quote's exact limit, the price the order is sent at. No threshold lives
here: the minimum is the strategy's own. Imports nothing: the order path reads it, never a renderer."""
from __future__ import annotations

from decimal import ROUND_DOWN, Decimal as D

FIELD = "min_rr_at_entry"
_SAID = " under this strategy's minimum "


def rr_at(plan: dict, price) -> "D | None":
    """The RR of an order at `price`, unrounded; None once the price has crossed the stop (at or under a long's, at or
    above a short's) — AND NONE FOR A TRADE WITHOUT ITS STOP OR ITS TARGET (framing 74, lot 4: « — »)."""
    if not plan.get("initial_stop") or not (plan.get("target") or {}).get("price"):
        return None
    price, stop, target = D(str(price)), D(str(plan["initial_stop"])), D(str(plan["target"]["price"]))
    short = plan.get("direction") == "short"
    gain, loss = (price - target, stop - price) if short else (target - price, price - stop)
    if loss <= 0:
        return None
    return gain / loss


def rr_refusal(plan: dict, price) -> "str | None":
    """« RR 0.58 under this strategy's minimum 0.6 » when the RR at `price` is under the plan's minimum, else None: no
    minimum, no control; past the stop, the stop's own refusal decides. The RR is said to TWO decimals, CUT (Vincent,
    2026-10-16) — 0.589 reads 0.58, 1.995 reads 1.99, never the 2.00 it would round to; the RR the screens show keeps
    its own rounding."""
    minimum = plan.get(FIELD)
    if minimum in (None, ""):
        return None
    rr = rr_at(plan, price)
    if rr is None or rr >= D(str(minimum)):
        return None
    return f"RR {rr.quantize(D('0.01'), rounding=ROUND_DOWN)}{_SAID}{format(D(str(minimum)).normalize(), 'f')}"


def is_rr_refusal(text) -> bool:
    """Whether `text` is `rr_refusal`'s own sentence (the page says it as it is, never lower-cased)."""
    return isinstance(text, str) and text.startswith("RR ") and _SAID in text
