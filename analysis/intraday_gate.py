"""Intraday-2.0 LAUNCH GATE — deterministic replay on Binance 5m history.

Pre-registered acceptance, per family, written BEFORE the first replay
(INTRADAY-V2-SPEC round 3 — "failure = the family is dead, no
re-parametering"):

  1. OOS segment spans ≥1 trending and ≥1 ranging stretch (labeled by the
     router itself);
  2. N ≥ 20 detected setups OOS (product arm);
  3. NET expectancy (frozen 0.20R friction) > 0 on the OOS segment;
  4. ≥ 70% of sensitivity-grid cells with positive-sign OOS expectancy.

Also reported: setups/week (≥3 expected), regime slices, exit-time
distribution and the 19:30-vs-21:00 expiry comparison (the expiry is a
GATE OUTPUT, not taste), witness-arm counts (unconfirmed setups, ranging
Setup B), scratch/BE effect. IS/OOS split is chronological 60/40 on
weekday sessions. Weekends are skipped (the product is weekdays-only).

Recorded limitation: the US-news blackout ([release−30m, +60m] on
CPI/NFP/FOMC days) is an EMISSION-time rule that needs the live macro
calendar; historical release timestamps are not in the archive, so the
replay does not apply it — the live product is therefore slightly MORE
selective than the gate, never less.

Runs on the VPS (Binance is geo-blocked from the dev container):
  python analysis/intraday_gate.py --days 200 [--cache data/binance_5m.jsonl]
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from openinterests.intraday import session as S
from openinterests.intraday.detect import (
    A_PARAMS, B_PARAMS, detect_ib_break_retest, detect_sweep_reclaim,
)
from openinterests.intraday.replay import FRICTION_R, walk

#: Sensitivity grids — the two free parameters per family (simplicity
#: cap), spec value in the center. Pre-registered here; reading the grid
#: and picking after is the data-mining the swing clauses already forbid.
GRID_A = [{"depth_atr_frac": d, "reclaim_min": w}
          for d in (0.2, 0.3, 0.4) for w in (30, 45, 60)]
GRID_B = [{"retest_tol_pct": t, "vol_mult": v}
          for t in (0.05, 0.10, 0.15) for v in (1.2, 1.5, 2.0)]

EXPIRIES = (19 * 3600 + 1800, 21 * 3600)   # 19:30 vs 21:00 — gate output
OOS_FRACTION = 0.4


def fetch_binance_5m(days: int, cache_path: Path, symbol="BTCUSDT") -> int:
    """Paginated spot 5m klines into a JSONL cache (append-only, resumes
    from the last cached candle). Spot, not perp: the product's candle
    rule everywhere else is Binance spot."""
    from openinterests.data.adapters.binance import fetch_candles
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    last = 0
    if cache_path.exists():
        for ln in cache_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                last = max(last, json.loads(ln)["t"])
    now = int(time.time())
    frm = max(last + S.SPAN_5M, now - days * S.DAY_S)
    n = 0
    with cache_path.open("a", encoding="utf-8") as f:
        while frm < now - S.SPAN_5M:
            chunk = fetch_candles("5m", frm, min(frm + 1500 * S.SPAN_5M, now),
                                  symbol=symbol, market="spot")
            if not chunk:
                break
            for c in chunk:
                if c["t"] <= last:
                    continue
                f.write(json.dumps({"t": c["t"], "o": c["o"], "h": c["h"],
                                    "l": c["l"], "c": c["c"],
                                    "v": c["vb"] + c["vs"], "tb": c["vb"]},
                                   sort_keys=True) + "\n")
                n += 1
            last = frm = chunk[-1]["t"] + S.SPAN_5M
            time.sleep(0.3)   # public API courtesy
    return n


def load_days(cache_path: Path) -> dict:
    """{day_epoch: [5m candles]} — only days complete enough to trade
    (data through the 21:00 expiry)."""
    days: dict = {}
    for ln in cache_path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        c = json.loads(ln)
        days.setdefault(S.day_of(c["t"]), []).append(c)
    return {d: sorted(cs, key=lambda x: x["t"]) for d, cs in sorted(days.items())
            if cs and max(x["t"] for x in cs) + S.SPAN_5M >= d + S.EXPIRY}


def _weekday(day: int) -> bool:
    return (day // S.DAY_S + 3) % 7 < 5   # epoch day 0 = Thursday (Mon=0)


def replay_family(days: dict, family: str, params: "dict | None" = None) -> list:
    """Detect + resolve one family across all weekday sessions. Returns one
    row per setup: the setup dict + a resolution per pre-registered expiry."""
    day_keys = [d for d in sorted(days) if _weekday(d)]
    rows = []
    for i, day in enumerate(day_keys):
        prior = [days[d] for d in day_keys[max(0, i - 21):i]]
        if len(prior) < 15:
            continue   # daily ATR / IB median need history
        candles = days[day]
        state = S.day_state(candles, day, prior_days=prior)
        setups = (detect_sweep_reclaim(candles, state, params)
                  if family == "A" else
                  detect_ib_break_retest(candles, state, params))
        for setup in setups:
            row = {**setup, "day": day, "regime": state.get("regime")}
            for exp in EXPIRIES:
                row[f"res_{exp}"] = walk(setup, candles, day + exp)
            rows.append(row)
    return rows


def _net(rows: list, exp: int) -> list:
    return [r[f"res_{exp}"]["r_gross"] - FRICTION_R
            for r in rows if r.get(f"res_{exp}")]


def _fmt(rs: list) -> str:
    if not rs:
        return "n=0"
    w = sum(1 for r in rs if r > 0)
    return (f"n={len(rs)} · {statistics.mean(rs):+.3f}R net/fill · "
            f"{w}W-{len(rs) - w}L · total {sum(rs):+.1f}R")


def run_gate(days: dict, out=print) -> None:
    day_keys = [d for d in sorted(days) if _weekday(d)]
    if len(day_keys) < 40:
        out(f"insufficient history: {len(day_keys)} weekday sessions")
        return
    cut = day_keys[int(len(day_keys) * (1 - OOS_FRACTION))]
    weeks_oos = len([d for d in day_keys if d >= cut]) / 5
    out("# Intraday-2.0 launch gate — deterministic replay")
    out(f"\nSessions: {len(day_keys)} weekdays "
        f"({time.strftime('%Y-%m-%d', time.gmtime(day_keys[0]))} → "
        f"{time.strftime('%Y-%m-%d', time.gmtime(day_keys[-1]))}), "
        f"OOS = last {OOS_FRACTION:.0%} (from "
        f"{time.strftime('%Y-%m-%d', time.gmtime(cut))})")
    out(f"Friction {FRICTION_R}R frozen · management BE+0.1R@+1R / scratch 3h "
        "(experimental) · news blackout NOT replayed (recorded limitation)")

    for fam, name, grid in (("A", "sweep-reclaim", GRID_A),
                            ("B", "IB break-retest", GRID_B)):
        out(f"\n## Setup {fam} — {name}")
        rows = replay_family(days, fam)
        product = [r for r in rows if r["arm"] == "product"]
        witness = [r for r in rows if r["arm"] == "witness"]
        oos = [r for r in product if r["day"] >= cut]
        ins = [r for r in product if r["day"] < cut]
        regimes = {r["regime"] for r in oos}
        out(f"- setups: {len(product)} product + {len(witness)} witness "
            f"({len(oos)} product OOS · {len(oos) / weeks_oos:.1f}/week OOS)")
        for exp in EXPIRIES:
            hh, mm = divmod(exp // 60, 60)
            out(f"- expiry {hh:02d}:{mm:02d} — IS {_fmt(_net(ins, exp))} · "
                f"OOS {_fmt(_net(oos, exp))}")
        exp = EXPIRIES[1]
        for reg in ("trending", "ranging", None):
            sub = [r for r in oos if r["regime"] == reg]
            if sub:
                out(f"- OOS regime {reg or 'unlabeled'}: {_fmt(_net(sub, exp))}")
        kinds: dict = {}
        for r in product:
            res = r.get(f"res_{exp}")
            if res:
                kinds[res["exit_kind"]] = kinds.get(res["exit_kind"], 0) + 1
        out("- exits (21:00): " + ", ".join(
            f"{k} {v}" for k, v in sorted(kinds.items())) if kinds else "- exits: none")
        wit_net = _net(witness, exp)
        if wit_net:
            out(f"- witness arm (unconfirmed/ranging-B): {_fmt(wit_net)}")

        # Sensitivity grid on OOS sign — acceptance criterion 4.
        pos = total = 0
        for cell in grid:
            crows = [r for r in replay_family(days, fam, cell)
                     if r["arm"] == "product" and r["day"] >= cut]
            rs = _net(crows, exp)
            total += 1
            mark = " "
            if rs and statistics.mean(rs) > 0:
                pos += 1
                mark = "+"
            out(f"    [{mark}] {cell} → {_fmt(rs)}")
        n_oos = len(_net(oos, exp))
        mean_oos = statistics.mean(_net(oos, exp)) if n_oos else float("-inf")
        out(f"\n### GATE {fam}: "
            f"regimes_oos={'PASS' if len(regimes - {None}) >= 2 else 'FAIL'}"
            f"({sorted(r for r in regimes if r)}) · "
            f"N_oos={'PASS' if n_oos >= 20 else 'FAIL'}({n_oos}) · "
            f"net_oos={'PASS' if n_oos and mean_oos > 0 else 'FAIL'}"
            f"({mean_oos:+.3f}R) · "
            f"grid={'PASS' if total and pos / total >= 0.7 else 'FAIL'}"
            f"({pos}/{total})")
    out("\nA family failing ANY criterion is dead — no re-parametering "
        "(pre-registered before this replay ran).")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=200)
    ap.add_argument("--cache", default="data/binance_5m.jsonl")
    ap.add_argument("--no-fetch", action="store_true",
                    help="replay the cache as-is (tests, re-reads)")
    args = ap.parse_args(argv)
    cache = Path(args.cache)
    if not args.no_fetch:
        n = fetch_binance_5m(args.days, cache)
        print(f"cache: +{n} candles -> {cache}")
    if not cache.exists():
        print("no cache; nothing to replay")
        return 1
    run_gate(load_days(cache))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
