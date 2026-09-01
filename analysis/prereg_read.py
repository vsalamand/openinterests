#!/usr/bin/env python3
"""LIRE LES HYPOTHÈSES PRÉ-ENREGISTRÉES — sur les cartes qu'elles ont le
droit de voir, et pas une de plus.

    PYTHONPATH=src ./.venv/bin/python analysis/prereg_read.py

PHASE 2 (docs/PLAN-FINIR.md). Le registre `docs/PREREGISTRATIONS.jsonl`
n'est pas un document d'intention : ce script l'exécute. Chaque
hypothèse est évaluée sur les cartes **créées après son inscription**,
le filtre étant appliqué par `prereg.eligible`, donc impossible à
oublier.

POURQUOI UN LECTEUR, ET PAS SEULEMENT UN MODULE
------------------------------------------------
Un instrument que personne ne lance ne mesure rien — c'est la lentille
« qui lit la sortie » du gate QA, et ce projet l'a déjà payée deux fois
le même jour (le KPI qualité construit et branché à rien, le R cumulé
calculé nulle part). Ce script tourne dans `run-daily.sh` et sa sortie
part dans `cron.log`, à côté du reste.

CE QU'IL NE FAIT PAS
--------------------
Il ne choisit aucun seuil, il n'en propose aucun, et il refuse de
qualifier de LECTURE ce qui est sous le plancher. Une hypothèse
exploratoire rend son chiffre en disant qu'il ne décide rien.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

from openinterests.research import prereg              # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "r_attribution", REPO / "analysis" / "r_attribution.py")
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)

REGISTRY = REPO / "docs" / "PREREGISTRATIONS.jsonl"

#: LES KINDS QUI NE SE JUGENT PAS SUR LE JOURNAL DE CARTES v4.
#:
#: `protocol_freeze` et `candidate_rule` : ère V5.2 (2026-08-31) — gels de
#: protocole, et candidats jugés par leurs propres regards forward
#: journalisés dans LOOKS.
#: `program_open` et `stress_readout` : ère Machine V2 (`docs/MACHINE-V2.md`
#: §S0.9, §S2.9, §4.1, gelée 2026-09-01) — l'ouverture d'un programme est un
#: memo de mécanisme, et un readout de stress est un verdict KILL-ONLY sur
#: fenêtres brûlées. Ni l'un ni l'autre n'a de population de cartes, et ni
#: l'un ni l'autre ne rend un lift.
#:
#: La liste est UNE constante lue à deux endroits (`split_for` et `main`)
#: parce qu'elle l'était en double avant : deux copies d'une même règle
#: divergent, et ici la divergence aurait fait sortir le lecteur en erreur
#: chaque matin sur une entrée qu'il venait d'accepter.
OUT_OF_CARD_SCOPE_KINDS = ("protocol_freeze", "candidate_rule",
                           "program_open", "stress_readout")


def out_of_card_scope(entry: dict) -> bool:
    """Une entrée jugée ailleurs que sur le journal de cartes.

    Le garde `not isinstance(threshold, (int, float))` est conservé tel
    quel : un seuil NUMÉRIQUE reste un seuil de score évaluable, quel que
    soit le kind. Sans lui, ajouter un kind suffirait à faire disparaître
    en silence une hypothèse que ce module sait mesurer.
    """
    return (entry.get("kind") in OUT_OF_CARD_SCOPE_KINDS
            and not isinstance(entry.get("threshold"), (int, float)))


def score_split(row: dict, threshold) -> bool:
    """Le côté du seuil où tombe une carte, sur son score d'émission.

    Une carte sans score n'est jamais du bon côté par défaut : elle est
    exclue en amont par `_scored`, parce qu'un score absent et un score
    faible sont deux faits différents (R-05).
    """
    return (row.get("sel_score") or -1) >= threshold


def rule_split(row: dict, threshold) -> bool:
    """Le côté de la RÈGLE COMPLÈTE de production.

    Le bras de la ligne a déjà été dérivé en amont par
    `r_attribution.derive_arms`, qui importe `select_verdict` — les
    trois conditions (veto de structure, minimum d'axes évaluables,
    part de 4/6) ne sont recopiées nulle part ici. Ce module LIT la
    dérivation, il ne la refait pas.
    """
    return row.get("arm") == "selected"


def _replayable(row: dict) -> bool:
    """La règle n'est rejouable que si le bras dérivé est tranché.

    `derive_arms` rend un groupe nommé (« raw (sans score) ») quand les
    axes ne sont pas journalisés : compter ces cartes du côté « rejeté »
    mesurerait la capture de données, pas la règle — l'exclusion que
    l'entrée du registre déclare elle-même.
    """
    return row.get("arm") in ("selected", "raw")


def split_for(entry: dict) -> tuple:
    """(split, filtre_population, libellé) pour une entrée — ou
    (None, None, raison) quand le seuil déclaré n'est pas évaluable.

    Le choix est porté par le TYPE du seuil déclaré : un nombre est un
    seuil de score ; la chaîne qui nomme `select_verdict` est la règle
    complète. Évaluer l'une avec le split de l'autre mesurerait une
    règle que la production ne fait pas tourner — le défaut exact que
    l'entrée `selection-2.3-lift-regle-complete` a été écrite pour
    fermer, et que ce dispatch l'empêche de reproduire. Avant lui,
    chaque entrée passait par `score_split`, et l'entrée règle-complète
    (seuil = une chaîne) levait un TypeError avalé par le runner.
    """
    t = entry.get("threshold")
    if isinstance(t, (int, float)) and not isinstance(t, bool):
        return score_split, None, "seuil sur sel_score"
    if "select_verdict" in str(t):
        return (rule_split, _replayable,
                "règle complète, rejouée via le bras dérivé "
                "(select_verdict importée)")
    if entry.get("exploratory"):
        # Une lecture de distribution n'a pas de côté hi/lo : il n'y a
        # rien à câbler, et la traiter en erreur ferait sonner une
        # fausse alarme chaque matin — le bruit qui apprend à ignorer
        # le rouge. Elle est rendue sans lift, et ce n'est pas un échec.
        return None, None, ("pas de split — entrée exploratoire "
                            "descriptive, aucun lift n'est calculé")
    if out_of_card_scope(entry):
        # Ère V5.2+ (2026-08-31) puis Machine V2 (2026-09-01) : le registre
        # porte aussi des GELS DE PROTOCOLE, des candidats jugés par leur
        # propre protocole (regards forward journalisés dans LOOKS), des
        # OUVERTURES DE PROGRAMME (memo de mécanisme, aucun outcome ne peut
        # exister — MACHINE-V2 §S0.3) et des READOUTS DE STRESS (verdict
        # KILL-ONLY sur fenêtres brûlées, §S2). Aucun ne se juge sur le
        # journal de cartes v4 — et les compter en « non évaluable »
        # referait la fausse alarme quotidienne que le test de bout en bout
        # garde (même classe que l'exploratoire).
        return None, None, (
            f"hors périmètre cartes — `{entry.get('kind')}` (V5.2+ / "
            "Machine V2), jugé par ses propres regards pré-enregistrés")
    return None, None, f"seuil non évaluable par ce module : {t!r}"


def _scored(rows: list) -> list:
    """Le bras raw résolu portant un score — la population que le
    registre déclare, et rien d'autre."""
    return [r for r in rows
            if r.get("emitted_arm") == "raw"
            and r.get("sel_score") is not None
            and r.get("r") is not None]


def render(entries: list, rows: list) -> str:
    out = ["# Hypothèses pré-enregistrées", ""]
    if not entries:
        out.append("Registre vide.")
        return "\n".join(out) + "\n"
    pop = _scored(rows)
    out.append(f"Population déclarée : {len(pop)} cartes raw résolues "
               f"portant un score.")
    out.append("")
    for e in entries:
        flag = " ⚠ ENTRÉE ALTÉRÉE" if e.get("tampered") else ""
        tag = " · EXPLORATOIRE" if e.get("exploratory") else ""
        out.append(f"## {e['name']}{tag}{flag}")
        out.append("")
        out.append(f"- règle figée le **{e['ts']}** — seuil "
                   f"`{e['threshold']}`")
        if e.get("fixed_by"):
            # La date VÉRIFIABLE, pas déclarée. Une date qu'on s'attribue
            # soi-même ne vaut rien ; ancrée dans l'historique git, elle
            # se contrôle en une commande.
            out.append(f"- figée par : `{e['fixed_by']}`")
        out.append(f"- {e['hypothesis']}")
        out.append(f"- exclusions : {e['exclusions']}")
        split, pfilter, how = split_for(e)
        out.append(f"- évaluation : {how}")
        if split is None:
            if not e.get("exploratory"):
                # FORT ET SANS CHIFFRE. Rendre un nombre calculé avec
                # le mauvais split ressemblerait à une mesure ; ne rien
                # dire ressemblerait à un jour sans données. Les deux
                # sont les défauts que ce projet paie en boucle.
                out.append("- **ÉVALUATION NON CÂBLÉE** — aucun chiffre "
                           "n'est rendu ; câbler le split dans "
                           "`analysis/prereg_read.py` avant de lire "
                           "cette entrée")
            out.append("")
            continue
        pop_e = [r for r in pop if pfilter(r)] if pfilter else pop
        if len(pop_e) < len(pop):
            out.append(f"- {len(pop) - len(pop_e)} carte(s) écartée(s) "
                       "faute d'axes journalisés — la règle n'est pas "
                       "rejouable sans eux")
        res = prereg.evaluate(e, pop_e, split=split)
        out.append(f"- **hors échantillon : {res['n']} cartes** "
                   f"({res['excluded_before_registration']} écartées comme "
                   "antérieures à l'inscription)")
        if res["lift"] is None:
            out.append(f"- pas encore de comparaison possible "
                       f"({res['n_hi']} au-dessus / {res['n_lo']} en dessous)")
        else:
            out.append(f"- au-dessus {res['mean_hi']:+.3f}R "
                       f"(n={res['n_hi']}) · en dessous "
                       f"{res['mean_lo']:+.3f}R (n={res['n_lo']}) · "
                       f"**lift {res['lift']:+.3f}R**")
        out.append(f"- {'LECTURE' if res['is_reading'] else 'pas une lecture'}"
                   f" — {res['why']}")
        out.append("")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--registry", default=str(REGISTRY))
    ap.add_argument("--journal", default="data/filtered_cards.jsonl")
    a = ap.parse_args(argv)
    jp = Path(a.journal)
    if not jp.is_absolute():
        jp = REPO / jp
    rows = ra.derive_arms(
        ra.load_rows(jp, extra={"sel_score": "sel_score",
                                "sel_axes": "sel_axes"}))
    entries = prereg.load(a.registry)
    print(render(entries, rows))
    # UNE ENTRÉE ALTÉRÉE FAIT SORTIR EN ERREUR. Un registre dont on peut
    # éditer les seuils après coup ne garantit rien, et le signaler dans
    # un texte que personne ne relit reviendrait au même. Une entrée que
    # le module ne sait pas évaluer sort en erreur pour la même raison :
    # un readout qui saute une hypothèse en silence est un registre
    # partiel qui se présente comme complet.
    bad = any(e.get("tampered") for e in entries)
    bad = bad or any(
        split_for(e)[0] is None and not e.get("exploratory")
        and not out_of_card_scope(e)
        for e in entries)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
