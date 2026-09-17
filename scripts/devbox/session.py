#!/usr/bin/env python3
"""LE REGISTRE D'UNE SESSION SCALEWAY — plusieurs campagnes, une unité.

Scaleway facture chaque ressource à l'heure ENTAMÉE. Une instance par
campagne coûtait une unité par campagne : quatre instances le 2026-09-17
pour environ deux heures de calcul réel. L'unité économique devient la
SESSION : une machine, plusieurs campagnes séquentielles et isolées, une
expiration posée dès la création et que rien ne prolonge en silence.

Ce fichier ne parle À PERSONNE : ni réseau, ni Scaleway, ni horloge
implicite — chaque décision reçoit `maintenant`. Le shell appelle ses
verbes ; les tests appellent ses fonctions. Un programme qui décide et qui
appelle en même temps ne se prouve qu'en créant des machines.
"""
from __future__ import annotations

import json
import sys
import time

#: LA POLITIQUE DE DURÉE (mandat Vincent 2026-09-17) : viser une
#: destruction vers 50-55 min après le début de facturation, marge de
#: balayeur comprise. Au-delà, une seconde unité est due — elle se compte,
#: elle ne se masque pas.
BAIL_DEFAUT_MIN = 55
MARGE_NETTOYAGE_S = 5 * 60
PROLONGATION_MAX_MIN = 60

#: LA BORNE D'ORPHELIN : au-delà, un verrou dont le battement s'est figé
#: désigne un propriétaire disparu. Le balayeur porte la même valeur ; il ne
#: peut pas importer ce fichier (il tourne seul dans un job Scaleway), et un
#: test tient les deux égales.
ORPHELIN_S = 20 * 60

class Refus(Exception):
    """La session refuse : la raison est dans le message."""


def ouvrir(serveur, ip, volume, bail_s, maintenant) -> dict:
    """La session, dès la création des ressources. Une création PARTIELLE
    n'est jamais active : elle naît en nettoyage, avec ce qui existe."""
    complete = all((serveur, ip, volume))
    return {"id": f"oi-dev-{int(maintenant)}",
            "ressources": {"serveur": serveur, "ip": ip, "volume": volume},
            "debut_facturation": int(maintenant),
            "expire_a": int(maintenant) + int(bail_s),
            "etat": "active" if complete else "nettoyage",
            "campagnes": [], "compteur": 0, "verrou": None,
            "prolongations": [], "fin": None}


def a_nettoyer(s: dict) -> list:
    """Ce qui existe et doit être supprimé — une création partielle ou une
    panne pendant la suppression laisse toujours quelque chose de facturé."""
    return [(nom, ident) for nom, ident in s["ressources"].items() if ident]


def admet(s: dict, duree_s, maintenant) -> tuple:
    """La fenêtre restante couvre-t-elle la campagne ET son nettoyage ?"""
    if s["etat"] != "active":
        return False, f"session {s['etat']} : aucune campagne admise"
    if s["verrou"]:
        return False, f"campagne {s['verrou']['campagne']} en cours"
    reste = s["expire_a"] - int(maintenant)
    besoin = int(duree_s) + MARGE_NETTOYAGE_S
    if reste < besoin:
        return False, (f"{reste // 60} min avant l'expiration pour "
                       f"{besoin // 60} min nécessaires — fermer la session "
                       "ou en ouvrir une neuve")
    return True, f"{reste // 60} min restantes"


def demarrer(s: dict, campagne, duree_s, maintenant) -> dict:
    ok, motif = admet(s, duree_s, maintenant)
    if not ok:
        raise Refus(motif)
    s["verrou"] = {"campagne": campagne, "depuis": int(maintenant),
                   "battement": int(maintenant)}
    s["campagnes"].append({"id": campagne, "debut": int(maintenant),
                           "fin": None, "issue": None})
    s["compteur"] += 1
    return s


def battre(s: dict, maintenant) -> dict:
    if not s["verrou"]:
        raise Refus("aucune campagne en cours : rien à battre")
    s["verrou"]["battement"] = int(maintenant)
    return s


def terminer(s: dict, issue, maintenant) -> dict:
    if not s["verrou"]:
        raise Refus("aucune campagne en cours")
    s["campagnes"][-1].update(fin=int(maintenant), issue=issue)
    s["verrou"] = None
    return s


def prolonger(s: dict, minutes, motif, maintenant) -> dict:
    """Bornée, enregistrée, comptée. Une extension silencieuse rendrait
    l'expiration décorative."""
    if not 0 < int(minutes) <= PROLONGATION_MAX_MIN:
        raise Refus(f"prolongation de {minutes} min hors de "
                    f"]0, {PROLONGATION_MAX_MIN}]")
    if not motif:
        raise Refus("une prolongation sans motif n'est pas comptable")
    s["expire_a"] += int(minutes) * 60
    s["prolongations"].append({"minutes": int(minutes), "motif": motif,
                               "a": int(maintenant)})
    return s


def fermer(s: dict, maintenant) -> dict:
    if s["verrou"]:
        raise Refus(f"campagne {s['verrou']['campagne']} en cours")
    s["etat"] = "inactive"
    s["fin"] = int(maintenant)
    return s


def _principal(argv) -> int:
    """`session.py <verbe> <fichier> [clef=valeur…]` — sans analyseur
    d'arguments : un contrôle redirigeable est un contrôle contournable."""
    verbe, chemin, *reste = argv
    champs = dict(a.split("=", 1) for a in reste)
    maintenant = float(champs.get("maintenant", time.time()))
    try:
        with open(chemin, encoding="utf-8") as fichier:
            s = json.load(fichier)
    except OSError:
        s = None
    try:
        if verbe == "ouvrir":
            s = ouvrir(champs.get("serveur"), champs.get("ip"),
                       champs.get("volume"),
                       float(champs.get("bail_min", BAIL_DEFAUT_MIN)) * 60,
                       maintenant)
        elif verbe == "admettre":
            ok, motif = admet(s, float(champs["duree_min"]) * 60, maintenant)
            print(motif)
            return 0 if ok else 1
        elif verbe == "demarrer":
            demarrer(s, champs["campagne"], float(champs["duree_min"]) * 60,
                     maintenant)
        elif verbe == "battre":
            battre(s, maintenant)
        elif verbe == "terminer":
            terminer(s, champs.get("issue", "inconnue"), maintenant)
        elif verbe == "prolonger":
            prolonger(s, int(champs["minutes"]), champs.get("motif", ""),
                      maintenant)
        elif verbe == "fermer":
            fermer(s, maintenant)
        elif verbe == "defaut":
            print(BAIL_DEFAUT_MIN)
            return 0
        elif verbe == "expire":
            print(s["expire_a"])
            return 0
        else:
            print(f"session: verbe inconnu {verbe!r}", file=sys.stderr)
            return 2
    except (Refus, KeyError, TypeError) as refus:
        print(f"session: {refus}", file=sys.stderr)
        return 1
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(s, fichier, indent=1, sort_keys=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(_principal(sys.argv[1:]))
