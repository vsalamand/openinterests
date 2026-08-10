#!/usr/bin/env python3
"""Intraday-2.2 VETO replay — one pass per trigger, veto only.

Doctrine (Vincent, 2026-08-09; docs/RULESET.md reading rules): a replay
can KILL a family — heavy loss, leak, arithmetic — but cannot certify a
thin edge (±0.4R CI at n=20). This pass exists so the lab never journals
a family the tape already refutes; nobody needs to PASS anything, and no
number below is a launch argument.

Veto line, pre-registered before the run: a trigger at mean NET
< −0.15R with N ≥ 20 pooled setups is vetoed (frozen out of the lab
like T2); anything else journals forward. The null arm replays alongside
as the zero line.

Runs on the VPS (the 200d 5m cache lives there):
  PYTHONPATH=src ./.venv/bin/python analysis/veto22.py --days 200
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from intraday_gate import COST_RT_PCT, fetch_binance_5m, load_days  # noqa: E402
from openinterests.intraday import session as S                     # noqa: E402
from openinterests.intraday.context import build_states21           # noqa: E402
from openinterests.intraday.detect22 import (                       # noqa: E402
    detect_t1_sweep, detect_t2_absorption, detect_t3_capitulation,
    detect_t4_pullback, null_setup)
from openinterests.intraday.replay import walk                      # noqa: E402

VETO_NET_R = -0.15
VETO_N_MIN = 20
UNMANAGED = {"be_r": None, "scratch_h": None}

#: One veto pass per trigger, at its frozen params. T1 and T3 had
#: theirs on 2026-08-09 (T1 vetoed); re-running a family never reopens
#: its verdict — the pass of record is the FIRST.
DETECTORS = {"t1_sweep": detect_t1_sweep,
             "t2_absorption": detect_t2_absorption,
             "t3_capitulation": detect_t3_capitulation,
             "t4_pullback": detect_t4_pullback}


def replay22(days: dict, states: dict, families: list) -> list:
    rows = []
    for day, st in sorted(states.items()):
        candles = days[day]
        tape = candles + (days.get(day + S.DAY_S) or [])
        setups = [s for fam in families
                  for s in DETECTORS[fam](candles, st)]
        null = null_setup(day, "BTC", candles)
        if null:
            setups.append(null)
        for s in setups:
            res = walk(s, tape, s["expiry_ts"], mgmt=UNMANAGED)
            if res is None:
                continue   # open at the cache edge: not evidence
            stop_pct = abs(s["entry"] - s["stop"]) / s["entry"] * 100
            rows.append({"day": day, "family": s["family"],
                         "regime": st.get("regime_prior"),
                         "gross": res["r_gross"],
                         "net": res["r_gross"] - COST_RT_PCT / stop_pct,
                         "kind": res["exit_kind"]})
    return rows


def _fmt(rs: list) -> str:
    if not rs:
        return "n=0"
    wins = sum(1 for r in rs if r > 0)
    return (f"n={len(rs)} · mean {statistics.mean(rs):+.3f}R · "
            f"median {statistics.median(rs):+.3f}R · "
            f"win {100 * wins // len(rs)}%")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=200)
    ap.add_argument("--families", default="t1_sweep,t3_capitulation",
                    help="comma-separated family list (see DETECTORS)")
    args = ap.parse_args()
    families = [f.strip() for f in args.families.split(",") if f.strip()]
    cache = Path("data/binance_5m.jsonl")
    n = fetch_binance_5m(args.days, cache)
    print(f"cache: +{n} candles -> {cache}")
    days = load_days(cache)
    states = build_states21(days)
    keys = sorted(states)
    print(f"# Intraday-2.2 veto replay — {len(keys)} weekday sessions "
          f"({time.strftime('%Y-%m-%d', time.gmtime(keys[0]))} → "
          f"{time.strftime('%Y-%m-%d', time.gmtime(keys[-1]))}) · "
          f"BTC · unmanaged · friction {COST_RT_PCT}% RT / stop%")
    print(f"Veto line (pre-registered): mean net < {VETO_NET_R}R "
          f"at n >= {VETO_N_MIN} -> the trigger is frozen out.\n")
    rows = replay22(days, states, families)
    for fam in families + ["null"]:
        sub = [r for r in rows if r["family"] == fam]
        nets = [r["net"] for r in sub]
        print(f"## {fam}")
        print(f"- net   {_fmt(nets)}")
        print(f"- gross {_fmt([r['gross'] for r in sub])}")
        kinds: dict = {}
        for r in sub:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        if kinds:
            print("- exits: " + ", ".join(
                f"{k} {v}" for k, v in sorted(kinds.items())))
        for reg in ("trending", "ranging", None):
            sr = [r["net"] for r in sub if r["regime"] == reg]
            if sr:
                print(f"    prior-regime {reg or 'unlabeled'}: {_fmt(sr)}")
        if fam != "null":
            vetoed = (len(nets) >= VETO_N_MIN
                      and statistics.mean(nets) < VETO_NET_R)
            print(f"- VERDICT: {'VETOED' if vetoed else 'not vetoed'} "
                  "(a non-veto proves nothing — the lab measures forward)")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
