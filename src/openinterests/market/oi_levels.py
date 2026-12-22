"""OPEN INTEREST WALLS AND LIQUIDATION CLUSTERS, FROM EXACT POSITIONS (study 102-oi-levels, method (b); source (a), the
approximate profile, dropped by the study). Pure: no read, no file, no clock.

Hyperliquid publishes every account's positions with their entry and liquidation prices (`clearinghouseState`). The
collector (`market.positions`, on the collecting machine only) reads the largest accounts in turn; this module turns
their positions into each market's document — what every consumer reads, never an address in it:

    {"v", "coin", "as_of_ms", "mark", "grid",
     "coverage": {"oi_usd", "held_usd", "share", "accounts", "long_usd", "short_usd",
                  "no_liq_usd", "no_liq_accounts", "read_from_ms", "read_to_ms"},
     "entries":   [[low, high, long_usd, short_usd, accounts], ...],   open positions by entry price (the OI walls)
     "long_liq":  [[low, high, usd, accounts], ...],                   longs liquidated at these prices
     "short_liq": [[low, high, usd, accounts], ...]}                   shorts liquidated at these prices

THE GRID: 0.1 % geometric bins, `k = floor(ln(price) / ln(1.001))`, the same for every market and hour. Dollars are at
the mark (`|size| × mark`), the dollars at stake now.

COVERAGE, NEVER « THE WHOLE MARKET »: `share` is the dollars of the accounts read over the market's open interest on
both sides (`openInterest × mark`: Hyperliquid's `openInterest` is the long and the short sizes summed); `read_from_ms` and `read_to_ms` the oldest and newest read among them;
`no_liq_*` the positions Hyperliquid gave no liquidation price.

STATES, NEVER « NO CLUSTER » ON MISSING DATA: `as_of_ms` is the instant the market's own positions were current as of
(`positions.as_of`: at most 5 % of its dollars past their turn), never the publication's; a document is « read » up to
`READ_MS` after it, « stale » up to `NOT_READ_MS`, « not read » beyond, absent, dated ahead of the reader's clock by
more than `AHEAD_MS`, or covering less than `MIN_SHARE` of the market's open interest (or an open interest unread). `nearest` answers a consumer a cluster, « none » only from a
document read, else that document's state."""
from __future__ import annotations

import math
import re

VERSION = 1
#: THE GRID: 0.1 % geometric bins
GRID = 0.001
_LN = math.log1p(GRID)
#: ROWS KEPT WITHIN THIS SHARE OF THE MARK, either side: a level 50 % away is no level for a trade, and keeps the files small
RANGE = 0.5
#: A CLUSTER: five adjacent bins (0.5 %), at least CLUSTER_SHARE of the market's open interest (both sides, in dollars)
CLUSTER_BINS = 5
CLUSTER_SHARE = 0.01
#: A DOCUMENT'S STATES BY AGE (ARCHITECTURE §5, risk 3: 30 minutes for the published aggregate, « not read » past twice)
READ_MS = 30 * 60_000
NOT_READ_MS = 60 * 60_000
#: A DOCUMENT DATED AHEAD OF THE READER'S CLOCK BY MORE THAN THIS IS « NOT READ » (adversarial review of #1808: a clock
#: ahead, or a bundle written so, would otherwise read « read » until that instant passed)
AHEAD_MS = 5 * 60_000
#: A DOCUMENT COVERING LESS OF ITS MARKET'S OPEN INTEREST IS « NOT READ » (adversarial delta review of #1808: a store
#: lost, rebuilt from a handful of accounts, answered « none » on missing data); the seed's accounts held 98.7 % of it
#: on 2026-12-14
MIN_SHARE = 0.5
READ, STALE, NOT_READ = "read", "stale", "not read"
#: AN ACCOUNT'S ADDRESS: nothing that leaves the collecting machine may carry one (`public`)
ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")


def safe(coin: str) -> str:
    """A market's file name: « xyz:GOLD » as « xyz_GOLD »."""
    return coin.replace(":", "_").replace("/", "_")


def bin_of(px: float) -> int:
    return math.floor(math.log(px) / _LN)


def bin_low(k: int) -> float:
    return math.exp(k * _LN)


def _px(x: float) -> float:
    """A price as the files write it: six significant digits."""
    return float(f"{x:.6g}")


def aggregate(coin: str, positions, *, mark: float, oi: "float | None", now_ms: int) -> dict:
    """THE MARKET'S DOCUMENT from its positions: an iterable of `(szi, entry, liq, read_ms)`, one per account, `liq`
    None when Hyperliquid gave none. `oi`: the market's open interest in coins as Hyperliquid states it (the long and
    the short sizes summed, never doubled), None when unread."""
    entries, longs, shorts = {}, {}, {}
    cov = {"long_usd": 0.0, "short_usd": 0.0, "no_liq_usd": 0.0, "no_liq_accounts": 0, "accounts": 0}
    lo, hi = mark * (1 - RANGE), mark * (1 + RANGE)
    read_from = read_to = None
    for szi, entry, liq, read_ms in positions:
        if not szi or entry is None or not entry > 0:
            continue
        usd = abs(szi) * mark
        cov["accounts"] += 1
        cov["long_usd" if szi > 0 else "short_usd"] += usd
        read_from = read_ms if read_from is None else min(read_from, read_ms)
        read_to = read_ms if read_to is None else max(read_to, read_ms)
        if lo <= entry <= hi:
            row = entries.setdefault(bin_of(entry), [0.0, 0.0, 0])
            row[0 if szi > 0 else 1] += usd
            row[2] += 1
        if liq is None or not liq > 0:
            cov["no_liq_usd"] += usd
            cov["no_liq_accounts"] += 1
        elif lo <= liq <= hi:
            row = (longs if szi > 0 else shorts).setdefault(bin_of(liq), [0.0, 0])
            row[0] += usd
            row[1] += 1
    held = cov["long_usd"] + cov["short_usd"]
    #: HYPERLIQUID'S `openInterest` ALREADY COUNTS BOTH SIDES (Hydromancer's snapshot of 2026-12-14: BTC 21 437 long and
    #: 21 437 short against an open interest of 46 250 a week later); doubled, every market read about 46 %, « not read »
    oi_usd = oi * mark if oi is not None and oi > 0 else None
    coverage = {"oi_usd": None if oi_usd is None else round(oi_usd), "held_usd": round(held),
                "share": None if not oi_usd else round(held / oi_usd, 4),
                **{k: (round(v) if isinstance(v, float) else v) for k, v in cov.items()},
                "read_from_ms": read_from, "read_to_ms": read_to}
    return {"v": VERSION, "coin": coin, "as_of_ms": int(now_ms), "mark": _px(mark), "grid": GRID, "coverage": coverage,
            "entries": [[_px(bin_low(k)), _px(bin_low(k + 1)), round(r[0]), round(r[1]), r[2]]
                        for k, r in sorted(entries.items())],
            "long_liq": [[_px(bin_low(k)), _px(bin_low(k + 1)), round(r[0]), r[1]] for k, r in sorted(longs.items())],
            "short_liq": [[_px(bin_low(k)), _px(bin_low(k + 1)), round(r[0]), r[1]] for k, r in sorted(shorts.items())]}


def state(doc: "dict | None", now_ms: int) -> "tuple[str, str | None]":
    """A DOCUMENT'S STATE FOR A CONSUMER NOW (or a summary line's): « read », « stale » or « not read », and why."""
    if not isinstance(doc, dict) or not isinstance(doc.get("as_of_ms"), int):
        return NOT_READ, "no document"
    age = now_ms - doc["as_of_ms"]
    if age < -AHEAD_MS:
        return NOT_READ, "dated ahead of this clock"
    cov = doc.get("coverage")
    share = cov.get("share") if isinstance(cov, dict) else doc.get("share")
    if not isinstance(share, (int, float)) or share < MIN_SHARE:
        return NOT_READ, "open interest unread" if share is None else f"covers {share:.0%} of the open interest"
    if age > NOT_READ_MS:
        return NOT_READ, f"current as of {age // 60_000} min ago"
    if age > READ_MS:
        return STALE, f"current as of {age // 60_000} min ago"
    return READ, None


def _buckets(rows, cols: int) -> dict:
    """Rows summed by cluster bucket: `{bucket: [low, high, usd, accounts]}`, `cols` the row's dollar columns."""
    out = {}
    for row in rows:
        b = bin_of(row[0] * (1 + GRID / 2)) // CLUSTER_BINS
        got = out.setdefault(b, [_px(bin_low(b * CLUSTER_BINS)), _px(bin_low((b + 1) * CLUSTER_BINS)), 0, 0])
        got[2] += sum(row[2:2 + cols])
        got[3] += row[2 + cols]
    return out


def _cluster(b, mark) -> dict:
    low, high, usd, accounts = b
    return {"low": low, "high": high, "usd": usd, "accounts": accounts,
            "distance_pct": round(((low + high) / 2 / mark - 1) * 100, 2)}


def summary_line(doc: dict) -> dict:
    """ONE LINE PER MARKET (`summary.json`): the nearest long liquidation cluster below the mark, the nearest short one
    above, the largest entry band (the OI wall) — each `{low, high, usd, accounts, distance_pct}`, None when no cluster
    reaches CLUSTER_SHARE of the market's open interest (of the dollars read when it is unread). A None is « none »
    only in a line read now (`nearest`)."""
    mark, cov = doc["mark"], doc["coverage"]
    floor = CLUSTER_SHARE * (cov["oi_usd"] if cov.get("oi_usd") else cov["held_usd"])
    below = [b for b in _buckets(doc["long_liq"], 1).values() if b[1] <= mark * (1 + GRID) and b[2] >= floor]
    above = [b for b in _buckets(doc["short_liq"], 1).values() if b[0] >= mark * (1 - GRID) and b[2] >= floor]
    bands = [b for b in _buckets(doc["entries"], 2).values() if b[2] >= floor]
    return {"coin": doc["coin"], "as_of_ms": doc["as_of_ms"], "mark": mark, "share": cov["share"],
            "accounts": cov["accounts"], "floor_usd": round(floor),
            "read_from_ms": cov["read_from_ms"], "read_to_ms": cov["read_to_ms"],
            "long_liq": _cluster(max(below, key=lambda b: b[0]), mark) if below else None,
            "short_liq": _cluster(min(above, key=lambda b: b[0]), mark) if above else None,
            "largest_entry": _cluster(max(bands, key=lambda b: b[2]), mark) if bands else None}


def nearest(line: "dict | None", kind: str, now_ms: int):
    """WHAT A CONSUMER SAYS FOR `kind` (« long_liq », « short_liq », « largest_entry »): the cluster; « none » only from
    a line read now; else that line's state, « stale » or « not read » — never « none » for data missing."""
    got, _why = state(line, now_ms)
    if got != READ:
        return got
    return line.get(kind) or "none"


def public(obj):
    """WHAT LEAVES THE COLLECTING MACHINE, CHECKED: the object itself, or ValueError when any string or key in it is
    an account's address. Every published file passes here before it is written."""
    stack = [obj]
    while stack:
        x = stack.pop()
        if isinstance(x, str):
            if ADDRESS.search(x):
                raise ValueError("an account's address in a public document")
        elif isinstance(x, dict):
            stack.extend(x.keys())
            stack.extend(x.values())
        elif isinstance(x, (list, tuple)):
            stack.extend(x)
    return obj
