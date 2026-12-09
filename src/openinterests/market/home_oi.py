"""THE HOME'S OPEN INTEREST: TOTAL, CRYPTO, TRADFI AND BTC, PER HOUR, IN DOLLARS (framing
`openinterests-reviews/90-home-watchlist/CADRAGE.md` §4 point 3 and §5 lot 3, validated by Vincent on 2026-12-09; levels
in dollars, his comment of 2026-12-09: « je veux les juste en dollars, en billion »).

SUMMED PER HOUR FROM THE FOLD, NEVER REWRITTEN
----------------------------------------------
Each hour the fold has closed (`kept_series.fold`, every market's hourly open interest in dollars since 2026-12-01)
becomes one row under `<root>/series/home/<year>.csv`: `hour,Total,Crypto,TradFi,BTC`, each the sum of the markets'
closes, the closes the asset page serves. A first run sums every hour the fold has kept; then each run the hours folded
since. A row is never written again; an hour the fold has no row for has none here: a gap stays a gap.

Families (`capture.category_of`, the categories of the capture that sums them): Total every market; Crypto; TradFi
every other family Hyperliquid names (stocks, indices, commodities, FX, pre-IPO, rates); BTC the market `BTC`. A market
without a family counts in Total only.

THE HOUR STILL OPEN: the fold's open hour (`series/oi/open.json`), its closes so far summed at each capture into
`<root>/series/home/now.json`.

SERVED (`window`): a period's points, read from these files only, the open hour always last."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from openinterests.market import capture as cap
from openinterests.market import kept_series as ks

H = 3_600_000
DAY = 24 * H
DIR = Path("series") / "home"
STATE, NOW = DIR / "state.json", DIR / "now.json"
FAMILIES = ("Total", "Crypto", "TradFi", "BTC")
#: THE HOME'S PERIODS AND THE STEP OF THEIR POINTS (after the period's first hour, each step's last value)
WINDOWS = {"24H": (DAY, H), "7D": (7 * DAY, H), "30D": (30 * DAY, H), "90D": (90 * DAY, 4 * H),
           "180D": (180 * DAY, 4 * H), "1Y": (365 * DAY, DAY), "All": (None, None)}
#: AT MOST THIS MANY HOURS SUMMED IN ONE RUN (a first run sums the fold's history a week at a time)
KEEP_HOURS = 24 * 7
#: A MARKET'S LAST ROWS READ FROM ITS FILE'S END, this many bytes first (rows are appended in time order)
_TAIL = 1 << 14


def families(coin: str, categories: dict) -> tuple:
    """The families a market counts in, Total always."""
    kind = cap.category_of(coin, categories)
    out = ["Total"]
    if kind == "Crypto":
        out.append("Crypto")
    elif kind is not None:
        out.append("TradFi")
    if coin == "BTC":
        out.append("BTC")
    return tuple(out)


def _file(root, year: int) -> Path:
    return Path(root) / DIR / f"{year}.csv"


def _year(t_ms: int) -> int:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).year


def _closes(path: Path, first_ms: int, last_ms: int) -> dict:
    """`{hour: close}` of a market's fold file between two hours, read from its end back to `first_ms`. A line without
    its end (being written) is never read; a line not understood is left out."""
    try:
        f = open(path, "rb")
    except OSError:
        return {}
    with f:
        size = f.seek(0, os.SEEK_END)
        back = _TAIL
        while True:
            at = max(0, size - back)
            f.seek(at)
            lines = f.read(size - at).split(b"\n")[:-1]
            if at:
                lines = lines[1:]                       # cut by the seek
            out, earliest = {}, None
            for line in lines:
                parts = line.split(b",")
                try:
                    t, close = int(parts[0]), int(parts[4])
                except (ValueError, IndexError):
                    continue
                earliest = t if earliest is None else min(earliest, t)
                if first_ms <= t <= last_ms:
                    out[t] = close
            if not at or (earliest is not None and earliest <= first_ms):
                return out
            back *= 4


def _markets(root, year: int) -> list:
    base = Path(root) / ks.OI_DIR / str(year)
    return sorted(base.glob("*.csv")) if base.is_dir() else []


def _first_folded(root) -> "int | None":
    base = Path(root) / ks.OI_DIR
    for year in sorted(int(d.name) for d in base.iterdir() if d.name.isdigit()) if base.is_dir() else []:
        firsts = [t for p in _markets(root, year) for t in [ks._first_line(p)] if t is not None]
        if firsts:
            return min(firsts)
    return None


def _market(stem: str, categories: dict) -> str:
    """A fold file's market (`candles._safe` wrote a DEX's `:` as `_`): a name the categories know as is, else a name
    with `_` read as `<dex>:<market>`."""
    if stem in categories or "_" not in stem:
        return stem
    dex, rest = stem.split("_", 1)
    return f"{dex}:{rest}"


def keep(root, *, categories: dict, most: int = KEEP_HOURS) -> int:
    """THE HOURS THE FOLD HAS CLOSED AND NOT SUMMED YET, ONE ROW EACH, oldest first, at most `most` a run. Returns the
    hours summed."""
    root = Path(root)
    folded = ks._load(root / ks.FOLDED, {}).get("hour")
    if folded is None:
        return 0
    done = ks._load(root / STATE, {}).get("hour")
    start = int(done) + H if done is not None else _first_folded(root)
    if start is None or start > int(folded):
        return 0
    end = min(int(folded), start + (most - 1) * H)
    sums: dict = {}
    for year in range(_year(start), _year(end) + 1):
        for path in _markets(root, year):
            fams = families(_market(path.stem, categories), categories)
            for hour, close in _closes(path, start, end).items():
                row = sums.setdefault(hour, dict.fromkeys(FAMILIES, 0))
                for fam in fams:
                    row[fam] += close
    by_year: dict = {}
    for hour in sorted(sums):
        by_year.setdefault(_year(hour), []).append(",".join(str(x) for x in (hour, *(sums[hour][f] for f in FAMILIES))))
    for year, lines in by_year.items():
        path = _file(root, year)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a") as f:
            f.write("".join(x + "\n" for x in lines))
    ks._save(root / STATE, {"hour": end})
    return (end - start) // H + 1


def now(root, *, t_ms: int, categories: dict) -> dict:
    """The hour still open, its closes so far summed per family (`series/home/now.json`)."""
    open_ = ks._load(Path(root) / ks.OPEN, {})
    row = dict.fromkeys(FAMILIES, 0)
    for coin, ohlc in (open_.get("oi") or {}).items():
        for fam in families(coin, categories):
            row[fam] += int(ohlc[3])
    doc = {"t_ms": int(t_ms), **row}
    ks._save(Path(root) / NOW, doc)
    return doc


def run(root, *, capture: dict) -> int:
    """At each capture, after the fold: the hours closed summed, the open hour's sums written. Returns the hours
    summed."""
    cats = capture.get("categories") or {}
    #: CATEGORIES UNREAD ({}, `capture.categories`): nothing summed, nothing written — the hours' families would stay
    #: wrong forever, the open hour's would say TradFi 0; the last sums written stay served (UNKNOWN is never FLAT)
    if not cats:
        return 0
    kept = keep(root, categories=cats)
    now(root, t_ms=capture["t_ms"], categories=cats)
    return kept


# -- served: a period's points -----------------------------------------------------------------------------------------

def _rows(root) -> list:
    base = Path(root) / DIR
    out: list = []
    if not base.is_dir():
        return out
    for path in sorted(p for p in base.glob("*.csv") if p.stem.isdigit()):
        with open(path) as f:
            for line in f:
                if not line.endswith("\n"):
                    continue
                try:
                    t, *values = (int(x) for x in line.split(","))
                except ValueError:
                    continue
                if len(values) == len(FAMILIES) and (not out or t > out[-1][0]):
                    out.append((t, values))
    return out


def window(root, w: "str | None") -> dict:
    """`{"w", "step", "first", "t": [...], "usd": {family: [...]}}` of a period (`WINDOWS`; the default All): from the
    period's start, its first hour then each step's last value, the open hour's sums last. `first`: the first hour
    kept, whatever the period (a period longer than the history starts there). {} with nothing kept."""
    w = w if w in WINDOWS else "All"
    root = Path(root)
    rows = _rows(root)
    live = ks._load(root / NOW, None)
    if isinstance(live, dict) and all(f in live for f in FAMILIES) and (not rows or live.get("t_ms", 0) > rows[-1][0]):
        rows.append((int(live["t_ms"]), [int(live[f]) for f in FAMILIES]))
    if not rows:
        return {}
    span, step = WINDOWS[w]
    end = rows[-1][0]
    start = end - span if span else rows[0][0]
    if step is None:
        whole = end - rows[0][0]
        step = H if whole <= 30 * DAY else 4 * H if whole <= 180 * DAY else DAY
    picked, last_bucket = [], None
    for i, (t, _values) in enumerate(rows):
        if t < start:
            continue
        if not picked:
            picked.append(i)
            continue
        b = t // step
        if len(picked) > 1 and b == last_bucket:
            picked[-1] = i
        else:
            picked.append(i)
            last_bucket = b
    return {"w": w, "step": step, "first": rows[0][0], "t": [rows[i][0] for i in picked],
            "usd": {f: [rows[i][1][k] for i in picked] for k, f in enumerate(FAMILIES)}}
