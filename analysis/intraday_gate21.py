"""Intraday-2.1 gate — the flow-first portfolio replay (RESEARCH MODE).

docs/INTRADAY-2.1-RESEARCH.md is the proposal; Vincent's 2026-08-09
mandate: *"continue jusqu'à ce que tu trouves un produit intraday qui
soit positif… tu peux remettre en cause des choses, il faut être
pragmatique."* This gate therefore runs as a RESEARCH INSTRUMENT: the
no-re-parametering clause binds the LAUNCH pre-registration, not the
search — every iteration is counted and reported (`--iteration` tag),
and the launched version's forward cards remain the only verdict that
counts. Honesty = counting the search, not pretending there wasn't one.

Differences from the 2.0 gate, pre-registered before this replay:
- PER-TRADE friction: COST_RT_PCT / stop% (flat 0.20R shown alongside);
- acceptance N is POOLED across families (>=20 OOS product setups),
  per-family readable at >=8 (SLICE_MIN);
- window 07:00-21:00 UTC; F4 acts at funding timestamps with its own
  4h horizon;
- funding history cached from Binance fapi (settled rate at the event —
  approximation: the predicted rate is visible pre-settlement, so this
  is near-lookahead-free and one-sided at worst).

Runs on the VPS:
  python analysis/intraday_gate21.py --days 200
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from intraday_gate import (   # noqa: E402 — shared 2.0 machinery
    COST_RT_PCT, EXPIRIES, OOS_FRACTION, _weekday, fetch_binance_5m,
    load_days,
)

from openinterests.intraday import session as S          # noqa: E402
from openinterests.intraday.detect21 import FAMILIES21   # noqa: E402
from openinterests.intraday.replay import FRICTION_R, walk  # noqa: E402

POOLED_N_MIN = 20
FAMILY_N_MIN = 8


def fetch_funding_history(days: int, cache_path: Path,
                          symbol="BTCUSDT") -> int:
    from openinterests.data.adapters.binance import fetch_funding
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    last = 0
    if cache_path.exists():
        for ln in cache_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                last = max(last, json.loads(ln)["t"])
    now = int(time.time())
    frm = max(last + 1, now - (days + 95) * S.DAY_S)  # +95d: p90 warmup
    n = 0
    with cache_path.open("a", encoding="utf-8") as f:
        while frm < now:
            rows = fetch_funding(frm, now, symbol=symbol)
            rows = [r for r in rows if r["t"] > last]
            if not rows:
                break
            for r in rows:
                f.write(json.dumps(r, sort_keys=True) + "\n")
                n += 1
            last = rows[-1]["t"]
            frm = last + 1
            time.sleep(0.2)
    return n


def load_funding(cache_path: Path) -> list:
    if not cache_path.exists():
        return []
    rows = [json.loads(ln) for ln in
            cache_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return sorted(rows, key=lambda r: r["t"])


def funding_ctx_for(day: int, funding: list, fund_pct: float) -> dict:
    """{event_ts: {rate, thr}} for the day's 00/08/16 UTC settlements;
    thr = fund_pct percentile of |rate| over the trailing 90 days."""
    out = {}
    for ev in (day, day + 8 * 3600, day + 16 * 3600):
        rate = next((r["fr"] for r in funding if r["t"] == ev), None)
        if rate is None:
            near = [r for r in funding if abs(r["t"] - ev) <= 1800]
            rate = near[0]["fr"] if near else None
        trail = sorted(abs(r["fr"]) for r in funding
                       if ev - 90 * S.DAY_S <= r["t"] < ev)
        thr = S.pct_of(trail, fund_pct) if len(trail) >= 60 else None
        out[ev] = {"rate": rate, "thr": thr}
    return out


def build_states21(days: dict) -> dict:
    """Weekday sessions with 2.1 context: the regime label (router) and
    the sorted taker-delta distribution of the prior 14 calendar days
    (the percentile thresholds F1/F3 read)."""
    all_keys = sorted(days)
    out = {}
    for i, day in enumerate(all_keys):
        if not _weekday(day):
            continue
        prior = [days[d] for d in all_keys[max(0, i - 28):i]]
        if len(prior) < 16:
            continue
        st = S.day_state(days[day], day, prior_days=prior)
        deltas = [2 * float(c["tb"]) - float(c.get("v") or 0)
                  for d in prior[-14:] for c in d if c.get("tb") is not None]
        st["delta_sorted"] = sorted(deltas)
        out[day] = st
    # Yesterday's router label — causal from 00:00 (the audit's all-day
    # regime source). Previous WEEKDAY session's label.
    prev = None
    for day in sorted(out):
        out[day]["regime_prior"] = prev
        prev = out[day].get("regime")
    return out


def friction_of(setup: dict) -> float:
    stop_pct = abs(setup["entry"] - setup["stop"]) / setup["entry"] * 100
    return COST_RT_PCT / stop_pct if stop_pct else FRICTION_R


def replay21(days: dict, states: dict, funding: list, family: str,
             params: "dict | None" = None,
             stats: "dict | None" = None,
             walk_mgmt: "dict | None" = None) -> list:
    detect, base, _grid = FAMILIES21[family]
    rows = []
    for day, state in sorted(states.items()):
        candles = days[day]
        if family == "funding_fade":
            p = {**base, **(params or {})}
            fctx = funding_ctx_for(day, funding, p["fund_pct"])
            setups = detect(candles, state, funding=fctx, params=params)
        elif family == "cascade":
            setups = detect(candles, state, params=params, stats=stats)
        else:
            setups = detect(candles, state, params=params)
        for setup in setups:
            row = {**setup, "day": day, "regime": state.get("regime"),
                   "friction_r": round(friction_of(setup), 3)}
            if setup.get("expiry_ts"):
                row["res"] = walk(setup, candles, setup["expiry_ts"],
                                  mgmt=walk_mgmt)
            else:
                for exp in EXPIRIES:
                    row[f"res_{exp}"] = walk(setup, candles, day + exp,
                                             mgmt=walk_mgmt)
                row["res"] = row[f"res_{EXPIRIES[1]}"]
            rows.append(row)
    return rows


def _nets(rows: list) -> list:
    return [r["res"]["r_gross"] - r["friction_r"]
            for r in rows if r.get("res")]


def _fmt(rs: list) -> str:
    if not rs:
        return "n=0"
    w = sum(1 for r in rs if r > 0)
    return (f"n={len(rs)} · {statistics.mean(rs):+.3f}R net/fill · "
            f"{w}W-{len(rs) - w}L · total {sum(rs):+.1f}R")


def run_gate21(days: dict, funding: list, out=print,
               iteration: str = "1") -> None:
    states = build_states21(days)
    day_keys = sorted(states)
    if len(day_keys) < 40:
        out(f"insufficient history: {len(day_keys)} weekday sessions")
        return
    cut = day_keys[int(len(day_keys) * (1 - OOS_FRACTION))]
    oos_days = [d for d in day_keys if d >= cut]
    weeks_oos = len(oos_days) / 5
    out(f"# Intraday-2.1 gate — flow-first portfolio (iteration {iteration})")
    out(f"\nSessions: {len(day_keys)} weekdays "
        f"({time.strftime('%Y-%m-%d', time.gmtime(day_keys[0]))} → "
        f"{time.strftime('%Y-%m-%d', time.gmtime(day_keys[-1]))}), "
        f"OOS from {time.strftime('%Y-%m-%d', time.gmtime(cut))} · "
        f"PER-TRADE friction {COST_RT_PCT}% RT / stop% · window 07-21 UTC")
    pooled_oos, pooled_is = [], []
    fam_summaries = []
    for family in FAMILIES21:
        out(f"\n## {family}")
        funnel: dict = {}
        all_rows = replay21(days, states, funding, family, stats=funnel)
        rows = [r for r in all_rows if r["arm"] == "product"]
        wit = [r for r in all_rows if r["arm"] == "witness"]
        oos = [r for r in rows if r["day"] >= cut]
        ins = [r for r in rows if r["day"] < cut]
        pooled_oos += oos
        pooled_is += ins
        med_stop = (statistics.median(
            abs(r["entry"] - r["stop"]) / r["entry"] * 100 for r in rows)
            if rows else 0)
        out(f"- setups: {len(rows)} product + {len(wit)} witness "
            f"({len(oos)} product OOS · {len(oos) / weeks_oos:.1f}/wk) · "
            f"median stop {med_stop:.2f}% (median friction "
            f"{statistics.median(r['friction_r'] for r in rows):.2f}R)"
            if rows else f"- setups: 0 product + {len(wit)} witness")
        out(f"- IS {_fmt(_nets(ins))}")
        out(f"- OOS {_fmt(_nets(oos))}")
        for reg in ("trending", "ranging", None):
            sub = [r for r in oos if r["regime"] == reg]
            if sub:
                out(f"    OOS {reg or 'unlabeled'}: {_fmt(_nets(sub))}")
        if wit:
            out(f"- witness (off-regime): {_fmt(_nets(wit))}")
        if funnel:
            out("- funnel: " + ", ".join(f"{k} {v}"
                                         for k, v in sorted(funnel.items())))
        kinds: dict = {}
        for r in rows:
            if r.get("res"):
                kinds[r["res"]["exit_kind"]] = kinds.get(
                    r["res"]["exit_kind"], 0) + 1
        if kinds:
            out("- exits: " + ", ".join(f"{k} {v}"
                                        for k, v in sorted(kinds.items())))
        # Sensitivity grid, OOS sign per cell (product arm only).
        _, _, grid = FAMILIES21[family]
        pos = 0
        for cell in grid:
            crows = [r for r in replay21(days, states, funding, family, cell)
                     if r["day"] >= cut and r["arm"] == "product"]
            rs = _nets(crows)
            mark = "+" if rs and statistics.mean(rs) > 0 else " "
            if mark == "+":
                pos += 1
            out(f"    [{mark}] {cell} → {_fmt(rs)}")
        n_oos = len(_nets(oos))
        fam_summaries.append((family, n_oos,
                              statistics.mean(_nets(oos)) if n_oos else None,
                              pos, len(grid)))
    out("\n## PORTFOLIO (pooled, the launch unit)")
    out(f"- IS  {_fmt(_nets(pooled_is))}")
    out(f"- OOS {_fmt(_nets(pooled_oos))} · "
        f"{len(pooled_oos) / weeks_oos:.1f} setups/wk OOS")
    rs = _nets(pooled_oos)
    n = len(rs)
    mean = statistics.mean(rs) if rs else float("-inf")
    out(f"\n### GATE 2.1 (pooled): N_oos={'PASS' if n >= POOLED_N_MIN else 'FAIL'}({n}) · "
        f"net_oos={'PASS' if rs and mean > 0 else 'FAIL'}({mean:+.3f}R)")
    out("Per-family reads (n>=8 to mean anything):")
    for fam, n_f, mean_f, pos, total in fam_summaries:
        tag = "insufficient" if n_f < FAMILY_N_MIN else (
            "positive" if (mean_f or 0) > 0 else "negative")
        out(f"- {fam}: n_oos={n_f} ({tag}"
            + (f", {mean_f:+.3f}R" if mean_f is not None else "")
            + f") · grid {pos}/{total} positive")
    out("\nResearch mode: iterations are counted; the launch "
        "pre-registration freezes ONE portfolio and the forward cards "
        "are the only verdict that counts.")


#: The framework-assumption audit (2026-08-09, Vincent: "les critères
#: sont trop stricts… il y a un truc qui ne marche pas dans la conception
#: ou les hypothèses de travail"). Four INHERITED assumptions were never
#: validated for intraday: (1) the experimental management overlay applied
#: to every family; (2) the swing R:R>=2 editorial bar imported into F1;
#: (3) taker-both-ways execution cost; (4) the trend family's morning
#: amputated by the 14:30 router. Each variant below flips ONE assumption
#: on the SAME detectors and data — a framework test, not entry tuning.
NO_MGMT = {"be_r": None, "scratch_h": None}
AUDIT = [
    ("absorption base",             "absorption", None, None),
    ("absorption no-mgmt",          "absorption", None, NO_MGMT),
    ("absorption rr>=1.3",          "absorption", {"min_rr": 1.3}, None),
    ("absorption rr>=1.3 no-mgmt",  "absorption", {"min_rr": 1.3}, NO_MGMT),
    ("vwap base (post-IB)",         "vwap_break", None, None),
    ("vwap no-mgmt",                "vwap_break", None, NO_MGMT),
    ("vwap all-day prior-regime",   "vwap_break", {"prior_regime": True}, None),
    ("vwap all-day target 1.5R",    "vwap_break",
     {"prior_regime": True, "target_r": 1.5}, None),
    ("vwap all-day 1.5R no-mgmt",   "vwap_break",
     {"prior_regime": True, "target_r": 1.5}, NO_MGMT),
    ("funding base",                "funding_fade", None, None),
    ("funding no-mgmt",             "funding_fade", None, NO_MGMT),
]

MAKER_RT_PCT = 0.085   # limit entry + taker exit — the alternate cost model


def run_audit(days: dict, funding: list, out=print) -> None:
    states = build_states21(days)
    day_keys = sorted(states)
    cut = day_keys[int(len(day_keys) * (1 - OOS_FRACTION))]
    out("# Intraday-2.1 framework-assumption audit (iteration 4)")
    out(f"\nSame detectors, same {len(day_keys)} sessions, same OOS cut "
        f"({time.strftime('%Y-%m-%d', time.gmtime(cut))}). Each line flips "
        "ONE framework assumption. Net shown at TAKER cost "
        f"({COST_RT_PCT}%) and, in brackets, at MAKER-entry cost "
        f"({MAKER_RT_PCT}%).")
    for label, family, params, mgmt in AUDIT:
        rows = [r for r in replay21(days, states, funding, family,
                                    params=params, walk_mgmt=mgmt)
                if r["arm"] == "product"]
        oos = [r for r in rows if r["day"] >= cut]
        ins = [r for r in rows if r["day"] < cut]

        def _line(sub):
            rs_t = [r["res"]["r_gross"] - r["friction_r"]
                    for r in sub if r.get("res")]
            rs_m = [r["res"]["r_gross"]
                    - r["friction_r"] * MAKER_RT_PCT / COST_RT_PCT
                    for r in sub if r.get("res")]
            if not rs_t:
                return "n=0"
            return (f"n={len(rs_t)} · {statistics.mean(rs_t):+.3f}R "
                    f"[maker {statistics.mean(rs_m):+.3f}R]")
        out(f"\n## {label}")
        out(f"- IS  {_line(ins)}")
        out(f"- OOS {_line(oos)}")
    out("\nAudit only — nothing here is a launch number; a rescued family "
        "re-enters through a fresh pre-registration with the ledger.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=200)
    ap.add_argument("--cache", default="data/binance_5m.jsonl")
    ap.add_argument("--funding-cache", default="data/binance_funding.jsonl")
    ap.add_argument("--iteration", default="1")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--audit", action="store_true",
                    help="framework-assumption audit instead of the gate")
    args = ap.parse_args(argv)
    cache, fcache = Path(args.cache), Path(args.funding_cache)
    if not args.no_fetch:
        n = fetch_binance_5m(args.days, cache)
        nf = fetch_funding_history(args.days, fcache)
        print(f"cache: +{n} candles, +{nf} funding rows")
    if not cache.exists():
        print("no candle cache; nothing to replay")
        return 1
    if args.audit:
        run_audit(load_days(cache), load_funding(fcache))
    else:
        run_gate21(load_days(cache), load_funding(fcache),
                   iteration=args.iteration)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
