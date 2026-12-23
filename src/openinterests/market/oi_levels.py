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
     "short_liq": [[low, high, usd, accounts], ...],                   shorts liquidated at these prices
     "rows": {"entries" | "long_liq" | "short_liq": [[low, high, long_usd, short_usd, accounts, top_usd, price], ...]},
                                                                       the same by 0.5 % row, within ROWS_RANGE
     "sides":     [[from_usd, long_usd, short_usd, long_accounts, short_accounts, top_long_usd, top_short_usd], ...]}
                                                                       who holds each side, by account size (`sides`)

A ROW (framing 104, the rule Vincent validated with framing 106's mock-ups): five bins of the fixed grid, never anchored
on the mark; `top_usd` its largest account's dollars, `price` its dollar-weighted price. THE LEVELS (`levels`): on each
side of the mark the row holding the most, an OI wall from 1 % to 15 % away, a liquidation level from 1 % to 10 %, at
least FLOOR of the market's open interest; one shown stays while the price comes within 1 % of it, until a 4h candle
closes beyond its row.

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
from decimal import Decimal

from openinterests.market.figures import as_shown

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
#: THE ACCOUNT SIZES A MARKET'S SIDES ARE SPLIT BY (`sides`), each from this many dollars up to the next
SIZES = (10_000, 100_000, 1_000_000, 10_000_000)
#: THE GROUPS SHOWN (`groups`): who has closed a profit, who is large, who is small; a market maker in none
GROUPS = ("top", "whales", "retail")
#: THE PULL'S FILE OF ONE LINE PER MARKET, under the momentum folder
SUMMARY = "oi-levels/summary.json"
#: A GROUP'S SIDE IS SAID from this many accounts, none above half of its dollars; top traders and whales only once this
#: share of the large accounts' dollars has its profit and volume read (`known`)
HELD_ACCOUNTS, HELD_KNOWN = 10, 0.8
#: THE LEVELS (framing 104): nearer than NEAR, a row holds where the market trades now; the walls' and the liquidations'
#: reach; the least a level holds of the market's open interest; the rows published within ROWS_RANGE of the mark
NEAR, WALL_SPAN, LIQ_SPAN, FLOOR, ROWS_RANGE = 0.01, 0.15, 0.10, 0.005, 0.2
#: THE PAGE'S READING, « NOT AVAILABLE » PAST THIS AGE (framing 104: dimmed past READ_MS, gone past six hours)
PAGE_MS = 6 * 3_600_000
#: A 4h CANDLE, on Hyperliquid's own grid (the epoch's)
CANDLE_MS = 4 * 3_600_000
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
    fam = {"entries": {}, "long_liq": {}, "short_liq": {}}
    near, far = mark * (1 - ROWS_RANGE), mark * (1 + ROWS_RANGE)

    def row05(kind, px, long, usd):
        if near <= px <= far:
            r = fam[kind].setdefault(bin_of(px) // CLUSTER_BINS, [0.0, 0.0, 0, 0.0, 0.0])
            r[0 if long else 1] += usd
            r[2] += 1
            r[3] = max(r[3], usd)
            r[4] += usd * px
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
        row05("entries", entry, szi > 0, usd)
        if liq is not None and liq > 0:
            row05("long_liq" if szi > 0 else "short_liq", liq, szi > 0, usd)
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
            "short_liq": [[_px(bin_low(k)), _px(bin_low(k + 1)), round(r[0]), r[1]] for k, r in sorted(shorts.items())],
            "rows": {kind: [[_px(bin_low(b * CLUSTER_BINS)), _px(bin_low((b + 1) * CLUSTER_BINS)), round(r[0]), round(r[1]),
                             r[2], round(r[3]), _px(r[4] / (r[0] + r[1]))]
                            for b, r in sorted(got.items()) if round(r[0]) + round(r[1]) > 0] for kind, got in fam.items()}}


def sides(positions, *, mark: float) -> list:
    """WHO HOLDS EACH SIDE OF THE MARKET, BY ACCOUNT SIZE (epic positioning, S1): from `(szi, size)`, one per account,
    `size` the dollars of every position it holds on every market (never its equity: a spot balance is not read); one
    row per `SIZES`, always all of them, dollars at the mark; the largest account's own dollars on each side, so one
    account closing is never read as a crowd turning. The market's longs equal its shorts by nature: only the split
    says something, and the largest accounts include market makers and hedges held elsewhere."""
    out = [[floor, 0.0, 0.0, 0, 0, 0.0, 0.0] for floor in SIZES]
    for szi, size in positions:
        row = out[max(0, sum(size >= floor for floor in SIZES) - 1)]
        usd, k = abs(szi) * mark, 0 if szi > 0 else 1
        row[1 + k] += usd
        row[3 + k] += 1
        row[5 + k] = max(row[5 + k], usd)
    return [[round(x) for x in row] for row in out]


def groups(positions, *, mark: float) -> dict:
    """WHO HOLDS EACH SIDE, BY WHAT THE ACCOUNT IS (`GROUPS`, told by the collector: `positions.Store.kinds`): from
    `(szi, kinds)`, one per account, a top trader of a million dollars in two groups. Each `[long_usd, short_usd,
    long_accounts, short_accounts, the largest long, the largest short]`, dollars at the mark."""
    out = {g: [0.0, 0.0, 0, 0, 0.0, 0.0] for g in GROUPS}
    for szi, kinds in positions:
        usd, k = abs(szi) * mark, 0 if szi > 0 else 1
        for g in kinds:
            row = out[g]
            row[k] += usd
            row[2 + k] += 1
            row[4 + k] = max(row[4 + k], usd)
    return {g: [round(x) for x in row] for g, row in out.items()}


def held(doc: "dict | None") -> "dict | None":
    """THE SIDE EACH GROUP HOLDS, the one definition every page reads: `{group: {long, pct, long_usd, short_usd, long_n,
    short_n}}`, `long` the share of its dollars held long, `pct` as shown
    (`figures.as_shown`); a group None (« N/A ») under HELD_ACCOUNTS, with one account
    above half of it, or its large accounts not read enough. None for a document without groups. Its age is the document's."""
    got = (doc or {}).get("groups")
    if not isinstance(got, dict):
        return None
    out = {}
    for g in GROUPS:
        long, short, n, m, big, small = got[g]
        total = long + short
        said = n + m >= HELD_ACCOUNTS and max(big, small) <= total / 2 and (g == "retail" or got["known"] >= HELD_KNOWN)
        out[g] = {"long": round(long / total, 4), "pct": int(as_shown("top_long", Decimal(str(round(long / total, 4))) * 100)),
                  "long_usd": long, "short_usd": short, "long_n": n, "short_n": m} \
            if said and total else None
    return out


#: THE FOUR LEVELS: the family each reads, its side of the mark, its reach
LEVELS = {"wall_above": ("entries", 1, WALL_SPAN), "wall_below": ("entries", -1, WALL_SPAN),
          "liq_above": ("short_liq", 1, LIQ_SPAN), "liq_below": ("long_liq", -1, LIQ_SPAN)}


def _level(row) -> dict:
    low, high, long, short, accounts, top, price = row
    usd = long + short
    return {"price": price, "low": low, "high": high, "usd": usd, "accounts": accounts,
            "longs": round(long / usd, 3), "top": round(min(1.0, top / usd), 3)}


def levels(doc: dict, before: "dict | None" = None) -> "dict | None":
    """THE MARKET'S FOUR LEVELS (`LEVELS`; framing 104), each `{price, low, high, usd, accounts, longs, top}` or None;
    None altogether for a document without its rows or its open interest. `before`: the document published before this
    one, with its own levels — a level it showed stays while the mark is within NEAR of it, its dollars read again,
    until a 4h candle has closed beyond its row (the mark at the first document past the close) or its row holds less
    than FLOOR."""
    rows, oi, mark = doc.get("rows"), (doc.get("coverage") or {}).get("oi_usd"), doc.get("mark")
    if not isinstance(rows, dict) or not oi or not mark:
        return None
    was = (before or {}).get("levels") or {}
    #: THE CANDLE JUDGED ON THE MARK'S OWN CLOCK (`mark_ms`), never on the reads' (`as_of_ms`, which goes back when they
    #: are late: independent review of lot 7)
    closed = before is not None and _mark_ms(before) // CANDLE_MS < _mark_ms(doc) // CANDLE_MS
    out, kept, fam = {}, set(), {}
    for name, (kind, side, _span) in LEVELS.items():
        got = fam[name] = [r for r in rows.get(kind) or () if r[2] + r[3] >= FLOOR * oi]
        old = was.get(name)
        if isinstance(old, dict):
            beyond = mark > old["high"] if side > 0 else mark < old["low"]
            same = [r for r in got if abs(r[0] / old["low"] - 1) < GRID / 2]
            #: AT THE PRICE, OR CROSSED: kept until the candle closes beyond
            if same and not (closed and beyond) and (same[0][6] / mark - 1) * side < NEAR:
                out[name] = _level(same[0])
                kept.add((kind, same[0][0]))
    for name, (kind, side, span) in LEVELS.items():
        if name not in out:
            #: A WALL KEPT ONCE CROSSED IS NEVER ALSO THE OTHER SIDE'S (the same review: twice in the ladder)
            ahead = [r for r in fam[name] if NEAR <= (r[6] / mark - 1) * side <= span and (kind, r[0]) not in kept]
            out[name] = _level(max(ahead, key=lambda r: r[2] + r[3])) if ahead else None
    return out


def _mark_ms(doc: dict) -> int:
    return int(doc.get("mark_ms") or doc.get("as_of_ms") or 0)


def collected(doc: "dict | None") -> bool:
    """WHETHER THE MARKET'S LEVELS ARE COLLECTED: its rows published, over MIN_SHARE of its open interest read. One that
    is not has neither OI profile nor Liquidations nor Positioning on its page (framing 104)."""
    share = (doc.get("coverage") or {}).get("share") if isinstance(doc, dict) else None
    return isinstance(share, (int, float)) and share >= MIN_SHARE and isinstance(doc.get("rows"), dict)


def page(doc: "dict | None", now_ms: int) -> dict:
    """WHAT AN ASSET'S PAGE READS (`/api/asset/levels`): `{"state": "none"}` for a market not collected, « na » past
    PAGE_MS or dated ahead of this clock, else « read » or « stale » with its age in minutes, the rows the chart draws
    (`heat` by entry price, `liq` by liquidation price, `[low, high, long_usd, short_usd]`, within the rule's window),
    the four levels, and the side each group holds (`held`)."""
    if not collected(doc):
        return {"state": "none"}
    age = now_ms - doc["as_of_ms"]
    if not -AHEAD_MS <= age <= PAGE_MS:
        return {"state": "na"}
    mark, cov = doc["mark"], doc["coverage"]

    def window(kinds, span):
        out = {}
        for kind in kinds:
            for r in doc["rows"].get(kind) or ():
                if NEAR <= abs((r[0] + r[1]) / 2 / mark - 1) <= span:
                    x = out.setdefault(r[0], [r[0], r[1], 0, 0])
                    x[2] += r[2]
                    x[3] += r[3]
        return [out[k] for k in sorted(out)]
    said = doc.get("levels") or levels(doc) or dict.fromkeys(LEVELS)
    return {"state": READ if age <= READ_MS else STALE, "age_min": max(0, age // 60_000), "oi_usd": cov["oi_usd"],
            "accounts": cov["accounts"], "share": min(1.0, cov["share"]), "heat": window(("entries",), WALL_SPAN),
            "liq": window(("long_liq", "short_liq"), LIQ_SPAN), **said, "held": held(doc)}


def load(root, coin: str) -> "dict | None":
    """THE MARKET'S DOCUMENT AS THE PULL KEEPS IT (`<root>/oi-levels/<coin>.json`), None when absent or not understood."""
    import json
    from pathlib import Path
    try:
        doc = json.loads((Path(root) / "oi-levels" / f"{safe(coin)}.json").read_bytes())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and doc.get("coin") == coin and isinstance(doc.get("as_of_ms"), int) else None


def lines(root) -> dict:
    """EVERY MARKET'S LINE AS THE PULL KEEPS IT (`summary.json`), `{coin: line}`; {} when absent; a line without a side held or
    not understood left out, alone: every page's render reads it."""
    import json
    from pathlib import Path
    def ok(x) -> bool:
        num = lambda v, top: type(v) in (int, float) and 0 <= v <= top                                    # noqa: E731
        return (isinstance(x, dict) and isinstance(x.get("coin"), str) and type(x.get("as_of_ms")) is int and num(x.get("share"), 1e300)
                and isinstance(x.get("held"), dict)
                and all(g is None or isinstance(g, dict) and num(g.get("long"), 1) for g in x["held"].values()))
    try:
        return {x["coin"]: x for x in json.loads((Path(root) / SUMMARY).read_bytes())["markets"] if ok(x)}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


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


def between(doc: dict, kind: str, low: float, high: float) -> dict:
    """WHAT IS LIQUIDATED BETWEEN TWO PRICES (the pre-order review's I4), `kind` « long_liq » or « short_liq »: `{usd,
    share, top}`, the dollars of the 0.1 % bins whose middle lies between `low` and `high`, their share of the market's
    open interest, and the 0.5 % row holding the most of them, `{usd, price}` (None when nothing is). A row is said as
    the asset's page says it, its published dollars at its published price, even when a bound cuts it; its bins' own
    beyond ROWS_RANGE, where no row is published."""
    bins = [r for r in doc.get(kind) or () if low <= math.sqrt(r[0] * r[1]) <= high]
    usd, held = sum(r[2] for r in bins), {}
    for r in bins:
        got = held.setdefault(bin_of(r[0] * (1 + GRID / 2)) // CLUSTER_BINS, [0, 0.0])
        got[0] += r[2]
        got[1] += r[2] * math.sqrt(r[0] * r[1])
    oi, top = (doc.get("coverage") or {}).get("oi_usd"), None
    if usd:
        b, (most, weighted) = max(held.items(), key=lambda kv: kv[1][0])
        said = next((r for r in (doc.get("rows") or {}).get(kind) or ()
                     if bin_of(r[0] * (1 + GRID / 2)) // CLUSTER_BINS == b), None)
        top = {"usd": most, "price": _px(weighted / most)} if said is None else {"usd": said[2] + said[3], "price": said[6]}
    return {"usd": usd, "share": usd / oi if oi else None, "top": top}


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
