#!/usr/bin/env python3
"""THE HOME'S OPEN INTEREST BEFORE OUR CAPTURE, FROM IRONFLOW'S AND HYDROMANCER'S PUBLIC DATASETS (framing
`openinterests-reviews/90-home-watchlist/LOT5.md`, lot 5 of `CADRAGE.md`).

    uv run --no-project --python 3.12 --with pyarrow --with duckdb python3 scripts/home_oi_history.py [--check]

Run on the Mac, never on a machine: pyarrow and duckdb are not dependencies of the project. Appends
`hour,Total,Crypto,TradFi,BTC` in whole dollars, one row every four hours (00:00, 04:00 ... UTC), to
`src/openinterests/market/home_oi_history.csv`, the file `home_oi.window` reads before the first hour of the capture:
Ironflow's rows before 2026-08-01, Hydromancer's from then to 2026-11-17 20:00 (`HYDRO_HOURS`), Ironflow's after.

IRONFLOW (`ironflow/hyperliquid-open-interest` on Hugging Face, CC BY-NC 4.0, no key): every market's open interest per
hour, `open_interest_usd` = contracts x mark, the definition of our capture (`kept_series._dollars`).
- HIP-3 markets (`xyz:AAPL`): Ironflow gives their contracts, not their price. Priced here by Hyperliquid's public
  `candleSnapshot` (`candles.read`, 4h): the open of the candle starting at that hour, else the close of the last
  candle before it; a market with no candle by then is left out, and counted in the summary printed.
- HIP-3 UNREAD: Ironflow has no HIP-3 row before 2026-04-29 20:00, while HIP-3 markets trade since 2025-10-13
  (`HIP3_FROM`). An hour after `HIP3_FROM` without any HIP-3 row leaves TradFi empty (unknown, never 0); Total is the
  sum of every market Ironflow knows that hour, the first dex (Vincent, 2026-12-09: « tu fais le total du reste »);
  Crypto and BTC kept (HIP-3's crypto markets under 1 % of Crypto on 2026-04-29).
- A month Ironflow publishes later only appends rows after the file's last; a month with no file gives no row: the
  Home's line breaks there (a gap stays a gap).

HYDROMANCER (`Hydromancer/hyperliquid-reservoir` on Hugging Face, CC BY 4.0, commercial use with credit and a link to
hydromancer.xyz; no key; pinned at `HYDRO_REV`, the copy being re-edited and its files removed): every open position on
every dex at five blocks (`SNAPSHOTS`), and every fill of every dex, both sides. A market's open interest is the sum of
its positions' sizes, longs and shorts (Ironflow's and Hyperliquid's); a fill moves it by `oi_change`. Each hour is
rebuilt from the latest snapshot before it, its fills since the snapshot's block added (`rebuild`); the hours before the
first block, from it backward. Every market priced as Ironflow's HIP-3 markets (`Prices`). Nothing raw is downloaded
or kept (Vincent, 2026-12-10: no 15 GB on the Mac): duckdb reads each file's needed columns by ranged reads, in memory,
and only their sums are kept under `--hydro-cache`, a few MB: each snapshot's per market, each day's per market and
four hours.
`--check` writes nothing and prints the proofs: each snapshot rebuilt from the one before it, and 2026-07-31's hours
rebuilt backward from the first snapshot against Ironflow's rows.

Families: the Home's own rule (`home_oi.families`) on Hyperliquid's categories of today (`capture.categories`): a
first-dex market no longer listed counts in Crypto, a HIP-3 market without a family in Total only. Rerunnable: only
the hours after the file's last row are written. The downloads are kept under `~/.cache/openinterests/`."""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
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
DAY = home_oi.DAY
HEADER = "hour," + ",".join(home_oi.FAMILIES)
#: HIP-3'S FIRST MARKET ON HYPERLIQUID: `xyz:XYZ100`'s first daily candle, 2025-10-13 00:00 UTC (read 2026-12-09)
HIP3_FROM = int(datetime(2025, 10, 13, tzinfo=timezone.utc).timestamp() * 1000)
#: THE FAMILIES UNKNOWN IN AN HOUR WITHOUT HIP-3 DATA AFTER `HIP3_FROM`
UNREAD = ("TradFi",)

HYDRO = "https://huggingface.co/datasets/Hydromancer/hyperliquid-reservoir"
HYDRO_API = "https://huggingface.co/api/datasets/Hydromancer/hyperliquid-reservoir/tree"
HYDRO_REV = "6b40203b4363771c26d4b1ecfda7dca92263e3d4"
#: EACH POSITIONS SNAPSHOT'S BLOCK: the fills before this instant are in the snapshot, the fills from it are not.
#: Measured account by account on the `hyperliquid` and `xyz` dexes (2026-12-10): from this instant, every account's
#: next fill starts from the position the snapshot gives it (none: 0), no account differing; a fill later, some do.
SNAPSHOTS = {"2026-08-01": 1785542847736, "2026-09-01": 1788221378243, "2026-10-01": 1790813392491,
             "2026-11-01": 1793491268057, "2026-11-17": 1794873706707}
#: THE HOURS HYDROMANCER GIVES (`home_oi.HYDROMANCER`, the Home's ⓘ credits it): the first snapshot's day, to the last
#: 4-hour boundary of its last day of fills
HYDRO_HOURS = home_oi.HYDROMANCER
#: THE DAY BEFORE, READ BY `--check` ONLY: its hours rebuilt backward, compared with Ironflow's
CHECK_DAY = "2026-07-31"


def _get(url: str, timeout: float = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "home-oi-history"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _day(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).strftime("%Y-%m-%d")


def _ms(day: str) -> int:
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)


# -- Ironflow ----------------------------------------------------------------------------------------------------------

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


def rows(path: Path, after: int, until: "int | None" = None) -> list:
    """`[(hour, coin, contracts, dollars | None)]` of a month's file, one hour in four, after `after` (before `until`)."""
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    t = pq.read_table(path, columns=["timestamp", "coin", "open_interest", "open_interest_usd"])
    ms = pc.divide(t.column("timestamp").cast("int64"), 1000)
    keep = pc.and_(pc.equal(pc.multiply(pc.divide(ms, STEP), STEP), ms), pc.greater(ms, after))
    if until is not None:
        keep = pc.and_(keep, pc.less(ms, until))
    t = t.append_column("ms", ms).filter(keep)
    d = t.to_pydict()
    return list(zip(d["ms"], d["coin"], d["open_interest"], d["open_interest_usd"]))


class Prices:
    """A market's price at an hour: the open of the 4h candle starting then, else the last close before it."""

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


def _append(out: Path, lines: list) -> None:
    with open(out, "a") as f:
        f.write("".join(x + "\n" for x in lines))


def ironflow(out: Path, after: "int | None", cats: dict, prices: Prices, cache: Path, listed: list,
             until: "int | None" = None) -> "int | None":
    """Ironflow's rows after `after` (before `until`) appended; the file's last hour returned."""
    todo = [m for m in listed if (after is None or _month_end(m) > after + STEP)
            and (until is None or _ms(m + "-01") < until)]
    for month in todo:
        found = rows(month_file(month, cache), -1 if after is None else after, until)
        by_hour, unpriced = sums(found, cats, prices)
        lines = [line(hr, by_hour[hr]) for hr in sorted(by_hour)]
        _append(out, lines)
        if lines:
            after = sorted(by_hour)[-1]
        left = ", ".join(f"{c} {n}" for c, n in sorted(unpriced.items()))
        print(f"Ironflow {month}: {len(lines)} rows" + (f"; unpriced rows left out: {left}" if left else ""))
    return after


# -- Hydromancer -------------------------------------------------------------------------------------------------------

class Sql(str):
    """A SQL expression that `+`, `-` and `abs` compose: `oi_change` written once, run on numbers and in duckdb."""

    def __add__(self, other):
        return Sql(f"({self} + {other})")

    def __sub__(self, other):
        return Sql(f"({self} - {other})")

    def __abs__(self):
        return Sql(f"abs({self})")


def oi_change(start, signed):
    """A FILL'S MOVE OF ITS MARKET'S OPEN INTEREST (each side of a trade its own fill): the account's position goes from
    `start` to `start + signed` (a buy positive, a sell negative), its size counted before and after."""
    return abs(start + signed) - abs(start)


#: A FILL'S SIGNED SIZE IN HYDROMANCER'S COLUMNS (a side neither `buy` nor `sell`: NULL, refused)
SIGNED = Sql("CASE WHEN side = 'buy' THEN size WHEN side = 'sell' THEN -size END")


def _duck(sql: str, tries: int = 6) -> list:
    import duckdb
    for k in range(tries):
        try:
            con = duckdb.connect()
            con.sql("SET enable_progress_bar = false")
            return con.sql(sql).fetchall()
        except duckdb.Error as exc:
            if k == tries - 1:
                raise
            print(f"  retry {k + 1}: {str(exc)[:160]}", file=sys.stderr)
            time.sleep(5 * 2 ** k)
    return []


def _moves_sql(url: str, block: "int | None") -> str:
    """A day's fills summed per market and four hours (`oi_change`), the four hours of a snapshot's block cut there."""
    t = "epoch_ms(timestamp)"
    bucket = f"{t} // {STEP} * {STEP}"
    if block is not None:
        bucket = f"CASE WHEN {t} >= {block} AND {t} < {(block // STEP + 1) * STEP} THEN {block} ELSE {bucket} END"
    change = oi_change(Sql("start_position"), SIGNED)
    return (f"SELECT coin, {bucket} AS b, CAST(sum({change}) AS VARCHAR) AS d, "
            f"count(*) FILTER (WHERE {SIGNED} IS NULL OR start_position IS NULL OR coin IS NULL) AS bad "
            f"FROM read_parquet('{url}') GROUP BY ALL ORDER BY b, coin")


def day_moves(dex: str, day: str, cache: Path) -> list:
    """`[(bucket, coin, change)]` of a dex's day of fills, read once then kept."""
    path = cache / HYDRO_REV / "moves" / dex / f"{day}.csv"
    if not path.exists():
        url = f"{HYDRO}/resolve/{HYDRO_REV}/fills_perp/{dex}/fills_perp_{dex}_{day}.parquet"
        got = _duck(_moves_sql(url, SNAPSHOTS.get(day)))
        bad = sum(x[3] for x in got)
        if bad:
            raise SystemExit(f"{dex} {day}: {bad} fills without a side, a start position or a market")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        with open(tmp, "w", newline="") as f:
            csv.writer(f).writerows((b, coin, d) for coin, b, d, _bad in got)
        tmp.rename(path)
    with open(path, newline="") as f:
        return [(int(b), coin, Decimal(d)) for b, coin, d in csv.reader(f)]


def fills_files(first: str, last: str) -> list:
    """`[(dex, day)]`: every dex's fills file from `first` to `last`, at the pinned revision; a day missing inside a
    dex's run refused."""
    base = f"{HYDRO_API}/{HYDRO_REV}/fills_perp"
    out = []
    for dex in sorted(x["path"].rsplit("/", 1)[-1] for x in json.loads(_get(base)) if x.get("type") == "directory"):
        days = sorted(x["path"][-18:-8] for x in json.loads(_get(f"{base}/{dex}"))
                      if x.get("type") == "file" and x["path"].endswith(".parquet"))
        on = [d for d in days if first <= d <= last]
        if on and len(on) != (_ms(on[-1]) - _ms(on[0])) // DAY + 1:
            raise SystemExit(f"{dex}: a day of fills missing between {on[0]} and {on[-1]}")
        out += [(dex, d) for d in on]
    return out


def moves(first: str, last: str, cache: Path) -> dict:
    """`{bucket: {coin: change}}` of every dex's fills from `first` to `last`."""
    files = fills_files(first, last)
    every = set(_day(t) for t in range(_ms(first), _ms(last) + 1, DAY))
    if every - {d for _, d in files}:
        raise SystemExit(f"no fills for {sorted(every - {d for _, d in files})}")
    out: dict = {}
    with ThreadPoolExecutor(4) as pool:
        for got in pool.map(lambda f: day_moves(*f, cache), files):
            for b, coin, d in got:
                row = out.setdefault(b, {})
                row[coin] = row.get(coin, 0) + d
    return out


def _snapshot(day: str, cache: Path) -> list:
    """`[(coin, contracts, notional)]` of a snapshot, its positions summed per market (longs and shorts), read once
    from its file's columns then kept."""
    path = cache / HYDRO_REV / "snapshots" / f"{day}.csv"
    if not path.exists():
        url = f"{HYDRO}/resolve/{HYDRO_REV}/snapshots/positions_{day}.parquet"
        got = _duck(f"SELECT market, CAST(sum(abs(CAST(size AS DECIMAL(20, 10)))) AS VARCHAR), "
                    f"CAST(sum(abs(notional)) AS VARCHAR) FROM read_parquet('{url}') GROUP BY market ORDER BY market")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        with open(tmp, "w", newline="") as f:
            csv.writer(f).writerows(got)
        tmp.rename(path)
    with open(path, newline="") as f:
        return [(m, Decimal(n), float(usd)) for m, n, usd in csv.reader(f)]


def snapshot(day: str, cache: Path) -> dict:
    """`{coin: contracts}` of a snapshot: its positions' sizes summed, longs and shorts."""
    return {m: n for m, n, _usd in _snapshot(day, cache)}


def marks(day: str, cache: Path) -> dict:
    """`{coin: price}` at a snapshot: its positions' notional over their size (`--check` only)."""
    return {m: usd / float(n) for m, n, usd in _snapshot(day, cache) if n}


def rebuild(snaps: dict, moved: dict, hours: list) -> dict:
    """`{hour: {coin: contracts}}`: each hour from the latest snapshot whose block is before it, the fills since the
    block added; an hour before every block from the first, the fills until it taken back. `snaps` `{block: {coin:
    contracts}}`; `moved` `{bucket: {coin: change}}`, a bucket's fills from its start to the next bucket's."""
    blocks, starts = sorted(snaps), sorted(moved)
    cum, run = [{}], {}
    for b in starts:
        for coin, d in moved[b].items():
            run[coin] = run.get(coin, 0) + d
        cum.append(dict(run))

    def before(t: int) -> dict:
        return cum[bisect.bisect_left(starts, t)]
    out = {}
    for hour in hours:
        block = blocks[max(bisect.bisect_right(blocks, hour) - 1, 0)]
        at, then, held = before(hour), before(block), snaps[block]
        out[hour] = {c: held.get(c, 0) + at.get(c, 0) - then.get(c, 0) for c in sorted(set(held) | set(at) | set(then))}
    return out


def priced(contracts: dict, cats: dict, prices: Prices, since: int) -> "tuple[dict, dict]":
    """`({hour: {family: dollars}}, {coin: hours left out unpriced})`; a market rebuilt below 0 counted 0 (measured on
    markets the next snapshot has closed only, a dex wound down or a market delisted: `--check`)."""
    out, unpriced = {}, {}
    for hour in sorted(contracts):
        row = out[hour] = dict.fromkeys(home_oi.FAMILIES, 0.0)
        for coin, n in contracts[hour].items():
            if n <= 0:
                continue
            px = prices.at(coin, hour, since)
            if px is None:
                unpriced[coin] = unpriced.get(coin, 0) + 1
                continue
            for fam in home_oi.families(coin, cats):
                row[fam] += float(n) * px
    return out, unpriced


def hydromancer(out: Path, after: "int | None", cats: dict, prices: Prices, cache: Path) -> "int | None":
    """Hydromancer's rows after `after` (`HYDRO_HOURS`) appended; the file's last hour returned."""
    first, last = HYDRO_HOURS
    hours = [h for h in range(first, last + 1, STEP) if after is None or h > after]
    if not hours:
        return after
    snaps = {block: snapshot(day, cache) for day, block in SNAPSHOTS.items()}
    contracts = rebuild(snaps, moves(_day(first), _day(last), cache), hours)
    short: dict = {}
    for hour in hours:
        for coin, n in contracts[hour].items():
            if n < 0:
                short[coin] = short.get(coin, 0) + 1
    by_hour, unpriced = priced(contracts, cats, prices, first)
    _append(out, [line(h, by_hour[h]) for h in hours])
    left = ", ".join(f"{c} {n}" for c, n in sorted(unpriced.items()))
    below = ", ".join(f"{c} {n}" for c, n in sorted(short.items()))
    print(f"Hydromancer: {len(hours)} rows" + (f"; unpriced hours left out: {left}" if left else "")
          + (f"; hours rebuilt below 0, counted 0: {below}" if below else ""))
    return hours[-1]


def check(out: Path, cats: dict, prices: Prices, cache: Path) -> int:
    """THE PROOFS, nothing written: each snapshot rebuilt from the one before it; 2026-07-31 rebuilt backward from the
    first snapshot against the file's rows (Ironflow's)."""
    snaps = {block: snapshot(day, cache) for day, block in SNAPSHOTS.items()}
    moved = moves(CHECK_DAY, _day(HYDRO_HOURS[1]), cache)
    blocks = sorted(snaps)
    print("CLOSURE: each snapshot rebuilt from the one before it, per market, in dollars at the snapshot's marks")
    for (day, a), b in zip(sorted(SNAPSHOTS.items(), key=lambda x: x[1]), blocks[1:]):
        got, want = rebuild({a: snaps[a]}, moved, [b])[b], snaps[b]
        mark = {**marks(day, cache), **marks(_day(b), cache)}           # a market closed by then at its earlier mark
        diff = {c: float(got.get(c, 0) - want.get(c, 0)) for c in set(got) | set(want)}
        diff = {c: d for c, d in diff.items() if abs(d) > 1e-9 * max(1.0, float(want.get(c, 0)))}  # beyond float noise
        usd = {c: abs(d) * mark.get(c, 0.0) for c, d in diff.items()}
        total = sum(float(n) * mark.get(c, 0.0) for c, n in want.items())
        held = {c: abs(d) / float(want[c]) for c, d in diff.items() if want.get(c)}
        worst = max(held, key=held.get) if held else None
        print(f"  {day} -> {_day(b)}: {len(want)} markets, {total / 1e9:.3f} B$; {len(diff)} differ by "
              f"{sum(usd.values()) / 1e6:.2f} M$ ({sum(usd.values()) / total:.4%}), "
              f"{sum(1 for c in diff if not want.get(c))} of them closed by then; max relative error of a market still "
              f"open {held[worst] if worst else 0:.3%}" + (f" ({worst}, {usd[worst] / 1e6:.2f} M$)" if worst else ""))
        for c in sorted(usd, key=usd.get, reverse=True)[:5]:
            print(f"    {c}: {got.get(c, 0)} vs {want.get(c, 0)} ({usd[c] / 1e6:.2f} M$)")
    hours = list(range(_ms(CHECK_DAY), _ms(CHECK_DAY) + DAY, STEP))
    theirs = {int(r[0]): r[1:] for r in (x.split(",") for x in out.read_text().splitlines()[1:]) if int(r[0]) in hours}
    mine, unpriced = priced(rebuild({blocks[0]: snaps[blocks[0]]}, moved, hours), cats, prices, hours[0])
    print(f"OVERLAP: {CHECK_DAY} rebuilt backward from the {_day(blocks[0])} snapshot vs the file's (Ironflow's) rows"
          + (f"; unpriced: {unpriced}" if unpriced else ""))
    for h in hours:
        if h not in theirs:
            continue
        cells = []
        for k, fam in enumerate(home_oi.FAMILIES):
            ref = int(theirs[h][k])
            cells.append(f"{fam} {mine[h][fam] / 1e9:.3f} vs {ref / 1e9:.3f} ({(mine[h][fam] - ref) / ref:+.2%})")
        print(f"  {datetime.fromtimestamp(h / 1000, timezone.utc):%H:%M} " + ", ".join(cells))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", type=Path, default=ROOT / home_oi.HISTORY)
    ap.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "openinterests" / "ironflow")
    ap.add_argument("--hydro-cache", type=Path, default=Path.home() / ".cache" / "openinterests" / "hydromancer")
    ap.add_argument("--check", action="store_true", help="print the proofs, write nothing")
    args = ap.parse_args(argv)
    cats = cap.categories()
    if not cats:
        print("Hyperliquid's categories unread: nothing written", file=sys.stderr)
        return 1
    prices = Prices(int(time.time() * 1000))
    if args.check:
        return check(args.out, cats, prices, args.hydro_cache)
    was = after = last_hour(args.out)
    if not args.out.exists():
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(HEADER + "\n")
    listed = months()
    after = ironflow(args.out, after, cats, prices, args.cache, listed, until=HYDRO_HOURS[0])
    after = hydromancer(args.out, after, cats, prices, args.hydro_cache)
    after = ironflow(args.out, after, cats, prices, args.cache, listed)
    print("nothing new" if after == was else f"rows appended to {args.out}, the last {after}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
