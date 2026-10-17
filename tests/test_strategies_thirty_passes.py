"""PROOF 1 OF THE TIMEFRAME MANDATE — THIRTY HOURLY PASSES, THREE VERSIONS (§7): « Daily alone », « Daily → 1H » and
« 4H → 1H » in service together, on one simulated exchange, from the Daily close of 00:00 to 05:00 the next day.

- AVAX: the hand-derived Daily A–B–C (A 8.0, B 12.0, C 9.0) confirmed at 00:00, its 1h breakout closing at 05:00, then
  the next Daily candle closing 12.4 — above B, which no version writes as an invalidation;
- SOL: the same A–B–C on 4h candles, confirmed at 08:00; a 1h breakout closing at 08:00 — with the 4h, not eligible
  — and another at 11:00;
- every read serves, at each hour, a forming candle far above everything: never read.

Each unit reads its last closed candle; each version judges at its own closes alone; an entry is judged at the entry
closes strictly after the confirmation; one recommendation per configuration. The cycle's other rules — expiry at N
candles, invalidation under C, refusal then a new emission, the fill's consumption, Scan now — are proven on the
same scene by `test_strategies_hourly_engine`, `test_strategies_armed_markets`, `test_strategies_availability` and
`test_strategies_setup_invalidated`."""
from __future__ import annotations

import copy
from decimal import Decimal as D

from openinterests.research.momentum_breakout import candles as cd
from openinterests.research.momentum_breakout import record as rec
from openinterests.research.strategies import armed, engine
from tests.test_strategies_abc_any_unit import PAD, T0, series
from tests.test_strategies_armed_markets import FLAT
from tests.test_strategies_arming import BREAK, CONF, H, _k, b_doc, daily
from tests.test_strategies_configuration import crit
from tests.test_strategies_hourly_engine import hours, put_in_service, root  # noqa: F401 — the fixture

H4, DAY = engine.H4, engine.DAY
SOL_CONF = CONF + 2 * H4                                       # SOL's 4h C confirmed at 08:00


def sol_4h(T):
    """The hand's A–B–C on 4h candles, its candle 10 closing at 08:00, then flat at 11.0 and the forming one."""
    shift = SOL_CONF - (T0 + (PAD + 11) * H4)
    out = [dict(k, t=k["t"] + shift) for k in series(H4)]
    out = [_k(out[0]["t"] - i * H4, 10.5, 9.5, 10) for i in range(60, 0, -1)] + out     # history enough
    while out[-1]["t"] + H4 < T // H4 * H4 + H4:
        out.append(_k(out[-1]["t"] + H4, 11.2, 10.9, 11.0))
    out[-1] = _k(out[-1]["t"], 99, 1, 98)                  # forming
    return out


def flat_4h(T):
    out = [_k(t, 10.5, 9.5, 10) for t in range(CONF - 120 * H4, T // H4 * H4 + H4, H4)]
    out[-1] = _k(out[-1]["t"], 99, 1, 98)
    return out


class Exchange:
    def __init__(self, T):
        self.T = T

    def read(self, coin, interval, start, end, pacer=None):
        T = self.T
        if interval == "1d":
            if coin == "AVAX":
                return daily((12.6, 11.0, 12.4))           # its Daily of the next day: above B
            return FLAT + [_k(CONF, 10.5, 9.5, 10), _k(CONF + DAY, 99, 1, 98)]
        if interval == "4h":
            return sol_4h(T) if coin == "SOL" else flat_4h(T)
        if interval == "1h":
            return hours(T, (BREAK - H,) if coin == "AVAX" else (SOL_CONF - H, SOL_CONF + 2 * H))
        raise cd.Unavailable(interval)

    def contexts(self, pacer=None, sizes=False):
        return {"t_ms": self.T + 60_000, "ctx": {c: ("1", "11", "11", "0", "1000000000") for c in ("AVAX", "SOL")},
                "sizes": {"AVAX": 2, "SOL": 2}}


def versions():
    daily_alone = b_doc()
    daily_alone["selection"]["criteria"] = [crit("m.structure_abc", "1D", "setup")]
    daily_alone["result"]["composition"].update(entry={"kind": "confirmation", "max_over": "0.01"},
                                                after_fill={"kind": "hold"})
    four = copy.deepcopy(b_doc())
    four["selection"]["criteria"][0]["params"]["window"] = "4h"
    four["result"]["composition"]["configuration"]["timeframe"] = "4h"
    return {"daily": daily_alone, "daily-1h": b_doc(), "four-1h": four}


def test_thirty_hourly_passes_three_versions(root):
    for ident, d in versions().items():
        put_in_service(root, ident, d=d)
    judged = {}
    for T in range(CONF, CONF + 30 * H, H):
        x = Exchange(T)
        out = engine.pass_close(root, now_ms=T + 120_000, read=x.read, contexts=x.contexts,
                                oi_at=lambda c, t: (None, None))
        judged[(T - CONF) // H] = {s["id"]: s["judged"] for s in out["strategies"]}
    #: each version at its own closes: the Daily alone at 00:00 only, the 4H at the 4h closes, the 1H entries hourly
    assert [h for h, j in judged.items() if "daily" in j] == [0, 24]
    assert [h for h, j in judged.items() if j.get("four-1h") == "configuration"] == [0, 4, 8, 12, 16, 20, 24, 28]
    assert [h for h, j in judged.items() if j.get("daily-1h") == "configuration"] == [0, 24]
    issued = {(r["strategy"]["id"], r["instrument"]): r for r in engine.recommendations(root)}
    assert sorted(issued) == [("daily", "AVAX"), ("daily-1h", "AVAX"), ("four-1h", "SOL")]
    a, b, c = issued[("daily", "AVAX")], issued[("daily-1h", "AVAX")], issued[("four-1h", "SOL")]
    #: at the confirmation: the Daily close of 00:00; the first 1h close above the high after it: 05:00
    assert (a["close"], a["configuration"]["confirmed_ms"], a["configuration"]["entry_ms"]) == (rec.iso(CONF), CONF, CONF)
    assert (b["close"], b["configuration"]["confirmed_ms"]) == (rec.iso(BREAK), CONF)
    #: the 1h closing with SOL's 4h at 08:00 is not eligible; the one of 11:00 is
    assert (c["close"], c["configuration"]["confirmed_ms"], c["configuration"]["timeframe"]) == (
        rec.iso(SOL_CONF + 3 * H), SOL_CONF, "4h")
    #: the forming candle — a close of 98 at every hour — never read: no entry at its price
    assert {D(r["entry"]["reference_price"]) for r in issued.values()} == {D("11.3"), D("11.6")} | {D("11.1")}
    #: the next Daily close above B invalidates nothing no version writes
    assert not [e for e in armed.cycle(root) if e["event"] == "invalidated"]
    assert not [e for r in engine.recommendations(root) for e in r["events"] if e["kind"] == "setup_invalidated"]
