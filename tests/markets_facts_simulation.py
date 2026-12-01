"""A TIMED SIMULATION OF MARKETS' FACTS PASSES (review of 2026-11-03): the real pass (`markets_facts.run`), its kept
candles, the engine's Daily cache (`daily_cache.reader`), the yield to the engine (`yielding`) and Markets' own judgment
of freshness (`columns._facts_of`); only time and the reads' cost are simulated — each Hyperliquid read costs its weight
(`candles.weight`) at the rate measured on the VPS, the engine reads at :02 for its longest measured pass."""
from __future__ import annotations

import re
from decimal import Decimal as D
from pathlib import Path

from openinterests.market import candles as cd
from openinterests.app import columns
from openinterests.market import daily_cache
from openinterests.market import markets_facts as mf

H, MIN, DAY = 3_600_000, 60_000, 86_400_000
#: MEASURED ON THE VPS, 2026-11-02 → 03: the pass's rate under its ceiling, and the engine's longest read
RATE_PER_MIN = 536
ENGINE_FROM_MIN, ENGINE_FOR_MIN = 2, 8.2
#: THE PASS WAITS A MINUTE AFTER THE ENGINE'S LAST READ (`engine_reading`)
ENGINE_WAIT_MIN = 1
ROOT = Path(__file__).resolve().parents[1]


def deadline_ms() -> int:
    src = (ROOT / "scripts" / "machine" / "markets_facts.py").read_text()
    closing = int(re.search(r"^CLOSING_S = (\d+)$", src, re.M).group(1))
    return int(eval(re.search(r"^DEADLINE_S = (.+)$", src, re.M).group(1), {"CLOSING_S": closing}) * 1000)


def _rows(interval, start, now):
    step = cd.INTERVAL_MS[interval]
    first = -(-start // step) * step
    out = []
    for t in range(first, now // step * step, step):
        if t + step > now:
            break
        k = t // step
        c = D(100 + k % 17)
        out.append({"t": t, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": D(10 + k % 7)})
    return out


class Sim:
    def __init__(self, root, coins):
        self.root, self.coins, self.t, self.free = root, coins, 0, False
        self.publications = []

    def read(self, coin, interval, start, now, **_k):
        rows = _rows(interval, start, now)
        if not self.free:
            self.t += int(cd.weight(len(rows)) * MIN / RATE_PER_MIN)
        return rows

    def busy(self) -> bool:
        m = (self.t % H) / MIN
        return not self.free and ENGINE_FROM_MIN <= m < ENGINE_FROM_MIN + ENGINE_FOR_MIN + ENGINE_WAIT_MIN

    def sleep(self, s):
        self.t += int(s * 1000)

    def one_pass(self, start, *, free=False):
        self.t, self.free = max(self.t, start), free
        stop = lambda: not self.free and self.t - start > deadline_ms()          # noqa: E731
        read = mf.yielding(self.read, busy=self.busy, sleep=self.sleep, stop=stop)
        return mf.run(self.root, self.coins, now_ms=start, read=read, daily_read=daily_cache.reader(self.root, read),
                      spot_rows=lambda *a: {}, perps_rows=lambda *a: {}, stop=stop, clock=lambda: self.t)

    def margin_min(self) -> float:
        """The least time, in minutes, between a market's republication and the expiry of what it replaced."""
        least, last = None, {}
        for t, at in self.publications:
            for c, a in at.items():
                if c in last and a != last[c]:
                    m = (last[c] + mf.FRESH_MS - t) / MIN
                    least = m if least is None else min(least, m)
                last[c] = a
        return least

    def unseen(self, minute_ms) -> list:
        """The markets Markets shows no fact for at `minute_ms`, judging the last publication made by then."""
        pubs = [at for t, at in self.publications if t <= minute_ms]
        at = pubs[-1] if pubs else {}
        extra = {"at": at, "markets": {c: {"rsi": {"1h": "1"}} for c in at}}
        return [c for c in self.coins if not columns._facts_of(extra, {"t_ms": minute_ms}, c)]


def night(tmp_path, monkeypatch, *, week_old=False, n=346, deadline=None):
    """23:20, 00:20 (1h, 4h, 12h and Daily close together), 01:20, 02:20; returns the simulation."""
    coins = [f"C{i:03d}" for i in range(n)]
    sim = Sim(tmp_path, coins)
    if deadline is not None:
        monkeypatch.setattr(__import__(__name__, fromlist=["x"]), "deadline_ms", lambda: deadline)
    monkeypatch.setattr(mf, "facts_of", lambda r, perps, *_a: ({"rsi": {"1h": "1"}}, {}))
    real = mf.os.replace

    def spy(src, dst):
        real(src, dst)
        if str(dst).endswith(mf.FILE):
            sim.publications.append((sim.t, dict(mf.load(tmp_path)["at"])))
    monkeypatch.setattr(mf.os, "replace", spy)
    midnight = 1_793_664_000_000 // DAY * DAY
    sim.one_pass(midnight - 2 * H + 20 * MIN, free=True)                  # the caches warm, the night before
    sim.one_pass(midnight - H + 20 * MIN)
    if week_old:
        for c in coins:
            for iv in ("1h", "4h", "12h"):
                doc = mf._load(tmp_path, c, iv)
                mf._save(tmp_path, c, iv, doc["rows"], doc["full_ms"] - mf.REFRESH_MS)
            kept = daily_cache._load(tmp_path, c)
            daily_cache._save(tmp_path, c, from_day=kept["from_day"], to_day=kept["to_day"],
                              full_day=kept["full_day"] - daily_cache.REFRESH_DAYS, rows=kept["rows"])
    out = {}
    for h in (0, 1, 2):
        doc = sim.one_pass(midnight + h * H + 20 * MIN)
        out[h] = {"valued": sum(1 for t in doc["at"].values() if t >= midnight + h * H + 20 * MIN),
                  "ended": (sim.t - midnight) / MIN}
    sim.result = out
    sim.midnight = midnight
    return sim
