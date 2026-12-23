"""THE OPEN INTEREST AND THE FUNDING OF EVERY MARKET, KEPT BEYOND THE CAPTURES' SEVEN DAYS — and served per candle at the
chart's unit (framing `openinterests-reviews/88-page-actif-decision/CADRAGE.md`, lot 5, validated by Vincent on
2026-12-08; data of `maquettes/v9b-volets.md` §2).

OPEN INTEREST, FOLDED AT EACH CAPTURE
-------------------------------------
Hyperliquid serves no open-interest history; the captures (`capture`, every 5 minutes) roll after seven days. The
capture's own process folds them (`fold`, `scripts/machine/momentum_capture.py`), before its window rolls:
- each CLOSED HOUR, from the captures within it, into one row per market — the open interest in dollars (contracts ×
  mark, whole dollars) at its first capture, its highest, its lowest and its last, `[open, high, low, close]` — under
  `<root>/series/oi/<year>/<coin>.csv`, which nothing prunes; and its four quarters under
  `<root>/series/oi15/<day>/<coin>.csv`, kept as long as the captures (15m reads seven days, as the captures did);
- THE HOUR STILL OPEN, its partial row and its quarters for every market, written again at each capture
  (`series/oi/open.json`).
A request reads these files only, never a capture. An hour without a capture has no row: a gap stays a gap.

FUNDING, THE HOURLY RATES PAID
------------------------------
`fundingHistory`, Hyperliquid's paid hourly rates (a capture's `funding` is the rate in force, not the one paid: on BTC
on 2026-12-07 at 05:00, 0.0000054213 captured at 04:58, 0.0000057563 paid). Kept per market and per hour under
`<root>/series/funding/<year>/<coin>.csv`, read after each capture within the background's budget — waiting for its
room, never past the next capture's start (`fill`, `spender`): the markets a page or spotting asked, to the hour, the
furthest behind first; every market's last 500 hours; a market more than seven days behind; then back towards two years. A candle's funding is the mean of the
hourly rates paid within it — on 4h, D and W; the daily mean of W's days is the mean of their hours.

SERVED PER CANDLE (`candles`)
-----------------------------
D opens at 00:00 UTC; W on Thursday 00:00 UTC, as Hyperliquid's own `1w` candles (checked 2026-12-08: 2026-11-26 and
2026-12-03, both Thursdays). With each series the instant of its first data, whatever range was asked: before it there
is nothing, never a zero."""
from __future__ import annotations

import json
import os
import shutil
import time
import zlib
from datetime import datetime, timezone
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path

from openinterests.market import capture as cap
from openinterests.market.candles import Deferred, _safe

H = 3_600_000
DAY = 24 * H
Q = 900_000
#: THE CHART'S UNITS AND THEIR LENGTH; W opens on Thursday 00:00 UTC, which the epoch's own day is (1970-01-01): every
#: unit is `t // step * step`
UNITS = {"15m": Q, "1h": H, "4h": 4 * H, "1d": DAY, "1w": 7 * DAY}
#: THE CHART'S NAMES FOR THEM (`D`, `W` on its buttons)
ALIASES = {"D": "1d", "W": "1w", "1D": "1d", "1W": "1w"}
#: FUNDING PER CANDLE ON THESE UNITS ONLY (v9b §3: on 15m and 1h, the hourly rate in force, read by the browser)
FUNDING_UNITS = ("4h", "1d", "1w")
#: THE MOST CANDLES ONE ANSWER HOLDS, and the default when no start is asked
MOST, DEFAULT = 1000, 300
DIR = Path("series")
OI_DIR, OI15_DIR, FUNDING_DIR = DIR / "oi", DIR / "oi15", DIR / "funding"
FOLDED, OPEN = OI_DIR / "folded.json", OI_DIR / "open.json"
FUNDING_STATE = FUNDING_DIR / "state.json"
WANTED = DIR / "wanted.json"
#: THE RATE IN FORCE AT THE LAST CAPTURES BEFORE EACH HOUR (epic-spotting-notifications, AD-6): the newest hour's paid
#: rate is rarely kept when spotting runs, so its rate in force stands in for it; for the markets a page or spotting
#: wants only, the captures of the last 10 minutes before the hour, 48 hours kept
IN_FORCE_DIR = DIR / "funding-in-force"
IN_FORCE_BEFORE_MS, IN_FORCE_KEPT_MS = 10 * 60_000, 48 * 3_600_000
#: AT MOST THIS MANY CLOSED HOURS FOLDED IN ONE RUN (a first run catches up the captures' eight days in eight runs)
FOLD_HOURS = 24
#: THE QUARTERS KEPT AS LONG AS THE CAPTURES (today and the seven days before, `capture.RETENTION_DAYS`)
OI15_DAYS = cap.RETENTION_DAYS
#: FUNDING KEPT BACK TO THIS FAR (W: 104 weeks, v9b §2)
FUNDING_KEEP_MS = 728 * DAY
#: ONE `fundingHistory` ANSWER: at most 500 rows; its weight 20 and one per 20 rows (`orders.budget.PER_20`)
FUNDING_ROWS = 500
FUNDING_WEIGHT = 20 + FUNDING_ROWS // 20
#: THE MOST FUNDING READS AFTER ONE CAPTURE: 4 × 45 every 5 minutes, 36 a minute — about the room the others leave in
#: the background's one ceiling (Testnet's ledger of 2026-12-07: 173 a minute of 200 spent on average, the Markets pass
#: 116 of it), so that the hourly pass, which waits for the same room, is slowed by little. LOWERED TO 2 (18 a minute,
#: 576 reads a day, the 104 weeks of every market in about 22 days): the Markets pass ran 54 of its 59 minutes on
#: 2026-12-08, it must not end incomplete for a history that can fill a week later
#: AS A WEIGHT: a page's or spotting's market an hour behind costs 21, not 45, so four of them fit where two did
FUNDING_CALLS = 2
#: A MARKET NOT ASKED BY A PAGE IS READ FORWARD ONCE THIS FAR BEHIND (its 500 hours a read): the reads go back first
FORWARD_LATE_MS = 7 * DAY
#: A MARKET A PAGE ASKED IS KEPT TO THE HOUR THIS LONG AFTER
WANTED_MS = DAY
#: A PAYMENT IS READ THIS LONG AFTER ITS HOUR (Hyperliquid writes it within the first second)
PAID_AFTER_MS = 60_000
#: THE CAPTURE'S TIMER (`deploy/openinterests-momentum-capture.timer`: every 5 minutes from :02) and the margin the
#: funding's reads leave before the next capture starts: 45 s, more than one read's network timeout (`post_json`, 20 s
#: an operation) so that a read admitted at the deadline ends before the next window
TIMER_EVERY_S, TIMER_OFFSET_S, TIMER_MARGIN_S = 300, 120, 45
_CHUNK = 1 << 16


# -- files -------------------------------------------------------------------------------------------------------------

def _year(t_ms: int) -> int:
    return datetime.fromtimestamp(t_ms / 1000, timezone.utc).year


def _file(root, kind: Path, coin: str, year: int) -> Path:
    return Path(root) / kind / str(year) / f"{_safe(coin)}.csv"


def _file15(root, coin: str, day_ms: int) -> Path:
    return Path(root) / OI15_DIR / cap._day(day_ms) / f"{_safe(coin)}.csv"


def _write(path: Path, rows: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write("".join(",".join(str(x) for x in r) + "\n" for r in rows))


def _append(root, kind: Path, coin: str, rows: list) -> None:
    """Rows `[hour, *values]` appended to their years' files, one write per file."""
    by_year: dict = {}
    for r in rows:
        by_year.setdefault(_year(r[0]), []).append(r)
    for year, got in by_year.items():
        _write(_file(root, kind, coin, year), got)


def _years(root, kind: Path, coin: str) -> list:
    base = Path(root) / kind
    if not base.is_dir():
        return []
    name = f"{_safe(coin)}.csv"
    return sorted(int(d.name) for d in base.iterdir() if d.name.isdigit() and (d / name).exists())


def _read(path: Path, first_ms: int, last_ms: int, out: dict, number=Decimal) -> None:
    """`out[t] = [values]` (each read by `number`: whole dollars `int`, rates `Decimal`) for each row of `path` between
    two instants. A LINE WITHOUT ITS END IS ONE BEING WRITTEN: never read; a line not understood left out; a row written
    twice the last."""
    try:
        f = open(path)
    except OSError:
        return
    with f:
        for line in f:
            if not line.endswith("\n"):
                continue
            parts = line[:-1].split(",")
            try:
                t = int(parts[0])
                if not first_ms <= t <= last_ms:
                    continue
                values = [number(x) for x in parts[1:]]
            except (ValueError, InvalidOperation):
                continue
            if values:
                out[t] = values


def _rows(root, kind: Path, coin: str, first_ms: int, last_ms: int, number=Decimal) -> dict:
    """`{hour: [values]}` kept between two instants (`_read`)."""
    out: dict = {}
    for year in _years(root, kind, coin):
        if _year(first_ms) <= year <= _year(last_ms):
            _read(_file(root, kind, coin, year), first_ms, last_ms, out, number)
    return out


def _first_line(path: Path) -> "int | None":
    """The instant of a file's first whole row (rows are appended in time order)."""
    try:
        with open(path) as f:
            for line in f:
                if line.endswith("\n"):
                    try:
                        return int(line.split(",", 1)[0])
                    except ValueError:
                        continue
    except OSError:
        return None
    return None


def _first(root, kind: Path, coin: str) -> "int | None":
    """The first hour kept of `coin`, whatever the range asked."""
    for year in _years(root, kind, coin):
        got = _first_line(_file(root, kind, coin, year))
        if got is not None:
            return got
    return None


def _days15(root) -> list:
    base = Path(root) / OI15_DIR
    return sorted(d.name for d in base.iterdir() if d.is_dir()) if base.is_dir() else []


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


# -- the captures, read member by member -------------------------------------------------------------------------------

def _day_lines(path: Path):
    """Every line of a day file, gzip member by member (`capture.append` writes one per capture). A MEMBER NOT
    UNDERSTOOD IS PASSED: its next member read, so that the fold goes on; a member being written ends the file."""
    try:
        data = path.read_bytes()
    except OSError:
        return
    view, pos, n = memoryview(data), 0, len(data)
    while pos < n:
        d, parts, fed = zlib.decompressobj(31), [], pos
        try:
            while not d.eof and fed < n:
                chunk = view[fed:fed + _CHUNK]
                parts.append(d.decompress(chunk))
                fed += len(chunk)
            text = b"".join(parts).decode() if d.eof else None
        except (zlib.error, UnicodeDecodeError):
            nxt = data.find(b"\x1f\x8b\x08", pos + 1)
            if nxt < 0:
                return
            pos = nxt
            continue
        if text is None:
            return
        yield from text.splitlines()
        pos = fed - len(d.unused_data)


def _lines(root, first_ms: int, last_ms: int):
    """`(t_ms, line)` of every capture read between two instants, in order — from the day files they span, a line's
    instant read before the line (`capture._T_MS`)."""
    day = first_ms // DAY * DAY
    while day <= last_ms:
        path = Path(root) / f"{cap.PREFIX}{cap._day(day)}{cap.SUFFIX}"
        day += DAY
        if not path.exists():
            continue
        for line in _day_lines(path):
            m = cap._T_MS.match(line)
            try:
                t = int(m.group(1)) if m else int(json.loads(line)["t_ms"])
            except (ValueError, KeyError, TypeError):
                continue
            if first_ms <= t <= last_ms:
                yield t, line


def _dollars(values) -> "int | None":
    """The open interest in whole dollars of one captured context (contracts × mark); None when not understood."""
    try:
        oi, mark = Decimal(values[cap.OI]), Decimal(values[cap.MARK])
    except (InvalidOperation, TypeError, IndexError):
        return None
    if not (oi.is_finite() and mark.is_finite()) or oi < 0 or mark <= 0:
        return None
    return int((oi * mark).to_integral_value(ROUND_HALF_EVEN))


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


def _per_coin(root, first_ms: int, last_ms: int) -> dict:
    """`{coin: [(t_ms, dollars)]}` of every market in the captures between two instants."""
    per: dict = {}
    for t, line in _lines(root, first_ms, last_ms):
        try:
            ctx = json.loads(line).get("ctx") or {}
        except (ValueError, AttributeError):
            continue
        for coin, values in ctx.items():
            v = _dollars(values)
            if v is not None:
                per.setdefault(coin, []).append((t, v))
    return per


# -- open interest: the fold -------------------------------------------------------------------------------------------

def _oldest_capture_ms(root) -> "int | None":
    days = sorted(p.name[len(cap.PREFIX):-len(cap.SUFFIX)] for p in Path(root).glob(f"{cap.PREFIX}*{cap.SUFFIX}"))
    if not days:
        return None
    return int(datetime.strptime(days[0], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def fold(root, *, now_ms: int, most: int = FOLD_HOURS) -> int:
    """THE CLOSED HOURS NOT FOLDED YET, FOLDED — each market's hour and its quarters, appended (from the oldest capture
    kept at the first run, at most `most` hours a run, oldest first) —, THEN THE OPEN HOUR written again, and the
    quarters older than the captures removed. Returns the closed hours folded. Run before the captures' window rolls."""
    root = Path(root)
    last_closed = now_ms // H * H - H
    done = _load(root / FOLDED, {}).get("hour")
    start = int(done) + H if done is not None else _oldest_capture_ms(root)
    hours = 0
    if start is not None and start <= last_closed:
        end = min(last_closed, start + (most - 1) * H)
        for coin, points in _per_coin(root, start, end + H - 1).items():
            rows = _ohlc((t // H * H, v) for t, v in points)
            _append(root, OI_DIR, coin, [[h, *rows[h]] for h in sorted(rows)])
            quarters = _ohlc((t // Q * Q, v) for t, v in points)
            by_day: dict = {}
            for q in sorted(quarters):
                by_day.setdefault(q // DAY * DAY, []).append([q, *quarters[q]])
            for day, got in by_day.items():
                _write(_file15(root, coin, day), got)
        _save(root / FOLDED, {"hour": end})
        hours = (end - start) // H + 1
    hour = now_ms // H * H
    per = _per_coin(root, hour, now_ms)
    _save(root / OPEN, {"hour": hour, "oi": {c: _ohlc((hour, v) for _t, v in p)[hour] for c, p in per.items()},
                        "q": {c: [[q, *r] for q, r in sorted(_ohlc((t // Q * Q, v) for t, v in p).items())]
                              for c, p in per.items()}})
    oldest = cap._day(now_ms - OI15_DAYS * DAY)
    for day in _days15(root):
        if day < oldest:
            shutil.rmtree(root / OI15_DIR / day, ignore_errors=True)
    return hours


# -- the prices of a curve ---------------------------------------------------------------------------------------------

#: THE MARKS MARKETS' CURVES ARE DRAWN ON (framing 107, BUILD-NOTES « Curves »): every capture of the last four hours, then
#: the first after each quarter of an hour for a day (the Home's Trending, framing 109; Markets draws one an hour), then after
#: each six hours for seven days — kept in one file, a capture added when it is new, never the seven days of captures read
#: again (the minute's render: one processor, 200 MB)
MARKS = DIR / "marks.json"
MARK_EVERY = ((4 * H, 0), (DAY, Q), (7 * DAY, 6 * H))
_SLOT_MS = 12 * 60_000


def _mark_kept(t: int, now_ms: int) -> bool:
    """Is the capture of `t` one a curve is drawn on at `now_ms`?"""
    return any(now_ms - t <= span and (not step or t % step < cap.STEP_MS // 2) for span, step in MARK_EVERY)


def marks(root, capture: dict) -> dict:
    """`{t_ms: {coin: mark}}`, THE MARKS KEPT UP TO `capture`, oldest first. A DAY NOT READ YET — the first run, or one the
    render slept through — is read from its captures, one day file a call, the latest first: a curve gets its older points
    over the next minutes, never at the cost of one."""
    root, t = Path(root), int(capture["t_ms"])
    doc = _load(root / MARKS, {})
    doc = doc if isinstance(doc, dict) and isinstance(doc.get("at"), dict) else {}
    kept, days = {int(k): v for k, v in (doc.get("at") or {}).items()}, set(doc.get("days") or ())
    if doc.get("day_step") != MARK_EVERY[1][1]:
        days -= {cap._day(t), cap._day(t - DAY)}        # kept at another spacing: the last day's captures read again
    past = [k for k in kept if k <= t]
    if t in kept and len(days) > OI15_DAYS:
        return {k: kept[k] for k in sorted(past)}
    last = max(past, default=None)
    if last is None or t - last > _SLOT_MS:
        #: CAPTURES MISSED SINCE THE LAST KEPT: their days are read again
        first = last if last is not None else t - 7 * DAY
        days -= {cap._day(x) for x in range(first // DAY * DAY, t + 1, DAY)}
    kept[t] = {c: float(v[cap.MARK]) for c, v in capture["ctx"].items() if v is not None}
    wanted = [cap._day(t - k * DAY) for k in range(OI15_DAYS + 1)]
    day = next((d for d in wanted if d not in days), None)
    if day is not None:
        start = int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)
        #: OUTSIDE THE RENDER'S MEMORY (`capture.memo` keeps what it decodes): one capture at a time, the wanted ones only
        for at, line in _lines(root, start, min(t - 1, start + DAY - 1)):
            if at not in kept and _mark_kept(at, t):
                try:
                    kept[at] = {c: float(v[cap.MARK]) for c, v in json.loads(line)["ctx"].items() if v is not None}
                except (ValueError, KeyError, TypeError):
                    continue
        days.add(day)
    kept = {k: kept[k] for k in sorted(kept) if _mark_kept(k, t) and k <= t}
    _save(root / MARKS, {"day_step": MARK_EVERY[1][1], "days": sorted(d for d in days if d in wanted), "at": kept})
    return kept


def kept_marks(root) -> dict:
    """The marks as `marks` last kept them, `{t_ms: {coin: mark}}`; empty without a file: read, no capture added."""
    doc = _load(Path(root) / MARKS, {})
    at = doc.get("at") if isinstance(doc, dict) else None
    return {int(k): v for k, v in at.items()} if isinstance(at, dict) else {}


def whole(root) -> bool:
    """Is every day of the marks read (`marks`)?"""
    return len((_load(Path(root) / MARKS, {}) or {}).get("days") or ()) > OI15_DAYS


# -- funding: the fill -------------------------------------------------------------------------------------------------

def want(root, coin: str, *, now_ms: int) -> None:
    """A PAGE ASKED `coin`'S SERIES: its funding is kept to the hour for a day (`fill`'s first markets)."""
    path = Path(root) / WANTED
    doc = {c: t for c, t in _load(path, {}).items() if isinstance(t, int) and now_ms - t < WANTED_MS}
    if now_ms - doc.get(coin, 0) < 10 * 60_000:
        return
    doc[coin] = now_ms
    _save(path, doc)


def funding_hours(root, coin: str, first_ms: int, last_ms: int) -> dict:
    """SPOTTING'S FUNDING (AD-6): `{paid: {hour: rate}, in_force: {hour: rate}}` over [first_ms, last_ms]."""
    paid = _rows(root, FUNDING_DIR, coin, first_ms, last_ms)
    force = _rows(root, IN_FORCE_DIR, coin, first_ms, last_ms)
    return {"paid": {h: v[0] for h, v in paid.items()}, "in_force": {h: v[0] for h, v in force.items()}}


def keep_in_force(root, capture: dict) -> int:
    """THE CAPTURE'S FUNDING RATES, AS THE RATE IN FORCE FOR THE NEXT HOUR (AD-6), when the capture is one of the last
    before the hour, for each wanted market (`want`); a later capture of the same hour replaces it. The markets written."""
    t = int(capture["t_ms"])
    hour = (t // H + 1) * H
    if hour - t > IN_FORCE_BEFORE_MS:
        return 0
    wanted = {c for c, at in _load(Path(root) / WANTED, {}).items() if isinstance(at, int) and t - at < WANTED_MS}
    n = 0
    for coin in sorted(wanted):
        v = (capture.get("ctx") or {}).get(coin)
        if not v or v[cap.FUNDING] in (None, ""):
            continue
        rows = _rows(root, IN_FORCE_DIR, coin, hour - IN_FORCE_KEPT_MS, hour)
        rows[hour] = [v[cap.FUNDING]]
        path = _file(root, IN_FORCE_DIR, coin, _year(hour))
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        tmp.write_text("".join(f"{h},{x[0]}\n" for h, x in sorted(rows.items()) if _year(h) == _year(hour)))
        os.replace(tmp, path)
        n += 1
    return n


def spender(pacer, clock=time.time, started: "float | None" = None):
    """`spend(weight) -> bool` for `fill`: the read written in the background's budget by `pacer`, WAITING FOR ITS ROOM
    — never past the shared ceiling, never past the next capture's start (its timer, `TIMER_*`, less a margin): there,
    not made and False. The window is the one the pass `started` in (the capture's own time): a capture that ended past
    the grid makes no read, never one aimed at the next window."""
    now = clock() if started is None else started
    deadline = ((now - TIMER_OFFSET_S) // TIMER_EVERY_S + 1) * TIMER_EVERY_S + TIMER_OFFSET_S - TIMER_MARGIN_S

    def spend(w: int) -> bool:
        left = deadline - clock()
        if left <= 0:
            return False
        pacer.within = left
        try:
            pacer.spend(w)
        except Deferred:
            return False
        return True
    return spend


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


def fill(root, *, post, spend, now_ms: int, coins, calls: "int | None" = None) -> int:
    """THE WEIGHT OF `calls` FULL `fundingHistory` READS AT MOST, each read written in the budget first at what it can
    answer (`spend(weight)`: False, no room before the next capture: the reads end there), in this order: the markets a
    page or spotting asked (`want`) behind the last hour paid, the furthest behind first (Mainnet, 2026-12-22: the
    largest first, 4 to 6 reads an hour for ten markets left the smallest watched ones hours behind, and spotting judged
    no funding flip on them); every market with nothing kept (its last 500 hours); a market more than seven days behind; then back towards
    two years, a page's markets first. `coins` in the order they are taken (the capture's, the largest first). Returns
    the reads made."""
    root, calls = Path(root), FUNDING_CALLS if calls is None else calls
    state = _load(root / FUNDING_STATE, {})
    wanted = {c for c, t in _load(root / WANTED, {}).items() if isinstance(t, int) and now_ms - t < WANTED_MS}
    paid_hour = (now_ms - PAID_AFTER_MS) // H * H
    coins = list(coins)
    order = [c for c in coins if c in wanted] + [c for c in coins if c not in wanted]

    def todo():
        #: ONE WITH NOTHING KEPT AFTER THEM: a market just listed answers nothing until its first payment, and would hold
        #: the only room of every pass (review of a4ef10b8)
        for c in sorted((c for c in order if c in wanted), key=lambda c: state[c]["last"] if c in state else now_ms):
            s = state.get(c)
            if s is None or s["last"] < paid_hour:
                yield c, "forward"
        for c in order:
            if c not in state:
                yield c, "new"
        for c in order:
            s = state.get(c)
            if s is not None and s["last"] < paid_hour - FORWARD_LATE_MS:
                yield c, "forward"
        for c in order:
            s = state.get(c)
            if s is not None and not s.get("done") and s["first"] > now_ms - FUNDING_KEEP_MS:
                yield c, "back"

    made, seen, left = 0, set(), calls * FUNDING_WEIGHT
    for coin, kind in todo():
        if (coin, kind) in seen:
            continue
        seen.add((coin, kind))
        s = state.get(coin)
        if kind == "back":
            start, end = s["first"] - FUNDING_ROWS * H, s["first"] - 1
        elif s is None:
            start, end = paid_hour - (FUNDING_ROWS - 1) * H, None
        else:
            start, end = s["last"] + H, None
        #: ITS ROWS AT MOST, one an hour asked; a forward read, which may wait for its room, one hour more
        hours = (end - start) // H + 1 if end is not None else (now_ms - start) // H + 2
        weight = 20 + -(-min(FUNDING_ROWS, max(1, hours)) // 20)
        if weight > left or not spend(weight):
            break
        left -= weight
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


# -- served per candle: the files only ---------------------------------------------------------------------------------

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


def _bucket(rows: dict, step: int) -> list:
    """`[o, h, l, c]` rows gathered into candles of `step`."""
    out: dict = {}
    for t in sorted(rows):
        o, hi, lo, c = rows[t]
        b = t // step * step
        got = out.get(b)
        if got is None:
            out[b] = [o, hi, lo, c]
        else:
            got[1], got[2], got[3] = max(got[1], hi), min(got[2], lo), c
    return [[b, *out[b]] for b in sorted(out)]


def open_interest(root, coin: str, unit: str, *, start_ms: "int | None" = None, now_ms: int) -> dict:
    """`{"oi": [[t, o, h, l, c], …], "oi_from": first instant}` of `coin` at `unit` from `start_ms` (the first candle the
    chart loaded) to now — the open interest in dollars, read from the fold's files only. `oi_from`: the first data of
    the market at that unit, whatever the range (None: nothing at all)."""
    root, unit = Path(root), ALIASES.get(unit, unit)
    step = UNITS[unit]
    start = _start(unit, start_ms, now_ms)
    open_ = _load(root / OPEN, {})
    rows: dict = {}
    if unit == "15m":
        day = start // DAY * DAY
        while day <= now_ms:
            _read(_file15(root, coin, day), start, now_ms, rows, int)
            day += DAY
        for q, *v in (open_.get("q") or {}).get(coin, []):
            if start <= q <= now_ms:
                rows.setdefault(q, v)
        first = next((t for d in _days15(root)
                      for t in [_first_line(root / OI15_DIR / d / f"{_safe(coin)}.csv")] if t is not None), None)
        if first is None and (open_.get("q") or {}).get(coin):
            first = open_["q"][coin][0][0]
    else:
        rows = _rows(root, OI_DIR, coin, start, now_ms, int)
        hour, got = open_.get("hour"), (open_.get("oi") or {}).get(coin)
        if got and hour is not None and start <= hour <= now_ms:
            rows.setdefault(hour, got)
        first = _first(root, OI_DIR, coin)
        if first is None and got:
            first = hour
    return {"oi": _bucket(rows, step), "oi_from": first}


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
