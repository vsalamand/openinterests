"""THE OPEN INTEREST AND THE FUNDING OF EVERY MARKET, KEPT BEYOND THE CAPTURES' SEVEN DAYS — and served per candle at the
chart's unit (framing `openinterests-reviews/88-page-actif-decision/CADRAGE.md`, lot 5, validated by Vincent on
2026-12-08; data of `maquettes/v9b-volets.md` §2).

OPEN INTEREST, ONE ROW PER MARKET AND PER HOUR
-----------------------------------------------
Hyperliquid serves no open-interest history; the captures (`capture`, every 5 minutes) roll after seven days. Each
closed hour is folded, from the captures within it, into one row per market: the open interest in dollars (contracts ×
mark, whole dollars) at its first capture, its highest, its lowest and its last — `[open, high, low, close]`. The rows
are kept under `<root>/series/oi/<year>/<coin>.csv`, apart from the captures' files, and nothing prunes them. The fold
runs in the capture's own process, before its window rolls (`scripts/machine/momentum_capture.py`): every hour is
folded while its captures still exist. An hour without a capture has no row: a gap stays a gap.

FUNDING, THE HOURLY RATES PAID
------------------------------
`fundingHistory`, Hyperliquid's paid hourly rates (a capture's `funding` is the rate in force, not the one paid: on BTC
on 2026-12-07 at 05:00, 0.0000054213 captured at 04:58, 0.0000057563 paid). Kept per market and per hour under
`<root>/series/funding/<year>/<coin>.csv`, filled a few reads per capture run within the background's budget (`fill`):
the markets a page asked first, then every market's last 500 hours, then a day behind, then back to two years. A
candle's funding is the mean of the hourly rates paid within it — on 4h, D and W; the daily mean of W's days is the
mean of their hours.

SERVED PER CANDLE (`candles`)
-----------------------------
15m from the captures themselves (three a candle); 1h, 4h, D and W from the hours kept, and the hours not folded yet
from the captures. D opens at 00:00 UTC; W on Thursday 00:00 UTC, as Hyperliquid's own `1w` candles (checked
2026-12-08: 2026-11-26 and 2026-12-03, both Thursdays). With each series the instant of its first data, whatever range
was asked: before it there is nothing, never a zero."""
from __future__ import annotations

import gzip
import json
import os
import time
from datetime import datetime, timezone
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path

from openinterests.market import capture as cap
from openinterests.market.candles import _safe

H = 3_600_000
DAY = 24 * H
#: THE CHART'S UNITS AND THEIR LENGTH; W opens on Thursday 00:00 UTC, which the epoch's own day is (1970-01-01): every
#: unit is `t // step * step`
UNITS = {"15m": 900_000, "1h": H, "4h": 4 * H, "1d": DAY, "1w": 7 * DAY}
#: THE CHART'S NAMES FOR THEM (`D`, `W` on its buttons)
ALIASES = {"D": "1d", "W": "1w", "1D": "1d", "1W": "1w"}
#: FUNDING PER CANDLE ON THESE UNITS ONLY (v9b §3: on 15m and 1h, the hourly rate in force, read by the browser)
FUNDING_UNITS = ("4h", "1d", "1w")
#: THE MOST CANDLES ONE ANSWER HOLDS, and the default when no start is asked
MOST, DEFAULT = 1000, 300
DIR = Path("series")
OI_DIR, FUNDING_DIR = DIR / "oi", DIR / "funding"
FOLDED = OI_DIR / "folded.json"
FUNDING_STATE = FUNDING_DIR / "state.json"
WANTED = DIR / "wanted.json"
#: AT MOST THIS MANY CLOSED HOURS FOLDED IN ONE RUN (a first run catches up the captures' eight days in eight runs)
FOLD_HOURS = 24
#: FUNDING KEPT BACK TO THIS FAR (W: 104 weeks, v9b §2)
FUNDING_KEEP_MS = 728 * DAY
#: ONE `fundingHistory` ANSWER: at most 500 rows; its weight 20 and one per 20 rows (`orders.budget.PER_20`)
FUNDING_ROWS = 500
FUNDING_WEIGHT = 20 + FUNDING_ROWS // 20
#: READS A CAPTURE RUN MAY SPEND ON FUNDING (288 runs a day: 1 152 reads, each market's day forward plus its backfill)
FUNDING_CALLS = 4
#: A MARKET A PAGE ASKED IS KEPT TO THE HOUR THIS LONG AFTER
WANTED_MS = DAY
#: A PAYMENT IS READ THIS LONG AFTER ITS HOUR (Hyperliquid writes it within the first second)
PAID_AFTER_MS = 60_000


# -- files -------------------------------------------------------------------------------------------------------------

def _year(t_ms: int) -> int:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).year


def _file(root, kind: Path, coin: str, year: int) -> Path:
    return Path(root) / kind / str(year) / f"{_safe(coin)}.csv"


def _append(root, kind: Path, coin: str, rows: list) -> None:
    """Rows `[hour, *values]` appended to their years' files, one write per file."""
    by_year: dict = {}
    for r in rows:
        by_year.setdefault(_year(r[0]), []).append(r)
    for year, got in by_year.items():
        path = _file(root, kind, coin, year)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a") as f:
            f.write("".join(",".join(str(x) for x in r) + "\n" for r in got))


def _years(root, kind: Path, coin: str) -> list:
    base = Path(root) / kind
    if not base.is_dir():
        return []
    name = f"{_safe(coin)}.csv"
    return sorted(int(d.name) for d in base.iterdir() if d.name.isdigit() and (d / name).exists())


def _rows(root, kind: Path, coin: str, first_ms: int, last_ms: int) -> dict:
    """`{hour: [values]}` kept between two instants; a line not understood left out, a row written twice the last."""
    out: dict = {}
    for year in _years(root, kind, coin):
        if year < _year(first_ms) or year > _year(last_ms):
            continue
        with open(_file(root, kind, coin, year)) as f:
            for line in f:
                parts = line.rstrip("\n").split(",")
                try:
                    hour = int(parts[0])
                    values = [Decimal(x) for x in parts[1:]]
                except (ValueError, InvalidOperation, IndexError):
                    continue
                if first_ms <= hour <= last_ms and values:
                    out[hour] = values
    return out


def _first(root, kind: Path, coin: str) -> "int | None":
    """The first hour kept of `coin`, whatever the range asked."""
    for year in _years(root, kind, coin):
        got = _rows(root, kind, coin, int(datetime(year, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
                    int(datetime(year + 1, 1, 1, tzinfo=timezone.utc).timestamp() * 1000) - 1)
        if got:
            return min(got)
    return None


def _load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _save(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")))
    os.replace(tmp, path)


# -- the captures, read line by line -----------------------------------------------------------------------------------

def _lines(root, first_ms: int, last_ms: int):
    """`(t_ms, line)` of every capture read between two instants, in order — from the day files they span, decompressed
    as a stream, a line's instant read before the line (`capture._T_MS`)."""
    day = first_ms // DAY * DAY
    while day <= last_ms:
        path = Path(root) / f"{cap.PREFIX}{cap._day(day)}{cap.SUFFIX}"
        day += DAY
        if not path.exists():
            continue
        try:
            with gzip.open(path, "rt") as f:
                for line in f:
                    m = cap._T_MS.match(line)
                    t = int(m.group(1)) if m else None
                    if t is None:
                        try:
                            t = int(json.loads(line)["t_ms"])
                        except (ValueError, KeyError, TypeError):
                            continue
                    if first_ms <= t <= last_ms:
                        yield t, line
                    elif t > last_ms:
                        break
        except (OSError, EOFError):                     # a member being written: what was read stands
            continue


def _dollars(values) -> "int | None":
    """The open interest in whole dollars of one captured context (contracts × mark); None when not understood."""
    try:
        oi, mark = Decimal(values[cap.OI]), Decimal(values[cap.MARK])
    except (InvalidOperation, TypeError, IndexError):
        return None
    if not (oi.is_finite() and mark.is_finite()) or oi < 0 or mark <= 0:
        return None
    return int((oi * mark).to_integral_value(ROUND_HALF_EVEN))


def _coin_values(line: str, coin: str) -> "list | None":
    """ONE MARKET'S CONTEXT IN A CAPTURE'S LINE, without decoding the others (a capture holds every market: 40 kB)."""
    at = line.find('"ctx":')
    if at < 0:
        return None
    key = json.dumps(coin) + ":["
    i = line.find(key, at)
    if i < 0:
        return None
    j = line.find("]", i)
    try:
        return json.loads(line[i + len(key) - 1:j + 1])
    except ValueError:
        return None


def _ohlc(points) -> dict:
    """`{bucket: [o, h, l, c]}` of `(bucket, value)` in time order."""
    out: dict = {}
    for b, v in points:
        got = out.get(b)
        if got is None:
            out[b] = [v, v, v, v]
        else:
            got[1], got[2], got[3] = max(got[1], v), min(got[2], v), v
    return out


# -- open interest: the fold -------------------------------------------------------------------------------------------

def _oldest_capture_ms(root) -> "int | None":
    days = sorted(p.name[len(cap.PREFIX):-len(cap.SUFFIX)] for p in Path(root).glob(f"{cap.PREFIX}*{cap.SUFFIX}"))
    if not days:
        return None
    return int(datetime.strptime(days[0], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def fold(root, *, now_ms: int, most: int = FOLD_HOURS) -> int:
    """THE CLOSED HOURS NOT FOLDED YET, FOLDED: each market's `[open, high, low, close]` of its open interest in dollars
    over the captures within the hour, appended to its year's file — from the oldest capture kept at the first run, at
    most `most` hours a run, oldest first. Returns the hours folded. Run before the captures' window rolls."""
    root = Path(root)
    last_closed = now_ms // H * H - H
    done = _load(root / FOLDED, {}).get("hour")
    start = int(done) + H if done is not None else _oldest_capture_ms(root)
    if start is None or start > last_closed:
        return 0
    end = min(last_closed, start + (most - 1) * H)
    per: dict = {}                                      # coin -> [(hour, dollars)]
    for t, line in _lines(root, start, end + H - 1):
        try:
            ctx = json.loads(line).get("ctx") or {}
        except ValueError:
            continue
        hour = t // H * H
        for coin, values in ctx.items():
            v = _dollars(values)
            if v is not None:
                per.setdefault(coin, []).append((hour, v))
    for coin, points in per.items():
        rows = _ohlc(points)
        _append(root, OI_DIR, coin, [[h, *rows[h]] for h in sorted(rows)])
    _save(root / FOLDED, {"hour": end})
    return (end - start) // H + 1


# -- funding: the fill -------------------------------------------------------------------------------------------------

def want(root, coin: str, *, now_ms: int) -> None:
    """A PAGE ASKED `coin`'S SERIES: its funding is kept to the hour for a day (`fill`'s first markets)."""
    path = Path(root) / WANTED
    doc = {c: t for c, t in _load(path, {}).items() if isinstance(t, int) and now_ms - t < WANTED_MS}
    if now_ms - doc.get(coin, 0) < 10 * 60_000:
        return
    doc[coin] = now_ms
    _save(path, doc)


def _paid(post, coin: str, start_ms: int, end_ms: "int | None" = None) -> "list | None":
    """`[(hour, rate as served)]` of `fundingHistory` from `start_ms`; None when the answer is not understood."""
    body = {"type": "fundingHistory", "coin": coin, "startTime": int(start_ms)}
    if end_ms is not None:
        body["endTime"] = int(end_ms)
    try:
        answer = post(body)
    except Exception:                                   # noqa: BLE001 — unread: tried again at a later run
        return None
    if not isinstance(answer, list):
        return None
    out = {}
    for row in answer:
        try:
            if row.get("coin") not in (None, coin):
                return None
            t, rate = int(row["time"]), str(row["fundingRate"])
            if not Decimal(rate).is_finite():
                return None
        except (AttributeError, KeyError, TypeError, ValueError, InvalidOperation):
            return None
        out[t // H * H] = rate
    return sorted(out.items())


def fill(root, *, post, admit, now_ms: int, coins, calls: int = FUNDING_CALLS) -> int:
    """AT MOST `calls` `fundingHistory` READS, each admitted by the budget first (`admit(weight)`, never waited for), in
    this order: the markets a page asked (`want`) behind the last hour paid; every market with nothing kept (its last 500
    hours); a market a day behind; then back towards two years, a page's markets first. `coins` in the order they are
    taken (the capture's, the largest first). Returns the reads made."""
    root = Path(root)
    state = _load(root / FUNDING_STATE, {})
    wanted = {c for c, t in _load(root / WANTED, {}).items() if isinstance(t, int) and now_ms - t < WANTED_MS}
    paid_hour = (now_ms - PAID_AFTER_MS) // H * H
    coins = list(coins)
    order = [c for c in coins if c in wanted] + [c for c in coins if c not in wanted]

    def todo():
        for c in order:
            s = state.get(c)
            if c in wanted and (s is None or s["last"] < paid_hour):
                yield c, "forward"
        for c in order:
            if c not in state:
                yield c, "new"
        for c in order:
            s = state.get(c)
            if s is not None and s["last"] < paid_hour - DAY:
                yield c, "forward"
        for c in order:
            s = state.get(c)
            if s is not None and not s.get("done") and s["first"] > now_ms - FUNDING_KEEP_MS:
                yield c, "back"

    made, seen = 0, set()
    for coin, kind in todo():
        if made >= calls or (coin, kind) in seen:
            continue
        seen.add((coin, kind))
        s = state.get(coin)
        if kind == "back":
            start, end = s["first"] - FUNDING_ROWS * H, s["first"] - 1
        elif s is None:
            start, end = paid_hour - (FUNDING_ROWS - 1) * H, None
        else:
            start, end = s["last"] + H, None
        if not admit(FUNDING_WEIGHT):
            break
        made += 1
        rows = _paid(post, coin, start, end)
        if rows is None:
            continue
        if kind == "back":
            rows = [r for r in rows if r[0] < s["first"]]
            #: NOTHING BEFORE, OR THE MARKET'S FIRST HOUR INSIDE THE RANGE ASKED: its whole history is kept
            if not rows or rows[0][0] > start + H:
                s["done"] = True
            if rows:
                s["first"] = rows[0][0]
        elif s is not None:
            rows = [r for r in rows if r[0] > s["last"]]
            if rows:
                s["last"] = rows[-1][0]
        elif rows:
            state[coin] = s = {"first": rows[0][0], "last": rows[-1][0]}
            if rows[0][0] > start + H:
                s["done"] = True
        else:
            continue                                    # nothing paid yet: asked again at a later run
        if rows:
            _append(root, FUNDING_DIR, coin, [[h, r] for h, r in rows])
        _save(root / FUNDING_STATE, state)
    return made


# -- served per candle -------------------------------------------------------------------------------------------------

def unit_of(text: "str | None") -> "str | None":
    u = ALIASES.get(text or "", text)
    return u if u in UNITS else None


def _start(unit: str, start_ms: "int | None", now_ms: int) -> int:
    step = UNITS[unit]
    last = now_ms // step * step
    earliest = last - (MOST - 1) * step
    if start_ms is None:
        return last - (DEFAULT - 1) * step
    return max(int(start_ms) // step * step, earliest)


def _points(root, coin: str, first_ms: int, last_ms: int) -> list:
    """`[(t_ms, dollars)]` of `coin`'s open interest in the captures between two instants."""
    out = []
    for t, line in _lines(root, first_ms, last_ms):
        v = _coin_values(line, coin)
        d = _dollars(v) if v is not None else None
        if d is not None:
            out.append((t, d))
    return out


def _first_capture(root, coin: str, now_ms: int) -> "int | None":
    """The first capture kept that holds `coin` — read from the oldest day file, stopped at the first found."""
    oldest = _oldest_capture_ms(root)
    if oldest is None:
        return None
    for t, line in _lines(root, oldest, now_ms):
        v = _coin_values(line, coin)
        if v is not None and _dollars(v) is not None:
            return t
    return None


def _bucket(rows: dict, step: int) -> list:
    """Hourly `[o, h, l, c]` rows gathered into candles of `step`."""
    out: dict = {}
    for hour in sorted(rows):
        o, hi, lo, c = rows[hour]
        b = hour // step * step
        got = out.get(b)
        if got is None:
            out[b] = [o, hi, lo, c]
        else:
            got[1], got[2], got[3] = max(got[1], hi), min(got[2], lo), c
    return [[b, *out[b]] for b in sorted(out)]


def open_interest(root, coin: str, unit: str, *, start_ms: "int | None" = None, now_ms: int) -> dict:
    """`{"oi": [[t, o, h, l, c], …], "oi_from": first instant}` of `coin` at `unit` from `start_ms` (the first candle the
    chart loaded) to now — the open interest in dollars. `oi_from`: the first data of the market, whatever the range
    (None: nothing at all)."""
    root, unit = Path(root), ALIASES.get(unit, unit)
    step = UNITS[unit]
    start = _start(unit, start_ms, now_ms)
    if unit == "15m":
        rows = _ohlc((t // step * step, v) for t, v in _points(root, coin, start, now_ms))
        return {"oi": [[b, *rows[b]] for b in sorted(rows)], "oi_from": _first_capture(root, coin, now_ms)}
    done = _load(root / FOLDED, {}).get("hour")
    hours = {h: [int(x) for x in v] for h, v in _rows(root, OI_DIR, coin, start, int(done)).items()} \
        if done is not None else {}
    after = int(done) + H if done is not None else start
    hours.update(_ohlc((t // H * H, v) for t, v in _points(root, coin, max(after, start), now_ms)))
    first = _first(root, OI_DIR, coin)
    return {"oi": _bucket(hours, step), "oi_from": first if first is not None else _first_capture(root, coin, now_ms)}


def funding(root, coin: str, unit: str, *, start_ms: "int | None" = None, now_ms: int) -> dict:
    """`{"funding": [[t, mean], …], "funding_from", "funding_to"}` of `coin` at 4h, D or W: each candle the mean of the
    hourly rates paid within it, as Hyperliquid serves them (per hour, as a fraction). `funding_from`, `funding_to`: the
    first and the last hour kept (None: nothing kept yet). {} on another unit."""
    unit = ALIASES.get(unit, unit)
    if unit not in FUNDING_UNITS:
        return {}
    root = Path(root)
    step = UNITS[unit]
    start = _start(unit, start_ms, now_ms)
    rows = _rows(root, FUNDING_DIR, coin, start, now_ms)
    sums: dict = {}
    for hour in sorted(rows):
        b = hour // step * step
        got = sums.setdefault(b, [Decimal(0), 0])
        got[0] += rows[hour][0]
        got[1] += 1
    s = _load(root / FUNDING_STATE, {}).get(coin)
    return {"funding": [[b, float(t / n)] for b, (t, n) in sorted(sums.items())],
            "funding_from": s["first"] if s else None, "funding_to": s["last"] if s else None}


def candles(root, coin: str, unit: str, *, start_ms: "int | None" = None, now_ms: "int | None" = None) -> dict:
    """THE PANES' SERIES OF `coin` AT `unit` (`open_interest`, `funding`), and the unit."""
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    out = {"unit": unit, **open_interest(root, coin, unit, start_ms=start_ms, now_ms=now_ms)}
    out.update(funding(root, coin, unit, start_ms=start_ms, now_ms=now_ms))
    return out
