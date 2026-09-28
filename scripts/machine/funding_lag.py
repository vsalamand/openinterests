#!/usr/bin/env python3
"""THE FUNDING PUBLICATION LAG (mandate MVP 2 T3 §4): how long after the top
of hour h the rate keyed h appears in Hyperliquid's public fundingHistory.

Polls every 5 s from 30 s before each of the next N hour boundaries until
the rate keyed at that boundary is served (or 20 minutes pass), and prints
one JSON line per boundary: the first instant it was seen, the row's own
`time` field, and the lag. Public read, no key."""
import json, sys, time, urllib.request

URL = "https://api.hyperliquid.xyz/info"


def rows(coin, start_ms):
    req = urllib.request.Request(URL, json.dumps({"type": "fundingHistory", "coin": coin,
                                                  "startTime": start_ms}).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def main(n=3, coin="BTC"):
    for _ in range(n):
        h = (int(time.time()) // 3600 + 1) * 3600
        while time.time() < h - 30:
            time.sleep(min(20, h - 30 - time.time()))
        vu, row, essais, erreurs = None, None, 0, 0
        while time.time() < h + 1200:
            essais += 1
            try:
                for f in rows(coin, (h - 3600) * 1000):
                    if f["time"] // 1000 - (f["time"] // 1000) % 3600 == h:
                        vu, row = time.time(), f
                        break
            except Exception:
                erreurs += 1
            if vu:
                break
            time.sleep(5)
        print(json.dumps({"coin": coin, "hour": h, "hour_utc": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(h)),
                          "first_seen": round(vu, 1) if vu else None,
                          "lag_s": round(vu - h, 1) if vu else None,
                          "row_time_ms_offset": (row["time"] - h * 1000) if row else None,
                          "polls": essais, "errors": erreurs, "poll_every_s": 5}), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
