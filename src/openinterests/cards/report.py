"""Cohort scoring report (SPEC §6): CLI, markdown output.

Cohort = (lexicon_version, model_id, timeframe, asset). no_fill is reported
separately and NEVER enters the expectancy (zone quality vs plan quality).

Usage: python -m openinterests.cards.report [--journal data/cards.jsonl] [--sqlite]
"""
from __future__ import annotations

import argparse
import statistics
from pathlib import Path

from openinterests.cards import journal as journal_mod

RESOLVED = ("no_fill", "invalidated", "target_hit", "expired")


def cohort_rows(journal_path) -> dict:
    """{cohort tuple: {"cards": [state...]}} for every resolved card."""
    state = journal_mod.cards_state(journal_mod.load_events(journal_path))
    cohorts: dict = {}
    for st in state.values():
        c = st["card"]
        key = (c["source"]["lexicon_version"], c["source"]["model_id"],
               c["timeframe"], c["asset"])
        cohorts.setdefault(key, []).append(st)
    return cohorts


def _fmt_r(values: list) -> str:
    if not values:
        return "n/a"
    med = statistics.median(values)
    return (f"{statistics.mean(values):+.2f}R avg"
            + (f" ± {statistics.pstdev(values):.2f}" if len(values) > 1 else "")
            + f" · min {min(values):+.2f} · med {med:+.2f} · max {max(values):+.2f}")


def render_report(journal_path) -> str:
    out = ["# Setup cards — cohort report", ""]
    cohorts = cohort_rows(journal_path)
    if not cohorts:
        out.append("No cards in the journal.")
        return "\n".join(out)
    for key in sorted(cohorts):
        lex, model, timeframe, asset = key
        cards = cohorts[key]
        resolved = [c for c in cards if c["status"] in RESOLVED]
        open_n = len(cards) - len(resolved)
        no_fill = [c for c in resolved if c["status"] == "no_fill"]
        filled = [c for c in resolved if c["status"] in
                  ("invalidated", "target_hit", "expired")]
        hits = [c for c in filled if c["status"] == "target_hit"]
        rs = [c["r"] for c in filled if c["r"] is not None]
        out.append(f"## {asset} · {timeframe} · lexicon {lex} · {model}")
        out.append("")
        out.append(f"- cards: {len(cards)} ({open_n} open, {len(resolved)} resolved)")
        if resolved:
            out.append(f"- no_fill: {len(no_fill)}/{len(resolved)} "
                       f"({100 * len(no_fill) / len(resolved):.0f}%) — zone quality, "
                       "excluded from expectancy")
        if filled:
            out.append(f"- hit rate: {len(hits)}/{len(filled)} "
                       f"({100 * len(hits) / len(filled):.0f}%)")
            out.append(f"- expectancy: {_fmt_r(rs)}")
            # Calibration: does declared confidence order the outcomes?
            by_conf: dict = {}
            for c in filled:
                if c["r"] is not None:
                    by_conf.setdefault(c["card"]["confidence"], []).append(c["r"])
            for conf in ("high", "mod", "low"):
                if conf in by_conf:
                    v = by_conf[conf]
                    out.append(f"- confidence {conf}: n={len(v)}, "
                               f"{statistics.mean(v):+.2f}R avg")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--journal", default=str(journal_mod.DEFAULT_JOURNAL))
    ap.add_argument("--sqlite", action="store_true",
                    help="also rebuild the SQLite mirror next to the journal")
    args = ap.parse_args(argv)
    if args.sqlite:
        db = journal_mod.build_sqlite(args.journal)
        print(f"sqlite mirror: {db}")
    print(render_report(Path(args.journal)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
