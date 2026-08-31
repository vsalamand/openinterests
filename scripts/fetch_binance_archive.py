"""EXPERIMENT #3 — Binance public-archive fetcher (the one documented gap).

Downloads, for the M1 exploration substrate ONLY:
  - daily futures METRICS (5-min OI, L/S ratios) per symbol;
  - monthly 1h futures KLINES (taker buy volume -> CVD) per symbol.
HARD END DATE 2026-05-31: the frozen protocol forbids any stage-E data
beyond it (Holdout-2 sealed, dead zone after). Nothing here reads outcomes.
Free source (data.binance.vision), checksummed by the venue, resumable.

Usage: python3 scripts/fetch_binance_archive.py [dest=data/binance]
Registry: new brick — recorded in docs/BRIQUES.md on landing.
"""
from __future__ import annotations

import sys
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

BASE = "https://data.binance.vision/data/futures/um"
END = date(2026, 5, 31)          # frozen bound — never raised here
START_METRICS = date(2024, 10, 29)
MONTHS_KLINES = [(y, m) for y in (2024, 2025, 2026)
                 for m in range(1, 13)
                 if date(2024, 10, 1) <= date(y, m, 1) <= date(2026, 5, 1)]
SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT",
           "1000PEPEUSDT", "SUIUSDT", "AVAXUSDT", "NEARUSDT", "LINKUSDT",
           "TAOUSDT", "ENAUSDT", "WIFUSDT", "ZECUSDT", "XMRUSDT",
           # partiels (depuis leur listing) :
           "FARTCOINUSDT", "TRUMPUSDT", "PUMPUSDT", "HYPEUSDT", "LITUSDT"]


def grab(url: str, dest: Path) -> str:
    if dest.exists() and dest.stat().st_size > 0:
        return "skip"
    try:
        urllib.request.urlretrieve(url, dest)
        return "ok"
    except Exception:
        if dest.exists():
            dest.unlink()
        return "miss"        # jour/mois pre-listing: normal, journalise


def main(dest_root: str = "data/binance") -> None:
    root = Path(dest_root)
    got = {"ok": 0, "skip": 0, "miss": 0}
    for sym in SYMBOLS:
        d = root / "metrics" / sym
        d.mkdir(parents=True, exist_ok=True)
        day = START_METRICS
        while day <= END:
            f = f"{sym}-metrics-{day.isoformat()}.zip"
            got[grab(f"{BASE}/daily/metrics/{sym}/{f}", d / f)] += 1
            day += timedelta(days=1)
            time.sleep(0.03)
        k = root / "klines_1h" / sym
        k.mkdir(parents=True, exist_ok=True)
        for y, m in MONTHS_KLINES:
            f = f"{sym}-1h-{y}-{m:02d}.zip"
            got[grab(f"{BASE}/monthly/klines/{sym}/1h/{f}", k / f)] += 1
            time.sleep(0.05)
        print(f"{sym}: {got}", flush=True)
    print(f"DONE {got}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
