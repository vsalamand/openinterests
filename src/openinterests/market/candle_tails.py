"""MARKETS' 1H CANDLE TAILS BY HYPERLIQUID'S WEBSOCKET, IN SHADOW — framing 68 (the structure of the reads), step A,
first slice, as Codex's review of the framing retained it (`68-structure-lectures/codex-framing-1.md`).

The collector of the server (`candle_feed`, its own process) subscribes to the 1h `candle` feed of every market Markets
shows and writes each hour it holds closed under `<root>/markets-ws/` (`Store`). Markets' hourly pass keeps reading
REST exactly as before: its `read` is wrapped (`shadowed`) so that each 1h read it makes is compared, hour by hour, with
what the collector holds — equal, differing (and on which field), absent on one side, unknown (not held: a gap) — and
the weight of that read counted as saved when the collector held its whole tail. Nothing the pass writes changes; this
module opens no connection (the pass never reaches `ws.py`). `SERVE_ENV` is the switch that would answer such a tail
from the collector: off, and not turned on by this slice.

What stays on REST: the universes and metadata, the other intervals (4h, 12h, Daily), the histories, the weekly
renewals and the repairs — a read longer than `TAIL_HOURS` is a history, never served. A quiet hour (`none`) is
compared, never served (a subscription silent while the pongs flow looks the same). An hour not held is unknown, never
empty.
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

#: A READ OF MORE THAN THIS MANY HOURS IS A HISTORY: compared on its last `COMPARE_HOURS`, never served
TAIL_HOURS, COMPARE_HOURS = 24, 48
KEEP_DAYS = 14
#: THE SWITCH (off): « on » would answer a tail from the collector instead of REST. Not turned on by this slice
SERVE_ENV = "OI_MARKETS_WS_1H_SERVE"
FIELDS = ("o", "h", "l", "c", "v")


def serving(environ=None) -> bool:
    return (os.environ if environ is None else environ).get(SERVE_ENV, "") == "on"


def _day(t_ms: int) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t_ms // 1000))


def _last_closed(now_ms: int) -> int:
    """The opening of the last hour closed at `now_ms` (its close stamp `t + STEP − 1` before it, as `candles.read`)."""
    return (now_ms - STEP) // STEP * STEP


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


# -- what the pass compares, and what it would be served ------------------------------------------------------------

class Held:
    """What the collector wrote for the hours of a span: `(coin, opening) → (kind, T, o, h, l, c, v)`, the latest line
    winning (a `late` correction over its close), read incrementally — only the days asked, only the lines added since,
    the days older than `COMPARE_HOURS` let go (the pass's memory: about 25 000 small tuples at most)."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.offsets, self.lines, self.corrected = {}, {}, set()

    def load(self, start_ms: int, end_ms: int) -> None:
        first = _day(end_ms - COMPARE_HOURS * STEP)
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
                    line = (kind,) if kind == "none" else (kind, x["T"], *(x[f] for f in FIELDS))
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
    """One held candle as `candles.read` returns one."""
    return {"t": t, **{f: Decimal(x) for f, x in zip(FIELDS, line[2:])}}


def verdict(line: "tuple | None", rest: "dict | None", t: int) -> tuple:
    """`(verdict, fields)` of one closed hour: `equal`, `differs` (the fields, `T` its close stamp off), `ws_absent`
    (the collector saw no trade, REST has a candle), `rest_absent`, `both_absent`, `unknown` (not held)."""
    if line is None:
        return "unknown", []
    if line[0] == "none":
        return ("ws_absent", []) if rest is not None else ("both_absent", [])
    if rest is None:
        return "rest_absent", []
    try:
        mine = _row(t, line)
    except (InvalidOperation, TypeError, ValueError):
        return "unknown", []
    fields = [f for f in FIELDS if mine[f] != rest[f]]
    if line[1] != t + STEP - 1:
        fields.append("T")
    return ("differs", fields) if fields else ("equal", [])


def servable(held: Held, coin: str, start_ms: int, now_ms: int) -> "list | None":
    """The closed 1h candles of `[start, now)` as `candles.read` returns them, from the collector — or None when a
    single hour is not held closed with its candle (unknown, quiet, off its stamp), or the read is a history."""
    first, last = -(-start_ms // STEP) * STEP, _last_closed(now_ms)
    if last < first or (last - first) // STEP + 1 > TAIL_HOURS:
        return None
    out = []
    for t in range(first, last + 1, STEP):
        line = held.get(coin, t)
        if line is None or line[0] == "none" or line[1] != t + STEP - 1:
            return None
        try:
            out.append(_row(t, line))
        except (InvalidOperation, TypeError, ValueError):
            return None
    return out


class Shadow:
    """The pass's `read`, its 1h reads compared with the collector's tails (`compare-<day>.jsonl`); answered by REST,
    unchanged — unless `serve` (the switch, off) and the collector holds the whole tail."""

    def __init__(self, root, read, *, serve: bool = False):
        self.store, self.read, self.serve = Store(root), read, serve
        self.held = Held(self.store.folder)

    def __call__(self, coin, interval, start, now, **k):
        if interval != INTERVAL:
            return self.read(coin, interval, start, now, **k)
        served = None
        if self.serve:
            try:
                self.held.load(max(start, now - COMPARE_HOURS * STEP), now)
                served = servable(self.held, coin, start, now)
            except Exception:                            # noqa: BLE001 — REST answers
                log.exception("markets ws: %s not served", coin)
            if served is not None:
                self._keep({"at": int(now), "coin": coin, "start": int(start), "w": self._weight(start, now),
                            "served": True})
                return served
        rows = self.read(coin, interval, start, now, **k)
        try:
            self._compare(coin, int(start), int(now), rows)
        except Exception:                                # noqa: BLE001 — a comparison never fails the pass
            log.exception("markets ws: %s not compared", coin)
        return rows

    @staticmethod
    def _weight(start, now) -> int:
        return cd.weight(max(0, (now - start) // STEP + 1))

    def _keep(self, line: dict) -> None:
        try:
            self.store.compared(line)
        except OSError:
            log.exception("markets ws: a comparison not written")

    def _compare(self, coin: str, start: int, now: int, rows: list) -> None:
        since = max(start, now - COMPARE_HOURS * STEP)
        self.held.load(since, now)
        rest = {r["t"]: r for r in rows}
        hours = []
        for t in range(-(-since // STEP) * STEP, _last_closed(now) + 1, STEP):
            v, fields = verdict(self.held.get(coin, t), rest.get(t), t)
            hours.append([t, v, fields, int((coin, t) in self.held.corrected)])
        tail = servable(self.held, coin, start, now)
        self._keep({"at": now, "coin": coin, "start": start, "w": self._weight(start, now), "serve": tail is not None,
                    "same": tail is not None and tail == [r for r in rows if r["t"] >= start], "h": hours})


def shadowed(root, read, *, serve: "bool | None" = None):
    """The pass's `read`, shadowed when the collector has written (`<root>/markets-ws/`); `read` itself otherwise — the
    pass exactly as before."""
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


def report(root, *, days: int, now_ms: int) -> dict:
    """THE SHADOW'S SUMMARY over the last `days` days: each (market, closed hour) at its latest comparison; the 1h reads
    the collector would have served, their weight, and those it would have served wrong; the pass's whole weight from
    the shared ledger; the connections; the collector's status."""
    store = Store(root)
    wanted = [_day(now_ms - i * DAY_MS) for i in range(days)][::-1]
    last, corrected, fields = {}, set(), Counter()
    reads = Counter()
    for day in wanted:
        for x in _jsonl(store.folder / f"compare-{day}.jsonl"):
            reads["reads"] += 1
            reads["weight"] += int(x.get("w") or 0)
            if x.get("served"):
                reads["served"] += 1
                reads["served_weight"] += int(x.get("w") or 0)
                continue
            if x.get("serve"):
                reads["would_serve"] += 1
                reads["would_save"] += int(x.get("w") or 0)
                reads["wrong"] += 0 if x.get("same") else 1
            for t, v, fs, corr in x.get("h") or ():
                last[(x["coin"], t)] = (v, fs)
                if corr:
                    corrected.add((x["coin"], t))
    verdicts = Counter(v for v, _fs in last.values())
    for v, fs in last.values():
        fields.update(fs)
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
    return {"days": wanted, "markets": len({c for c, _t in last}), "hours": len(last), "verdicts": dict(verdicts),
            "fields": dict(fields), "corrected": len(corrected), "reads": dict(reads),
            "pass_weight": ledger["weight"], "sessions": dict(sessions), "status": status}


def lines(r: dict) -> list:
    """The report, said."""
    v, rd = r["verdicts"], r["reads"]
    out = [f"markets ws shadow, {r['days'][0]} → {r['days'][-1]} (UTC): {r['markets']} markets, {r['hours']} closed 1h "
           f"candles compared"]
    if r["hours"]:
        out.append("  " + ", ".join(f"{k} {v.get(k, 0)} ({100 * v.get(k, 0) / r['hours']:.2f} %)" for k in
                                    ("equal", "differs", "ws_absent", "rest_absent", "both_absent", "unknown")))
    if r["fields"]:
        out.append("  differing fields: " + ", ".join(f"{k} {n}" for k, n in sorted(r["fields"].items())))
    out.append(f"  corrections after the close: {r['corrected']}")
    out.append(f"  1h reads of the pass: {rd.get('reads', 0)}, weight {rd.get('weight', 0)}; the collector held the "
               f"whole tail of {rd.get('would_serve', 0)}: weight that would have been saved {rd.get('would_save', 0)}"
               + (f" of the pass's {r['pass_weight']} ({100 * rd.get('would_save', 0) / r['pass_weight']:.1f} %)"
                  if r["pass_weight"] else "")
               + f"; of them, served different from REST: {rd.get('wrong', 0)}")
    if rd.get("served"):
        out.append(f"  SERVED by the collector (the switch on): {rd['served']} reads, weight {rd['served_weight']}")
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
