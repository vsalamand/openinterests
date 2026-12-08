"""AN ORDER'S SIZE AND PRICES — the size rule and every representable price an order is sent at (beta Mainnet mandate
rev. 3, §10.3 step 4: « les tailles et prix y viennent de `testnet.py` »; moved without a change from
`execution/testnet.py`, whose texts and results stay there).

THE SIZE: the profile's risk AT THE ORDER'S LIMIT — `risk / (limit − stop)`, rounded down to the contract's size step,
worth at most the allocated capital (Profile › Capital and risk). A fill lower in the zone risks less; the order can
never risk more.

THE PRICES: the plan's limit, its Target and its stop, each representable on the contract and rounded on the side that
never gives the order a worse price than the plan allows; the entry's IOC limit a little beyond the book read.

Pure: no network, no clock, no key. `execution/trader.py` reads, sends and writes.
"""
from __future__ import annotations

from decimal import ROUND_FLOOR, Decimal

from openinterests.execution.l4.intention import BUY, SELL, representable_price
from openinterests.simulation.model import fmt_cash

D = Decimal
#: HYPERLIQUID'S MINIMUM ORDER VALUE (documented, class A): an order worth
#: less is rejected, so a fiche or a Target sale under it is never built.
MIN_NOTIONAL_USD = D(10)
#: THE SIZE RULE'S OWN REFUSALS, IN ITS WORDS (`size_at`, `target_share`): no size the order could send. An amount, never
#: signed (scene S-A, 2026-11-19: « Hyperliquid's +$10.00 minimum »)
UNDER_MINIMUM = f"worth under Hyperliquid's {fmt_cash(MIN_NOTIONAL_USD)} minimum"
ROUNDS_TO_ZERO = "rounds to zero on this contract"


def unsized(why) -> bool:
    """Whether `why` is the size rule's refusal (`size_at`): under Hyperliquid's minimum, or rounding to zero."""
    return str(why or "").endswith((UNDER_MINIMUM, ROUNDS_TO_ZERO))
#: THE SHARE SOLD AT THE TARGET, the reference follow's own constant: the whole
#: position since 2026-10-07 (Vincent: « tout vendre à la Target »).
TARGET_SHARE = D(1)
def _step(sz_decimals: int) -> D:
    return D(1).scaleb(-int(sz_decimals))


def floor_size(qty: D, sz_decimals: int) -> D:
    """A size on the contract's step, never above `qty`."""
    return D(qty).quantize(_step(sz_decimals), rounding=ROUND_FLOOR)


def is_short(plan: dict) -> bool:
    """A short plan (execution mandate lot 5): only a recommendation says so; Momentum's are long."""
    return plan.get("direction") == "short"


def max_price(fiche: dict, sz_decimals: int) -> "float | None":
    """The plan's maximum price, representable, rounded DOWN: the order's
    limit never exceeds the price the plan allows. A SHORT's is its MINIMUM
    sell price, rounded UP: never sold below the price the plan allows."""
    return representable_price(float(fiche["entry_window"]["max_price"]),
                               side=SELL if is_short(fiche) else BUY,
                               sz_decimals=sz_decimals, ecart=D(0))


def target_price(fiche: dict, sz_decimals: int) -> "float | None":
    """The Target, representable, rounded UP for a sale: never sold below it; a
    SHORT's buy-back rounded DOWN: never bought back above it."""
    t = fiche.get("target")
    if not t:
        return None
    return representable_price(float(t["price"]), side=BUY if is_short(fiche) else SELL,
                               sz_decimals=sz_decimals, ecart=D(0))


def stop_price(level, sz_decimals: int, *, short: bool = False) -> "float | None":
    """A stop level, representable, rounded UP for a long's protective sale:
    never below the level the rules set; a SHORT's protective buy rounded
    DOWN: never above it."""
    return representable_price(float(level), side=BUY if short else SELL, sz_decimals=sz_decimals,
                               ecart=D(0))


#: THE SIZE RULE (Vincent, 2026-10-04, review 1dda0be): the size is computed
#: at the IOC limit really sent — the Testnet ask read when the order leaves,
#: to the tick, never above the buy limit — the profile's risk (`size_at`)
#: between that limit and the stop, rounded down; at most the ALLOCATED
#: capital in value (Vincent, 2026-10-13). No default fraction (M1b): the
#: strategy's own, capped by the Profile's max. Risk and RR are recomputed on the fill.


def order_limit(ask, sz_decimals: int) -> "float | None":
    """The ask read, rounded UP to the price tick: above the buy limit, no order."""
    return representable_price(float(ask), side=SELL, sz_decimals=sz_decimals, ecart=D(0))


#: THE ENTRY'S ROOM OVER THE ASK (Vincent, 2026-10-07): an IOC at the exact ask read
#: found nothing when the book moved a tick while it left (AVAX #24).
ENTRY_MARGIN = D("0.002")


def entry_limit(ask, sz_decimals: int, buy_limit) -> "float | None":
    """The IOC limit sent: 0.2 % over the ask read, rounded DOWN to the tick, never
    above the plan's buy limit — the order still buys at the best price offered."""
    above = representable_price(float(ask), side=BUY, sz_decimals=sz_decimals, ecart=ENTRY_MARGIN)
    return None if above is None else min(above, float(buy_limit))


def short_order_limit(bid, sz_decimals: int) -> "float | None":
    """A SHORT's: the bid read, rounded DOWN to the tick: under the minimum sell price, no order."""
    return representable_price(float(bid), side=BUY, sz_decimals=sz_decimals, ecart=D(0))


def short_entry_limit(bid, sz_decimals: int, sell_limit) -> "float | None":
    """A SHORT's IOC limit: 0.2 % under the bid read, rounded UP to the tick, never under the
    plan's minimum sell price — it still sells at the best price bid."""
    below = representable_price(float(bid), side=SELL, sz_decimals=sz_decimals, ecart=ENTRY_MARGIN)
    return None if below is None else max(below, float(sell_limit))


def size_at(plan: dict, limit, sz_decimals: int) -> "tuple[D | None, str]":
    """`(size, "")` at the order's limit, or `(None, why)`: the profile's risk
    between the limit and the stop, rounded down, worth at most the ALLOCATED
    capital the risk was read with."""
    if plan.get("initial_stop") in (None, ""):
        return _typed_size(plan, D(str(limit)), sz_decimals)
    limit, stop = D(str(limit)), D(plan["initial_stop"])
    short = is_short(plan)
    if (limit >= stop) if short else (limit <= stop):
        return None, f"the price is not {'below' if short else 'above'} the stop {plan['initial_stop']}"
    #: THE RISK IN DOLLARS (Vincent, 2026-10-12): the smaller of the strategy's — its risk fraction (1 % for a
    #: Momentum plan) of the ALLOCATED capital — and the profile's max, read when the order's figures are
    #: computed (`profile.attach`); none read, no size — never a default figure
    budget = plan.get("risk_budget")
    if not budget:
        return None, plan.get("risk_unset") or "Allocated capital not set"
    risk = D(str(budget["usd"]))
    if plan.get("forced_qty"):
        return _forced_size(plan, budget, limit, stop, sz_decimals)
    #: THE POSITION'S VALUE IS CAPPED AT THE ALLOCATED CAPITAL (Vincent, 2026-10-13; swing product mandate §0bis
    #: point 4): read with the risk, at the same moment — no longer the reference capital, never a fallback
    sizes = [risk / abs(limit - stop)]
    #: THE POSITION'S VALUE IS CAPPED AT THE ALLOCATED CAPITAL (Vincent, 2026-10-13; swing product mandate §0bis
    #: point 4): read with the risk, at the same moment — no longer the reference capital, never a fallback. A MANUAL
    #: TRADE WITHOUT ONE (R6 §2.2, Vincent 2026-11-10: never blocked by a profile not complete) has no value cap: the
    #: free margin bounds it at the send (`margin.choose`)
    capital = allocated(plan)
    if capital is not None:
        sizes.append(capital / limit)
    #: THE SMALLEST OF THE SIZES, EACH POSITION ALONE (R6 §2.2): the max loss at the stop, the capital, and the
    #: targeted daily move over the asset's daily move in dollars — when the drawdown is set and the volatility read
    #: (Vincent, 2026-11-10: a volatility not read never blocks the trade); a risk forced for this trade sizes by the
    #: stop and the capital alone (`profile.attach`)
    vol = plan.get("vol_1d")
    if not budget.get("forced") and budget.get("daily_target_usd") and vol is not None and D(str(vol)) > 0:
        sizes.append(D(str(budget["daily_target_usd"])) / (limit * D(str(vol))))
    size = min(floor_size(x, sz_decimals) for x in sizes)
    if size <= 0:
        return None, f"the size at ${risk:,.2f} risk {ROUNDS_TO_ZERO}"
    if size * limit < MIN_NOTIONAL_USD:
        return None, f"the size at ${risk:,.2f} risk is {UNDER_MINIMUM}"
    return size, ""


#: THE NAMES OF `size_at`'S BOUNDS, said by the ticket's size gauge (framing 88, C15: « 100%: max loss $50.00 at this
#: stop », « 100%: trading capital $996 »)
BY_RISK, BY_CAPITAL, BY_DAILY = "max loss", "trading capital", "daily target"


def _bounds(plan: dict, budget: dict, limit: D, stop: D) -> list:
    """`size_at`'S SIZES BEFORE ROUNDING, each with its name, in its order — the risk at the stop, the capital, the daily
    move —, read as `size_at` reads them, for the label only (framing 88, C15: the gauge names the bound its 100 % is);
    the size itself is always `size_at`'s."""
    sizes = [(D(str(budget["usd"])) / abs(limit - stop), BY_RISK)]
    capital = allocated(plan)
    if capital is not None:
        sizes.append((capital / limit, BY_CAPITAL))
    daily_vol = plan.get("vol_1d")
    if not budget.get("forced") and budget.get("daily_target_usd") and daily_vol is not None and D(str(daily_vol)) > 0:
        sizes.append((D(str(budget["daily_target_usd"])) / (limit * D(str(daily_vol))), BY_DAILY))
    return sizes


def size_by(plan: dict, limit, sz_decimals: int) -> "tuple[D | None, str]":
    """`(size, by)`: `size_at`'s size at `limit` and the name of the bound it is (`BY_RISK`, `BY_CAPITAL`, `BY_DAILY`),
    the first in `_bounds`' order on a tie; `(None, why)` as `size_at` refuses. A plan with a stop and no size forced
    only — anything else, `size_at`'s own answer and no name."""
    size, why = size_at(plan, limit, sz_decimals)
    if size is None or plan.get("initial_stop") in (None, "") or plan.get("forced_qty"):
        return size, why
    lim = D(str(limit))
    named = [(floor_size(x, sz_decimals), by) for x, by in _bounds(plan, plan["risk_budget"], lim,
                                                                    D(plan["initial_stop"]))]
    return size, next((by for x, by in named if x == size), BY_RISK)


def _forced_size(plan: dict, budget: dict, limit: D, stop: D, sz_decimals: int) -> "tuple[D | None, str]":
    """A SIZE TYPED FOR THIS TRADE (Vincent, 2026-11-19: « Il faudrait pouvoir définir la size »), at every quote: its risk
    forced to the size × the distance from this limit to the stop (R6 §2.2) — at most the max loss per trade when set
    (§2.1), its value at most the trading capital —, refused above either, never a smaller size in silence; the size
    itself, on the contract's step."""
    from openinterests.account.profile import money
    size = floor_size(D(str(plan["forced_qty"])), sz_decimals)
    risk = size * abs(limit - stop)
    if budget.get("max_usd") is not None and risk > D(str(budget["max_usd"])):
        return None, f"Max {money(budget['max_usd'])}"
    capital = allocated(plan)
    if capital is not None and size * limit > capital:
        return None, f"Max {money(capital)}"
    if size <= 0:
        return None, f"the size at ${risk:,.2f} risk {ROUNDS_TO_ZERO}"
    if limit * size < MIN_NOTIONAL_USD:
        return None, f"the size at ${risk:,.2f} risk is {UNDER_MINIMUM}"
    return size, ""


#: A TRADE WITHOUT A STOP AND NO SIZE TYPED (framing 74, lot 4B; R8 §2.1 proposed: « sans taille tapée, aucun ordre »)
NO_SIZE = "Set a size"


def _typed_size(plan: dict, limit: D, sz_decimals: int) -> "tuple[D | None, str]":
    """A MANUAL TRADE WITHOUT A STOP (framing 74, lot 4B; capital contract R8 §2.2 proposed): the size the user typed, on
    the contract's step — at most the trading capital divided by the price when it is set (refused above it, « Max $x »,
    never a smaller size in silence), never under Hyperliquid's minimum; no max loss, no daily move: there is no loss at a
    stop to bound. Under R7 there is no such trade: refused."""
    from .revision import stop_optional
    if not stop_optional():
        return None, "the stop is not set"
    if not plan.get("forced_qty"):
        return None, NO_SIZE
    from openinterests.account.profile import money
    size = floor_size(D(str(plan["forced_qty"])), sz_decimals)
    capital = allocated(plan) if plan.get("risk_budget") else None
    if capital is not None and limit * size > capital:
        return None, f"Max {money(capital)}"
    if size <= 0:
        return None, f"the size typed {ROUNDS_TO_ZERO}"
    if MIN_NOTIONAL_USD > size * limit:
        return None, f"the size typed is {UNDER_MINIMUM}"
    return size, ""


def size_for(fiche: dict, sz_decimals: int) -> "tuple[D | None, str]":
    """`(size, "")`, or `(None, why)`: the size at the buy limit — the
    smallest the rule can give, so the plan is executable at any limit."""
    limit = max_price(fiche, sz_decimals)
    if limit is None:
        return None, "the buy limit is not representable on this contract"
    return size_at(fiche, limit, sz_decimals)


def allocated(plan: dict) -> "D | None":
    """THE PER-POSITION VALUE CAP (Vincent, 2026-10-13): the allocated capital the plan's risk was read with
    (`profile.attach`); None for a manual trade sized without one (R6 §2.2)."""
    got = plan["risk_budget"].get("allocated_usd")
    return None if got is None else D(str(got))


def quantity_cap(plan: dict, sz_decimals: int) -> D:
    """The most any order of this plan can buy: the allocated capital's
    worth at the stop — above every size the rule gives at a limit over the
    stop, on that allocated capital. The sealed fiche binds it."""
    capital = allocated(plan)
    if capital is None or plan.get("initial_stop") in (None, ""):
        #: A MANUAL TRADE WITHOUT A STOP (lot 4B): its size typed, as `size_at` bounds it — the cap is that size
        #: A MANUAL TRADE WITHOUT A TRADING CAPITAL (R6 §2.2): the size its risk gives at the price it was prepared
        #: at — a market's limit lies beyond it, farther from the stop; a book moved toward the stop asks Confirm again
        got, _why = size_at(plan, plan["execution"]["suggested"]["entry_price"], sz_decimals)
        return got if got is not None else D(0)
    #: a SHORT's: the capital's worth at its minimum sell price (above every size the rule gives there)
    basis = D(plan["entry_window"]["max_price"]) if is_short(plan) else D(plan["initial_stop"])
    return floor_size(capital / basis, sz_decimals)


def target_share(filled: D, fiche: dict, sz_decimals: int) -> "tuple[D | None, str]":
    """`(size, "")` of the Target sale for a filled quantity, or `(None, why)`."""
    price = target_price(fiche, sz_decimals)
    if price is None:
        return None, "the plan has no Target"
    share = floor_size(D(filled) * TARGET_SHARE, sz_decimals)
    if share <= 0 or share * D(str(price)) < MIN_NOTIONAL_USD:
        return None, f"the position is {UNDER_MINIMUM}"
    return share, ""

