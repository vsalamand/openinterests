#!/usr/bin/env python3
"""LE KPI QUALITÉ DU GATE — combien de briefs meurent, et de quoi.

    PYTHONPATH=src ./.venv/bin/python analysis/gate_failures.py
    PYTHONPATH=src ./.venv/bin/python analysis/gate_failures.py --days 30

Vincent, 2026-08-14 : *« Il faut comprendre surtout pourquoi il y a des
erreurs et les corriger. C'est un kpi de qualité. »*

POURQUOI CET INSTRUMENT EXISTE, ET CE QU'IL A DÉJÀ CORRIGÉ
----------------------------------------------------------
Avant lui, la seule trace d'un rejet était une ligne de `cron.log` —
un fichier que rien ne sauvegarde et que personne ne relit. La ligne de
métriques disait `passed: false` et s'arrêtait là. Résultat : le panel
du jour affirmait « 17 briefs bloqués gate », et le comptage réel en a
donné **11 sur 90 publiés (10,9 %)**, dont **6 pour un seul mot absent
d'un dictionnaire** — une cause déjà fermée le 10 août.

Deux leçons, et elles gouvernent la forme de ce fichier :

  1. **Un chiffre sans sa cause n'est pas un KPI.** « 11 rejets » ne dit
     pas quoi corriger ; « 6 sur 11 sont le même mot » le dit.
  2. **Corriger la cause la plus VISIBLE plutôt que la plus FRÉQUENTE**
     est l'erreur que le comptage évite. Les deux échecs que j'avais
     sous les yeux étaient les deux plus récents, pas les deux plus
     coûteux.

LA SOURCE, ET POURQUOI IL Y EN A DEUX
-------------------------------------
`data/metrics.jsonl` porte `gate_class` et `gate_violation` depuis le
2026-08-14 — c'est la source de référence : structurée, dans DATA_KEEP,
donc survivant au reset quotidien. Avant cette date les lignes existent
mais sans la cause, et l'HISTORIQUE de ces causes ne vit que dans
`cron.log`. Le script lit donc les deux et le DIT, plutôt que de
présenter une fenêtre tronquée comme un total — c'est la même règle que
pour un diff tronqué : une mesure amputée qui a l'air complète est pire
qu'une mesure absente.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

#: Une ligne de rejet dans cron.log, telle que `daily_brief` l'imprime.
CRON_LINE = re.compile(
    r"^(?P<asset>[A-Z0-9:]+): GATE FAILED after retry: (?P<violation>.*?)"
    r"(?:\s+cost=\$(?P<cost>[0-9.]+))?\s*$")


def _class_of(violation: str) -> str:
    from openinterests.validate import gate_failure_class
    return gate_failure_class([violation])


def _row_ts(r: dict) -> int:
    """L'horodatage de la ligne, en epoch.

    TROUVÉ LE 2026-08-17, dans le cron.log de la revue hebdomadaire :
    `int(r.get("ts") or 0)` levait `ValueError` sur CHAQUE ligne de
    production — `metrics.jsonl` porte toujours un `ts` ISO
    (`"2026-08-10T13:56Z"`), jamais un entier. Les tests de ce fichier
    passaient un entier synthétique (`"ts": 10`), donc rien ne l'a
    jamais fait échouer avant le vrai journal. Résultat : ce KPI n'a
    tourné avec succès AUCUNE fois depuis sa création le 14/08 — avalé
    en silence par le `|| true` du runner, exactement la classe de
    défaut qu'il existe pour éviter un niveau plus haut (une trace
    qu'un `print` avale, que rien n'agrège).

    Accepte les deux formes : l'entier des tests et des lignes qu'un
    futur appelant écrirait déjà en epoch, et l'ISO minute/seconde que
    la production écrit réellement — même normalisation que le reste
    du projet (`cards.schema.norm_ts` + `parse_iso`), jamais une
    deuxième implémentation du parsing.
    """
    raw = r.get("ts")
    if raw is None:
        return 0
    try:
        return int(raw)
    except (TypeError, ValueError):
        pass
    try:
        from openinterests.cards.schema import norm_ts, parse_iso
        return int(parse_iso(norm_ts(str(raw))).timestamp())
    except (ValueError, TypeError):
        return 0


def from_metrics(rows: list, since_ts: int = 0) -> dict:
    """Les rejets tels que le JOURNAL les porte. Source de référence."""
    fails, passes, cost = [], 0, 0.0
    for r in rows:
        if _row_ts(r) < since_ts:
            continue
        if r.get("passed"):
            passes += 1
            continue
        if r.get("aborted"):
            continue          # une panne d'API n'est pas un rejet du gate
        if r.get("gate_class") is None and r.get("gate_violation") is None:
            continue          # ligne d'avant l'instrumentation : non classable
        fails.append(r)
        cost += float(r.get("cost_usd") or 0.0)
    return {"fails": fails, "passes": passes, "cost": round(cost, 2),
            "classes": Counter(r.get("gate_class") or "unknown" for r in fails)}


def from_cron_log(text: str) -> dict:
    """L'HISTORIQUE, avant que la cause n'entre dans le journal. Sert à
    lire le passé — jamais à remplacer la source structurée."""
    fails, cost = [], 0.0
    for line in (text or "").splitlines():
        m = CRON_LINE.match(line.strip())
        if not m:
            continue
        v = m.group("violation").strip()
        c = float(m.group("cost") or 0.0)
        cost += c
        fails.append({"asset": m.group("asset"), "gate_violation": v,
                      "gate_class": _class_of(v), "cost_usd": c})
    return {"fails": fails, "cost": round(cost, 2),
            "classes": Counter(f["gate_class"] for f in fails),
            "published": text.count("sent=True")}


def render(metrics: dict, cron: dict, days: int | None) -> str:
    """Le KPI, en une page. Le TAUX d'abord — un compte de rejets sans
    son dénominateur se lit comme une catastrophe ou comme rien, selon
    l'humeur du lecteur."""
    out = ["# Gate — KPI qualité", ""]
    window = f"{days} derniers jours" if days else "tout l'historique"
    n_f, n_p = len(metrics["fails"]), metrics["passes"]
    total = n_f + n_p
    out.append(f"## Journal structuré (`data/metrics.jsonl`, {window})")
    if total:
        out.append(f"- **{n_f} rejets / {total} générations = "
                   f"{100 * n_f / total:.1f}%**, {metrics['cost']:.2f} $ brûlés")
    else:
        out.append("- aucune génération dans la fenêtre")
    if metrics["classes"]:
        out.append("")
        out.append("| cause | rejets |")
        out.append("|---|---|")
        for k, n in metrics["classes"].most_common():
            out.append(f"| `{k}` | {n} |")
    # LA PARTIE QU'ON NE PEUT PAS ENCORE LIRE, DITE À VOIX HAUTE.
    if not metrics["fails"] and cron["fails"]:
        out += ["", "> Le journal ne porte la cause que depuis le "
                "2026-08-14. Les rejets antérieurs sont comptés ci-dessous, "
                "depuis `cron.log`, qui n'est pas sauvegardé — ce total-là "
                "disparaîtra avec la machine."]
    if cron["fails"]:
        out += ["", f"## Historique (`data/cron.log`)", ""]
        pub = cron["published"]
        out.append(f"- **{len(cron['fails'])} rejets / {pub} briefs publiés**, "
                   f"{cron['cost']:.2f} $")
        out += ["", "| cause | rejets | exemple |", "|---|---|---|"]
        for k, n in cron["classes"].most_common():
            ex = next(f["gate_violation"] for f in cron["fails"]
                      if f["gate_class"] == k)
            out.append(f"| `{k}` | {n} | {ex[:90]} |")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=None)
    ap.add_argument("--metrics", default=str(REPO / "data" / "metrics.jsonl"))
    ap.add_argument("--cron", default=str(REPO / "data" / "cron.log"))
    a = ap.parse_args(argv)

    since = 0
    if a.days:
        since = int((datetime.now(timezone.utc)
                     - timedelta(days=a.days)).timestamp())
    rows = []
    p = Path(a.metrics)
    if p.exists():
        for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if ln.strip():
                try:
                    rows.append(json.loads(ln))
                except ValueError:
                    continue          # une ligne tronquée n'invalide pas le reste
    cp = Path(a.cron)
    cron_text = cp.read_text(encoding="utf-8", errors="ignore") if cp.exists() else ""
    print(render(from_metrics(rows, since), from_cron_log(cron_text), a.days))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
