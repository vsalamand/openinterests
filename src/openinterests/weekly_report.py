"""Deterministic weekly system dashboard — sent Fridays after the brief.

One Telegram message, four sections (reader ask 2026-08-03: "comment
suivre facilement les performances du système ?"):

  PRODUITS  — brief quality per product (judge scores, gate outcomes,
              trigger calls scored against the daily-close rule);
  AGENT     — the edge under construction: per-cohort fill progress
              toward the N=40 verdict, W/L, avg R, shadow control count;
  OPS       — health-check verdict + data-gap average (a green system
              must prove its effect, not its exit code);
  COÛTS     — tracked spend per product against the ~50$/month cap.

Pure aggregation of metrics/outcomes/cards/shadow journals over a rolling
window (cohort progress is ALL-TIME — the verdict clock never resets with
the week). No LLM, $0, never blocks the daily run. Manual reader ratings
were retired 2026-08-03.
"""
from __future__ import annotations

from openinterests import cost as cost_mod
from openinterests.cards import report as _report

import json
from datetime import datetime, timezone
from pathlib import Path

TS_FMT = "%Y-%m-%dT%H:%MZ"
_TS_FMTS = (TS_FMT, "%Y-%m-%dT%H:%M:%SZ")  # metrics format, card format
_DAY = 86400
#: Monthly budget cap (Vincent, 2026-08-02).
COST_CAP_USD = 50.0
#: The intraday filled-card count restarted at the round-1 geometry freeze
#: (VALIDATION-intraday.md Protocol notes, 2026-08-05; superseding the
#: 2026-08-03 grade-capture restart) — cards created before this date stay
#: journaled but leave the N=40 decision count.
INTRADAY_COUNT_FROM = "2026-08-05"
#: Decision N per product protocol (swing's VALIDATION is deferred; its
#: fills render without a /40 target until the protocol is registered).
VERDICT_N = {"intraday": 40}


def _load_jsonl(path) -> list:
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
    return out


def _ts_num(v) -> "float | None":
    """Epoch seconds from either a unix int (Telegram) or our ISO format."""
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        for fmt in _TS_FMTS:
            try:
                return datetime.strptime(v, fmt).replace(
                    tzinfo=timezone.utc).timestamp()
            except ValueError:
                continue
    return None


def _in_window(v, since: float, until: float) -> bool:
    t = _ts_num(v)
    return t is not None and since <= t <= until


def _fmt_day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%b %d")


def _product_of(m: dict) -> str:
    return m.get("product") or "swing"  # rows predating the field are swing


def _calls_line(outcomes_path, since: float, until: float) -> str:
    outs = [o for o in _load_jsonl(outcomes_path)
            if _in_window(o.get("evaluated_ts"), since, until)]
    ranges = [o for o in outs if o.get("outcome") == "range"]
    breaks = [o for o in outs if o.get("outcome") in ("up_break", "down_break")]

    def worked(o) -> bool:
        f = o.get("follow_pct") or 0.0
        return f >= 0 if o["outcome"] == "up_break" else f <= 0

    n_worked = sum(1 for o in breaks if worked(o))
    if not outs:
        return "Calls: none scored this week"
    parts = []
    if ranges:
        parts.append(f"{len(ranges)} range held")
    if breaks:
        parts.append(f"{len(breaks)} break(s): {n_worked} worked, "
                     f"{len(breaks) - n_worked} faded")
    return f"Calls: {len(outs)} scored — " + ", ".join(parts)


def is_gate_rejection(m: dict) -> bool:
    """La ligne de métriques est-elle un REJET DU GATE — un brief qui
    n'a jamais été publié ?

    TROUVÉ LE 2026-08-23, sur le vrai journal du VPS, en chassant une
    contradiction que le panel signalait depuis deux semaines : OPS
    disait « 0 rejet / 102 générations » quand PRODUITS disait « 34
    run(s) published nothing (34 gate) ». Les deux comptaient
    `passed is False` — mais `passed` porte DEUX sens selon l'étape qui
    écrit la ligne :

      * au gate (`daily_brief` ~l.2631) : le brief est mort, rien n'est
        parti, `lint_pass: False`, plus `gate_class` depuis le 14/08 ;
      * APRÈS publication (~l.2719) : `passed` est le verdict du JUGE,
        et `lint_pass: True`. Le brief a été rendu, envoyé sur Telegram,
        ses cartes émises — il a simplement scoré sous la barre.

    Les 34 « rejets gate » du dashboard étaient les seconds : 34 briefs
    PUBLIÉS. Le nombre le plus fort de la page — celui que le panel
    lisait comme une panne de production — parlait de qualité
    éditoriale, sous une étiquette qui disait l'inverse. Le compte réel
    de rejets du gate sur trente jours est zéro.

    LE DISCRIMINANT EST `lint_pass`, PAS `gate_class` : le gate écrit
    `lint_pass: False` DEPUIS TOUJOURS, là où `gate_class` n'existe que
    depuis le 2026-08-14 — s'ancrer dessus effacerait silencieusement
    l'historique d'avant. Les trois autres écrivains de `passed: False`
    (données de base absentes, plafond de génération, API de génération
    morte) posent tous `aborted`, d'où l'exclusion.

    ET IL Y A UNE SEULE IMPLÉMENTATION, importée par les deux lecteurs.
    C'est exactement le défaut de surface jumelle que ce projet paie en
    boucle : une décision réécrite à deux endroits diverge à la première
    évolution — ici dès que le juge a commencé à écrire `passed`.
    """
    return (m.get("passed") is False
            and m.get("lint_pass") is False
            and not m.get("aborted"))


def _product_lines(rows: list) -> list:
    out = []
    for product, label in (("swing", "Swing"), ("intraday", "Day Trade")):
        prows = [m for m in rows
                 if _product_of(m) == product and not m.get("checkin")]
        if not prows:
            continue
        gen = [m for m in prows if (m.get("attempts") or 0) > 0]
        judged = [m for m in prows if m.get("judge_accuracy") is not None]
        aborted = [m for m in prows if m.get("aborted")
                   or is_gate_rejection(m)]
        # SOUS LA BARRE DU JUGE, ce n'est PAS « rien publié » : le brief
        # est parti. Compté à part, jamais fondu dans les pannes.
        below_bar = [m for m in prows if m.get("passed") is False
                     and not is_gate_rejection(m) and not m.get("aborted")]
        line = f"{label}: {len(gen)} brief(s)"
        if judged:
            acc = sum(m["judge_accuracy"] for m in judged) / len(judged)
            rec = sum(m["judge_recipe"] for m in judged) / len(judged)
            voi = sum(m["judge_voice"] for m in judged) / len(judged)
            # NAME THE AXES. "judge 4.2/3.4/3.6" is three numbers in a row
            # with nothing to say which is which (round 14) — and the
            # weakest of the three is the one the next fix should aim at.
            line += (f" · judge acc/recipe/voice "
                     f"{acc:.1f}/{rec:.1f}/{voi:.1f}")
        if aborted:
            # WITH THE REASON. "9 run(s) published nothing" out of eleven is
            # the loudest number on the dashboard and it said nothing about
            # what went wrong (round 14). The two causes need different
            # actions: a gate failure is the read's problem, a starved run
            # is the data's.
            gate = [m for m in aborted if is_gate_rejection(m)]
            starved = [m for m in aborted if m.get("aborted")]
            why = ", ".join(p for p in (f"{len(gate)} gate" if gate else "",
                                        f"{len(starved)} data" if starved
                                        else "") if p)
            line += (f" · {len(aborted)} run(s) published nothing"
                     + (f" ({why})" if why else ""))
        if below_bar:
            line += f" · {len(below_bar)} published under the judge bar"
        out.append(line)
    checkins = sum(1 for m in rows if m.get("checkin"))
    if checkins:
        out.append(f"Check-ins: {checkins} ($0)")
    return out


#: Terminal statuses that mean the card FILLED and then resolved with an
#: R. One list, because the pooled total and the per-cohort stats must
#: count the same population — two hand-written tuples of the same four
#: strings is the twin-drift defect, and the two numbers would disagree
#: on the same page the day someone adds a fifth status.
_RESOLVED_STATUSES = _report.SCORED


def _cohort_stats(states: list) -> dict:
    """Fill progress + outcomes over one cohort's card states (all-time)."""
    resolved = [s for s in states if s["status"] in _RESOLVED_STATUSES]
    live_filled = [s for s in states if s["status"] == "filled"]
    rs = [s["r"] for s in resolved if s.get("r") is not None]
    wins = sum(1 for r in rs if r > 0)
    return {
        "fills": len(resolved) + len(live_filled),
        # `open` meant "filled or waiting" while the book below used the
        # same word for "filled" alone. Two names, two meanings, no overlap.
        "carried": len(live_filled),
        "waiting": sum(1 for s in states if s["status"] == "open"),
        "wins": wins, "losses": len(rs) - wins,
        "avg_r": (sum(rs) / len(rs)) if rs else None,
        "no_fill": sum(1 for s in states if s["status"] == "no_fill"),
    }


def _agent_lines(cards_path, shadow_path, book: "list | None" = None) -> list:
    from openinterests.cards import journal as journal_mod
    out = []
    states = list(journal_mod.cards_state(
        journal_mod.load_events(cards_path)).values()) if cards_path else []
    for tf, label in (("swing", "Swing"), ("intraday", "Day Trade")):
        pool = [s for s in states if s["card"]["timeframe"] == tf]
        if tf in VERDICT_N:
            pool = [s for s in pool
                    if s["card"]["created_at"] >= INTRADAY_COUNT_FROM]
        if not pool:
            continue
        st = _cohort_stats(pool)
        target = f"/{VERDICT_N[tf]}" if tf in VERDICT_N else ""
        # THE ARITHMETIC HAS TO CLOSE. "18 fills · 5W/12L · 5 live" invited
        # the reader to add, and the numbers did not: fills counts cards
        # that filled AND are still open, W/L counts only the resolved
        # ones, and "live" then meant something a THIRD line called "open"
        # (all three filed, round 13). Every count now says what it counts.
        line = f"{label}: {st['fills']}{target} filled"
        if tf in VERDICT_N:
            line += " toward verdict"
        else:
            # SAY WHY THERE IS NO DENOMINATOR. Day Trade shows `2/40`, swing
            # showed a bare count, and both reviewers read the gap as a
            # missing number rather than as the protocol it is: swing's
            # VALIDATION is deferred until the end of calibration (~6
            # months), so no N is registered to divide by. An absent target
            # that explains itself is information; an absent one that does
            # not is a hole.
            line += " · no verdict N yet (swing protocol deferred)"
        done = st["wins"] + st["losses"]
        if done:
            line += f" · {done} resolved: {st['wins']}W/{st['losses']}L"
            if st["avg_r"] is not None:
                line += f" · {st['avg_r']:+.2f}R avg"
        if st["carried"]:
            line += f" · {st['carried']} still open"
        if st["waiting"]:
            line += f" · {st['waiting']} waiting"
        out.append(line)
    # LA NORTH STAR, POOLÉE — la somme des R réalisés, toutes versions.
    #
    # Les lignes ci-dessus donnent une MOYENNE par produit ; aucune ne
    # donne le cumul, et c'est pourtant lui la métrique qui arbitre tous
    # les arbitrages (clause du 2026-08-12). Il n'était affiché nulle
    # part avant le 2026-08-15 : sept versions à petit n, et la somme à
    # faire de tête.
    #
    # Une SOMME poole (l'unité est la même dans toute version : une carte
    # = 1R de risque) ; une DIFFÉRENCE DE MOYENNES ne poole pas, et
    # `r_attribution.cohorts()` garde ce refus entier. Le contrôle
    # mécanique n'entre pas dans cette somme — c'est un autre journal, et
    # son score reste scellé jusqu'à la lecture de bord de round.
    #
    # LA MÊME FONCTION QUE LE DASHBOARD. La première version recalculait
    # ici ce que `dashboard.pooled_realised` calculait là-bas : deux
    # implémentations de la north star, sur deux surfaces, que rien ne
    # forçait à coïncider. Le gate QA a bloqué au constat [Q6], sur un
    # diff dont les commentaires dénonçaient ce défaut trois lignes plus
    # haut. Il n'y a plus qu'un calcul.
    #
    # SANS LA DATE DE REDÉMARRAGE. `INTRADAY_COUNT_FROM` décide quelles
    # cartes comptent pour un VERDICT — c'est une convention de mesure.
    # Le R réalisé, lui, est un fait : une carte d'avant le redémarrage a
    # gagné ou perdu son R pour de bon, et l'effacer du cumul ferait dire
    # à la north star autre chose que « où on en est ». Le dashboard
    # somme la même population, sans filtre de date non plus.
    totals = _report.realised_totals(states)
    resolved = [s for s in states
                if s.get("status") in _report.SCORED
                and s.get("r") is not None
                and (s.get("card") or {}).get("direction") != "flat"]
    if resolved:
        total, wins = totals["cum_r"], totals["w"]
        # L'ARITHMÉTIQUE DOIT FERMER (constat du round 13, trois voix).
        # Les lignes produit ci-dessus EXCLUENT les cartes intraday
        # antérieures au redémarrage du comptage ; cette somme les
        # inclut. Un lecteur qui additionne les lignes n'obtiendrait pas
        # ce total, et un écart muet se lit comme une erreur. Il est donc
        # nommé, avec son nombre, chaque fois qu'il existe.
        pre = sum(1 for s in resolved
                  if (s.get("card") or {}).get("timeframe") in VERDICT_N
                  and (s.get("card") or {}).get("created_at", "")
                  < INTRADAY_COUNT_FROM)
        gap = (f" · dont {pre} d'avant le redémarrage du comptage "
               f"intraday, absente{'s' if pre > 1 else ''} des lignes "
               f"ci-dessus" if pre else "")
        out.append(f"R cumulé (toutes versions): {total:+.2f}R sur "
                   f"{len(resolved)} résolutions{gap} · {wins}W/"
                   f"{len(resolved) - wins}L · somme, pas une moyenne")
    shadow = list(journal_mod.cards_state(
        journal_mod.load_events(shadow_path)).values()) if shadow_path else []
    if shadow:
        st = _cohort_stats(shadow)
        # NO W/L, NO AVERAGE R — and the line says so rather than leaving a
        # gap the reviewers fill with "instrumentation missing" every round.
        # The shadow rules are pre-registered (docs/SHADOW-CARDS.md): the
        # control cohort is read at ROUND BOUNDARIES, next to the product
        # cohort's verdict. Printing its running score weekly is exactly
        # the mid-round peek the pre-registration forbids — it is the
        # comparison arm of H-C, and a number you watch is a number you
        # start steering toward.
        out.append(f"Control (shadow): {len(shadow)} card(s) · "
                   f"{st['fills']} filled · score sealed until the round "
                   f"verdict (pre-registered)")
    # WHAT IS CARRIED, rendered by the ONE book renderer the daily run
    # already owns and passed in here (Vincent, 2026-08-07: the state half
    # of the trading agent moved to the dashboard). A second implementation
    # of the same block is the twin-drift defect this project keeps paying
    # for, so there is not one.
    if book:
        out += [""] + list(book)
    if not out:
        out.append("Cards: none yet")
    return out




def gate_kpi_line(rows: list) -> str:
    """LE KPI QUALITÉ DU GATE, dans la section que quelqu'un lit.

    Vincent, 2026-08-14 : « Il faut comprendre surtout pourquoi il y a
    des erreurs et les corriger. C'est un kpi de qualité. »

    J'ai construit `analysis/gate_failures.py` le jour même et je ne l'ai
    branché À RIEN — un instrument qui mesure la distance entre « le code
    est juste » et « la chose déployée fait son travail », que personne
    n'exécutait. La classe exacte que ce projet paie en boucle, reproduite
    dans le correctif censé la fermer, deux heures après l'avoir nommée.

    LE TAUX, JAMAIS LE COMPTE SEUL. « 11 rejets » se lit comme une
    catastrophe ou comme rien selon l'humeur du lecteur ; « 11 sur 90 »
    se lit. Et la CAUSE DOMINANTE est nommée, parce que c'est elle qui
    dit quoi corriger : le comptage du 14 août a montré six rejets sur
    onze pour un seul acronyme absent d'un dictionnaire.
    """
    fails = [m for m in rows if is_gate_rejection(m)]
    # LE DÉNOMINATEUR EST « CE QUI A ÉTÉ GÉNÉRÉ », littéralement :
    # `attempts > 0`, le même critère que la ligne PRODUITS. Il comptait
    # `passed` truthy, ce qui mélangeait DEUX populations étrangères au
    # gate (2026-08-23, troisième défaut de la même ligne) :
    #   * un brief publié puis scoré sous la barre du JUGE avait
    #     `passed: False` et disparaissait des DEUX termes du taux ;
    #   * un check-in, une réutilisation de cache et une journée en
    #     shadow zéro écrivent tous `passed: True, attempts: 0` — aucune
    #     génération, aucun appel au gate. Sous shadow zéro, où RIEN
    #     n'est généré depuis le 16/08, la ligne annonçait quand même
    #     « 0 rejet / 36 générations » : vert par absence, dans le KPI.
    # Un taux dont numérateur et dénominateur viennent de populations
    # différentes n'est pas une mesure faible, c'est une autre quantité
    # (clause du 2026-08-15). Zéro génération se dit maintenant.
    total = len([m for m in rows
                 if (m.get("attempts") or 0) > 0 and not m.get("aborted")])
    if not total:
        return "Gate: no generation this week"
    if not fails:
        return f"Gate: 0 rejection / {total} generations"
    classes: dict = {}
    for m in fails:
        k = m.get("gate_class") or "cause not journalled (before 08-14)"
        classes[k] = classes.get(k, 0) + 1
    top, n = max(classes.items(), key=lambda kv: kv[1])
    burned = sum(float(m.get("cost_usd") or 0.0) for m in fails)
    return (f"Gate: {len(fails)} rejection(s) / {total} generations "
            f"({100 * len(fails) / total:.0f}%), {burned:.2f}$ burned — "
            f"top cause `{top}` ({n})")


def build_report(*, metrics_path, outcomes_path,
                 cards_path=None, shadow_path=None,
                 health_line: "str | None" = None,
                 book: "list | None" = None,
                 now_ts: int, window_days: int = 7) -> str:
    since, until = now_ts - window_days * _DAY, now_ts
    rows = [m for m in _load_jsonl(metrics_path)
            if _in_window(m.get("ts"), since, until)]

    lines = [f"📊 System weekly · {_fmt_day(since)} – {_fmt_day(until)}", ""]

    lines.append("PRODUITS")
    lines += _product_lines(rows) or ["no runs this week"]
    lines.append(_calls_line(outcomes_path, since, until))
    lines.append("")

    lines.append("AGENT")
    lines += _agent_lines(cards_path, shadow_path, book)
    lines.append("")

    lines.append("OPS")
    # NOT "failures": PRODUITS counts runs that published nothing, OPS
    # counts health-check assertions. One word for two things read as a
    # contradiction ("11 failed runs vs 0 failure", round 13).
    lines.append(health_line or "Health check: not available this run")
    gapped = [m.get("gaps") for m in rows if m.get("gaps") is not None]
    if gapped:
        lines.append(f"Data gaps: {sum(gapped) / len(gapped):.1f} avg "
                     f"source failure(s) per run")
    lines.append(gate_kpi_line(rows))
    lines.append("")

    lines.append(f"COÛTS (cap ~{COST_CAP_USD:.0f}$/mois)")
    # EVERY call, not the generation alone (Vincent, 2026-08-13: « calcule
    # le coût de tous les appels »). The line used to sum `cost_usd`,
    # which the panel path deliberately never wrote — so the panels, the
    # single biggest bucket, sat outside the total while the cap line
    # claimed to be one. `summarise` prices them from their token counts
    # and, crucially, reports what it still could NOT price.
    summary = cost_mod.summarise(rows, product_of=_product_of)
    by_product = summary["by_product"]
    total = summary["total_usd"]
    labels = {"swing": "Swing", "intraday": "Day Trade",
              "panel": "Panels"}
    parts = [f"{labels.get(p, p)} ${c:.2f}"
             for p, c in sorted(by_product.items()) if c]
    monthly = total * 30 / window_days
    lines.append((" · ".join(parts) + " · " if parts else "")
                 + f"total ${total:.2f}/sem (~${monthly:.0f}/mois, "
                 + ("sous le cap)" if monthly <= COST_CAP_USD else "AU-DESSUS du cap)")
                 + f" — tous appels, tarifs au {cost_mod.AS_OF}")
    if summary["unpriced"]:
        # Named, never dropped: a total that silently omits what it
        # cannot price is a floor presented as a total.
        lines.append(f"  ⚠ {summary['unpriced']} appel(s) NON tarifé(s) — "
                     + ", ".join(f"{m} ×{n}" for m, n
                                 in summary["unpriced_models"].items())
                     + " : le total ci-dessus est un plancher")
    lines.append(_panel_line(rows))
    return "\n".join(lines)


def _panel_line(rows: list) -> str:
    """What the review panels consumed — tokens AND dollars.

    It printed volume only, and the reason was sound at the time: the
    rate card covered the two Claude models the pipeline generates with
    and none of the review vendors, and a made-up figure on the one line
    whose job is to say whether we are under the cap is worse than an
    honest volume.

    That reason is gone (2026-08-13). The rate card now carries every
    vendor the panel calls, each rate dated and sourced, and anything
    still unpriceable is NAMED by the cost line above rather than
    dropped. Volume stays beside the dollars because a token count is
    the thing that does not go stale when a vendor changes its price.
    """
    prows = [m for m in rows if _product_of(m) == "panel"]
    if not prows:
        # SAY WHAT THE OTHER SCORES ARE. A reviewer read "aucun run
        # mesuré" beside the judge scores of the PRODUITS section and
        # concluded the monthly cost was unverifiable (round 16) — two
        # different spends, one of which is measured and named right
        # above. The line says which is which.
        return ("Panels : aucun run mesuré cette semaine — les notes "
                "des produits ci-dessus sont celles du juge, une "
                "dépense distincte et déjà comptée")
    tin = sum(m.get("tokens_in") or 0 for m in prows)
    tout = sum(m.get("tokens_out") or 0 for m in prows)
    calls = sum(m.get("calls") or 0 for m in prows)
    # RUNS, not rounds. run-daily and run-intraday each panel their own
    # product and each writes a row, so a normal week has fourteen runs
    # over seven days — and a preview adds more. Calling them "rounds"
    # would print a number the reader would compare with the review
    # cadence and find wrong.
    priced = cost_mod.summarise(prows)
    return (f"Panels : {len(prows)} run(s) · {calls} review(s) · "
            f"{tin / 1000:.0f}k tokens in / {tout / 1000:.0f}k out · "
            f"${priced['total_usd']:.2f} — compté dans le total ci-dessus")
