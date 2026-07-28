#!/usr/bin/env python3
"""Round-trip trading cost expressed in R — decision input, no conclusions.

Computes, for intraday and swing, the all-in cost of one executed setup card
(entry + exit) as a fraction of the initial risk (R), so it can be compared
directly to the expectancy the cards will measure:

    cost_R = (2 x taker fee + 2 x slippage + funding x hold hours) / stop %

Every number is an explicit, overridable assumption. Stop distance uses the
entry_ref -> invalidation distance of already-emitted cards when a journal is
available (first proxy, per the validation plan); timeframes with no emitted
cards fall back to a stated hypothesis.

Fee/funding sources (checked 2026-07-28; the official gitbook is not reachable
from the dev environment, values cross-checked on several 2026 fee guides —
re-verify against https://hyperliquid.gitbook.io/hyperliquid-docs before
freezing H1):
- Perps base tier (no volume tier, no HYPE staking, no referral): taker
  0.045%, maker 0.015%.
- Funding: paid hourly; formula baseline interest rate 0.01% per 8h
  (0.00125%/h) plus a premium term. Baseline used here as the neutral-market
  assumption; realized funding can be far above or below.

Usage: python analysis/cost_per_trade.py [--journal data/cards.jsonl] [...]
"""
from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

#: Stop distances (entry_ref -> invalidation, % of entry_ref) of the cards
#: emitted 2026-07-28 — fallback when no journal is present. Long: trigger
#: 64,000 / inv 62,700; short: trigger 62,653 / inv 64,000.
SWING_STOPS_RECORDED = (2.031, 2.150)

#: Typical holding duration in hours (SPEC horizons: intraday 4-24h capped,
#: swing 2-7 d). low / mid / high used to show the range.
HOLD_HOURS = {"intraday": (4, 8, 12), "swing": (48, 108, 168)}


def observed_stops(journal_path: Path) -> dict:
    """{timeframe: [stop %...]} from emitted cards in the journal, direction-agnostic."""
    out: dict = {}
    if not journal_path.exists():
        return out
    for ln in journal_path.read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(ln)
        except ValueError:
            continue
        if ev.get("event") != "emitted":
            continue
        c = ev["card"]
        if c["direction"] == "flat":
            continue
        entry_ref = (c["entry_zone"]["max"] if c["direction"] == "long"
                     else c["entry_zone"]["min"])
        stop_pct = 100 * abs(entry_ref - c["invalidation"]) / entry_ref
        out.setdefault(c["timeframe"], []).append(round(stop_pct, 3))
    return out


def cost_r(*, taker_pct, slip_pct, funding_pct_h, hold_h, stop_pct) -> float:
    total_pct = 2 * taker_pct + 2 * slip_pct + funding_pct_h * hold_h
    return total_pct / stop_pct


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--journal", default="data/cards.jsonl",
                    help="cards journal for observed stop distances")
    ap.add_argument("--taker-fee-pct", type=float, default=0.045,
                    help="HL perps base-tier taker fee, %% per side")
    ap.add_argument("--slippage-pct", type=float, default=0.01,
                    help="assumed slippage, %% per side (BTC book is deep)")
    ap.add_argument("--funding-pct-8h", type=float, default=0.01,
                    help="assumed funding paid, %% per 8h (HL baseline rate)")
    ap.add_argument("--intraday-stop-pct", type=float, default=0.6,
                    help="hypothesis: intraday stop distance %% (NO cards yet)")
    ap.add_argument("--swing-stop-pct", type=float, default=None,
                    help="override the observed/recorded swing stop distance")
    args = ap.parse_args(argv)

    funding_h = args.funding_pct_8h / 8
    stops = observed_stops(Path(args.journal))

    swing_pool = stops.get("swing") or list(SWING_STOPS_RECORDED)
    swing_src = ("journal" if stops.get("swing")
                 else "recorded 2026-07-28 cards (journal absent)")
    stop = {
        "swing": args.swing_stop_pct or statistics.mean(swing_pool),
        "intraday": (statistics.mean(stops["intraday"])
                     if stops.get("intraday") else args.intraday_stop_pct),
    }
    stop_src = {
        "swing": f"mean of {swing_pool} ({swing_src})"
                 if args.swing_stop_pct is None else "manual override",
        "intraday": (f"mean of {stops['intraday']} (journal)"
                     if stops.get("intraday")
                     else "HYPOTHESIS — no intraday card emitted yet"),
    }

    print("# Round-trip cost per trade, in R\n")
    print("Assumptions (each overridable via CLI flags):")
    print(f"- taker fee: {args.taker_fee_pct}% per side (HL perps base tier, "
          "taker in + taker out; cross-check the official docs before freezing H1)")
    print(f"- slippage: {args.slippage_pct}% per side (assumption)")
    print(f"- funding: {args.funding_pct_8h}%/8h paid over the whole hold "
          "(HL baseline interest rate; realized funding varies)")
    for tf in ("intraday", "swing"):
        print(f"- {tf} stop distance: {stop[tf]:.3f}% — {stop_src[tf]}")
    print()

    for tf in ("intraday", "swing"):
        lo, mid, hi = HOLD_HOURS[tf]
        rs = {h: cost_r(taker_pct=args.taker_fee_pct, slip_pct=args.slippage_pct,
                        funding_pct_h=funding_h, hold_h=h, stop_pct=stop[tf])
              for h in (lo, mid, hi)}
        fees_pct = 2 * args.taker_fee_pct + 2 * args.slippage_pct
        print(f"## {tf} (hold {lo}-{hi}h, stop {stop[tf]:.3f}%)")
        print(f"- fees+slippage round trip: {fees_pct:.3f}% of notional")
        print(f"- funding at {mid}h hold: {funding_h * mid:.4f}% of notional")
        print(f"- cost in R: {rs[lo]:.3f}R ({lo}h hold) · {rs[mid]:.3f}R "
              f"({mid}h) · {rs[hi]:.3f}R ({hi}h)")
        print()
    print("No conclusion drawn — H1 derivation (2-3x cost) is Vincent's call.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
