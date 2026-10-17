"""DATA AVAILABILITY AND CAPACITY, LOT 5c (timeframe mandate §3.1, §4; proofs 2 and 8): on the hand-derived scene of
`test_strategies_arming` (AVAX's Daily A–B–C confirmed at 00:00, its 1h breakout closing at 05:00) beside two
markets with no structure —

- a candle a judgment needs, not served: that market UNDECIDABLE and named, the others judged in the same pass;
  read again twice, 30 s apart, within the pass — issued there once it is served;
- still undecidable: judged again at the next pass while its close is the last of its unit, under the same
  identity; « superseded » once a newer close exists — never judged late;
- no wait for the universe, and no BTC or ETH read without a criterion that names them;
- the read weight of an hour where only the entry's unit closed: the armed markets alone, the Daily from the day's
  cache."""
from __future__ import annotations

import json

from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.momentum_breakout import record as rec
from openinterests.research.strategies import armed, daily_cache, engine, momentum, store
from tests.test_strategies_armed_markets import FLAT
from tests.test_strategies_arming import BREAK, CONF, H, b_doc, daily
from tests.test_strategies_hourly_engine import hours, put_in_service, root  # noqa: F401 — the fixture

COINS = ("AVAX", "SOL", "DOGE")


class Exchange:
    """Hyperliquid, simulated at the hour `T`: AVAX's scene, flat Daily candles elsewhere; `late` {(coin, interval):
    reads} — the first reads of these miss their last closed candle."""

    def __init__(self, T, late=None, coins=COINS):
        self.T, self.late, self.coins, self.reads = T, dict(late or {}), coins, []

    def read(self, coin, interval, start, end, pacer=None):
        self.reads.append((coin, interval, start, end))
        if interval == "1d":
            got = daily() if coin == "AVAX" else FLAT
        elif interval == "1h":
            got = hours(self.T)
        else:
            raise cd.Unavailable("4h candles not served")
        if self.late.get((coin, interval), 0) > 0:
            self.late[(coin, interval)] -= 1
            step = cd.INTERVAL_MS[interval]
            got = [k for k in got if k["t"] + step < self.T // step * step or k["t"] + step > self.T]
        return got

    def contexts(self, pacer=None, sizes=False):
        return {"t_ms": self.T + 60_000, "ctx": {c: ("1", "11", "11", "0", "1000000000") for c in self.coins},
                "sizes": {c: 2 for c in self.coins}}


def seeded(p):
    store.seed(p)
    (p / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": "2026-09-01T00:00:00.000Z"}))
    store.deactivate(p, momentum.ID, now="2026-09-01T00:00:00.000Z")
    return p


def pass_at(root, x: Exchange, sleep=None, read=None):
    return engine.pass_close(root, now_ms=x.T + 120_000, read=read or x.read, contexts=x.contexts,
                             oi_at=lambda c, t: (None, None), sleep=sleep)


def test_a_1h_candle_not_served_names_its_market_the_others_judged_then_read_again_in_the_pass(root):
    put_in_service(root)
    pass_at(root, Exchange(CONF))
    slept, x = [], Exchange(BREAK, {("AVAX", "1h"): 3})
    out = pass_at(root, x, sleep=slept.append)
    assert slept == [30, 30] and out["issued"] == 0
    assert out["not_issued"]["pullback"] == {"AVAX": "1H candle closed 05:00 not served"}
    assert {c for c, iv, *_ in x.reads if iv == "1h"} == {"AVAX"}       # SOL and DOGE: not armed, not read
    slept, x = [], Exchange(BREAK, {("AVAX", "1h"): 1})
    root2 = seeded(root / "again")
    put_in_service(root2)
    pass_at(root2, Exchange(CONF))
    out = pass_at(root2, x, sleep=slept.append)
    assert slept == [30] and out["issued"] == 1 and out["not_issued"]["pullback"] == {}


def test_judged_again_while_its_close_is_the_last_then_superseded(root):
    put_in_service(root)
    #: the Daily of 00:00 not served at 00:00 nor at 01:00: AVAX waits; served at 02:00, judged and armed then
    pass_at(root, Exchange(CONF, {("AVAX", "1d"): 9}))
    assert armed.pending(root, b_doc() | {"id": "pullback", "version": 1}, CONF + H) == ["AVAX"]
    pass_at(root, Exchange(CONF + H, {("AVAX", "1d"): 9}))
    pass_at(root, Exchange(CONF + 2 * H))
    assert [(e["coin"], e["event"], e["close_ms"]) for e in armed.cycle(root)] == [("AVAX", "armed", CONF + 2 * H)]
    #: the 1h of 05:00 not served at 05:00: never issued late at 06:00 — superseded
    pass_at(root, Exchange(BREAK, {("AVAX", "1h"): 9}))
    out = pass_at(root, Exchange(BREAK + H))
    assert out["issued"] == 0 and engine.recommendations(root) == []
    last = armed.cycle(root)[-1]
    assert (last["coin"], last["event"], last["why"]) == ("AVAX", "superseded", f"1H close {rec.iso(BREAK)} judged never: superseded")


def test_no_btc_read_without_a_criterion_that_names_it(root):
    put_in_service(root)
    x = Exchange(CONF)
    pass_at(root, x)
    assert not {c for c, *_ in x.reads} & {"BTC", "ETH"}
    rs = b_doc()
    rs["selection"]["criteria"].append({"element": "daily.relative_strength_7d", "params": {"vs": "BTC or ETH"},
                                        "comparison": "outperforms", "values": [], "role": "context"})
    root2 = seeded(root / "rs")
    put_in_service(root2, "strong", d=rs)
    x = Exchange(CONF)
    pass_at(root2, x)
    assert {"BTC", "ETH"} <= {c for c, *_ in x.reads}


def test_an_entry_hour_reads_the_armed_markets_alone_the_daily_from_the_day_s_cache(root):
    """Proof 8: the weight an hour of a Daily → 1H version spends, the network's alone (the day's Daily candles
    kept, `daily_cache`): one market armed out of three — at most 60 a market, nothing for the others."""
    put_in_service(root)
    spent = []

    def network(x):
        def read(coin, interval, start, end, pacer=None):
            spent.append((coin, interval, cd.weight(max(0, (end - start) // cd.INTERVAL_MS[interval] + 1))))
            return x.read(coin, interval, start, end)
        return daily_cache.reader(root, read)
    x = Exchange(CONF)
    pass_at(root, x, read=network(x))
    spent.clear()
    for T in range(CONF + H, BREAK + H, H):
        x = Exchange(T)
        pass_at(root, x, read=network(x))
    hours_ = (BREAK - CONF) // H
    assert {c for c, *_ in spent} == {"AVAX"} and not [s for s in spent if s[1] == "1d"]
    assert sum(w for *_, w in spent) <= 60 * hours_, spent
