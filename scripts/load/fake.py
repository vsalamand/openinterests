#!/usr/bin/env python3
"""THE FAKE HYPERLIQUID OF THE SIMULATED LOAD (plan A8 rev. 2, §4, third layer): it answers from the snapshot's market
data, counts each request's weight and sends nothing. It runs beside the replayed services, in their loopback-only network
namespace and OUTSIDE their slice — its own CPU and memory are not the services' (the guard, `guard.py`, sends it every
request a replayed process makes to a host other than loopback). Every request is one line of its registry: instant,
environment, unit, process, host, type, items, weight, market or account read. An unknown host or type is answered 599
and written `unknown`: the trial fails on it. Telegram answers an empty « ok », counted, its long poll waited.

    python3 scripts/load/fake.py --fixtures <snapshot> --registry <file> --port 8799 [--latency 0.3]
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import re
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from openinterests.research.momentum_breakout.candles import INTERVAL_MS, weight as candle_weight  # noqa: E402

HL = ("api.hyperliquid.xyz", "api.hyperliquid-testnet.xyz")
#: HYPERLIQUID'S WEIGHTS, from its documentation « Rate limits and user limits », read 2026-11-17: 1 200 a minute per IP;
#: these weigh 2, `userRole` 60, every other info request 20; these add one per 20 items returned; candles per 60 (code)
LIGHT = {"l2Book", "allMids", "clearinghouseState", "orderStatus", "spotClearinghouseState", "exchangeStatus"}
PER_20 = {"recentTrades", "historicalOrders", "userFills", "userFillsByTime", "fundingHistory", "userFunding",
          "nonUserFundingUpdates", "twapHistory", "userTwapSliceFills", "userTwapSliceFillsByTime"}
_SUMMARY = {"accountValue": "0.0", "totalNtlPos": "0.0", "totalRawUsd": "0.0", "totalMarginUsed": "0.0"}
#: THE ACCOUNT READS: a simulated address holds nothing on Hyperliquid
ACCOUNT = {"clearinghouseState": {"marginSummary": _SUMMARY, "crossMarginSummary": _SUMMARY, "withdrawable": "0.0",
                                  "crossMaintenanceMarginUsed": "0.0", "assetPositions": []},
           "spotClearinghouseState": {"balances": []}, "frontendOpenOrders": [], "openOrders": [], "userFills": [],
           "userFillsByTime": [], "userFunding": [], "userNonFundingLedgerUpdates": [], "historicalOrders": [],
           "portfolio": [[p, {"accountValueHistory": [], "pnlHistory": [], "vlm": "0.0"}]
                         for p in ("day", "week", "month", "allTime", "perpDay", "perpWeek", "perpMonth", "perpAllTime")],
           "userFees": {"userCrossRate": "0.00045", "userAddRate": "0.00015", "dailyUserVlm": []},
           "userRole": {"role": "missing"}, "userAbstraction": "default", "orderStatus": {"status": "unknownOid"}}


def weight(kind: str, items: int) -> int:
    if kind == "candleSnapshot":
        return candle_weight(items)
    if kind == "userRole":
        return 60
    return 2 if kind in LIGHT else 20 + (math.ceil(items / 20) if kind in PER_20 else 0)


class Market:
    """The snapshot's market data: the latest capture, the kept candles, each prolonged by a seeded random walk."""

    def __init__(self, root):
        self.root, self.walks, self.lock = Path(root), {}, threading.Lock()
        days = sorted(self.root.glob("asset-ctx-*.jsonl.gz"))
        with gzip.open(days[-1], "rt") as f:
            self.capture = json.loads(f.readlines()[-1])
        self.dexes = sorted({c.split(":")[0] for c in self.capture["ctx"] if ":" in c})

    def coins(self, dex=None):
        return [c for c in sorted(self.capture["ctx"]) if (c.split(":")[0] if ":" in c else None) == (dex or None)]

    def ctx(self, coin):
        oi, mark, oracle, funding, vlm = self.capture["ctx"][coin]
        return {"openInterest": oi, "markPx": mark, "oraclePx": oracle, "funding": funding, "dayNtlVlm": vlm,
                "prevDayPx": self.capture.get("prev_day", {}).get(coin, mark), "midPx": mark, "premium": "0.0",
                "impactPxs": [mark, mark], "dayBaseVlm": "0.0"}

    def universe(self, dex=None):
        return [{"name": c, "szDecimals": 2, "maxLeverage": 10} for c in self.coins(dex)]

    def _kept(self, coin, iv):
        name = coin.replace(":", "_") + ".json.gz"
        for p in (self.root / "markets-facts" / "candles" / iv / name, self.root / f"candles-{iv}" / name):
            if p.is_file():
                doc = json.loads(gzip.decompress(p.read_bytes()))
                rows = doc.get("rows") or doc.get("candles") or []
                return [r if isinstance(r, dict) else dict(zip("tohlcv", r + ["0.0"] * (6 - len(r)))) for r in rows]
        return []

    def candles(self, coin, iv, start, end):
        """`[start, end]`'s candles of `coin`: the kept ones, then a random walk at a fixed seed from the last close."""
        step = INTERVAL_MS[iv]
        with self.lock:
            rows = self.walks.get((coin, iv))
            if rows is None:
                mark = float(self.capture["ctx"].get(coin, ["0", "1"])[1])
                rows = self._kept(coin, iv) or [{"t": (end // step - 300) * step, "o": mark, "h": mark, "l": mark,
                                                 "c": mark, "v": "0.0"}]
                self.walks[(coin, iv)] = rows
            while rows[-1]["t"] + step <= end:
                last, rng = rows[-1], random.Random(f"{coin}|{iv}|{rows[-1]['t']}")
                o = float(last["c"])
                c = o * (1 + rng.gauss(0, 0.004 * math.sqrt(step / 3_600_000)))
                rows.append({"t": last["t"] + step, "o": str(o), "c": str(c), "h": str(max(o, c) * 1.001),
                             "l": str(min(o, c) * 0.999), "v": last.get("v", "0.0")})
        return [{"t": r["t"], "T": r["t"] + step - 1, "s": coin, "i": iv, "o": str(r["o"]), "c": str(r["c"]),
                 "h": str(r["h"]), "l": str(r["l"]), "v": str(r.get("v", "0.0")), "n": 100}
                for r in rows if start <= r["t"] <= end][-5000:]


def info(market: Market, body: dict):
    """(answer, items, account read) of one `info` body; KeyError for a type the bench does not know."""
    kind, dex = body.get("type"), body.get("dex") or None
    if kind in ACCOUNT:
        return ACCOUNT[kind], 0, True
    if kind == "candleSnapshot":
        r = body["req"]
        rows = market.candles(r["coin"], r["interval"], int(r["startTime"]), int(r.get("endTime") or time.time() * 1e3))
        return rows, len(rows), False
    if kind == "metaAndAssetCtxs":
        return [{"universe": market.universe(dex)}, [market.ctx(c) for c in market.coins(dex)]], 0, False
    if kind == "meta":
        return {"universe": market.universe(dex)}, 0, False
    if kind == "allMids":
        return {c: market.ctx(c)["markPx"] for c in market.coins(dex)}, 0, False
    if kind == "perpDexs":
        return [None] + [{"name": d, "fullName": d, "deployer": "0x" + "0" * 40} for d in market.dexes], 0, False
    if kind == "perpCategories":
        return [[c, k] for c, k in sorted(market.capture.get("categories", {}).items())], 0, False
    if kind == "fundingHistory":
        rows = [{"coin": body["coin"], "fundingRate": market.ctx(body["coin"])["funding"], "premium": "0.0", "time": t}
                for t in range(int(body["startTime"]) // 3_600_000 * 3_600_000 + 3_600_000,
                               int(body.get("endTime") or time.time() * 1e3), 3_600_000)][-500:]
        return rows, len(rows), False
    raise KeyError(kind)


def outside(market: Market, host: str, path: str, query: dict):
    """Binance and Coinbase, from the same candles; KeyError for a path the bench does not know."""
    if host in ("api.binance.com", "fapi.binance.com") and path.endswith("/klines"):
        coin, iv = query["symbol"][0].removesuffix("USDT"), query.get("interval", ["4h"])[0]
        step = INTERVAL_MS[iv]
        end = int(query.get("endTime", [time.time() * 1e3])[0])
        start = int(query.get("startTime", [end - step * int(query.get("limit", ["500"])[0])])[0])
        return [[r["t"], r["o"], r["h"], r["l"], r["c"], r["v"], r["T"], "0", 100, "0", "0", "0"]
                for r in market.candles(coin, iv, start, end)]
    if host == "api.binance.com" and path.endswith("/depth"):
        return {"lastUpdateId": 1, "bids": [], "asks": []}
    if host == "api.exchange.coinbase.com" and path.endswith("/trades"):
        return trades(market, path.split("/")[2], int(query.get("after", ["0"])[0]), int(time.time() * 1000))
    if host == "api.exchange.coinbase.com" and path.endswith("/book"):
        return {"bids": [], "asks": [], "sequence": 1}
    if host == "api.coinbase.com" and "/candles" in path:
        return {"candles": []}
    raise KeyError(f"{host}{path}")


#: THE SPOT COLLECTOR'S TRADES, synthetic: one a second for every product, ids following the clock, so that each poll
#: has its pages to read, sum and write — said in the report, never taken for Coinbase's own rates
TRADES_PER_S = 1


def trades(market: Market, product: str, after: int, now_ms: int) -> list:
    """Coinbase's `/products/<p>/trades`: the 1 000 latest, or those before `after`, newest first."""
    top = now_ms // 1000 * TRADES_PER_S
    hi = min(top, after - 1) if after else top
    mark = market.capture["ctx"].get(product.split("-")[0], [None, "1.0"])[1]
    return [{"trade_id": i, "side": "sell" if i % 2 else "buy", "size": "0.01", "price": mark,
             "time": datetime.fromtimestamp(i / TRADES_PER_S, timezone.utc).isoformat(timespec="milliseconds")
             .replace("+00:00", "Z")} for i in range(hi, max(hi - 1000, 0), -1)]


def server(market: Market, registry: Path, *, port: int, latency: float) -> ThreadingHTTPServer:
    lock, sent = threading.Lock(), [0]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_a):
            pass

        def do_GET(self):
            self.do_POST()

        def do_POST(self):
            t0, h = time.time(), self.headers
            host, u = h.get("X-Bench-Host", "?"), urlsplit(self.path)
            raw = self.rfile.read(int(h.get("Content-Length") or 0))
            row = {"t": t0, "env": h.get("X-Bench-Env"), "unit": h.get("X-Bench-Unit"), "pid": h.get("X-Bench-Pid"),
                   "host": host, "path": u.path}
            try:
                if host in HL and u.path == "/info":
                    body = json.loads(raw)
                    answer, items, account = info(market, body)
                    row.update(type=body["type"], items=items, weight=weight(body["type"], items), account=account)
                elif host == "api.telegram.org":
                    method = u.path.rsplit("/", 1)[-1]
                    if method == "getUpdates":
                        time.sleep(min(float((json.loads(raw or b"{}") or {}).get("timeout", 0)), 50))
                        answer = {"ok": True, "result": []}
                    else:
                        sent[0] += 1
                        answer = {"ok": True, "result": {"message_id": sent[0], "date": int(t0), "chat": {"id": 1}}}
                    row.update(type=f"telegram.{method}", telegram=method != "getUpdates")
                else:
                    answer = outside(market, host, u.path, parse_qs(u.query))
                    row.update(type=re.sub(r"/products/[^/]+", "/products/*", u.path),
                               items=len(answer) if isinstance(answer, list) else 0)
                status, data = 200, json.dumps(answer).encode()
            except (KeyError, ValueError, TypeError) as exc:
                row.update(unknown=repr(exc)[:200])
                status, data = 599, b'{"error": "unknown to the bench"}'
            time.sleep(latency)
            with lock, registry.open("a") as f:
                f.write(json.dumps(row) + "\n")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--fixtures", required=True)
    a.add_argument("--registry", required=True)
    a.add_argument("--port", type=int, default=8799)
    a.add_argument("--latency", type=float, default=0.3)
    o = a.parse_args()
    server(Market(o.fixtures), Path(o.registry), port=o.port, latency=o.latency).serve_forever()
