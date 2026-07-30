#!/usr/bin/env python3
"""Paper executor: realized vs geometric R:R per EXECUTION POLICY, on the
cards journal. Measurement only — no orders, no capital, no behavior change.

WHY. The cards measure the PLAN (touch at the trigger). The best traders'
main R:R lever is the ENTRY: buying the retest near the invalidation instead
of chasing the stop-through. Whether that lever pays on OUR plans is an
empirical question — a retest limit gets a better price but misses the
runners that never pull back. This script replays every filled card under
three policies and reports both per-fill and PER-SIGNAL expectancy (the
honest comparator: a policy that skips winners must pay for it).

Policies (cards are breakout plans, so a maker entry only exists on the
pullback — you cannot rest a bid at a level price approaches from below):
  touch    stop-market at the trigger (the card's own semantics): taker fee
           + slippage both sides. Baseline.
  retest0  after the trigger first touches, a maker limit AT the trigger:
           fills on the next candle that trades back through it. Maker fee
           in, taker out.
  retest38 maker limit at trigger - 38.2% of the trigger->invalidation
           distance: better price, smaller risk, lower fill rate.
Conservative rules, same spirit as the resolver (SPEC 5.6): a candle
touching both invalidation and target resolves invalidated; a retest limit
is cancelled (no_fill) if the invalidation trades before the fill; fills
require trading THROUGH the limit, not just touching it.

Costs (cost_per_trade.py, HL perps base tier): taker 0.045%/side +
slippage 0.01%/side; maker 0.015%/side, no slippage.

Usage (VPS — HL API geo-blocked elsewhere):
  PYTHONPATH=src python analysis/paper_executor.py [--journal data/cards.jsonl]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.cards import journal as journal_mod
from openinterests.cards.resolver import INTERVAL, fetch_hl_candles, parse_iso

TAKER_PCT = 0.045 + 0.01   # fee + slippage, per side
MAKER_PCT = 0.015          # per side, no slippage assumed
RETEST_DEPTH = 0.382       # of the trigger->invalidation distance

POLICIES = ("touch", "retest0", "retest38", "morning")
MORNING_UTC_S = 6 * 3600 + 1800  # 06:30 UTC — the brief's publication time


def _cost_r(entry: float, exit_px: float, inv: float,
            in_pct: float, out_pct: float) -> float:
    """Fees+slippage expressed in R units of THIS entry's risk."""
    risk = abs(entry - inv)
    return (in_pct / 100 * entry + out_pct / 100 * exit_px) / risk


def simulate_policy(card: dict, candles: list, policy: str) -> dict:
    """Replay one directional card under one policy. Returns
    {status, r_gross, r_net, entry} — status no_fill when the policy never
    enters (its R counts as 0 in per-signal expectancy)."""
    zone = card["entry_zone"]
    inv = card["invalidation"]
    long = card["direction"] == "long"
    sign = 1.0 if long else -1.0
    trigger = zone["max"] if long else zone["min"]
    target = min(card["targets"]) if long else max(card["targets"])
    created = parse_iso(card["created_at"]).timestamp()
    expiry = parse_iso(card["horizon_expiry"]).timestamp()
    window = [c for c in candles if created <= c["t"] and c["t"] < expiry]

    if policy == "morning":
        # The human-latency policy: the trigger touches while the reader
        # sleeps; entry is a market order at the OPEN of the first candle at
        # or after the NEXT 06:30 UTC (the brief's publication time),
        # whatever the price has drifted to. Prices the gap between the
        # plan's touch and the reader's morning. Taker both sides.
        touched_at = None
        for c in window:
            hit_inv = c["l"] <= inv <= c["h"]
            hit_tgt = c["l"] <= target <= c["h"]
            if touched_at is None:
                if c["l"] <= trigger <= c["h"]:
                    touched_at = c["t"]
                elif hit_inv:
                    return {"status": "no_fill"}
                continue
            day = touched_at - touched_at % 86400
            wake = day + MORNING_UTC_S
            if wake <= touched_at:
                wake += 86400
            if c["t"] < wake:
                # still asleep: the plan can die or run without us
                if hit_inv or hit_tgt:
                    return {"status": "no_fill"}
                continue
            entry = float(c["o"])
            if (entry <= inv if long else entry >= inv):
                return {"status": "no_fill"}  # gapped past the stop overnight
            if hit_inv:  # same-candle rule after entry: conservative
                return _exit(entry, inv, inv, sign, TAKER_PCT, TAKER_PCT,
                             "invalidated")
            if hit_tgt:
                return _exit(entry, target, inv, sign, TAKER_PCT, TAKER_PCT,
                             "target_hit")
            return _walk(window, c, entry, inv, target, long, sign,
                         TAKER_PCT)
        return {"status": "no_fill"}

    if policy == "touch":
        limit, needs_touch_first, in_pct = trigger, False, TAKER_PCT
    elif policy == "retest0":
        limit, needs_touch_first, in_pct = trigger, True, MAKER_PCT
    else:  # retest38
        limit = trigger - sign * RETEST_DEPTH * abs(trigger - inv)
        needs_touch_first, in_pct = True, MAKER_PCT

    touched = False
    entry = None
    for c in window:
        hit_inv = c["l"] <= inv <= c["h"]
        hit_tgt = c["l"] <= target <= c["h"]
        if entry is None:
            first_touch = c["l"] <= trigger <= c["h"]
            if not touched:
                if first_touch:
                    touched = True
                    if not needs_touch_first:
                        entry = trigger  # stop-through fill, this candle
                    elif hit_inv:
                        return {"status": "no_fill"}  # dead before any retest
                    continue
                if hit_inv:
                    return {"status": "no_fill"}  # plan died untouched
                continue
            # armed: waiting for the pullback to trade THROUGH the limit
            through = c["l"] < limit if long else c["h"] > limit
            if through:
                entry = limit
                if hit_inv:  # same-candle rule: conservative
                    return _exit(entry, inv, inv, sign, in_pct, TAKER_PCT,
                                 "invalidated")
                if hit_tgt:
                    return _exit(entry, target, inv, sign, in_pct, TAKER_PCT,
                                 "target_hit")
                continue
            if hit_inv:
                return {"status": "no_fill"}  # cancelled: level disproved first
            continue
        if hit_inv:  # same-candle rule folds in: invalidated wins
            return _exit(entry, inv, inv, sign, in_pct, TAKER_PCT, "invalidated")
        if hit_tgt:
            return _exit(entry, target, inv, sign, in_pct, TAKER_PCT, "target_hit")
    if entry is None:
        return {"status": "no_fill"}
    last = window[-1]["c"] if window else entry
    return _exit(entry, float(last), inv, sign, in_pct, TAKER_PCT, "expired")


def _walk(window, entry_candle, entry, inv, target, long, sign,
          in_pct) -> dict:
    """Walk the candles after an entry candle to the exit (morning policy)."""
    started = False
    for c in window:
        if not started:
            started = c["t"] == entry_candle["t"]
            if not started:
                continue
            continue  # entry candle itself already checked by the caller
        if c["l"] <= inv <= c["h"]:
            return _exit(entry, inv, inv, sign, in_pct, TAKER_PCT, "invalidated")
        if c["l"] <= target <= c["h"]:
            return _exit(entry, target, inv, sign, in_pct, TAKER_PCT, "target_hit")
    last = window[-1]["c"] if window else entry
    return _exit(entry, float(last), inv, sign, in_pct, TAKER_PCT, "expired")


def _exit(entry, exit_px, inv, sign, in_pct, out_pct, status) -> dict:
    risk = abs(entry - inv)
    gross = sign * (exit_px - entry) / risk
    net = gross - _cost_r(entry, exit_px, inv, in_pct, out_pct)
    return {"status": status, "entry": entry,
            "r_gross": round(gross, 4), "r_net": round(net, 4)}


def run(journal_path, *, fetcher=fetch_hl_candles, poster=None,
        now_ts: "int | None" = None) -> str:
    """Replay every filled-or-resolved directional card; render the report."""
    import time as _time
    now_ts = now_ts or int(_time.time())
    states = journal_mod.cards_state(journal_mod.load_events(journal_path))
    cards = [s["card"] for s in states.values()
             if s["card"]["direction"] != "flat"
             and s["status"] in ("filled", "invalidated", "target_hit", "expired")]
    out = ["# Paper executor — realized R by execution policy",
           f"(cards replayed: {len(cards)}; no_fill counts 0 in per-signal "
           "expectancy — a policy pays for the winners it skips)", ""]
    if not cards:
        out.append("Nothing to replay yet: no filled or resolved cards.")
        return "\n".join(out)
    results: dict = {p: [] for p in POLICIES}
    for card in cards:
        start_ms = int(parse_iso(card["created_at"]).timestamp() * 1000)
        end_ms = int(min(parse_iso(card["horizon_expiry"]).timestamp(),
                         now_ts) * 1000)
        kw = {"poster": poster} if poster is not None else {}
        candles = fetcher(card["asset"], INTERVAL.get(card["timeframe"], "1h"),
                          start_ms, end_ms, **kw)
        for p in POLICIES:
            results[p].append(simulate_policy(card, candles, p))
    for p in POLICIES:
        rs = results[p]
        fills = [r for r in rs if r["status"] != "no_fill"]
        nets = [r["r_net"] for r in fills]
        per_signal = sum(nets) / len(rs) if rs else 0.0
        hit = sum(1 for r in fills if r["status"] == "target_hit")
        out.append(f"## {p}")
        out.append(f"- fills {len(fills)}/{len(rs)} · target-hit {hit}"
                   + (f" · avg net {statistics.mean(nets):+.3f}R"
                      f" · med {statistics.median(nets):+.2f}R" if nets else ""))
        out.append(f"- per-signal expectancy: {per_signal:+.3f}R  <- comparator")
        out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--journal", default="data/cards.jsonl")
    args = ap.parse_args(argv)
    print(run(Path(args.journal)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
