#!/usr/bin/env python3
"""Dev-only: capture + trim live JSON from the free endpoints into tests/data/fixtures/.

Run once (needs network):  python3 scripts/record_fixtures.py
Not a test — keeps the default suite offline and deterministic.

If Binance geo-blocks (451/403), retry against api.binance.com / data-api.binance.vision
and record the working host in the plan.
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

FIX = Path(__file__).resolve().parent.parent / "tests" / "data" / "fixtures"
FAPI = "https://fapi.binance.com"
SPOT = "https://api.binance.com"
CB = "https://api.exchange.coinbase.com"
HL = "https://api.hyperliquid.xyz/info"
DERIBIT = "https://www.deribit.com/api/v2/public/get_book_summary_by_currency"
UA = {"User-Agent": "openinterests/0.1"}
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart"
FF_CAL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
LLAMA_STBL = "https://stablecoins.llama.fi/stablecoincharts/all"
BROWSER_UA = {"User-Agent": "Mozilla/5.0"}

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
_OPT_RE = re.compile(r"BTC-(\d+[A-Z]{3}\d+)-(\d+)-([CP])$")


def parse_expiry(s):
    d, mon, y = int(s[:-5]), s[-5:-2], 2000 + int(s[-2:])
    return datetime(y, MONTHS[mon], d, 8, tzinfo=timezone.utc)


def _trim_deribit(payload, now):
    rows = payload["result"]
    parsed, spot = [], None
    for o in rows:
        m = _OPT_RE.match(o.get("instrument_name", ""))
        if not m or not o.get("mark_iv"):
            continue
        spot = o.get("underlying_price") or spot
        parsed.append((m.group(1), int(m.group(2)), o))
    exps = sorted({e for e, _, _ in parsed}, key=parse_expiry)
    front = exps[0]
    e7 = min(exps, key=lambda e: abs((parse_expiry(e) - now).days - 7))
    e30 = min(exps, key=lambda e: abs((parse_expiry(e) - now).days - 30))
    keep = {front, e7, e30}
    kept = [o for e, k, o in parsed
            if e in keep and spot and abs(k / spot - 1) <= 0.20]
    return {"result": kept}


def _get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def _post(url, body, headers=None):
    data = json.dumps(body).encode()
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.load(r)


def _write(name, obj):
    FIX.mkdir(parents=True, exist_ok=True)
    (FIX / name).write_text(json.dumps(obj, indent=2), encoding="utf-8")
    n = len(obj) if isinstance(obj, list) else 1
    print(f"wrote {name}  (len={n})")


def main():
    _write("binance_klines_1d.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1d&limit=60"))
    _write("binance_klines_4h.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=4h&limit=282"))
    _write("binance_klines_1h.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1h&limit=744"))
    _write("binance_klines_1w.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1w&limit=10"))
    _write("binance_klines_1M.json",
           _get(f"{FAPI}/fapi/v1/klines?symbol=BTCUSDT&interval=1M&limit=6"))
    _write("binance_klines_1h_spot.json",
           _get(f"{SPOT}/api/v3/klines?symbol=BTCUSDT&interval=1h&limit=48"))
    _write("binance_oi_1d.json",
           _get(f"{FAPI}/futures/data/openInterestHist?symbol=BTCUSDT&period=1d&limit=10"))
    _write("binance_oi_1h.json",
           _get(f"{FAPI}/futures/data/openInterestHist?symbol=BTCUSDT&period=1h&limit=170"))
    _write("binance_oi_4h.json",
           _get(f"{FAPI}/futures/data/openInterestHist?symbol=BTCUSDT&period=4h&limit=120"))
    _write("binance_funding.json",
           _get(f"{FAPI}/fapi/v1/fundingRate?symbol=BTCUSDT&limit=10"))
    depth = _get(f"{SPOT}/api/v3/depth?symbol=BTCUSDT&limit=5000")
    depth["bids"] = depth["bids"][:500]   # trim -- top levels are nearest mid,
    depth["asks"] = depth["asks"][:500]   # well within the +/-5% bucketing range
    _write("binance_depth.json", depth)
    _write("binance_ls_account.json",
           _get(f"{FAPI}/futures/data/topLongShortAccountRatio?symbol=BTCUSDT&period=4h&limit=2"))
    _write("binance_ls_position.json",
           _get(f"{FAPI}/futures/data/topLongShortPositionRatio?symbol=BTCUSDT&period=4h&limit=2"))
    _write("binance_ls_global.json",
           _get(f"{FAPI}/futures/data/globalLongShortAccountRatio?symbol=BTCUSDT&period=4h&limit=2"))
    futures_prices = _get(f"{FAPI}/fapi/v1/ticker/price")
    trimmed_prices = [p for p in futures_prices
                       if p["symbol"] == "BTCUSDT" or re.match(r"BTCUSDT_\d{6}$", p["symbol"])]
    _write("binance_futures_prices.json", trimmed_prices)
    print(f"  futures_prices: kept {len(trimmed_prices)} of {len(futures_prices)} "
          f"(BTCUSDT + BTCUSDT_* quarterlies only)")
    _write("coinbase_candles.json",
           _get(f"{CB}/products/BTC-USD/candles?granularity=3600", headers=UA))
    _write("hyperliquid_ctx.json",
           _post(HL, {"type": "metaAndAssetCtxs"}))

    _write("yahoo_nq.json",
           _get(f"{YAHOO}/NQ%3DF?range=3mo&interval=1d", headers=BROWSER_UA))
    _write("yahoo_dxy.json",
           _get(f"{YAHOO}/DX-Y.NYB?range=3mo&interval=1d", headers=BROWSER_UA))
    _write("forexfactory_calendar.json",
           _get(FF_CAL, headers=BROWSER_UA))
    stbl_hist = _get(LLAMA_STBL)
    _write("defillama_stablecoins.json", stbl_hist[-40:])
    print(f"  stablecoins: kept last 40 of {len(stbl_hist)} rows; "
          f"latest peggedUSD ~ {stbl_hist[-1]['totalCirculating'].get('peggedUSD')}")

    deribit_full = _get(f"{DERIBIT}?currency=BTC&kind=option")
    trimmed = _trim_deribit(deribit_full, datetime.now(timezone.utc))
    _write("deribit_options.json", trimmed)
    print(f"  deribit: kept {len(trimmed['result'])} instruments "
          f"(underlying ~ {next((o.get('underlying_price') for o in trimmed['result']), None)})")


if __name__ == "__main__":
    main()
