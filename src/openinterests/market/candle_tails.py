"""MARKETS' CANDLE TAILS FROM HYPERLIQUID'S WEBSOCKET: COMPARED, AND SERVED BEHIND THEIR SWITCHES — framing 68 (the
structure of the reads), step A (`68-structure-lectures/codex-framing-1.md`; Vincent 2026-11-24: « Distingue
clairement le collecteur de comparaison du remplacement effectif des lectures, qui seul réduira leur coût »).

The collector of the server (`candle_feed`, its own process) subscribes to the 1h `candle` feed of every market Markets
shows — one subscription a market — and writes each hour it holds closed under `<root>/markets-ws/` (`Store`). Every
interval the facts pass reads — 1h, 4h, 12h and the Daily (`HOURS_OF`) — is COMPOSED from those hours: opened by the
first hour's open, closed by the last one's close, its high the highest, its low the lowest, its volume their sum.

THE COMPARISON (the shadow, always on when the collector has written): each read the pass makes of those intervals is
compared, candle by candle, with the composition — equal, differing (and on which field: o, h, l, c; the volume's
gap apart), absent on one side, unknown (an hour not held: a gap) — and written (`compare-<day>.jsonl`) with the weight
the read spent and whether the collector held its whole tail. Nothing the pass writes changes.

THE REPLACEMENT (behind `SERVE_ENV`, one switch an interval, all off): a tail is SERVED — `candleSnapshot` not called,
no weight spent — only when every hour of every candle it holds is closed with its candle on the collector's connection
(subscribed, answered, its close received after it: a `c` line), none corrected after its close, none quiet, none
missing, each on its close stamp, and the read holds at most `TAIL_CANDLES` candles. Anything else is read by REST
exactly as before: a market left out or suspect (nothing held), the collector stopped (the hours since not held), a
gap, a quiet hour (a subscription silent while the pongs flow looks the same), a correction, a history. The
universes and metadata, the weekly renewals and the repairs stay REST's; this module opens no connection (the pass
never reaches `ws.py`).
"""
from __future__ import annotations

import json
import logging
import os
import time
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from openinterests.market import candles as cd

log = logging.getLogger(__name__)

FOLDER = "markets-ws"
INTERVAL = "1h"
STEP = cd.INTERVAL_MS[INTERVAL]
DAY_MS = 86_400_000

#: THE INTERVALS THE FACTS PASS READS (`markets_facts.reading`: 1h, 4h and 12h kept, the Daily through its cache), each
#: candle so many of the collector's hours
HOURS_OF = {"1h": 1, "4h": 4, "12h": 12, "1d": 24}
#: A TAIL SERVED HOLDS AT MOST SO MANY CANDLES — the pass's tails, its last kept candle and the ones closed since; the
#: Daily cache's three days (`daily_cache.TAIL_DAYS`) —; more is a history, read by REST
TAIL_CANDLES = 4
#: THE LAST CANDLES OF A READ COMPARED, by interval (a renewal's 342 compared on its last only)
COMPARE_CANDLES = {"1h": 48, "4h": 12, "12h": 4, "1d": 4}
#: THE HOURS THE PASS HOLDS IN MEMORY: four Daily candles and a day (about 42 000 small tuples for 350 markets)
HELD_HOURS = 120
#: AN HOUR PROVEN CLOSED (Codex's review of cd4e28a1: a subscription silent while the pongs flow kept its last candle
#: as closed by the clock): closed by the next hour's message on the same connection (`next`), its last update less
#: than this before its close — the market's own feed seen delivering at the close. Anything less is compared, never
#: served
LAST_WITHIN_MS = 5 * 60_000
#: SERVED ONLY ON THE CONNECTION THAT CLOSED IT, STILL ALIVE (Codex's review of b568098f: a correction published during
#: an outage never reaches the collector, the next hour's message proves the close, not that nothing changed since):
#: every hour of a served tail closed on the collector's current session, its status written AND its last message
#: received less than this ago (the framing's detection bound; Codex's review of 331734a4: a collector hung, its
#: process still there, was taken for alive for a minute), and alive. A disconnection or a restart — a new session —
#: sends every hour held before it to REST, for good; the kept series' overlap, read by REST then, repairs what it must
LIVE_WITHIN_MS = 15_000
KEEP_DAYS = 14
#: THE SWITCHES, one an interval, off: « on » serves that interval's tails held whole instead of REST's
SERVE_ENV = {iv: f"OI_MARKETS_WS_{iv.upper()}_SERVE" for iv in HOURS_OF}
#: THE VOLUME OF A COMPOSED CANDLE IS THE EXACT DECIMAL SUM OF HYPERLIQUID'S OWN 1H VOLUMES; Hyperliquid's own longer
#: candle sums in floating point: the history replay of 2026-11-24 (`scripts/markets_ws_replay.py`: 354 markets, 7
#: days, 22 302 composed 4h, 12h and Daily candles) found o, h, l, c and the times its to the digit (its hours without
#: a trade left out), the volume at most 1.9e-16 apart (relative) and often written otherwise (« 9003.10 » for
#: « 9003.1 »). Its gap is reported apart, never folded into « equal »; a served tail's sampled check allows it up to
#: this bound and no more — o, h, l, c to the digit. The 1h is Hyperliquid's own candle: its gap 0
VOLUME_GAP = Decimal("2e-16")
#: WHILE SERVED, THE LONG COMPARISON GOES ON (Vincent 2026-11-24): the first served tail of each interval in a pass,
#: then one in so many, read by REST as well; a difference answers REST's candles and switches that interval off for
#: good — `OFF`, written under the folder, removed by hand once the difference is understood
SAMPLE_EVERY = 25
OFF = "serve-off-{}.json"
FIELDS = ("o", "h", "l", "c", "v")


def serving(environ=None) -> frozenset:
    """The intervals whose switch is on — none unless each is said « on »."""
    env = os.environ if environ is None else environ
    return frozenset(iv for iv, name in SERVE_ENV.items() if env.get(name, "") == "on")


def _day(t_ms: int) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t_ms // 1000))


def _last_closed(now_ms: int, step: int = STEP) -> int:
    """The opening of the last candle closed at `now_ms` (its close stamp `t + step − 1` before it, as
    `candles.read`)."""
    return (now_ms - step) // step * step


# -- what the collector writes --------------------------------------------------------------------------------------

class Store:
    """`<root>/markets-ws/`: `1h-<day>.jsonl` the hours held (by the hour's UTC day), `sessions-<day>.jsonl` the
    connections opened and dropped, `compare-<day>.jsonl` the pass's comparisons, `status.json` the collector's now."""

    def __init__(self, root):
        self.folder = Path(root) / FOLDER

    def _append(self, name: str, lines: list) -> None:
        if not lines:
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        with open(self.folder / name, "a") as f:
            f.write("".join(json.dumps(x, separators=(",", ":")) + "\n" for x in lines))

    def hours(self, lines: list) -> None:
        by = {}
        for x in lines:
            by.setdefault(_day(x["t"]), []).append(x)
        for day, xs in sorted(by.items()):
            self._append(f"1h-{day}.jsonl", xs)

    def session(self, line: dict) -> None:
        self._append(f"sessions-{_day(line['at'])}.jsonl", [line])

    def compared(self, line: dict) -> None:
        self._append(f"compare-{_day(line['at'])}.jsonl", [line])

    def status(self, doc: dict) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        tmp = self.folder / f".status.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(doc, separators=(",", ":")))
        os.replace(tmp, self.folder / "status.json")

    def prune(self, now_ms: int) -> None:
        oldest = _day(now_ms - KEEP_DAYS * DAY_MS)
        for p in self.folder.glob("*-????-??-??.jsonl") if self.folder.is_dir() else ():
            if p.stem[-10:] < oldest:
                p.unlink(missing_ok=True)


# -- what the pass compares, and what it is served ----------------------------------------------------------------

class Held:
    """What the collector wrote for the hours of a span: `(coin, opening) → (kind, T, o, h, l, c, v)`, the latest line
    winning (a `late` correction over its close, remembered), read incrementally — only the days asked, only the lines
    added since, the hours older than `HELD_HOURS` let go."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.offsets, self.lines, self.corrected = {}, {}, set()

    def load(self, start_ms: int, end_ms: int) -> None:
        first = _day(end_ms - HELD_HOURS * STEP)
        for day in sorted({_day(t) for t in range(start_ms // DAY_MS * DAY_MS, end_ms + 1, DAY_MS)}):
            if day < first:
                continue
            p = self.folder / f"1h-{day}.jsonl"
            try:
                with open(p, "rb") as f:
                    f.seek(self.offsets.get(day, 0))
                    data = f.read()
            except OSError:
                continue
            whole = data[:data.rfind(b"\n") + 1]
            self.offsets[day] = self.offsets.get(day, 0) + len(whole)
            for raw in whole.splitlines():
                try:
                    x = json.loads(raw)
                    key = (x["coin"], int(x["t"]))
                    kind = x["k"]
                    line = (kind,) if kind == "none" else (kind, x["T"], *(x[f] for f in FIELDS), x.get("by"),
                                                           int(x.get("at") or 0), x.get("s"), x.get("g"))
                except (ValueError, KeyError, TypeError):
                    continue
                if kind == "late":
                    self.corrected.add(key)
                self.lines[key] = line
        for day in [d for d in self.offsets if d < first]:
            del self.offsets[day]
        for key in [k for k in self.lines if _day(k[1]) < first]:
            del self.lines[key]
            self.corrected.discard(key)

    def get(self, coin: str, t: int) -> "tuple | None":
        return self.lines.get((coin, t))


def _row(t: int, line: tuple) -> dict:
    """One held hour as `candles.read` returns a candle."""
    return {"t": t, **{f: Decimal(x) for f, x in zip(FIELDS, line[2:7])}}


def _zero(v) -> bool:
    try:
        return Decimal(v) == 0
    except (InvalidOperation, TypeError, ValueError):
        return False


def _text(rows: list) -> list:
    """Candles as the caches write them (`str(Decimal)`): trailing zeros count (Codex's review of cd4e28a1)."""
    return [{k: str(v) for k, v in r.items()} for r in rows]


def composed(held: Held, coin: str, interval: str, t: int) -> tuple:
    """`(candle, state, corrected)` of `interval`'s candle opening at `t`, from its hours: `state` « c » every hour
    closed with its candle and proven closed (`LAST_WITHIN_MS`), « unproven » every hour held with its candle but one
    not proven closed, « quiet » some quiet (`none`, composed without them), « none » all quiet, « unknown » an hour
    not held, « stamp » an hour off its close stamp; `candle` None unless « c », « unproven » or « quiet » — only
    « c » ever served."""
    rows, quiet, corrected, proven = [], 0, False, True
    longer = HOURS_OF[interval] > 1
    for h in range(t, t + HOURS_OF[interval] * STEP, STEP):
        line = held.get(coin, h)
        if line is None:
            return None, "unknown", corrected
        corrected = corrected or (coin, h) in held.corrected
        if line[0] == "none":
            quiet += 1
            continue
        if line[1] != h + STEP - 1:
            return None, "stamp", corrected
        #: AN HOUR WITHOUT A TRADE — Hyperliquid's flat 1h candle, volume 0 — COUNTS FOR NOTHING IN A LONGER CANDLE
        #: (probed 2026-11-24: its 4h candle opens on the first trade)
        if longer and _zero(line[6]):
            quiet += 1
            continue
        proven = proven and line[7] == "next" and line[8] >= h + STEP - LAST_WITHIN_MS
        try:
            rows.append(_row(h, line))
        except (InvalidOperation, TypeError, ValueError):
            return None, "unknown", corrected
    if not rows:
        return None, "none", corrected
    candle = {"t": t, "o": rows[0]["o"], "h": max(r["h"] for r in rows), "l": min(r["l"] for r in rows),
              "c": rows[-1]["c"], "v": sum((r["v"] for r in rows), Decimal(0))}
    return candle, ("quiet" if quiet else "c" if proven else "unproven"), corrected


def gap(mine, theirs) -> Decimal:
    """The volume's relative gap: 0 when written alike."""
    if str(mine) == str(theirs):
        return Decimal(0)
    return abs(Decimal(mine) - Decimal(theirs)) / max(abs(Decimal(theirs)), Decimal("1e-30"))


def verdict(candle: "dict | None", state: str, rest: "dict | None") -> tuple:
    """`(verdict, fields, volume gap)` of one closed candle: `equal` (o, h, l, c as written: « 1.0 » is not « 1.00 »),
    `differs` (the fields; `T` an hour off its close stamp), `ws_absent` (the collector saw no trade, REST has a
    candle), `rest_absent`, `both_absent`, `unknown` (not held); the volume's gap (`gap`) apart, None when not
    compared."""
    if state == "unknown":
        return "unknown", [], None
    if state == "stamp":
        return "differs", ["T"], None
    if state == "none":
        #: NO TRADE ON BOTH SIDES: REST writes such an hour flat, volume 0
        return (("ws_absent", [], None) if rest is not None and rest["v"] else ("both_absent", [], None))
    if rest is None:
        return "rest_absent", [], None
    fields = [f for f in FIELDS if f != "v" and str(candle[f]) != str(rest[f])]
    return ("differs" if fields else "equal"), fields, gap(candle["v"], rest["v"])


def agree(mine: list, theirs: list) -> bool:
    """A tail served as REST would have answered: the same candles, o, h, l, c to the digit, the volume within
    `VOLUME_GAP`."""
    return len(mine) == len(theirs) and all(
        a["t"] == b["t"] and all(str(a[f]) == str(b[f]) for f in FIELDS if f != "v")
        and gap(a["v"], b["v"]) <= VOLUME_GAP for a, b in zip(mine, theirs))


def _span(interval: str, start_ms: int, now_ms: int) -> range:
    """The openings of the closed candles a read of `[start, now)` returns: from the one whose period holds `start`
    (`candleSnapshot`'s first) to the last closed."""
    step = cd.INTERVAL_MS[interval]
    return range(start_ms // step * step, _last_closed(now_ms, step) + 1, step)


def _wall_ms() -> int:
    """THE TIME OF THE READ ITSELF (Codex's review of 865af75d): the collector's life is judged on it, never on the
    request's cutoff — a read the pass delays (its yield to the engine, `daily_close_first` with its first instant) asks
    for candles closed by an older instant, the collector must be alive now."""
    return int(time.time() * 1000)


def _running(pid) -> bool:
    """THE COLLECTOR'S PROCESS STILL RUNNING, on this machine (Codex's review of bf4026f0: killed, its status stayed
    alive up to `LIVE_WITHIN_MS`)."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def live_session(folder: Path, now_ms: "int | None" = None) -> "tuple | None":
    """`(session, generations)`: the collector's current session and each market's current subscription generation,
    when its status says it alive less than `LIVE_WITHIN_MS` before the read (`_wall_ms`); None otherwise."""
    now_ms = _wall_ms() if now_ms is None else now_ms
    try:
        st = json.loads((folder / "status.json").read_text())
        fresh = st.get("alive") is True and now_ms - int(st.get("at") or 0) <= LIVE_WITHIN_MS \
            and now_ms - int(st.get("message_at") or 0) <= LIVE_WITHIN_MS
        gens = st.get("generations")
        if not fresh or not isinstance(st.get("session"), str) or not isinstance(gens, dict) \
                or not _running(st.get("pid")):
            return None
        return st["session"], gens
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def servable(held: Held, coin: str, interval: str, start_ms: int, now_ms: int, *,
             live: "tuple | None") -> "list | None":
    """The closed candles of `[start, now)` on `interval` as `candles.read` returns them, composed from the collector's
    hours — or None (REST reads) unless every hour of every candle is closed with its candle and proven closed, none
    corrected, each on the collector's current session and the market's current subscription generation (`live`,
    `LIVE_WITHIN_MS`), and the read is a tail (`TAIL_CANDLES` at most)."""
    span = _span(interval, start_ms, now_ms)
    if live is None or not 1 <= len(span) <= TAIL_CANDLES:
        return None
    out = []
    for t in span:
        candle, state, corrected = composed(held, coin, interval, t)
        if state != "c" or corrected:
            return None
        session, gens = live
        if gens.get(coin) is None or any((held.get(coin, h) or ())[9:11] != (session, gens.get(coin))
                                         for h in range(t, t + HOURS_OF[interval] * STEP, STEP)):
            return None
        out.append(candle)
    return out


class Shadow:
    """The pass's `read`: each read of an interval of `HOURS_OF` compared with the collector's composition
    (`compare-<day>.jsonl`) and answered by REST, unchanged — unless its interval is served (`serve`) and the
    collector holds its whole tail: then answered from it, REST not called."""

    def __init__(self, root, read, *, serve=frozenset()):
        self.store, self.read = Store(root), read
        asked = frozenset(HOURS_OF) if serve is True else frozenset(serve or ())
        self.serve = frozenset(iv for iv in asked if not (self.store.folder / OFF.format(iv)).exists())
        self.held = Held(self.store.folder)
        self.served = Counter()

    def __call__(self, coin, interval, start, now, **k):
        if interval not in HOURS_OF:
            return self.read(coin, interval, start, now, **k)
        if interval in self.serve:
            served = None
            try:
                self.held.load(start, now)
                served = servable(self.held, coin, interval, start, now, live=live_session(self.store.folder))
            except Exception:                            # noqa: BLE001 — REST answers
                log.exception("markets ws: %s %s not served", coin, interval)
            if served is not None:
                line = {"at": int(now), "coin": coin, "iv": interval, "start": int(start),
                        "w": self._weight(interval, start, now), "served": True}
                self.served[interval] += 1
                if (self.served[interval] - 1) % SAMPLE_EVERY:
                    self._keep(line)
                    return served
                rows = self.read(coin, interval, start, now, **k)
                same = agree(served, rows)
                self._keep(dict(line, served=False, sampled=True, same=same))
                if not same:
                    self._off(interval, coin, start, now)
                return rows
        rows = self.read(coin, interval, start, now, **k)
        try:
            self._compare(coin, interval, int(start), int(now), rows)
        except Exception:                                # noqa: BLE001 — a comparison never fails the pass
            log.exception("markets ws: %s %s not compared", coin, interval)
        return rows

    @staticmethod
    def _weight(interval, start, now) -> int:
        return cd.weight(max(0, (now - start) // cd.INTERVAL_MS[interval] + 1))

    def _off(self, interval: str, coin: str, start: int, now: int) -> None:
        """A sampled tail different from REST's: that interval served no more, until the file is removed by hand."""
        self.serve -= {interval}
        log.error("markets ws: %s %s served different from REST — %s serving off", coin, interval, interval)
        try:
            self.store.folder.mkdir(parents=True, exist_ok=True)
            (self.store.folder / OFF.format(interval)).write_text(json.dumps(
                {"at": int(now), "coin": coin, "start": int(start), "why": "a sampled tail differed from REST's"}))
        except OSError:
            log.exception("markets ws: %s serving off for this pass only (not written)", interval)

    def _keep(self, line: dict) -> None:
        try:
            self.store.compared(line)
        except OSError:
            log.exception("markets ws: a comparison not written")

    def _compare(self, coin: str, interval: str, start: int, now: int, rows: list) -> None:
        step = cd.INTERVAL_MS[interval]
        since = max(start, now - COMPARE_CANDLES[interval] * step)
        self.held.load(since, now)
        rest = {r["t"]: r for r in rows}
        candles = []
        for t in _span(interval, since, now):
            candle, state, corrected = composed(self.held, coin, interval, t)
            v, fields, vgap = verdict(candle, state, rest.get(t))
            candles.append([t, v, fields, int(corrected), None if vgap is None else str(vgap)])
        tail = servable(self.held, coin, interval, start, now, live=live_session(self.store.folder))
        same = tail is not None and agree(tail, [r for r in rows if r["t"] >= tail[0]["t"]])
        self._keep({"at": now, "coin": coin, "iv": interval, "start": start, "w": self._weight(interval, start, now),
                    "serve": tail is not None, "same": same, "h": candles})


def shadowed(root, read, *, serve=None):
    """The pass's `read`, shadowed when the collector has written (`<root>/markets-ws/`); `read` itself otherwise — the
    pass exactly as before. `serve`: the intervals served (`serving()`, the switches, by default)."""
    if not (Path(root) / FOLDER).is_dir():
        return read
    return Shadow(root, read, serve=serving() if serve is None else serve)


# -- the report ----------------------------------------------------------------------------------------------------

def _jsonl(path: Path):
    try:
        with open(path) as f:
            for raw in f:
                try:
                    yield json.loads(raw)
                except ValueError:
                    continue
    except OSError:
        return


VERDICTS = ("equal", "differs", "ws_absent", "rest_absent", "both_absent", "unknown")


def report(root, *, days: int, now_ms: int) -> dict:
    """THE SHADOW'S SUMMARY over the last `days` days, PER INTERVAL: each (market, closed candle) at its latest
    comparison — the closes it saw, the verdicts, the differing fields, the corrections —; the reads the collector
    would have served, their weight, and those it would have served different from REST (the serving criterion's zero);
    the reads served (a switch on). Then the pass's whole weight from the shared ledger, the connections and the
    collector's status."""
    store = Store(root)
    wanted = [_day(now_ms - i * DAY_MS) for i in range(days)][::-1]
    last, corrected, reads = {}, {}, {}
    for day in wanted:
        for x in _jsonl(store.folder / f"compare-{day}.jsonl"):
            iv = x.get("iv") or INTERVAL
            r = reads.setdefault(iv, Counter())
            r["reads"] += 1
            r["weight"] += int(x.get("w") or 0)
            if x.get("served"):
                r["served"] += 1
                r["served_weight"] += int(x.get("w") or 0)
                continue
            if x.get("sampled"):
                r["sampled"] += 1
                r["sample_wrong"] += 0 if x.get("same") else 1
                continue
            if x.get("serve"):
                r["would_serve"] += 1
                r["would_save"] += int(x.get("w") or 0)
                r["wrong"] += 0 if x.get("same") else 1
            for t, v, fs, corr, *g in x.get("h") or ():
                last.setdefault(iv, {})[(x["coin"], t)] = (v, fs, g[0] if g else None)
                if corr:
                    corrected.setdefault(iv, set()).add((x["coin"], t))
    intervals = {}
    for iv in [i for i in HOURS_OF if i in last or i in reads]:
        seen = last.get(iv, {})
        fields = Counter()
        for _v, fs, _g in seen.values():
            fields.update(fs)
        gaps = [Decimal(g) for _v, _f, g in seen.values() if g is not None]
        volume = {"compared": len(gaps), "differs": sum(1 for g in gaps if g), "max_gap": str(max(gaps, default=0))}
        intervals[iv] = {"markets": len({c for c, _t in seen}), "candles": len(seen),
                         "closes": len({t for _c, t in seen}), "volume": volume,
                         "verdicts": dict(Counter(v for v, _f, _g in seen.values())),
                         "fields": dict(fields), "corrected": len(corrected.get(iv, ())),
                         "reads": dict(reads.get(iv, Counter()))}
    ledger = Counter()
    for day in wanted:
        for x in _jsonl(Path(root) / "reads" / f"reads-{day}.jsonl"):
            if x.get("who") == "markets-facts":
                ledger["weight"] += int(x.get("w") or 0)
    sessions = Counter()
    for day in wanted:
        for x in _jsonl(store.folder / f"sessions-{day}.jsonl"):
            sessions[x.get("k")] += 1
            if x.get("k") == "drop":
                sessions["lost"] += int(x.get("lost") or 0)
    try:
        status = json.loads((store.folder / "status.json").read_text())
    except (OSError, ValueError):
        status = None
    total = Counter()
    for i in intervals.values():
        total.update(i["reads"])
    off = sorted(iv for iv in HOURS_OF if (store.folder / OFF.format(iv)).exists())
    return {"days": wanted, "intervals": intervals, "reads": dict(total), "pass_weight": ledger["weight"],
            "sessions": dict(sessions), "status": status, "off": off}


def lines(r: dict) -> list:
    """The report, said: an interval a line, then the weight, the connections and the collector."""
    out = [f"markets ws shadow, {r['days'][0]} → {r['days'][-1]} (UTC)"]
    for iv, i in r["intervals"].items():
        v, rd, n = i["verdicts"], i["reads"], i["candles"]
        line = (f"  {iv}: {i['closes']} closes, {i['markets']} markets, {n} closed candles compared"
                + ("" if not n else ": " + ", ".join(f"{k} {v.get(k, 0)} ({100 * v.get(k, 0) / n:.2f} %)"
                                                     for k in VERDICTS))
                + (f"; differing fields {', '.join(f'{k} {c}' for k, c in sorted(i['fields'].items()))}"
                   if i["fields"] else "")
                + f"; volume apart: {i['volume']['differs']} of {i['volume']['compared']} not written alike, the "
                  f"largest relative gap {i['volume']['max_gap']} (served within {VOLUME_GAP})"
                + f"; corrections after the close {i['corrected']}"
                + f"; reads {rd.get('reads', 0)} (weight {rd.get('weight', 0)}), the whole tail held for "
                  f"{rd.get('would_serve', 0)} (weight {rd.get('would_save', 0)}), served different from REST: "
                  f"{rd.get('wrong', 0)}"
                + (f"; SERVED {rd['served']} (weight {rd['served_weight']})" if rd.get("served") else "")
                + (f"; sampled by REST {rd['sampled']}, different {rd.get('sample_wrong', 0)}" if rd.get("sampled")
                   else ""))
        out.append(line)
    if r.get("off"):
        out.append(f"  SERVING OFF: {', '.join(r['off'])} (a sampled tail differed; `{OFF.format('<iv>')}` under "
                   f"{FOLDER}/, removed by hand once understood)")
    rd = r["reads"]
    saved = rd.get("would_save", 0) + rd.get("served_weight", 0)
    out.append(f"  weight saved or that would have been: {saved}"
               + (f" of the pass's {r['pass_weight']} ({100 * saved / r['pass_weight']:.1f} %)" if r["pass_weight"]
                  else ""))
    s = r["sessions"]
    out.append(f"  connections: {s.get('open', 0)} opened, {s.get('drop', 0)} dropped, {s.get('lost', 0)} open hours "
               f"lost at a drop")
    st = r["status"]
    if st is None:
        out.append("  collector: no status (never run)")
    else:
        out.append(f"  collector at {time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(st['at'] / 1000))} UTC: "
                   f"{'alive' if st.get('alive') else 'NOT alive'}, {st.get('subscribed')} subscribed of ceiling "
                   f"{st.get('ceiling')} (follow {st.get('follow')}), {st.get('initialised')} initialised, "
                   f"{st.get('closed_last_hour')} with the last hour closed, universe {st.get('universe')}, "
                   f"left out {len(st.get('left_out') or [])}, suspects {len(st.get('suspects') or [])}")
    return out
