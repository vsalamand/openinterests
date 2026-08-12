#!/usr/bin/env python3
"""The pre-registered read of the selection threshold (chantier A′).

    PYTHONPATH=src ./.venv/bin/python analysis/select_min_read.py

Written BEFORE the first card carrying `sel_score` was journaled — that
ordering is the whole guarantee. A threshold curve read after the fact,
with the rule for picking the winner decided once the shapes are visible,
is adaptive optimization no matter how honest the intent. The panel put
this first and unanimously (docs/RESEARCH-INTEGRITY.md, chantier A′).

THE PROTOCOL, fixed here and not amendable once collection starts:

1. **One hypothesis, not three.** H1: expectancy is MONOTONE INCREASING
   in the confluence score. Tested once, with a Jonckheere-Terpstra trend
   statistic and a deterministic permutation p-value. Three pairwise
   comparisons (>=3 vs raw, >=4 vs raw, >=5 vs raw) would cost three
   tokens of a four-token budget; a single ordered-alternative test costs
   one. This is the condition every voice attached to its approval.

2. **Closed hierarchical gatekeeping** (Gemini). The trend test is the
   gate. Only if it clears do the per-threshold uplifts get READ at all;
   if it fails, they are not reported as findings, because a
   non-significant trend makes every sub-comparison a fishing licence.

3. **The winner follows a rule fixed in advance**: the LARGEST threshold
   whose uplift-vs-raw lower confidence bound is above zero. Not the
   best-looking one.

4. **The N that counts is the FRONTIER band** — setups scoring exactly
   SELECT_MIN-1 or SELECT_MIN, the only ones the nested arms disagree
   about. The pooled N is reported too, and labelled as the flattering
   number it is (Fable: "your arms share most of their setups, and you
   did not say so").

5. **A maximum window.** Past `WINDOW_DAYS` the read runs on whatever
   arrived and says so, rather than leaving the question open forever
   because the >=5 arm never filled.

6. **Pre-written null result** (Grok): if no threshold dominates, the
   finding is about the selection LAYER, not its threshold — six axes
   that do not order outcomes are six axes to replace, and the layer's
   own ablation becomes the next question.

Everything here is descriptive until `N_FRONTIER_MIN` is reached. The
script says so on every run rather than trusting the reader to remember.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.intraday.detect22 import SELECT_MIN     # noqa: E402
from openinterests.research import strata                  # noqa: E402

#: Thresholds under verdict. 2 and 6 are journaled by construction (the
#: exact score rides every card) and reported as DESCRIPTIVE only: >=2 is
#: nearly the raw arm, and >=6 will not reach its N inside the window.
THRESHOLDS = (3, 4, 5)
DESCRIPTIVE_ONLY = (0, 1, 2, 6)

#: The frontier band is no longer a pair of SCORES. Under the tri-state
#: denominator two setups with different judgeable counts face different
#: bars, so "score is 3 or 4" stopped meaning anything; each card is
#: stamped `sel_frontier` at emission against its OWN bar
#: (`detect22.is_frontier`), and the read trusts that stamp rather than
#: recomputing a band it can no longer define.
FRONTIER = "sel_frontier (stamped per setup against its own bar)"

#: Floors, pre-registered. The frontier floor is the one that gates the
#: verdict — the pooled floor only gates whether the curve is drawn.
N_FRONTIER_MIN = 25
N_POOLED_MIN = 40

#: Past this the read runs on what arrived and says the window expired.
WINDOW_DAYS = 120

#: Permutation count and seed. Fixed so two runs on one journal cannot
#: disagree — a research read whose p-value moves between runs is not a
#: read.
PERMUTATIONS = 5000
SEED = 20260811


def load_rows(path: Path) -> list:
    """Resolved RAW-arm cards carrying a confluence score.

    The raw arm only: the selected arm is a subset of it by construction,
    so pooling both would count its setups twice — the double-count rule
    3 of the stratification invariant exists to catch.
    """
    rows: list = []
    cards: dict = {}
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("event") == "emitted":
            cards[ev["card"]["card_id"]] = ev["card"]
        elif ev.get("event") == "resolved" and ev.get("r") is not None:
            card = cards.get(ev.get("card_id"))
            ctx = (card or {}).get("context") or {}
            if ctx.get("arm") != "raw" or ctx.get("sel_score") is None:
                continue
            rows.append({"family": ctx.get("family"),
                         "asset": card.get("asset"),
                         # The grid version this score was produced by.
                         # intraday-2.3 changed the DENOMINATOR (structure
                         # veto, unjudgeable axes dropped, judgeable
                         # floor), so a 2.2 score and a 2.3 score are not
                         # the same measurement. Carrying it means the
                         # stratification invariant at the end of `render`
                         # REFUSES to pool them — R-01 by construction
                         # rather than by anyone remembering.
                         "ruleset": card.get("ruleset"),
                         "score": int(ctx["sel_score"]),
                         "missing": ctx.get("sel_missing"),
                         "frontier": bool(ctx.get("sel_frontier")),
                         "r": float(ev["r"])})
    return rows


def jonckheere(groups: list) -> float:
    """Jonckheere-Terpstra statistic for an ordered alternative: the count
    of cross-group pairs that respect the hypothesised order, ties at a
    half. Groups arrive already ordered by score."""
    total = 0.0
    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            for a in groups[i]:
                for b in groups[j]:
                    if b > a:
                        total += 1.0
                    elif b == a:
                        total += 0.5
    return total


def trend_test(rows: list) -> dict:
    """One test, one p-value: is expectancy monotone increasing in score?

    Permutation, not a table: the R distribution is heavy-tailed and
    bounded below by the stop, so a normal approximation would be a
    borrowed assumption where a shuffle costs milliseconds.
    """
    by_score: dict = {}
    for row in rows:
        by_score.setdefault(row["score"], []).append(row["r"])
    scores = sorted(by_score)
    if len(scores) < 2:
        return {"testable": False, "reason": "fewer than two score levels"}
    groups = [by_score[s] for s in scores]
    observed = jonckheere(groups)
    pool = [r for g in groups for r in g]
    sizes = [len(g) for g in groups]
    rng = random.Random(SEED)
    ge = 0
    for _ in range(PERMUTATIONS):
        rng.shuffle(pool)
        cut, shuffled = 0, []
        for n in sizes:
            shuffled.append(pool[cut:cut + n])
            cut += n
        if jonckheere(shuffled) >= observed:
            ge += 1
    return {"testable": True, "statistic": observed,
            "p_value": (ge + 1) / (PERMUTATIONS + 1),
            "levels": {s: {"n": len(by_score[s]),
                           "mean": statistics.mean(by_score[s])}
                       for s in scores}}


def bootstrap_ci(values: list, alpha: float = 0.10) -> tuple:
    """Percentile bootstrap of the mean. Two-sided at alpha, so the lower
    bound is the one the winner rule reads."""
    if len(values) < 2:
        return (float("-inf"), float("inf"))
    rng = random.Random(SEED)
    means = []
    n = len(values)
    for _ in range(2000):
        means.append(statistics.mean(
            [values[rng.randrange(n)] for _ in range(n)]))
    means.sort()
    lo = means[int(alpha / 2 * len(means))]
    hi = means[min(len(means) - 1, int((1 - alpha / 2) * len(means)))]
    return (lo, hi)


def uplift(rows: list, threshold: int) -> dict:
    """Selected-at-threshold vs the raw arm it is drawn from."""
    sel = [r["r"] for r in rows if r["score"] >= threshold]
    raw = [r["r"] for r in rows]
    if not sel:
        return {"threshold": threshold, "n": 0, "mean": None,
                "uplift": None, "ci_low": None}
    lo, hi = bootstrap_ci([r - statistics.mean(raw) for r in sel])
    return {"threshold": threshold, "n": len(sel),
            "mean": statistics.mean(sel),
            "uplift": statistics.mean(sel) - statistics.mean(raw),
            "ci_low": lo, "ci_high": hi}


def read(rows: list, days_elapsed: int = 0) -> dict:
    """The whole protocol, in the order it was pre-registered."""
    frontier = [r for r in rows if r["frontier"]]
    out = {"n_pooled": len(rows), "n_frontier": len(frontier),
           "window_expired": days_elapsed >= WINDOW_DAYS,
           "verdict": None, "winner": None}
    out["ready"] = (len(frontier) >= N_FRONTIER_MIN
                    and len(rows) >= N_POOLED_MIN) or out["window_expired"]
    out["trend"] = trend_test(rows)
    if not out["ready"]:
        out["verdict"] = "DESCRIPTIVE — the pre-registered floors are not met"
        return out
    # GATE. Nothing below is read unless the single trend test clears.
    if not out["trend"].get("testable") or out["trend"]["p_value"] > 0.05:
        out["verdict"] = (
            "NO MONOTONE TREND — the finding is about the selection LAYER, "
            "not its threshold: six axes that do not order outcomes are six "
            "axes to replace. The layer's ablation is the next question, "
            "and re-reading the per-threshold numbers here would be the "
            "fishing this gate exists to refuse.")
        return out
    out["uplifts"] = [uplift(rows, t) for t in THRESHOLDS]
    out["descriptive"] = [uplift(rows, t) for t in DESCRIPTIVE_ONLY]
    winners = [u for u in out["uplifts"]
               if u["ci_low"] is not None and u["ci_low"] > 0]
    out["winner"] = max(winners, key=lambda u: u["threshold"]) if winners \
        else None
    out["verdict"] = (
        f"THRESHOLD {out['winner']['threshold']} — largest threshold whose "
        f"uplift CI clears zero" if out["winner"] else
        "TREND WITHOUT A CLEARING THRESHOLD — the order holds but no single "
        "cut is separable at this N; the curve is real, the cut is not.")
    return out


def render(rows: list, days_elapsed: int = 0) -> str:
    out = ["# SELECT_MIN — pre-registered threshold read", ""]
    if not rows:
        out.append("No resolved raw-arm card carries a confluence score "
                   "yet. The instrumentation ships with chantier A′; this "
                   "read has nothing to say until the forward fills it.")
        return "\n".join(out) + "\n"
    res = read(rows, days_elapsed)
    out.append(f"- pooled N: {res['n_pooled']} "
               f"(floor {N_POOLED_MIN}) — the FLATTERING number: the "
               "nested arms share most of these setups")
    out.append(f"- FRONTIER N: {res['n_frontier']} (floor "
               f"{N_FRONTIER_MIN}) — setups within one axis of their OWN "
               "bar, the only ones a threshold change can flip, and the N "
               "this verdict rests on")
    if res["window_expired"]:
        out.append(f"- window: EXPIRED at {WINDOW_DAYS} days — read on what "
                   "arrived")
    trend = res["trend"]
    if trend.get("testable"):
        out.append(f"- trend test (one hypothesis, {PERMUTATIONS} "
                   f"permutations, seed {SEED}): "
                   f"p = {trend['p_value']:.4f}")
        for score, stats in sorted(trend["levels"].items()):
            out.append(f"    score {score}: n={stats['n']} "
                       f"{stats['mean']:+.3f}R")
    else:
        out.append(f"- trend test: not testable ({trend['reason']})")
    # The missing-axis counter: the next suspect, made measurable.
    miss = [r["missing"] for r in rows if r["missing"] is not None]
    if miss:
        out.append(f"- axes unjudgeable at signal time: mean {statistics.mean(miss):.2f}"
                   f"/4 · fully judged on {sum(1 for m in miss if m == 0)}"
                   f"/{len(miss)} setups")
    for u in res.get("uplifts", []):
        if u["n"]:
            out.append(f"- threshold >={u['threshold']}: n={u['n']} "
                       f"{u['mean']:+.3f}R · uplift {u['uplift']:+.3f}R "
                       f"[{u['ci_low']:+.3f}, {u['ci_high']:+.3f}]")
    out.append("")
    out.append(f"**{res['verdict']}**")
    # The invariant applies to this aggregate like any other.
    aggregate = {axis: strata.breakdown(rows, axis)
                 for axis in strata.categorical_axes(rows)}
    violations = strata.check(rows, aggregate)
    if violations:
        out.append("")
        out.append("STRATIFICATION VIOLATION: " + "; ".join(violations))
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--journal", default="data/filtered_cards.jsonl")
    ap.add_argument("--days-elapsed", type=int, default=0,
                    help="days since the first scored card, for the window")
    args = ap.parse_args(argv)
    print(render(load_rows(Path(args.journal)), args.days_elapsed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
