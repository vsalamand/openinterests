"""THE CANDLES OF EVERY MARKET WITH AN OPEN RECOMMENDATION OR POSITION ARE KEPT (bug family of 2026-10-13: the
4h candles a recommendation's page draws and reads « Now » on were written by Momentum's detection alone, so IO —
a Ttttt market Momentum stopped reading — stayed at 13 Oct 00:00 UTC on the VPS). At each close the strategies
engine keeps the closed 4h candles of each market whose recommendation is open, or filled and not exited: from
its own reads when it read the market, else one bounded read; a market whose read fails keeps its former file,
never a fabricated one."""
from __future__ import annotations

import json
from decimal import Decimal as D

from openinterests.research.momentum_breakout import chart
from openinterests.research.strategies import engine, store
from tests.account_scene import mine

H4 = engine.H4
NOW = 1791892800000 + 60_000                      # 13 Oct 12:01 UTC
CLOSE = NOW // H4 * H4


def _rec(root, coin, *, status="open", until=CLOSE + 10 * H4, events=()):
    d = root / engine.DIR
    d.mkdir(parents=True, exist_ok=True)
    rid = f"ttttt--{coin}-1"
    (d / f"{rid}.json").write_text(json.dumps({"schema": engine.SCHEMA, "id": rid, "instrument": coin,
                                               "status": status, "valid_until_ms": until}))
    if events:
        (mine(root) / engine.DIR / f"{rid}.events.jsonl").parent.mkdir(exist_ok=True)
        (mine(root) / engine.DIR / f"{rid}.events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))


def _candles(n=60):
    return [{"t": CLOSE - (n - i) * H4, "o": D(1), "h": D(2), "l": D("0.5"), "c": D(1)} for i in range(n)] + [
        {"t": CLOSE, "o": D(1), "h": D(9), "l": D(1), "c": D(9)}]              # the candle still forming


def test_an_open_recommendation_s_market_gets_its_candles_without_an_active_strategy(tmp_path):
    store.seed(tmp_path)
    _rec(tmp_path, "IO")
    asked = []

    def read(coin, interval, start, end, pacer=None):
        asked.append((coin, interval))
        return _candles()
    engine.pass_close(tmp_path, now_ms=NOW, read=read, contexts=lambda **k: {"ctx": {}, "t_ms": NOW})
    kept = chart.load_candles(tmp_path, "IO")
    assert asked == [("IO", "4h")]
    assert kept[-1]["t"] == CLOSE - H4 and all(k["t"] + H4 <= CLOSE for k in kept)    # closed ones only


def test_only_open_or_running_recommendations_and_a_read_already_made_is_used(tmp_path):
    _rec(tmp_path, "IO")
    _rec(tmp_path, "INJ", until=CLOSE - H4, events=[{"kind": "filled"}])                 # a trade running
    _rec(tmp_path, "ETH", status="expired", until=CLOSE - H4)
    _rec(tmp_path, "WLD", until=CLOSE - H4, events=[{"kind": "filled"}, {"kind": "exit"}])
    asked = []

    def read(coin, interval, start, end, pacer=None):
        asked.append(coin)
        return _candles()
    engine.keep_candles(tmp_path, now_ms=NOW, read=read, have={"IO": _candles()[:-1]})
    assert asked == ["INJ"]
    assert {p.name for p in (tmp_path / chart.CANDLES_DIR).iterdir()} == {"IO.json.gz", "INJ.json.gz"}


def test_a_failed_read_keeps_the_former_file(tmp_path):
    _rec(tmp_path, "IO")
    chart.save_candles(tmp_path, {"IO": _candles()[:5]}, close_ms=CLOSE - 50 * H4)

    def read(*a, **k):
        raise OSError("down")
    engine.keep_candles(tmp_path, now_ms=NOW, read=read)
    assert len(chart.load_candles(tmp_path, "IO")) == 5
