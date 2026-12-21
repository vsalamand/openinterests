"""THE POSITIONS COLLECTOR'S ONE-OFF SEED (study 102-oi-levels, slice 1): the accounts holding `MIN_USD` or more in a
market in Hydromancer's public snapshot of every open position (Hugging Face, CC BY 4.0, credit and link:
https://huggingface.co/datasets/Hydromancer/hyperliquid-reservoir), the largest first, each with the dexes it holds.
Run on the Mac, never on a machine (it reads about 30 MB of columns by ranged requests); the file is then dropped at
the collector's `<OI_POSITIONS_DIR>/seed.json`, taken at its next save.

    uv run --no-project --python 3.12 --with duckdb python scripts/oi_levels_seed.py [--day 2026-12-14] --out seed.json

Its weight on the collector: 2 per account and dex (`clearinghouseState`), within the seed's rate
(`market.positions.SEED_RATE`), Hyperliquid's own dex always read: 17 707 accounts on 2026-12-14, 52 872 weight,
3.7 hours."""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HF = "https://huggingface.co/datasets/Hydromancer/hyperliquid-reservoir/resolve/main/snapshots/positions_{day}.parquet"
MIN_USD = 10_000
RATE = 240                                              # market.positions.SEED_RATE, said without importing it


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--day", default="2026-12-14", help="the snapshot's day")
    p.add_argument("--out", required=True)
    p.add_argument("--min-usd", type=float, default=MIN_USD)
    args = p.parse_args(argv)
    import duckdb
    url = HF.format(day=args.day)
    rows = duckdb.connect().sql(f"""
        WITH p AS (SELECT lower("user") AS u, abs(notional) AS n,
                          CASE WHEN position(':' IN market) > 0 THEN split_part(market, ':', 1) ELSE '' END AS d
                   FROM read_parquet('{url}') WHERE notional <> 0)
        SELECT u, max(n) AS biggest, list(DISTINCT d) AS dexes FROM p GROUP BY u
        HAVING max(n) >= {float(args.min_usd)} ORDER BY biggest DESC""").fetchall()
    accounts = [[u, sorted(set(d))] for u, _n, d in rows]
    weight = 2 * sum(len(set([""] + d)) for _u, d in accounts)
    Path(args.out).write_text(json.dumps({"source": url, "made_ms": int(time.time() * 1000), "min_usd": args.min_usd,
                                          "accounts": accounts}))
    print(f"{len(accounts)} accounts, weight {weight}, about {weight / RATE / 60:.1f} h at {RATE} a minute",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
