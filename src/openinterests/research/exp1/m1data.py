"""EXPERIMENT #3 stage E — exploration dataset builder.

Assembles per-coin 4h bars {t,o,h,l,c,v, cvd, oi, fund} from:
  - Binance 1h klines zips (price, volume, taker buy -> CVD), aggregated 4h;
  - Binance daily metrics zips (5-min OI) -> last value per 4h bucket;
  - our HL hourly funding archive -> summed per 4h bucket.
Exploration bar = 4h, matching the inherited engine (resolve_trade/
resolve_hold funding logic assumes 4h bars). HARD BOUND: nothing beyond
2026-05-31 exists locally (fetcher-enforced); loaders add no look-ahead —
each bar carries only its own interval's data.
"""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

from . import data as D

ROOT = Path(__file__).resolve().parents[4] / "data" / "binance"
#: HL coin -> Binance symbol (declared in the frozen feasibility work)
SYMBOLS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT",
           "XRP": "XRPUSDT", "DOGE": "DOGEUSDT", "kPEPE": "1000PEPEUSDT",
           "SUI": "SUIUSDT", "AVAX": "AVAXUSDT", "NEAR": "NEARUSDT",
           "LINK": "LINKUSDT", "TAO": "TAOUSDT", "ENA": "ENAUSDT",
           "WIF": "WIFUSDT", "ZEC": "ZECUSDT", "XMR": "XMRUSDT",
           "FARTCOIN": "FARTCOINUSDT", "TRUMP": "TRUMPUSDT",
           "PUMP": "PUMPUSDT", "HYPE": "HYPEUSDT", "LIT": "LITUSDT"}
H4 = 4 * 3600


def _klines_1h(sym: str):
    for z in sorted((ROOT / "klines_1h" / sym).glob("*.zip")):
        zf = zipfile.ZipFile(z)
        rows = csv.reader(io.TextIOWrapper(zf.open(zf.namelist()[0])))
        for r in rows:
            if r[0] == "open_time":
                continue
            t = int(r[0]) // 1000
            if t > 10**10:            # ms vs us guard
                t //= 1000
            yield {"t": t, "o": float(r[1]), "h": float(r[2]),
                   "l": float(r[3]), "c": float(r[4]), "v": float(r[5]),
                   "tb": float(r[9])}


def _oi_5m(sym: str):
    for z in sorted((ROOT / "metrics" / sym).glob("*.zip")):
        zf = zipfile.ZipFile(z)
        rows = csv.reader(io.TextIOWrapper(zf.open(zf.namelist()[0])))
        header = next(rows)
        i_t, i_oi = header.index("create_time"), header.index("sum_open_interest")
        for r in rows:
            try:
                from datetime import datetime, timezone
                t = int(datetime.strptime(r[i_t], "%Y-%m-%d %H:%M:%S")
                        .replace(tzinfo=timezone.utc).timestamp())
                yield t, float(r[i_oi])
            except (ValueError, IndexError):
                continue


def build_coin(coin: str, funding: dict) -> list:
    """4h bars with cvd (taker delta), oi (last in bucket), fund (sum)."""
    sym = SYMBOLS[coin]
    buckets: dict = {}
    for k in _klines_1h(sym):
        b = k["t"] - k["t"] % H4
        cur = buckets.setdefault(b, {"t": b, "o": k["o"], "h": k["h"],
                                     "l": k["l"], "c": k["c"], "v": 0.0,
                                     "cvd": 0.0, "_first": k["t"]})
        if k["t"] < cur["_first"]:
            cur["o"], cur["_first"] = k["o"], k["t"]
        cur["h"] = max(cur["h"], k["h"])
        cur["l"] = min(cur["l"], k["l"])
        if k["t"] >= cur.get("_last", -1):
            cur["c"], cur["_last"] = k["c"], k["t"]
        cur["v"] += k["v"]
        cur["cvd"] += 2 * k["tb"] - k["v"]      # taker delta
    for t, oi in _oi_5m(sym):
        b = t - t % H4
        if b in buckets and t >= buckets[b].get("_oit", -1):
            buckets[b]["oi"], buckets[b]["_oit"] = oi, t
    fh = funding.get(coin, {})
    out = []
    for b in sorted(buckets):
        bar = buckets[b]
        bar["fund"] = sum(fh.get(b + i * 3600, 0.0) for i in range(4))
        bar.pop("_first", None); bar.pop("_last", None); bar.pop("_oit", None)
        out.append(bar)
    return out


def load_exploration() -> dict:
    funding = D.load_funding()
    return {c: build_coin(c, funding) for c in SYMBOLS}
