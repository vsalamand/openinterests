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


def score_split(row: dict, threshold) -> bool:
    """Le côté du seuil où tombe une carte, sur son score d'émission.

    Une carte sans score n'est jamais du bon côté par défaut : elle est
    exclue en amont par `_scored`, parce qu'un score absent et un score
    faible sont deux faits différents (R-05).
    """
    return (row.get("sel_score") or -1) >= threshold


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
        res = prereg.evaluate(e, pop, split=score_split)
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
        ra.load_rows(jp, extra={"sel_score": "sel_score"}))
    entries = prereg.load(a.registry)
    print(render(entries, rows))
    # UNE ENTRÉE ALTÉRÉE FAIT SORTIR EN ERREUR. Un registre dont on peut
    # éditer les seuils après coup ne garantit rien, et le signaler dans
    # un texte que personne ne relit reviendrait au même.
    return 1 if any(e.get("tampered") for e in entries) else 0


if __name__ == "__main__":
    raise SystemExit(main())
