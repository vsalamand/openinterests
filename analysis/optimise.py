#!/usr/bin/env python3
"""ÉTAPE 7 — la boucle qui referme le cycle.

    PYTHONPATH=src ./.venv/bin/python analysis/optimise.py

CE QUI MANQUAIT. La décomposition du R se calcule tous les matins, part
dans `cron.log`, et **rien ne la consomme**. C'est la définition d'un
instrument sans lecteur, et c'est ce qui sépare « on mesure » de
« l'agent apprend ».

LA RÈGLE, ÉCRITE AVANT CE CODE (docs/INTRADAY-CYCLE.md §4)
-----------------------------------------------------------
> Le cycle est quotidien, l'optimisation est **hebdomadaire**. Le jour
> produit des observations ; la semaine produit au plus **UN** bump de
> version, motivé par un terme identifié de la décomposition du R, avec
> son bras contrefactuel virtuel. Un changement qu'aucun terme ne motive
> n'est pas une optimisation, c'est un réglage.

Ce module ne fait qu'exécuter cette règle. Il n'en invente aucune.

CE QU'IL REFUSE DE FAIRE, ET C'EST L'ESSENTIEL
----------------------------------------------
**Il ne propose rien quand aucun terme n'est lisible.** C'est le cas par
défaut, et ce sera le cas la plupart des semaines : le plancher de
`LINK_MIN_N` par côté n'est pas atteint, donc la décomposition rend des
chiffres et pas des lectures. Un optimiseur qui trouve toujours quelque
chose à changer est un générateur de dérive — il ferait exactement ce
que la clause du 2026-08-11 interdit, une semaine à la fois.

**Il ne choisit aucun NIVEAU de seuil.** Tout réglage qui refuse quelque
chose appartient à Vincent (clause du 2026-08-12). Ce module nomme le
terme qui motive un changement ; le chiffre reste un arbitrage.

**Il PROPOSE, il ne décide pas** (clause du 2026-08-02 : l'agent
propose, Vincent arbitre).

POURQUOI « UN SEUL PAR SEMAINE » EST UNE CONTRAINTE DE MESURE
--------------------------------------------------------------
Deux bumps la même semaine rendent l'attribution impossible : le R de la
semaine suivante ne peut plus être rattaché à l'un ou à l'autre. Ce
n'est pas de la prudence, c'est la condition pour que le compteur
signifie quelque chose. Le module lit le changelog daté de
`docs/RULESET.md` et se tait si un bump a déjà eu lieu dans la fenêtre.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

_spec = importlib.util.spec_from_file_location(
    "r_attribution", REPO / "analysis" / "r_attribution.py")
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)

#: La fenêtre d'optimisation. Sept jours, parce que la règle dit
#: « hebdomadaire » ; le module ne choisit pas ce nombre, il l'applique.
WINDOW_DAYS = 7

#: Ce qu'un terme doit valoir, en R par trade, pour qu'on le dise
#: DOMINANT. Ce n'est pas un seuil de décision — il ne refuse rien et ne
#: déclenche rien tout seul — c'est le mot que le rapport emploie. En
#: dessous, le terme est rendu avec sa valeur et sans adjectif.
DOMINANT_R = 0.20

#: Les termes de la chaîne et le levier que chacun désignerait. La table
#: est explicite pour que « ce terme motive ce changement » soit une
#: correspondance déclarée, jamais une inférence du moment.
LEVERS = {
    "plancher (bras null)": (
        "aucun levier — c'est le niveau de référence, pas une étape "
        "actionnable"),
    "détection": (
        "les familles de détection : leurs paramètres, leur ouverture, "
        "ou le retrait d'une famille qui ne paie pas"),
    "sélection": (
        "la règle de sélection : les axes de confluence, le veto de "
        "structure, le minimum d'axes évaluables"),
}


def bumps_in_window(changelog: str, today: str,
                    days: int = WINDOW_DAYS) -> list:
    """Les versions montées dans la fenêtre, lues sur le changelog daté.

    C'est ce qui rend « au plus un par semaine » vérifiable au lieu
    d'être une intention. Le changelog est la source parce qu'il est ce
    que la clause du 2026-08-09 impose déjà : un bump SANS ligne datée
    est la dérive silencieuse, le seul péché qu'elle nomme.
    """
    cut = (datetime.strptime(today, "%Y-%m-%d").replace(tzinfo=timezone.utc)
           - timedelta(days=days)).strftime("%Y-%m-%d")
    out = []
    for line in (changelog or "").splitlines():
        m = re.match(r"\s*[-*]?\s*(\d{4}-\d{2}-\d{2})\s*[—–-]\s*(.+)", line)
        if m and cut < m.group(1) <= today:
            out.append((m.group(1), m.group(2).strip()))
    return out


def dominant_term(cohort: dict) -> "tuple | None":
    """(nom, valeur) du terme lisible le plus lourd, ou None.

    LISIBLE est la condition, pas GRAND. Un terme calculé sous le
    plancher d'échantillon est un chiffre ; le retenir parce qu'il est
    gros serait choisir le bruit le plus flatteur, ce qui est la
    définition du data-mining une semaine à la fois.
    """
    links = cohort.get("links") or {}
    levels = cohort.get("levels") or {}
    readable = []
    for name, from_arm, to_arm in ra.CHAIN:
        value = links.get(name)
        if value is None:
            continue
        n_to = (levels.get(to_arm) or {}).get("n") or 0
        n_from = (levels.get(from_arm) or {}).get("n") or 0 if from_arm else None
        if n_to < ra.LINK_MIN_N:
            continue
        if from_arm is not None and n_from < ra.LINK_MIN_N:
            continue
        readable.append((name, value))
    if not readable:
        return None
    return max(readable, key=lambda kv: abs(kv[1]))


def propose(result: dict, changelog: str, today: str) -> dict:
    """{proposal | None, why, cohort, term, value, blocked_by}.

    Une seule proposition, ou aucune. Le champ `why` est rempli dans
    tous les cas : un module qui rend « rien » sans dire pourquoi se lit
    comme une panne, et ce projet a déjà payé cette confusion.
    """
    already = bumps_in_window(changelog, today)
    if already:
        return {"proposal": None, "blocked_by": already,
                "why": (f"{len(already)} bump(s) déjà dans la fenêtre de "
                        f"{WINDOW_DAYS} jours — deux changements la même "
                        "semaine rendent l'attribution impossible")}
    best = None
    for key, cohort in (result.get("cohorts") or {}).items():
        term = dominant_term(cohort)
        if term is None:
            continue
        if best is None or abs(term[1]) > abs(best[2]):
            best = (key, term[0], term[1])
    if best is None:
        return {"proposal": None, "blocked_by": [],
                "why": (f"aucun terme lisible : chaque maillon reste sous "
                        f"{ra.LINK_MIN_N} résolutions par côté. Une "
                        "proposition ici serait un réglage, pas une "
                        "optimisation")}
    cohort_key, term, value = best
    return {"proposal": LEVERS.get(term, "levier non répertorié"),
            "cohort": cohort_key, "term": term, "value": value,
            "blocked_by": [],
            "dominant": abs(value) >= DOMINANT_R,
            "why": (f"terme le plus lourd parmi ceux qui sont lisibles, "
                    f"sur la cohorte {cohort_key}")}


def render(out: dict, today: str) -> str:
    lines = ["# Étape 7 — proposition d'optimisation hebdomadaire", "",
             f"Fenêtre : {WINDOW_DAYS} jours jusqu'au {today}.", ""]
    if out["proposal"] is None:
        lines.append(f"**Aucune proposition cette semaine.** {out['why']}.")
        if out["blocked_by"]:
            lines.append("")
            for date, what in out["blocked_by"]:
                lines.append(f"- {date} — {what}")
        lines.append("")
        lines.append("C'est le cas NORMAL, pas une panne. Un optimiseur "
                     "qui trouve toujours quelque chose à changer est un "
                     "générateur de dérive.")
        return "\n".join(lines) + "\n"
    adj = "**dominant**" if out["dominant"] else "le plus lourd (sous "\
        f"{DOMINANT_R:+.2f}R, donc à lire prudemment)"
    lines += [
        f"**Terme {adj}** : `{out['term']}` à {out['value']:+.3f}R par "
        f"trade, cohorte `{out['cohort']}`.",
        "",
        f"**Levier que ce terme désigne** : {out['proposal']}.",
        "",
        "**Ce que ce rapport ne fait pas** : choisir un niveau. Tout "
        "réglage qui refuse quelque chose est l'arbitrage de Vincent "
        "(clause du 2026-08-12). L'agent nomme le terme et le levier ; "
        "le chiffre se tranche.",
        "",
        "**Si un bump est décidé** : une seule version cette semaine, "
        "avec sa ligne datée au changelog. Un bump sans ligne datée est "
        "la dérive silencieuse — le seul péché que la clause du "
        "2026-08-09 nomme.",
    ]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--journal", default="data/filtered_cards.jsonl")
    ap.add_argument("--ruleset", default=str(REPO / "docs" / "RULESET.md"))
    ap.add_argument("--today", default=None,
                    help="AAAA-MM-JJ ; épingle la fenêtre pour les tests")
    a = ap.parse_args(argv)
    today = a.today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    jp = Path(a.journal)
    if not jp.is_absolute():
        jp = REPO / jp
    rp = Path(a.ruleset)
    changelog = rp.read_text(encoding="utf-8") if rp.exists() else ""
    print(render(propose(ra.read(jp), changelog, today), today))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
