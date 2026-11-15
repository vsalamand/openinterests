"""A MARKET'S CANDLES SAVED IN ONE WRITE (examining why the fast lane passed its target, 2026-11-15): `json.dump` into a
gzip text file wrote each token apart — 26 million writes in one test of the heavy hour, about half of its 35 s, and
the same on the VPS's facts pass. The text is the same; it is written once."""
from __future__ import annotations

import gzip
import json

from openinterests.research.strategies import markets_facts


def test_a_market_s_candles_are_written_once_and_read_back_the_same(tmp_path, monkeypatch):
    rows = [{"t": 1_700_000_000_000 + i * 3_600_000, "o": "1.5", "h": "1.6", "l": "1.4", "c": "1.55", "v": "10"}
            for i in range(200)]
    writes = []
    real = gzip.open

    def counting(*a, **k):
        f = real(*a, **k)
        w = f.write
        f.write = lambda s: (writes.append(len(s)), w(s))[1]
        return f
    monkeypatch.setattr(markets_facts.gzip, "open", counting)
    markets_facts._save(tmp_path, "BTC", "1h", rows, full_ms=123)
    assert len(writes) == 1
    doc = json.loads(gzip.decompress(markets_facts._path(tmp_path, "BTC", "1h").read_bytes()))
    assert doc["full_ms"] == 123 and doc["rows"][-1]["c"] == "1.55" and len(doc["rows"]) == min(200, markets_facts.keep("1h"))
