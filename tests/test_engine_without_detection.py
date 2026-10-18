"""THE ENGINE ALONE, LOT 6 (timeframe mandate §5): BTC's and ETH's candles are read only when a criterion names them —
never at a pass, nor at the re-reading of the markets with a live recommendation (`engine.recheck`), for a version
that compares nothing (the detection read them at every close, for Momentum)."""
from __future__ import annotations

from openinterests.research.strategies import engine
from tests.test_strategies_arming import BREAK, CONF
from tests.test_strategies_hourly_engine import exchange, put_in_service, root  # noqa: F401 — the fixture


def _seen(T, asked):
    read, contexts = exchange(T)

    def seen(coin, interval, start, end, pacer=None):
        asked.append(coin)
        return read(coin, interval, start, end, pacer)
    return seen, contexts


def test_no_comparator_is_read_for_a_version_that_compares_nothing(root):
    put_in_service(root)
    asked = []
    for T in (CONF, BREAK):
        read, contexts = _seen(T, asked)
        engine.pass_close(root, now_ms=T + 120_000, read=read, contexts=contexts, oi_at=lambda c, t: (None, None))
    assert engine.recommendations(root)
    #: THE RE-READING OF A LIVE RECOMMENDATION'S MARKET, none read by the pass
    after = (BREAK // engine.H4 + 1) * engine.H4
    read, contexts = _seen(after, asked)
    engine.recheck(root, now_ms=after + 120_000, read=read, contexts=contexts, oi_at=lambda c, t: (None, None))
    assert "AVAX" in asked and not {"BTC", "ETH"} & set(asked)
