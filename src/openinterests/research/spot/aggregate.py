"""THE AGGREGATED SPOT TAKER FLOW, BINANCE SPOT + COINBASE (Vincent, 2026-10-14), a library only:
nothing in the product reads it, no strategy criterion uses it, and the perps flow never enters one.

Per closed UTC window (1h or 4h) of a Hyperliquid contract: each venue's SIGNED flow in dollars —
aggressive buys minus aggressive sells, in quote units (USDT on Binance spot, USD on Coinbase, both
read as dollars) — over the same window, and their sum. The two venues' values differ; that is
expected, and each stays readable alone. The sum is never silently mixed: its label says which venues
it holds —

- « Binance spot + Coinbase »: both venues complete for the window;
- « Binance spot (Coinbase absent) »: Coinbase does not list the asset, or its trades are not collected;
- « partial: Coinbase incomplete »: Coinbase's trades are collected but this window is not complete
  (pending catch-up, a gap, or not yet closed) — the value holds Binance spot alone;
- and the same three with the venues swapped; no value when no venue is complete.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from openinterests.research.spot import coinbase_trades, lists, store

BINANCE, COINBASE = "binance-spot", "coinbase"
NAME = {BINANCE: "Binance spot", COINBASE: "Coinbase"}


def collected(coin: str, venue: str) -> bool:
    """Does the collector read this venue's taker side for the contract?"""
    if lists.source(coin, venue) is None:
        return False
    return venue == BINANCE or coin in coinbase_trades.LIST["products"]


def venue_flow(root, coin: str, venue: str, period: str, close_ms: int) -> dict:
    """{status: complete | incomplete | absent, flow_usd, why} of one venue for one closed window."""
    if not collected(coin, venue):
        return {"status": "absent", "flow_usd": None, "why": f"{NAME[venue]} taker side not collected for {coin}"}
    pair = lists.source(coin, venue)[0]
    m = store.read(root, venue, period, pair)[0].get(close_ms - store.PERIODS[period])
    if m is None:
        return {"status": "incomplete", "flow_usd": None, "why": f"{NAME[venue]} {pair}: window not complete"}
    try:
        flow = Decimal(m["taker_buy_quote"]) - Decimal(m["taker_sell_quote"])
    except (TypeError, KeyError, InvalidOperation):
        return {"status": "incomplete", "flow_usd": None, "why": f"{NAME[venue]} {pair}: no quote split"}
    return {"status": "complete", "flow_usd": flow, "why": None}


def label(by: dict) -> "str | None":
    done = [v for v in (BINANCE, COINBASE) if by[v]["status"] == "complete"]
    if len(done) == 2:
        return "Binance spot + Coinbase"
    if not done:
        return None
    other = COINBASE if done[0] == BINANCE else BINANCE
    if by[other]["status"] == "absent":
        return f"{NAME[done[0]]} ({NAME[other]} absent)"
    return f"partial: {NAME[other]} incomplete"


def spot_flow(root, coin: str, period: str, close_ms: int) -> dict:
    """The aggregated signed spot flow of one closed UTC window, with its coverage."""
    by = {v: venue_flow(root, coin, v, period, close_ms) for v in (BINANCE, COINBASE)}
    name = label(by)
    flow = None if name is None else sum(by[v]["flow_usd"] for v in by if by[v]["status"] == "complete")
    if name is None:
        name = lists.NOT_COVERED if not lists.sources(coin) else "no complete venue for this window"
    return {"coin": coin, "period": period, "close_ms": close_ms, "label": name, "flow_usd": flow, "venues": by}
