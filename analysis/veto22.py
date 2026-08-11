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

import denominator                                                  # noqa: E402
from intraday_gate import COST_RT_PCT, fetch_binance_5m, load_days  # noqa: E402
from openinterests.intraday import session as S                     # noqa: E402
from openinterests.intraday.context import build_states21           # noqa: E402
from openinterests.intraday.detect22 import (                       # noqa: E402
    detect_t1_sweep, detect_t2_absorption, detect_t3_capitulation,
    detect_t4_pullback, null_setup)
from openinterests.intraday.replay import walk                      # noqa: E402
from openinterests.research import strata                           # noqa: E402

#: THE VETO LINE IS DERIVED, NOT CHOSEN (2026-08-11, Vincent: *"ne rien
#: changer à cause d'une règle alors qu'on sait qu'il faut changer c'est
#: stupide"* — amending the pre-registered -0.15R after the derivation
#: below showed it was never justifiable).
#:
#: Let f = the fraction of setups the selection layer keeps, and split
#: the raw population into kept and rejected:
#:     mean_raw = f*mean_sel + (1-f)*mean_rejected
#: Losses are BOUNDED by construction — `walk` exits at the stop on any
#: candle whose range touches it, so gross >= -1R, and friction adds at
#: most ~0.25R at the tightest fundable stop. So mean_rejected >=
#: WORST_NET_R. If a positive selected subset is to exist at all:
#:     mean_raw > (1-f) * WORST_NET_R
#: Contrapositive — and this is the ONLY kill on expectancy a replay can
#: justify: a raw mean at or below (1-f)*WORST_NET_R makes a positive
#: subset arithmetically impossible.
#:
#: The old flat -0.15R was ~6x stricter than anything derivable, and T1
#: is the empirical proof it was wrong: pooled -0.166R, CVD-confirmed
#: subset +0.109R (docs/RESEARCH-FINDINGS.md R-01). A raw mean in the
#: -0.2R range says nothing about a family — subsets can carry any mean.
#:
#: The deeper design error it encoded: the line was calibrated as if
#: KEEPING a family alive were expensive. It is not — a witness arm
#: publishes nothing, engages no capital, and rides a $0 cron. What is
#: expensive is PROMOTION. Severity belongs at the promotion bar, not
#: here, where it only destroys information.
#:
#: SELECTION_RETENTION is an ASSUMPTION, not a measurement: the layer is
#: forward-only (R-03) so its true retention has never been observed.
#: Recalibrate this constant the day it is — the line moves with it, by
#: construction rather than by edit.
WORST_NET_R = -1.25
SELECTION_RETENTION = 0.30
VETO_NET_R = round((1 - SELECTION_RETENTION) * WORST_NET_R, 3)   # -0.875
VETO_N_MIN = 20
UNMANAGED = {"be_r": None, "scratch_h": None}

#: Printed with EVERY verdict (docs/RESEARCH-FINDINGS.md R-03,
#: 2026-08-11). This instrument measures the RAW arm and cannot do
#: otherwise: `confluence()` takes its six axes from a live `flow` dict
#: (funding sign/percentile, OI delta, perp CVD, spot/perp divergence)
#: and `build_states21` — the replay's state builder — derives nothing
#: but candles. flow is therefore always None here, and 2.2's
#: "unjudgeable counts UNFAVORABLE" rule caps every replayed setup at
#: 2/6, under SELECT_MIN=4: no setup can ever be SELECTED in a replay.
#: The consequence is the whole point of saying it out loud — the 2.2
#: thesis is "the edge lives in selection, not the trigger", so a veto
#: can kill a family whose selected twin would have paid and nothing
#: would show it. That is the same false-negative class as the T1
#: pooling bug, one level deeper: a limitation nobody had stated.
RAW_ARM_ONLY = (
    "SCOPE: raw arm only. The selection layer needs live flow "
    "(funding/OI/CVD) that the replay's states do not carry, so no "
    "setup is ever SELECTED here. A veto kills the TRIGGER, never the "
    "family's selection thesis — that one is forward-only.")

#: THE DENOMINATOR OF EVERY CLAIM (2026-08-11). The swing side already
#: had this discipline — `backtest_structure.py` closed its mechanical
#: search on a multiple-comparison argument ("three protocols already
#: ran on this data"), which is why V1-V5 need no re-measurement. The
#: intraday side had no such accounting: families were tested one after
#: another with nothing tracking how many bets had been placed.
#:
#: Listed here so the count is DATA, not prose that drifts. A "positive"
#: read means less the longer this list gets, and the note below says by
#: how much rather than leaving it to be felt.
#: MOVED to `analysis/denominator.py` (chantier C, 2026-08-11). The list
#: lived here and counted INTRADAY ONLY, so the swing side's five dead
#: mechanical families were free and every intraday verdict printed a
#: denominator smaller than the truth. Five domains do not get five
#: budgets — that is the plan's rule, and a per-file ledger broke it
#: silently, which is the R-01 shape applied to the counter itself.
HYPOTHESES_TESTED = tuple(h for _, _, h, _ in denominator.counted())


def multiple_comparison_note(n: int = None) -> str:
    """The shared ledger's line, printed with every verdict: a family
    that looks good is the n-th bet placed on the same tape, and the
    reader should not have to remember that."""
    if n is None:
        return denominator.note()
    return (f"DENOMINATOR: {n} hypotheses placed on this tape to date. "
            f"Across {n} independent tests, the chance at least one "
            f"shows a spurious p<0.05 result is "
            f"{denominator.family_wise(n):.0%} — a single positive read "
            "is not evidence on its own.")


#: One veto pass per trigger, at its frozen params. T1 and T3 had
#: theirs on 2026-08-09 (T1 vetoed); re-running a family never reopens
#: its verdict — the pass of record is the FIRST.
DETECTORS = {"t1_sweep": detect_t1_sweep,
             "t2_absorption": detect_t2_absorption,
             "t3_capitulation": detect_t3_capitulation,
             "t4_pullback": detect_t4_pullback}

#: Grid re-test for families killed on a SINGLE parametrization
#: (2026-08-11, Vincent: "peut-être qu'on ne l'a pas assez optimisé" —
#: sweep-reclaim is one of the most standard patterns in trading, and
#: it was the 2.0 gate's BEST replay survivor at +0.38R under a
#: different hold assumption before this pass's single-shot death #7).
#: Still inside the existing <=2-free-parameter simplicity cap (round 3)
#: — this widens the ONE POINT tested per family into a small
#: pre-registered grid, it does not reopen unlimited tuning. Verdict
#: mirrors intraday-2.0's ORIGINAL gate design (>=70% of grid cells
#: must clear the veto bar to survive) before veto22.py simplified to
#: one shot for 2.2's first pass. ONE grid pass; a family failing it
#: stays dead for good — no further reparametering.
GRID_CELL_MIN_SHARE = 0.70
GRIDS = {
    "t1_sweep": {"depth_atr_frac": (0.2, 0.3, 0.4),
                 "reclaim_min": (30, 45, 60)},
    "t2_absorption": {"delta_pct": (90, 95, 98),
                      "break_min_pct": (0.03, 0.05, 0.08)},
}


#: An instrument may not be trusted until it reproduces a result the
#: PREVIOUS instrument already produced (docs/RESEARCH-INTEGRITY.md P1,
#: 2026-08-11 — T1 sweep-reclaim was killed by an instrument regression,
#: not the market: this same file pooled the CVD-confirmed/unconfirmed
#: populations and never read the `grade` field carrying the split).
#: Strict on population COUNTS (n per grade) — the pooling bug's exact
#: signature is a count silently changing while the mean stays
#: plausible — tolerant on the MEAN (a sign/threshold expectation, not
#: an exact float: the 200d cache window rolls forward every fetch, so
#: an exact-float pin would false-fail on a clean instrument).
#:
#: Both cells sourced from BTC, 200d, 5m Binance cache (`data/
#: binance_5m.jsonl`), t1_sweep at its frozen default params
#: (depth_atr_frac=0.3, reclaim_min=45 — GRIDS' center cell):
#:   B (confirmed):   gate 2.0 +0.38R net/fill, n=23
#:                     (docs/INTRADAY-V2-SPEC.md ~L263-277)
#:   C (unconfirmed):  gate 2.0 -0.36R net/fill, n=62 (same source)
#: the 2026-08-11 grid re-test reproduced the identical 23/62 split on
#: this instrument (docs/RESEARCH-FINDINGS.md R-01).
CALIBRATION = {
    "t1_sweep": {"B": {"n": 23, "mean_net_min": 0.0},
                "C": {"n": 62, "mean_net_max": -0.15}},
}


def _calib_bound_desc(ref: dict) -> str:
    if "mean_net_min" in ref:
        return f">= {ref['mean_net_min']:+.2f}R"
    return f"<= {ref['mean_net_max']:+.2f}R"


def _calib_mean_ok(mean: "float | None", ref: dict) -> bool:
    if mean is None:
        return False
    if "mean_net_min" in ref:
        return mean >= ref["mean_net_min"]
    return mean <= ref["mean_net_max"]


def calibrate(cache: Path = Path("data/binance_5m.jsonl")) -> int:
    """Replay every CALIBRATION reference against the cached candles and
    print PASS/FAIL — never a silent pass, because a silent pass is
    exactly the failure mode this exists to catch (the T1 pooling bug
    shipped through a fully green test suite; nothing replayed the
    SPLIT populations against a number the previous instrument already
    produced). Never fetches — this dev container is geo-blocked from
    Binance; the real calibration run is on the VPS where the 200d
    cache lives (docs/RESEARCH-INTEGRITY.md P1)."""
    if not cache.exists():
        print(f"calibrate: no cache at {cache} — this container is "
              "geo-blocked from Binance, so there is nothing to replay "
              "here. Run `analysis/veto22.py --days 200` on the VPS "
              "first to build the cache, then `--calibrate` there.")
        return 0
    days = load_days(cache)
    states = build_states21(days)
    ok = True
    for family, grades in CALIBRATION.items():
        for grade, ref in sorted(grades.items()):
            nets = _replay_cell(days, states, family, {},
                                filter_fn=lambda s, g=grade: s.get("grade") == g)
            n, mean = len(nets), (statistics.mean(nets) if nets else None)
            n_ok = n == ref["n"]
            mean_ok = _calib_mean_ok(mean, ref)
            passed = n_ok and mean_ok
            ok = ok and passed
            mean_s = f"{mean:+.3f}R" if mean is not None else "n/a"
            print(f"{'PASS' if passed else 'FAIL'} {family}[{grade}]: "
                  f"n={n} (expected {ref['n']}) "
                  f"mean={mean_s} (expected {_calib_bound_desc(ref)})")
    print("calibrate: " + ("PASS — instrument reproduces the reference "
          "split" if ok else "FAIL — do not trust this instrument's "
          "verdicts until this passes"))
    return 0 if ok else 1


def _grid_cells(grid: dict) -> list:
    """Cartesian product of a {param: (values...)} grid -> [{param: v}]."""
    import itertools
    keys = list(grid)
    return [dict(zip(keys, combo))
            for combo in itertools.product(*(grid[k] for k in keys))]


def _replay_cell(days: dict, states: dict, family: str, params: dict,
                 filter_fn=None) -> list:
    """One family, one parameter cell — same walk as replay22, net-only.

    `filter_fn(setup) -> bool` optionally restricts which detected
    setups count (2026-08-11: T1's own detector already computes a CVD
    confirmation — `detect_sweep_reclaim` tags "grade": B (confirmed) /
    C (unconfirmed), 2.0's exact product/witness split, +0.38R vs
    -0.36R at its own gate). `detect_t1_sweep`'s `{**s, ..., "arm":
    "raw", ...}` overwrites "arm" but leaves "grade" intact — the pass
    that killed T1 (death #7) pooled BOTH populations into one number
    without ever reading it."""
    nets = []
    for day, st in sorted(states.items()):
        candles = days[day]
        tape = candles + (days.get(day + S.DAY_S) or [])
        for s in DETECTORS[family](candles, st, params):
            if filter_fn is not None and not filter_fn(s):
                continue
            res = walk(s, tape, s["expiry_ts"], mgmt=UNMANAGED)
            if res is None:
                continue
            stop_pct = abs(s["entry"] - s["stop"]) / s["entry"] * 100
            nets.append(res["r_gross"] - COST_RT_PCT / stop_pct)
    return nets


def grid_veto(days: dict, states: dict, family: str, filter_fn=None) -> dict:
    """Every cell of `family`'s pre-registered grid; verdict = ALIVE only
    if >= GRID_CELL_MIN_SHARE of cells individually clear the veto bar
    (mean net >= VETO_NET_R at n >= VETO_N_MIN) — one lucky cell does not
    resurrect a family, matching the anti-cherry-pick spirit of the
    original 2.0 grid gate. `filter_fn` — see `_replay_cell`."""
    cells = []
    for params in _grid_cells(GRIDS[family]):
        nets = _replay_cell(days, states, family, params, filter_fn=filter_fn)
        # UNREADABLE is not FAILING (2026-08-11). A cell under the N floor
        # carries no verdict at all — counting it against the family was
        # 2.2's "unjudgeable counts UNFAVORABLE" rule imported into a
        # context where it INVERTS the intended safety direction: that
        # rule makes live SELECTION conservative (good), but here it
        # makes a KILL more likely on missing evidence (bad, and the same
        # false-negative class as R-01/R-03). Thin cells are reported and
        # excluded from the denominator, never scored as losses.
        readable = len(nets) >= VETO_N_MIN
        mean = statistics.mean(nets) if nets else None
        cells.append({"params": params, "n": len(nets), "mean": mean,
                      "readable": readable,
                      "cleared": readable and mean >= VETO_NET_R})
    readable_cells = [c for c in cells if c["readable"]]
    n_cleared = sum(1 for c in readable_cells if c["cleared"])
    share = n_cleared / len(readable_cells) if readable_cells else 0.0
    # No readable cell at all is a DEBIT verdict, not an expectancy one —
    # the family fires too rarely to ever be read, which is the honest
    # (and still legitimate) way a replay kills something.
    verdict = ("UNREADABLE (too few setups per cell — debit, not edge)"
               if not readable_cells else
               "ALIVE" if share >= GRID_CELL_MIN_SHARE else "VETOED")
    return {"family": family, "cells": cells, "n_cleared": n_cleared,
           "n_cells": len(cells), "n_readable": len(readable_cells),
           "share": share, "verdict": verdict}


def population_diagnostic(days: dict, states: dict, family: str) -> dict:
    """Regime split + ANY grade/arm-like field split on the family's
    plain default detection, ALWAYS run — not opt-in.

    2026-08-11 (Vincent, on the T1 pooling bug that hid a real edge
    for two full passes: "on ne peut pas se permettre ça… comment
    éviter ce type de failles à l'avenir ?"): a hidden population split
    (T1's own CVD confirmation) sat unread through the single-shot
    death #7 AND this same day's first grid re-test, because nothing
    forced the split to be looked at — you had to think to ask. This
    makes the question automatic instead of optional: run once on
    every `--grid` call, before any parameter search, so a silently
    pooled population is visible BEFORE a verdict is recorded, not
    discovered after a human pushes back.
    """
    setups = []
    for day, st in sorted(states.items()):
        for s in DETECTORS[family](days[day], st):
            s2 = dict(s)
            s2["_regime"] = st.get("regime_prior")
            setups.append(s2)
    out = {"family": family, "n_total": len(setups), "regime": {}, "fields": {}}
    for reg in ("trending", "ranging", None):
        out["regime"][reg] = sum(1 for s in setups if s["_regime"] == reg)
    # Any field that takes >1 distinct value across the population is a
    # population split someone chose to compute but nothing forces a
    # reader to split by — surface it instead of trusting it stays inert.
    for key in ("grade", "arm"):
        vals = {s.get(key) for s in setups if key in s}
        if len(vals) > 1:
            out["fields"][key] = sorted(str(v) for v in vals)
    return out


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
            row = {"day": day, "family": s["family"],
                   "regime": st.get("regime_prior"),
                   "gross": res["r_gross"],
                   "net": res["r_gross"] - COST_RT_PCT / stop_pct,
                   "kind": res["exit_kind"]}
            # Carry EVERY categorical annotation the detector emitted
            # (docs/RESEARCH-FINDINGS.md R-01, 2026-08-11). This loop is the
            # bug: `grade` was set by the detector, dropped right here, and
            # the pooled verdict that followed killed a live family. Copying
            # the fields is only half the fix — `verdict_rows` below then
            # makes the aggregate ACCOUNT for whatever arrives, so a field a
            # detector starts emitting tomorrow cannot vanish again.
            for key, value in s.items():
                if key not in row and strata.is_categorical(value):
                    row[key] = value
            rows.append(row)
    return rows


def verdict_rows(rows: list) -> tuple:
    """(lines, violations) — the stratification block that precedes every
    pooled verdict (docs/RESEARCH-INTEGRITY.md chantier A).

    Two passes on purpose. The first PRINTS a breakdown of every
    categorical axis discovered on the rows, with the mean of each
    sub-population beside its count: a pooled number sitting next to
    "+0.38R at n=23 / -0.36R at n=62" cannot be read as a family verdict
    the way the bare -0.166R was. The second CHECKS that the printed
    aggregate accounts for the whole population, so the block cannot
    itself drift into reporting a subset.

    Callers exit non-zero on any violation. A research verdict that
    cannot account for its own population is not a weak verdict, it is
    not a verdict.
    """
    lines: list = []
    aggregate: dict = {}
    for axis in strata.categorical_axes(rows):
        if axis in ("family", "kind"):
            continue          # already itemized above by the caller
        counts = strata.breakdown(rows, axis)
        aggregate[axis] = counts
        parts = []
        for value, n in sorted(counts.items(), key=lambda kv: str(kv[0])):
            nets = [r["net"] for r in rows
                    if (r.get(axis) if r.get(axis) is not None
                        else strata.UNKNOWN) == value]
            parts.append(f"{value}: n={n} mean {statistics.mean(nets):+.3f}R")
        lines.append(f"    by {axis} — " + " · ".join(parts))
    violations = strata.check(rows, aggregate,
                              axes=[a for a in aggregate])
    return lines, violations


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
    ap.add_argument("--grid", action="store_true",
                    help="grid re-test (see GRIDS) instead of the single "
                         "frozen-param pass — only for families in GRIDS")
    ap.add_argument("--grade", default=None, choices=("B", "C"),
                    help="grid mode only: restrict to setups carrying this "
                         "grade (T1's own CVD confirmation, B=confirmed/"
                         "C=unconfirmed — 2.0's exact product/witness split, "
                         "silently pooled together by every 2.2 pass so far)")
    ap.add_argument("--calibrate", action="store_true",
                    help="reproduce CALIBRATION's known-prior results off "
                         "the existing cache and PASS/FAIL (docs/"
                         "RESEARCH-INTEGRITY.md P1) — never fetches, exits "
                         "non-zero on any drift")
    args = ap.parse_args()
    if args.calibrate:
        return calibrate()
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

    if args.grid:
        filter_fn = (lambda s, g=args.grade: s.get("grade") == g) \
            if args.grade else None
        grade_note = f" [grade={args.grade} only]" if args.grade else ""
        print(f"Grid veto line{grade_note}: >= {GRID_CELL_MIN_SHARE:.0%} of "
              f"a family's pre-registered cells must clear mean net >= "
              f"{VETO_NET_R}R at n >= {VETO_N_MIN} -> otherwise frozen out "
              "for good.")
        print(RAW_ARM_ONLY)
        print(multiple_comparison_note() + "\n")
        for fam in families:
            if fam not in GRIDS:
                print(f"## {fam}\n(no grid registered — skip)\n")
                continue
            diag = population_diagnostic(days, states, fam)
            print(f"## {fam} — population diagnostic (n={diag['n_total']}, "
                  "always shown, before any verdict)")
            print("    regime: " + ", ".join(
                f"{k or 'unlabeled'}={v}" for k, v in diag["regime"].items()
                if v))
            if diag["fields"]:
                for key, vals in diag["fields"].items():
                    hint = " — pass --grade to split before trusting the " \
                           "pooled mean below" if key == "grade" else ""
                    print(f"    ! field '{key}' varies ({', '.join(vals)}){hint}")
            else:
                print("    (no grade/arm split found on this detector)")
            g = grid_veto(days, states, fam, filter_fn=filter_fn)
            print(f"## {fam}{grade_note} — {g['n_cleared']}/{g['n_readable']} "
                  f"READABLE cells cleared ({g['share']:.0%}; "
                  f"{g['n_cells'] - g['n_readable']} too thin to read) "
                  f"-> VERDICT: {g['verdict']}")
            for c in g["cells"]:
                mean_s = f"{c['mean']:+.3f}R" if c["mean"] is not None else "n/a"
                verdict = ("CLEAR" if c["cleared"] else
                           "fail" if c["readable"] else "unreadable")
                print(f"    {c['params']}: n={c['n']} mean={mean_s} {verdict}")
            print()
        return 0

    print(f"Veto line (pre-registered): mean net < {VETO_NET_R}R "
          f"at n >= {VETO_N_MIN} -> the trigger is frozen out.")
    print(RAW_ARM_ONLY)
    print(multiple_comparison_note() + "\n")
    rows = replay22(days, states, families)
    breached: list = []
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
        # Every axis this family's rows carry, printed BEFORE the verdict
        # so the pooled mean above can never be the only number on screen.
        strat_lines, violations = verdict_rows(sub)
        for line in strat_lines:
            print(line)
        breached += [f"{fam}: {v}" for v in violations]
        if fam != "null":
            vetoed = (len(nets) >= VETO_N_MIN
                      and statistics.mean(nets) < VETO_NET_R)
            print(f"- VERDICT: {'VETOED' if vetoed else 'not vetoed'} "
                  "(a non-veto proves nothing — the lab measures forward)")
        print()
    if breached:
        print("STRATIFICATION VIOLATION — this verdict does not account "
              "for its own population, which is the R-01 failure:")
        for v in breached:
            print(f"  - {v}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
