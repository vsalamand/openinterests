"""THE SAME VERDICTS ON THE SAME DATA (Vincent, 2026-10-15): the engine's passes over a day boundary — the seven 4h
closes from 6 Oct 12:00 to 7 Oct 12:00 UTC, on the recorded candles of the 7 Oct close — with Momentum v6 and the
eleven configurations active, run once reading every candle and once through the kept Daily candles: after every
pass, every file the engine wrote is the same, byte for byte. The Daily reads drop to one per market a day."""
from __future__ import annotations

import collections
import json
import shutil
import sys
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import candles as cd
from openinterests.market import daily_cache
from openinterests.research.strategies import engine, store
from tests.momentum_register import in_service
from tests.test_strategies_preview import CTX, INPUTS, NOW, _k, oi_at
from tests.profile_scene import allocated_at as _allocated_at

REPO = Path(__file__).resolve().parents[1]
H4, DAY = engine.H4, engine.DAY
#: the markets with both Daily and 4h candles recorded: a 24h volume over every floor, the mark their last close
MARKETS = sorted(set(INPUTS["candles"]["1d"]) & set(INPUTS["candles"]["4h"]))
CLOSES = [NOW // H4 * H4 - k * H4 for k in range(6, -1, -1)]          # 6 Oct 12:00 → 7 Oct 12:00
T = "2026-09-20T00:00:00.000Z"


class Venue:
    """`candleSnapshot` as Hyperliquid serves it (every candle whose period meets [start, end]) and `candles.read`
    keeps it (the closed ones), from the recorded candles; each read and its weight counted."""

    def __init__(self):
        self.reads = []

    def read(self, coin, interval, start, now, *, pacer=None):
        step = cd.INTERVAL_MS[interval]
        rows = INPUTS["candles"]["1d" if interval == "1d" else "4h"].get(coin)
        if rows is None or interval not in ("1d", "4h"):
            raise cd.Unavailable(f"{coin} {interval} not served")
        self.reads.append((coin, interval, cd.weight(max(0, (now - start) // step + 1)), (now - start) // step))
        return [_k(r) for r in rows if r[0] + step > start // step * step and r[0] + step - 1 < now]


def contexts_at(now):
    def contexts(pacer=None, sizes=False):
        ctx = {c: (CTX[c] if c in CTX else ("1000000", str(INPUTS["candles"]["4h"][c][-1][4]),
                                             str(INPUTS["candles"]["4h"][c][-1][4]), "0.0000125", "90000000"))
               for c in MARKETS}
        return {"t_ms": now, "ctx": ctx, "sizes": {c: INPUTS["sz_decimals"].get(c, 2) for c in ctx}}
    return contexts


def _root(path):
    sys.path.insert(0, str(REPO / "scripts" / "machine"))
    import seed_strategy_drafts
    path.mkdir(parents=True)
    _allocated_at(path, "500", "2026-09-02T10:00:00.000Z")
    #: Momentum's versions and its v6 in service, the register's first line (timeframe mandate §5, lot 6)
    store.seed(path)
    in_service(path)
    seed_strategy_drafts.seed(path, now=T)
    for f in sorted((REPO / "docs" / "strategies" / "configs").glob("*.json")):
        ident = json.loads(f.read_text())["id"]
        store.save(path, ident, now=T)
        store.activate(path, ident, now=T)
    return path


def _written(root) -> dict:
    """Every file the engine wrote — a gzip file by its content (its header dates the writing)."""
    import gzip
    return {str(p.relative_to(root)): (gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file() and daily_cache.DIR not in p.parts}


def test_the_engine_writes_the_same_bytes_with_the_daily_candles_kept(tmp_path):
    plain, kept = _root(tmp_path / "plain"), _root(tmp_path / "kept")
    assert len(store.running(plain)) == 12
    a, b = Venue(), Venue()
    daily = collections.defaultdict(list)
    for close in CLOSES:
        now = close + 2 * 60_000 + 7_000
        engine.pass_close(plain, now_ms=now, read=a.read, contexts=contexts_at(now), oi_at=oi_at)
        before = len(b.reads)
        engine.pass_close(kept, now_ms=now, read=daily_cache.reader(kept, b.read), contexts=contexts_at(now), oi_at=oi_at)
        daily[close] = [(now // DAY, c, span) for c, iv, _w, span in b.reads[before:] if iv == "1d"]
        assert _written(kept) == _written(plain), close
    assert sum(r["status"] == "open" for r in engine.recommendations(kept)) >= 1     # something was issued
    first, boundary = CLOSES[0], NOW // DAY * DAY
    #: the first pass reads every market's Daily candles; the next day's first, a tail each (`TAIL_DAYS`); otherwise
    #: only the full history of a market selected for the first time, once — never the same window twice in a day
    assert {c for _d, c, span in daily[first] if span < 3000} == set(MARKETS)
    later = [r for c in CLOSES[1:] for r in daily[c]]
    assert len(later) == len(set((day, coin, span) for day, coin, span in later))
    assert all(span == 3000 for c in CLOSES[1:] if c != boundary for _d, _coin, span in daily[c])
    tails = [r for r in daily[boundary] if r[2] < 3000]
    assert len(tails) == len(MARKETS) and all(span <= daily_cache.TAIL_DAYS for _d, _c, span in tails)
    weight_plain = sum(r[2] for r in a.reads)
    weight_kept = sum(r[2] for r in b.reads)
    assert weight_kept < weight_plain * 0.75, (weight_kept, weight_plain)
