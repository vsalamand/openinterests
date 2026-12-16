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
Every read and write is the account's own: the caller names it (`account_files.account`) and gives the reader — the
relay's budgeted `_info`, in the pages' background share (`relay.Trading.insights_soon`)."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.account import history as AH
from openinterests.app import history_figures as hf

FILE = "history-insights.json"
ORDERS_FILE = "web-historical-orders.json"
#: OKR-1: THE ACCOUNT'S LAST 30 TRADES
LAST = 30
STOP_KNOWN, WITHOUT_STOP, NOT_KNOWN, NOT_READ = "stop known", "without a stop", "stop not known", "not read"
STATUSES = (STOP_KNOWN, WITHOUT_STOP, NOT_KNOWN)
#: A PASS: every read answered; the order history or the journal unread (dollars, no R); fills or funding unread
COMPLETE, PARTIAL = "complete", "partial"
CENTS, HUNDREDTHS = D("0.01"), D("0.01")


# -- the stop sources: None = does not cover the trade; [] = covers, no stop; else [(placed_ms, price), ...] ----------

def journal_stops(trade, records) -> "list | None":
    """THE PRODUCT'S OWN RECORD (HR-REQ-11): the journal's trade on the same market whose last exit fill is this trade's
    last fill — its initial stop, placed at its press (`at`)."""
    for rec in (records or {}).values():
        if rec.get("coin") != trade["coin"] or rec.get("exit_ms") is None or int(rec["exit_ms"]) != trade["closed_ms"]:
            continue
        if "long" in rec and bool(rec["long"]) != (trade["side"] == "Long"):
            continue
        return [] if rec.get("stop") is None else [(int(rec["at"]), D(str(rec["stop"])))]
    return None


def orders_by_oid(rows) -> dict:
    """Hyperliquid's order history, one row per status an order went through, as one entry per order: `{oid: {order,
    placed (its placement), status and at (its last status and its instant)}}`."""
    out = {}
    for row in rows or ():
        o = row["order"]
        got = out.setdefault(o["oid"], {"order": o, "placed": int(o["timestamp"]), "status": row["status"],
                                        "at": int(row["statusTimestamp"])})
        at = int(row["statusTimestamp"])
        if (at, row["status"] != "open") > (got["at"], got["status"] != "open"):
            got["status"], got["at"] = row["status"], at
    return out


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
            out.append((o["placed"], D(str(od["triggerPx"]))))
    return out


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


def loss_side(trade, placed_ms: int, price: D) -> bool:
    avg = entry_at(trade, placed_ms)
    return price < avg if trade["side"] == "Long" else price > avg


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
    """The account's closed trades, newest first, each with `net_usd` (after fees and funding) and `won`."""
    out = hf.rebuild(fills, funding)
    for t in out:
        t["net_usd"] = t["net"] + t["funding"]
        t["won"] = t["net_usd"] > 0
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
        judge(t, [journal_stops(t, records), order_stops(t, by_oid, first)])
    return True


def result(trades, r_read: bool = True) -> dict:
    """A SET'S RESULTS (HR-REQ-20, HR-REQ-21): its dollars over all its trades, its wins, and its R result — Σ R of its
    *stop known* trades — with their number; R None when not read."""
    known = [t for t in trades if t.get("stop_status") == STOP_KNOWN and t.get("r") is not None]
    return {"dollars": sum((t["net_usd"] for t in trades), D(0)), "trades": len(trades),
            "won": sum(1 for t in trades if t["won"]),
            "r": sum((t["r"] for t in known), D(0)) if r_read else None, "r_trades": len(known) if r_read else 0}


def listing_key(res: dict) -> D:
    """A set is listed by its dollar result, whatever the sign of its R (HR-REQ-29)."""
    return res["dollars"]


def last_30(trades, r_read: bool = True) -> dict:
    """OKR-1 (HR-REQ-22 to HR-REQ-24): the dollars of the account's last 30 trades, the R of its last 30 with *stop
    known* — each with its number, fewer when the account holds fewer."""
    newest = sorted(trades, key=lambda t: -t["closed_ms"])
    known = [t for t in newest if t.get("stop_status") == STOP_KNOWN and t.get("r") is not None][:LAST]
    recent = newest[:LAST]
    return {"dollars": sum((t["net_usd"] for t in recent), D(0)), "trades": len(recent),
            "r": sum((t["r"] for t in known), D(0)) if r_read else None, "r_trades": len(known) if r_read else 0}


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


def historical_orders(root, net: str, address, *, now_ms: int, read) -> tuple:
    """`(rows | None, reason | None)`: Hyperliquid's `historicalOrders`, read at most once a minute (a failed read
    included) and kept in the account's folder; the last read failed: None, never an older answer taken for the
    account's latest orders."""
    path = AH.folder(root, net) / ORDERS_FILE
    kept = AH._load(path, {"rows": None, "tried_ms": -AH.EVERY_MS, "reason": "unread"})
    if now_ms - kept["tried_ms"] >= AH.EVERY_MS:
        said = _Said(read)
        kept["tried_ms"] = now_ms
        try:
            got = said({"type": "historicalOrders", "user": address})
            if not isinstance(got, list):
                raise ValueError("historicalOrders: not a list")
            kept.update(rows=got, reason=None, read_at_ms=now_ms)
        except Exception as exc:                        # noqa: BLE001 — unread: R « not read », never « not known »
            kept.update(rows=None, reason=f"{type(exc).__name__}: {exc}")
        AH._keep(path, kept)
    return kept["rows"], kept["reason"]


def record(root, net: str) -> "dict | None":
    got = AH._load(AH.folder(root, net) / FILE, {})
    return got or None


def due(root, net: str) -> bool:
    """A PASS IS DUE (the pages' share kept): no record yet, the last pass not complete, or the fills kept — read on by
    Portfolio and by the pass — holding a fill newer than the last pass's."""
    rec = record(root, net)
    if not rec or (rec.get("last") or {}).get("status") != COMPLETE:
        return True
    rows = AH.kept_fills(root, net)
    if rows is None:
        return True
    newest = max((int(x["time"]) for x in rows), default=None)
    return newest is not None and (rec["last"].get("last_fill_ms") is None or newest > rec["last"]["last_fill_ms"])


def _kept(res: dict) -> dict:
    """A set's results as the record keeps them: dollars to the cent, R to 0.01, an R not read « not read »."""
    out = dict(res, dollars=str(res["dollars"].quantize(CENTS)))
    out["r"] = NOT_READ if res["r"] is None else str(res["r"].quantize(HUNDREDTHS))
    return out


def _results(trades, r_read: bool, at_ms: int, complete_from_ms) -> dict:
    return {"at_ms": at_ms, "date": datetime.fromtimestamp(at_ms / 1000, timezone.utc).strftime("%Y-%m-%d"),
            "all": _kept(result(trades, r_read)), "last_30": _kept(last_30(trades, r_read)), "stops": counts(trades),
            "complete_from_ms": complete_from_ms}


def run(root, net: str, address, *, now_ms: int, read, clock=time.perf_counter) -> dict:
    """ONE PASS FOR THE ACCOUNT NAMED (`account_files.account(address)` around it): its reads through `read`, its record
    written — returned. Its reads in this order — fills, order history, funding —: in the pages' share (150 a minute) a
    `historicalOrders` read holds 120 until answered (`budget.MOST`), so it fits beside one read of the minute's answered
    weight (21: the fills read on from the last kept), never beside two — read last, it would yield at every pass.
    Trades and dollars computed then, before the stop sources are judged (HR-REQ-74)."""
    from openinterests.orders import journal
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
        orders, why = historical_orders(root, net, address, now_ms=now_ms, read=read)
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
        records = journal.trades(root, address, net)
        outcome("journal", True, trades=len(records))
    except Exception as exc:                            # noqa: BLE001 — unread: R « not read »
        records = None
        outcome("journal", False, f"{type(exc).__name__}: {exc}")
    r_read = stops(trades, records, orders)
    last.update(status=COMPLETE if r_read else PARTIAL, trades=dollars["trades"],
                last_fill_ms=max((int(x["time"]) for x in fills["rows"]), default=None),
                complete_from_ms=fills.get("complete_from_ms"))
    last["ms"]["total"] = round((clock() - start) * 1000)
    shown = _results(trades, r_read, now_ms, fills.get("complete_from_ms"))
    last["results"] = shown
    rec["last"] = last
    if r_read:
        rec["latest"] = shown
        rec.setdefault("baseline", shown)               # OKR-1's: the first complete pass's, never rewritten
    AH._keep(path, rec)
    return rec
