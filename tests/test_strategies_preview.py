"""THE PREVIEW (mandate §1.4): AVAX, SUI and DOGE at the 12:00 UTC close of 7 Oct, read as the
engine read them — AVAX selected with the plan the engine issued (AVAX #24), SUI failing its
structure, DOGE its RSI — every verdict dated, the base version beside, nothing written."""
from __future__ import annotations

import gzip
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.strategies import momentum, preview

HERE = Path(__file__).parent / "fixtures" / "strategies" / "momentum"
INPUTS = json.loads(gzip.open(HERE / "inputs.json.gz").read())
DET = next(d for d in INPUTS["detections"] if d["scan_id"] == "h4-2026-10-07T12")
_k = lambda r: {"t": r[0], "o": D(r[1]), "h": D(r[2]), "l": D(r[3]), "c": D(r[4]), "v": D(r[5])}  # noqa: E731
NOW = DET["decision_ms"]
AVAX = DET["reads"]["AVAX"]
CTX = {"AVAX": (AVAX["oi_now"], AVAX["mark"], AVAX["mark"], AVAX["funding"], AVAX["day_notional"]),
       "SUI": ("70000000", "1.12", "1.12", "0.0000125", "26000000"),
       "DOGE": ("3000000000", "0.094", "0.094", "0.0000125", "20000000")}
READS = []


def read(coin, interval, start, end, pacer=None):
    READS.append((coin, interval))
    return [_k(r) for r in INPUTS["candles"]["1d" if interval == "1d" else "4h"][coin]]


def contexts(pacer=None, sizes=False):
    return {"t_ms": NOW, "ctx": CTX, "sizes": {c: INPUTS["sz_decimals"].get(c, 0) for c in CTX}}


def oi_at(coin, t):
    return ((D(AVAX["oi_d3"]), int(AVAX["oi_d3_at_ms"])) if coin == "AVAX" else None), None


def test_avax_selected_with_the_plan_the_engine_issued_sui_and_doge_not(tmp_path):
    out = preview.run(momentum.version(4), ["AVAX", "SUI", "DOGE"], root=tmp_path, now_ms=NOW,
                      base=momentum.version(3), capital={"base": "reference", "amount": "500", "at": "2026-10-02"},
                      read=read, contexts=contexts, oi_at=oi_at)
    rows = {r["coin"]: r for r in out["instruments"]}
    assert rows["AVAX"]["selected"] and rows["AVAX"]["passed"] == 9
    plan = rows["AVAX"]["plan"]
    assert (plan["buy_limit"], plan["initial_stop"], plan["target"]["price"], plan["size_ref"]) == \
        ("11.295", "10.933", "12.019", "13.81")                         # AVAX #24, as issued
    assert rows["SUI"]["first"] == "no confirmed structure (pivot high, then a higher low, price between)"
    assert rows["DOGE"]["first"] == "RSI out of band"
    assert rows["AVAX"]["base"] == {"selected": True, "first": None}
    assert out["instants"] == {"four_hours": NOW - NOW % (4 * 3_600_000), "daily": 1791331200000, "read": NOW}
    trend = next(v for v in rows["AVAX"]["verdicts"] if v["label"] == "Trend")
    assert (trend["state"], trend["at_ms"], trend["rule"]) == ("pass", 1791331200000, "close above EMA 50")
    assert not any(tmp_path.iterdir())                                  # a preview writes nothing


def test_more_than_ten_instruments_are_refused_before_any_read(tmp_path):
    READS.clear()
    with pytest.raises(ValueError, match="1 to 10"):
        preview.run(momentum.version(4), [f"C{i}" for i in range(11)], root=tmp_path, now_ms=NOW,
                    read=read, contexts=contexts)
    assert READS == []


def test_an_unlisted_instrument_is_undecidable_never_selected(tmp_path):
    out = preview.run(momentum.version(4), ["AVAX"], root=tmp_path, now_ms=NOW, read=read,
                      contexts=lambda pacer=None, sizes=False: {"t_ms": NOW, "ctx": {}}, oi_at=oi_at)
    row = out["instruments"][0]
    assert not row["selected"] and row["first"] == "Hyperliquid context unreadable" and row["plan"] is None


def test_the_readings_hold_no_forming_candle(tmp_path):
    """The 12:00 candle of 7 Oct is still forming at 12:00:09: no reading holds it."""
    rs, _instants, _ctx = preview.readings(["AVAX"], root=tmp_path, now_ms=NOW, read=read, contexts=contexts, oi_at=oi_at)
    r = rs["AVAX"]
    assert r.four_hours[-1]["t"] + preview.H4 <= NOW and r.daily[-1]["t"] + preview.DAY <= NOW
