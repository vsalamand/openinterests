#!/usr/bin/env python3
"""Trade-management replay on the round-1 journal — descriptive only.

Reader question (2026-08-09, Vincent, round-2 conditions discussion):
"Il y a aussi le trade management. Ex: on prend 50% au break even." This
script replays fixed management policies on the ALREADY-RESOLVED filled
cards, using the journalled excursion bounds (mfe_r / mae_r), so the
proposal for round 2 argues from our own fills instead of taste.

Analysis-only and non-contaminating: it changes no emission, resolution
or journal logic. Adopting ANY management rule is a card-semantics change
→ round-2 pre-registration, never mid-round.

Replay model (assumptions stated, candle-granularity honesty):

- A policy is (partial threshold t in R, fraction taken, move stop to BE).
- The partial executes iff mfe_r >= t: MFE is measured fill→exit, so the
  favorable excursion PRECEDED the exit by construction.
- After the partial the stop moves to break-even. Cards place the entry
  strictly between stop and target, so any path from >= +t to a NEGATIVE
  exit must cross the entry first — the BE stop fills at ~0R on the way.
  This is sound at candle granularity in a 24/7 gap-poor market (the
  crypto-perp advantage; an equity gap could jump both levels).
  → remainder of a losing/negative-expiry card exits at 0R.
- Cards that resolved positive keep their actual exit for the remainder.
  OPTIMISTIC bound: the journal cannot tell whether price dipped to BE
  after the partial and BEFORE the target (MFE/MAE carry no ordering) —
  a real BE stop would have cut some of these winners to frac*t.
- Each partial adds one exit leg of friction (~half an exit's fee+slip);
  not modeled per-card, called out in the output.

Runs on the VPS where the journals live:

    PYTHONPATH=src ./.venv/bin/python analysis/management_replay.py \
        [--journal data/cards.jsonl]
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.cards import journal as journal_mod  # noqa: E402

FILLED_STATES = ("invalidated", "target_hit", "expired", "scratched")

#: (label, partial threshold in R, fraction taken at threshold, BE move).
#: 0.7R is the observed round-1 MFE median — the level our fills actually
#: reach; the others are the conventional 0.5R / 1R practitioner marks.
POLICIES = (
    ("actual (touch, no management)", None, 0.0, False),
    ("BE stop at +0.5R, no partial", 0.5, 0.0, True),
    ("BE stop at +1R, no partial", 1.0, 0.0, True),
    ("50% off at +0.5R, stop to BE", 0.5, 0.5, True),
    ("50% off at +0.7R, stop to BE", 0.7, 0.5, True),
    ("50% off at +1R, stop to BE", 1.0, 0.5, True),
    ("50% off at +1R, stop STAYS", 1.0, 0.5, False),
    ("33% off at +1R, stop to BE", 1.0, 1 / 3, True),
)


def replay_r(st: dict, t: "float | None", frac: float, be: bool) -> float:
    """One card under one policy — pure function of (r, mfe_r)."""
    r = st["r"]
    if t is None:
        return r
    mfe = st.get("mfe_r")
    if mfe is None or mfe < t:
        return r
    remainder = (max(r, 0.0) if be else r)
    return frac * t + (1 - frac) * remainder


def _filled(states: dict) -> list:
    return [st for st in states.values()
            if st["status"] in FILLED_STATES and st["r"] is not None]


def render_replay(journal_path) -> str:
    states = journal_mod.cards_state(journal_mod.load_events(Path(journal_path)))
    filled = _filled(states)
    out = ["# Trade-management replay — descriptive only",
           "",
           "Replayed on resolved filled cards via journalled MFE/MAE bounds.",
           "Winners keep their actual exit (optimistic side: a BE dip after",
           "the partial is invisible at candle granularity). Each partial",
           "adds one unmodeled exit leg of friction (~0.02-0.05R).",
           ""]
    if not filled:
        out.append("No filled cards — nothing to replay.")
        return "\n".join(out) + "\n"

    stopped = [st for st in filled if st["r"] is not None and st["r"] < 0]
    reached = {t: sum(1 for st in stopped
                      if (st.get("mfe_r") or 0) >= t) for t in (0.5, 0.7, 1.0)}
    out.append(f"Losing fills: {len(stopped)}/{len(filled)} — of these,"
               f" {reached[0.5]} reached +0.5R before dying,"
               f" {reached[0.7]} reached +0.7R,"
               f" {reached[1.0]} reached +1R.")
    out.append("")

    groups = {"ALL": filled}
    for st in filled:
        c = st["card"]
        groups.setdefault(f"{c['asset']} · {c['timeframe']}", []).append(st)

    for gname in sorted(groups, key=lambda k: (k != "ALL", k)):
        cards = groups[gname]
        out.append(f"## {gname} (n={len(cards)})")
        out.append("")
        base = [st["r"] for st in cards]
        for label, t, frac, be in POLICIES:
            rs = [replay_r(st, t, frac, be) for st in cards]
            line = (f"- {label}: {statistics.mean(rs):+.2f}R avg"
                    f" · sum {sum(rs):+.2f}R")
            if len(rs) > 1:
                line += f" · stdev {statistics.pstdev(rs):.2f}"
            if t is not None:
                touched = sum(1 for st in cards
                              if (st.get('mfe_r') or 0) >= t)
                delta = statistics.mean(rs) - statistics.mean(base)
                line += f" · Δ {delta:+.2f}R · partial fired {touched}/{len(rs)}"
            out.append(line)
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--journal", default=str(journal_mod.DEFAULT_JOURNAL))
    args = ap.parse_args(argv)
    print(render_replay(Path(args.journal)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
