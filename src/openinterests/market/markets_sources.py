"""MARKETS' OTHER SOURCES (manual trade process mandate, revision 6, §0quinquies.12; arbitrage J): a column's metric read
on Binance futures or Coinbase instead of its default — by the connectors RESTORED from the tag `legacy-v4-2026-09-21`
(`openinterests.data.adapters`, `docs/BRIQUES.md`), never rebuilt — and valued by THE BUILDER'S SAME JUDGE: each
source's candles in the shape Hyperliquid's have, then `evaluate.judge`, so a Price % is the same definition whatever its
source. Read only for the (metric, source) pairs a column asks (`markets_facts.run`); a value not read is absent, its
reason kept, never zero.

What each source gives (a source that does not give a metric is greyed in the column's menu):
- Binance futures (USDⓈ-M): Price %, Volume % (its klines; base volume, as Hyperliquid's `v`), Open interest $
  (`openInterestHist`, its dollar value) and Open interest % (the same read, its number of contracts — metrics mandate
  §1.2), Funding rate % (its last rate, per hour of its interval).
- Coinbase (spot, `<COIN>-USD`): Price % (its hourly and daily candles), Spot volume % (hourly volume × close, the
  quote volume Coinbase does not serve, an estimate said so in the reason of a value not read only).
"""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.data.adapters import binance as bn
from openinterests.data.adapters import coinbase as cb

from . import binance as usdm
from openinterests.research.strategies import evaluate as ev

H = 3_600_000
STEP = {"1h": H, "4h": 4 * H, "1d": 24 * H}
#: THE METRICS EACH OTHER SOURCE GIVES, with the windows of `markets_facts.METRICS`
GIVES = {
    "Binance": {"price_change": "m.change", "volume_change": "m.volume_change", "oi": None, "oi_change": None,
                "funding": None},
    "Coinbase": {"price_change": "m.change", "spot_volume_change": "m.spot_volume_change"},
}
#: MARKETS' WINDOWS (D1, lot L3): 72h retired, 7d as Hyperliquid's
OI_WINDOWS = {"1h": 1, "4h": 4, "24h": 24, "7d": 168}
#: HOW MANY CANDLES EACH UNIT IS READ FOR: the judge's own minimum (`indicators.MIN_CANDLES`) on every unit, as the
#: engine's reads — a 30-day change on Daily candles, a 24h volume change on 1h ones
from openinterests.research.momentum_breakout.indicators import MIN_CANDLES  # noqa: E402
#: the 1h over two weeks and some: a 7d volume change compares two (D5, lot L3) — one request, under Binance's 1 500
DEPTH = {"1h": 2 * 168 + 5, "4h": MIN_CANDLES + 5, "1d": MIN_CANDLES + 5}


class Unread(Exception):
    """A source's read failed: its reason, said for the value."""


def _closed(rows: list, step: int, now_ms: int) -> list:
    return [k for k in rows if k["t"] + step <= now_ms]


def _shape(rows, step: int, now_ms: int) -> list:
    """A source's candles as Hyperliquid's (`candles.read`): ms, Decimals, base volume `v`; closed ones only."""
    out = [{"t": int(k["t"]) * 1000 if int(k["t"]) < 10 ** 11 else int(k["t"]),
            **{x: D(str(k[x])) for x in ("o", "h", "l", "c")},
            "v": D(str(k["vb"])) + D(str(k["vs"])) if "vb" in k else D(str(k.get("v", 0)))} for k in rows]
    return _closed(sorted(out, key=lambda k: k["t"]), step, now_ms)


def binance_perps(coin: str, now_ms: int, want: set, *, getter=None) -> dict:
    """`{metric: {window: value}}` and `{metric|window: why}` of `coin` on Binance futures, for the metrics `want`."""
    sym = usdm.symbol(coin)
    if sym is None:
        raise Unread("no Binance USDⓈ-M equivalent")
    kw = {"getter": getter} if getter else {}
    got, why = {}, {}

    def candles(iv):
        try:
            return _shape(bn.fetch_candles(iv, (now_ms - DEPTH[iv] * STEP[iv]) // 1000, now_ms // 1000, symbol=sym,
                                           market="fapi", **kw), STEP[iv], now_ms)
        except Exception as exc:                            # noqa: BLE001 — not read: said, never guessed
            return f"Binance {sym} {iv} klines not read ({type(exc).__name__})"
    judged = {m: e for m, e in GIVES["Binance"].items() if e and m in want}
    if judged:
        r = ev.Reading(coin=coin, signal_candle_ms=now_ms // (4 * H) * 4 * H - 4 * H, at_ms=now_ms,
                       daily=candles("1d"), four_hours=candles("4h"),
                       candles={"1h": candles("1h")}, closed_at_ms=now_ms // H * H)
        _judge(r, judged, got, why)
    if want & {"oi", "oi_change"}:
        try:
            rows = sorted(_oi_rows(sym, now_ms - 176 * H, now_ms, getter=getter), key=lambda x: x["t"])
            last = rows[-1]
            #: OPEN INTEREST % IN CONTRACTS (metrics mandate §1.2, D1): the number of open contracts, as Hyperliquid's;
            #: Open interest $ its dollar value — both from the same read
            at = {x["t"]: x["n"] for x in rows}
            got["oi"] = {"": str(last["usd"])}
            for w, n in OI_WINDOWS.items():
                before = at.get(last["t"] - n * H)
                if before:
                    got.setdefault("oi_change", {})[w] = str((last["n"] / before - 1) * 100)
                else:
                    why[f"oi_change|{w}"] = f"Binance {sym} open interest {w} before not served"
        except Exception as exc:                            # noqa: BLE001
            for w in OI_WINDOWS:
                why[f"oi_change|{w}"] = f"Binance {sym} open interest not read ({type(exc).__name__})"
            why["oi|"] = why["oi_change|1h"]
    if "funding" in want:
        try:
            rows = sorted(bn.fetch_funding((now_ms - 72 * H) // 1000, now_ms // 1000, symbol=sym, **kw),
                          key=lambda x: x["t"])
            hours = D((rows[-1]["t"] - rows[-2]["t"]) // 3600) if len(rows) > 1 else D(8)
            #: PER HOUR, AS HYPERLIQUID'S: its last rate over its interval's hours (8 on most contracts)
            got["funding"] = {"": str(D(str(rows[-1]["fr"])) / (hours or D(8)))}
        except Exception as exc:                            # noqa: BLE001
            why["funding|"] = f"Binance {sym} funding not read ({type(exc).__name__})"
    return {"values": got, "unknown": why}


def _oi_rows(sym: str, start_ms: int, end_ms: int, *, getter=None) -> list:
    """Binance's hourly open interest of `sym`: `[{"t": ms, "n": contracts, "usd": dollars}]` — `sumOpenInterest` and
    `sumOpenInterestValue` of ONE `openInterestHist` read (the restored connector's endpoint and getter)."""
    url = (f"{bn.FAPI_HOST}/futures/data/openInterestHist?symbol={sym}&period=1h"
           f"&startTime={start_ms // 1000 * 1000}&endTime={end_ms // 1000 * 1000}&limit=500")
    return [{"t": int(x["timestamp"]) // 1000 * 1000, "n": D(str(x["sumOpenInterest"])),
             "usd": D(str(x["sumOpenInterestValue"]))} for x in (getter or bn.get_json)(url)]


def coinbase_spot(coin: str, now_ms: int, want: set, *, getter=None) -> dict:
    """`{metric: {window: value}}` and `{metric|window: why}` of `coin` on Coinbase (`<COIN>-USD`)."""
    product = f"{coin}-USD"
    kw = {"getter": getter} if getter else {}
    got, why = {}, {}

    def read(granularity, rows):
        return cb.fetch_candles(product=product, granularity=granularity, rows=rows, fields=("t", "o", "h", "l", "c", "v"),
                                **kw)
    try:
        hourly = _shape(read(3600, 300), H, now_ms)
    except Exception as exc:                                # noqa: BLE001
        hourly = f"Coinbase {product} hourly candles not read ({type(exc).__name__})"
    if "price_change" in want:
        try:
            daily = _shape(read(86400, DEPTH["1d"]), 24 * H, now_ms)
        except Exception as exc:                            # noqa: BLE001
            daily = f"Coinbase {product} daily candles not read ({type(exc).__name__})"
        four = _aggregate(hourly, 4) if isinstance(hourly, list) else hourly
        r = ev.Reading(coin=coin, signal_candle_ms=now_ms // (4 * H) * 4 * H - 4 * H, at_ms=now_ms, daily=daily,
                       four_hours=four, candles={"1h": hourly}, closed_at_ms=now_ms // H * H)
        _judge(r, {"price_change": "m.change"}, got, why)
    if "spot_volume_change" in want:
        spot = {"1h": {k["t"]: (k["v"], k["v"] * k["c"], D(0)) for k in hourly}} if isinstance(hourly, list) \
            else {"1h": hourly}
        r = ev.Reading(coin=coin, signal_candle_ms=now_ms // (4 * H) * 4 * H - 4 * H, at_ms=now_ms, spot=spot,
                       closed_at_ms=now_ms // H * H)
        _judge(r, {"spot_volume_change": "m.spot_volume_change"}, got, why)
    return {"values": got, "unknown": why}


def _aggregate(hourly: list, n: int) -> list:
    """Hourly candles into `n`-hour ones on the UTC grid, a group complete only."""
    out, step = [], n * H
    by = {}
    for k in hourly:
        by.setdefault(k["t"] // step * step, []).append(k)
    for t, ks in sorted(by.items()):
        if len(ks) == n:
            ks.sort(key=lambda k: k["t"])
            out.append({"t": t, "o": ks[0]["o"], "h": max(k["h"] for k in ks), "l": min(k["l"] for k in ks),
                        "c": ks[-1]["c"], "v": sum((k["v"] for k in ks), D(0))})
    return out


def _judge(r, metrics: dict, got: dict, why: dict) -> None:
    """The metrics asked, valued on the source's reading exactly as Markets values Hyperliquid's (`facts_of`): the
    changes over the last N closed hours (D5), the indicators by the Builder's judge — one definition per window."""
    from .markets_facts import facts_of
    values, reasons = facts_of(r, "not read")
    for m in metrics:
        if m in values:
            got[m] = dict(values[m])
        why.update({k: v for k, v in reasons.items() if k.split("|")[0] == m})


READERS = {"Binance": binance_perps, "Coinbase": coinbase_spot}
