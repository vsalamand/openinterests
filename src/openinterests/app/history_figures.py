"""THE FIGURES OF A HISTORY PERIOD (Portfolio mandate, lot B, §1.4) — pure, from the reads of `account_history`.

A period is one of Hyperliquid's rolling windows (`day`, `week`, `month`, `allTime`: « 24h · 7d · 30d · All »),
bounded by its first and last points. Its result is Hyperliquid's own: the last value of `pnlHistory`, the change of
the account's value without its deposits and withdrawals. It splits into four parts over the same bounds — an event
counts when its instant is after the first point (whose P&L is zero, everything before it included) and not after
the last — for All, everything up to the last point: Hyperliquid starts its `allTime` points after the account's first
deposit (Testnet, 2026-11-09: the deposit at 2026-08-31 07:20 UTC, the first point at 2026-09-02 22:50, worth 0):
- Trades: Σ `closedPnl` of the fills;
- Fees: Σ `fee` of the fills;
- Funding: Σ `usdc` of the funding rows;
- Open P&L change: the rest, result − (Trades − Fees + Funding) — the change of the unrealized P&L of the positions,
  opened before the period or in it, and the funding Hyperliquid stamps at a day's 00:00 when a bound falls in that
  day (§1.4, 0.33 ¢ measured on 30d and All).
A part whose read is missing is None — « Not available for this period » —, never zero; Open P&L change with it.
Trades and Fees are None too when the fills kept do not reach back to the period's start (Hyperliquid serves the
10 000 most recent only, `account_history.account_fills`): never a partial sum.
"""
from __future__ import annotations

from decimal import Decimal

D = Decimal
#: THE CHIPS AND THE PERIODS THEY ARE (§1.4)
CHIPS = {"24h": "day", "7d": "week", "30d": "month", "All": "allTime"}
#: THE TRANSFERS THAT ARE INTERNAL (§1.4): between the account's own DEXes or classes — no line
INTERNAL = ("accountClassTransfer",)


def _sum(rows, value) -> Decimal:
    return sum((D(str(value(x))) for x in rows), D(0))


def transfers(ledger, address: str, inside) -> list:
    """The deposits and withdrawals of the period, oldest first: `{time, amount, label, type}`, `amount` signed — what
    arrived (+) or left (−) the account. A `send` from the address to itself between two DEXes and an
    `accountClassTransfer` are internal: no line."""
    me, out = (address or "").lower(), []
    for x in ledger:
        if not inside(int(x["time"])):
            continue
        d = x["delta"]
        kind = d.get("type")
        if kind == "deposit":
            amount = D(d["usdc"])
        elif kind == "withdraw":
            amount = -D(d["usdc"])
        elif kind in ("internalTransfer", "send"):
            src, dst = d.get("user", "").lower(), d.get("destination", "").lower()
            value, fee = D(d["usdc"] if kind == "internalTransfer" else d["usdcValue"]), D(d.get("fee") or 0)
            if src == dst:
                continue                                # the address to itself: internal
            if dst == me:
                amount = value - fee if kind == "internalTransfer" else value   # 1 000 with a 1 fee: 999 arrived
            elif src == me:
                amount = -(value + fee) if kind == "send" else -value
            else:
                continue
        else:
            continue                                    # INTERNAL, and any type the mandate does not list
        out.append({"time": int(x["time"]), "amount": amount, "type": kind,
                    "label": "Deposit" if amount > 0 else "Withdrawal"})
    return out


def is_closing(x) -> bool:
    """A fill that closes, all or part of a position: « Close Long », « Close Short », a flip (« Long > Short »), or
    any fill Hyperliquid gives a realized P&L."""
    return x.get("dir", "").startswith("Close") or ">" in x.get("dir", "") or D(x.get("closedPnl") or 0) != 0


def closings(fills, inside) -> list:
    """The trades closed in the period, newest first: the closing fills of one order (`coin`, `oid`) grouped as one
    line — `{coin, oid, dir, time (its last fill), size, closed_pnl, fees}`. The Journal's trade (open → close, net
    after funding) is the app's record, by intention; this is the account's, the app's orders and the others."""
    out = {}
    for x in fills:
        if not inside(int(x["time"])) or not is_closing(x):
            continue
        g = out.setdefault((x["coin"], x["oid"]), {"coin": x["coin"], "oid": x["oid"], "dir": x["dir"], "time": 0,
                                                   "size": D(0), "closed_pnl": D(0), "fees": D(0)})
        g["time"] = max(g["time"], int(x["time"]))
        g["size"] += D(x["sz"])
        g["closed_pnl"] += D(x["closedPnl"])
        g["fees"] += D(x["fee"])
    return sorted(out.values(), key=lambda g: -g["time"])


def period_figures(portfolio, period: str, fills, funding, ledger, *, address=None) -> "dict | None":
    """A period's figures (§1.4), exact. `portfolio` is `account_history.portfolio`'s answer; `fills`
    (`account_fills`: rows and the instant they are complete from), `funding` and `ledger` its other reads, None when
    unread. `from_ms` is the period's first point — for All, the first event counted when it is older, so that the
    bounds said never start after a line listed. None without a portfolio read or a point in the period."""
    try:
        p = portfolio["periods"][period]
        pnl, value = p["pnlHistory"], p["accountValueHistory"]
        start, end = int(pnl[0][0]), int(pnl[-1][0])
    except (TypeError, KeyError, IndexError):
        return None

    def inside(ms: int) -> bool:
        return (period == "allTime" or start < ms <= end) and ms <= end
    result = D(str(pnl[-1][1]))
    out = {"period": period, "from_ms": start, "to_ms": end, "at_ms": portfolio.get("at_ms"),
           "fresh": portfolio.get("fresh"), "result": result,
           "curve": [(int(t), D(str(v))) for t, v in value],
           "trades": None, "fees": None, "funding": None, "open_change": None, "closed": None, "transfers": None}
    counted = []
    since = None if fills is None else fills.get("complete_from_ms")
    if fills is not None and (since is None or (period != "allTime" and since <= start)):
        mine = [x for x in fills["rows"] if inside(int(x["time"]))]
        out["trades"], out["fees"] = _sum(mine, lambda x: x["closedPnl"]), _sum(mine, lambda x: x["fee"])
        out["closed"] = closings(mine, inside)
        counted += mine
    if funding is not None:
        mine = [x for x in funding if inside(int(x["time"]))]
        out["funding"] = _sum(mine, lambda x: x["delta"]["usdc"])
        counted += mine
    if None not in (out["trades"], out["funding"]):
        out["open_change"] = result - (out["trades"] - out["fees"] + out["funding"])
    if ledger is not None and address:
        out["transfers"] = transfers(ledger, address, inside)
        counted += out["transfers"]
    out["from_ms"] = min([start] + [int(x["time"]) for x in counted])
    return out


def shown(figures: dict) -> dict:
    """The figures as the screen gives them (§1.4, rule adopted 2026-11-09): Trades, Fees and Funding rounded to the
    cent, the result rounded from its exact value, and Open P&L change the shown result less the other shown parts —
    the line adds up exactly; Open P&L change stays within two cents of its exact value (each rounding moves half a
    cent at most: 0.005 + 0.0149 + 0.005 + 0.0049 shows Open P&L change −0.01 for 0.0098). An unknown part stays
    None; Open P&L change with it."""
    #: IMPORTED HERE, NOT AT THE MODULE'S IMPORT: this module no longer loads the renderer when it is imported
    #: (`tests/test_go_digest_order_path.py`)
    from openinterests.app.market_page import _q as cents
    out = {k: None if figures[k] is None else cents(figures[k]) for k in ("result", "trades", "fees", "funding")}
    known = None not in out.values() and figures["open_change"] is not None
    out["open_change"] = out["result"] - (out["trades"] - out["fees"] + out["funding"]) if known else None
    return out


def _signed(x) -> Decimal:
    """A perps fill's signed size: + bought (« B »), − sold (« A »)."""
    return D(x["sz"]) if x["side"] == "B" else -D(x["sz"])


#: WHAT `round_trips` GIVES OF EACH TRADE, AND NOTHING MORE (D2: the Journal and History render these)
KEYS = ("coin", "side", "entry", "exit", "size", "opened_ms", "closed_ms", "net", "fees")


def _perps(x) -> bool:
    return "Long" in x.get("dir", "") or "Short" in x.get("dir", "")


def round_trips(fills) -> list:
    """THE TRADE JOURNAL'S TRADES (Portfolio mandate rev. 3 §1.4): the account's perps fills, market by market, from the
    position at zero to its return to zero — one closed trade each, newest first: `{coin, side, entry, exit, size,
    opened_ms, closed_ms, net, fees}`, `entry` and `exit` the size-weighted prices of its opening and closing parts,
    `size` the most it held, `net` Σ closedPnl − Σ fee of its fills. A flip (« Long > Short ») closes one and opens the
    next, its fee shared by size. A market whose first fill kept starts from a position (its opening older than the
    fills kept) has no trade until that position returns to zero: never a trade half-counted. Spot fills (no Long or
    Short in their direction) are not trades of the journal. `rebuild`'s trades, these keys only."""
    return [{k: g[k] for k in KEYS} for g in rebuild(fills)]


def netted(fills, funding) -> "list | None":
    """THE HISTORY SCREENS' TRADES (history report S4, HR-REQ-05, HR-REQ-105, HR-REQ-108; Vincent, 2026-12-16,
    recommendation 4): `round_trips`' trades, `net` after fees AND FUNDING — Σ closedPnl − Σ fee + the funding `rebuild`
    counts in it, hourly rows in [first fill, last fill] and its share of a day's row —, the one net the Trade journal,
    Trade history and the asset page's History show and their R divides. Funding not read: None, the trades unread —
    never a net without its funding under « After fees and funding »."""
    if funding is None:
        return None
    return [{**{k: g[k] for k in KEYS}, "net": g["net"] + g["funding"]} for g in rebuild(fills, funding)]


def rebuild(fills, funding=None) -> list:
    """THE ONE RECONSTRUCTION (D2), EACH TRADE WITH ITS DETAIL (history report, S1): `round_trips`' trades, newest first,
    each with `in_qty` (its filled entry quantity: the opening parts of its fills), `fills` (its own fills, in the order
    the position went through them; a flip's fill in both trades it ends and opens) and `funding`, the funding paid (−)
    or received (+) from its first fill to its last — None when `funding` is not read, never zero:
    - an hourly row of Hyperliquid's `userFunding`: counted when stamped in [first fill, last fill], both included —
      `testnet.funding_between`'s window, the Journal's;
    - A DAY'S ROW (`nSamples`: Hyperliquid compacts the rows older than about a week into one row per market and UTC
      day, stamped at its 00:00, its samples the day's hours from 00:00 to 23:00 — read on Mainnet 2026-12-16: MEME's
      8 hours of 2026-12-02 in one row of −2.599435): the trade's share is the part of that day's hours it held, each
      weighed by the size held then (`_day_shares`) — the whole row when it alone held the market that day; shared
      with another position, `funding_shared` True (each hour's payment unknown: the size held is the weight), and
      `funding_shared_usd` the absolute amount of the shared day rows it took part in — what its share can be off by at
      most (value measure, AD-29: the R bound); 0 when none is shared."""
    trades, open_, cut = _walk(fills)
    if funding is None:
        for g in trades:
            g["funding"], g["funding_shared"], g["funding_shared_usd"] = None, False, D(0)
        return trades
    hourly = [e for e in funding if (e.get("delta") or {}).get("nSamples") is None]
    daily = [e for e in funding if (e.get("delta") or {}).get("nSamples") is not None]
    window = _funding_window(hourly)
    shares = _day_shares(fills, trades, daily)
    for g in trades:
        part, shared, amount = shares.get(id(g), (D(0), False, D(0)))
        g["funding"] = window(g["coin"], g["opened_ms"], g["closed_ms"]) + part
        g["funding_shared"], g["funding_shared_usd"] = shared, amount
    return trades


HOUR_MS, DAY_HOURS = 3_600_000, 24
DAY_MS = DAY_HOURS * HOUR_MS


# -- the day's counts (coach spine AD-53; technical design of the pre-order review, AD-66) -----------------------------
#: ONE COUNT, ONE DAY: « entries today » and « trades opened today », on the UTC day, the two functions Risk's card, the
#: review's day line and its rules, and the circuit breaker count with


def is_perp(fill: dict) -> bool:
    """A PERP FILL, BY ITS COIN (Hyperliquid's naming): a spot pair is « @<index> » or « BASE/QUOTE », any other coin a
    perp — an auto-deleveraging or a settlement fill counted too, whatever its direction says (adversarial review of
    spotting's S3, finding 5); an outcome market's « #<n> » is no perp either, its size held by no perp dex's positions
    (delta review of spotting's S3, finding 1)."""
    coin = str(fill.get("coin") or "")
    return bool(coin) and not coin.startswith(("@", "#")) and "/" not in coin


def _today(fills, day_ms: int) -> list:
    start = int(day_ms) // DAY_MS * DAY_MS
    return [x for x in fills or () if is_perp(x) and start <= int(x["time"]) < start + DAY_MS]


def _moves(x) -> "tuple[Decimal, Decimal]":
    start = D(str(x.get("startPosition") or 0))
    return start, start + _signed(x)


def trades_opened_today(fills, day_ms: int) -> int:
    """TRADES OPENED TODAY (spotting's SP-REQ-40, Risk's « Trades per day »): the perp fills of the UTC day of `day_ms`
    that open a position from zero, or carry it through zero."""
    n = 0
    for x in _today(fills, day_ms):
        start, end = _moves(x)
        if (start == 0 and end != 0) or (start != 0 and end != 0 and (start > 0) != (end > 0)):
            n += 1
    return n


def entries_today(fills, coin: str, day_ms: int) -> int:
    """ENTRIES TODAY ON `coin`: the orders whose perp fills of the UTC day of `day_ms` open a position, grow it (adds
    included) or carry it through zero — one per order (`oid`), however many fills it took."""
    orders = set()
    for x in _today(fills, day_ms):
        if x["coin"] != coin:
            continue
        start, end = _moves(x)
        if end != 0 and (start == 0 or (start > 0) != (end > 0) or abs(end) > abs(start)):
            orders.add(x.get("oid", x.get("tid")))
    return len(orders)


def _day_shares(fills, trades, daily) -> dict:
    """`{id(trade): (its part of the days' rows, shared, the absolute amount of the shared rows it took part in)}`: each
    day's row of a market split over the closed trades that held it at that day's hours, by the size held at each hour
    (the position after the last fill at or before it)."""
    import bisect
    if not daily:
        return {}
    timeline = {}
    for x in _chained([x for x in fills or () if _perps(x)]):
        times, ends, first = timeline.setdefault(x["coin"], ([], [], D(x["startPosition"])))
        times.append(int(x["time"]))
        ends.append(D(x["startPosition"]) + _signed(x))
    held_by = {}
    for g in trades:
        held_by.setdefault(g["coin"], []).append(g)
    for rows in held_by.values():
        rows.sort(key=lambda g: g["opened_ms"])
    out = {}
    for e in daily:
        d = e["delta"]
        if d.get("type", "funding") != "funding" or d.get("coin") not in timeline:
            continue
        times, ends, first = timeline[d["coin"]]
        mine = held_by.get(d["coin"], [])
        opens = [g["opened_ms"] for g in mine]
        weights, total = {}, D(0)
        for k in range(DAY_HOURS):
            h = int(e["time"]) + k * HOUR_MS
            i = bisect.bisect_right(times, h) - 1
            size = abs(ends[i] if i >= 0 else first)
            if not size:
                continue
            total += size
            j = bisect.bisect_right(opens, h) - 1
            holder = mine[j] if j >= 0 and mine[j]["closed_ms"] >= h else None
            weights[id(holder) if holder is not None else None] = weights.get(
                id(holder) if holder is not None else None, D(0)) + size
        if not total:
            continue                                    # no position the fills show: outside every trade
        shared = len(weights) > 1
        for who, w in weights.items():
            if who is not None:
                part, was, amount = out.get(who, (D(0), False, D(0)))
                out[who] = (part + D(str(d["usdc"])) * w / total, was or shared,
                            amount + (abs(D(str(d["usdc"]))) if shared else D(0)))
    return out


def left_out(fills) -> dict:
    """WHAT THE TRADES DO NOT HOLD OF THE FILLS' DOLLARS (HR-REQ-28), each Σ closedPnl − Σ fee: `cut` (positions older than
    the fills kept, until they return to zero), `open` (positions still open), by market, and `spot` (spot fills) — so
    that Σ closedPnl − Σ fee of every fill = Σ the trades' `net` + these, exactly."""
    _trades, open_, cut = _walk(fills)
    spot = sum((D(x.get("closedPnl") or 0) - D(x["fee"]) for x in fills or () if not _perps(x)), D(0))
    return {"cut": cut, "open": {c: g["net"] for c, g in open_.items()}, "spot": spot}


def open_trades(fills) -> dict:
    """`{coin: the trade still open}` (`_walk`'s, the Journal's reconstruction), a position older than the fills kept left
    out: `coin`, `side`, `entry` (the size-weighted price of its opening parts), `in_qty`, `opened_ms`, `fills`, `held`
    (its signed size after its last fill) and `added_ms` (its last fill that opened or grew it)."""
    out = {}
    for coin, g in _walk(fills)[1].items():
        opening = "B" if g["side"] == "Long" else "A"
        out[coin] = {**{k: g[k] for k in ("coin", "side", "in_qty", "opened_ms", "fills")},
                     "entry": g["in_val"] / g["in_qty"],
                     "held": D(g["fills"][-1]["startPosition"]) + _signed(g["fills"][-1]),
                     "added_ms": max(int(x["time"]) for x in g["fills"] if x["side"] == opening)}
    return out


def _funding_window(funding):
    """`(coin, from_ms, to_ms) → Σ delta.usdc` of the funding rows in [from_ms, to_ms] — `testnet.funding_between`'s rows
    and bounds, by prefix sums: 10 000 fills' trades against years of hourly rows in well under a second."""
    import bisect
    by_coin = {}
    for e in funding:
        d = e.get("delta") or {}
        if d.get("type", "funding") == "funding" and d.get("coin") is not None:
            by_coin.setdefault(d["coin"], []).append((int(e["time"]), D(str(d["usdc"]))))
    sums = {}
    for coin, rows in by_coin.items():
        rows.sort(key=lambda r: r[0])
        acc, total = [D(0)], D(0)
        for _t, v in rows:
            total += v
            acc.append(total)
        sums[coin] = ([t for t, _v in rows], acc)

    def between(coin, start_ms, end_ms) -> Decimal:
        if coin not in sums:
            return D(0)
        times, acc = sums[coin]
        return acc[bisect.bisect_right(times, int(end_ms))] - acc[bisect.bisect_left(times, int(start_ms))]
    return between


def _walk(fills) -> tuple:
    """`(closed trades newest first, {coin: the trade still open}, {coin: Σ closedPnl − fee of the positions cut})`."""
    out, open_, cut = [], {}, {}
    perps = [x for x in fills or () if _perps(x)]
    for x in _chained(perps):
        coin, start, delta = x["coin"], D(x["startPosition"]), _signed(x)
        px, fee, pnl, t = D(x["px"]), D(x["fee"]), D(x.get("closedPnl") or 0), int(x["time"])
        end = start + delta
        cur = open_.get(coin)
        if cur is None and start != 0:
            mine = fee
            if end == 0 or (start > 0) != (end > 0):
                open_.pop(coin, None)                   # the older position ends: nothing of it counted
                if end != 0:                            # a flip opens a trade wholly seen
                    part = abs(end) / abs(delta)
                    open_[coin] = _new(coin, end, px, t, fee * part, x)
                    mine = fee - fee * part
            cut[coin] = cut.get(coin, D(0)) + pnl - mine
            continue
        if cur is None:
            open_[coin] = _new(coin, end, px, t, fee, x)
            continue
        cur["fills"].append(x)
        closing = min(abs(delta), abs(start)) if (start > 0) != (delta > 0) else D(0)
        opening = abs(delta) - closing
        flip = end != 0 and (start > 0) != (end > 0)
        #: ITS FEE BY SIZE: the closing part's to this trade, the opening part's to this one too — or, a flip, to the next
        mine = fee * closing / abs(delta) + (D(0) if flip else fee * opening / abs(delta))
        cur["fees"] += mine
        cur["net"] += pnl - mine
        if closing:
            cur["out_qty"] += closing
            cur["out_val"] += closing * px
        if opening and not flip:
            cur["in_qty"] += opening
            cur["in_val"] += opening * px
        cur["size"] = max(cur["size"], abs(end))
        if end == 0 or ((start > 0) != (end > 0)):
            out.append(_closed(cur, t))
            del open_[coin]
            if end != 0:                                # a flip: the rest opens the next trade
                part = abs(end) / abs(delta)
                open_[coin] = _new(coin, end, px, t, fee * part, x)
    return sorted(out, key=lambda g: -g["closed_ms"]), open_, cut


def _chained(fills) -> list:
    """The fills in the order the position went through them: by time, and the fills of one instant — one order
    filled against several, their order in the answer not the book's (Testnet, NIL, 2026-10-14: the close of 1 647 from
    2 422 listed after the close of 775 from 775) — chained, each starting where the one before ended."""
    by_coin = {}
    for x in sorted(fills, key=lambda r: (int(r["time"]), r.get("tid") or 0)):
        by_coin.setdefault(x["coin"], []).append(x)
    out = []
    for rows in by_coin.values():
        pos, i = None, 0
        while i < len(rows):
            j = i
            while j < len(rows) and rows[j]["time"] == rows[i]["time"]:
                j += 1
            group = rows[i:j]
            if len(group) > 1:
                ends = {D(x["startPosition"]) + _signed(x) for x in group}
                left, chain = list(group), []
                cur = pos
                while left:
                    nxt = next((x for x in left if cur is not None and D(x["startPosition"]) == cur), None) or \
                        next((x for x in left if D(x["startPosition"]) not in ends), None) or left[0]
                    chain.append(nxt)
                    left.remove(nxt)
                    cur = D(nxt["startPosition"]) + _signed(nxt)
                group = chain
            out += group
            pos = D(group[-1]["startPosition"]) + _signed(group[-1])
            i = j
    return sorted(out, key=lambda r: int(r["time"]))


def _new(coin, end, px, t, fee, x) -> dict:
    return {"coin": coin, "side": "Long" if end > 0 else "Short", "in_qty": abs(end), "in_val": abs(end) * px,
            "out_qty": D(0), "out_val": D(0), "size": abs(end), "opened_ms": t, "fees": fee, "net": -fee, "fills": [x]}


def _closed(g: dict, t: int) -> dict:
    return {"coin": g["coin"], "side": g["side"], "entry": g["in_val"] / g["in_qty"],
            "exit": g["out_val"] / g["out_qty"] if g["out_qty"] else None, "size": g["size"],
            "opened_ms": g["opened_ms"], "closed_ms": t, "net": g["net"], "fees": g["fees"], "in_qty": g["in_qty"],
            "fills": g["fills"]}
