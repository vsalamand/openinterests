"""ONE RULE FOR A SPOT CVD OVER A WINDOW, EVERY SURFACE'S (framing 83, `openinterests-reviews/83-couverture-flux/ETAT.md`
§6 step 2; Vincent's GO of 2026-11-30, O74): Markets' hourly facts pass (its CVD Spot columns, which the asset page's
Data tab reads), the trade page's « CVD 24h » (`spot.live`) and the CVD pane under a trade page's chart (`chart.CVD_JS`,
the same rule written in the browser's script, held equal by a test) sum the venues the same way.

THE RULE, over a window of candles `opens` (their open instants, UTC ms) and the venues that read the market's taker side
— Binance spot when its pair is listed, Coinbase when its trades are collected:
- every such venue holds EVERY candle of the window → the delta and the volume of all of them, summed over the same
  candles: « Binance spot + Coinbase »;
- otherwise Binance spot alone, when it holds every candle: « Binance spot » — never a venue present on part of the
  window beside one absent;
- a market Binance spot does not list, Coinbase holding every candle: « Coinbase » — never called the sum;
- nothing whole: not read, with its reason — never zero.

THE UNIT (`UNIT`): dollars of the quote currency — Binance spot's pairs are quoted in USDT (2 × taker buy quote − quote
volume), Coinbase's products in USD (taker buy quote − taker sell quote), each a dollar at par; the volume the same
candles' quote volume. The delta and the volume are summed on the same candles, so a share of volume is (Σ delta) ÷
(Σ volume) of the venues named, never one venue's delta over another's volume."""
from __future__ import annotations

from decimal import Decimal

D = Decimal
BINANCE, COINBASE = "binance-spot", "coinbase"
#: THE ORDER THE VENUES ARE SUMMED AND NAMED IN
VENUES = (BINANCE, COINBASE)
NAMES = {BINANCE: "Binance spot", COINBASE: "Coinbase"}
UNIT = "USD — Binance spot's USDT quote and Coinbase's USD quote, each taken at par"
NOT_READ = "not read"
NO_VENUE = "no spot venue reads this market"


#: THE VENUES AS MARKETS AND THE DATA TAB SAY THEM, under a CVD Spot already named spot (a column's narrow cell, a row):
#: « Binance + Coinbase », « Binance », « Coinbase » — the same venues as `name`
SHORT = {BINANCE: "Binance", COINBASE: "Coinbase"}


def short(name_: "str | None") -> "str | None":
    """`name`'s words in Markets' cell and the Data tab's row: « Binance spot + Coinbase » → « Binance + Coinbase »."""
    return None if not name_ else name_.replace(NAMES[BINANCE], SHORT[BINANCE])


def name(venues) -> str:
    """« Binance spot + Coinbase », « Binance spot », « Coinbase »: the venues a value sums, in `VENUES`' order."""
    return " + ".join(NAMES[v] for v in VENUES if v in venues)


def window(series: dict, opens) -> "dict | str":
    """`{"delta", "volume", "venues", "name"}` over the candles `opens`, or the reason it is not read.

    `series`: `{venue: {open_ms: (delta $, volume $)} | str}` for the venues that read the market's taker side only — a
    venue left out does not read it; a string is the reason that venue's read failed. A candle a venue lacks makes that
    venue incomplete on the window (never a zero)."""
    opens = list(opens)
    listed = [v for v in VENUES if v in series]
    if not listed:
        return NO_VENUE
    if not opens:
        return NOT_READ
    whole = [v for v in listed if isinstance(series[v], dict) and all(t in series[v] for t in opens)]
    if whole == listed:
        pick = whole
    elif BINANCE in whole:
        pick = [BINANCE]
    else:
        got = series.get(BINANCE, series[listed[0]])
        return got if isinstance(got, str) else "an hour missing in the window"
    delta = sum((D(str(series[v][t][0])) for v in pick for t in opens), D(0))
    volume = sum((D(str(series[v][t][1])) for v in pick for t in opens), D(0))
    return {"delta": delta, "volume": volume, "venues": pick, "name": name(pick)}


def binance_series(rows) -> "dict | str":
    """Binance spot's rows as the facts pass reads them (`binance.spot_rows`: `{open: (delta base, quote volume $,
    delta $)}`) as `{open: (delta $, volume $)}`; a reason stays the reason."""
    if not isinstance(rows, dict):
        return rows
    return {t: (r[2], r[1]) for t, r in rows.items()}


def coinbase_series(spot_root, product: str, period: str) -> dict:
    """Coinbase's `{open: (delta $, volume $)}` of a product's closed candles of `period` (« 1h », « 4h »), from the
    collector's store: taker buy quote − taker sell quote, and the quote volume. A candle it does not hold is absent."""
    from openinterests.market.spot import store
    measures = store.read(spot_root, COINBASE, period, product)[0]
    out = {}
    for t, m in measures.items():
        try:
            out[int(t)] = (D(m["taker_buy_quote"]) - D(m["taker_sell_quote"]), D(m["quote_volume"]))
        except (KeyError, TypeError, ArithmeticError, ValueError):
            continue                                    # an unreadable measure: that candle absent, never a zero
    return out
