#!/usr/bin/env python3
"""Backtest of the brief's MECHANICAL skeleton — pre-registered protocols.

WHAT THIS TESTS (and what it does not). The full product (LLM read, flow
confluence, grades) cannot be backtested honestly: the model's training
covers the test period (look-ahead contamination) and several flow inputs
(order book, option chains, L/S beyond 30d, OPEN INTEREST beyond 30d) are
not archived — those stay forward-only, measured by the cards. This script
tests the deterministic skeleton and the confirmations that ARE
reconstructable from history: price/volume/taker-delta (Binance klines)
and funding (full history served).

--- P3 RE-MEASUREMENT (2026-08-11, second and last token of 2026Q3) ---
The volume profile these protocols read was demonstrated wrong: `vprofile`
books a candle's whole volume at (h+l+c)/3, collapsing a seven-bin profile
into two and misplacing the value area by three bins on the 1h candles
these levels are built from. Re-run with `--profile spread` on 2026-08-12.

THE CORRECTION MAKES V1 WORSE, NOT BETTER.

                        control (point)   re-measured (spread)
  tradable              n=64  net -0.227R  n=40  net -0.579R
  observation           n=111 net +0.022R  n=142 net -0.154R
  base rate                        37%              38%
  V5 funding, OOS       net +0.075R        net +0.075R (identical)

Reading, in order of what it costs us to admit:

1. NO FAMILY IS RESURRECTED. The corrected value area is wider and better
   located, which moves both the target (comp30 edge) and the
   invalidation (weekly POC): fewer setups clear R:R >= 2 (64 -> 40) and
   the ones that do are markedly worse. The observation cohort, the one
   that used to look mildly positive, turns negative. V1-V4 stay dead and
   are now dead on a correct instrument.

2. V5 IS UNTOUCHED, to the digit, because the funding family never read
   the volume profile for its levels — so the re-measurement simply does
   not apply to it. Its recorded verdict stands unchanged rather than
   re-confirmed; those are different things.

3. THE P1 CONTROL DID NOT REPRODUCE EXACTLY: n=64 / -0.227R net against a
   recorded n=65 / -0.240R net. The gap is explained by the data window
   MOVING — the script fetches `--years 3` from the day it runs, so a run
   on 2026-08-12 covers thirteen days the 2026-07-30 run did not. That
   explanation is plausible and it is also a real defect: this instrument
   has NO FROZEN DATASET, so it cannot be exactly re-calibrated, and P1's
   "reproduce a known result" is only approximately checkable here. The
   re-measurement above is read as VALID because the control lands within
   one trade and 0.013R of the record and the re-measured effect is
   twenty-seven times that gap — but a smaller effect would not have been
   readable, and that is a limitation of the instrument, not a footnote.

The token is spent. Nothing reopens before October, whatever anyone
thinks of these numbers afterwards.

--- PROTOCOL V1 (frozen 2026-07-30, first run 12:08Z, results recorded) ---
Single config: entry at the daily close beyond the weekly value edge,
target = comp30 edge, invalidation = weekly POC, TOUCH semantics, R:R >= 2
+ entry cap, 5-day expiry. Result: tradable n=65, -0.120R gross / -0.240R
net; observation n=107, +0.147R gross; base rate 37%.

--- PROTOCOL V2 (grid; declared 2026-07-30 AFTER seeing V1 — a separate,
pre-registered hypothesis set, not a silent retuning) ---
Grid of 12 structural configs, each with an economic rationale:
- exit:  "touch" (card semantics) vs "close" (invalidation only on a daily
  close beyond the level — the brief's own reader rule; hypothesis: touch
  stops die on wicks, V1's dominant loss mode).
- inv:   "wpoc" (weekly POC, tight), "cpoc" (comp30 POC, structural, wider),
  "pct1" (1% beyond the broken level — survives typical wick noise).
- entry: "close" (act on the printed daily close) vs "retest" (first 4h
  candle that touches the broken level and closes back beyond it within 2
  days; no retest -> no trade. Hypothesis: better price, fewer chases).
Selection filters, evaluated per signal and applied ONE at a time:
- taker:  breakout day's taker-buy share > 50% for longs (< for shorts) —
  a breakout nobody aggressed is suspect.
- volume: breakout day volume above the median of the prior 20 days —
  participation confirms acceptance.
- trend:  daily close on the trade's side of the EMA50(1d) — don't fade
  the higher timeframe.
- funding_ok: skip longs with funding above the 90th trailing percentile
  (shorts below the 10th) — crowded carry fades breakouts.
DISCIPLINE: exploration on the IN-SAMPLE half (trades before 2025-01-01);
the OUT-OF-SAMPLE half is read ONCE, for the single selected config+filter,
at the end. All cells are reported, selected or not. Survival bar: net of
0.12R costs, n >= 30 in-sample, positive in BOTH halves to be promoted.
Anything promoted is still only a hypothesis until forward cards confirm.

--- PROTOCOL V3 (declared 2026-07-30 after V2's recorded OOS failure; third
hypothesis family — the false-discovery risk COMPOUNDS with each protocol,
so the same bar applies and the count is stated) ---
Motivation from V1's recorded numbers, not from V2's cells: 63% of value-
area breakout closes returned to the weekly POC before reaching the comp
edge, and the near-target observation cohort hit 67% — the market mean-
reverts more than it follows through. V3 therefore tests the OPPOSITE
family, conditioned on an explicit regime classifier:
- Mean-reversion signal: daily close ABOVE the weekly VAH -> SHORT back to
  the weekly POC (mirrored for closes below the VAL). Entry at the close;
  target = weekly POC; invalidation "cedge" = the comp30 edge (the level
  that proves a real breakout) or "pct15" = 1.5% beyond the entry. TOUCH
  semantics; 5-day expiry. NO R:R >= 2 filter — the MR geometry is
  high-hit-rate/low-R by construction; the R distribution is reported.
- Momentum representative: the V1 config itself (the product's actual
  mechanical rule) — NOT re-selected from the V2 grid, to avoid re-mining.
- Regime classifier (history-only, no look-ahead): Kaufman efficiency
  ratio over 20 daily closes; a day is "trending" when its ER sits above
  the median of the trailing 90 ER values, else "ranging". Hypothesis:
  momentum earns in trending regimes, mean-reversion in ranging ones.
- Cells: 3 configs x {all, trending, ranging} = 9, explored IN-SAMPLE
  (pre-2025) only; every cell reported; single OOS read for the best
  eligible cell (n >= 30 IS); promotion bar unchanged (net > 0 both
  halves). Direction split is reported as a diagnostic, never used for
  selection.

--- PROTOCOL V4 (declared 2026-07-30; FOURTH protocol on this data, count
stated. Hypotheses come from an EXTERNAL framework written before our
results — Tradingriot's auction-market rules — not mined from our own
grids: Rule 1 (re-acceptance into balance -> rotation to the other side),
Rule 5 (real breakouts show time+volume acceptance at the edge first)) ---
Three cells, touch semantics, 5-day expiry, no R:R filter (distributions
reported), one open trade per direction:
- "wickfail":  day's extreme pokes beyond the weekly value edge but the day
  CLOSES back inside -> trade the rotation toward the OPPOSITE value edge;
  entry = the close, invalidation = the poke extreme.
- "closefail": yesterday closed OUTSIDE its weekly value edge, today closes
  back INSIDE -> same rotation trade; invalidation = the two-day extreme.
- "accept2":   two CONSECUTIVE daily closes beyond the edge (acceptance)
  -> breakout entry at the second close, target = comp30 edge,
  invalidation = the value edge itself (re-entry into value = wrong).
Same discipline: IS exploration, every cell reported, single OOS read of
the best eligible cell (n >= 30 IS), promotion bar net > 0 in both halves.

--- PROTOCOL V5 (declared 2026-07-30; FIFTH protocol on this data, count
stated. This is the FLOW family explicitly reserved when the price-level
search closed — a different data axis (funding), not a fifth mining pass on
the same price levels. External economic hypothesis, older than this repo:
extreme funding = crowded carry; the crowd pays to stay, its position is
fragile, fading the extreme captures the unwind) ---
Signal, evaluated once per completed UTC day at its close, from the LAST
funding settlement's trailing-90d percentile (270 prints):
  pctile >= p          -> SHORT at the daily close (crowded longs)
  pctile <= 100 - p    -> LONG  at the daily close (crowded shorts)
Risk unit = ATR14 (daily true ranges) at signal — flow signals carry no
natural structural level, so R is ATR-normalized by construction.
Cells: p in {90, 97.5} x exit in {h3, h5, brkt} = 6:
  h3 / h5 : time exit at the daily close 3 / 5 days later, R = move/ATR14.
  brkt    : bracket, target +2*ATR / stop -1*ATR, touch semantics, 5-day
            expiry (mirrors the product's swing R:R-2 geometry).
One position at a time (a persistent extreme must not pyramid: while a
trade is open, signals are skipped). Direction split reported as a
diagnostic, never used for selection. Same discipline: IS exploration,
every cell reported, single OOS read of the best eligible cell (n >= 30
IS), promotion bar net > 0 in both halves after 0.12R costs.

RECORDED RESULTS (all runs 2026-07-30 on the VPS, 3y of Binance 4h data):
- V1: tradable net -0.240R (n=65); observation net +0.027R; base rate 37%.
- V2: best IS cell touch/pct1/retest +0.183R net -> OOS -0.660R. Nothing
  passes the bar. The IS "edge" was noise — the split caught it.
- V4: first family with ALL in-sample cells net-positive (wickfail
  +0.090R n=152, closefail +0.234R n=98, accept2 +0.146R n=41) — but the
  selected cell (closefail) reads -0.160R net OOS (n=92, gross -0.040R).
  Not promoted. The AMT rotation grammar is the least-bad mechanical
  family (gross breakeven OOS) yet still fails the bar net of costs:
  it survives as prompt/grade discipline for the selection layer, not
  as a standalone rule. Price-level mechanical search CLOSED after four
  protocols.
- V5 (run 15:10Z): best IS cell p97.5/brkt +0.067R net -> OOS -0.293R net
  (n=33). NOT promoted. Diagnostic (not a selector, pre-registered): the
  LONG side (fading crowded shorts) was IS-positive in 5/6 cells while
  shorts dragged — noted for the record only; selecting on it post-hoc
  would be exactly the V2 mining trap. The flow family is now recorded
  and closed: ALL mechanical families on this data (price V1-V4, flow V5)
  fail the promotion bar net of costs. The edge burden is entirely on the
  forward selection layer.
- V3: no cell net-positive even in-sample (best: mr/cedge/trending
  -0.049R net IS, -0.304R OOS). The regime hypothesis inverted (MR worse
  in ranging). CONCLUSION, closing the mechanical search: structure
  levels alone — breakout or fade, any stop, any entry, any regime —
  carry NO edge net of costs on BTC at the swing horizon. The edge, if
  any, must come from the selection layer (read, flows, gamma, OI),
  which only the forward cards can measure. Further families would only
  harvest false positives (three protocols already ran on this data).

Usage:
  python analysis/backtest_structure.py --candles FILE.json         # V1
  python analysis/backtest_structure.py --fetch --years 3           # V1
  python analysis/backtest_structure.py --fetch --years 3 --grid    # V2
  python analysis/backtest_structure.py --fetch --years 3 --v3      # V3
"""
from __future__ import annotations

import argparse
import bisect
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.data.compute.structure import spread_profile, vprofile

#: WHICH volume-profile primitive the run uses (P3 re-measurement,
#: 2026-08-11, second and last token of 2026Q3).
#:
#: These protocols judged families against structure levels — weekly
#: value edges, POC — computed by `vprofile`, which books a candle's
#: whole volume at (h+l+c)/3. That was DEMONSTRATED wrong the same day:
#: on the 1h candles those levels are built from, it collapses a
#: seven-bin profile into two and misplaces the value area by three bins
#: (tests/test_volume_profile.py). Cited code, written derivation, a
#: test failing before and passing after — P3's three conditions.
#:
#: The default stays `vprofile` ON PURPOSE. The recorded V1-V5 verdicts
#: must keep reproducing off the primitive that produced them, because a
#: re-measurement whose CONTROL has silently moved measures nothing. Run
#: `--profile spread` for the re-measurement and `--profile point` for
#: the P1 calibration that must precede it.
PROFILES = {"point": vprofile, "spread": spread_profile}
PROFILE = vprofile

H4 = 4 * 3600
DAY = 86400
WEEK_CANDLES = 42     # 7d of 4h
COMP_CANDLES = 180    # 30d of 4h
EXPIRY_CANDLES = 30   # 5 days
COST_R = 0.12         # round-trip cost, swing midpoint (cost_per_trade.py)
RR_MIN = 2.0
RETEST_WINDOW = 12    # 4h candles (2 days) to wait for a retest entry
SPLIT_TS = 1735689600  # 2025-01-01T00:00Z — in-sample before, out-of-sample after

V1_CONFIG = {"exit": "touch", "inv": "wpoc", "entry": "close"}
CONFIGS = [{"exit": e, "inv": i, "entry": en}
           for e in ("touch", "close")
           for i in ("wpoc", "cpoc", "pct1")
           for en in ("close", "retest")]
FILTER_NAMES = ("taker", "volume", "trend", "funding_ok")


def daily_groups(candles: list) -> list:
    """[(day_start_ts, [candles of that UTC day])], only complete 6-candle days."""
    groups: dict = {}
    for c in candles:
        groups.setdefault(c["t"] - (c["t"] % DAY), []).append(c)
    return [(d, sorted(cs, key=lambda x: x["t"]))
            for d, cs in sorted(groups.items()) if len(cs) == 6]


def _day_stats(days: list) -> tuple:
    """Per-day (volumes, taker-buy shares, EMA50 of daily closes), aligned."""
    vols, takers, closes, emas = [], [], [], []
    k = 2 / 51
    ema = None
    for _, dc in days:
        vol = sum(float(c.get("vb", 0)) + float(c.get("vs", 0)) for c in dc)
        vb = sum(float(c.get("vb", 0)) for c in dc)
        close = float(dc[-1]["c"])
        vols.append(vol)
        takers.append(vb / vol if vol else 0.5)
        closes.append(close)
        ema = close if ema is None else close * k + ema * (1 - k)
        emas.append(ema)
    return vols, takers, closes, emas


def efficiency_ratio(closes: list, n: int = 20) -> list:
    """Kaufman ER per day: |net change over n| / sum(|daily changes|) over n.
    1.0 = pure trend, ~0 = pure chop. None until n+1 closes exist."""
    out = []
    for i in range(len(closes)):
        if i < n:
            out.append(None)
            continue
        net = abs(closes[i] - closes[i - n])
        path = sum(abs(closes[j] - closes[j - 1]) for j in range(i - n + 1, i + 1))
        out.append(net / path if path else 0.0)
    return out


def regimes(closes: list, n: int = 20, window: int = 90) -> list:
    """'trending' | 'ranging' | None per day: ER vs the median of its own
    trailing `window` values (history-only — no look-ahead)."""
    er = efficiency_ratio(closes, n)
    out = []
    for i, v in enumerate(er):
        past = [x for x in er[max(0, i - window):i] if x is not None]
        if v is None or len(past) < 30:
            out.append(None)
        else:
            out.append("trending" if v > statistics.median(past) else "ranging")
    return out


def rolling_funding_pctile(funding: list, window: int = 270) -> tuple:
    """(sorted settlement ts, pctile of each settlement vs its trailing window)."""
    rows = sorted(funding, key=lambda f: f["t"])
    ts = [r["t"] for r in rows]
    rates = [float(r["fr"]) for r in rows]
    pct = []
    for i, cur in enumerate(rates):
        lo = max(0, i + 1 - window)
        win = rates[lo:i + 1]
        pct.append(100 * sum(1 for r in win if r <= cur) / len(win))
    return ts, pct


def _funding_pct_at(fp: "tuple | None", ts: int) -> "float | None":
    if not fp:
        return None
    fts, fpct = fp
    i = bisect.bisect_right(fts, ts) - 1
    return fpct[i] if i >= 0 else None


def run_backtest(candles: list, config: dict = V1_CONFIG,
                 funding_pct: "tuple | None" = None) -> dict:
    """Pure engine: candles + config -> {trades, observations, base}."""
    candles = sorted(candles, key=lambda c: c["t"])
    index = {c["t"]: i for i, c in enumerate(candles)}
    days = daily_groups(candles)
    vols, takers, closes, emas = _day_stats(days)
    reg = regimes(closes)

    trades, observations, base = [], [], []
    open_dir: dict = {}

    for di, (day_start, day_candles) in enumerate(days):
        close_candle = day_candles[-1]
        i_close = index[close_candle["t"]]
        hist = candles[max(0, i_close + 1 - COMP_CANDLES):i_close + 1]
        if len(hist) < COMP_CANDLES:
            continue
        vp_w = PROFILE(hist[-WEEK_CANDLES:])
        vp_c = PROFILE(hist)
        if None in (vp_w["val"], vp_w["vah"], vp_w["poc"],
                    vp_c["val"], vp_c["vah"], vp_c["poc"]):
            continue
        close = float(close_candle["c"])

        if close > vp_w["vah"]:
            direction, level, target = "long", vp_w["vah"], vp_c["vah"]
        elif close < vp_w["val"]:
            direction, level, target = "short", vp_w["val"], vp_c["val"]
        else:
            continue

        inv = {"wpoc": vp_w["poc"], "cpoc": vp_c["poc"],
               "pct1": level * (0.99 if direction == "long" else 1.01)}[config["inv"]]

        # Base rate (unfiltered, V1 semantics) — only for the V1 config so the
        # number stays comparable across runs.
        if config == V1_CONFIG:
            base.append(_race(candles, i_close + 1, direction, target, vp_w["poc"]))

        # Entry mechanics.
        if config["entry"] == "close":
            entry, start = close, i_close + 1
        else:  # retest: touch the broken level, close back beyond it
            entry = start = None
            for j in range(i_close + 1,
                           min(i_close + 1 + RETEST_WINDOW, len(candles))):
                c = candles[j]
                touched = (c["l"] <= level if direction == "long"
                           else c["h"] >= level)
                held = (float(c["c"]) > level if direction == "long"
                        else float(c["c"]) < level)
                if touched and held:
                    entry, start = float(c["c"]), j + 1
                    break
            if entry is None:
                continue  # no retest -> no trade (measured policy)

        if direction == "long" and not (inv < entry < target):
            continue
        if direction == "short" and not (target < entry < inv):
            continue
        risk = abs(entry - inv)
        if not risk:
            continue
        rr = abs(target - entry) / risk
        cap = (target + 2 * inv) / 3
        tradable = rr >= RR_MIN and (entry <= cap if direction == "long"
                                     else entry >= cap)
        if open_dir.get(direction) and open_dir[direction] > close_candle["t"]:
            continue

        fpct = _funding_pct_at(funding_pct, day_start + DAY)
        vol_med = statistics.median(vols[max(0, di - 20):di]) if di >= 5 else None
        flags = {
            "taker": (takers[di] > 0.5) == (direction == "long"),
            "volume": vol_med is not None and vols[di] > vol_med,
            "trend": (close > emas[di]) == (direction == "long"),
            "funding_ok": fpct is None or (
                fpct <= 90 if direction == "long" else fpct >= 10),
        }
        rec = _simulate(candles, start, direction, entry, target, inv,
                        exit_mode=config["exit"])
        rec.update({"day": day_start, "rr_at_entry": round(rr, 2),
                    "flags": flags, "regime": reg[di]})
        if tradable:
            trades.append(rec)
            open_dir[direction] = rec["exit_t"]
        else:
            observations.append(rec)
    return {"trades": trades, "observations": observations, "base": base}


def run_backtest_mr(candles: list, inv_mode: str = "cedge") -> dict:
    """PROTOCOL V3 mean-reversion family: fade the value-area breakout back
    to the weekly POC. Touch semantics, no R:R filter (reported instead)."""
    candles = sorted(candles, key=lambda c: c["t"])
    index = {c["t"]: i for i, c in enumerate(candles)}
    days = daily_groups(candles)
    _, _, closes, _ = _day_stats(days)
    reg = regimes(closes)

    trades = []
    open_dir: dict = {}
    for di, (day_start, day_candles) in enumerate(days):
        close_candle = day_candles[-1]
        i_close = index[close_candle["t"]]
        hist = candles[max(0, i_close + 1 - COMP_CANDLES):i_close + 1]
        if len(hist) < COMP_CANDLES:
            continue
        vp_w = PROFILE(hist[-WEEK_CANDLES:])
        vp_c = PROFILE(hist)
        if None in (vp_w["val"], vp_w["vah"], vp_w["poc"],
                    vp_c["val"], vp_c["vah"]):
            continue
        close = float(close_candle["c"])
        if close > vp_w["vah"]:      # extension up -> fade it short
            direction, target = "short", vp_w["poc"]
            inv = vp_c["vah"] if inv_mode == "cedge" else close * 1.015
            ok = target < close < inv
        elif close < vp_w["val"]:    # extension down -> fade it long
            direction, target = "long", vp_w["poc"]
            inv = vp_c["val"] if inv_mode == "cedge" else close * 0.985
            ok = inv < close < target
        else:
            continue
        if not ok or not abs(close - inv):
            continue
        if open_dir.get(direction) and open_dir[direction] > close_candle["t"]:
            continue
        rec = _simulate(candles, i_close + 1, direction, close, target, inv,
                        exit_mode="touch")
        rr = abs(target - close) / abs(close - inv)
        rec.update({"day": day_start, "rr_at_entry": round(rr, 2),
                    "flags": {}, "regime": reg[di]})
        trades.append(rec)
        open_dir[direction] = rec["exit_t"]
    return {"trades": trades, "observations": [], "base": []}


def run_backtest_v4(candles: list, mode: str) -> dict:
    """PROTOCOL V4 cells: AMT failure-rotation and acceptance-breakout."""
    candles = sorted(candles, key=lambda c: c["t"])
    index = {c["t"]: i for i, c in enumerate(candles)}
    days = daily_groups(candles)

    trades = []
    open_dir: dict = {}
    prev = None  # (close, vah, val, day_high, day_low)
    for day_start, day_candles in days:
        close_candle = day_candles[-1]
        i_close = index[close_candle["t"]]
        hist = candles[max(0, i_close + 1 - COMP_CANDLES):i_close + 1]
        if len(hist) < COMP_CANDLES:
            continue
        vp_w = PROFILE(hist[-WEEK_CANDLES:])
        vp_c = PROFILE(hist)
        if None in (vp_w["val"], vp_w["vah"], vp_c["val"], vp_c["vah"]):
            prev = None
            continue
        close = float(close_candle["c"])
        day_high = max(float(c["h"]) for c in day_candles)
        day_low = min(float(c["l"]) for c in day_candles)
        vah, val = vp_w["vah"], vp_w["val"]
        inside = val < close < vah

        sig = None  # (direction, entry, target, inv)
        if mode == "wickfail" and inside:
            if day_high > vah and close < vah:
                sig = ("short", close, val, day_high)
            elif day_low < val and close > val:
                sig = ("long", close, vah, day_low)
        elif mode == "closefail" and inside and prev:
            p_close, p_vah, p_val, p_high, p_low = prev
            if p_close > p_vah:      # was accepted-out above, now back inside
                sig = ("short", close, val, max(p_high, day_high))
            elif p_close < p_val:
                sig = ("long", close, vah, min(p_low, day_low))
        elif mode == "accept2" and prev:
            p_close, p_vah, p_val, _, _ = prev
            if close > vah and p_close > p_vah:
                sig = ("long", close, vp_c["vah"], vah)
            elif close < val and p_close < p_val:
                sig = ("short", close, vp_c["val"], val)
        prev = (close, vah, val, day_high, day_low)

        if sig is None:
            continue
        direction, entry, target, inv = sig
        ok = (inv < entry < target) if direction == "long" else (target < entry < inv)
        if not ok or not abs(entry - inv):
            continue
        if open_dir.get(direction) and open_dir[direction] > close_candle["t"]:
            continue
        rec = _simulate(candles, i_close + 1, direction, entry, target, inv,
                        exit_mode="touch")
        rec.update({"day": day_start,
                    "rr_at_entry": round(abs(target - entry) / abs(entry - inv), 2),
                    "flags": {}, "regime": None})
        trades.append(rec)
        open_dir[direction] = rec["exit_t"]
    return {"trades": trades, "observations": [], "base": []}


def run_protocol_v4(candles: list) -> str:
    """PROTOCOL V4: externally-motivated AMT cells, same IS/OOS discipline."""
    out = ["# Structural backtest — PROTOCOL V4 (AMT: failure rotation & acceptance)",
           "", "## In-sample cells (trades before 2025-01-01) — every cell"]
    cells = []
    for mode in ("wickfail", "closefail", "accept2"):
        trades = run_backtest_v4(candles, mode)["trades"]
        is_t = [t for t in trades if t["day"] < SPLIT_TS]
        oos_t = [t for t in trades if t["day"] >= SPLIT_TS]
        cells.append((mode, is_t, oos_t))
        out.append(f"- {mode:10} IS {_stats([t['r'] for t in is_t])}")
    eligible = [c for c in cells if len(c[1]) >= 30]
    if not eligible:
        out.append("\nNo cell reaches n>=30 in-sample — nothing selectable.")
        return "\n".join(out)
    mode, best_is, best_oos = max(eligible,
                                  key=lambda c: _net([t["r"] for t in c[1]]))
    hits = sum(1 for t in best_is if t["status"] == "target_hit")
    out += ["", f"## Selected in-sample cell: {mode}",
            f"- IS {_stats([t['r'] for t in best_is])} · hit rate "
            f"{hits}/{len(best_is)}", "",
            f"## OUT-OF-SAMPLE — single read: {mode}",
            f"- OOS {_stats([t['r'] for t in best_oos])}", "",
            "Promotion bar: net > 0 in BOTH halves, n >= 30 IS / >= 15 OOS. "
            "FOURTH protocol on this data; hypotheses from an external "
            "framework (Tradingriot AMT rules), not mined from our grids.",
            f"Costs {COST_R}R/trade."]
    return "\n".join(out)


def run_protocol_v3(candles: list) -> str:
    """PROTOCOL V3: momentum (V1 config) vs mean-reversion, by regime."""
    fams = [("momentum(V1)", run_backtest(candles)["trades"]),
            ("mr/cedge", run_backtest_mr(candles, "cedge")["trades"]),
            ("mr/pct15", run_backtest_mr(candles, "pct15")["trades"])]
    out = ["# Structural backtest — PROTOCOL V3 (regime: momentum vs mean-reversion)",
           "", "## In-sample cells (trades before 2025-01-01) — every cell"]
    cells = []
    for fname, trades in fams:
        is_t = [t for t in trades if t["day"] < SPLIT_TS]
        oos_t = [t for t in trades if t["day"] >= SPLIT_TS]
        for bucket in ("all", "trending", "ranging"):
            sub_is = (is_t if bucket == "all"
                      else [t for t in is_t if t["regime"] == bucket])
            sub_oos = (oos_t if bucket == "all"
                       else [t for t in oos_t if t["regime"] == bucket])
            cells.append(((fname, bucket), sub_is, sub_oos))
            out.append(f"- {fname:13} {bucket:9} "
                       f"IS {_stats([t['r'] for t in sub_is])}")
    eligible = [c for c in cells if len(c[1]) >= 30]
    if not eligible:
        out.append("\nNo cell reaches n>=30 in-sample — nothing selectable.")
        return "\n".join(out)
    (fname, bucket), best_is, best_oos = max(
        eligible, key=lambda c: _net([t["r"] for t in c[1]]))
    longs = [t["r"] for t in best_is if t["dir"] == "long"]
    shorts = [t["r"] for t in best_is if t["dir"] == "short"]
    out += ["", f"## Selected in-sample cell: {fname} / {bucket}",
            f"- IS {_stats([t['r'] for t in best_is])}",
            f"- IS by direction (diagnostic): long {_stats(longs)} · "
            f"short {_stats(shorts)}", "",
            f"## OUT-OF-SAMPLE — single read: {fname} / {bucket}",
            f"- OOS {_stats([t['r'] for t in best_oos])}", "",
            "Promotion bar: net > 0 in BOTH halves, n >= 30 IS / >= 15 OOS. "
            "Third protocol on this data — the false-discovery risk compounds; "
            "anything promoted remains a hypothesis for the forward cards.",
            f"Costs {COST_R}R/trade."]
    return "\n".join(out)


V5_CELLS = [{"p": p, "exit": e} for p in (90.0, 97.5) for e in ("h3", "h5", "brkt")]


def _atr14(days: list, i: int) -> "float | None":
    """ATR over the 14 complete days before days[i] (true range vs prior
    close). None until 15 days of history exist — no look-ahead."""
    if i < 15:
        return None
    trs = []
    for j in range(i - 14, i):
        _, dc = days[j]
        hi = max(float(c["h"]) for c in dc)
        lo = min(float(c["l"]) for c in dc)
        pc = float(days[j - 1][1][-1]["c"])
        trs.append(max(hi - lo, abs(hi - pc), abs(lo - pc)))
    return sum(trs) / 14


def run_backtest_v5(candles: list, funding: list, cell: dict) -> list:
    """PROTOCOL V5 engine: funding-extreme fade, one position at a time.

    Returns trades [{t, dir, r, status, pct}] with r in ATR14 units.
    """
    candles = sorted(candles, key=lambda c: c["t"])
    index = {c["t"]: i for i, c in enumerate(candles)}
    days = daily_groups(candles)
    fp = rolling_funding_pctile(funding)
    trades: list = []
    open_until = -1  # day index until which a position blocks new signals
    for i, (d0, dc) in enumerate(days):
        if i < 15 or i <= open_until or i + 1 >= len(days):
            continue
        pct = _funding_pct_at(fp, d0 + DAY - 1)  # last settlement known at close
        if pct is None:
            continue
        if pct >= cell["p"]:
            direction, sign = "short", -1.0
        elif pct <= 100 - cell["p"]:
            direction, sign = "long", 1.0
        else:
            continue
        atr = _atr14(days, i)
        if not atr:
            continue
        entry = float(dc[-1]["c"])
        start = index.get(dc[-1]["t"])
        if start is None:
            continue
        start += 1  # first candle after the signal close
        if cell["exit"] == "brkt":
            res = _simulate(candles, start, direction, entry,
                            entry + sign * 2 * atr, entry - sign * atr, "touch")
            r, status = res["r"], res["status"]
            open_until = i + 5  # the bracket owns its 5-day expiry window
        else:
            n = 3 if cell["exit"] == "h3" else 5
            j = min(i + n, len(days) - 1)
            exit_px = float(days[j][1][-1]["c"])
            r = round(sign * (exit_px - entry) / atr, 4)
            status = cell["exit"]
            open_until = j
        trades.append({"t": d0, "dir": direction, "r": r,
                       "status": status, "pct": pct})
    return trades


def run_protocol_v5(candles: list, funding: list) -> str:
    """IS exploration over the 6 pre-registered cells, single OOS read."""
    out = ["# Structural backtest — PROTOCOL V5 (funding extremes, flow family)",
           f"(fifth protocol on this data — split {SPLIT_TS} — bar: net > 0 "
           "in BOTH halves after 0.12R costs)", "", "## In-sample cells", ""]
    best = None
    for cell in V5_CELLS:
        trades = run_backtest_v5(candles, funding, cell)
        is_rs = [t["r"] for t in trades if t["t"] < SPLIT_TS]
        name = f"p{cell['p']:g}/{cell['exit']}"
        out.append(f"- {name}: {_stats(is_rs)}")
        for d in ("long", "short"):
            drs = [t["r"] for t in trades if t["t"] < SPLIT_TS and t["dir"] == d]
            if drs:
                out.append(f"    {d}: {_stats(drs)}")
        if len(is_rs) >= 30:
            net = statistics.mean(is_rs) - COST_R
            if best is None or net > best[1]:
                best = (cell, net, name)
    out.append("")
    if best is None:
        out.append("No cell reaches n >= 30 in-sample: family not testable "
                   "at this cadence — recorded, closed.")
        return "\n".join(out)
    cell, is_net, name = best
    out.append(f"## Selected (best IS net, n >= 30): {name} ({is_net:+.3f}R net)")
    oos_rs = [t["r"] for t in run_backtest_v5(candles, funding, cell)
              if t["t"] >= SPLIT_TS]
    out.append(f"## OOS single read: {_stats(oos_rs)}")
    oos_net = (statistics.mean(oos_rs) - COST_R) if len(oos_rs) >= 15 else None
    if oos_net is not None and is_net > 0 and oos_net > 0:
        out.append(f"VERDICT: PROMOTED (IS {is_net:+.3f}R, OOS {oos_net:+.3f}R "
                   "net) — still only a hypothesis until forward cards confirm.")
    else:
        out.append("VERDICT: NOT promoted "
                   + (f"(OOS {oos_net:+.3f}R net)" if oos_net is not None
                      else f"(OOS n={len(oos_rs)} < 15)")
                   + " — the flow family joins the price families: recorded, closed.")
    return "\n".join(out)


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


def _simulate(candles, start, direction, entry, target, inv,
              exit_mode: str = "touch") -> dict:
    sign = 1.0 if direction == "long" else -1.0
    risk = abs(entry - inv)

    def r_of(px):
        return round(sign * (px - entry) / risk, 4)

    window = candles[start:start + EXPIRY_CANDLES]
    for c in window:
        hit_t = c["l"] <= target <= c["h"]
        if exit_mode == "touch":
            hit_i = c["l"] <= inv <= c["h"]
            exit_px = inv
        else:  # close: invalidation only on a DAILY close beyond the level
            day_final = c["t"] % DAY == 5 * H4
            cl = float(c["c"])
            hit_i = day_final and (cl < inv if direction == "long" else cl > inv)
            exit_px = float(c["c"])
        if hit_i:  # same-candle rule folds in here: invalidation wins
            return {"dir": direction, "status": "invalidated", "r": r_of(exit_px),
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


def _cfg_name(cfg: dict) -> str:
    return f"{cfg['exit']}/{cfg['inv']}/{cfg['entry']}"


def _net(rs: list) -> float:
    return (statistics.mean(rs) - COST_R) if rs else float("-inf")


def run_protocol(candles: list, funding: "list | None" = None) -> str:
    """PROTOCOL V2: grid in-sample, filters one at a time, single OOS read."""
    fp = rolling_funding_pctile(funding) if funding else None
    out = ["# Structural backtest — PROTOCOL V2 (grid)", "",
           "## In-sample grid (trades before 2025-01-01) — every cell"]
    cells = []
    for cfg in CONFIGS:
        res = run_backtest(candles, cfg, fp)
        is_t = [t for t in res["trades"] if t["day"] < SPLIT_TS]
        oos_t = [t for t in res["trades"] if t["day"] >= SPLIT_TS]
        cells.append((cfg, is_t, oos_t))
        out.append(f"- {_cfg_name(cfg):22} IS {_stats([t['r'] for t in is_t])}")
    eligible = [(cfg, is_t, oos_t) for cfg, is_t, oos_t in cells
                if len(is_t) >= 30]
    if not eligible:
        out.append("\nNo config reaches n>=30 in-sample — nothing selectable.")
        return "\n".join(out)
    best_cfg, best_is, best_oos = max(
        eligible, key=lambda c: _net([t["r"] for t in c[1]]))
    out += ["", f"## Selected in-sample config: {_cfg_name(best_cfg)}",
            f"- IS {_stats([t['r'] for t in best_is])}", "",
            "## Filters, one at a time, on the selected config (in-sample)"]
    best_filter, best_filter_net = None, _net([t["r"] for t in best_is])
    for fname in FILTER_NAMES:
        sub = [t for t in best_is if t["flags"].get(fname)]
        out.append(f"- {fname:11} IS {_stats([t['r'] for t in sub])}")
        if len(sub) >= 20 and _net([t["r"] for t in sub]) > best_filter_net:
            best_filter, best_filter_net = fname, _net([t["r"] for t in sub])
    sel = f"{_cfg_name(best_cfg)}" + (f" + {best_filter}" if best_filter else
                                      " (no filter improves)")
    final_oos = ([t for t in best_oos if t["flags"].get(best_filter)]
                 if best_filter else best_oos)
    out += ["", f"## OUT-OF-SAMPLE — single read: {sel}",
            f"- OOS {_stats([t['r'] for t in final_oos])}", "",
            "Promotion bar: net > 0 in BOTH halves with n >= 30 IS / >= 15 OOS. "
            "Anything promoted is a hypothesis until the forward cards confirm.",
            f"Costs {COST_R}R/trade. OI confirmation is NOT in this grid "
            "(no history served) — forward-only via the cards."]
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


def fetch_funding_all(years: int, getter=None) -> list:
    from openinterests.data.adapters import binance
    from openinterests.data.http import get_json
    getter = getter or get_json
    now = int(time.time())
    out, frm = [], now - years * 365 * DAY
    while frm < now:
        chunk = binance.fetch_funding(frm, now, getter=getter)  # <=1000 rows
        chunk = [r for r in chunk if not out or r["t"] > out[-1]["t"]]
        if not chunk:
            break
        out.extend(chunk)
        frm = out[-1]["t"] + 1
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candles", help="JSON file of 4h candles (offline mode)")
    ap.add_argument("--fetch", action="store_true", help="fetch from Binance (VPS)")
    ap.add_argument("--years", type=int, default=3)
    ap.add_argument("--grid", action="store_true", help="run PROTOCOL V2")
    ap.add_argument("--v3", action="store_true", help="run PROTOCOL V3")
    ap.add_argument("--v4", action="store_true", help="run PROTOCOL V4")
    ap.add_argument("--v5", action="store_true", help="run PROTOCOL V5 (funding)")
    ap.add_argument("--profile", choices=sorted(PROFILES), default="point",
                    help="volume-profile primitive: 'point' reproduces the "
                         "recorded verdicts (P1 calibration), 'spread' is "
                         "the P3 re-measurement")
    args = ap.parse_args(argv)
    global PROFILE
    PROFILE = PROFILES[args.profile]
    print(f"# volume profile: {args.profile} ({PROFILE.__name__})")
    funding = None
    if args.candles:
        candles = json.loads(Path(args.candles).read_text(encoding="utf-8"))
    elif args.fetch:
        candles = fetch_candles(args.years)
        print(f"fetched {len(candles)} x 4h candles")
        if args.grid or args.v5:
            funding = fetch_funding_all(args.years)
            print(f"fetched {len(funding)} funding settlements")
    else:
        ap.error("need --candles or --fetch")
    if args.v5:
        print(run_protocol_v5(candles, funding or []))
    elif args.v4:
        print(run_protocol_v4(candles))
    elif args.v3:
        print(run_protocol_v3(candles))
    elif args.grid:
        print(run_protocol(candles, funding))
    else:
        print(render_report(run_backtest(candles)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
