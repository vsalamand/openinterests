"""THE EQUIVALENCE FIXTURES (mandate §8.1), written before the evaluator: the 32 recorded
rules-v3 detections (2026-10-02 12:00 → 2026-10-07 16:00 UTC), what the engine read and
what it recorded. Built by `scripts/strategies/momentum_fixtures.py`, provenance there."""
from __future__ import annotations

import datetime
import gzip
import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.market import candles as cd
from openinterests.ideas import pivot4h

HERE = Path(__file__).parent / "fixtures" / "strategies" / "momentum"
INPUTS = json.loads(gzip.open(HERE / "inputs.json.gz").read())
EXPECTED = json.loads(gzip.open(HERE / "expected.json.gz").read())
DAY, H4 = cd.INTERVAL_MS["1d"], pivot4h.FOUR_HOURS_MS
#: READ AT THE DETECTION AND NEVER RECORDED for an excluded contract: the part of the proof
#: that stays undemonstrated (mandate §8.1), named here before any evaluator.
UNRECORDED = ("open interest not rising", "Hyperliquid open-interest history missing",
              "funding above threshold", "funding extreme", "funding unknown")


def _k(row):
    return {"t": row[0], "o": D(row[1]), "h": D(row[2]), "l": D(row[3]), "c": D(row[4]), "v": D(row[5])}


def test_thirty_two_detections_their_version_by_their_instant_and_their_plans():
    dets = EXPECTED["detections"]
    assert len(dets) == 32 == len(INPUTS["detections"])
    assert [d["version"] for d in dets].count(4) == 2                  # 12:00 and 16:00 on 7 Oct
    plans = {p for d in dets for p in d["plans"]}
    assert plans == set(EXPECTED["plans"]) == set(INPUTS["plans"]) and len(plans) == 24


def test_no_forming_candle_is_an_input():
    last = max(d["signal_candle_ms"] for d in INPUTS["detections"])
    assert all(r[0] <= last for cs in INPUTS["candles"]["4h"].values() for r in cs)
    assert all(r[0] + DAY <= last + H4 for cs in INPUTS["candles"]["1d"].values() for r in cs)


def test_the_public_daily_candles_reproduce_every_cached_context_to_the_last_digit():
    n = 0
    for day, facts in EXPECTED["context"].items():
        day_ms = int(datetime.datetime.strptime(day[6:], "%Y-%m-%d")
                     .replace(tzinfo=datetime.timezone.utc).timestamp() * 1000) - DAY
        for coin, f in facts.items():
            if isinstance(f, str):
                continue
            got = pivot4h.daily_context([_k(r) for r in INPUTS["candles"]["1d"][coin] if r[0] <= day_ms])
            assert {k: str(v) for k, v in got.items() if k != "day_ms"} == \
                {k: v for k, v in f.items() if k != "day_ms"} and got["day_ms"] == f["day_ms"], (day, coin)
            n += 1
    assert n == 465


def test_the_undemonstrated_part_is_named_before_the_evaluator():
    """Excluded contracts whose first reason needs a read the record does not keep."""
    unrecorded = sorted((d["scan_id"], c) for d in EXPECTED["detections"]
                        for c, why in d["excluded"].items() if why in UNRECORDED)
    assert len(unrecorded) == 30
    reads = {d["scan_id"]: d["reads"] for d in INPUTS["detections"]}
    assert not any(c in reads[s] for s, c in unrecorded)
