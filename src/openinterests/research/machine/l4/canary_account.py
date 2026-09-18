"""DÉROULER UN RUN DU CANARY ET EN RENDRE COMPTE.

`MACHINE-V2.md` §2quater.2 points 2, 6 et 7 ; brief
`docs/tranches/2026-09-17-rendre-compte-d-un-run.md`.

UNE SÉQUENCE, TOUJOURS TERMINÉE
--------------------------------
Ouvrir, entrer, sortir, mettre à plat — même à inventaire vide —, lire deux
fois, compter, puis juger et publier. Un run arrêté avant son premier ordre
se met à plat et publie aussi son rapport : une preuve absente se publie,
elle ne disparaît pas.

LES CONSTATS SE LISENT, ILS NE SE DÉCLARENT PAS
------------------------------------------------
C4 et C5 viennent du journal d'exécution (intention avant accusé, accusé
avec `oid`) ; C6, C7 et C8 des issues notées au journal d'acceptation ;
C9 et C10 des lectures finales et des comptes ; C11 de la forme du journal
(armé en tête, un désarmement d'opérateur à son nom, armé en fin) ; C12 des
ordres journalisés (instrument, taille, nombre d'ouvertures). Un chemin non
parcouru est dit « non exercé ». L'exécution se juge sur les issues et les
lectures ; indéterminée, elle rend C9 inconnu.

AUCUN ÉCHEC SILENCIEUX
----------------------
Un constat qui n'est pas établi porte la cause notée au journal ; une
entrée qui lève est notée, puis la séquence terminale suit quand même et
le run se juge NON TERMINÉ.

CE QUE CE MODULE NE FAIT PAS
-----------------------------
Il ne désarme rien, n'approuve rien, ne publie aucun message et n'écrit ni
`PILOTAGE.md` ni la PR — C14 le dit dans sa preuve.
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone

from ..execution import Journal
from . import registry
from .canary_entry import EcrivainCanary, entrer
from .canary_exit import comptabilite, deux_lectures, mettre_a_plat, sortir
from .canary_report import (CONTREDIT, ETABLI, INCONNU, NON_ETABLI, constat,
                            execution_etablie, juger, publier, rapport)
from .canary_run import ACCEPTATION, DECISIONS, INTENTIONS, valeur_du_compte
from .rendering import FORMAT_UTC

RAPPORT = "CANARY-REPORT.json"


def _non_exerce(preuve):
    return constat(NON_ETABLI, preuve, exerce=False)


def _notes(run, evenement) -> list:
    return [l for l in registry.read(run.repertoire / ACCEPTATION)["lines"]
            if l.get("event") == evenement]


def constats_du_journal(run) -> dict:
    """C4, C5, C11 et C12, lus sur le journal d'exécution."""
    lignes = Journal(run.journal_path).read()
    cibles = [l for l in lignes if l.get("event") == "target"]
    vus, avant = set(), True
    for ligne in lignes:
        if ligne.get("event") == "target":
            vus.add(ligne["cloid"])
        elif ligne.get("event") == "ack" and ligne["cloid"] not in vus:
            avant = False
    faits = {}
    faits["C4"] = (_non_exerce("aucune intention envoyée") if not cibles
                   else constat(ETABLI if avant else CONTREDIT,
                                f"{len(cibles)} intentions, chacune avant "
                                f"son accusé" if avant
                                else "un accusé précède son intention"))
    accuses = [l for l in lignes if l.get("event") == "ack"]
    faits["C5"] = (constat(ETABLI, f"{len(accuses)} associations cloid ↔ oid")
                   if accuses else _non_exerce("aucun accusé avec oid"))
    deblocages = [l for l in lignes if l.get("event") == "unblock"]
    bascules = [l["event"] for l in lignes
                if l.get("event") in ("block", "unblock")]
    forme = (lignes and lignes[0].get("event") == "block"
             and bascules[-1] == "block" and len(deblocages) == 1
             and deblocages[0].get("run") == run.plan["run"])
    faits["C11"] = constat(ETABLI if forme else CONTREDIT,
                           "armé en tête, un désarmement d'opérateur, réarmé"
                           if forme else f"forme du journal : "
                           f"{[l.get('event') for l in lignes]}")
    ouvertures = [c for c in cibles if c.get("intent") == "open"]
    hors_plan = [c["cloid"] for c in cibles
                 if c.get("coin") != run.plan["instrument"]
                 or c.get("qty", 0) > float(run.plan["quantity"]) + 1e-12]
    if hors_plan or len(ouvertures) > run.plan["openings_max"]:
        faits["C12"] = constat(CONTREDIT, f"hors plan : {hors_plan}, "
                                          f"{len(ouvertures)} ouvertures")
    else:
        #: C12 EST REQUIS MÊME SANS EXÉCUTION (§2quater.2.7, table des
        #: verdicts) : sa preuve est « compteur du transport = ordres du
        #: plan ». Zéro ordre journalisé SATISFAIT ce compte — le dire
        #: « non exercé » rendrait NON TERMINÉ tout run NON OUVERT, que la
        #: spec gelée prévoit explicitement.
        faits["C12"] = constat(ETABLI, f"{len(cibles)} ordres journalisés, "
                                       f"aucun hors plan, "
                                       f"{len(ouvertures)} ouvertures sur "
                                       f"{run.plan['openings_max']}")
    return faits


def _issues(run, comptes) -> list:
    """Chaque intention consommée : son issue, son `oid`, ses fills."""
    lignes = registry.read(run.repertoire / INTENTIONS)["lines"]
    oids = {l["cloid"]: l["oid"] for l in Journal(run.journal_path).read()
            if l.get("event") == "ack"}
    tailles = {}
    for f in comptes["fills"] or ():
        tailles[f["oid"]] = tailles.get(f["oid"], 0) + f["sz"]
    issues = []
    for consommee in (l for l in lignes if l.get("event") == "consommée"):
        fin = next((l for l in lignes if l.get("event") == "issue" and
                    l["intention_id"] == consommee["intention_id"]), {})
        oid = oids.get(consommee["cloid"])
        issues.append({"issue": fin.get("issue"), "oid": oid,
                       "fills": tailles.get(oid, 0) if comptes["fills"]
                       is not None else None})
    return issues


def _compter(run) -> dict:
    intentions = registry.read(run.repertoire / INTENTIONS)["lines"]
    decisions = registry.read(run.repertoire / DECISIONS)["lines"]
    issues = [l for l in intentions if l.get("event") == "issue"]
    return {"proposees": sum(l["event"] == "proposée" for l in intentions),
            "decidees": sum(l["event"] in ("approuvée", "refusée")
                            for l in decisions),
            "consommees": sum(l["event"] == "consommée" for l in intentions),
            "non_envoyees_prouvees": sum(l.get("issue") == "non_envoyée"
                                         for l in issues),
            "rejetees": sum(l.get("issue") == "closed rejected"
                            for l in issues)}


#: Ce qu'une étape terminale ratée rend INCONNU. Une panne n'efface pas un
#: critère : elle le rend inconnu, avec sa cause.
