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

THE SIZE: 1 % of the reference capital at risk AT THE MAXIMUM PRICE —
`risk / (max − stop)`, rounded down to the contract's size step. A fill
lower in the zone risks less; the order can never risk more.

Pure: no network, no clock, no key. `trader.py` reads, sends and writes.
"""
from __future__ import annotations

from decimal import ROUND_FLOOR, Decimal

from openinterests.research.machine.l4.intention import (BUY, SELL, representable_price,
                                                         sealed)
from openinterests.research.paper.model import fmt_usd, label, local_time
from openinterests.research.paper.telegram_text import _b, esc

from . import intention as l4
from . import record as rec
from . import telegram as tg

D = Decimal
NETWORK = "testnet"
VENUE = rec.EXECUTION_VENUE
#: HYPERLIQUID'S MINIMUM ORDER VALUE (documented, class A): an order worth
#: less is rejected, so a fiche or a Target sale under it is never built.
MIN_NOTIONAL_USD = D(10)
#: THE SHARE SOLD AT THE TARGET, the reference follow's own constant.
TARGET_SHARE = D(1) / D(3)
#: A CONFIRMATION SEEN LATER THAN THIS sends nothing: the decision was made
#: on a price that is no longer the one the order would meet.
CONFIRM_TO_SEND_S = 60
#: WHY A TRADE ENDS, in the words of the messages.
EXIT_WORDS = {"stop": "Stop", "trailing stop": "Trailing stop",
              "stop crossed before protection": "Stop crossed before the protection"}


def _step(sz_decimals: int) -> D:
    return D(1).scaleb(-int(sz_decimals))


def floor_size(qty: D, sz_decimals: int) -> D:
    """A size on the contract's step, never above `qty`."""
    return D(qty).quantize(_step(sz_decimals), rounding=ROUND_FLOOR)


def max_price(fiche: dict, sz_decimals: int) -> "float | None":
    """The plan's maximum price, representable, rounded DOWN: the order's
    limit never exceeds the price the plan allows."""
    return representable_price(float(fiche["entry_window"]["max_price"]), side=BUY,
                               sz_decimals=sz_decimals, ecart=D(0))


def target_price(fiche: dict, sz_decimals: int) -> "float | None":
    """The Target, representable, rounded UP for a sale: never sold below it."""
    t = fiche.get("target")
    if not t:
        return None
    return representable_price(float(t["price"]), side=SELL, sz_decimals=sz_decimals,
                               ecart=D(0))


def stop_price(level, sz_decimals: int) -> "float | None":
    """A stop level, representable, rounded UP for a long's protective sale:
    never below the level the rules set."""
    return representable_price(float(level), side=SELL, sz_decimals=sz_decimals,
                               ecart=D(0))


def size_for(fiche: dict, sz_decimals: int) -> "tuple[D | None, str]":
    """`(size, "")`, or `(None, why)`: 1 % at risk at the maximum price."""
    limit = max_price(fiche, sz_decimals)
    stop = D(fiche["initial_stop"])
    if limit is None or D(str(limit)) <= stop:
        return None, f"the maximum price is not above the stop {fiche['initial_stop']}"
    risk = D(fiche["risk_ref_usd"])
    size = floor_size(risk / (D(str(limit)) - stop), sz_decimals)
    if size <= 0:
        return None, "the size at 1 % risk rounds to zero on this contract"
    if size * D(str(limit)) < MIN_NOTIONAL_USD:
        return None, (f"the size at 1 % risk is worth under Hyperliquid's "
                      f"{fmt_usd(MIN_NOTIONAL_USD)} minimum")
    return size, ""


def target_share(filled: D, fiche: dict, sz_decimals: int) -> "tuple[D | None, str]":
    """`(size, "")` of the Target sale for a filled quantity, or `(None, why)`."""
    price = target_price(fiche, sz_decimals)
    if price is None:
        return None, "the plan has no Target"
    share = floor_size(D(filled) * TARGET_SHARE, sz_decimals)
    if share <= 0 or share * D(str(price)) < MIN_NOTIONAL_USD:
        return None, (f"a third of the position is worth under Hyperliquid's "
                      f"{fmt_usd(MIN_NOTIONAL_USD)} minimum")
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
    stop = D(plan["initial_stop"])
    risk = (size * (D(str(limit)) - stop)).quantize(D("0.01"))
    base = l4.fiche_for(plan, number, now_ts, page_url=page_url)
    fiche = dict(base, hash="")
    t = plan.get("target")
    fiche.update({
        "account": account, "network": NETWORK,
        "order_type": "limit IOC at the maximum price — any quantity not filled at once "
                      "is cancelled",
        "limit_px": limit, "quantity": float(size),
        "notional_estimate": str((size * D(str(limit))).quantize(D("0.01"))),
        "risk_to_stop": str(risk),
        "exposure_after": f"at most {size} {plan['instrument']} long, on Testnet",
        "expected_return": ("a third sold at the Target " + t["price"] if t else "no Target")
                           + ", the rest exits at the stop or the trailing stop",
        "fees": "Hyperliquid Testnet taker fee on each fill, read from the fills",
        "stop_rule": f"{plan['initial_stop']} · a stop order is placed on Testnet as soon "
                     f"as any quantity is filled, sized to the position",
        "unbounded_residual": "Testnet funds — no real capital",
    })
    return sealed(fiche), ""


def is_testnet(proposee) -> bool:
    return isinstance(proposee, dict) and proposee.get("network") == NETWORK \
        and tg.is_momentum(proposee)


# -- one active trade per contract and account ------------------------------------------

def why_no_trade(*, plan: dict, mark, positions: list, open_orders: list,
                 undetermined: bool, in_flight: list, listed: bool = True, mainnet=None,
                 divergence=None) -> "str | None":
    """Why nothing is sent now for this plan on Testnet, or None. `mark` is
    the Testnet mark price read now (or None); `positions` and `open_orders`
    the Testnet account's, read now; `undetermined` and `in_flight` the
    execution journal's state of this contract; `mainnet` the Mainnet price
    read now, which must lie within `divergence` of Testnet's — the plan's
    levels are Mainnet's."""
    coin = plan["instrument"]
    w = plan["entry_window"]
    if w["state"] in tg.CLOSED_WHY:
        return f"the plan is closed — {tg.CLOSED_WHY[w['state']]}"
    if plan["status"] == "closed":
        return "the plan has ended"
    if any(p["coin"] == coin and p["net"] for p in positions):
        return f"a Testnet position is already open on {coin}: one trade at a time"
    if any(o.get("coin") == coin for o in open_orders):
        return f"an order is live on {coin} on the Testnet account: one trade at a time"
    if undetermined or in_flight:
        return (f"an order on {coin} has an outcome not confirmed yet: nothing is sent "
                f"until it is")
    if not listed:
        return f"{coin} is not listed on Testnet"
    if mark is None:
        return "no Testnet price could be read"
    m = D(str(mark))
    if m <= D(plan["initial_stop"]):
        return f"the Testnet price {m} is at or under the stop {plan['initial_stop']}"
    t = plan.get("target")
    if t and m >= D(t["price"]):
        return f"the Target {t['price']} is already reached on Testnet (price {m})"
    if divergence is not None:
        if mainnet is None:
            return "no Mainnet price could be read: the plan's levels cannot be matched"
        gap = abs(m / D(str(mainnet)) - 1)
        if gap > divergence:
            return (f"the Testnet price {m} is {(gap * 100).quantize(D('0.1'))} % away from "
                    f"Mainnet's {mainnet}: the plan's levels do not apply to it")
    return None


# -- the result, from the Testnet fills only -----------------------------------------

def result(fills: list, *, stop) -> dict:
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
    avg = cost / bought if bought else None
    pnl = proceeds - cost * (sold / bought if bought else 0) - fees
    risk = bought * (avg - D(str(stop))) if avg is not None else None
    return {"bought": bought, "sold": sold, "avg_entry": avg,
            "pnl_usd": pnl.quantize(D("0.01")), "fees_usd": fees.quantize(D("0.0001")),
            "r": (pnl / risk).quantize(D("0.01")) if risk and risk > 0 else None}


# -- the messages: the real cycle, each sent once ------------------------------------------

def qty_text(x) -> str:
    """A quantity as a trader reads it: 212, never 212.0 or 2.12E+2."""
    return format(D(str(x)).normalize(), "f")


def _head(number: int, coin: str, what: str) -> str:
    return _b(f"{label(number)} {coin} · {what}") + esc(" · Testnet")


def sent(number: int, coin: str, *, qty, limit_px) -> str:
    return "\n".join([_head(number, coin, "order sent"),
                      esc(f"Buy up to {qty_text(qty)} at {limit_px} at most, limit order executed at "
                          f"once; any quantity not filled is cancelled.")])


def filled(number: int, coin: str, *, qty, requested, avg, stop, at_ms) -> str:
    part = qty < requested
    risk = (D(qty) * (D(avg) - D(stop))).quantize(D("0.01"))
    return "\n".join([
        _head(number, coin, "partly filled" if part else "filled"),
        esc(f"{qty_text(qty)} bought at {qty_text(avg.quantize(D('0.000001')))} on average "
            f"({local_time(at_ms // 1000, seconds=True)})"
            + (f"; the {qty_text(D(str(requested)) - D(str(qty)))} not filled is cancelled."
               if part else ".")),
        esc(f"Risk taken at the stop {stop}: {fmt_usd(-risk)}.")])


def not_filled(number: int, coin: str, *, limit_px, why_text: str) -> str:
    return "\n".join([_head(number, coin, "not executed"),
                      esc(f"No Testnet price at or under {limit_px} at once ({why_text}). "
                          f"Nothing is held.")])


def rejected(number: int, coin: str, *, why_text: str) -> str:
    return "\n".join([_head(number, coin, "order rejected"),
                      esc(f"Testnet refused the order: {why_text}. Nothing is held.")])


def no_trade(number: int, coin: str, *, why_text: str) -> str:
    return "\n".join([_head(number, coin, "no trade"),
                      esc(f"Nothing was sent: {why_text}.")])


def protected(number: int, coin: str, *, trigger, qty) -> str:
    return "\n".join([_head(number, coin, "protected"),
                      esc(f"Stop order at {trigger} for {qty_text(qty)}, resting on Testnet.")])


def target_sale_placed(number: int, coin: str, *, qty, price) -> str:
    return "\n".join([_head(number, coin, "Target sale placed"),
                      esc(f"Sell {qty_text(qty)} (a third) at {price}, resting on Testnet; it is a "
                          f"sale only once filled.")])


def target_sale_skipped(number: int, coin: str, *, why_text: str) -> str:
    return "\n".join([_head(number, coin, "no Target sale"),
                      esc(f"No sale at the Target: {why_text}. The whole position exits "
                          f"at the stop or the trailing stop.")])


def target_sold(number: int, coin: str, *, qty, avg) -> str:
    return "\n".join([_head(number, coin, "a third sold at the Target"),
                      esc(f"{qty_text(qty)} sold at {qty_text(avg.quantize(D('0.000001')))} — filled "
                          f"on Testnet. The stop now covers the rest.")])


def exited(number: int, coin: str, *, reason: str, res: dict) -> str:
    r = f" ({'+' if res['r'] >= 0 else '−'}{abs(res['r'])}R)" if res["r"] is not None else ""
    return "\n".join([
        _head(number, coin, f"exit · {EXIT_WORDS.get(reason, reason)}"),
        esc(f"Result {fmt_usd(res['pnl_usd'])}{r}, Testnet fees included "
            f"({fmt_usd(-res['fees_usd'])}); funding not counted."),
        esc(f"Bought {qty_text(res['bought'])} at {qty_text(res['avg_entry'].quantize(D('0.000001')))} "
            f"on average, sold {qty_text(res['sold'])}.")])


def alert(number: int, coin: str, what: str) -> str:
    return "⚠️ " + _b(f"{label(number)} {coin} · {what}") + esc(" · Testnet")


# -- the dashboard: what Testnet did, per plan ---------------------------------------------

def summary(lines: list) -> dict:
    """`{plan_id: {...}}` from the trader's log: the order sent, the fill,
    the Target sale, the end, and each message's delivery — what Testnet
    did, never a Mainnet figure."""
    plans, out = {}, {}
    for l in lines:
        if l["event"] in ("sent", "no_trade") and l.get("plan_id"):
            plans[l["intention_id"]] = l["plan_id"]
    for l in lines:
        pid = plans.get(l.get("intention_id")) or plans.get(
            str(l.get("key", "")).split(":")[0])
        if pid is None:
            continue
        s = out.setdefault(pid, {"sent_ms": None, "no_trade": None, "entry": None,
                                 "closed": None, "deliveries": {}})
        if l["event"] == "sent":
            s["sent_ms"] = l["at_ms"]
        elif l["event"] == "no_trade":
            s["no_trade"] = l["why"]
        elif l["event"] == "entry":
            s["entry"] = {"avg": l["avg"], "filled": l["filled"], "at_ms": l["fill_ms"]}
        elif l["event"] == "closed":
            s["closed"] = {k: l.get(k) for k in ("outcome", "pnl_usd", "r")}
        elif l["event"] == "message":
            s["deliveries"][l["key"].split(":", 1)[1]] = l["state"]
    return out


# -- the confirmation card ---------------------------------------------------------------

def confirmation(fiche: dict, proposee: dict, number: int, *, price, until_ts) -> str:
    """The second screen of a Testnet order: what Confirm sends, now. The
    current Testnet price with its time, the maximum price, the stop, the
    Target and the R to the Target at the price now — indicative: only the
    fill sets the entry, the size and the risk."""
    from . import targets
    coin, t = fiche["instrument"], fiche.get("target")
    lines = [_b(f"Confirm {label(number)} {coin}?") + esc(" · Testnet order")]
    if price is None:
        lines.append(esc("Testnet price unavailable"))
    else:
        mark, at_ms = price
        lines.append(f"Testnet price {_b(esc(str(mark)))} "
                     + esc(f"at {local_time(at_ms // 1000, seconds=True)}"))
    lines += [
        esc(f"Confirm sends: buy up to {qty_text(proposee['quantity'])} at {proposee['limit_px']} at "
            f"most (the plan's maximum price), executed at once; the rest is cancelled."),
        esc(f"SL {fiche['initial_stop']} · Target {t['price'] if t else 'none'}"
            + (f" · R to the Target ≈ {tg._r_signed(targets.r_from(t, price[0], fiche['initial_stop']))} "
               f"at the Testnet price now (indicative)"
               if t and price is not None and D(str(price[0])) > D(fiche['initial_stop']) else "")),
        esc(f"Loss at the stop at most {fmt_usd(-D(proposee['risk_to_stop']))} (1 % at the "
            f"maximum price), before fees and gaps; the fill sets the real risk."),
        f"⏰ Confirm within 60 s, by {_b(local_time(until_ts, seconds=True))}" if until_ts
        else "",
        esc(f"No order is sent for {label(number)} before Confirm.")]
    return "\n".join(l for l in lines if l)


def decided(proposee: dict, number: int, *, approved: bool) -> str:
    """The card folded to its decision: a confirmation sends an order, it is
    never a fill — the outcome follows in its own messages."""
    coin = proposee["coin"]
    if approved:
        return "\n".join([_b(f"{label(number)} {coin} · confirmed") + esc(" · Testnet"),
                          esc("The order is being sent; its outcome follows here.")])
    return _b(f"{label(number)} {coin} · rejected") + esc(" · no order")


def active_note(reason: str) -> str:
    return _b("⛔ " + esc(f"Not executable now: {reason}."))


def card_lines(fiche: dict, proposee: dict, price) -> list:
    """What a Testnet card adds under the plan's card: the order Confirm
    sends and the Testnet price it would meet."""
    lines = [esc(f"Testnet order at Confirm: buy up to {qty_text(proposee['quantity'])} at "
                 f"{proposee['limit_px']} at most, executed at once, the rest cancelled.")]
    if price is not None:
        lines.append(esc(f"Testnet price {price[0]} at "
                         f"{local_time(price[1] // 1000, seconds=True)}."))
    return lines

