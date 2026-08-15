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
import json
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

from openinterests.intraday import book as _book          # noqa: E402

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


#: LES SEPT ÉTAPES DU CYCLE, et ce qui les mesure aujourd'hui.
#:
#: Vincent, 2026-08-15 : *« je veux aussi qu'il analyse chacune des 7
#: étapes du cycle pour analyser les performances de chaque étape et de
#: l'ensemble afin de fournir des axes d'amélioration. Le système en
#: entier doit s'auto améliorer en continu. »*
#:
#: UNE ÉTAPE SANS MÉTRIQUE EST LE PLUS GROS RÉSULTAT DE CE RAPPORT. Le
#: réflexe serait d'inventer un chiffre pour remplir la ligne ; ce
#: serait exactement le défaut que ce projet paie en boucle — un nombre
#: qui ressemble à une mesure sans en être une. Une étape non mesurée
#: est donc rendue comme telle, et son axe d'amélioration est « la
#: mesurer », ce qui est vrai et actionnable.
STAGES = (
    ("1. Découverte", "idées captées, et combien deviennent des setups"),
    ("2. Catégorisation", "familles actives et couverture"),
    ("3. Plans de trades", "géométrie des cartes émises"),
    ("4. Sélection", "ce que l'étage de sélection ajoute, en R par trade"),
    ("5. Exécution simulée", "ce que le plafond de portefeuille coûte"),
    ("6. Analyse", "la décomposition est-elle lisible"),
    ("7. Optimisation", "un bump par semaine, motivé"),
)


def stage_readings(result: dict, ideas: int, bumps: list) -> list:
    """Une ligne par étape : (nom, mesure, axe d'amélioration).

    La mesure est None quand rien ne la produit — et c'est alors l'axe
    d'amélioration qui porte l'information.
    """
    cohorts = result.get("cohorts") or {}
    # La cohorte la plus fournie : lire la somme de toutes mélangerait
    # deux détecteurs, ce que `cohorts()` refuse par construction.
    key, cohort = None, None
    for k, c in cohorts.items():
        n = sum((c.get("levels") or {}).get(a, {}).get("n", 0)
                for a in ("null", "raw", "selected"))
        if cohort is None or n > sum(
                (cohort.get("levels") or {}).get(a, {}).get("n", 0)
                for a in ("null", "raw", "selected")):
            key, cohort = k, c
    out = []

    out.append(("1. Découverte",
                f"{ideas} idée(s) au pool" if ideas else None,
                "aucun lien mesuré entre une idée captée et une carte "
                "émise : c'est le maillon manquant de l'étape 1"))

    out.append(("2. Catégorisation", None,
                "aucune métrique — la couverture des familles n'est "
                "comparée à rien. La mesurer est l'axe."))

    out.append(("3. Plans de trades", None,
                "la géométrie n'est pas un terme attribuable : les deux "
                "groupes partagent les niveaux du détecteur. "
                "Recalculable sur MFE/MAE, pas encore fait."))

    if cohort:
        links = cohort.get("links") or {}
        lev = cohort.get("levels") or {}
        sel, raw = links.get("sélection"), (lev.get("raw") or {}).get("n", 0)
        n_sel = (lev.get("selected") or {}).get("n", 0)
        readable = raw >= ra.LINK_MIN_N and n_sel >= ra.LINK_MIN_N
        out.append((
            "4. Sélection",
            (f"{sel:+.3f}R par trade ({key})" if sel is not None else None),
            ("lisible" if readable else
             f"sous le plancher ({n_sel}/{raw} contre {ra.LINK_MIN_N} par "
             "côté) — c'est un chiffre, pas une lecture")))
        book = cohort.get("book") or {}
        # PAS DE REPLI SILENCIEUX SUR UNE CHAÎNE LITTÉRALE (finding
        # [Q1]) : si la politique vive changeait de nom, l'étape 5
        # rendrait `None` sans qu'on sache si c'est faute de données ou
        # faute de mauvaise clé — deux causes qu'il faut distinguer.
        live = book.get(_book.LIVE_POLICY) or {}
        out.append((
            "5. Exécution simulée",
            (f"{live.get('taken', 0)} pris, {live.get('refused', 0)} "
             f"refusés, {live.get('refused_r', 0):+.2f}R refusé"
             if live else None),
            "le R refusé positif signifie que le plafond a coûté ; "
            "négatif, qu'il a protégé"))
        out.append((
            "6. Analyse",
            f"{sum(1 for v in links.values() if v is not None)} terme(s) "
            f"calculé(s) sur {len(links)}",
            ("la chaîne se lit" if readable else
             "la chaîne rend des chiffres et pas des lectures")))
    else:
        for name in ("4. Sélection", "5. Exécution simulée", "6. Analyse"):
            out.append((name, None, "aucune cohorte résolue"))

    out.append(("7. Optimisation",
                f"{len(bumps)} bump(s) dans la fenêtre",
                ("au plus un par semaine — au-delà, l'attribution est "
                 "perdue" if len(bumps) > 1 else "cadence tenue")))
    return out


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


def render(out: dict, today: str, stages: "list | None" = None) -> str:
    lines = ["# Étape 7 — lecture du cycle et proposition hebdomadaire", "",
             f"Fenêtre : {WINDOW_DAYS} jours jusqu'au {today}.", ""]
    if stages is not None:
        lines += ["## Les sept étapes", "",
                  "| étape | mesure | axe d'amélioration |", "|---|---|---|"]
        for name, value, axis in stages:
            lines.append(f"| {name} | {value or '**non mesurée**'} | {axis} |")
        missing = [n for n, v, _ in stages if v is None]
        lines.append("")
        if missing:
            lines.append(
                f"**{len(missing)} étape(s) sur {len(stages)} sans "
                f"mesure** : {', '.join(missing)}. C'est le résultat le "
                "plus important de ce tableau — une étape non mesurée ne "
                "peut pas s'améliorer, et inventer un chiffre pour "
                "remplir la ligne serait pire que la laisser vide.")
        else:
            lines.append("Les sept étapes portent une mesure.")
        lines += ["", "## Proposition", ""]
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


#: Où le rapport est ÉCRIT. `cron.log` n'est pas un lecteur : la sortie
#: de l'étape 7 y était noyée derrière `|| true`, donc un échec passait
#: inaperçu et personne ne pouvait dire quand le rapport avait tourné
#: pour la dernière fois — le défaut exact que cette étape prétend
#: fermer, reproduit dans sa propre livraison (finding [Q3] de la revue).
def report_path(briefs_dir, today: str) -> Path:
    return Path(briefs_dir) / f"{today}-stage7.md"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--journal", default="data/filtered_cards.jsonl")
    ap.add_argument("--ruleset", default=str(REPO / "docs" / "RULESET.md"))
    ap.add_argument("--briefs", default=str(REPO / "briefs"))
    ap.add_argument("--today", default=None,
                    help="AAAA-MM-JJ ; épingle la fenêtre pour les tests")
    a = ap.parse_args(argv)
    today = a.today or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    jp = Path(a.journal)
    if not jp.is_absolute():
        jp = REPO / jp
    rp = Path(a.ruleset)
    changelog = rp.read_text(encoding="utf-8") if rp.exists() else ""
    result = ra.read(jp)
    pool = REPO / "data" / "idea_pool.jsonl"
    ideas = len([ln for ln in pool.read_text(encoding="utf-8",
                                             errors="ignore").splitlines()
                 if ln.strip()]) if pool.exists() else 0
    out = propose(result, changelog, today)
    stages = stage_readings(result, ideas,
                            bumps_in_window(changelog, today))
    text = render(out, today, stages)
    print(text)
    # LE RAPPORT EST PERSISTÉ, DATÉ. C'est ce qui donne un lecteur à
    # l'étape 7 : `health_check` vérifie sa fraîcheur, et un dimanche
    # sans fichier devient visible au lieu d'être une ligne manquante
    # dans un log que personne ne relit.
    try:
        path = report_path(a.briefs, today)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"écrit : {path}")
    except OSError as e:      # noqa: BLE001
        print(f"!! rapport NON écrit ({type(e).__name__}: {e})")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
