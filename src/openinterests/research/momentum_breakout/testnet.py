"""MOMENTUM BREAKOUT ON HYPERLIQUID TESTNET — the trade an approval executes.

Vincent, 2026-10-02: the MVP executes on Hyperliquid Testnet, a GO distinct
from any move to Mainnet. The recommendation stays computed on Mainnet data;
the order, its fills and its result are Testnet's, and never presented as
anything else.

THE ENTRY IS AT CONFIRM. « Approve » prepares the decision, « Confirm »
authorizes ONE limit order, immediately executable (IOC), at the plan's
maximum price; whatever is not filled at once is cancelled. No crossing of
the entry level is required. Only the real fill sets the entry, the size
and the risk taken.

ONE ACTIVE TRADE PER CONTRACT AND ACCOUNT. Before anything is sent the
contract must hold no position, no live order and no order whose outcome
is still uncertain, on the Testnet account and in the execution journal;
otherwise nothing is sent and the reason is said. Once the exit and every
order are confirmed, a new trade on the contract is possible at once.

THE SIZE: the profile's risk AT THE ORDER'S LIMIT — `risk / (limit − stop)`,
rounded down to the contract's size step, worth at most the allocated
capital (Profile › Capital and risk). A fill lower in the zone risks less;
the order can never risk more.

Pure: no network, no clock, no key. `trader.py` reads, sends and writes.
"""
from __future__ import annotations

from decimal import ROUND_FLOOR, Decimal

from openinterests.research.machine.l4.intention import (BUY, SELL, representable_price,
                                                         sealed)
from openinterests.research.paper.model import fmt_cash, fmt_usd, label, local_time
from openinterests.research.paper.telegram_text import _b, esc

from . import entry_rr
from . import intention as l4
from . import record as rec
from . import telegram as tg


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.research.momentum_breakout import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.research.momentum_breakout import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.research.momentum_breakout import network
    return network.prefix()

D = Decimal


def venue() -> str:
    """WHERE AN EXECUTION TAKES PLACE, frozen on its declaration (Vincent, 2026-09-30): the circuit's network
    (Mainnet readiness plan, M1) — « Hyperliquid Testnet » or « Hyperliquid Mainnet », both in `record.VENUES`."""
    from . import network
    return f"Hyperliquid {network.label(network.current())}"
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
#: A CONFIRMATION SEEN LATER THAN THIS sends nothing: the decision was made
#: on a price that is no longer the one the order would meet.
CONFIRM_TO_SEND_S = 60
#: THE RULE BETWEEN COMPETING RECOMMENDATIONS, named wherever an order is refused for it (Vincent, 2026-10-14)
ONE_PER_MARKET = "one trade per market"
#: WHY A TRADE ENDS, in the words of the messages.
EXIT_WORDS = {"stop": "Stop", "target": "Target", "trailing stop": "Trailing stop",
              "stop crossed before protection": "Stop crossed before the protection",
              "liquidation too close": "Liquidation too close",            # Vincent, 2026-10-12
              "cross margin": "Cross margin",
              "closed by you": "Closed by you",
              #: THE RULE AFTER THE FILL (lot 6b): visible, awaiting UX-1
              "thesis exit": "Thesis exit", "time exit": "Time exit"}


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


def _forced_size(plan: dict, budget: dict, limit: D, stop: D, sz_decimals: int) -> "tuple[D | None, str]":
    """A SIZE TYPED FOR THIS TRADE (Vincent, 2026-11-19: « Il faudrait pouvoir définir la size »), at every quote: its risk
    forced to the size × the distance from this limit to the stop (R6 §2.2) — at most the max loss per trade when set
    (§2.1), its value at most the trading capital —, refused above either, never a smaller size in silence; the size
    itself, on the contract's step."""
    from .profile import money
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
    if capital is None:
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


def fiche_for(plan: dict, number: int, now_ts: int, *, account: str, sz_decimals: int,
              page_url=None) -> "tuple[dict | None, str]":
    """The sealed L4 fiche of a Testnet order for this plan, or `(None, why)`.
    The plan-facing fields are the paper fiche's, so the cards and the
    registry read it the same way; the order fields bind the exact order."""
    if plan.get("entry_window") is None:
        return None, "only a rules-v3 plan is executed on Testnet"
    size, reason = size_for(plan, sz_decimals)
    if size is None:
        return None, reason
    limit = max_price(plan, sz_decimals)
    cap = quantity_cap(plan, sz_decimals)
    risk = D(str(plan["risk_budget"]["usd"]))
    base = l4.fiche_for(plan, number, now_ts, page_url=page_url)
    fiche = dict(base, hash="")
    t = plan.get("target")
    fiche.update({
        "account": account, "network": _network(),
        #: THE FICHE SEALS CAPS (2026-10-04): the order is sent within them,
        #: at the Testnet ask read when it leaves (`dans_les_plafonds`).
        "order_type": "limit IOC 0.2 % over the Testnet ask read when the order leaves, at "
                      f"most the buy limit; sized at ${risk:,.2f} risk ({plan['risk_budget']['basis']}) at that "
                      "limit; any quantity not filled at once is cancelled",
        "limit_px": limit, "quantity": float(cap),
        "notional_estimate": f"at most {fmt_usd(allocated(plan))}",
        "risk_to_stop": str(risk),
        "exposure_after": f"at most {cap} {plan['instrument']} long, on Testnet",
        "expected_return": ("the position sold at the Target " + t["price"] if t else "no Target")
                           + ", or it exits at the stop",
        "fees": "Hyperliquid Testnet taker fee on each fill, read from the fills",
        "stop_rule": f"{plan['initial_stop']} · a stop order is placed on Testnet as soon "
                     f"as any quantity is filled, sized to the position",
        "unbounded_residual": "Testnet funds — no real capital",
    })
    return sealed(fiche), ""


def _network() -> str:
    from . import network
    return network.current()


def is_testnet(proposee) -> bool:
    """A Momentum plan's order on the circuit's network. A former Momentum plan executes on Testnet only (Mainnet
    readiness plan, M1: only a recommendation is an order on Mainnet)."""
    from . import network
    return isinstance(proposee, dict) and proposee.get("network") == network.TESTNET == _network() \
        and tg.is_momentum(proposee)


# -- one active trade per contract and account ------------------------------------------

def why_no_trade(*, plan: dict, mark, positions: list, open_orders: list,
                 undetermined: bool, in_flight: list, listed: bool = True, mainnet=None,
                 divergence=None, numbers: "dict | None" = None) -> "str | None":
    """Why nothing is sent now for this plan on Testnet, or None. `mark` is
    the Testnet mark price read now (or None); `positions` and `open_orders`
    the Testnet account's, read now; `undetermined` and `in_flight` the
    execution journal's state of this contract; `mainnet` the Mainnet price
    read now, which must lie within `divergence` of Testnet's — the plan's
    levels are Mainnet's. `numbers`: `{coin: number}` of the trades open, to name the one that holds the market.
    ONE TRADE PER MARKET, NAMED (Vincent, 2026-10-14): the refusal says the rule."""
    coin = plan["instrument"]
    w = plan["entry_window"]
    if w["state"] in tg.CLOSED_WHY:
        return f"the plan is closed — {tg.CLOSED_WHY[w['state']]}"
    if plan["status"] == "closed":
        return "the plan has ended"
    if any(p["coin"] == coin and p["net"] for p in positions):
        n = (numbers or {}).get(coin)
        return f"{ONE_PER_MARKET} · " + (f"#{n} open on {coin}" if n else f"a position is open on {coin}")
    if any(o.get("coin") == coin for o in open_orders):
        return f"{ONE_PER_MARKET} · an order is live on {coin}"
    if undetermined or in_flight:
        return (f"an order on {coin} has an outcome not confirmed yet: nothing is sent "
                f"until it is")
    if not listed:
        return f"{coin} is not listed on {_where()}"
    if mark is None:
        return "no price could be read"
    m = D(str(mark))
    t = plan.get("target")
    if is_short(plan):
        if m >= D(plan["initial_stop"]):
            return f"the price {m} is at or over the stop {plan['initial_stop']}"
        if t and m <= D(t["price"]):
            return f"the Target {t['price']} is already reached (price {m})"
    else:
        if m <= D(plan["initial_stop"]):
            return f"the price {m} is at or under the stop {plan['initial_stop']}"
        if t and m >= D(t["price"]):
            return f"the Target {t['price']} is already reached (price {m})"
    if divergence is not None:
        if mainnet is None:
            return "no Mainnet price could be read: the plan's levels cannot be matched"
        gap = abs(m / D(str(mainnet)) - 1)
        if gap > divergence:
            return (f"the price {m} is {(gap * 100).quantize(D('0.1'))} % away from "
                    f"Mainnet's {mainnet}: the plan's levels do not apply to it")
    #: THE STRATEGY'S MINIMUM RR AT ENTRY, at this price (Vincent, 2026-10-16); the confirmed quote's exact limit is
    #: checked too, at the send (`quotes.sendable`)
    return entry_rr.rr_refusal(plan, m)


# -- the result, from the Testnet fills only -----------------------------------------

def result(fills: list, *, stop, short: bool = False) -> dict:
    """The trade's result from its Testnet fills (`px`, `sz`, `side` B/A,
    `fee`), fees included: `{bought, sold, avg_entry, pnl_usd, fees_usd,
    r}`; R is the result over the risk taken at the fill, `size × (entry −
    stop)`. Funding is not in the fills and is not counted here."""
    buys = [f for f in fills if f["side"] == "B"]
    sells = [f for f in fills if f["side"] == "A"]
    bought = sum((D(f["sz"]) for f in buys), D(0))
    sold = sum((D(f["sz"]) for f in sells), D(0))
    cost = sum((D(f["px"]) * D(f["sz"]) for f in buys), D(0))
    proceeds = sum((D(f["px"]) * D(f["sz"]) for f in sells), D(0))
    fees = sum((D(f["fee"]) for f in fills), D(0))
    if short:
        #: A SHORT: sold first, bought back — the entry is the sale, the exit the buy
        avg = proceeds / sold if sold else None
        pnl = proceeds * (bought / sold if sold else 0) - cost - fees
        risk = sold * (D(str(stop)) - avg) if avg is not None else None
        return {"bought": bought, "sold": sold, "avg_entry": avg,
                "avg_exit": cost / bought if bought else None,
                "pnl_usd": pnl.quantize(D("0.01")), "fees_usd": fees.quantize(D("0.0001")),
                "r": (pnl / risk).quantize(D("0.01")) if risk and risk > 0 else None}
    avg = cost / bought if bought else None
    pnl = proceeds - cost * (sold / bought if bought else 0) - fees
    risk = bought * (avg - D(str(stop))) if avg is not None else None
    return {"bought": bought, "sold": sold, "avg_entry": avg,
            "avg_exit": proceeds / sold if sold else None,
            "pnl_usd": pnl.quantize(D("0.01")), "fees_usd": fees.quantize(D("0.0001")),
            "r": (pnl / risk).quantize(D("0.01")) if risk and risk > 0 else None}


# -- the net R: fills, fees and the funding really paid (swing product mandate, lot 4) --------

def funding_between(events: list, coin: str, start_ms: int, end_ms: int) -> D:
    """The funding the account received (+) or paid (−) on `coin` from `start_ms` to `end_ms`, both included:
    Hyperliquid's `userFunding` rows, `delta.usdc` signed as the account's cash moved."""
    return sum((D(str(e["delta"]["usdc"])) for e in events
                if (e.get("delta") or {}).get("type", "funding") == "funding" and e["delta"].get("coin") == coin
                and start_ms <= int(e["time"]) <= end_ms), D(0))


def net_result(fills: list, funding: "list | None", *, coin: str, stop, short: bool = False) -> dict:
    """`result` and the trade's net (mandate revision 4, « La définition du R »): `funding_usd` really paid between
    the first entry fill and the last exit fill (`funding_between`), `net_usd` = the fills' result after fees plus
    that funding, `risk_usd` = filled quantity × |average fill − initial stop|, `r_net` = net ÷ risk. Funding
    unread (`None`): the net and its R are unknown, never the gross."""
    res = result(fills, stop=stop, short=short)
    entry_side, exit_side = ("A", "B") if short else ("B", "A")
    entries = [int(f["time"]) for f in fills if f["side"] == entry_side]
    exits = [int(f["time"]) for f in fills if f["side"] == exit_side]
    qty, avg = (res["sold"] if short else res["bought"]), res["avg_entry"]
    risk = qty * abs(avg - D(str(stop))) if avg is not None else None
    paid = (None if funding is None or not entries
            else funding_between(funding, coin, min(entries), max(exits or entries)))
    gross = D(res["pnl_usd"])
    net = None if paid is None else gross + paid
    cents = D("0.01")
    return dict(res, funding_usd=None if paid is None else paid.quantize(cents),
                net_usd=None if net is None else net.quantize(cents),
                risk_usd=None if risk is None else risk.quantize(cents),
                r_net=(net / risk).quantize(cents) if net is not None and risk else None)


def provisional(*, unrealized, since_open, entry_fees, risk) -> dict:
    """AN OPEN POSITION'S NET SO FAR: its accrued funding (`cumFunding.sinceOpen` is what it paid, so its cash moved
    by the opposite), the unrealized P&L plus that funding less the entry's fees, and the R it makes on the initial
    risk — provisional, the exit's fees unknown. A figure unread leaves the R unknown, never estimated."""
    funding = None if since_open is None else -D(str(since_open))
    if funding is None or entry_fees is None or unrealized is None:
        return {"funding_usd": funding, "pnl_usd": None, "r": None}
    pnl = D(str(unrealized)) + funding - D(str(entry_fees))
    risk = D(str(risk))
    cents = D("0.01")
    return {"funding_usd": funding.quantize(cents), "pnl_usd": pnl.quantize(cents),
            "r": (pnl / risk).quantize(cents) if risk > 0 else None}


# -- the messages: the real cycle, each sent once ------------------------------------------

qty_text = tg.qty_text


def _px(x) -> str:
    """A price as the messages show it: thousands separated, never « .0 »."""
    return format(D(str(x)).normalize(), ",f")


def _head(number: int, coin: str, what: str) -> str:
    return _b(f"{label(number)} {coin} · {what}") + esc(f" · {_shown()}" if _shown() else "")


#: ONE MESSAGE AFTER CONFIRM, edited as the trade goes (Vincent, 2026-10-04:
#: four messages after a Confirm were too many). Its header says the stage.
CYCLE_HEADS = {"sent": "Order sent", "filled": "Filled", "protected": "Position open",
               "target_sale": "Position open",
               "not_filled": "Not executed", "rejected": "Order rejected", "closed": "Closed"}


def page_of(proposee) -> "str | None":
    """The trade's page on the dashboard, as the proposal named it (`ui.trade_href`)."""
    found = tg._PAGE_RE.search(str((proposee or {}).get("objective", "")))
    return found.group(1) if found else None


def _link(url, label: str) -> list:
    return ["", f'<a href="{esc(url)}">{esc(label)} ›</a>'] if url else []


def cycle(number: int, coin: str, facts: dict) -> str:
    """THE TRADE'S ONE MESSAGE, in the card's grammar (Vincent, 2026-10-06: « ça ressemble
    à du texte pur … harmoniser avec le style des cartes TG et les infos des pages du
    web »): a label, its figure in bold, one idea per line, the page's link — the order
    as it leaves (the ask read and the limit sent), then the position as it fills and
    is protected: size, entry, stop, Target and what sells there, RR and risk."""
    from .targets import rr as rr_of
    stage = facts["stage"]
    if stage == "closed":
        #: THE SAME MESSAGE, AT THE END: the exit edits it too — one object per trade
        #: (review of #743, 2026-10-06)
        num = lambda k: None if facts.get(k) is None else D(str(facts[k]))
        return exited(number, coin, reason=facts["reason"], page=facts.get("page"), res={
            "pnl_usd": num("pnl_usd"), "r": num("r"), "fees_usd": num("fees_usd"),
            "net_usd": num("net_usd"), "r_net": num("r_net"), "funding_usd": num("funding_usd"),
            "bought": num("bought"), "sold": num("sold"), "avg_entry": num("avg_entry"),
            "avg_exit": num("avg_exit")})
    b = lambda x: f"<b>{esc(x)}</b>"
    #: A GESTURE'S STAGE IS NUMBERED (« protected:2 », swing trader experience mandate, lot 4): the same heading
    #: A PREPARED ENTRY'S LIMIT (M3, lot P4): « Order resting », « Partly filled », « Cancelled » — the immediate
    #: path's words otherwise, byte for byte
    head = CYCLE_HEADS[stage.split(":")[0]]
    gtc = facts.get("tif") == "Gtc"
    if gtc and stage == "sent":
        head = "Order resting"
    elif gtc and stage.split(":")[0] in ("filled", "protected", "target_sale") \
            and D(str(facts["filled"])) < D(str(facts["qty"])):
        head = "Partly filled"
    elif gtc and stage in ("not_filled", "rejected"):
        head = "Cancelled"
    lines = [_head(number, coin, head), ""]
    if gtc and stage == "sent":
        order = f"{qty_text(facts['qty'])} {coin}"
        lines += [f"Buy {b(order)} at {b(_px(facts['limit']))} · limit"]
        if facts.get("until_ms"):
            from datetime import datetime, timezone
            from zoneinfo import ZoneInfo
            at = datetime.fromtimestamp(int(facts["until_ms"]) / 1000, timezone.utc).astimezone(ZoneInfo("Europe/Paris"))
            lines += [f"Until {b(at.strftime('%-d %b %H:%M'))}"]
    elif gtc and stage in ("not_filled", "rejected"):
        why = str(facts.get("cancel_why") or "cancelled")
        lines += [esc(f"{why[:1].upper()}{why[1:]} · nothing filled"), esc("Nothing is held")]
    elif stage == "sent":
        order = f"{qty_text(facts['qty'])} {coin}"
        lines += [f"Buy {b(order)} at once",
                  f"Ask {b(_px(facts['ask']))} · limit {b('≤ ' + _px(facts['limit']))}"]
    elif stage == "not_filled":
        lines += [f"No price at or under {b(_px(facts['limit']))} at once", esc("Nothing is held")]
    elif stage == "rejected":
        lines += [esc(f"Refused by the exchange: {facts.get('why', '').rstrip('. ')}"),
                  esc("Nothing is held")]
    else:
        #: THE RISK AND THE RR AT THE STOP RESTING — a moved stop's (lot 4) —, the plan's until one rests
        avg, filled = D(str(facts["avg"])), D(str(facts["filled"]))
        stop = D(str(facts["stop"] if facts.get("stop") is not None else facts["stop_plan"]))
        asked = D(str(facts["qty"]))
        risk = (filled * (avg - stop)).quantize(D("0.01"))
        #: ITS SHARE OF THE TRADING CAPITAL, when one was set (R6 §2.2)
        pct = (risk / D(str(facts["capital"])) * 100).quantize(D("0.1")) if facts.get("capital") else None
        size = f"{qty_text(filled)} {coin}"
        lines += [f"Size {b(size)}" + (esc(f" of {qty_text(asked)}") if filled < asked else "")
                  + esc(f" · ${(filled * avg).quantize(D('1')):,}"),
                  f"Entry {b(_px(avg.quantize(D('0.000001'))))}"
                  + esc(f" · {local_time(int(facts['fill_ms']) // 1000, seconds=True)}"),
                  f"Stop loss {b(_px(facts['stop'] if facts.get('stop') is not None else stop))}"
                  + (" ✓" if facts.get("stop") is not None else esc(" · being placed")),
                  f"Target {b(_px(facts['target']))}"
                  + (f" · sell {b(qty_text(facts['target_qty']))} ✓" if facts.get("target_px") else ""),
                  f"RR {b(rr_of(facts['target'], avg, stop))} · risk {b(fmt_usd(-risk))}"
                  + (esc(f" ({pct} %)") if pct is not None else "")]
    if stage not in ("not_filled", "rejected"):
        lines += _link(facts.get("page"), "View order" if gtc and stage == "sent" else "View position")
    return "\n".join(lines)


def no_trade(number: int, coin: str, *, why_text: str) -> str:
    return "\n".join([_head(number, coin, "no trade"),
                      esc(f"Nothing was sent: {why_text}.")])






def target_sale_skipped(number: int, coin: str, *, why_text: str) -> str:
    return "\n".join([_head(number, coin, "no Target sale"),
                      esc(f"No sale at the Target: {why_text}. The position exits at the "
                          f"stop.")])


def exited(number: int, coin: str, *, reason: str, res: dict, page=None) -> str:
    """The trade's end, in the card's grammar: its NET AS HISTORY SAYS IT (Vincent, 2026-11-13, D2: « même définition du
    résultat et du R que dans History ; funding présenté séparément, avec son signe ») — the fills' result after their
    fees, its R on the initial risk —; the funding really paid apart, signed, « — » unread; then the size and the
    average entry and exit."""
    funding = res.get("funding_usd")
    net = None if res.get("pnl_usd") is None else D(str(res["pnl_usd"])).quantize(D("0.01"))
    #: ITS R, `result`'s: the result after fees over the risk at the initial stop — History's (`portfolio_page.r_of`)
    r = None if net is None or res.get("r") is None else D(str(res["r"]))
    head = (f"Net <b>{esc(fmt_usd(net))}</b>" + (f" · <b>{esc(tg._r1(r))}R</b>" if r is not None else "")
            if net is not None else "Net <b>—</b>")
    exit_ = (f" → exit <b>{esc(_px(res['avg_exit'].quantize(D('0.000001'))))}</b>"
             if res.get("avg_exit") is not None else "")
    return "\n".join([
        _head(number, coin, "Closed by you" if reason == "closed by you"
              else f"Closed · {EXIT_WORDS.get(reason, reason)}"), "",
        head + esc(f" · fees {fmt_usd(-res['fees_usd'])} · funding "
                   + ("—" if funding is None else "$0.00" if funding == 0 else fmt_usd(funding))),
        f"Size <b>{esc(qty_text(res['bought']))} {esc(coin)}</b> · entry "
        f"<b>{esc(_px(res['avg_entry'].quantize(D('0.000001'))))}</b>{exit_}"] + _link(page, "View trade"))


def alert(number: int, coin: str, what: str) -> str:
    return "⚠️ " + _b(f"{label(number)} {coin} · {what}") + esc(f" · {_shown()}" if _shown() else "")


# -- the dashboard: what Testnet did, per plan ---------------------------------------------

def by_intention(lines: list) -> dict:
    """`{intention_id: {...}}` from the trader's log, one per order decided —
    a plan traded again has one entry per trade (2026-10-05): the order sent,
    the fill, the end, each message's delivery, and the plan it belongs to.
    What Testnet did, never a Mainnet figure."""
    out = {}
    plans = {}
    for l in lines:
        if l["event"] in ("sent", "no_trade") and l.get("plan_id"):
            plans[l["intention_id"]] = l["plan_id"]
    for l in lines:
        ident = l.get("intention_id") or str(l.get("key", "")).split(":")[0]
        if ident not in plans:
            continue
        s = out.setdefault(ident, {"plan_id": plans[ident], "sent_ms": None, "no_trade": None,
                                   "entry": None, "closed": None, "deliveries": {}})
        if l["event"] == "sent":
            s["sent_ms"] = l["at_ms"]
            #: THE ASK READ AND THE LIMIT SENT (2026-10-04), kept for the order's page
            s["ask"], s["limit"] = l.get("ask"), l.get("limit_px")
        elif l["event"] == "entry_modified":
            s["limit"] = l.get("limit_px")              # the limit as last modified on the book (§0decies)
        elif l["event"] == "no_trade":
            s["no_trade"] = l["why"]
        elif l["event"] == "entry":
            s["entry"] = {"avg": l["avg"], "filled": l["filled"], "at_ms": l["fill_ms"]}
        elif l["event"] == "closed":
            s["closed"] = {k: l.get(k) for k in ("outcome", "pnl_usd", "r")}
        elif l["event"] == "message":
            #: AN EDIT of the one message is a delivery like a send.
            s["deliveries"][l["key"].split(":", 1)[1]] = ("sent" if l["state"] == "edited"
                                                          else l["state"])
    return out


#: THE EXIT IN THE PRODUCT'S WORDS (swing trader experience mandate, lots 1b and 2): the trader's outcome said —
#: the web panel, the Journal and Performance read this one table
MOTIFS = {"target": "Target", "stop": "Stop", "trailing stop": "Stop", "stop crossed before protection": "Stop",
          "thesis exit": "Thesis exit", "time exit": "Time exit", "closed by you": "By you",
          "cross margin": "Margin", "liquidation too close": "Margin"}


def summary(lines: list) -> dict:
    """`{plan_id: {...}}`: each plan's latest order decided (`by_intention`)."""
    out = {}
    for ident, s in by_intention(lines).items():
        out[s["plan_id"]] = {k: v for k, v in s.items() if k != "plan_id"}
    return out


# -- the confirmation card ---------------------------------------------------------------

def confirmation(fiche: dict, proposee: dict, number: int, *, price, until_ts, quote: "dict | None" = None) -> str:
    """The second screen of a Testnet order (the AAVE journey, Vincent
    2026-10-04): the Testnet price read now, the order it would make at that
    price — limit, size 1 % at risk there, value — the stop, the Target, the
    RR and the risk at that price, and what Confirm does: read the ask again
    and buy at it at most."""
    from .targets import rr as rr_of
    coin = fiche["instrument"]
    fiche = prepared_view(fiche)
    #: B'S LEVERAGE IS SET ON THE ORDER SENT AT ITS TRIGGER (independent review of 04b4952a): its side alone before
    at_send = bool(fiche.get("wait")) and not fiche["wait"].get("order")
    lines = [_b(f"Confirm {label(number)} {coin}?") + esc(f" · {_shown()} order" if _shown() else ""), "",
             esc(tg.side_word(fiche, None if at_send else quote))]
    n = tg.numbers(fiche, price=price)
    if quote is not None:
        #: SHOWN = SENT (2026-10-12): the order's exact limit and size, those Confirm sends
        q = tg.numbers(fiche, price=(D(quote["limit_px"]), n.get("at_ms", 0)), quantity=quote["qty"])
        q.pop("price", None)
        n = {**q, **({"price": n["price"], "at_ms": n["at_ms"]} if "price" in n else {})}
    if "price" in n:
        lines.append(f"Price {_b(tg.px(n['price']))} "
                     + esc(f"· {local_time(n['at_ms'] // 1000, seconds=True)}"))
    else:
        lines.append(esc("Price unavailable"))
    if fiche.get("wait") or fiche.get("limit_order"):
        #: A PREPARED ENTRY (M3, lot P4): its page's words — its condition, its limit, B's Target its rule
        lines += tg.prepared_lines(fiche, n)
        if until_ts:
            lines += ["", f"⏰ Confirm within 60 s, by {_b(local_time(until_ts, seconds=True))}"]
        return "\n".join(lines)
    at = tg.px(n["basis"])
    #: THE ORDER IN THE CARD'S TWO LINES (Vincent, 2026-10-13): Entry, then Size
    rec = fiche.get("recommendation") or {}
    #: APPROVE MARKET'S CONFIRM REPEATS « Market » AND ITS MAX (Builder cadrage 42, § 5)
    lines.append(f"Entry {_b(esc(('Market · max ' if rec.get('entry_options') is not None and not (rec.get('waiting') or rec.get('order')) else '≤ ') + at))}")
    if n["qty"] is None:
        #: no size before the quote: what is missing, never a zero (Vincent, 2026-10-12)
        lines.append(f"Size {_b('—')} " + esc(f"· {n['no_size']}"))
        return "\n".join(lines)
    size = f"{qty_text(n['qty'])} {coin}" if quote is not None else f"≈ {qty_text(n['qty'])} {coin}"
    lines.append(f"Size {_b(esc(size))} " + esc(f"· ${D(str(n['notional'])).quantize(D(1)):,}"))
    lines.append(f"Stop loss {_b(tg.px(n['stop']))} "
                 + esc(f"· {tg._signed_pct(n['stop_pct'])}"))
    t = fiche["target"]
    kind = t["kind"] + (" · price discovery" if t.get("source") == "Hyperliquid 4h structure" else "")
    lines.append(f"Target {_b(tg.px(n['target']))} " + esc(f"· {kind}"))
    lines.append(f"RR {_b(esc(str(rr_of(n['target'], n['basis'], n['stop']))))} " + esc(f"at {at}"))
    lines.append("")
    if until_ts:
        lines.append(f"⏰ Confirm within 60 s, by {_b(local_time(until_ts, seconds=True))}")
    #: NO PERMANENT SENTENCE once the order is exact (Vincent, 2026-10-12)
    if quote is None:
        lines.append(esc("Confirm reads the ask again and buys at that price at most; nothing "
                         "above it, the rest cancelled."))
    elif lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def prepared_view(fiche: dict) -> dict:
    """A PREPARED ENTRY'S PLAN, AS ITS PAGE READS IT (M3, lot P4): the service's plan (`as_plan`) with its wait or its
    limit, from the recommendation it carries (`recommendations.as_fiche`) — an immediate one unchanged."""
    from openinterests.research import recommendations as recs
    r = fiche.get("recommendation") or {}
    if fiche.get("wait") or fiche.get("limit_order") or not (r.get("waiting") or r.get("order")):
        return fiche
    got = recs.as_fiche(r)
    return dict(fiche, **{k: got[k] for k in ("wait", "limit_order") if k in got})


def replaced_card(proposee: dict, number: int, by: int) -> str:
    """A CARD REPLACED (independent review, 2026-10-20): folded to the number that replaced it, its buttons gone — an
    older price never looks actionable."""
    return _b(f"{label(number)} {proposee['coin']} · replaced by {label(by)}")


def cancelled_card(proposee: dict, number: int) -> str:
    """A WAIT CANCELLED BEFORE ITS TRIGGER (M3, lot P4): its card folded to it — nothing was ever placed."""
    return _b(f"{label(number)} {proposee['coin']} · cancelled") + esc(f" · nothing was on {_where()}")


def _entry_way(proposee: dict) -> str:
    """WHAT A WAIT DOES AT ITS TRIGGER (the four journeys' review, 2026-10-29): B « at once ≤ 3.5350 », its cap, tried
    at once; C « a limit at 3.5000 », its exact price, resting on the book — the two never read alike."""
    from .telegram import px
    if proposee.get("tif") == "Gtc":
        return f"a limit at {px(proposee['limit_px'])}"
    return f"at once {'≥' if proposee.get('side') == 'sell' else '≤'} {px(proposee['limit_px'])}"


def decided(proposee: dict, number: int, *, approved: bool) -> str:
    """The card folded to its decision: a confirmation sends an order, it is
    never a fill — the outcome follows in its own messages."""
    coin = proposee["coin"]
    after = proposee.get("send_after")
    if approved and after:
        #: A WAIT AUTHORISED (M3, lot P4): nothing placed before its trigger — a brief status, the wait (independent
        #: review of 29cfa67c, 2026-10-21); its order follows here
        unit = {"1h": "1H", "4h": "4H", "1d": "Daily", "Daily": "Daily"}.get(after["timeframe"], after["timeframe"])
        return "\n".join([_b(f"{label(number)} {coin} · prepared") + esc(f" · {_shown()}" if _shown() else ""),
                          esc(f"Waiting for its {unit} trigger · then {_entry_way(proposee)}")])
    if approved and proposee.get("tif") == "Gtc":
        #: A LIMIT FROM CONFIRM (the four journeys' review, 2026-10-29): it rests on the book, never « sent » at once
        from .telegram import px
        return "\n".join([_b(f"{label(number)} {coin} · confirmed") + esc(f" · {_shown()}" if _shown() else ""),
                          esc(f"A limit at {px(proposee['limit_px'])} is being placed; its outcome follows here.")])
    if approved:
        return "\n".join([_b(f"{label(number)} {coin} · confirmed") + esc(f" · {_shown()}" if _shown() else ""),
                          esc("The order is being sent; its outcome follows here.")])
    return _b(f"{label(number)} {coin} · rejected") + esc(" · no order")
