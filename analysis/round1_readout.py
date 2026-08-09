#!/usr/bin/env python3
"""ROUND-1 CLOSURE READOUT — descriptive only, no verdict.

Round 1 was closed early by the reader on 2026-08-08 ("Clos"), before any
cohort reached the N=40 filled cards the VALIDATION decision rule required.
Consequence: this readout claims NO H0/H1 verdict. It renders, per cohort:

- the funnel (emitted / open / no_fill / filled / W-L / expectancy, gross
  and net of the product's friction constant);
- realized R vs declared R:R at emission, MFE/MAE medians;
- the five pre-registered hypotheses (docs/ROUND-1-HYPOTHESES.md) read as
  SIGN-CHECKS at closure — any side under SLICE_MIN is "insufficient N,
  carries to round 2", never a result;
- the pre-registered fill-overlap disclosure (overlap count/share, cluster
  view, bootstrap resampled by CLUSTER — the CIs by card are optimistic);
- product vs shadow control (H-C), same friction per product;
- ONE exploratory question from the 2026-08-08 10x pass (three voices
  converged): do breakout fills lose specifically when dealers are long
  gamma (gex_musd_1pct > 0)? Exploratory by definition — it can only
  graduate by round-2 pre-registration.

Runs on the VPS, where the journals live (untracked in git):

    PYTHONPATH=src ./.venv/bin/python analysis/round1_readout.py \
        [--journal data/cards.jsonl] [--shadow data/shadow_cards.jsonl]

Deterministic: pure function of the two journals (bootstrap seeded).
"""
from __future__ import annotations

import argparse
import random
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.cards import journal as journal_mod  # noqa: E402
from openinterests.cards.report import SLICE_MIN, fill_session  # noqa: E402
from openinterests.read import FRICTION_R  # noqa: E402

FILLED_STATES = ("invalidated", "target_hit", "expired", "scratched")
BOOT_DRAWS = 2000
BOOT_SEED = 20260808  # closure date — fixed so reruns agree


# ---------------------------------------------------------------- helpers

def _ts(s: "str | None") -> "float | None":
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _ctx(st: dict, field: str):
    ctx = st["card"].get("context") or {}
    return ctx.get(field)


def _mean_line(rs: list, label: str) -> str:
    if not rs:
        return f"  {label}: n=0"
    body = f"n={len(rs)}, {statistics.mean(rs):+.2f}R avg"
    if len(rs) > 1:
        body += f", med {statistics.median(rs):+.2f}R"
    if len(rs) < SLICE_MIN:
        body += f" (insufficient, <{SLICE_MIN} — carries to round 2)"
    return f"  {label}: {body}"


def _sign_check(name: str, hi: list, lo: list, claim: str) -> list:
    """Pre-stated direction: `hi` should beat `lo` in mean R."""
    out = [f"- {name} — {claim}"]
    out.append(_mean_line(hi, "expected-better side"))
    out.append(_mean_line(lo, "expected-worse side"))
    if len(hi) >= SLICE_MIN and len(lo) >= SLICE_MIN:
        d = statistics.mean(hi) - statistics.mean(lo)
        holds = "sign HOLDS" if d > 0 else "sign FAILS"
        out.append(f"  gap {d:+.2f}R — {holds} (descriptive; round closed early)")
    else:
        out.append("  → insufficient N on at least one side: no sign claim")
    return out


def _cohorts(states: dict) -> dict:
    out: dict = {}
    for st in states.values():
        c = st["card"]
        key = (c["source"]["lexicon_version"], c["source"]["model_id"],
               c["timeframe"], c["asset"])
        out.setdefault(key, []).append(st)
    return out


def _filled(cards: list) -> list:
    return [c for c in cards
            if c["status"] in FILLED_STATES and c["r"] is not None]


# ------------------------------------------------------- overlap clusters

def _clusters(filled: list) -> list:
    """Transitive closure of open-interval (fill→resolution) overlap.

    Pre-registered disclosure (ROUND-1-HYPOTHESES.md, 2026-08-05): filled
    cards are not independent draws; the bootstrap resamples CLUSTERS.
    Cards missing either timestamp become singleton clusters (conservative
    for the overlap COUNT, honest for the bootstrap unit)."""
    spans = []
    for st in filled:
        a, b = _ts(st.get("filled_ts")), _ts(st.get("resolved_ts"))
        spans.append((a, b, st))
    clusters: list = []
    for a, b, st in spans:
        if a is None or b is None:
            clusters.append([st])
            continue
        hits = [cl for cl in clusters
                if any(x is not None and y is not None and a <= y and x <= b
                       for x, y, _ in cl_spans(cl))]
        merged = [st]
        for cl in hits:
            merged.extend(cl)
            clusters.remove(cl)
        clusters.append(merged)
    return clusters


def cl_spans(cluster: list):
    for st in cluster:
        yield _ts(st.get("filled_ts")), _ts(st.get("resolved_ts")), st


def _cluster_bootstrap(clusters: list) -> "tuple[float, float] | None":
    """90% CI on the mean R, resampling clusters with replacement."""
    if len(clusters) < 2:
        return None
    rng = random.Random(BOOT_SEED)
    means = []
    for _ in range(BOOT_DRAWS):
        draw = [r for cl in rng.choices(clusters, k=len(clusters))
                for r in (st["r"] for st in cl)]
        means.append(statistics.mean(draw))
    means.sort()
    return (means[int(0.05 * len(means))], means[int(0.95 * len(means))])


# ---------------------------------------------------------------- report

def _funnel(cards: list, friction: float) -> list:
    resolved = [c for c in cards if c["status"] in ("no_fill",) + FILLED_STATES]
    open_n = len(cards) - len(resolved)
    no_fill = [c for c in resolved if c["status"] == "no_fill"]
    filled = _filled(cards)
    wins = [c for c in filled if c["r"] > 0]
    rs = [c["r"] for c in filled]
    out = [f"- emitted {len(cards)} · open {open_n} · no_fill {len(no_fill)}"
           f" · filled {len(filled)}"]
    if filled:
        out.append(f"- W-L {len(wins)}-{len(filled) - len(wins)}"
                   f" · gross {statistics.mean(rs):+.2f}R avg"
                   f" · sum {sum(rs):+.2f}R"
                   f" · net of {friction:.2f}R friction:"
                   f" {statistics.mean(rs) - friction:+.2f}R avg")
        decl = [(_ctx(c, "rr_at_emit"), c["r"]) for c in filled
                if _ctx(c, "rr_at_emit") is not None]
        if decl:
            out.append(f"- declared R:R at emit {statistics.mean([d for d, _ in decl]):.2f}"
                       f" vs realized {statistics.mean([r for _, r in decl]):+.2f}R"
                       f" (n={len(decl)} with context)")
        mfe = [c["mfe_r"] for c in filled if c.get("mfe_r") is not None]
        mae = [c["mae_r"] for c in filled if c.get("mae_r") is not None]
        if mfe:
            out.append(f"- excursions: MFE med {statistics.median(mfe):+.2f}R"
                       f" · MAE med {statistics.median(mae):+.2f}R"
                       f" (n={len(mfe)})")
        by_sess: dict = {}
        for c in filled:
            by_sess.setdefault(fill_session(c.get("filled_ts")) or "?", []).append(c["r"])
        out.append("- fill sessions: " + " · ".join(
            f"{k} n={len(v)} {statistics.mean(v):+.2f}R"
            for k, v in sorted(by_sess.items())))
    return out


def _overlap_section(filled: list) -> list:
    clusters = _clusters(filled)
    multi = [cl for cl in clusters if len(cl) > 1]
    overlapping = sum(len(cl) for cl in multi)
    out = ["- overlap disclosure (pre-registered 2026-08-05):"]
    if not filled:
        out.append("  no filled cards")
        return out
    out.append(f"  {overlapping}/{len(filled)} filled cards share their open"
               f" interval with another ({len(clusters)} clusters,"
               f" largest {max(len(cl) for cl in clusters)})")
    ci = _cluster_bootstrap(clusters)
    if ci:
        out.append(f"  mean R 90% CI by CLUSTER bootstrap: [{ci[0]:+.2f}, {ci[1]:+.2f}]"
                   " — the honest CI; per-card CIs overstate N")
    if multi:
        out.append("  per-cluster mean R: " + " · ".join(
            f"n={len(cl)} {statistics.mean([st['r'] for st in cl]):+.2f}R"
            for cl in sorted(multi, key=len, reverse=True)))
    return out


def _momentum_confirmed(st: dict) -> "bool | None":
    """H-S fixed rule: taker_4h AND cvd_24h_btc aligned with direction."""
    taker, cvd = _ctx(st, "taker_4h"), _ctx(st, "cvd_24h_btc")
    if taker is None or cvd is None:
        return None
    if st["card"]["direction"] == "long":
        return taker >= 1.0 and cvd > 0
    return taker <= 1.0 and cvd < 0


def _crowded(st: dict) -> "bool | None":
    """H-F fixed rule: long with funding pctile ≥90, short with ≤10."""
    p = _ctx(st, "funding_pctile_90d")
    if p is None:
        return None
    return (p >= 90 if st["card"]["direction"] == "long" else p <= 10)


def _hypotheses(filled: list) -> list:
    """The five pre-registered hypotheses as descriptive sign-checks,
    pooled across products per the registration (H-G explicitly pools)."""
    out = ["## Hypotheses — sign-checks at closure (pooled, descriptive)", ""]
    r_of = lambda cs: [c["r"] for c in cs]  # noqa: E731

    grades: dict = {}
    for c in filled:
        g = _ctx(c, "effective_grade")
        if g:
            grades.setdefault(g, []).append(c["r"])
    out.append("- H-G (grades order outcomes): " + (" · ".join(
        f"{g} n={len(grades[g])} {statistics.mean(grades[g]):+.2f}R"
        for g in ("A", "B", "C") if g in grades) or "no graded fills"))
    demoted = [c["r"] for c in filled
               if _ctx(c, "declared_grade") and _ctx(c, "effective_grade")
               and _ctx(c, "declared_grade") != _ctx(c, "effective_grade")]
    kept = [c["r"] for c in filled
            if _ctx(c, "declared_grade")
            and _ctx(c, "declared_grade") == _ctx(c, "effective_grade")]
    out.append(_mean_line(kept, "grade survived the R:R check"))
    out.append(_mean_line(demoted, "grade demoted by the R:R check"))

    reclaims = [c for c in filled if _ctx(c, "setup_type") == "reclaim"]
    breakouts = [c for c in filled if _ctx(c, "setup_type") == "breakout"]
    bo_conf = [c for c in breakouts if _momentum_confirmed(c) is True]
    bo_unconf = [c for c in breakouts if _momentum_confirmed(c) is False]
    out += _sign_check("H-S (setup × momentum)", r_of(reclaims), r_of(bo_unconf),
                       "reclaims beat UNconfirmed breakouts")
    out.append(_mean_line(r_of(bo_conf), "confirmed breakouts (the gap-closer)"))

    bo_trend = [c["r"] for c in breakouts if _ctx(c, "regime") == "trending"]
    bo_range = [c["r"] for c in breakouts if _ctx(c, "regime") == "ranging"]
    out += _sign_check("H-R (regime interaction)", bo_trend, bo_range,
                       "breakouts do better in trending than ranging")

    crowded = [c["r"] for c in filled if _crowded(c) is True]
    rest = [c["r"] for c in filled if _crowded(c) is False]
    out += _sign_check("H-F (crowding)", rest, crowded,
                       "non-crowded fills beat crowded-side fills")
    return out


def _gamma_question(filled: list) -> list:
    out = ["## Exploratory — the 10x gamma question (NOT pre-registered)", "",
           "Three voices converged (2026-08-08): breakouts fail when dealers"
           " are long gamma. Cells below are exploratory by definition —",
           "graduation requires round-2 pre-registration.", ""]
    cells = {"breakout · gex>0 (dealers long)": [], "breakout · gex<=0": [],
             "other · gex>0": [], "other · gex<=0": []}
    for c in filled:
        gex = _ctx(c, "gex_musd_1pct")
        if gex is None:
            continue
        setup = "breakout" if _ctx(c, "setup_type") == "breakout" else "other"
        if setup == "breakout":
            side = "gex>0 (dealers long)" if gex > 0 else "gex<=0"
        else:
            side = "gex>0" if gex > 0 else "gex<=0"
        cells[f"{setup} · {side}"].append(c["r"])
    for k, v in cells.items():
        out.append(_mean_line(v, k))
    return out


def _shadow_section(product_cohorts: dict, shadow_states: dict) -> list:
    out = ["## H-C — product vs shadow control (same friction per product)", ""]
    if not shadow_states:
        out.append("No shadow journal / no shadow cards — H-C carries to round 2.")
        return out
    for key, cards in sorted(_cohorts(shadow_states).items()):
        _, model, timeframe, asset = key
        rs = [c["r"] for c in _filled(cards)]
        fr = FRICTION_R.get(timeframe, 0.0)
        prod_rs = [c["r"]
                   for pkey, pcards in product_cohorts.items()
                   if pkey[2] == timeframe and pkey[3] == asset
                   for c in _filled(pcards)]
        out.append(f"- {asset} · {timeframe} (control {model}):")
        out.append(_mean_line([r - fr for r in rs], "  shadow net"))
        out.append(_mean_line([r - fr for r in prod_rs], "  product net"))
    return out


def render_readout(journal_path, shadow_path=None) -> str:
    states = journal_mod.cards_state(journal_mod.load_events(Path(journal_path)))
    shadow_states = (journal_mod.cards_state(journal_mod.load_events(Path(shadow_path)))
                     if shadow_path else {})
    out = ["# ROUND-1 CLOSURE READOUT — descriptive only",
           "",
           "Round closed 2026-08-08 by product decision (\"Clos\"), before",
           "N=40: NO H0/H1 verdict is claimed. Every number below is",
           "descriptive; insufficient-N slices carry to round 2 unchanged.",
           ""]
    cohorts = _cohorts(states)
    if not cohorts:
        out.append("Empty journal — nothing to read.")
        return "\n".join(out) + "\n"
    all_filled = []
    for key in sorted(cohorts):
        lex, model, timeframe, asset = key
        cards = cohorts[key]
        filled = _filled(cards)
        all_filled += filled
        out.append(f"## {asset} · {timeframe} · lexicon {lex} · {model}")
        out.append("")
        out += _funnel(cards, FRICTION_R.get(timeframe, 0.0))
        out += _overlap_section(filled)
        out.append("")
    out += _hypotheses(all_filled)
    out.append("")
    out += _gamma_question(all_filled)
    out.append("")
    out += _shadow_section(cohorts, shadow_states)
    return "\n".join(out).rstrip() + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--journal", default=str(journal_mod.DEFAULT_JOURNAL))
    ap.add_argument("--shadow", default="data/shadow_cards.jsonl")
    args = ap.parse_args(argv)
    shadow = args.shadow if Path(args.shadow).exists() else None
    print(render_readout(Path(args.journal), shadow))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
