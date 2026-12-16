"""THE HISTORY INSIGHTS' DATA (epic history report, S1; `account.insights`): each closed trade of an account with its net
after fees and funding, its stop status from every stop source and its R; both last-30 results recorded only from
complete reads; the pass in the pages' background share, the account's own files. One test per row of the story's I/O
matrix, on synthetic fills, journals and orders (HR-REQ-27 and HR-REQ-28: `test_history_insights_kept`)."""
from __future__ import annotations

import json
import time
from decimal import Decimal as D

from openinterests.account import files as af, history as AH, insights as I
from openinterests.app import history_figures as hf
from openinterests.orders import budget as B
from tests.test_trade_journal_round_trips import fill as _fill

A, B2 = "0x" + "a1" * 20, "0x" + "b7" * 20
NET = "testnet"
T = 1_793_000_000_000
H = 3_600_000
NOW = T + 400 * H


def fill(t, side, sz, start, px, *, oid, pnl="0", fee="0.01", coin="BTC", tid=None, d=None):
    return dict(_fill(t, side, sz, start, px, pnl=pnl, fee=fee, d=d, coin=coin, tid=tid if tid is not None else t),
                oid=oid)


def long_trade(t, *, entry="100", exit="120", sz="1", oid, coin="BTC", fee="0.01", hold=H):
    """A long of `sz` opened at `t` (its order and fill `oid`), closed `hold` later (order and fill `oid + 1`)."""
    pnl = str((D(exit) - D(entry)) * D(sz))
    return [fill(t, "B", sz, "0", entry, oid=oid, coin=coin, fee=fee, tid=oid),
            fill(t + hold, "A", sz, sz, exit, oid=oid + 1, pnl=pnl, coin=coin, fee=fee, tid=oid + 1)]


def short_trade(t, *, entry="100", exit="90", sz="1", oid, coin="BTC", fee="0.01", hold=H):
    """A short of `sz` sold at `t` (its order and fill `oid`), bought back `hold` later (order and fill `oid + 1`)."""
    pnl = str((D(entry) - D(exit)) * D(sz))
    return [fill(t, "A", sz, "0", entry, oid=oid, coin=coin, fee=fee, tid=oid),
            fill(t + hold, "B", sz, "-" + sz, exit, oid=oid + 1, pnl=pnl, coin=coin, fee=fee, tid=oid + 1)]


def funding_row(coin, usdc, t, n=None):
    delta = {"type": "funding", "coin": coin, "usdc": usdc, "szi": "1.0", "fundingRate": "0.0000125"}
    return {"time": t, "hash": "0x" + "0" * 64, "delta": dict(delta, nSamples=n) if n is not None else delta}


def order(oid, t, *, otype="Stop Market", side="A", px="90", status="open", at=None, coin="BTC"):
    """Hyperliquid's `historicalOrders` rows of one order: placed (« open »), then its last status at `at`."""
    o = {"coin": coin, "side": side, "limitPx": px, "sz": "0.0", "oid": oid, "timestamp": t, "triggerPx": px,
         "isTrigger": otype.startswith(("Stop", "Take")), "orderType": otype, "reduceOnly": True, "origSz": "0.0"}
    rows = [{"order": o, "status": "open", "statusTimestamp": t}]
    return rows if status == "open" else [{"order": o, "status": status, "statusTimestamp": at}] + rows


def entry_order(oid, t, coin="BTC", side="B"):
    return order(oid, t, otype="Market", side=side, px="0", status="filled", at=t, coin=coin)


class Hyperliquid:
    """`info`'s double, per account: fills, funding, orders; `down` names the request types that fail; every body kept."""

    def __init__(self):
        self.fills, self.funding, self.orders, self.asked, self.down = {}, {}, {}, [], set()
        #: `{type: n}`: that request's n-th answer and the next ones lost — a read stopped mid-pages
        self.lost_from = {}
        #: S2'S MARKET READS (`account.context`), kept apart from the account's (`asked`): `{(coin, interval): candles}`,
        #: `{coin: [fundingHistory rows]}` — none by default; `log` every body, account's and market's, in order
        self.candles, self.rates, self.market, self.log = {}, {}, [], []
        #: CALLED ONCE, AT THE FIRST MARKET READ: what is on disk then
        self.at_first_market = None
        #: THE BODIES READ IN THE WRONG SHARE: a market read not warm (`budget.warming`), an account read warm
        self.wrong_share = []

    def __call__(self, body):
        self.log.append(body)
        if (body["type"] in ("candleSnapshot", "fundingHistory")) != B._WARM.get():
            self.wrong_share.append(body["type"])
        if body["type"] in ("candleSnapshot", "fundingHistory"):
            if not self.market and self.at_first_market is not None:
                self.at_first_market()
            self.market.append(body)
            if body["type"] in self.down:
                raise OSError(f"{body['type']} down")
            if body["type"] == "candleSnapshot":
                r = body["req"]
                return [k for k in self.candles.get((r["coin"], r["interval"]), [])
                        if r["startTime"] <= k["t"] <= r["endTime"]]
            return [x for x in self.rates.get(body["coin"], []) if body["startTime"] <= x["time"] <= body["endTime"]]
        self.asked.append(body)
        if body["type"] in self.down:
            raise OSError(f"{body['type']} down")
        n = sum(1 for b in self.asked if b["type"] == body["type"])
        if body["type"] in self.lost_from and n >= self.lost_from[body["type"]]:
            raise OSError(f"{body['type']} page {n} lost")
        user = body["user"]
        rows = sorted(self.fills.get(user, []), key=lambda x: x["time"])
        if body["type"] == "userFills":
            return rows[::-1][:AH.FILLS_CAP]
        if body["type"] == "userFillsByTime":
            return [x for x in rows if x["time"] >= body["startTime"]][:AH.FILLS_CAP]
        if body["type"] == "userFunding":
            return [x for x in self.funding.get(user, []) if x["time"] >= body["startTime"]][:500]
        if body["type"] == "historicalOrders":
            return list(self.orders.get(user, []))
        raise AssertionError(f"not a read of the history: {body}")


def journal_of(root, account, trades: dict) -> None:
    """The product's records of `account` (`orders.journal`'s `journal.json`), as its pass leaves them."""
    p = af.account_root(root, account, NET) / "journal.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"trades": trades}))


def record(coin, at, exit_ms, stop, long=True):
    return {"coin": coin, "at": at, "exit_ms": exit_ms, "stop": stop, "long": long, "status": "reconciled"}


def run(root, hl, account=A, now_ms=NOW):
    """A pass as the relay makes it (`insights_soon`: S2's market reads warm); the double's reads each in its share."""
    with af.account(account):
        got = I.run(root, NET, account, now_ms=now_ms, read=hl, warm=B.warming)
    assert not getattr(hl, "wrong_share", []), f"read in the wrong share: {hl.wrong_share}"
    return got


def judged(fills, *, records=None, orders=None, funding=()):
    trades = I.trades_of(fills, list(funding))
    I.stops(trades, records if records is not None else {}, orders if orders is not None else [])
    return trades


# -- HR-REQ-01, HR-REQ-02, HR-REQ-09: two accounts read, one history and one record each ------------------------------

def test_two_accounts_each_its_own_reads_its_own_history_and_record(tmp_path):
    hl = Hyperliquid()
    hl.fills[A] = long_trade(T, oid=10)
    hl.fills[B2] = long_trade(T, oid=20, exit="90") + long_trade(T + 2 * H, oid=30)
    hl.funding[A] = [funding_row("BTC", "-0.5", T + H // 2)]
    hl.orders[A], hl.orders[B2] = [], []
    a, b = run(tmp_path, hl, A), run(tmp_path, hl, B2)
    assert a["latest"]["all"]["trades"] == 1 and a["latest"]["all"]["dollars"] == "19.48"
    assert b["latest"]["all"]["trades"] == 2 and b["latest"]["all"]["dollars"] == "9.96"
    for who in (A, B2):
        kept = json.loads((af.account_root(tmp_path, who, NET) / I.FILE).read_text())
        assert kept["latest"] == (a if who == A else b)["latest"]
    assert {(x["type"], x["user"]) for x in hl.asked} == {(k, u) for u in (A, B2)
                                                          for k in ("userFills", "userFunding", "historicalOrders")}


# -- HR-REQ-03, HR-REQ-04, HR-REQ-07, HR-REQ-08: cut, open, spot ----------------------------------------------------

def test_the_same_trades_as_round_trips_cut_open_and_spot_out_of_every_figure():
    fills = [fill(T, "A", "1", "2", "100", oid=1, pnl="5"),                  # an older long, cut: its end only
             fill(T + 1, "A", "1", "1", "101", oid=2, pnl="6"),
             fill(T + 2, "B", "10", "0", "1", oid=3, d="Buy", coin="@107")] \
        + long_trade(T + 5, oid=4) \
        + [fill(T + 9 * H, "B", "1", "0", "100", oid=6, coin="ETH")]        # still open
    rebuilt = hf.rebuild(fills, [])
    assert [{k: g[k] for k in hf.KEYS} for g in rebuilt] == hf.round_trips(fills)
    [t] = I.trades_of(fills, [])
    assert t["opened_ms"] == T + 5 and t["in_qty"] == D(1) and [x["oid"] for x in t["fills"]] == [4, 5]
    assert I.result([t])["dollars"] == D("19.98")
    gaps = hf.left_out(fills)
    assert gaps["cut"] == {"BTC": D("10.98")} and gaps["open"] == {"ETH": D("-0.01")} and gaps["spot"] == D("-0.01")


# -- HR-REQ-05, HR-REQ-06: net and won ----------------------------------------------------------------------------

def test_the_net_counts_fees_and_the_funding_inside_the_trade_a_net_of_zero_is_not_won():
    fills = long_trade(T, oid=1) + long_trade(T + 3 * H, entry="100", exit="100.02", oid=3)
    rows = [funding_row("BTC", "-0.25", T), funding_row("BTC", "-0.25", T + H),   # its first and last fill: in
            funding_row("BTC", "-7", T + 2 * H),                                     # between the two trades: out
            funding_row("ETH", "-9", T + H // 2)]                                    # another market: out
    later, first = I.trades_of(fills, rows)
    assert first["funding"] == D("-0.5") and first["net_usd"] == D("20") - D("0.02") - D("0.5") and first["won"]
    assert later["net_usd"] == D("0") and not later["won"]
    assert I.result([first, later])["won"] == 1
    #: THE FUNDING NOT READ: no net, never the one without it
    assert all(t["net_usd"] is None and t["won"] is None for t in I.trades_of(fills, None))


def test_a_day_s_row_of_funding_is_the_trade_s_when_it_alone_held_the_market_that_day_else_shared_by_size():
    """Hyperliquid compacts funding older than about a week into one row per market and UTC day, stamped at its 00:00
    (MEME, Mainnet 2026-12-02: 8 hours in one row of −2.599435, the trade opened at 15:28)."""
    day = T - T % (24 * H)
    alone = long_trade(day + 15 * H + 1, oid=1)                              # holds 16:00 only
    [t] = I.trades_of(alone, [funding_row("BTC", "-2.6", day, n=1)])
    assert t["funding"] == D("-2.6") and not t["funding_shared"]
    two = long_trade(day + 3 * H + 1, oid=1, sz="1") + long_trade(day + 10 * H + 1, oid=3, sz="3")
    second, first = I.trades_of(two, [funding_row("BTC", "-4", day, n=2)])
    assert (first["funding"], second["funding"]) == (D("-1"), D("-3")) and first["funding_shared"]


def test_each_day_s_row_is_the_sum_of_the_trades_shares_and_the_share_no_trade_held():
    """Σ of the trades' shares of a day's row + the share of the hours no closed trade held (here a position opened at
    20:00, still open: 4 hours of 2) = the row's `usdc` — none lost, none counted twice."""
    day = T - T % (24 * H)
    fills = long_trade(day + 3 * H + 1, oid=1, sz="1") + long_trade(day + 10 * H + 1, oid=3, sz="3") \
        + [fill(day + 20 * H - 1, "B", "2", "0", "100", oid=5, tid=5)]
    row = funding_row("BTC", "-12", day, n=6)
    trades = I.trades_of(fills, [row])
    held_by_none = D("-12") * D(8) / D(12)                                  # 8 of the day's 12 size-hours
    assert sum((t["funding"] for t in trades), D(0)) + held_by_none == D(row["delta"]["usdc"])
    assert all(t["funding_shared"] for t in trades) and I.result(trades)["funding_shared"] == 2


# -- HR-REQ-10 to HR-REQ-13: the stop sources --------------------------------------------------------------------

def test_the_product_record_alone_gives_the_stop_of_the_trade_it_matched():
    fills = long_trade(T, oid=1)
    [t] = judged(fills, records={"BTC@1": record("BTC", T - 5000, T + H, "90")}, orders=[])
    assert (t["stop_status"], t["entry_stop"], t["stop_ms"]) == (I.STOP_KNOWN, D("90"), T - 5000)
    [t] = judged(fills, records={"BTC@1": record("BTC", T - 5000, T + H + 1, "90")}, orders=[])
    assert t["stop_status"] == I.NOT_KNOWN                                   # another exit: not this trade


def test_the_order_history_alone_gives_its_stops_and_both_sources_their_earliest():
    fills = long_trade(T, oid=5)
    orders = order(1, T - 10 * H, otype="Limit", side="B", status="filled", at=T - 10 * H) + entry_order(5, T) \
        + order(7, T + 60_000, px="95", status="canceled", at=T + H)
    [t] = judged(fills, orders=orders)
    assert (t["stop_status"], t["entry_stop"]) == (I.STOP_KNOWN, D("95"))
    [t] = judged(fills, records={"k": record("BTC", T - 5000, T + H, "92")}, orders=orders)
    assert (t["entry_stop"], t["stop_ms"]) == (D("92"), T - 5000)


def test_a_break_even_stop_then_a_loss_side_one_the_later_is_the_entry_stop():
    fills = long_trade(T, oid=5)
    orders = order(1, T - 10 * H, otype="Limit", side="B", status="filled", at=T - 10 * H) + entry_order(5, T) \
        + order(7, T + 1000, px="100", status="canceled", at=T + 2000) + order(8, T + 2000, px="97", status="canceled",
                                                                              at=T + H)
    [t] = judged(fills, orders=orders)
    assert t["entry_stop"] == D("97")


def test_a_stop_within_the_round_trip_s_taker_fees_of_the_entry_is_break_even_never_the_entry_stop():
    """Mainnet, 2026-12-16: a BTC long at 52,510.93, a stop at 52,510 set ten seconds in: risk 0.04 $, R −109. Within
    0.09 % of the entry (two taker fees) a stop is at break even: the trade is without a stop, its dollars only."""
    for make, side, close, px, status in ((long_trade, "B", "A", "99.92", I.WITHOUT_STOP),
                                          (long_trade, "B", "A", "99.9", I.STOP_KNOWN),
                                          (short_trade, "A", "B", "100.08", I.WITHOUT_STOP),
                                          (short_trade, "A", "B", "100.1", I.STOP_KNOWN)):
        fills = make(T, oid=5)
        orders = order(1, T - 10 * H, otype="Limit", side=side, status="filled", at=T - 10 * H) \
            + entry_order(5, T, side=side) + order(7, T + 10_000, px=px, side=close, status="canceled", at=T + H)
        [t] = judged(fills, orders=orders)
        assert (t["stop_status"], t["r"] is None) == (status, status != I.STOP_KNOWN), (side, px)


def test_a_previous_trade_s_stop_and_one_cancelled_before_the_first_fill_never_count():
    fills = long_trade(T - 5 * H, oid=1) + long_trade(T, oid=5)
    orders = order(0, T - 20 * H, otype="Limit", side="B", status="filled", at=T - 20 * H) \
        + entry_order(1, T - 5 * H) + order(3, T - 5 * H + 10, px="80", status="reduceOnlyCanceled", at=T - 4 * H) \
        + order(4, T - 60_000, px="85", status="canceled", at=T - 30_000) + entry_order(5, T) \
        + order(6, T - 90_000, px="99", status="rejected", at=T + 10)
    later, first = judged(fills, orders=orders)
    assert (first["stop_status"], first["entry_stop"]) == (I.STOP_KNOWN, D("80"))
    assert later["stop_status"] == I.WITHOUT_STOP


def test_another_market_s_stop_on_the_same_side_never_counts():
    """BTC and ETH longs at once, ETH's loss-side stop placed first: BTC's entry stop and R are its own stop's."""
    fills = long_trade(T, oid=5) + long_trade(T + 10, oid=50, coin="ETH")
    orders = order(1, T - H, otype="Limit", side="B", status="filled", at=T - H) + entry_order(5, T) \
        + entry_order(50, T + 10, coin="ETH") + order(60, T + 20, px="90", coin="ETH", status="canceled", at=T + H) \
        + order(7, T + 30, px="95", status="canceled", at=T + H)
    by_coin = {t["coin"]: t for t in judged(fills, orders=orders)}
    assert (by_coin["BTC"]["entry_stop"], by_coin["BTC"]["stop_ms"], by_coin["BTC"]["r"]) == (D("95"), T + 30, D("4.00"))
    assert by_coin["ETH"]["entry_stop"] == D("90")


def test_a_short_s_entry_stop_is_its_earliest_stop_above_its_entry_on_the_buy_side():
    """A short closes by buying: its stops are buy-side trigger orders, on the loss side above its average entry; an
    earlier one below it (on the gain side) is no entry stop."""
    fills = short_trade(T, oid=5)
    orders = order(1, T - H, otype="Limit", side="B", status="filled", at=T - H) + entry_order(5, T, side="A") \
        + order(6, T + 5, side="B", px="95", status="canceled", at=T + 10) \
        + order(7, T + 10, side="B", px="105", status="canceled", at=T + H) \
        + order(8, T + 8, side="A", px="110", status="canceled", at=T + H)       # a sell-side trigger: not its stop
    [t] = judged(fills, orders=orders)
    #: (10 − 0.02) ÷ (1 × |100 − 105|)
    assert (t["side"], t["stop_status"], t["entry_stop"], t["stop_ms"], t["r"]) == \
        ("Short", I.STOP_KNOWN, D("105"), T + 10, D("2.00"))


def test_an_order_s_placement_is_the_earliest_of_its_rows():
    early, late = order(7, T, px="95", status="canceled", at=T + H)
    late = dict(late, order=dict(late["order"], timestamp=T + 500))
    assert I.orders_by_oid([late, early])[7]["placed"] == T


# -- HR-REQ-14, HR-REQ-15, HR-REQ-18: apart from R -----------------------------------------------------------------

def test_covered_without_a_loss_side_stop_no_source_and_a_history_too_short_dollars_only():
    fills = long_trade(T, oid=5)
    old = order(1, T - H, otype="Limit", side="B", status="filled", at=T - H)
    without = judged(fills, orders=old + entry_order(5, T) + order(7, T + 1000, px="101"))[0]
    unknown = judged(fills, orders=old)[0]                                   # its entry order not in the answer
    short = judged(fills, orders=entry_order(5, T) + order(7, T + 1000, px="95"))[0]   # its entry the oldest
    assert [t["stop_status"] for t in (without, unknown, short)] == [I.WITHOUT_STOP, I.NOT_KNOWN, I.NOT_KNOWN]
    assert all(t["r"] is None for t in (without, unknown, short))
    got = I.result([without, unknown, short])
    assert got["dollars"] == 3 * D("19.98") and got["r"] == D(0) and got["r_trades"] == 0


# -- HR-REQ-16, HR-REQ-17, HR-REQ-20, HR-REQ-21: R --------------------------------------------------------------------

def test_r_is_the_net_over_the_risk_at_the_entry_stop_a_moved_stop_keeps_it_r_results_carry_their_count():
    fills = [fill(T, "B", "1", "0", "100", oid=5), fill(T + 10, "B", "1", "1", "110", oid=6),
             fill(T + H, "A", "2", "2", "120", oid=7, pnl="30")] + long_trade(T + 2 * H, oid=9, exit="95")
    orders = order(1, T - H, otype="Limit", side="B", status="filled", at=T - H) + entry_order(5, T) \
        + order(20, T + 5, px="90", status="canceled", at=T + 100) + order(21, T + 100, px="115", status="triggered",
                                                                           at=T + H) \
        + entry_order(9, T + 2 * H) + order(22, T + 2 * H + 1, px="90", status="canceled", at=T + 3 * H)
    loser, winner = judged(fills, orders=orders)
    #: 30 − 0.03 of fees over 2 × |105 − 90| = 30: its entry stop, never the 115 it was moved to
    assert winner["in_qty"] == D(2) and winner["entry"] == D(105) and winner["r"] == D("1.00")
    assert loser["r"] == D("-0.50")                                          # (−5 − 0.02) ÷ 10, the net to the cent
    got = I.result([winner, loser])
    assert (got["r"], got["r_trades"], got["trades"]) == (D("0.50"), 2, 2)


# -- HR-REQ-19, HR-REQ-26: the order history read fails --------------------------------------------------------------

def test_the_order_history_unread_every_r_not_read_no_trade_stop_not_known_no_baseline(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.down = long_trade(T, oid=5), {"historicalOrders"}
    journal_of(tmp_path, A, {"k": record("BTC", T - 5000, T + H, "90")})
    got = run(tmp_path, hl)
    assert got["last"]["status"] == I.PARTIAL and "baseline" not in got and "latest" not in got
    assert got["last"]["reads"]["orders"] == {"ok": False, "reason": "OSError: historicalOrders down"}
    shown = got["last"]["results"]
    assert shown["all"]["r"] == shown["last_30"]["r"] == I.NOT_READ and shown["all"]["dollars"] == "19.98"
    assert shown["stops"] == {I.STOP_KNOWN: 0, I.WITHOUT_STOP: 0, I.NOT_KNOWN: 0, I.NOT_READ: 1}


# -- HR-REQ-22 to HR-REQ-25, OKR-1: the last 30 -----------------------------------------------------------------------

def test_the_last_30_in_dollars_and_in_r_each_with_its_count_fewer_recorded_the_baseline_kept(tmp_path):
    fills, orders = [], order(1, T - H, otype="Limit", side="B", status="filled", at=T - H)
    for i in range(40):
        t, oid = T + i * 3 * H, 100 + 10 * i
        fills += long_trade(t, oid=oid, exit="110" if i % 2 else "95")
        orders += entry_order(oid, t) + ([] if i >= 35 else order(oid + 5, t + 1, px="90", status="canceled",
                                                                   at=t + H))
    trades = judged(fills, orders=orders)
    got = I.last_30(trades)
    #: the 30 newest: 15 won 9.98, 15 lost 5.02; R over the 30 newest with a stop — trades 5 to 34; each set's closes
    assert (got["trades"], got["dollars"]) == (30, 15 * D("9.98") - 15 * D("5.02"))
    assert (got["r_trades"], got["r"]) == (30, 15 * D("1.00") + 15 * D("-0.50"))
    closes = [T + i * 3 * H + H for i in range(40)]
    assert (got["from_ms"], got["to_ms"], got["r_from_ms"], got["r_to_ms"]) == (closes[10], closes[39], closes[5],
                                                                                closes[34])
    assert got["funding_shared"] == 0
    assert I.last_30(trades[-4:])["trades"] == 4 and I.last_30(trades[-4:])["r_trades"] == 4
    hl = Hyperliquid()
    hl.orders[A] = orders
    empty = run(tmp_path, hl, now_ms=NOW - 2 * 60_000)                      # a complete pass of no trade: no baseline
    assert empty["last"]["status"] == I.COMPLETE and "baseline" not in empty and empty["latest"]["all"]["trades"] == 0
    hl.fills[A] = fills[:8]
    first = run(tmp_path, hl)
    assert first["baseline"]["last_30"]["trades"] == 4 and first["baseline"]["date"] == "2026-11-11"
    assert first["baseline"]["version"] == I.VERSION == 2 and first["baseline"]["all"]["funding_shared"] == 0
    assert first["baseline"]["stops"][I.STOP_KNOWN] == 4 and first["last"]["status"] == I.COMPLETE
    hl.fills[A] = fills
    again = run(tmp_path, hl, now_ms=NOW + 2 * 60_000)
    assert again["baseline"] == first["baseline"] and again["latest"]["last_30"]["trades"] == 30
    assert again["latest"]["last_30"]["r_trades"] == 30 and again["latest"]["last_30"]["r"] == "7.50"
    #: a baseline an older logic made (Mainnet's first, R −114.53 by a break-even stop) is replaced, kept as superseded
    stale = dict(first["baseline"], version=1, date="2026-12-16")
    with af.account(A):
        I.AH._keep(I.AH.folder(tmp_path, NET) / I.FILE, dict(again, baseline=stale))
    fresh = run(tmp_path, hl, now_ms=NOW + 4 * 60_000)
    assert fresh["baseline"]["version"] == 2 and fresh["baseline"]["last_30"]["trades"] == 30
    assert fresh["superseded"] == [stale]
    assert run(tmp_path, hl, now_ms=NOW + 6 * 60_000)["superseded"] == [stale]


# -- HR-REQ-29: signs differ ------------------------------------------------------------------------------------------

def test_a_set_whose_dollars_and_r_differ_in_sign_is_listed_by_its_dollars():
    fills = long_trade(T, oid=5, exit="130") + long_trade(T + 2 * H, oid=9, exit="98")
    orders = order(1, T - H, otype="Limit", side="B", status="filled", at=T - H) + entry_order(5, T) \
        + order(6, T + 1, px="50", status="canceled", at=T + H) + entry_order(9, T + 2 * H) \
        + order(10, T + 2 * H + 1, px="99")
    got = I.result(judged(fills, orders=orders))
    assert got["dollars"] > 0 > got["r"] and I.listing_key(got) == got["dollars"]


# -- HR-REQ-74, HR-REQ-75, HR-REQ-117: 10 000 fills within a minute, S1's reads and record before any market read -----

def test_ten_thousand_fills_give_trades_and_dollars_within_a_minute_s1_s_reads_and_record_before_any_market_read(
        tmp_path):
    hl = Hyperliquid()
    coins = [f"C{i}" for i in range(10)]
    hl.fills[A] = [x for i in range(5000) for x in long_trade(T + i * 60_000, oid=2 * i + 1, coin=coins[i % 10],
                                                               hold=30_000)]
    hl.funding[A] = [funding_row(c, "-0.01", T + h * H) for h in range(100) for c in coins]
    hl.orders[A] = []
    on_disk = []

    def s1_kept():
        """S1's record as the tiles read it, at the first market read (HR-REQ-117)."""
        with af.account(A):
            on_disk.append(I.record(tmp_path, NET))
    hl.at_first_market = s1_kept
    start = time.perf_counter()
    got = run(tmp_path, hl)
    assert time.perf_counter() - start < 60
    assert got["last"]["status"] == I.COMPLETE and got["last"]["trades"] == 5000
    assert got["last"]["reads"]["fills"]["rows"] == 10_000
    assert 0 <= got["last"]["ms"]["trades_and_dollars"] < 60_000 and got["last"]["ms"]["total"] < 60_000
    #: S2: THE MARKET'S READS ONLY AFTER THE TRADES, THEIR DOLLARS AND THEIR STOPS — and S1's record written before them
    kinds = [b["type"] for b in hl.log]
    first_market = min(i for i, k in enumerate(kinds) if k in ("candleSnapshot", "fundingHistory"))
    assert all(k in ("candleSnapshot", "fundingHistory") for k in kinds[first_market:])
    [kept] = on_disk
    assert kept["last"]["status"] == I.COMPLETE and kept["latest"]["all"]["trades"] == 5000
    assert got["last"]["context"]["status"] == "complete" and got["profiles"]["trades"] == 5000


# -- HR-REQ-76: under load, the pages' share only -----------------------------------------------------------------

def test_under_load_the_pass_reads_nothing_the_reserve_untouched_and_the_next_view_reads_again(tmp_path):
    from openinterests.market import candles as cd
    from openinterests.orders import relay as RL

    class Clock:
        t = T / 1000 + 400 * 3600

        def __call__(self):
            return self.t

    hl = Hyperliquid()
    #: AN ORDER HISTORY NEAR HYPERLIQUID'S 2 000 ROWS (an answer of weight 20 + 95)
    filler = [r for i in range(950) for r in order(10_000 + i, T - 50 * H + i, otype="Limit", side="B",
                                                    status="filled", at=T - 50 * H + i, coin="ETH")]
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), filler + entry_order(5, T)
    clock = Clock()
    tr = RL.Trading(tmp_path, net=NET, signer="http://localhost:8785", hl=type("HL", (), {"info": staticmethod(hl)})(),
                    clock=clock)
    tr.later = lambda job: job()
    tr.sleep = lambda s: setattr(clock, "t", clock.t + s)          # S2's reads waiting for the warm share (next test)
    cd.SharedPacer(tmp_path / "reads", "pages", clock=clock).take(B.PAGES, 1 << 62, shared=False)
    tr.insights_soon(A)
    with af.account(A):
        got = I.record(tmp_path, NET)
    assert hl.asked == [] and got["last"]["status"] == I.NOT_READ and "Yielded" in got["last"]["reads"]["fills"]["reason"]
    path = tmp_path / "reads" / "window.json"
    window = sum(x[1] for x in json.loads(path.read_text())) if path.exists() else 0
    assert window <= B.MINUTE - B.RESERVE

    def view():
        """The account's view six minutes on: its own reads of the fills and the funding (`portfolio_page.reads`), then
        the pass."""
        clock.t += 361
        with af.account(A):
            AH.account_fills(tmp_path, NET, A, now_ms=tr._ms(), read=hl)
            AH.funding(tmp_path, NET, A, now_ms=tr._ms(), read=hl)
        tr.insights_soon(A)
        with af.account(A):
            return I.record(tmp_path, NET)
    got = view()
    assert got["last"]["status"] == I.COMPLETE and got["baseline"]["all"]["trades"] == 1, got["last"]["reads"]
    #: A NEW TRADE AT EACH VIEW: the order history read again beside the view's own reads — within the pages' share at
    #: every pass, not only the first; none read when no fill is new
    for i in range(3):
        at = tr._ms() + 10_000                                                  # after the last view's reads
        hl.fills[A] += long_trade(at, oid=10 * i + 9, hold=20_000)
        hl.orders[A] += entry_order(10 * i + 9, at)
        got = view()
        assert got["last"]["status"] == I.COMPLETE and got["latest"]["all"]["trades"] == 2 + i, got["last"]["reads"]
    asked = len(hl.asked)
    view()
    assert [b["type"] for b in hl.asked[asked:]] == ["userFillsByTime", "userFunding"]   # the view's own reads only
    assert [b["type"] for b in hl.asked].count("historicalOrders") == 4
    #: THE RELAY'S PASS: S2'S MARKET READS WARM, S1'S ACCOUNT READS NOT (S2's admission and wait: the next test)
    assert not hl.wrong_share, hl.wrong_share


def test_the_context_s_reads_wait_for_the_warm_share_complete_within_the_patience_a_view_read_meanwhile_then_continued(
        tmp_path):
    """HR-REQ-117, the plan's Design Notes (the warm share; « Reads wait »): through the relay's pass (`insights_soon`)
    and its budget, the account's reads — the view's and S1's — fill the warm share (PAGES - VIEW_ROOM = 40) just
    before the context reads: its first read refused, the job waits the seconds the refusal names and sends it again,
    admitted the next minute, held at its base weight plus the most its own span may add (`budget.most`: a 1 000-bar
    chunk 20 + 17, a 24 h funding window 20 + 2); the context complete within the patience, every market read warm, a
    signed view's read admitted during the wait (VIEW_ROOM kept). A patience shorter than the reads need: pending, what
    it read kept, the next pass continuing from there."""
    import contextvars

    from openinterests.account import context as C
    from openinterests.orders import relay as RL
    from tests.test_history_profiles import NOW as AT, T0, market, rate

    class Clock:
        t = AT / 1000

        def __call__(self):
            return self.t

    hl = Hyperliquid()
    #: A TRADE 230 DAYS BACK: its 4h bars from 320 before it to now, 1 700, read by chunks of 1 000
    at = T0 - 200 * 86_400_000
    for coin in ("BTC", "ETH"):
        market(hl, coin, days=600)
        hl.rates[coin] = [rate(coin, at // H * H, "0.0000125")]
    hl.fills[A], hl.orders[A] = long_trade(at, oid=5), entry_order(5, at)
    clock, slept, viewed = Clock(), [], []
    tr = RL.Trading(tmp_path, net=NET, signer="http://localhost:8785", hl=type("HL", (), {"info": staticmethod(hl)})(),
                    clock=clock)
    tr.later = lambda job: job()

    def sleep(s):
        """The pass's wait; a signed view's read meanwhile, in its own request."""
        def view_read():
            with B.background(), af.account(A):
                return tr._info({"type": "userFunding", "user": A, "startTime": 0})
        viewed.append(contextvars.Context().run(view_read))
        slept.append((s, len(hl.market)))
        clock.t += s
    tr.sleep = sleep

    def view():
        """The account's view: its own reads of the fills and the funding (`portfolio_page.reads`), then the pass —
        its funding read in the pages' share, its fills not (the order history's 120 fits beside one small read)."""
        clock.t += 61
        with B.background(), af.account(A):
            AH.account_fills(tmp_path, NET, A, now_ms=tr._ms(), read=hl)
            AH.funding(tmp_path, NET, A, now_ms=tr._ms(), read=tr._info)
        start = clock.t
        tr.insights_soon(A)
        with af.account(A):
            return I.record(tmp_path, NET), start
    got, start = view()
    assert got["last"]["status"] == I.COMPLETE and got["last"]["context"]["status"] == C.COMPLETE, got["last"]
    assert "profiles" in got and not hl.wrong_share, hl.wrong_share
    #: THE FIRST CONTEXT READ REFUSED, WAITED FOR, ADMITTED THE NEXT MINUTE; THE WHOLE WITHIN THE PATIENCE
    assert slept[0][1] == 0 and sum(s for s, _n in slept) < RL.INSIGHTS_PATIENCE_S and clock.t - start < 10 * 60
    assert len(hl.market) == 4 and viewed and all(v == [] for v in viewed)         # each view's read admitted
    chunks = [b for b in hl.market if b["type"] == "candleSnapshot"]
    funding = [b for b in hl.market if b["type"] == "fundingHistory"]
    assert max((b["req"]["endTime"] - b["req"]["startTime"]) // C.STEP[b["req"]["interval"]] for b in chunks) >= 999
    assert max(B.most(b) for b in chunks) == 17 and [B.most(b) for b in funding] == [2]
    #: A PATIENCE SHORTER THAN THE READS NEED: a new market's context pending, what it read kept, the profiles as were
    profiles = got["profiles"]
    hl.fills[A] += long_trade(at + 3 * H, oid=9, coin="ETH")
    hl.orders[A] += entry_order(9, at + 3 * H, coin="ETH")
    read = len(hl.market)
    patience, RL.INSIGHTS_PATIENCE_S = RL.INSIGHTS_PATIENCE_S, 90
    try:
        got, _ = view()
    finally:
        RL.INSIGHTS_PATIENCE_S = patience
    assert got["last"]["status"] == I.COMPLETE and got["last"]["context"]["status"] == C.PENDING, got["last"]["context"]
    assert "Yielded" in got["last"]["context"]["stopped"] and got["profiles"] == profiles
    first = [json.dumps(b, sort_keys=True) for b in hl.market[read:]]
    assert 1 <= len(first) < 4
    #: THE NEXT PASS CONTINUES: nothing read twice, the context complete
    read = len(hl.market)
    got, _ = view()
    assert got["last"]["context"]["status"] == C.COMPLETE and got["profiles"] != profiles, got["last"]["context"]
    assert len(first) + len(hl.market) - read == 4
    assert not set(first) & {json.dumps(b, sort_keys=True) for b in hl.market[read:]} and not hl.wrong_share


def test_funding_read_within_five_minutes_of_the_newest_close_the_pass_is_not_complete_until_it_settles(tmp_path):
    """A row of the trade's last hour may not be served at once (the Journal's `SETTLE_MS`): no baseline from it."""
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), []
    soon = T + H + 60_000
    got = run(tmp_path, hl, now_ms=soon)
    assert got["last"]["status"] == I.PARTIAL and got["last"]["reads"]["funding"]["settled"] is False
    assert "baseline" not in got and got["last"]["results"]["all"]["dollars"] == "19.98"
    with af.account(A):
        assert I.due(tmp_path, NET, soon + 60_000)
    hl.funding[A] = [funding_row("BTC", "-0.5", T + H)]                     # served since
    got = run(tmp_path, hl, now_ms=soon + I.SETTLE_MS)
    assert got["last"]["status"] == I.COMPLETE and got["baseline"]["all"]["dollars"] == "19.48"


def test_an_order_history_read_before_the_newest_fill_is_read_again_never_used_for_it(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), entry_order(1, T - H) + entry_order(5, T)
    run(tmp_path, hl)
    at = NOW + 10_000                                                           # a trade after that read
    hl.fills[A] += long_trade(at, oid=9, hold=20_000)
    hl.orders[A] += entry_order(9, at) + order(12, at + 1, px="90", status="triggered", at=at + 20_000)
    #: within the minute: the answer kept predates the new fill — not used, R not read
    with af.account(A):
        rows, why = I.historical_orders(tmp_path, NET, A, now_ms=NOW + 40_000, read=hl, after_ms=at + 20_000)
    assert rows is None and "last fill" in why
    got = run(tmp_path, hl, now_ms=at + 20_000 + I.SETTLE_MS)
    assert got["last"]["status"] == I.COMPLETE and got["latest"]["stops"][I.STOP_KNOWN] == 1


def test_the_product_record_s_stop_is_dated_by_its_order_and_a_record_without_a_stop_covers_nothing():
    """« Stop removed » clears the record's stop; « Stop set » after it names a new one: the record never dates a stop
    set after the entry at its press (independent review, 2026-12-16)."""
    fills = long_trade(T, oid=5)
    first = order(7, T + 1000, px="95", status="canceled", at=T + 2000)
    later = [dict(r, order=dict(r["order"], cloid="0xs2")) for r in order(8, T + 3000, px="80", status="canceled",
                                                                          at=T + H)]
    orders = order(1, T - H, otype="Limit", side="B", status="filled", at=T - H) + entry_order(5, T) + first + later
    rec = dict(record("BTC", T - 5000, T + H, "80"), stop_cloid="0xs2")
    [t] = judged(fills, records={"k": rec}, orders=orders)
    assert (t["entry_stop"], t["stop_ms"]) == (D("95"), T + 1000)
    [t] = judged(fills, records={"k": dict(rec, stop=None)}, orders=[])
    assert t["stop_status"] == I.NOT_KNOWN


# -- HR-REQ-26, HR-REQ-81: a read stops early -------------------------------------------------------------------------

def test_a_funding_read_failing_mid_pages_no_figure_no_baseline_and_the_next_view_reads_again(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), []
    hl.funding[A] = [funding_row("BTC", "-0.001", T + i) for i in range(700)]      # two pages: the second lost
    hl.lost_from["userFunding"] = 2
    got = run(tmp_path, hl)
    assert got["last"]["status"] == I.NOT_READ and "results" not in got["last"] and "baseline" not in got
    assert got["last"]["reads"]["funding"] == {"ok": False, "reason": "OSError: userFunding page 2 lost"}
    with af.account(A):
        #: NOT AT EVERY VIEW: a minute after the failed pass
        assert not I.due(tmp_path, NET, NOW + 59_999) and I.due(tmp_path, NET, NOW + 60_000)
    hl.lost_from = {}
    again = run(tmp_path, hl, now_ms=NOW + 61_000)
    assert again["last"]["status"] == I.COMPLETE and again["baseline"]["all"]["trades"] == 1
    assert again["baseline"]["all"]["dollars"] == "19.28"                   # 20 − 0.02 − 0.7 (all 700 rows inside)


def test_a_complete_record_is_computed_again_only_on_a_newer_fill_its_order_history_read_once_a_minute(tmp_path):
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), []
    run(tmp_path, hl)
    with af.account(A):
        assert not I.due(tmp_path, NET, NOW + 1)
        kept = AH._load(AH.folder(tmp_path, NET) / AH.FILLS_FILE, {})
        kept["rows"].append(long_trade(T + 5 * H, oid=9)[0])
        AH._keep(AH.folder(tmp_path, NET) / AH.FILLS_FILE, kept)
        assert I.due(tmp_path, NET, NOW + 1)
    run(tmp_path, hl, now_ms=NOW + 30_000)
    assert [b["type"] for b in hl.asked].count("historicalOrders") == 1


def test_the_journal_is_read_as_orders_journal_reads_it_an_unreadable_one_never_taken_for_none(tmp_path):
    """The product record source reads `journal.json` without importing the signed trading (`orders.journal.trades`'s
    file and answer); unreadable, the pass says it and gives no R."""
    from openinterests.orders import journal as J
    assert I.JOURNAL_FILE == J.FILE and I.journal_records(tmp_path, NET, A) == {} == J.trades(tmp_path, A, NET)
    journal_of(tmp_path, A, {"k": record("BTC", T - 5000, T + H, "90")})
    assert I.journal_records(tmp_path, NET, A) == J.trades(tmp_path, A, NET)
    (af.account_root(tmp_path, A, NET) / "journal.json").write_text("{")
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), []
    got = run(tmp_path, hl)
    assert got["last"]["status"] == I.PARTIAL and not got["last"]["reads"]["journal"]["ok"] and "baseline" not in got


def test_a_fills_read_failing_mid_pages_no_figure_no_baseline_and_the_next_view_reads_again(tmp_path):
    """HR-REQ-81, the fills' side: past `userFills`' 2 000 rows, `userFillsByTime` page by page — its second page lost."""
    hl = Hyperliquid()
    hl.fills[A] = [x for i in range(1250) for x in long_trade(T + i * 60_000, oid=2 * i + 1, hold=30_000)]
    hl.orders[A], hl.lost_from["userFillsByTime"] = [], 2
    got = run(tmp_path, hl)
    assert got["last"]["status"] == I.NOT_READ and "results" not in got["last"] and "baseline" not in got
    assert got["last"]["reads"]["fills"] == {"ok": False, "reason": "OSError: userFillsByTime page 2 lost"}
    with af.account(A):
        assert AH.kept_fills(tmp_path, NET) is None                          # nothing kept as if it were the history
        assert not I.due(tmp_path, NET, NOW + 1) and I.due(tmp_path, NET, NOW + 60_000)
    hl.lost_from = {}
    again = run(tmp_path, hl, now_ms=NOW + 60_000)
    assert again["last"]["status"] == I.COMPLETE and again["baseline"]["all"]["trades"] == 1250


def test_a_journal_changed_after_a_complete_pass_makes_it_due_again(tmp_path):
    """A trade the Journal reconciles after the pass: its record is a stop source the pass must read again."""
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), []
    journal_of(tmp_path, A, {})
    run(tmp_path, hl)
    with af.account(A):
        assert not I.due(tmp_path, NET, NOW + 1)
        journal_of(tmp_path, A, {})                                          # written again, the same: not due
        assert not I.due(tmp_path, NET, NOW + 2)
        journal_of(tmp_path, A, {"k": record("BTC", T - 5000, T + H, "90")})
        assert I.due(tmp_path, NET, NOW + 3)
    got = run(tmp_path, hl, now_ms=NOW + 4)
    assert got["latest"]["stops"][I.STOP_KNOWN] == 1


def test_a_pass_made_by_an_older_logic_makes_it_due_again(tmp_path):
    """Mainnet, 2026-12-16: 095ace15 served, account 0x2e50's record of version 1 (R −114.53) stayed as it was, no new
    fill nor journal change to make a pass due: a pass of another version is due at the next view."""
    hl = Hyperliquid()
    hl.fills[A], hl.orders[A] = long_trade(T, oid=5), []
    journal_of(tmp_path, A, {})
    got = run(tmp_path, hl)
    with af.account(A):
        assert not I.due(tmp_path, NET, NOW + 1)
        got["last"]["results"]["version"] = I.VERSION - 1
        I.AH._keep(I.AH.folder(tmp_path, NET) / I.FILE, got)
        assert I.due(tmp_path, NET, NOW + 2)


def test_the_order_history_kept_is_the_union_of_its_answers_an_older_trade_keeps_its_stop(tmp_path):
    """Hyperliquid serves the 2 000 most recent orders: a later answer without an older trade's orders never takes its
    stop away (the union kept, each row once)."""
    hl = Hyperliquid()
    hl.fills[A] = long_trade(T, oid=5)
    hl.orders[A] = order(1, T - H, otype="Limit", side="B", status="filled", at=T - H) + entry_order(5, T) \
        + order(7, T + 10, px="95", status="canceled", at=T + H)
    first = run(tmp_path, hl)
    assert first["latest"]["stops"][I.STOP_KNOWN] == 1
    at = NOW + 10_000
    hl.fills[A] += long_trade(at, oid=9, hold=20_000)
    hl.orders[A] = entry_order(9, at)                                       # the older orders out of the window
    got = run(tmp_path, hl, now_ms=at + 20_000 + I.SETTLE_MS)
    assert [b["type"] for b in hl.asked].count("historicalOrders") == 2
    assert got["last"]["status"] == I.COMPLETE
    assert (got["latest"]["stops"][I.STOP_KNOWN], got["latest"]["stops"][I.WITHOUT_STOP]) == (1, 1)
    with af.account(A):
        kept = AH._load(AH.folder(tmp_path, NET) / I.ORDERS_FILE, {})
    #: orders 1, 5, 7 and 9, each opened then closed: 8 rows, each once
    assert len(kept["rows"]) == len({I._order_key(r) for r in kept["rows"]}) == 8

