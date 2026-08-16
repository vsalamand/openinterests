"""Cohort scoring report (SPEC §6): CLI, markdown output.

Cohort = (lexicon_version, model_id, timeframe, asset). no_fill is reported
separately and NEVER enters the expectancy (zone quality vs plan quality).

Usage: python -m openinterests.cards.report [--journal data/cards.jsonl] [--sqlite]
"""
from __future__ import annotations

import argparse
import statistics
from pathlib import Path

from datetime import datetime, timezone

from openinterests.cards import journal as journal_mod

RESOLVED = ("no_fill", "invalidated", "target_hit", "expired", "scratched")

#: Terminal statuses that mean the card FILLED and then resolved with an R.
#: `no_fill` is a ZONE metric and never an outcome — it must not enter any
#: R total.
SCORED = ("invalidated", "target_hit", "expired", "scratched")


def realised_totals(states) -> dict:
    """LA NORTH STAR, EN UN SEUL ENDROIT — {cum_r, resolved, w, l}.

    Le R cumulé arbitre tous les arbitrages (clause du 2026-08-12) et
    s'affiche sur DEUX surfaces : le bandeau du dashboard et la section
    AGENT du rapport hebdo. La première version en avait écrit deux
    implémentations indépendantes — le gate QA l'a bloquée au constat
    [Q6], et il avait raison : c'est exactement le défaut de jumeaux que
    ce projet paie en boucle, reproduit dans le commentaire qui le
    dénonce. Une seule fonction, donc, et les deux chiffres ne PEUVENT
    plus diverger.

    Ce qui entre : les cartes PRODUIT résolues avec un R. Ce qui n'entre
    pas — et chaque exclusion a une raison, pas une préférence :

    * `no_fill` est une mesure de la zone d'entrée, pas un résultat ;
    * une carte `flat` ne porte aucun risque, donc aucun R à réaliser ;
    * les bras témoins et le contrôle mécanique vivent dans d'autres
      journaux et n'entrent jamais — le bras null existe pour PERDRE, sa
      perte est une mesure et non un coût.

    Une SOMME poole toutes les versions : une carte vaut 1R de risque par
    construction de son stop, dans tout ruleset. Ce sont les MOYENNES par
    maillon qui ne poolent pas, et `r_attribution.cohorts()` garde ce
    refus entier.
    """
    scored = [s for s in states
              if s.get("status") in SCORED
              and s.get("r") is not None
              and (s.get("card") or {}).get("direction") != "flat"]
    wins = sum(1 for s in scored if s["r"] > 0)
    return {"cum_r": sum(s["r"] for s in scored), "resolved": len(scored),
            "w": wins, "l": len(scored) - wins, "scored": scored}


def realised_equity(states) -> dict:
    """La courbe de capital FICTIF sur la MÊME population que le R.

    Vincent, 2026-08-15 : capital fictif 10 000 $, 1R = 1 % du capital
    COURANT. Deux surfaces l'affichent, donc un seul calcul — et il part
    de `realised_totals`, pour que la somme des R et la courbe ne
    puissent jamais décrire deux populations différentes. C'est le
    défaut de jumeaux que ce projet paie en boucle, et il se serait
    glissé ici sans effort : deux filtres écrits séparément, deux
    chiffres qui divergent le jour où un statut s'ajoute.
    """
    from openinterests import equity as _equity
    return _equity.curve(realised_totals(states)["scored"])


def strategy_stats(states) -> dict:
    """Le panneau de performance, vocabulaire du Strategy Tester.

    Vincent, 2026-08-16 : *« je veux que tu t'inspires de TradingView
    [Strategy Tester] pour le dashboard. Ils ont bien étudié le sujet »*
    — la clause « standards d'affichage des traders » du 2026-08-07,
    appliquée à la performance et plus seulement aux charts. Chaque
    métrique porte donc le nom que les traders savent lire : profit
    factor, % profitable, avg trade, payoff, runup/drawdown par trade.

    TOUT EN R : l'exposition se mesure en R, jamais en euros (clause du
    2026-08-07) ; la courbe de capital reste FICTIVE et vit à côté.

    MÊME POPULATION QUE LA NORTH STAR, par construction : tout dérive
    de `realised_totals` — un panneau qui filtrerait à sa façon serait
    le défaut de jumeaux que le gate a déjà bloqué deux fois ici.

    Conventions, écrites pour ne pas être devinées :
    * gain = R > 0, perte = R <= 0 — le MÊME partage que le W/L du
      bandeau, pour qu'aucune surface ne conteste l'autre ; le profit
      factor et la perte moyenne, eux, ne comptent que les R < 0
      (un 0R n'est pas une perte brute) ;
    * la durée moyenne ne compte que les trades portant fill ET
      résolution horodatés — jamais estimée ;
    * la liste des trades rend runup (MFE) et drawdown (MAE) tels que
      le résolveur les a journalisés — absents sur les cartes d'avant
      le 2026-07-30, rendus « — », jamais recalculés.
    """
    t = realised_totals(states)
    scored = sorted(t["scored"],
                    key=lambda s: str(s.get("resolved_ts") or ""))
    rs = [s["r"] for s in scored]
    wins = [r for r in rs if r > 0]
    negs = [r for r in rs if r < 0]
    gross_win = sum(wins)
    gross_loss = sum(negs)                     # <= 0
    n = len(rs)

    durations = []
    for s in scored:
        f, r_ts = s.get("filled_ts"), s.get("resolved_ts")
        if not f or not r_ts:
            continue
        try:
            from openinterests.cards.schema import parse_iso
            hours = (parse_iso(r_ts) - parse_iso(f)).total_seconds() / 3600
        except Exception:  # noqa: BLE001 — un horodatage illisible = trade non compté
            continue
        if hours >= 0:
            durations.append(hours)

    trades, cum = [], 0.0
    for s in scored:
        card = s.get("card") or {}
        cum += s["r"]
        trades.append({
            "date": str(s.get("resolved_ts") or "")[:10],
            "asset": card.get("asset"),
            "direction": card.get("direction"),
            "entry": s.get("entry_ref"),
            "exit": s.get("exit_price"),
            "r": s["r"],
            "mfe_r": s.get("mfe_r"),
            "mae_r": s.get("mae_r"),
            "cum_r": cum,
        })

    avg_win = gross_win / len(wins) if wins else None
    avg_loss = gross_loss / len(negs) if negs else None
    return {
        "net_r": t["cum_r"],
        "n": n,
        "pct_profitable": (t["w"] / n * 100) if n else None,
        "profit_factor": (gross_win / -gross_loss) if gross_loss else None,
        "gross_win_r": gross_win,
        "gross_loss_r": gross_loss,
        "avg_trade_r": (t["cum_r"] / n) if n else None,
        "avg_win_r": avg_win,
        "avg_loss_r": avg_loss,
        "payoff": (avg_win / -avg_loss) if avg_win and avg_loss else None,
        "largest_win_r": max(wins) if wins else None,
        "largest_loss_r": min(negs) if negs else None,
        "avg_duration_h": (sum(durations) / len(durations))
        if durations else None,
        "trades": trades,
    }

#: Minimum filled-card count before a slice section renders. The sections
#: below APPEAR AUTOMATICALLY in the weekly/report dumps once the journal
#: crosses these bars — nothing to remember, nothing to re-request.
SLICE_MIN = 8

#: NYSE full-closure days 2025-2027 (thin NY sessions — the reader's note
#: 2026-07-30: holidays gut the session they fall in, so a "NY" fill on one
#: of these is not a real NY fill). Weekends are classified directly.
US_HOLIDAYS = {
    "2025-01-01", "2025-01-20", "2025-02-17", "2025-04-18", "2025-05-26",
    "2025-06-19", "2025-07-04", "2025-09-01", "2025-11-27", "2025-12-25",
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
    "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
    "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
}


def fill_session(ts: "str | None") -> "str | None":
    """UTC session bucket of a fill timestamp — crypto trades 24/7 but
    liquidity does not: thin tape (weekend/US holiday) is its own bucket."""
    if not ts:
        return None
    try:
        dt = datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    if dt.weekday() >= 5:
        return "weekend"
    if dt.strftime("%Y-%m-%d") in US_HOLIDAYS:
        return "us_holiday"
    h = dt.hour
    if h < 7:
        return "asia"
    if h < 13:
        return "london"
    if h < 21:
        return "ny"
    return "late"


def _slice_lines(filled: list, label: str, key_fn) -> list:
    """One line per bucket: n, hit rate, avg R. Buckets keep journal order
    of first appearance; None keys are skipped."""
    buckets: dict = {}
    for st in filled:
        k = key_fn(st)
        if k is None or st["r"] is None:
            continue
        buckets.setdefault(k, []).append(st)
    if not buckets:
        return []
    out = [f"- {label}:"]
    for k, group in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        rs = [s["r"] for s in group]
        # Per-bucket gate (audit 2026-08-03, matches ROUND-1-HYPOTHESES:
        # "fewer than SLICE_MIN on either side is insufficient N, not a
        # result"): a n=1 bucket must not render with the same visual
        # weight as an n=20 line — tiny-N averages read as signal.
        if len(rs) < SLICE_MIN:
            out.append(f"    {k}: n={len(rs)} (insufficient, <{SLICE_MIN})")
            continue
        hits = sum(1 for s in group if s["status"] == "target_hit")
        out.append(f"    {k}: n={len(rs)} · {statistics.mean(rs):+.2f}R avg · "
                   f"hit {hits}/{len(rs)}")
    return out


def _ctx(st: dict, field: str):
    return (st["card"].get("context") or {}).get(field)


def _funding_bucket(st: dict) -> "str | None":
    p = _ctx(st, "funding_pctile_90d")
    if p is None:
        return None
    return "funding<30" if p < 30 else ("funding>70" if p > 70 else "funding 30-70")


def context_sections(filled: list) -> list:
    """Context/session/excursion slices — the six-month questions, rendered
    as soon as the data can carry them (guarded by SLICE_MIN)."""
    out: list = []
    mfes = [s["mfe_r"] for s in filled if s.get("mfe_r") is not None]
    maes = [s["mae_r"] for s in filled if s.get("mae_r") is not None]
    if mfes and maes:
        out.append(f"- excursions: MFE med {statistics.median(mfes):+.2f}R "
                   f"(runner value) · MAE med {statistics.median(maes):+.2f}R "
                   "(retest depth)")
    if len(filled) >= SLICE_MIN:
        out += _slice_lines(filled, "fill session",
                            lambda s: fill_session(s.get("filled_ts")))
    with_ctx = [s for s in filled if s["card"].get("context")]
    if len(with_ctx) >= SLICE_MIN:
        out += _slice_lines(with_ctx, "regime", lambda s: _ctx(s, "regime"))
        out += _slice_lines(with_ctx, "funding pctile", _funding_bucket)
        out += _slice_lines(with_ctx, "setup type", lambda s: _ctx(s, "setup_type"))
    elif filled:
        out.append(f"- context slices: pending ({len(with_ctx)} filled cards "
                   f"carry context, section renders at {SLICE_MIN})")
    return out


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
                  ("invalidated", "target_hit", "expired", "scratched")]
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
            out += context_sections(filled)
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
