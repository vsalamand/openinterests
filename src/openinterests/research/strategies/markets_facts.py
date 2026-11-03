"""MARKETS' HOURLY FACTS PASS — manual trade process mandate §1.5 and lot 3 (revision 6, §0quinquies.1, .11, .12): for
every market of the latest capture, each Context metric Markets offers, at each of its windows, valued by THE BUILDER'S
OWN FUNCTIONS (`evaluate.judge` on a `Reading`, as the engine and the preview read one) — never a definition of its own.
Written to `markets-facts.json` under the root as the pass goes, each market with its own time, the markets
never valued and the oldest first (`run`); the minute's render and the desk read it.

What it reads (measured, A5 — `openinterests-reviews/43-manual-trade-process/A5-MEASURE.md`): Hyperliquid's closed 1h,
4h and 12h candles of each market, kept per market and interval (`KEEP`) and read again from their last candle only once
it has closed — one request each, about 20 of the shared quota's weight —; its Daily candles from the engine's own
cache (`daily_cache`); Binance's spot candles (the spot CVD and volume) and USDⓈ-M candles (the perps' CVD), one request
per interval. Paced by the shared pacer, below the engine (never its priority). A value not read is absent, its reason
kept: never zero, never guessed."""
from __future__ import annotations

import gzip
import json
import os
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import candles as cd

from . import binance
from . import evaluate as ev

FILE = "markets-facts.json"
#: THE CANDLES KEPT PER MARKET AND INTERVAL, enough for the Builder's indicators (`indicators.WINDOW`, 300)
KEEP = 320
CACHE = Path("markets-facts") / "candles"
#: A SERIES READ WHOLE AGAIN AFTER A WEEK, whatever its tail said — at most `RENEW_PER_PASS` markets a pass, its Daily
#: included, so the renewal of a universe filled in one evening spreads over about 35 passes instead of weighing on one
#: (the heavy hour's simulation, `tests/test_markets_facts_heavy_hour.py`: 30 left 0.8 minute of margin, 10 leaves 3)
REFRESH_MS = 7 * 86_400_000
RENEW_PER_PASS = 10
H = 3_600_000
#: COVERAGE (review of 2026-11-02): a market's facts are fresh for `FRESH_MS` from their own time — Markets'
#: `columns.FACTS_FRESH_MS`, the same —; a market without fresh facts for `LATE_MS` is late, and the pass says it
FRESH_MS = 2 * H
LATE_MS = 3 * H
#: THE DOCUMENT IS PUBLISHED EVERY `PUBLISH_EVERY` MARKETS, so that an interrupted pass keeps what it read and a market
#: valued is in Markets within minutes (measured 2026-11-03: by 25, the stale count fell in steps of 25)
PUBLISH_EVERY = 5
#: THE METRICS, each the Builder's criterion and the windows Markets offers (the Builder's own windows; 15M left out by
#: its cost, A5)
METRICS = {
    "price_change": ("m.change", ("1h", "4h", "24h", "7d", "30d")),
    "volume_change": ("m.volume_change", ("1h", "4h", "12h", "24h")),
    "rsi": ("m.rsi", ("1h", "4h", "12h", "1D")),
    "adx": ("m.adx", ("1h", "4h", "12h", "1D")),
    "spot_cvd": ("m.spot_cvd", ("4h", "24h")),
    "spot_volume_change": ("m.spot_volume_change", ("1h", "4h", "12h", "24h")),
}
#: THE PERPS' CVD (Binance USDⓈ-M), in dollars: Σ (2 × taker buy quote − quote volume) over the window's candles
PERPS_WINDOWS = {"4h": ("1h", 4), "24h": ("4h", 6)}


# -- the candles kept ----------------------------------------------------------------------------------------------

def _path(root, coin: str, interval: str) -> Path:
    from openinterests.research.momentum_breakout.chart import _safe
    return Path(root) / CACHE / interval / f"{_safe(coin)}.json.gz"


def _load(root, coin, interval) -> "dict | None":
    try:
        with gzip.open(_path(root, coin, interval), "rt") as f:
            doc = json.load(f)
        doc["rows"] = [{k: (D(v) if k in "ohlcv" else v) for k, v in r.items()} for r in doc["rows"]]
        return doc
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _save(root, coin, interval, rows: list, full_ms: int) -> None:
    p = _path(root, coin, interval)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    with gzip.open(tmp, "wt") as f:
        json.dump({"full_ms": full_ms, "rows": [{k: (str(v) if k in "ohlcv" else v) for k, v in r.items()}
                                                for r in rows[-KEEP:]]}, f, separators=(",", ":"))
    os.replace(tmp, p)


def kept(root, coin: str, interval: str, *, now_ms: int, read, renew: bool = True) -> list:
    """THE CLOSED CANDLES OF `coin` ON `interval`, the last `KEEP`: from the series kept when its last candle is the one
    closed last; its tail read and appended once a newer one has closed (the overlap must be the same candles, else the
    whole series is read again); read whole when missing or a week old (`renew`; otherwise its tail still serves). A
    read that fails raises `cd.Unavailable`."""
    step = cd.INTERVAL_MS[interval]
    last_closed = now_ms // step * step - step
    doc = _load(root, coin, interval)
    if doc and doc["rows"] and (not renew or now_ms - doc["full_ms"] < REFRESH_MS):
        rows = doc["rows"]
        if rows[-1]["t"] >= last_closed:
            return rows
        tail = read(coin, interval, rows[-1]["t"], now_ms)
        same = {r["t"]: r for r in tail}
        if rows[-1]["t"] in same and same[rows[-1]["t"]] == rows[-1]:
            rows = rows + [r for r in tail if r["t"] > rows[-1]["t"]]
            _save(root, coin, interval, rows, doc["full_ms"])
            return rows[-KEEP:]
    rows = read(coin, interval, now_ms - (KEEP + 2) * step, now_ms)
    _save(root, coin, interval, rows, now_ms)
    return rows[-KEEP:]


# -- one market's facts --------------------------------------------------------------------------------------------

def _perps_usd(rows: dict, interval: str, n: int, end_ms: int) -> "D | None":
    step = binance.STEP[interval]
    want = [end_ms // step * step - (i + 1) * step for i in range(n)]
    if not all(t in rows for t in want):
        return None
    return sum((rows[t] for t in want), D(0))


def facts_of(r: ev.Reading, perps: "dict | str" = "not read") -> tuple:
    """`({metric: {window: value}}, {metric|window: why})` for one market's reading: each value the Builder's judge
    gives for its criterion — the same number a version's condition compares —; the perps' CVD in dollars."""
    out, why = {}, {}
    for m, (element, windows) in METRICS.items():
        for w in windows:
            v = ev.judge({"element": element, "comparison": "above", "values": ["-1e30"], "params": {"window": w}}, r)
            if v.value is None:
                why[f"{m}|{w}"] = v.reason or "not read"
                continue
            try:
                x = D(str(v.value))
            except Exception:                               # noqa: BLE001 — a value that is no number: not kept
                why[f"{m}|{w}"] = "not a number"
                continue
            #: A CHANGE IN PERCENT, as Markets says it (the Builder compares fractions)
            out.setdefault(m, {})[w] = str(x * 100 if m.endswith("_change") else x)
    #: SPOT CVD AS A SHARE OF THE SPOT VOLUME (arbitrage I, ratified 2026-11-02; `trade_view.share_of_volume`): the same
    #: hours the Builder's spot CVD sums, its delta over their quote volume
    rows = (r.spot or {}).get("1h")
    for w in ("4h", "24h"):
        if not isinstance(rows, dict) or f"spot_cvd|{w}" in why:
            why[f"spot_cvd_pct|{w}"] = why.get(f"spot_cvd|{w}", "not read")
            continue
        n, end = ev.SPOT_HOURS[w], (r.closed_at_ms or r.at_ms) // H * H
        want = [end - (i + 1) * H for i in range(n)]
        vol = sum((rows[t][1] for t in want), D(0))
        if not vol:
            why[f"spot_cvd_pct|{w}"] = "no spot volume in the window"
            continue
        out.setdefault("spot_cvd_pct", {})[w] = str(sum((rows[t][2] for t in want), D(0)) / vol * 100)
    if isinstance(perps, dict):
        for w, (iv, n) in PERPS_WINDOWS.items():
            got = _perps_usd(perps.get(iv) or {}, iv, n, r.at_ms) if isinstance(perps.get(iv), dict) else None
            if got is None:
                why[f"cvd_perps|{w}"] = perps.get(iv) if isinstance(perps.get(iv), str) else "not read"
            else:
                out.setdefault("cvd_perps", {})[w] = str(got)
    else:
        for w in PERPS_WINDOWS:
            why[f"cvd_perps|{w}"] = perps
    return out, why


def renewal_due(root, coin: str, *, now_ms: int) -> bool:
    """Is one of the market's kept series a week old (`REFRESH_MS`) — its Daily too, in the engine's cache
    (`daily_cache.REFRESH_DAYS`)?"""
    for iv in ("1h", "4h", "12h"):
        doc = _load(root, coin, iv)
        if doc and doc["rows"] and now_ms - doc["full_ms"] >= REFRESH_MS:
            return True
    from . import daily_cache
    kept = daily_cache._load(root, coin)
    return bool(kept and now_ms // daily_cache.DAY - kept["full_day"] >= daily_cache.REFRESH_DAYS)


def reading(root, coin: str, *, now_ms: int, read, daily_read, spot_rows=binance.spot_rows,
            perps_rows=None, renew: bool = True) -> tuple:
    """`(Reading, perps)`: one market's candles — Hyperliquid's 1h, 4h, 12h kept (`kept`), its Daily from the engine's
    cache —, Binance's spot rows and USDⓈ-M rows; a read that fails is its reason, never a guess."""
    H4 = 4 * H

    def get(fn, *a, **k):
        try:
            return fn(*a, **k)
        except (cd.Unavailable, binance.Unavailable) as exc:
            return str(exc)
    c1, c4, c12 = (get(kept, root, coin, iv, now_ms=now_ms, read=read, renew=renew) for iv in ("1h", "4h", "12h"))
    #: A DAILY RENEWAL BEYOND THE PASS'S BUDGET waits for a later pass, its week-old series serving its tail
    daily = (get(daily_read, coin, "1d", now_ms - 800 * 86_400_000, now_ms) if renew else
             get(daily_read, coin, "1d", now_ms - 800 * 86_400_000, now_ms, renew=False))
    #: THE BUILDER'S SPOT CRITERIA READ THE SPOT 1H CANDLES ALONE (`evaluate._spot`): two days serve every window
    spot = {"1h": get(spot_rows, coin, "1h", now_ms - 3 * 86_400_000, now_ms)}
    perps = {iv: get(perps_rows or binance.deltas_usd, coin, iv, now_ms - days * 86_400_000, now_ms)
             for iv, days in (("1h", 2), ("4h", 3))}
    r = ev.Reading(coin=coin, signal_candle_ms=now_ms // H4 * H4 - H4, at_ms=now_ms, daily=daily, four_hours=c4,
                   candles={"1h": c1, "12h": c12}, spot=spot, closed_at_ms=now_ms // H * H)
    return r, perps


def asked(config: dict) -> dict:
    """`{source: {metric, …}}`: the other sources Markets' columns ask (§0quinquies.12) — nothing else is read."""
    from openinterests.research.momentum_breakout import columns
    out = {}
    for c in (config or {}).get("columns") or ():
        src = c.get("source")
        if src and src != columns.METRICS[c["metric"]]["source"]:
            out.setdefault(src, set()).add(c["metric"])
    return out


def run(root, coins, *, now_ms: int, read, daily_read, spot_rows=binance.spot_rows, perps_rows=None,
        sources=None, readers=None, stop=lambda: False, progress=lambda coin: None,
        renew_per_pass: int = RENEW_PER_PASS, clock=None) -> dict:
    """THE PASS, over the whole universe hour after hour (review of 2026-11-02): the markets never valued first, then
    the oldest; each market valued at its own instant (`clock()`, ms; `now_ms` without one) on the candles closed
    then, its facts fresh from that instant (`at`), published every `PUBLISH_EVERY` markets and at the end;
    no new market once `stop()` says so. The document says which markets have no fresh facts (`pending`), which have
    none for `LATE_MS` (`late`), and whether this pass valued the whole universe (`complete`); a value read and
    unavailable stays in `unknown` with its reason, never pending. `sources`, `{source: metrics}` (`asked`): those
    metrics read on that source too (`markets_sources`), under `src`."""
    from . import markets_sources as ms
    readers = readers or ms.READERS
    coins = list(dict.fromkeys(coins))
    prev = load(root)
    #: A DOCUMENT WRITTEN BEFORE THE TIMES PER MARKET: its markets at its time
    at = prev.get("at") if "at" in prev else {c: prev.get("t_ms") for c in {**(prev.get("markets") or {}),
                                                                           **(prev.get("unknown") or {})}}
    at = {c: int(t) for c, t in (at or {}).items() if c in coins and t is not None}
    markets = {c: v for c, v in (prev.get("markets") or {}).items() if c in coins}
    unknown = {c: v for c, v in (prev.get("unknown") or {}).items() if c in coins}
    seen = {c: int(t) for c, t in (prev.get("seen") or {}).items() if c in coins}
    for c in coins:
        seen.setdefault(c, int(now_ms))
    state = {"renewals": 0, "done": 0, "complete": False}

    def instant() -> int:
        return int(clock()) if clock else int(now_ms)

    def publish() -> dict:
        cur = instant()
        #: « complete » only at the end of a pass that valued the whole universe: never while it runs
        doc = {"t_ms": int(now_ms), "markets": markets, "unknown": unknown, "at": at, "seen": seen,
               "universe": len(coins), "complete": state["complete"],
               "pending": sorted(c for c in coins if c not in at or cur - at[c] > FRESH_MS),
               "late": sorted(c for c in coins if cur - at.get(c, seen[c]) > LATE_MS)}
        p = Path(root) / FILE
        tmp = p.with_name(f".{p.name}.tmp")
        tmp.write_text(json.dumps(doc, separators=(",", ":")))
        os.replace(tmp, p)
        return doc

    for coin in sorted(coins, key=lambda c: (at.get(c, -1), c)):
        if stop():
            break
        t = instant()
        renew = state["renewals"] < renew_per_pass and renewal_due(root, coin, now_ms=t)
        try:
            r, perps = reading(root, coin, now_ms=t, read=read, daily_read=daily_read, spot_rows=spot_rows,
                               perps_rows=perps_rows, renew=renew)
        except Interrupted:
            #: THE DEADLINE CAME WHILE THE ENGINE READ: this market keeps what was published, the pass ends
            break
        state["renewals"] += renew
        got, why = facts_of(r, perps)
        for src, want in (sources or {}).items():
            try:
                o = readers[src](coin, t, set(want))
            except ms.Unread as exc:
                o = {"values": {}, "unknown": {f"{m}|*": str(exc) for m in want}}
            if o["values"]:
                got.setdefault("src", {})[src] = o["values"]
            why.update({f"{src}:{k}": v for k, v in o["unknown"].items()})
        markets.pop(coin, None)
        unknown.pop(coin, None)
        if got:
            markets[coin] = got
        if why:
            unknown[coin] = why
        at[coin] = t
        state["done"] += 1
        progress(coin)
        if state["done"] % PUBLISH_EVERY == 0:
            publish()
    state["complete"] = state["done"] == len(coins)
    return publish()


def engine_reading(root, *, now_s: float, who: str = "strategies", within_s: float = 60) -> bool:
    """HAS THE ENGINE READ IN THE LAST MINUTE? — its pass or a scan asked from the page (the shared read ledger,
    `candles.SharedPacer`): the facts pass yields to it entirely (review of 2026-11-02, the engine's priority)."""
    import time as _time
    folder = Path(root) / "reads"
    for day in sorted({_time.strftime("%Y-%m-%d", _time.gmtime(now_s - within_s)),
                       _time.strftime("%Y-%m-%d", _time.gmtime(now_s))}):
        try:
            with open(folder / f"reads-{day}.jsonl", "rb") as f:
                f.seek(0, 2)
                start = max(0, f.tell() - 65_536)
                f.seek(start)
                #: a line cut by the seek is dropped
                tail = f.read().decode("utf-8", "replace").splitlines()[1 if start else 0:]
        except OSError:
            continue
        for line in reversed(tail):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("t", 0) < now_s - within_s:
                break
            if d.get("who") == who:
                return True
    return False


class Interrupted(Exception):
    """The pass's deadline reached while it yielded to the engine: the market being valued is left as it was — never a
    source unavailable (`cd.Unavailable` is a reason; this is not)."""


def yielding(read, *, busy, sleep, stop, every_s: float = 5):
    """`read`, waiting while `busy()` — the engine reading; the deadline reached meanwhile (`stop()`) reads nothing
    and raises `Interrupted` (review of 2026-11-03: the engine's priority holds to the end)."""
    def wrapped(*a, **k):
        while busy():
            if stop():
                raise Interrupted("the pass's deadline came while the engine was reading")
            sleep(every_s)
        return read(*a, **k)
    return wrapped


def verdict(doc: dict, *, valued: int, seconds: float) -> tuple:
    """`(exit code, line)` for the unit: what this pass valued and what the universe's coverage is; 1 — the unit's
    alert — when a market has had no fresh facts for `LATE_MS`, the coverage durably incomplete."""
    late = doc.get("late") or []
    line = (f"valued {valued} of {doc.get('universe', 0)} markets in {seconds:.0f} s, this pass "
            f"{'complete' if doc.get('complete') else 'incomplete'}; {len(doc.get('pending') or [])} pending; "
            f"{len(late)} late" + (f": {', '.join(late[:10])}" if late else ""))
    return (1 if late else 0), line


def load(root) -> dict:
    """The last pass's facts; `{}` before any or unreadable — every value then not read."""
    try:
        return json.loads((Path(root) / FILE).read_text())
    except (OSError, ValueError):
        return {}
