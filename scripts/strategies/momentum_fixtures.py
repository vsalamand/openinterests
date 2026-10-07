"""THE RECORDED INPUTS AND ANSWERS OF THE RULES-v3 DETECTIONS — the equivalence fixtures
of the Strategy Editor (mandate §8.1), built BEFORE the evaluator.

Provenance (2026-10-07):
- `recorded`: the VPS's `scans/scan-h4-*.json`, `context/daily-*.json`, `plans/` and the
  5-minute captures `asset-ctx-*.jsonl.gz`, copied read-only (tar over SSH) to this Mac;
  the open interest at t − 72 h and t − 24 h computed here by the engine's own
  `capture.open_interest_at` / `capture.value_at` on that copy;
- `candles`: Hyperliquid's public 4h and Daily candles, closed only, read from this Mac;
- `szd`: Hyperliquid's public `meta` (size decimals of the planned contracts).

Writes `inputs.json.gz` (what the engine read) and `expected.json.gz` (what it
recorded: exclusions, ranking, context facts, plans and their numbers) under
`tests/fixtures/strategies/momentum/`.

    python scripts/strategies/momentum_fixtures.py RECORDED.json CANDLES.json SZD.json
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "strategies" / "momentum"
#: v4 from the 12:00 UTC detection of 2026-10-07 (Vincent: « v3 avant, v4 aujourd'hui »).
V4_FROM_MS = 1791374400000
LIQUIDITY = "24 h volume ≤ $5 M"
#: THE CANDIDATES' READS AS RECORDED — the open interest 72 h before included: a capture
#: file rotated since cannot give it again.
READS = ("mark", "oi_now", "funding", "day_notional", "oi_d3", "oi_d3_at_ms")
PLAN_NUMBERS = ("initial_stop", "size_ref", "risk_ref_usd", "reference_capital_usd")


def build(recorded: dict, candles: dict, szd: dict) -> tuple:
    dets = sorted(recorded["detections"], key=lambda r: r["decision_ms"])
    issued_at = {pid: f["scan_at"] for pid, f in recorded["plans"].items()}
    inputs = {"v4_from_ms": V4_FROM_MS, "sz_decimals": szd, "candles": candles,
              "detections": [], "plans": {}}
    expected = {"context": recorded["context"], "detections": [], "plans": {}}
    for r in dets:
        judged = {c: why for c, why in r["excluded"].items() if why != LIQUIDITY}
        liquid = sorted(set(judged) | {c["coin"] for c in r["candidates"]} | set(r["planned_before"]))
        at = r["decision_ms"]
        inputs["detections"].append({
            "scan_id": r["scan_id"], "decision_ms": at, "signal_candle_ms": r["signal_candle_ms"],
            "liquid": liquid,
            "reads": {c["coin"]: {k: str(c[k]) for k in READS} for c in r["candidates"]},
            "withheld": r.get("withheld") or {},
            "oi_d3": recorded["oi_d3"].get(r["scan_id"], {}),
            "oi_d1": recorded["oi_d1"].get(r["scan_id"], {}),
            #: THE STRUCTURES ALREADY PLANNED when it read: one plan per structure
            "plans_before": sorted(p for p, t in issued_at.items() if _ms(t) < at)})
        expected["detections"].append({
            "scan_id": r["scan_id"], "version": 4 if at >= V4_FROM_MS else 3,
            "excluded": judged, "planned_before": r["planned_before"],
            "candidates": [{"coin": c["coin"], "rank": c["rank"], "state": c["state"]}
                           for c in r["candidates"]],
            "plans": sorted(p for p, f in recorded["plans"].items() if f["scan_id"] == r["scan_id"])})
    for pid, f in recorded["plans"].items():
        inputs["plans"][pid] = {"capital": {"reference_usd": f["reference_capital_usd"],
                                            "set_at": f["reference_capital_set_at"]},
                                "reference_fee": f["reference_fee"]}
        t, w = f["target"], f["entry_window"]
        expected["plans"][pid] = {
            "instrument": f["instrument"], "scan_id": f["scan_id"], "plan_price": f["entry"]["price"],
            "buy_limit": w["max_price"], "limit_basis": w["max_basis"],
            **{k: f[k] for k in PLAN_NUMBERS},
            "target": {k: t[k] for k in ("price", "kind", "level_at", "source", "r_from_plan")}}
    return inputs, expected


def _ms(iso: str) -> int:
    from openinterests.research.momentum_breakout import record
    return record.ms(iso)


def write(inputs: dict, expected: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in (("inputs", inputs), ("expected", expected)):
        raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        with gzip.GzipFile(OUT / f"{name}.json.gz", "wb", mtime=0) as f:
            f.write(raw)


if __name__ == "__main__":
    rec, cs, sz = (json.loads(Path(p).read_text()) for p in sys.argv[1:4])
    write(*build(rec, cs, sz))
