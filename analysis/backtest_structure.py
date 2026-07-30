#!/usr/bin/env python3
"""Backtest of the brief's MECHANICAL skeleton — pre-registered protocol.

WHAT THIS TESTS (and what it does not). The full product (LLM read, flow
confluence, grades) cannot be backtested honestly: the model's training
covers the test period (look-ahead contamination) and the flow inputs
(order book, option chains, L/S) are not archived. This script tests the
DETERMINISTIC trade-plan skeleton only, on reconstructable data (Binance
futures 4h klines). Forward cards remain the only validation of the full
read; this provides the mechanical baseline and the base rates.

PRE-REGISTERED RULES (frozen 2026-07-30, BEFORE first run on real data —
any change after seeing results restarts the protocol):

- Data: Binance BTCUSDT perpetual (fapi) 4h klines. Daily close = the last
  4h candle of the UTC day. One source for everything, stated limitation:
  live briefs use spot for the daily close.
- Levels, recomputed each day D from candles strictly BEFORE day D+1's
  open (no look-ahead), with the production `vprofile` (bucket 100, VA 70%):
  weekly VP over the trailing 42 4h candles (7d), composite VP over the
  trailing 180 4h candles (30d).
- Signal at day D's close C: C > weekly VAH -> long; C < weekly VAL ->
  short. Entry price = C (you can only act on a printed close).
- Plan: target = comp30 VAH (long) / comp30 VAL (short); invalidation =
  weekly POC. R risk unit = |entry - invalidation|.
- Tradable filter (the product's rule): R:R at entry >= 2 AND the entry
  cap respected (entry not past (target + 2*invalidation) / 3). Signals
  failing the filter are tracked separately as the "observation" cohort.
- Management, card semantics on subsequent 4h candles (touch-based):
  invalidation touched -> exit at invalidation (-1R by construction);
  target touched -> exit at target; both in the SAME candle ->
  invalidated (conservative); neither within 5 days (30 candles) ->
  exit at the last close ("expired").
- One open trade per direction at a time; opposite-direction signals may
  coexist (mirrors the two conditional card branches).
- Costs: net R subtracts 0.12R per trade (analysis/cost_per_trade.py
  swing midpoint).
- Base rate (no filter): every daily close outside the weekly VA — did
  price touch the comp30 edge before touching the weekly POC?

Usage:
  python analysis/backtest_structure.py --candles FILE.json   # offline
  python analysis/backtest_structure.py --fetch --years 3     # on the VPS
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.data.compute.structure import vprofile

H4 = 4 * 3600
DAY = 86400
WEEK_CANDLES = 42     # 7d of 4h
COMP_CANDLES = 180    # 30d of 4h
EXPIRY_CANDLES = 30   # 5 days
COST_R = 0.12         # round-trip cost, swing midpoint (cost_per_trade.py)
RR_MIN = 2.0


def daily_groups(candles: list) -> list:
    """[(day_start_ts, [candles of that UTC day])], only complete 6-candle days."""
    groups: dict = {}
    for c in candles:
        groups.setdefault(c["t"] - (c["t"] % DAY), []).append(c)
    return [(d, sorted(cs, key=lambda x: x["t"]))
            for d, cs in sorted(groups.items()) if len(cs) == 6]


def run_backtest(candles: list) -> dict:
    """Pure engine: candles -> {trades, observations, base_rates}."""
    candles = sorted(candles, key=lambda c: c["t"])
    index = {c["t"]: i for i, c in enumerate(candles)}
    days = daily_groups(candles)

    trades, observations, base = [], [], []
    open_dir: dict = {}  # direction -> trade in flight

    for day_start, day_candles in days:
        close_candle = day_candles[-1]
        i_close = index[close_candle["t"]]
        hist = candles[max(0, i_close + 1 - COMP_CANDLES):i_close + 1]
        if len(hist) < COMP_CANDLES:
            continue
        vp_w = vprofile(hist[-WEEK_CANDLES:])
        vp_c = vprofile(hist)
        if None in (vp_w["val"], vp_w["vah"], vp_w["poc"], vp_c["val"], vp_c["vah"]):
            continue
        close = float(close_candle["c"])

        sig = None
        if close > vp_w["vah"]:
            sig = ("long", vp_c["vah"], vp_w["poc"])
        elif close < vp_w["val"]:
            sig = ("short", vp_c["val"], vp_w["poc"])
        if sig is None:
            continue
        direction, target, inv = sig

        # Base rate (unfiltered): comp edge before weekly POC, touch-based.
        base.append(_race(candles, i_close + 1, direction, target, inv))

        # Card geometry must hold at entry (inv < entry < target for longs,
        # mirrored for shorts) — otherwise the plan is degenerate (the close
        # already sits past the target or through the POC) and no card
        # would validate. Base rate above still counted.
        if direction == "long" and not (inv < close < target):
            continue
        if direction == "short" and not (target < close < inv):
            continue
        risk = abs(close - inv)
        reward = abs(target - close)
        if not risk:
            continue
        rr = reward / risk
        cap = (target + 2 * inv) / 3
        tradable = rr >= RR_MIN and (close <= cap if direction == "long"
                                     else close >= cap)
        if open_dir.get(direction) and open_dir[direction] > close_candle["t"]:
            continue  # one open trade per direction
        rec = _simulate(candles, i_close + 1, direction, close, target, inv)
        rec.update({"day": day_start, "rr_at_entry": round(rr, 2)})
        if tradable:
            trades.append(rec)
            open_dir[direction] = rec["exit_t"]
        else:
            observations.append(rec)
    return {"trades": trades, "observations": observations, "base": base}


def _race(candles, start, direction, target, inv) -> bool:
    """Did price TOUCH the comp edge before touching the weekly POC?"""
    for c in candles[start:start + EXPIRY_CANDLES]:
        hit_t = c["l"] <= target <= c["h"]
        hit_i = c["l"] <= inv <= c["h"]
        if hit_t and hit_i:
            return False  # conservative, same-candle rule
        if hit_i:
            return False
        if hit_t:
            return True
    return False


def _simulate(candles, start, direction, entry, target, inv) -> dict:
    sign = 1.0 if direction == "long" else -1.0
    risk = abs(entry - inv)

    def r_of(px):
        return round(sign * (px - entry) / risk, 4)

    window = candles[start:start + EXPIRY_CANDLES]
    for c in window:
        hit_t = c["l"] <= target <= c["h"]
        hit_i = c["l"] <= inv <= c["h"]
        if hit_i:  # same-candle rule folds in here: invalidation wins
            return {"dir": direction, "status": "invalidated", "r": r_of(inv),
                    "exit_t": c["t"]}
        if hit_t:
            return {"dir": direction, "status": "target_hit", "r": r_of(target),
                    "exit_t": c["t"]}
    last = window[-1] if window else candles[-1]
    return {"dir": direction, "status": "expired", "r": r_of(float(last["c"])),
            "exit_t": last["t"]}


def _stats(rs: list) -> str:
    if not rs:
        return "n=0"
    mean = statistics.mean(rs)
    net = mean - COST_R
    sd = statistics.pstdev(rs) if len(rs) > 1 else 0.0
    return (f"n={len(rs)} · avg {mean:+.3f}R (net {net:+.3f}R) ± {sd:.2f} · "
            f"med {statistics.median(rs):+.2f} · min {min(rs):+.2f} · "
            f"max {max(rs):+.2f}")


def render_report(res: dict) -> str:
    out = ["# Structural backtest — mechanical skeleton only", ""]
    trades, obs, base = res["trades"], res["observations"], res["base"]
    for label, pop in (("tradable (R:R >= 2 + entry cap)", trades),
                       ("observation cohort (would NOT be traded)", obs)):
        rs = [t["r"] for t in pop]
        hits = sum(1 for t in pop if t["status"] == "target_hit")
        inv = sum(1 for t in pop if t["status"] == "invalidated")
        exp = sum(1 for t in pop if t["status"] == "expired")
        out.append(f"## {label}")
        out.append(f"- outcomes: {hits} target / {inv} invalidated / {exp} expired")
        out.append(f"- expectancy: {_stats(rs)}")
        if pop:
            years: dict = {}
            for t in pop:
                y = time.strftime("%Y", time.gmtime(t["day"]))
                years.setdefault(y, []).append(t["r"])
            for y in sorted(years):
                out.append(f"  - {y}: {_stats(years[y])}")
        out.append("")
    if base:
        ok = sum(base)
        out.append("## Base rate — close outside weekly VA (no filter)")
        out.append(f"- reached the comp30 edge before the weekly POC: "
                   f"{ok}/{len(base)} ({100 * ok / len(base):.0f}%)")
        out.append("")
    out.append(f"Rules frozen in this file's header. Cost assumption {COST_R}R "
               "per round trip. Skeleton only — the forward cards measure the "
               "full read.")
    return "\n".join(out)


def fetch_candles(years: int, getter=None) -> list:
    from openinterests.data.adapters import binance
    from openinterests.data.http import get_json
    getter = getter or get_json
    now = int(time.time())
    out, frm = [], now - years * 365 * DAY
    while frm < now:
        chunk = binance.fetch_candles("4h", frm, min(frm + 240 * DAY, now),
                                      getter=getter)
        if not chunk:
            break
        out.extend(c for c in chunk if not out or c["t"] > out[-1]["t"])
        frm = out[-1]["t"] + H4
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candles", help="JSON file of 4h candles (offline mode)")
    ap.add_argument("--fetch", action="store_true", help="fetch from Binance (VPS)")
    ap.add_argument("--years", type=int, default=3)
    args = ap.parse_args(argv)
    if args.candles:
        candles = json.loads(Path(args.candles).read_text(encoding="utf-8"))
    elif args.fetch:
        candles = fetch_candles(args.years)
        print(f"fetched {len(candles)} x 4h candles")
    else:
        ap.error("need --candles or --fetch")
    print(render_report(run_backtest(candles)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
