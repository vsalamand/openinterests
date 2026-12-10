#!/usr/bin/env python3
"""THE HOME'S OPEN INTEREST BEFORE OUR CAPTURE, FROM IRONFLOW'S PUBLIC DATASET (framing
`openinterests-reviews/90-home-watchlist/LOT5.md`, lot 5 of `CADRAGE.md`).

    uv run --no-project --python 3.12 --with pyarrow python3 scripts/home_oi_history.py

Run on the Mac, never on a machine: pyarrow is not a dependency of the project. Reads Ironflow's monthly Parquet files
(`ironflow/hyperliquid-open-interest` on Hugging Face, CC BY-NC 4.0, no key: every market's open interest per hour,
`open_interest_usd` = contracts x mark, the definition of our capture, `kept_series._dollars`), keeps one hour in four
(00:00, 04:00 ... UTC), and appends `hour,Total,Crypto,TradFi,BTC` in whole dollars to
`src/openinterests/market/home_oi_history.csv`, the file `home_oi.window` reads before the first hour of the capture.

- HIP-3 markets (`xyz:AAPL`): Ironflow gives their contracts, not their price. Priced here by Hyperliquid's public
  `candleSnapshot` (`candles.read`, 4h): the open of the candle starting at that hour, else the close of the last
  candle before it; a market with no candle by then is left out, and counted in the summary printed.
- Families: the Home's own rule (`home_oi.families`) on Hyperliquid's categories of today (`capture.categories`): a
  first-dex market no longer listed counts in Crypto, a HIP-3 market without a family in Total only.
- HIP-3 UNREAD: Ironflow has no HIP-3 row before 2026-04-29 20:00, while HIP-3 markets trade since 2025-10-13
  (`HIP3_FROM`). An hour after `HIP3_FROM` without any HIP-3 row leaves TradFi empty (unknown, never 0); Total is the
  sum of every market Ironflow knows that hour, the first dex (Vincent, 2026-12-09: « tu fais le total du reste »);
  Crypto and BTC kept (HIP-3's crypto markets under 1 % of Crypto on 2026-04-29).
- Rerunnable: only the hours after the file's last row are written; a month Ironflow publishes later only appends rows.
  A month with no file gives no row: the Home's line breaks there (a gap stays a gap).

The monthly files are kept under `~/.cache/openinterests/ironflow/` (`--cache`), read again from there."""
from __future__ import annotations

import argparse
import bisect
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from openinterests.market import candles as cd  # noqa: E402
from openinterests.market import capture as cap  # noqa: E402
from openinterests.market import home_oi  # noqa: E402
from openinterests.market.hl_info import Unavailable  # noqa: E402

DATASET = "https://huggingface.co/datasets/ironflow/hyperliquid-open-interest"
LISTING = "https://huggingface.co/api/datasets/ironflow/hyperliquid-open-interest/tree/main/data"
H, STEP = home_oi.H, 4 * home_oi.H
HEADER = "hour," + ",".join(home_oi.FAMILIES)
#: HIP-3'S FIRST MARKET ON HYPERLIQUID: `xyz:XYZ100`'s first daily candle, 2025-10-13 00:00 UTC (read 2026-12-09)
HIP3_FROM = int(datetime(2025, 10, 13, tzinfo=timezone.utc).timestamp() * 1000)
#: THE FAMILIES UNKNOWN IN AN HOUR WITHOUT HIP-3 DATA AFTER `HIP3_FROM`
UNREAD = ("TradFi",)


def _get(url: str, timeout: float = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "home-oi-history"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def months() -> list:
    """The months Ironflow has published, `YYYY-MM`, oldest first."""
    listing = json.loads(_get(LISTING))
    return sorted(x["path"][5:12] for x in listing
                  if x.get("type") == "file" and x["path"].startswith("data/") and x["path"].endswith(".parquet"))


def month_file(month: str, cache: Path) -> Path:
    path = cache / "data" / f"{month}.parquet"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(_get(f"{DATASET}/resolve/main/data/{month}.parquet", timeout=300))
        tmp.rename(path)
    return path


def _month_end(month: str) -> int:
    y, m = int(month[:4]), int(month[5:7])
    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp() * 1000)


def last_hour(out: Path) -> "int | None":
    if not out.exists():
        return None
    last = None
    for line in out.read_text().splitlines():
        head = line.split(",", 1)[0]
        if head.isdigit():
            last = int(head)
    return last


def rows(path: Path, after: int) -> list:
    """`[(hour, coin, contracts, dollars | None)]` of a month's file, one hour in four, after `after`."""
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    t = pq.read_table(path, columns=["timestamp", "coin", "open_interest", "open_interest_usd"])
    ms = pc.divide(t.column("timestamp").cast("int64"), 1000)
    keep = pc.and_(pc.equal(pc.multiply(pc.divide(ms, STEP), STEP), ms), pc.greater(ms, after))
    t = t.append_column("ms", ms).filter(keep)
    d = t.to_pydict()
    return list(zip(d["ms"], d["coin"], d["open_interest"], d["open_interest_usd"]))


class Prices:
    """HIP-3 markets' price at an hour: the open of the 4h candle starting then, else the last close before it."""

    def __init__(self, now_ms: int):
        self.now, self.pacer, self.kept = now_ms, cd.Pacer(), {}

    def at(self, coin: str, hour: int, since: int) -> "float | None":
        if coin not in self.kept:
            try:
                got = cd.read(coin, "4h", since // STEP * STEP, self.now, pacer=self.pacer)
            except Unavailable as exc:
                print(f"  {coin}: no candles ({exc})", file=sys.stderr)
                got = []
            by_t = {int(k["t"]): (float(k["o"]), float(k["c"])) for k in got}
            self.kept[coin] = (sorted(by_t), by_t)
        times, candles = self.kept[coin]
        if hour in candles:
            return candles[hour][0]
        i = bisect.bisect_left(times, hour)
        return candles[times[i - 1]][1] if i else None


def sums(found: list, cats: dict, prices: Prices) -> "tuple[dict, dict]":
    """`({hour: {family: dollars}}, {coin: rows left out unpriced})`."""
    first = {}
    for hour, coin, _n, usd in found:
        if usd is None and coin not in first:
            first[coin] = hour
    out, unpriced = {}, {}
    for hour, coin, contracts, usd in found:
        if usd is None:
            if not contracts:
                usd = 0.0
            else:
                px = prices.at(coin, hour, first[coin])
                if px is None:
                    unpriced[coin] = unpriced.get(coin, 0) + 1
                    continue
                usd = contracts * px
        row = out.setdefault(hour, dict.fromkeys(home_oi.FAMILIES, 0.0))
        for fam in home_oi.families(coin, cats):
            row[fam] += usd
    hip3 = {hour for hour, coin, _n, _u in found if ":" in coin}
    for hour, row in out.items():
        if hour >= HIP3_FROM and hour not in hip3:
            row.update(dict.fromkeys(UNREAD))
    return out, unpriced


def line(hour: int, row: dict) -> str:
    """`hour,Total,Crypto,TradFi,BTC` in whole dollars, a family unknown empty."""
    return ",".join([str(hour)] + ["" if row[f] is None else str(int(round(row[f]))) for f in home_oi.FAMILIES])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=ROOT / home_oi.HISTORY)
    ap.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "openinterests" / "ironflow")
    args = ap.parse_args(argv)
    cats = cap.categories()
    if not cats:
        print("Hyperliquid's categories unread: nothing written", file=sys.stderr)
        return 1
    after = last_hour(args.out)
    todo = [m for m in months() if after is None or _month_end(m) > after + STEP]
    if not todo:
        print(f"nothing new after {after}")
        return 0
    prices = Prices(int(time.time() * 1000))
    if not args.out.exists():
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(HEADER + "\n")
    written = 0
    for month in todo:
        found = rows(month_file(month, args.cache), -1 if after is None else after)
        by_hour, unpriced = sums(found, cats, prices)
        lines = [line(hr, by_hour[hr]) for hr in sorted(by_hour)]
        with open(args.out, "a") as f:
            f.write("".join(x + "\n" for x in lines))
        written += len(lines)
        if lines:
            after = sorted(by_hour)[-1]
        left = ", ".join(f"{c} {n}" for c, n in sorted(unpriced.items()))
        print(f"{month}: {len(lines)} rows" + (f"; unpriced rows left out: {left}" if left else ""))
    print(f"{written} rows appended to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
