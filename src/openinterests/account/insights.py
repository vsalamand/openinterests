"""THE HISTORY INSIGHTS' DATA (epic history report, S1): each closed trade of an account with its net after fees and
funding, its stop status and its R, both last-30 results (OKR-1), recorded per account.

- Trades: the one reconstruction (`history_figures.rebuild`, D2) of the account's fills (`account_history.account_fills`,
  up to Hyperliquid's 10 000 most recent), each with the funding paid or received from its first fill to its last
  (`account_history.funding`): its net, Σ closedPnl − Σ fee + that funding (HR-REQ-05) — won above zero (HR-REQ-06).
- Stop sources (HR-REQ-10 to HR-REQ-13): the product's own record (`orders.journal`, covering the trade it matched on
  its market and its last exit fill; its stop placed at the record's press) and Hyperliquid's order history
  (`historicalOrders`, its 2 000 most recent orders, read at most once a minute and kept in the account's folder; it
  covers a trade whose entry order is in the answer and newer than its oldest order: the records reach from before the
  trade). A source's answer is None (does not cover), [] (covers, no stop) or `[(placed_ms, price)]`. The entry stop is
  the earliest stop of any covering source on the loss side of the average entry when it was placed (the first fill's
  price for a stop placed before it); none covers: *stop not known*; covered, none on the loss side: *without a stop*.
  Either source unread: every trade's stop « not read » and every R result « not read » (HR-REQ-19), never *stop not
  known*.
- R = net ÷ (filled entry quantity × |average entry − entry stop|), the net to the cent as it is shown and R rounded
  to 0.01 as the Journal's `r_net` (its 21 trades of 2026-11-25 to 2026-12-11 each equal, −3.57 R in all); an R result
  is the sum of the R of its *stop known* trades, always with their number (INV-5).
- The record, `history-insights.json` in the account's folder: the last pass (its reads, each with its reason when it
  failed, and its timings), `latest` (the last complete pass's results) and `baseline` (the first complete pass's,
  dated, never rewritten: OKR-1's). A failed fills or funding read: no figure at all, never an empty history; a failed
  order history or journal read: dollars, R « not read », no baseline (HR-REQ-26).
- S2, after the stops and once S1's record is written (the account's tiles never wait on it): each trade's context at
  its first fill (`account.context`: the candles and funding it needs, read under the same reader and kept in the
  account's folder) and the account's profiles (`account.profiles`), recorded under `profiles` — What costs, What
  pays, the groupings tried, each trade's values and names, each dimension's coverage, the 1 % read —; the pass's
  context (`last.context`: complete, partial — a read failed, its values « not read » — or pending — the budget
  refused a read: no profiles formed from a part, the last ones stay) and its timings. S1's figures are never changed
  by it; a pass whose context is not complete is due again a minute on.
- S3, for the screens (`app.your_trades`): each trade of the last pass as the record keeps it (`trades`, beside S1's
  figures), and the user's names of the profiles by their definition (`history-names.json`, `rename`).
- The value measure (epic value measure, S1: `account.month_ends`): at the end of each complete pass, every month end
  from the pass's own trades and the profiles' rows, by `window`, the last-30 selection (`last.month_ends` its timings);
  a month end passed and not yet evaluated makes a pass due. Each *stop known* trade whose funding is a share of a
  shared day row carries its R bound (`bound`).
- Spotting's measure (epic spotting, S5: `spotting.report`), after them in the same complete pass: each trade from an
  alert marked in the account's spotting log, its monthly spotting reports written (`last.spotting`).
Every read and write is the account's own: the caller names it (`account_files.account`) and gives the reader — the
relay's budgeted `_info`, in the pages' background share (`relay.Trading.insights_soon`)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.account import context, history as AH, month_ends
from openinterests.app import history_figures as hf
from openinterests.app.balances import TAKER

FILE = "history-insights.json"
#: THE PRODUCT'S RECORDS (`orders.journal.FILE`, `journal.trades`), read here as a file: nothing of the signed trading
#: is imported by this module (`tests/test_orders_actions.py`, WIRED)
JOURNAL_FILE = "journal.json"
ORDERS_FILE = "web-historical-orders.json"
#: OKR-1: THE ACCOUNT'S LAST 30 TRADES
LAST = 30
STOP_KNOWN, WITHOUT_STOP, NOT_KNOWN, NOT_READ = "stop known", "without a stop", "stop not known", "not read"
STATUSES = (STOP_KNOWN, WITHOUT_STOP, NOT_KNOWN)
#: A PASS: every read answered and the funding settled; the order history or the journal unread (dollars, no R), or the
#: funding read too soon after the newest trade (dollars, not yet complete); fills or funding unread
COMPLETE, PARTIAL = "complete", "partial"
CENTS, HUNDREDTHS = D("0.01"), D("0.01")
#: A TRADE'S FUNDING SAID ONLY ONCE READ THIS LONG AFTER ITS LAST FILL (`orders.journal.SETTLE_MS`)
SETTLE_MS = context.SETTLE_MS
#: A FILL STAMPED BY HYPERLIQUID A LITTLE BEFORE OUR CLOCK'S PRESS: the value of `orders.journal.SKEW_MS`, written here
#: because this module imports nothing of the signed trading (`tests/test_orders_actions.py`, WIRED); kept equal by
#: `tests/test_coach_candidates.py`
SKEW_MS = 5_000


# -- the stop sources: None = does not cover the trade; [] = covers, no stop; else [(placed_ms, price), ...] ----------

def journal_stops(trade, records, orders=None) -> "list | None":
    """THE PRODUCT'S OWN RECORD (HR-REQ-11): the journal's trade on the same market whose last exit fill is this trade's
    last fill — its stop, placed at its press (`at`), or, when the order history (`orders_by_oid`) holds an order of its
    stop's cloid (`stop_cloid`) at the record's stop price, at that order's first placement: a stop set or set again
    after the entry is never dated at the press (independent review, 2026-12-16). « Stop set » on a record that has a
    stop names the new order's cloid but keeps the record's price (`relay`): an order of another price never dates it.
    A record without a stop covers nothing: « Stop removed » clears it, so its absence never says the trade had none."""
    for rec in (records or {}).values():
        if rec.get("coin") != trade["coin"] or rec.get("exit_ms") is None or int(rec["exit_ms"]) != trade["closed_ms"]:
            continue
        if "long" in rec and bool(rec["long"]) != (trade["side"] == "Long"):
            continue
        if rec.get("stop") is None:
            return None
        cloid, stop = rec.get("stop_cloid"), D(str(rec["stop"]))
        placed = [o["placed"] for o in (orders or {}).values() if cloid and o["order"].get("cloid") == cloid
                  and o["order"].get("triggerPx") is not None and D(str(o["order"]["triggerPx"])) == stop]
        return [(min(placed) if placed else int(rec["at"]), stop)]
    return None


def orders_by_oid(rows) -> dict:
    """Hyperliquid's order history, one row per status an order went through, as one entry per order: `{oid: {order,
    placed (its placement: the earliest of its rows'), status and at (its last status and its instant)}}`. ITS ORDER IS
    A ROW THAT CARRIES ITS TRIGGER PRICE (history report S4; Winston, reviews 3b120539): a triggered stop's « filled »
    row says `triggerPx` 0.0 — kept first, it gave 0x2e50's BTC and ZEC of 2026-12-03 a stop at 0 and an R near 0
    (−3.03 R over 28 trades where the stops' prices give −5.19 R), Mainnet right only by its rows' order."""
    out = {}
    for row in rows or ():
        o = row["order"]
        got = out.setdefault(o["oid"], {"order": o, "placed": int(o["timestamp"]), "status": row["status"],
                                        "at": int(row["statusTimestamp"])})
        if trigger_px(o) is not None and trigger_px(got["order"]) is None:
            got["order"] = o
        got["placed"] = min(got["placed"], int(o["timestamp"]))
        at = int(row["statusTimestamp"])
        if (at, row["status"] != "open") > (got["at"], got["status"] != "open"):
            got["status"], got["at"] = row["status"], at
    return out


def trigger_px(order) -> "D | None":
    """An order's trigger price, or None: absent, or 0 — Hyperliquid's word for none (a limit order's rows, a triggered
    stop's « filled » row), never a price."""
    px = order.get("triggerPx")
    if px is None:
        return None
    px = D(str(px))
    return px if px > 0 else None


def oldest(orders: dict) -> "int | None":
    return min((o["placed"] for o in orders.values()), default=None)


def order_stops(trade, orders, oldest_ms) -> "list | None":
    """HYPERLIQUID'S ORDER HISTORY (HR-REQ-12, Winston's source): covers the trade when its entry order (its first fill's)
    is in the answer and is not its oldest. Its stops: stop-type trigger orders on the trade's closing side and market,
    placed before its last fill, live at its first fill or placed after it — a previous trade's stop, or one cancelled
    before the fill, never counts; one rejected never was a stop."""
    entry = orders.get(trade["fills"][0].get("oid"))
    if entry is None or oldest_ms is None or entry["placed"] <= oldest_ms:
        return None
    closing = "A" if trade["side"] == "Long" else "B"
    out = []
    for o in orders.values():
        od = o["order"]
        if od.get("coin") != trade["coin"] or od.get("side") != closing \
                or not str(od.get("orderType") or "").startswith("Stop") or "ejected" in o["status"]:
            continue
        if o["placed"] >= trade["closed_ms"]:
            continue
        if o["placed"] >= trade["opened_ms"] or o["status"] == "open" or o["at"] >= trade["opened_ms"]:
            if trigger_px(od) is None:
                return None                             # a stop whose price no row says: not known, never 0, never none
            out.append((o["placed"], trigger_px(od)))
    return out


# -- the targets, kept like the stops (pre-order review S3, AD-82: G1's set) and how each trade ended (AD-84) ------------
TARGET_KNOWN, WITHOUT_TARGET, TARGET_NOT_KNOWN = "known", "without a target", "not known"
#: HOW A TRADE ENDED, by its last closing fill's order in the kept order history (AD-84): a stop trigger, a take-profit
#: trigger, anything else or that order not in the history
EXIT_STOP, EXIT_TARGET, EXIT_CLOSED = "stop", "target", "closed"


def journal_targets(trade, records, orders=None) -> "list | None":
    """THE PRODUCT'S OWN RECORD OF THE TARGET (`journal_stops`' twin): the journal's trade on the same market whose last
    exit fill is this trade's last fill — its Target, the record's current one (« Move target » and « Set target »
    rewrite it), dated at the first placement of a take-profit order of the history at its price on the trade's market,
    else at its press: a target moved after the entry is never dated at the press, so the original target the history
    keeps stays the earliest (review of 4d572ce1). A record without a Target covers nothing (« Remove target » clears
    it)."""
    for rec in (records or {}).values():
        if rec.get("coin") != trade["coin"] or rec.get("exit_ms") is None or int(rec["exit_ms"]) != trade["closed_ms"]:
            continue
        if "long" in rec and bool(rec["long"]) != (trade["side"] == "Long"):
            continue
        if rec.get("target") is None:
            return None
        target = D(str(rec["target"]))
        closing = "A" if trade["side"] == "Long" else "B"
        #: THIS TRADE'S TAKE-PROFIT ONLY: its closing side, placed from its press to its close — an earlier trade's
        #: order at the same price never dates it (second review of 4d572ce1)
        placed = [o["placed"] for o in (orders or {}).values() if o["order"].get("coin") == trade["coin"]
                  and o["order"].get("side") == closing
                  and str(o["order"].get("orderType") or "").startswith("Take Profit")
                  and trigger_px(o["order"]) == target and int(rec["at"]) <= o["placed"] < trade["closed_ms"]]
        return [(min(placed) if placed else int(rec["at"]), target)]
    return None


def order_targets(trade, orders, oldest_ms) -> "list | None":
    """HYPERLIQUID'S ORDER HISTORY (`order_stops`' twin, AD-82): covers the trade when its entry order is in the answer
    and is not its oldest; its targets, the take-profit triggers (« Take Profit Market », « Take Profit Limit ») on the
    trade's closing side and market, placed before its last fill, live at its first fill or placed after it."""
    entry = orders.get(trade["fills"][0].get("oid"))
    if entry is None or oldest_ms is None or entry["placed"] <= oldest_ms:
        return None
    closing = "A" if trade["side"] == "Long" else "B"
    out = []
    for o in orders.values():
        od = o["order"]
        if od.get("coin") != trade["coin"] or od.get("side") != closing \
                or not str(od.get("orderType") or "").startswith("Take Profit") or "ejected" in o["status"]:
            continue
        if o["placed"] >= trade["closed_ms"]:
            continue
        if o["placed"] >= trade["opened_ms"] or o["status"] == "open" or o["at"] >= trade["opened_ms"]:
            if trigger_px(od) is None:
                return None                             # a target whose price no row says: not known, never none
            out.append((o["placed"], trigger_px(od)))
    return out


def profit_side(trade, placed_ms: int, price: D) -> bool:
    """The target `price`, placed at `placed_ms`, on the profit side of the average entry then, further than break
    even."""
    avg = entry_at(trade, placed_ms)
    gap = price - avg if trade["side"] == "Long" else avg - price
    return gap > avg * BREAK_EVEN


def judge_target(trade, sources: list) -> None:
    """The trade's target status and target (`judge`'s twin): no source covers it, *not known*; covered, the earliest
    target on the profit side, *known*; none, *without a target*."""
    covering = [s for s in sources if s is not None]
    trade.update(target_status=TARGET_NOT_KNOWN if not covering else WITHOUT_TARGET, target=None, target_ms=None)
    if not covering:
        return
    won = sorted((s for got in covering for s in got if profit_side(trade, s[0], s[1])), key=lambda s: s[0])
    if won:
        trade.update(target_status=TARGET_KNOWN, target_ms=won[0][0], target=won[0][1])


def exit_of(trade, orders: dict) -> dict:
    """HOW THE TRADE ENDED (AD-84): its last fill's order in the kept order history — a stop trigger « stop », a
    take-profit trigger « target », anything else or that order not kept « closed »; never guessed from the price."""
    o = orders.get(trade["fills"][-1].get("oid"))
    kind = str(((o or {}).get("order") or {}).get("orderType") or "")
    return {"kind": EXIT_STOP if kind.startswith("Stop") else EXIT_TARGET if kind.startswith("Take Profit")
            else EXIT_CLOSED, "ms": int(trade["closed_ms"])}


def targets(trades, records, orders) -> None:
    """Each trade's target judged on both sources and how it ended (`ended`: the trade's `exit` is its exit price,
    `history_figures.rebuild`'s); either source unread: target « not read » and no end (None), never *not known* nor
    « closed »."""
    if records is None or orders is None:
        for t in trades:
            t.update(target_status=NOT_READ, target=None, target_ms=None, ended=None)
        return
    by_oid = orders_by_oid(orders)
    first = oldest(by_oid)
    for t in trades:
        judge_target(t, [journal_targets(t, records, by_oid), order_targets(t, by_oid, first)])
        t["ended"] = exit_of(t, by_oid)


def entry_at(trade, ms: int) -> D:
    """The average entry of the trade's opening parts filled up to `ms` — the first fill's price before it."""
    sign, qty, val = (1 if trade["side"] == "Long" else -1), D(0), D(0)
    for x in trade["fills"]:
        if int(x["time"]) > ms:
            break
        start = D(str(x["startPosition"]))
        end = start + (D(str(x["sz"])) if x["side"] == "B" else -D(str(x["sz"])))
        opening = max(D(0), max(sign * end, D(0)) - max(sign * start, D(0)))
        qty += opening
        val += opening * D(str(x["px"]))
    return val / qty if qty else D(str(trade["fills"][0]["px"]))


#: A STOP THIS CLOSE TO THE AVERAGE ENTRY IS AT BREAK EVEN, NEVER THE ENTRY'S STOP (PRD: a break-even stop is not a
#: risk): the round trip's taker fees, 0.09 % of the entry — Mainnet, 2026-12-16: BTC long at 52,510.93, a stop at 52,510
#: set ten seconds in, risk 0.04 $, R −109
BREAK_EVEN = 2 * TAKER


def loss_side(trade, placed_ms: int, price: D) -> bool:
    """The stop `price`, placed at `placed_ms`, on the loss side of the average entry then, further than break even."""
    avg = entry_at(trade, placed_ms)
    gap = avg - price if trade["side"] == "Long" else price - avg
    return gap > avg * BREAK_EVEN


def judge(trade, sources: list) -> None:
    """The trade's stop status, entry stop and R from its sources' answers (HR-REQ-13 to HR-REQ-17), written on it."""
    covering = [s for s in sources if s is not None]
    trade.update(stop_status=NOT_KNOWN if not covering else WITHOUT_STOP, entry_stop=None, stop_ms=None, r=None)
    if not covering:
        return
    loss = sorted((s for got in covering for s in got if loss_side(trade, s[0], s[1])), key=lambda s: s[0])
    if not loss:
        return
    trade.update(stop_status=STOP_KNOWN, stop_ms=loss[0][0], entry_stop=loss[0][1])
    risk = trade["in_qty"] * abs(trade["entry"] - loss[0][1])
    if risk > 0 and trade.get("net_usd") is not None:
        trade["r"] = (trade["net_usd"].quantize(CENTS) / risk).quantize(HUNDREDTHS)


# -- the figures --------------------------------------------------------------------------------------------------

def trades_of(fills, funding) -> list:
    """The account's closed trades, newest first, each with `net_usd` (after fees and funding) and `won` — both None
    when the funding is not read (None), never the net without it."""
    out = hf.rebuild(fills, funding)
    for t in out:
        t["net_usd"] = None if t["funding"] is None else t["net"] + t["funding"]
        t["won"] = None if t["net_usd"] is None else t["net_usd"] > 0
    return out


def stops(trades, records, orders) -> bool:
    """Each trade judged on both sources (`records` the journal's trades, `orders` the order history's rows); either
    unread (None): every trade « not read » — False, the R results not read."""
    if records is None or orders is None:
        for t in trades:
            t.update(stop_status=NOT_READ, entry_stop=None, stop_ms=None, r=None)
        return False
    by_oid = orders_by_oid(orders)
    first = oldest(by_oid)
    for t in trades:
        judge(t, [journal_stops(t, records, by_oid), order_stops(t, by_oid, first)])
        bound(t)
    return True


def bound(trade) -> None:
    """THE R BOUND OF AN ESTIMATED FUNDING (value measure, AD-29: VM-REQ-44): a *stop known* trade whose funding is a
    share of a day row shared with another position — the absolute amount of those rows (`funding_shared_usd`) over its
    risk, as its R divides, to 0.0001 R rounded up: what its R can be off by at most; else None."""
    trade["funding_r_bound"] = None
    if not trade.get("funding_shared") or trade.get("stop_status") != STOP_KNOWN or trade.get("r") is None:
        return
    risk = trade["in_qty"] * abs(trade["entry"] - trade["entry_stop"])
    if risk > 0:
        from decimal import ROUND_CEILING
        trade["funding_r_bound"] = (D(trade.get("funding_shared_usd") or 0) / risk).quantize(D("0.0001"), ROUND_CEILING)


def result(trades, r_read: bool = True) -> dict:
    """A SET'S RESULTS (HR-REQ-20, HR-REQ-21): its dollars over all its trades, its wins, and its R result — Σ R of its
    *stop known* trades — with their number; R None when not read; `funding_shared` the trades whose funding is a share
    of a day's row (`history_figures.rebuild`), estimated."""
    known = [t for t in trades if t.get("stop_status") == STOP_KNOWN and t.get("r") is not None]
    return {"dollars": sum((t["net_usd"] for t in trades), D(0)), "trades": len(trades),
            "won": sum(1 for t in trades if t["won"]), "funding_shared": sum(1 for t in trades if t.get("funding_shared")),
            "r": sum((t["r"] for t in known), D(0)) if r_read else None, "r_trades": len(known) if r_read else 0}


def listing_key(res: dict) -> D:
    """A set is listed by its dollar result, whatever the sign of its R (HR-REQ-29)."""
    return res["dollars"]


def window(trades, size: int = LAST) -> tuple:
    """THE ONE SELECTION OF A WINDOW (value measure, C1: VM-REQ-48), newest first: `(recent, known)` — the newest `size`
    trades by close, and the newest `size` with *stop known* and an R. `last_30` sums it with 30; the month ends call it
    on the trades closed before a month end, with 30 for their windows and 100 for the held sample."""
    newest = sorted(trades, key=lambda t: -t["closed_ms"])
    return newest[:size], [t for t in newest if t.get("stop_status") == STOP_KNOWN and t.get("r") is not None][:size]


def last_30(trades, r_read: bool = True) -> dict:
    """OKR-1 (HR-REQ-22 to HR-REQ-24): the dollars of the account's last 30 trades, the R of its last 30 with *stop
    known* — each with its number, fewer when the account holds fewer, and the closes it spans (`from_ms`, `to_ms`; the
    R set's `r_from_ms`, `r_to_ms`): the two sets cover different periods."""
    recent, known = window(trades, LAST)
    known = known if r_read else []
    return {"dollars": sum((t["net_usd"] for t in recent), D(0)), "trades": len(recent),
            "funding_shared": sum(1 for t in recent if t.get("funding_shared")),
            "from_ms": recent[-1]["closed_ms"] if recent else None, "to_ms": recent[0]["closed_ms"] if recent else None,
            "r": sum((t["r"] for t in known), D(0)) if r_read else None, "r_trades": len(known),
            "r_from_ms": known[-1]["closed_ms"] if known else None, "r_to_ms": known[0]["closed_ms"] if known else None}


def counts(trades) -> dict:
    return {s: sum(1 for t in trades if t.get("stop_status") == s) for s in STATUSES + (NOT_READ,)}


# -- the reads and the record ---------------------------------------------------------------------------------------

class _Said:
    """A reader that keeps the last failure it raised: the reason a read is recorded with."""

    def __init__(self, read):
        self.read, self.error = read, None

    def __call__(self, body):
        try:
            return self.read(body)
        except Exception as exc:                        # noqa: BLE001 — said, then raised as it was
            self.error = exc
            raise

    def reason(self) -> str:
        return f"{type(self.error).__name__}: {self.error}" if self.error is not None else "unread"


def _order_key(row) -> tuple:
    return (row["order"]["oid"], row["status"], int(row["statusTimestamp"]))


def historical_orders(root, net: str, address, *, now_ms: int, read, after_ms=None) -> tuple:
    """`(rows | None, reason | None)`: Hyperliquid's `historicalOrders` — its 2 000 most recent orders —, KEPT AS THE UNION
    OF ITS ANSWERS in the account's folder (each row once by order, status and instant: an older trade's orders never
    leave it as new ones push them out of Hyperliquid's window), read again only when the last answer was read before
    `after_ms` (the account's newest fill: a stop placed before it may be missing), at most once a minute, a failed read
    included; the last read failed, or the last answer older than `after_ms` and the minute not over: None, never an
    older answer taken for the account's latest orders."""
    path = AH.folder(root, net) / ORDERS_FILE
    kept = AH._load(path, {"rows": None, "tried_ms": -AH.EVERY_MS, "reason": "unread"})
    stale = kept["rows"] is None or kept.get("reason") is not None \
        or (after_ms is not None and int(kept.get("read_at_ms") or 0) < int(after_ms))
    if not stale:
        return kept["rows"], None
    if now_ms - kept["tried_ms"] < AH.EVERY_MS:
        return None, kept.get("reason") or "read before the account's last fill: read again within a minute"
    said = _Said(read)
    kept["tried_ms"] = now_ms
    try:
        got = said({"type": "historicalOrders", "user": address})
        if not isinstance(got, list):
            raise ValueError("historicalOrders: not a list")
        union = {_order_key(r): r for r in (kept["rows"] or []) + got}
        kept.update(rows=sorted(union.values(), key=lambda r: (int(r["order"]["timestamp"]), _order_key(r))),
                    reason=None, read_at_ms=now_ms)
    except Exception as exc:                            # noqa: BLE001 — unread: R « not read », never « not known »
        kept.update(reason=f"{type(exc).__name__}: {exc}")
    AH._keep(path, kept)
    return (kept["rows"], None) if kept["reason"] is None else (None, kept["reason"])


def funding_read_ms(root, net: str) -> int:
    """The instant of the account's last complete funding read (`account_history.funding`'s pages), 0 before any."""
    from openinterests.app import trades
    return int(AH._load(AH.folder(root, net) / "portfolio" / trades.FUNDING_FILE, {}).get("read_at_ms") or 0)


def journal_records(root, net: str, address) -> dict:
    """The account's journal, `coin@at` → its trade, as `orders.journal.trades` reads it: none yet, {}; unreadable,
    raised — never taken for no record."""
    from openinterests.account import files as account_files
    try:
        return json.loads((account_files.account_root(root, address, net) / JOURNAL_FILE).read_text()).get(
            "trades") or {}
    except FileNotFoundError:
        return {}


def record(root, net: str) -> "dict | None":
    got = AH._load(AH.folder(root, net) / FILE, {})
    return got or None


def kept_trades(trades) -> list:
    """THE TRADES AS THE RECORD KEEPS THEM (S3), oldest first: `{k: context.key, coin, side, opened_ms, closed_ms, net:
    dollars to the cent, stop: its status, r: to 0.01 for a *stop known* trade, else None, target: its price or None,
    target_status, exit: {kind, ms} or None}` (pre-order review S3, AD-82, AD-84: the target kept like the stop, how
    it ended)."""
    return [{"k": context.key(t), "coin": t["coin"], "side": t["side"], "opened_ms": int(t["opened_ms"]),
             "closed_ms": int(t["closed_ms"]), "net": str(t["net_usd"].quantize(CENTS)), "stop": t.get("stop_status"),
             "r": str(t["r"].quantize(HUNDREDTHS)) if t.get("stop_status") == STOP_KNOWN and t.get("r") is not None
             else None,
             "target": None if t.get("target") is None else str(t["target"]),
             "target_status": t.get("target_status", NOT_READ), "exit": t.get("ended")}
            for t in sorted(trades, key=lambda t: t["closed_ms"])]


def opening_review(row: dict) -> "dict | None":
    """THE REVIEW OF THE ORDER THAT OPENED THE TRADE (AD-82, AD-84), or None: its first item sent at or before the
    trade's first fill — an add's review, sent after it, never decides for the whole trade (review of 4d572ce1)."""
    its = row.get("reviews") or ()
    first = its[0] if its and isinstance(its[0], dict) else None
    if first is None or first.get("at") is None or row.get("opened_ms") is None:
        return None
    #: HYPERLIQUID MAY STAMP A FILL A LITTLE BEFORE OUR CLOCK'S PRESS (`orders.journal.SKEW_MS`, second review of
    #: 4d572ce1): the opening entry's own review is kept within it
    return first if int(first["at"]) <= int(row["opened_ms"]) + SKEW_MS else None


def g1_set(rows: list, near: "dict | None", previous: "list | None") -> "tuple[list, dict]":
    """G1'S ONE SET (pre-order review S3, AD-82, PO-REQ-83): each row's `target_near` — the context's « target under a
    day's move » (`context.target_near`, `near` by key; None this pass, the previous pass's kept), unless its opening
    entry was reviewed, whose recorded horizon's reason decides (`target_near` in, `target_far` out) — and the record's
    `g1`, `{keys, n, r}`: its trades with *stop known* and an R, r their summed R. The ticket's proof and the Trade
    journal's « Target too close · n » read it: one count."""
    before = {r.get("k"): r for r in previous or () if isinstance(r, dict)}
    out = []
    for row in rows:
        v = near.get(row["k"]) if near is not None else (before.get(row["k"]) or {}).get("target_near")
        reason = (opening_review(row) or {}).get("reason")
        if reason in ("target_near", "target_far"):
            v = reason == "target_near"
        out.append(dict(row, target_near=v))
    mine = [r for r in out if r["target_near"] is True and r.get("stop") == STOP_KNOWN and r.get("r") is not None]
    return out, {"keys": [r["k"] for r in mine], "n": len(mine),
                 "r": str(sum((D(r["r"]) for r in mine), D(0)).quantize(HUNDREDTHS))}


# -- the user's names of the profiles (S3: HR-REQ-59 to HR-REQ-62) -------------------------------------------------
#: THE ACCOUNT'S NAMES, BY A PROFILE'S DEFINITION — never by its rank or its figures: a name stays while the definition
#: exists, whatever a pass recomputes (HR-REQ-61) — and how many renames were made (the PRD's instrumentation)
NAMES_FILE = "history-names.json"
NAME_MAX = 40


def definition(profile: dict) -> str:
    """A LISTED PROFILE'S DEFINITION KEY: its `(dimension, value)` pairs in the table's order, as JSON."""
    return json.dumps([list(v) for v in profile["key"]], ensure_ascii=False, separators=(",", ":"))


def names(root, net: str) -> dict:
    """`{definition: the user's name}`, the account's; none yet or unreadable, {}."""
    got = AH._load(AH.folder(root, net) / NAMES_FILE, {})
    kept = got.get("names") if isinstance(got, dict) else None
    return {k: v for k, v in (kept or {}).items() if isinstance(k, str) and isinstance(v, str) and v}


def _control(ch: str) -> bool:
    import unicodedata
    return unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp")


def rename(root, net: str, key, name) -> dict:
    """THE USER NAMES A LISTED PROFILE (HR-REQ-59) — or clears its name, `name` empty (HR-REQ-62): `key` a definition
    listed now under What costs or What pays (`definition`), `name` stripped, at most `NAME_MAX` characters, no control
    character; else ValueError, nothing written. Returns `{key, name: the name kept or None, renames}`."""
    rec = record(root, net) or {}
    listed = {definition(p) for p in ((rec.get("profiles") or {}).get("costs") or [])
              + ((rec.get("profiles") or {}).get("pays") or [])}
    if not isinstance(key, str) or key not in listed:
        raise ValueError("Unknown profile")
    if not isinstance(name, str):
        raise ValueError("Not a name")
    name = name.strip()
    if len(name) > NAME_MAX:
        raise ValueError(f"At most {NAME_MAX} characters")
    if any(_control(c) for c in name):
        raise ValueError("Not a name")
    path = AH.folder(root, net) / NAMES_FILE
    kept = AH._load(path, {})
    kept = kept if isinstance(kept, dict) else {}
    got = dict(kept.get("names") or {})
    if got.get(key) == (name or None):                  # the same name again, or none cleared: nothing written
        return {"key": key, "name": name or None, "renames": int(kept.get("renames") or 0)}
    if name:
        got[key] = name
    else:
        got.pop(key, None)
    kept.update(names=got, renames=int(kept.get("renames") or 0) + 1)
    AH._keep(path, kept)
    if AH._load(path, None) != kept:                    # `_keep` swallows its OSError: never « saved » unwritten
        raise OSError(f"{NAMES_FILE} not written")
    return {"key": key, "name": name or None, "renames": kept["renames"]}


def journal_sha(root, net: str) -> "str | None":
    """The account's `journal.json` as bytes, hashed — None when it has none. Its content, never its mtime: the
    Journal's pass writes it at every view of the account (`orders.journal.reconcile`), changed or not."""
    import hashlib
    try:
        return hashlib.sha256((AH.folder(root, net) / JOURNAL_FILE).read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def due(root, net: str, now_ms: int) -> bool:
    """A PASS IS DUE (the pages' share kept): no record yet; the last pass not complete, a minute after it (a failed read
    is read again at the next view past its minute, never at every view); the last pass made by an older logic
    (`VERSION`); a record without its trades kept (S3: `kept_trades`; no baseline superseded); its context (S2) not
    complete, a minute after it; the account's `journal.json` changed since
    the last pass (a trade reconciled after it); or the fills kept — read on by Portfolio and by the pass — holding a
    fill newer than the last pass's."""
    rec = record(root, net)
    last = (rec or {}).get("last") or {}
    if not last:
        return True
    if last.get("status") != COMPLETE:
        return now_ms - int(last.get("at_ms") or 0) >= AH.EVERY_MS
    if (last.get("results") or {}).get("version") != VERSION:
        return True                                     # made by an older logic: its baseline replaced (`run`)
    if "trades" not in rec:
        return True                                     # S3: a record made before its trades were kept, brought up
    from openinterests.account import profiles as P
    if P.stale(rec.get("profiles")) and now_ms - int(last.get("at_ms") or 0) >= AH.EVERY_MS:
        return True                                     # S2: profiles of a short name split since, formed again
    if (last.get("context") or {}).get("status") != context.COMPLETE \
            and now_ms - int(last.get("at_ms") or 0) >= AH.EVERY_MS:
        return True                                     # S2: a context read pending or failed, finished a minute on
    if journal_sha(root, net) != last.get("journal_sha"):
        return True
    rows = AH.kept_fills(root, net)
    if rows is None:
        return True
    newest = max((int(x["time"]) for x in rows), default=None)
    if newest is not None and (last.get("last_fill_ms") is None or newest > last["last_fill_ms"]):
        return True
    #: A MONTH END PASSED AND NOT YET EVALUATED (value measure, C3: VM-REQ-47), a minute after the last pass at least
    return month_ends.due(root, net, now_ms, rec)


def _kept(res: dict) -> dict:
    """A set's results as the record keeps them: dollars to the cent, R to 0.01, an R not read « not read »."""
    out = dict(res, dollars=str(res["dollars"].quantize(CENTS)))
    out["r"] = NOT_READ if res["r"] is None else str(res["r"].quantize(HUNDREDTHS))
    return out


#: THE RESULTS' LOGIC, WRITTEN IN EACH SET: a baseline says which rules made it; a baseline of an older version is
#: replaced by the next complete pass and kept, dated, in `superseded` (2: a break-even stop no longer the entry's stop;
#: 3: a stop's trigger price never 0, a day's funding row counted, the funding read on from its newest day — S4)
VERSION = 3


def _results(trades, r_read: bool, at_ms: int, complete_from_ms) -> dict:
    return {"version": VERSION, "at_ms": at_ms, "date": datetime.fromtimestamp(at_ms / 1000, timezone.utc).strftime("%Y-%m-%d"),
            "all": _kept(result(trades, r_read)), "last_30": _kept(last_30(trades, r_read)), "stops": counts(trades),
            "complete_from_ms": complete_from_ms}


def run(root, net: str, address, *, now_ms: int, read, clock=time.perf_counter, warm=None, patience: float = 0.0,
        sleep=None, wait_clock=None) -> dict:
    """ONE PASS FOR THE ACCOUNT NAMED (`account_files.account(address)` around it): its reads through `read`, its record
    written — returned. Its reads: the fills and the funding (`account_history`, once a minute each — the account's view
    has read both just before, `pages.account_page`, so a pass seldom reads them), and `historicalOrders` only when the
    answer kept predates the newest fill: in the pages' share (150 a minute) that read holds 120 until answered
    (`budget.MOST`) and fits beside one small read, never beside two. Trades and dollars computed before the stop
    sources are judged (HR-REQ-74). `warm`: the context S2's market reads alone are made within (the relay's
    `budget.warming`), never S1's account reads. `patience`, `sleep`, `wait_clock`: how long S2's reads wait out the
    budget's refusals (`context.read`; none by default), S1's record written before."""
    start = clock()
    path = AH.folder(root, net) / FILE
    rec = AH._load(path, {})
    reads = {}

    def outcome(name, ok, said=None, **more):
        reads[name] = dict({"ok": True} if ok else {"ok": False, "reason": said if isinstance(said, str)
                                                    else said.reason()}, **more)
    said = _Said(read)
    fills = AH.account_fills(root, net, address, now_ms=now_ms, read=said)
    outcome("fills", fills is not None, said, **({} if fills is None else {
        "rows": len(fills["rows"]), "complete_from_ms": fills.get("complete_from_ms")}))
    funding = orders = None
    if fills is not None:
        newest = max((int(x["time"]) for x in fills["rows"]), default=None)
        orders, why = historical_orders(root, net, address, now_ms=now_ms, read=read, after_ms=newest)
        outcome("orders", orders is not None, why, **({} if orders is None else {"rows": len(orders)}))
        said = _Said(read)
        funding = AH.funding(root, net, address, now_ms=now_ms, read=said)
        outcome("funding", funding is not None, said, **({} if funding is None else {"rows": len(funding)}))
    last = {"at_ms": now_ms, "status": NOT_READ, "reads": reads}
    if fills is None or funding is None:
        #: NO FIGURE (HR-REQ-81): never an empty history; the next view reads again
        last["ms"] = {"total": round((clock() - start) * 1000)}
        rec["last"] = last
        AH._keep(path, rec)
        return rec
    trades = trades_of(fills["rows"], funding)
    dollars = result(trades, r_read=False)
    last["ms"] = {"trades_and_dollars": round((clock() - start) * 1000)}
    try:
        last["journal_sha"] = journal_sha(root, net)
        records = journal_records(root, net, address)
        outcome("journal", True, trades=len(records))
    except Exception as exc:                            # noqa: BLE001 — unread: R « not read »
        records = None
        outcome("journal", False, f"{type(exc).__name__}: {exc}")
    r_read = stops(trades, records, orders)
    #: THE TARGETS, KEPT LIKE THE STOPS, AND HOW EACH TRADE ENDED (pre-order review S3, AD-82, AD-84): S1's figures
    #: untouched
    targets(trades, records, orders)
    #: FUNDING SETTLED (the Journal's `SETTLE_MS`; independent review, 2026-12-16): read at least five minutes after the
    #: newest trade's last fill — a row of its last hour, stamped then, may not be served at once —, else the pass is not
    #: complete: no `latest`, no baseline, the next view again
    closed = max((t["closed_ms"] for t in trades), default=None)
    settled = closed is None or funding_read_ms(root, net) >= closed + SETTLE_MS
    if not settled:
        reads["funding"].update(settled=False)
    complete = r_read and settled
    last.update(status=COMPLETE if complete else PARTIAL, trades=dollars["trades"],
                last_fill_ms=max((int(x["time"]) for x in fills["rows"]), default=None),
                complete_from_ms=fills.get("complete_from_ms"))
    last["ms"]["total"] = round((clock() - start) * 1000)
    shown = _results(trades, r_read, now_ms, fills.get("complete_from_ms"))
    last["results"] = shown
    rec["last"] = last
    #: EACH TRADE AS THE SCREENS READ IT (S3: Portfolio's « Your trades », the asset tile, the journal's filters), the
    #: last pass's, written with S1's figures: the tiles never wait on the profiles and never recompute a trade (HR-REQ-117)
    from openinterests.coach import join
    previous = rec.get("trades")
    #: EACH ROW WITH ITS PREVIOUS PASS'S REVIEWS until this pass joins them, after S1's record is written (below)
    rec["trades"] = join.carried(kept_trades(trades), previous)
    if complete:
        rec["latest"] = shown
        if trades:
            old = rec.get("baseline")
            if old is not None and old.get("version") != VERSION:
                rec.setdefault("superseded", []).append(rec.pop("baseline"))
            rec.setdefault("baseline", shown)           # OKR-1's: the first complete pass holding a trade, never rewritten
    #: S1'S RECORD WRITTEN FIRST (HR-REQ-117): the account's tiles never wait on the context's reads
    AH._keep(path, rec)
    #: EACH REVIEWED ENTRY ON ITS TRADE (pre-order review S3, PO-REQ-87; coach spine AD-54, AD-58), at every pass, from
    #: the account's files: a join that fails keeps the previous pass's items, every row « not read »; S1's figures
    #: untouched
    try:
        rec["trades"], rec["joined"], last["reviews"] = _joined(root, net, address, trades, rec["trades"], previous,
                                                                rec.get("joined") or {}, orders, now_ms)
    except Exception as exc:                            # noqa: BLE001 — said; the rows keep their previous items
        import logging
        logging.getLogger(__name__).exception("reviews not joined")
        rec["trades"] = [dict(r, review=join.NOT_READ) for r in rec["trades"]]
        last["reviews"] = {"error": f"{type(exc).__name__}: {exc}"}
    #: THEN THE CONTEXT AND THE PROFILES (S2), after the stops, under the same reader: S1's figures untouched
    rows = near = None
    try:
        last["context"], profiled, rows, near = profile(root, net, trades, r_read, now_ms=now_ms, read=read,
                                                        clock=clock, warm=warm, patience=patience, sleep=sleep,
                                                        wait_clock=wait_clock)
        if profiled is not None:
            rec["profiles"] = profiled
    except Exception as exc:                            # noqa: BLE001 — S1's record kept; the next due pass again
        import logging
        logging.getLogger(__name__).exception("history profiles not computed")
        last["context"] = {"status": PARTIAL, "reasons": [f"{type(exc).__name__}: {exc}"]}
    #: G1'S ONE SET (pre-order review S3, AD-82): every row's « target under a day's move », the record's `g1`
    try:
        rec["trades"], rec["g1"] = g1_set(rec["trades"], near, previous)
    except Exception:                                   # noqa: BLE001 — the previous set kept; said in the log
        import logging
        logging.getLogger(__name__).exception("G1's set not computed")
    #: THE MONTH ENDS (value measure, C2: VM-REQ-05, VM-REQ-10), from a complete pass only, from its own trades and
    #: the profiles' rows (None while the context holds them back: the flags pending); no request
    if complete:
        try:
            last["month_ends"] = month_ends.update(root, net, trades, rows=rows,
                                                   complete_from_ms=fills.get("complete_from_ms"), now_ms=now_ms,
                                                   clock=clock)
        except Exception as exc:                        # noqa: BLE001 — the history insights kept; said, due a minute on
            import logging
            logging.getLogger(__name__).exception("month ends not computed")
            last["month_ends"] = {"error": f"{type(exc).__name__}: {exc}"}
        #: SPOTTING'S MEASURE BESIDE THEM (spotting S5; C7): each trade from an alert marked in the account's log, then
        #: its monthly reports, from this pass's trades with their reviews joined; no request
        try:
            from openinterests.spotting import report
            last["spotting"] = report.update(root, AH.folder(root, net), rec["trades"],
                                             complete_from_ms=fills.get("complete_from_ms"), now_ms=now_ms)
        except Exception as exc:                        # noqa: BLE001 — the history insights kept; the next pass again
            import logging
            logging.getLogger(__name__).exception("spotting's monthly report not computed")
            last["spotting"] = {"error": f"{type(exc).__name__}: {exc}"}
    #: S1'S `ms.total` STAYS S1'S: S2's time is its own (`last.context.ms`)
    AH._keep(path, rec)
    return rec


def _joined(root, net: str, address, trades, rows, previous, kept: dict, orders, now_ms: int) -> tuple:
    """`coach.join.run` on the account's own files: its review records, its journaled entries (`trading.json`, read as a
    file), the kept order history (None when this pass could not read it: « not read », AD-58)."""
    from openinterests.account import files as account_files
    from openinterests.coach import join
    folder = AH.folder(root, net)
    read_ms = AH._load(folder / ORDERS_FILE, {}).get("read_at_ms") if orders is not None else None
    return join.run(folder, account_files.account_root(root, address, net) / join.TRADING_FILE, orders, trades, rows,
                    previous, kept, now_ms, orders_read_ms=read_ms)


def _money(x: D) -> str:
    return str(x.quantize(CENTS))


def profile(root, net: str, trades, r_read: bool, *, now_ms: int, read, clock=time.perf_counter, warm=None,
            patience: float = 0.0, sleep=None, wait_clock=None) -> tuple:
    """THE CONTEXT OF EACH TRADE AND THE ACCOUNT'S PROFILES (S2: `account.context`, `account.profiles`): `(the pass's
    context — status, reasons, reads, coverage, timings —, the profiles as recorded, or None while a value they rest
    on is pending — the candles or the funding; the 1 % read's hours never hold them back —: the last ones formed stay,
    the per-trade rows `profiles.report` was given, or None with them: the month ends' flags, `account.month_ends`;
    each trade's « target under a day's move » by key, G1's set, `context.target_near`)`.
    The profiles: What costs and What pays, the groupings tried, each trade's values and
    names, each dimension's coverage, the 1 % read; R only while more than half of the trades have *stop known*."""
    from openinterests.account import profiles as P
    start = clock()
    try:
        from openinterests.market import capture
        categories = (capture.latest(root, now_ms=now_ms) or {}).get("categories") or {}
    except Exception:                                   # noqa: BLE001 — a first-DEX market is Crypto; others not read
        categories = {}
    got = context.read(root, net, trades, now_ms=now_ms, read=read, warm=warm, patience=patience, sleep=sleep,
                       clock=wait_clock)
    read_ms = round((clock() - start) * 1000)
    if not categories:
        #: NO TYPE READ FOR A DEPLOYED MARKET (the capture absent, unreadable or without categories): its Daily and 4h
        #: « not read » with that reason, the context partial — read again at the next due pass, never final
        for coin in {t["coin"] for t in trades if ":" in t["coin"]}:
            got["missing"][("categories", coin)] = ("failed", context.CATEGORIES_NOT_READ)
    tagged = context.tag(trades, got, now_ms=now_ms, categories=categories)
    #: G1'S « TARGET UNDER A DAY'S MOVE » (pre-order review S3, AD-82), by trade: never held back with the profiles
    near = {k: v.get("target_near") for k, v in tagged.items()}
    status, reasons = context.status(got)
    coverage = {d: {"read": 0, "not_read": 0, "pending": 0} for d in P.IDS}
    for t in tagged.values():
        for d, v in t["values"].items():
            coverage[d]["read" if v is not None else "pending" if d in t["pending"] else "not_read"] += 1
    said = {"status": status, "reasons": reasons, "reads": got["reads"], "stopped": got["stopped"],
            "coverage": coverage}
    if context.holds_profiles(got):
        said["ms"] = {"reads": read_ms, "total": round((clock() - start) * 1000)}
        return said, None, None, near
    rows = [{"key": context.key(t), "values": tagged[context.key(t)]["values"], "net": t["net_usd"],
             "closed_ms": t["closed_ms"], "r": t.get("r") if t.get("stop_status") == STOP_KNOWN else None}
            for t in sorted(trades, key=lambda t: t["closed_ms"])]
    rep = P.report(rows, r_read=r_read)
    gone = context.one_percent(trades, got, now_ms=now_ms)

    def kept(p):
        return dict(p, dollars=_money(p["dollars"]), r=None if p["r"] is None else str(p["r"].quantize(HUNDREDTHS)))
    said["ms"] = {"reads": read_ms, "total": round((clock() - start) * 1000)}
    return said, {
        "at_ms": now_ms, "trades": len(trades), "status": status, "tried": rep["tried"], "r_shown": rep["r_shown"],
        "costs": [kept(p) for p in rep["costs"]], "pays": [kept(p) for p in rep["pays"]],
        "listed": {"costs": len(rep["costs"]), "pays": len(rep["pays"])},
        "known_at_order": dict(P.KNOWN_AT_ORDER), "coverage": coverage,
        "per_trade": {k: dict(v, names=P.names(v["values"]), two=P.two(v["values"])) for k, v in tagged.items()},
        "one_percent": dict(gone, dollars=_money(gone["dollars"])), "ms": said["ms"]}, rows, near
